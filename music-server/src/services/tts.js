// ─────────────────────────────────────────────────────────────
// TTS Service — Text-to-Speech using Google Translate TTS
// Generates MP3 audio buffers from text for song announcements
// ─────────────────────────────────────────────────────────────
const https = require('https');
const http = require('http');
const { spawn } = require('child_process');
const ffmpegStatic = require('ffmpeg-static');
const { getConfig } = require('../utils/config');
const { createLogger } = require('../utils/logger');

const log = createLogger('TTS');

// Google Translate TTS has a ~200 char limit per request
const MAX_TEXT_LENGTH = 200;

/**
 * Generate TTS audio (MP3 buffer) from text using Google Translate.
 * @param {string} text - Text to speak
 * @param {string} lang - Language code (default: 'en')
 * @returns {Promise<Buffer|null>} MP3 audio buffer, or null on failure
 */
async function generateTTS(text, lang = 'en') {
  return null; // TTS Temporarily Disabled

  if (!text || text.trim().length === 0) return null;

  // Truncate to Google's limit
  const safeText = text.substring(0, MAX_TEXT_LENGTH);

  const encodedText = encodeURIComponent(safeText);
  const url = `https://translate.google.com/translate_tts?ie=UTF-8&q=${encodedText}&tl=${lang}&client=tw-ob&ttsspeed=1`;

  log.info(`Generating TTS: "${safeText.substring(0, 60)}..."`);

  try {
    const rawBuffer = await fetchBuffer(url);
    if (rawBuffer && rawBuffer.length > 0) {
      log.info(`Raw TTS generated: ${rawBuffer.length} bytes. Formatting...`);
      const formattedBuffer = await formatTTSBuffer(rawBuffer);
      log.success(`TTS formatted successfully: ${formattedBuffer.length} bytes`);
      return formattedBuffer;
    }
    log.warn('TTS returned empty buffer');
    return null;
  } catch (err) {
    log.error(`TTS failed: ${err.message}`);
    return null;
  }
}

/**
 * Generate a "Now Playing" announcement.
 * @param {string} title - Song title
 * @param {string} requestedBy - Who requested it
 * @returns {Promise<Buffer|null>}
 */
async function announceSong(title, requestedBy) {
  // Clean the title for speech (remove brackets, special chars)
  const cleanTitle = title
    .replace(/\[.*?\]/g, '')
    .replace(/\(.*?\)/g, '')
    .replace(/\|/g, '')
    .replace(/official\s*(music\s*)?video/gi, '')
    .replace(/lyrics?\s*video/gi, '')
    .replace(/HD|HQ|4K|MV/gi, '')
    .trim();

  let text;
  if (requestedBy && requestedBy !== 'System' && requestedBy !== 'Unknown') {
    text = `Now playing, ${cleanTitle}, requested by ${requestedBy}`;
  } else {
    text = `Now playing, ${cleanTitle}`;
  }

  return generateTTS(text);
}

/**
 * Generate a dedication announcement.
 * @param {string} songTitle - Current song title
 * @param {string} dedicatedTo - Person it's dedicated to
 * @param {string} dedicatedBy - Person who dedicated it
 * @returns {Promise<Buffer|null>}
 */
async function announceDedication(songTitle, dedicatedTo, dedicatedBy) {
  const cleanTitle = songTitle
    .replace(/\[.*?\]/g, '')
    .replace(/\(.*?\)/g, '')
    .replace(/\|/g, '')
    .trim();

  const text = `This song, ${cleanTitle}, is dedicated to ${dedicatedTo}, by ${dedicatedBy}`;
  return generateTTS(text);
}

/**
 * Fetch a URL and return the response body as a Buffer.
 * Follows redirects (up to 3).
 */
function fetchBuffer(url, redirects = 0) {
  if (redirects > 3) return Promise.reject(new Error('Too many redirects'));

  return new Promise((resolve, reject) => {
    const client = url.startsWith('https') ? https : http;

    const req = client.get(url, {
      headers: {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
        'Referer': 'https://translate.google.com/',
      },
    }, (res) => {
      // Follow redirects
      if (res.statusCode >= 300 && res.statusCode < 400 && res.headers.location) {
        return resolve(fetchBuffer(res.headers.location, redirects + 1));
      }

      if (res.statusCode !== 200) {
        res.resume();
        return reject(new Error(`HTTP ${res.statusCode}`));
      }

      const chunks = [];
      res.on('data', (chunk) => chunks.push(chunk));
      res.on('end', () => resolve(Buffer.concat(chunks)));
      res.on('error', reject);
    });

    req.on('error', reject);
    req.setTimeout(5000, () => {
      req.destroy();
      reject(new Error('TTS request timed out'));
    });
  });
}

/**
 * Transcode the raw TTS MP3 to match the global stream configuration.
 * This prevents clients from crashing when the MP3 format abruptly changes.
 */
function formatTTSBuffer(inputBuffer) {
  return new Promise((resolve, reject) => {
    const config = getConfig();
    const args = [
      '-i', 'pipe:0',
      '-f', 's16le',
      '-ar', '44100',
      '-ac', '2',
      'pipe:1'
    ];

    const ffmpeg = spawn(ffmpegStatic, args);
    const chunks = [];

    ffmpeg.stdout.on('data', chunk => chunks.push(chunk));
    ffmpeg.stdout.on('end', () => resolve(Buffer.concat(chunks)));
    
    ffmpeg.on('error', reject);
    ffmpeg.stderr.on('data', () => {}); // Ignore stderr (logs)

    ffmpeg.stdin.write(inputBuffer);
    ffmpeg.stdin.end();
  });
}

module.exports = { generateTTS, announceSong, announceDedication };
