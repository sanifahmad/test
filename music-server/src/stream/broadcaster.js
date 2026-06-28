// ─────────────────────────────────────────────────────────────
// Broadcaster — Global continuous audio stream manager
//
// This is the heart of the streaming server. It maintains a
// single continuous MP3 stream that all listeners connect to.
// Songs are played from the queue back-to-back. When the queue
// is empty, silence is generated to keep the stream alive.
// ─────────────────────────────────────────────────────────────
const { PassThrough } = require('stream');
const EventEmitter = require('events');
const { createPipeline } = require('./pipeline');
const Queue = require('./queue');
const { createLogger } = require('../utils/logger');
const { getConfig } = require('../utils/config');
const history = require('../services/history');
const tts = require('../services/tts');
const { persistentEncoder } = require('./persistent-encoder');

const log = createLogger('Broadcaster');

class Broadcaster extends EventEmitter {
  constructor() {
    super();

    this.queue = new Queue();
    this.listeners = new Map();   // clientId → { response, connectedAt }
    this.listenerCounter = 0;
    
    this.audioBuffer = [];
    this.maxBufferSize = 250; // Keep ~10 seconds of history (assuming 24kb chunks)
    this.instantStartChunks = 150; // Instantly send ~6 seconds of audio on connect

    // Current state
    this.currentPipeline = null;
    this.currentSong = null;
    this.isPlaying = false;
    this.isSilence = false;
    this.volume = getConfig().volume.default || 80;

    // Pipeline generation counter — incremented on every skip/stop.
    // Data handlers check this to ensure they only broadcast audio
    // from the CURRENT pipeline, not a stale/killed one.
    this._pipelineGeneration = 0;

    // Playback tracking
    this.songStartTime = null;

    log.success('Broadcaster initialized');

    // Start the persistent encoder
    persistentEncoder.start();
    
    // Broadcast MP3 data from the persistent encoder to all listeners
    persistentEncoder.mp3OutputStream.on('data', (chunk) => {
      this._broadcast(chunk);
    });

    // Start playback from queue/history or fallback to silence
    setTimeout(() => this._playNext(), 0);
  }

  // ── Public API ──

  /**
   * Broadcast an MP3 chunk to all connected HTTP listeners.
   */
  _broadcast(chunk) {
    this.audioBuffer.push(chunk);
    if (this.audioBuffer.length > this.maxBufferSize) {
      this.audioBuffer.shift();
    }

    if (this.listeners.size === 0) return;

    const now = Date.now();
    const clientsToRemove = [];

    for (const [clientId, meta] of this.listeners.entries()) {
      const res = meta.response;
      
      const timeSinceLastSuccess = now - meta.lastSuccessfulWrite;
      
      if (timeSinceLastSuccess > 60000) {
        const clientAge = now - meta.addedAt;
        if (clientAge > 15000) {
          log.warn(`Dropping unresponsive listener ${clientId} after ${Math.floor(timeSinceLastSuccess/1000)}s`);
          clientsToRemove.push(clientId);
          continue;
        }
      }
      
      if (meta.isPaused) {
        if ((now - meta.pausedAt) > 2000) {
          meta.isPaused = false;
        } else {
          continue;
        }
      }
      
      try {
        const canWrite = res.write(chunk);
        
        if (canWrite) {
          meta.bytesWritten += chunk.length;
          meta.lastWrite = now;
          meta.lastSuccessfulWrite = now;
          meta.isPaused = false;
          meta.pausedAt = null;
          if (meta.writeFailures > 0) {
            meta.writeFailures = Math.max(0, meta.writeFailures - 3);
          }
        } else {
          const clientAge = now - meta.addedAt;
          if (clientAge < 15000) {
            continue;
          }
          
          if (!meta.isPaused) {
            meta.isPaused = true;
            meta.pausedAt = now;
          }
          
          meta.writeFailures++;
        }
      } catch (err) {
        if (err.code === 'ERR_STREAM_DESTROYED' || err.code === 'EPIPE') {
          clientsToRemove.push(clientId);
        } else if (err.code === 'ECONNRESET') {
          meta.writeFailures += 5;
        }
      }
    }

    for (const clientId of clientsToRemove) {
      const meta = this.listeners.get(clientId);
      if (meta) {
        try { meta.response.end(); } catch (e) {}
        this.listeners.delete(clientId);
        const duration = Math.round((Date.now() - meta.addedAt) / 1000);
        log.info(`❌ Listener disconnected: ${clientId} — was connected for ${duration}s`);
        this.emit('listenerDisconnected', { clientId, total: this.listeners.size });
      }
    }
  }

  /**
   * Add a new HTTP listener.
   */
  addListener(req, res) {
    const ip = req.headers['x-forwarded-for'] || req.socket.remoteAddress;
    const userAgent = req.headers['user-agent'] || 'Unknown';
    const clientId = `listener-${++this.listenerCounter}`;
    const now = Date.now();

    const headers = {
      'Content-Type': 'audio/mpeg',
      'Transfer-Encoding': 'chunked',
      'Cache-Control': 'no-cache, no-store, must-revalidate, max-age=0',
      'Pragma': 'no-cache',
      'Expires': '0',
      'Connection': 'keep-alive',
      'X-Content-Type-Options': 'nosniff',
      'Access-Control-Allow-Origin': '*',
      'X-Stream-Live': 'true'
    };

    res.writeHead(200, headers);

    const listenerState = {
      response: res,
      ip,
      userAgent,
      addedAt: now,
      bytesWritten: 0,
      writeFailures: 0,
      lastWrite: now,
      lastSuccessfulWrite: now,
      isPaused: false,
      pausedAt: null,
    };

    this.listeners.set(clientId, listenerState);
    
    if (this.audioBuffer.length > 0) {
      try {
        const startIdx = Math.max(0, this.audioBuffer.length - this.instantStartChunks);
        for (let i = startIdx; i < this.audioBuffer.length; i++) {
          res.write(this.audioBuffer[i]);
        }
        listenerState.bytesWritten += (this.audioBuffer.length - startIdx) * (this.audioBuffer[0]?.length || 0);
      } catch (err) {}
    }

    log.success(`════════════════════════════════════════════`);
    log.success(`  🎧 LISTENER CONNECTED: ${clientId}`);
    log.success(`  📍 IP      : ${ip}`);
    log.success(`  🖥️  Agent   : ${userAgent.substring(0, 80)}`);
    log.success(`  👥 Total   : ${this.listeners.size} listener(s) active`);
    log.success(`════════════════════════════════════════════`);
    this.emit('listenerConnected', { clientId, total: this.listeners.size });

    // Handle disconnect
    let cleanupCalled = false;
    const cleanup = () => {
      if (cleanupCalled) return;
      cleanupCalled = true;
      setTimeout(() => {
        if (this.listeners.has(clientId)) {
          this.listeners.delete(clientId);
          const duration = Math.round((Date.now() - listenerState.addedAt) / 1000);
          log.info(`❌ Listener disconnected: ${clientId} [IP: ${ip}] — was connected for ${duration}s (total now: ${this.listeners.size})`);
          this.emit('listenerDisconnected', { clientId, total: this.listeners.size });
        }
      }, 100);
    };

    req.on('close', cleanup);
    req.on('aborted', cleanup);
    res.on('error', cleanup);
    res.on('close', cleanup);
    
    res.on('drain', () => {
      const meta = this.listeners.get(clientId);
      if (meta) {
        meta.isPaused = false;
        meta.pausedAt = null;
        meta.writeFailures = Math.floor(meta.writeFailures / 4);
      }
    });

    return clientId;
  }

  /**
   * Get metadata for all active listeners.
   */
  getListenersData() {
    const active = [];
    for (const [id, data] of this.listeners.entries()) {
      active.push({
        id,
        ip: data.ip,
        userAgent: data.userAgent,
        connectedAt: new Date(data.addedAt).toISOString(),
      });
    }
    return active;
  }

  /**
   * Immediately stop current playback and play a new song.
   * @param {object} song - Song object
   * @param {string} requestedBy - Who requested it
   */
  playNow(song, requestedBy = 'System') {
    log.stream(`Play now: "${song.title}" (requested by ${requestedBy})`);

    // Stop current playback
    this._stopCurrent();

    // Set current song
    this.currentSong = { ...song, requestedBy };
    this.isPlaying = true;
    this.isSilence = false;
    this.songStartTime = Date.now();

    // Add to history
    history.addEntry(song, requestedBy);

    // Play TTS announcement, then start the song (runs in background)
    this._announceThenPlay(song, requestedBy).catch(err => {
      log.error(`playNow announcement error: ${err.message}`);
    });

    this.emit('songStart', this.currentSong);
  }

  /**
   * Skip the current song and play next in queue.
   * @returns {object|null} The next song, or null if queue is empty
   */
  skip() {
    log.stream('Skipping current song');
    this._stopCurrent();
    return this._playNext();
  }

  /**
   * Set volume (applies to the NEXT song, or restarts current song with new volume).
   * @param {number} vol - Volume 0-100
   */
  setVolume(vol) {
    const config = getConfig();
    this.volume = Math.max(config.volume.min, Math.min(config.volume.max, vol));
    log.info(`Volume set to ${this.volume}%`);
    this.emit('volumeChanged', this.volume);

    // If currently playing, restart pipeline with new volume
    if (this.isPlaying && this.currentSong && !this.isSilence) {
      log.stream('Restarting pipeline with new volume');
      this._stopCurrent();
      this._startPipeline(this.currentSong.url);
    }
  }

  /**
   * Get current playback status.
   */
  getStatus() {
    const elapsed = this.songStartTime ? Math.floor((Date.now() - this.songStartTime) / 1000) : 0;
    return {
      isPlaying: this.isPlaying,
      isSilence: this.isSilence,
      currentSong: this.currentSong,
      elapsed,
      volume: this.volume,
      listeners: this.listeners.size,
      queue: this.queue.getState(),
      uptime: process.uptime(),
    };
  }

  // ── Internal Methods ──



  /**
   * Start an audio pipeline for a URL and broadcast its output.
   * Each pipeline is tagged with a generation number so that
   * after a skip/stop, data events from the old pipeline are ignored.
   */
  _startPipeline(url) {
    // Capture the current generation at the time this pipeline is created
    const myGeneration = this._pipelineGeneration;
    const config = getConfig();

    try {
      this.currentPipeline = createPipeline(url, this.volume);

      this.currentPipeline.stream.on('data', (chunk) => {
        // CRITICAL: Only feed PCM if this is still the active pipeline.
        if (myGeneration !== this._pipelineGeneration) return;
        persistentEncoder.feedPCMAudio(chunk);
      });

      this.currentPipeline.stream.on('end', () => {
        if (myGeneration !== this._pipelineGeneration) return;
        log.stream('Pipeline ended (song finished)');
        this.currentPipeline = null;
        this._playNext();
      });

      this.currentPipeline.stream.on('error', (err) => {
        if (myGeneration !== this._pipelineGeneration) return;
        log.error('Pipeline stream error:', err.message);
        this.currentPipeline = null;
        this._playNext();
      });

      // Also watch the ffmpeg process for unexpected exits
      this.currentPipeline.processes.ffmpeg.on('close', (code) => {
        if (code !== 0 && code !== null) {
          log.warn(`ffmpeg exited with code ${code}`);
        }
      });
    } catch (err) {
      log.error('Failed to start pipeline:', err.message);
      this._playNext();
    }
  }

  /**
   * Stop the current pipeline (kill processes).
   * Increments the generation counter so any residual data from
   * the killed pipeline is discarded by the data handler.
   */
  _stopCurrent() {
    // Bump the generation FIRST, so any in-flight data events
    // from the old pipeline are immediately ignored
    this._pipelineGeneration++;

    if (this.currentPipeline) {
      this.currentPipeline.kill();
      this.currentPipeline = null;
    }
    this.isPlaying = false;
    
    // Instantly inject silence to keep stream perfectly alive while waiting for next song
    const { persistentEncoder } = require('./persistent-encoder');
    persistentEncoder.forceSilence();
  }

  /**
   * Play the next song in the queue, or start silence if empty.
   * @returns {object|null} The song that started playing
   */
  _playNext() {
    // Instantly inject silence to keep stream perfectly alive while waiting for next song
    const { persistentEncoder } = require('./persistent-encoder');
    persistentEncoder.forceSilence();

    const nextSong = this.queue.next();

    if (nextSong) {
      this.currentSong = nextSong;
      this.isPlaying = true;
      this.isSilence = false;
      this.songStartTime = Date.now();

      history.addEntry(nextSong, nextSong.requestedBy || 'System');

      // Announce then play — don't await, let it run async
      this._announceThenPlay(nextSong, nextSong.requestedBy || 'System');

      log.stream(`Now playing: "${nextSong.title}"`);
      this.emit('songStart', this.currentSong);
      return nextSong;
    }

    // Auto-DJ: Queue empty — check history for a song to play (Only if enabled in config)
    const config = getConfig();
    if (config.stream.autoDJ === true) {
      const pastSongs = history.getAll();
      if (pastSongs && pastSongs.length > 0) {
        log.stream('Queue empty, auto-playing a random song from history');
        const randomEntry = pastSongs[Math.floor(Math.random() * pastSongs.length)];

        const autoSong = { ...randomEntry, requestedBy: 'Auto-DJ' };

        this.currentSong = autoSong;
        this.isPlaying = true;
        this.isSilence = false;
        this.songStartTime = Date.now();

        history.addEntry(autoSong, autoSong.requestedBy);

        this._announceThenPlay(autoSong, autoSong.requestedBy);

        log.stream(`Now playing (Auto-DJ): "${autoSong.title}"`);
        this.emit('songStart', this.currentSong);
        return autoSong;
      }
    }

    // Queue is empty — persistentEncoder handles silence automatically
    log.stream('Queue empty, entering silence mode');
    this.currentSong = null;
    this.isPlaying = false;
    this.isSilence = true;
    this.songStartTime = null;
    this.emit('queueEmpty');
    return null;
  }


  /**
   * Broadcast TTS audio, then start the song pipeline.
   * If TTS fails, the song starts immediately without announcement.
   */
  async _announceThenPlay(song, requestedBy) {
    const myGeneration = this._pipelineGeneration;

    try {
      const ttsPcmBuffer = await tts.announceSong(song.title, requestedBy);

      if (ttsPcmBuffer && ttsPcmBuffer.length > 0) {
        if (myGeneration !== this._pipelineGeneration) return;
        
        // Feed the TTS PCM data to the persistent encoder
        const { persistentEncoder } = require('./persistent-encoder');
        persistentEncoder.feedPCMAudio(ttsPcmBuffer);
        
        // Calculate duration and wait for TTS to finish broadcasting in realtime
        // durationMs = (bytes / (44100 * 2 * 2)) * 1000
        const durationMs = (ttsPcmBuffer.length / 176400) * 1000;
        await new Promise(r => setTimeout(r, Math.max(durationMs - 200, 0)));
      }
    } catch (err) {
      log.warn(`TTS announcement failed: ${err.message}`);
    }

    if (myGeneration !== this._pipelineGeneration) return;
    // Start the actual song pipeline
    this._startPipeline(song.url);
  }

  /**
   * Dedicate the currently playing song to someone with a TTS announcement.
   * @param {string} dedicatedTo - Person it's dedicated to
   * @param {string} dedicatedBy - Person who dedicated it
   * @returns {boolean} Whether the dedication was broadcast
   */
  async dedicateSong(dedicatedTo, dedicatedBy) {
    if (!this.currentSong || !this.isPlaying || this.isSilence) {
      return false;
    }

    try {
      const ttsPcmBuffer = await tts.announceDedication(
        this.currentSong.title,
        dedicatedTo,
        dedicatedBy
      );
      if (ttsPcmBuffer && ttsPcmBuffer.length > 0) {
        const { persistentEncoder } = require('./persistent-encoder');
        persistentEncoder.feedPCMAudio(ttsPcmBuffer);
        log.info(`Dedication: "${this.currentSong.title}" dedicated to ${dedicatedTo} by ${dedicatedBy}`);
        this.emit('dedication', {
          song: this.currentSong.title,
          to: dedicatedTo,
          by: dedicatedBy,
        });
        return true;
      }
    } catch (err) {
      log.warn(`Dedication TTS failed: ${err.message}`);
    }
    return false;
  }
}

// Singleton
let _instance = null;

function getBroadcaster() {
  if (!_instance) {
    _instance = new Broadcaster();
  }
  return _instance;
}

module.exports = { Broadcaster, getBroadcaster };
