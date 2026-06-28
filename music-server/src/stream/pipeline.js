// ─────────────────────────────────────────────────────────────
// Pipeline — yt-dlp → ffmpeg audio transcoding pipeline
// ─────────────────────────────────────────────────────────────
const { spawn } = require('child_process');
const { Transform } = require('stream');
const fs = require('fs');
const path = require('path');
const ffmpegPath = require('ffmpeg-static');
const { createLogger } = require('../utils/logger');
const { getYtdlpPath } = require('../services/ytdlp');

const log = createLogger('Pipeline');


/**
 * Create a streaming pipeline for a song.
 * yt-dlp → ffmpeg → Throttle → readable stream
 *
 * @param {string} url - YouTube URL
 * @param {number} volume - Volume 0-100
 * @returns {{ stream: Transform, kill: Function, processes: { ytdlp, ffmpeg } }}
 */
function createPipeline(url, volume = 80) {
  let killed = false;

  const ytdlp = spawn(getYtdlpPath(), [
    url,
    '-f', 'bestaudio',
    '-o', '-',
    '--no-warnings',
    '--no-playlist',
    '--no-part',
    '--quiet'
  ], {
    stdio: ['ignore', 'pipe', 'pipe'],
    windowsHide: true,
  });

  const vol = (Math.max(0, Math.min(100, volume)) / 100).toFixed(2);
  const sampleRate = 44100;
  const channels = 2;
  const volumeFilter = volume !== 100 ? `volume=${vol}` : '';
  const filterArgs = volumeFilter ? ['-af', volumeFilter] : [];

  const ffmpeg = spawn(ffmpegPath, [
    '-re', // Read input at native frame rate
    '-i', 'pipe:0',
    '-f', 's16le',
    '-ar', `${sampleRate}`,
    '-ac', `${channels}`,
    ...filterArgs,
    'pipe:1',
  ], {
    stdio: ['pipe', 'pipe', 'pipe'],
    windowsHide: true,
  });

  ytdlp.stdout.pipe(ffmpeg.stdin);

  // Handle yt-dlp errors
  let ytdlpError = '';
  ytdlp.stderr.on('data', (chunk) => {
    const msg = chunk.toString().trim();
    if (msg) ytdlpError = msg;
  });

  ytdlp.on('error', (err) => {
    log.error('yt-dlp process error:', err.message);
  });

  ytdlp.on('close', (code) => {
    if (code !== 0 && code !== null) {
      log.warn(`yt-dlp exited with code ${code}`, ytdlpError);
    }
    // When yt-dlp finishes, close ffmpeg's stdin to signal end
    if (!ffmpeg.stdin.destroyed) {
      ffmpeg.stdin.end();
    }
  });

  // Handle ffmpeg errors (filter out progress info)
  ffmpeg.stderr.on('data', (chunk) => {
    const msg = chunk.toString().trim();
    // Only log actual errors, not progress lines
    if (msg.toLowerCase().includes('error') || msg.toLowerCase().includes('invalid')) {
      log.error('ffmpeg:', msg);
    }
  });

  ffmpeg.on('error', (err) => {
    log.error('ffmpeg process error:', err.message);
  });

  function kill() {
    if (killed) return;
    killed = true;
    log.stream('Killing pipeline');

    try { ytdlp.stdout.unpipe(ffmpeg.stdin); } catch { /* ignore */ }
    try { ffmpeg.stdout.removeAllListeners('data'); } catch { /* ignore */ }
    try { ffmpeg.stdout.removeAllListeners('end'); } catch { /* ignore */ }
    try { ffmpeg.stdout.removeAllListeners('error'); } catch { /* ignore */ }
    try { if (!ffmpeg.stdout.destroyed) ffmpeg.stdout.destroy(); } catch { /* ignore */ }
    try { if (!ffmpeg.stdin.destroyed) ffmpeg.stdin.destroy(); } catch { /* ignore */ }
    try { if (!ytdlp.stdout.destroyed) ytdlp.stdout.destroy(); } catch { /* ignore */ }

    const signal = process.platform === 'win32' ? 'SIGKILL' : 'SIGTERM';
    try { if (!ytdlp.killed) ytdlp.kill(signal); } catch { /* ignore */ }
    try { if (!ffmpeg.killed) ffmpeg.kill(signal); } catch { /* ignore */ }

    setTimeout(() => {
      try { if (!ytdlp.killed) ytdlp.kill('SIGKILL'); } catch { /* ignore */ }
      try { if (!ffmpeg.killed) ffmpeg.kill('SIGKILL'); } catch { /* ignore */ }
    }, 500);
  }

  return {
    stream: ffmpeg.stdout,
    kill,
    killed: () => killed,
    processes: { ytdlp, ffmpeg },
  };
}

/**
 * Generate a short chunk of MP3 silence.
 * Used to keep the stream alive when the queue is empty.
 * @returns {{ stream: Readable, kill: Function }}
 */
function createSilence() {
  const silencePath = path.resolve(__dirname, '../../silence.mp3');
  let silenceBuffer;
  try {
    silenceBuffer = fs.readFileSync(silencePath);
  } catch (err) {
    log.error('Could not load silence.mp3. Make sure the file exists.');
    silenceBuffer = Buffer.from([]);
  }

  let isKilled = false;
  let interval;

  const stream = new Readable({
    read() {} // Pushing is handled manually
  });

  const pushSilence = () => {
    if (isKilled) return;
    stream.push(silenceBuffer);
  };

  // Push 1 second of silence immediately, then every 950ms
  pushSilence();
  interval = setInterval(pushSilence, 950);

  function kill() {
    isKilled = true;
    clearInterval(interval);
    stream.push(null); // Cleanly end the stream without corrupting frames
  }

  return { stream, kill };
}

module.exports = { createPipeline, createSilence };
