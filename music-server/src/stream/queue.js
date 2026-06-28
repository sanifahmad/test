// ─────────────────────────────────────────────────────────────
// Queue Manager — song queue with loop, shuffle, persistence
// ─────────────────────────────────────────────────────────────
const fs = require('fs');
const path = require('path');
const EventEmitter = require('events');
const { createLogger } = require('../utils/logger');
const { getConfig } = require('../utils/config');

const log = createLogger('Queue');

const QUEUE_PATH = path.join(__dirname, '..', '..', 'data', 'queue.json');

// Loop modes
const LOOP_MODES = ['off', 'single', 'queue'];

class Queue extends EventEmitter {
  constructor() {
    super();
    this.songs = [];
    this.currentSong = null;
    this.currentIndex = -1;
    this.loopMode = 'off'; // off | single | queue
    this._load();
  }

  /**
   * Add a song to the end of the queue.
   * @param {object} song - { url, title, duration, thumbnail, channel }
   * @param {string} requestedBy - Who requested it
   * @returns {{ position: number, song: object }}
   */
  add(song, requestedBy = 'System') {
    const config = getConfig();
    if (this.songs.length >= config.queue.maxSize) {
      throw new Error(`Queue is full (max ${config.queue.maxSize} songs)`);
    }

    const entry = {
      ...song,
      requestedBy,
      addedAt: new Date().toISOString(),
    };

    this.songs.push(entry);
    const position = this.songs.length;
    this._save();

    log.info(`Added: "${song.title}" at position #${position} (by ${requestedBy})`);
    this.emit('songAdded', { position, song: entry });
    return { position, song: entry };
  }

  /**
   * Get the next song to play based on loop mode.
   * @returns {object|null} Next song or null if queue is empty
   */
  next() {
    if (this.loopMode === 'single' && this.currentSong) {
      log.info(`Loop single: replaying "${this.currentSong.title}"`);
      return this.currentSong;
    }

    if (this.songs.length === 0) {
      // If loop queue mode and we had songs, they've been cycled out
      this.currentSong = null;
      this.currentIndex = -1;
      return null;
    }

    // Take the first song from queue
    const song = this.songs.shift();
    this.currentSong = song;
    this.currentIndex++;

    // In queue loop mode, re-add the song to the end
    if (this.loopMode === 'queue') {
      this.songs.push(song);
      log.info(`Loop queue: "${song.title}" re-queued at end`);
    }

    this._save();
    log.info(`Next up: "${song.title}"`);
    this.emit('songNext', song);
    return song;
  }

  /**
   * Remove a song at a specific 1-based index.
   * @param {number} index - 1-based index
   * @returns {object} The removed song
   */
  remove(index) {
    const i = index - 1; // Convert to 0-based
    if (i < 0 || i >= this.songs.length) {
      throw new Error(`Invalid index: ${index}. Queue has ${this.songs.length} songs.`);
    }

    const [removed] = this.songs.splice(i, 1);
    this._save();

    log.info(`Removed #${index}: "${removed.title}"`);
    this.emit('songRemoved', { index, song: removed });
    return removed;
  }

  /**
   * Shuffle the queue (Fisher-Yates).
   */
  shuffle() {
    for (let i = this.songs.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [this.songs[i], this.songs[j]] = [this.songs[j], this.songs[i]];
    }
    this._save();
    log.info('Queue shuffled');
    this.emit('queueShuffled');
  }

  /**
   * Clear the entire queue.
   * @returns {number} Number of songs cleared
   */
  clear() {
    const count = this.songs.length;
    this.songs = [];
    this._save();
    log.info(`Queue cleared (${count} songs removed)`);
    this.emit('queueCleared', count);
    return count;
  }

  /**
   * Cycle through loop modes: off → single → queue → off
   * @returns {string} New loop mode
   */
  cycleLoop() {
    const currentIdx = LOOP_MODES.indexOf(this.loopMode);
    this.loopMode = LOOP_MODES[(currentIdx + 1) % LOOP_MODES.length];
    this._save();
    log.info(`Loop mode: ${this.loopMode}`);
    this.emit('loopChanged', this.loopMode);
    return this.loopMode;
  }

  /**
   * Set loop mode directly.
   * @param {string} mode - off | single | queue
   */
  setLoop(mode) {
    if (!LOOP_MODES.includes(mode)) {
      throw new Error(`Invalid loop mode: ${mode}. Use: ${LOOP_MODES.join(', ')}`);
    }
    this.loopMode = mode;
    this._save();
    log.info(`Loop mode set: ${this.loopMode}`);
    this.emit('loopChanged', this.loopMode);
    return this.loopMode;
  }

  /**
   * Get the queue contents.
   * @returns {{ songs: Array, currentSong: object|null, loopMode: string, length: number }}
   */
  getState() {
    return {
      songs: [...this.songs],
      currentSong: this.currentSong,
      loopMode: this.loopMode,
      length: this.songs.length,
    };
  }

  /**
   * Check if queue has songs.
   */
  get isEmpty() {
    return this.songs.length === 0;
  }

  /**
   * Get queue length.
   */
  get length() {
    return this.songs.length;
  }

  // ── Persistence ──

  _save() {
    const config = getConfig();
    if (!config.queue.persistState) return;

    try {
      const dir = path.dirname(QUEUE_PATH);
      if (!fs.existsSync(dir)) fs.mkdirSync(dir, { recursive: true });
      fs.writeFileSync(
        QUEUE_PATH,
        JSON.stringify(
          {
            songs: this.songs,
            loopMode: this.loopMode,
          },
          null,
          2
        ),
        'utf-8'
      );
    } catch (err) {
      log.error('Failed to save queue:', err.message);
    }
  }

  _load() {
    const config = getConfig();
    this.loopMode = config.queue.defaultLoop || 'off';

    try {
      if (fs.existsSync(QUEUE_PATH)) {
        const data = JSON.parse(fs.readFileSync(QUEUE_PATH, 'utf-8'));
        this.songs = Array.isArray(data.songs) ? data.songs : [];
        if (data.loopMode && LOOP_MODES.includes(data.loopMode)) {
          this.loopMode = data.loopMode;
        }
        log.info(`Loaded queue: ${this.songs.length} songs, loop: ${this.loopMode}`);
      }
    } catch (err) {
      log.warn('Failed to load queue, starting fresh:', err.message);
      this.songs = [];
    }
  }
}

module.exports = Queue;
