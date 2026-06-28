// ─────────────────────────────────────────────────────────────
// Lyrics Service — fetch lyrics from Lyrics.ovh API
// ─────────────────────────────────────────────────────────────
const https = require('https');
const http = require('http');
const { createLogger } = require('../utils/logger');

const log = createLogger('Lyrics');

const LYRICS_API = 'https://api.lyrics.ovh/v1';

/**
 * Fetch lyrics for a song.
 * @param {string} query - Song query (e.g., "Artist - Song Title" or just "Song Title")
 * @returns {Promise<{lyrics: string, artist: string, title: string} | null>}
 */
async function fetchLyrics(query) {
  log.info(`Fetching lyrics: "${query}"`);

  // Try to split into artist - title
  let artist = '';
  let title = query;

  if (query.includes(' - ')) {
    const parts = query.split(' - ');
    artist = parts[0].trim();
    title = parts.slice(1).join(' - ').trim();
  } else if (query.includes(' by ')) {
    const parts = query.split(' by ');
    title = parts[0].trim();
    artist = parts.slice(1).join(' by ').trim();
  }

  // Clean up common YouTube title noise
  title = cleanTitle(title);
  artist = cleanTitle(artist);

  if (!artist) {
    // If no artist, try the whole query as title with empty artist
    artist = title;
  }

  try {
    const url = `${LYRICS_API}/${encodeURIComponent(artist)}/${encodeURIComponent(title)}`;
    const data = await httpGet(url);
    const parsed = JSON.parse(data);

    if (parsed.lyrics) {
      log.success(`Found lyrics for "${artist} - ${title}"`);
      return {
        lyrics: parsed.lyrics.trim(),
        artist,
        title,
      };
    }

    log.warn(`No lyrics found for "${artist} - ${title}"`);
    return null;
  } catch (err) {
    log.error(`Lyrics fetch failed: ${err.message}`);
    return null;
  }
}

/**
 * Clean up common YouTube title artifacts
 */
function cleanTitle(str) {
  return str
    .replace(/\(Official\s*(Music\s*)?Video\)/gi, '')
    .replace(/\(Official\s*Audio\)/gi, '')
    .replace(/\(Lyric\s*Video\)/gi, '')
    .replace(/\(Lyrics?\)/gi, '')
    .replace(/\[Official\s*(Music\s*)?Video\]/gi, '')
    .replace(/\[Official\s*Audio\]/gi, '')
    .replace(/\[Lyric\s*Video\]/gi, '')
    .replace(/\[Lyrics?\]/gi, '')
    .replace(/\(HD\)/gi, '')
    .replace(/\(HQ\)/gi, '')
    .replace(/\|.*/g, '')
    .replace(/ft\.?\s*.*/gi, '')
    .replace(/feat\.?\s*.*/gi, '')
    .replace(/\s{2,}/g, ' ')
    .trim();
}

/**
 * Simple HTTPS GET request
 */
function httpGet(url) {
  return new Promise((resolve, reject) => {
    const client = url.startsWith('https') ? https : http;
    const req = client.get(url, { timeout: 10000 }, (res) => {
      if (res.statusCode >= 300 && res.statusCode < 400 && res.headers.location) {
        // Follow redirect
        return httpGet(res.headers.location).then(resolve).catch(reject);
      }

      if (res.statusCode !== 200) {
        return reject(new Error(`HTTP ${res.statusCode}`));
      }

      let body = '';
      res.on('data', (chunk) => { body += chunk; });
      res.on('end', () => resolve(body));
      res.on('error', reject);
    });

    req.on('error', reject);
    req.on('timeout', () => {
      req.destroy();
      reject(new Error('Request timed out'));
    });
  });
}

module.exports = { fetchLyrics, cleanTitle };
