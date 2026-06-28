const { spawn } = require('child_process');
const { PassThrough } = require('stream');
const ffmpegPath = require('ffmpeg-static');
const { createLogger } = require('../utils/logger');
const { getConfig } = require('../utils/config');

const log = createLogger('Encoder');

class PersistentEncoder {
  constructor() {
    this.pcmInputStream = null;
    this.mp3OutputStream = new PassThrough();
    this.encoderProcess = null;
    
    this.silenceInterval = null;
    this.silenceChunk = this.generateSilencePCM(50); // 50ms chunk
    this.lastPcmTime = Date.now();
  }

  /**
   * Starts the persistent ffmpeg process that never dies.
   */
  start() {
    if (this.encoderProcess) return;

    log.info('Starting persistent FFmpeg encoder...');
    const config = getConfig();
    const bitrate = config.stream.bitrate || 64;

    this.pcmInputStream = new PassThrough();

    this.encoderProcess = spawn(ffmpegPath, [
      '-f', 's16le',       // Input format: raw PCM 16-bit little endian
      '-ar', '44100',      // Input sample rate
      '-ac', '2',          // Input channels
      '-i', 'pipe:0',      // Read from stdin
      '-c:a', 'libmp3lame',
      '-b:a', `${bitrate}k`,
      '-f', 'mp3',
      '-fflags', '+nobuffer',
      '-flags', '+low_delay',
      '-flush_packets', '1',
      'pipe:1'             // Write to stdout
    ], {
      stdio: ['pipe', 'pipe', 'pipe'],
      windowsHide: true,
    });

    // Pipe the encoded MP3 data to our broadcast stream
    this.encoderProcess.stdout.pipe(this.mp3OutputStream);

    this.encoderProcess.stderr.on('data', (chunk) => {
      const msg = chunk.toString().trim();
      if (msg.toLowerCase().includes('error')) {
        log.error('FFmpeg persistent encoder:', msg);
      }
    });

    this.encoderProcess.on('error', (err) => {
      log.error('Persistent encoder error:', err.message);
    });

    this.encoderProcess.on('close', (code) => {
      log.error(`Persistent encoder died with code ${code}. Restarting...`);
      this.encoderProcess = null;
      setTimeout(() => this.start(), 1000);
    });

    // Pipe PCM PassThrough to ffmpeg stdin
    this.pcmInputStream.pipe(this.encoderProcess.stdin);

    log.success('Persistent encoder started successfully.');
    this.startSilenceFeed();
  }

  /**
   * Generates a buffer of raw PCM silence.
   */
  generateSilencePCM(durationMs = 50) {
    const sampleRate = 44100;
    const channels = 2;
    const bytesPerSample = 2;
    const numSamples = Math.floor((sampleRate * durationMs) / 1000);
    const bufferSize = numSamples * channels * bytesPerSample;
    return Buffer.alloc(bufferSize, 0);
  }

  startSilenceFeed() {
    if (this.silenceInterval) return;
    this.isSendingSilence = true;
    log.info('Started background silence feed...');

    this.silenceInterval = setInterval(() => {
      if (this.isSendingSilence && this.pcmInputStream && !this.pcmInputStream.destroyed) {
        try {
          this.pcmInputStream.write(this.silenceChunk);
        } catch (err) {}
      }
    }, 50);
  }

  stopSilenceFeed() {
    this.isSendingSilence = false;
    log.info('Stopped silence feed - real audio playing');
  }

  /**
   * Forces the silence monitor to instantly kick in.
   * Useful when transitioning between songs to avoid gap dropouts.
   */
  forceSilence() {
    this.isSendingSilence = true;
    log.info('Resuming silence feed...');
  }

  /**
   * Write raw PCM data to the encoder.
   */
  feedPCMAudio(chunk) {
    if (this.isSendingSilence) {
      this.stopSilenceFeed();
    }
    if (this.pcmInputStream && !this.pcmInputStream.destroyed) {
      return this.pcmInputStream.write(chunk);
    }
    return false;
  }
}

// Export a singleton instance
const persistentEncoder = new PersistentEncoder();
module.exports = { persistentEncoder };
