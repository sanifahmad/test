// ─────────────────────────────────────────────────────────────
// yt-dlp Service — search YouTube & extract audio metadata
// ─────────────────────────────────────────────────────────────
const { spawn, execFile } = require('child_process');
const { createLogger } = require('../utils/logger');
const { getConfig } = require('../utils/config');
const yts = require('yt-search');

const log = createLogger('yt-dlp');

/**
 * Get the yt-dlp binary path.
 * Uses YTDLP_PATH env var if set, otherwise assumes it's on PATH.
 */
const path = require('path');
function getYtdlpPath() {
  return process.env.YTDLP_PATH || path.resolve(__dirname, '../../yt-dlp.exe');
}

/**
 * Search YouTube for a query string.
 * @param {string} query - The search query
 * @param {number} [maxResults] - Max results to return
 * @returns {Promise<Array<{url: string, title: string, duration: number, thumbnail: string, channel: string}>>}
 */
async function search(query, maxResults = null) {
  const config = getConfig();
  const max = maxResults || config.search.maxResults || 5;

  log.info(`Searching YouTube (fast): "${query}" (max: ${max})`);

  try {
    const r = await yts(query);
    const videos = r.videos.slice(0, max);
    
    if (!videos.length) {
      log.warn(`No results found for "${query}"`);
      return [];
    }

    const results = videos.map(v => ({
      url: v.url,
      title: v.title,
      duration: v.seconds,
      thumbnail: v.thumbnail || v.image,
      channel: v.author?.name || 'Unknown',
    }));

    log.success(`Found ${results.length} results for "${query}" (lightning fast)`);
    return results;
  } catch (err) {
    log.error('Fast search failed:', err.message);
    throw new Error('Search failed');
  }
}

/**
 * Get detailed info for a single video URL.
 * @param {string} url - YouTube video URL
 * @returns {Promise<{url: string, title: string, duration: number, thumbnail: string, channel: string}>}
 */
async function getInfo(url) {
  log.info(`Getting info: ${url}`);

  return new Promise((resolve, reject) => {
    const args = [
      url,
      '--dump-json',
      '--no-warnings',
      '--skip-download',
      '--no-playlist',
    ];

    const proc = spawn(getYtdlpPath(), args, {
      stdio: ['ignore', 'pipe', 'pipe'],
    });

    let stdout = '';
    let stderr = '';

    proc.stdout.on('data', (chunk) => { stdout += chunk.toString(); });
    proc.stderr.on('data', (chunk) => { stderr += chunk.toString(); });

    proc.on('close', (code) => {
      if (code !== 0) {
        log.error(`getInfo failed (code ${code}):`, stderr.trim());
        return reject(new Error(`yt-dlp info failed: ${stderr.trim()}`));
      }

      try {
        const data = JSON.parse(stdout.trim());
        const info = {
          url: data.webpage_url || url,
          title: data.title || 'Unknown Title',
          duration: data.duration || 0,
          thumbnail: data.thumbnail || data.thumbnails?.[0]?.url || '',
          channel: data.channel || data.uploader || 'Unknown',
        };
        log.success(`Info: "${info.title}" (${formatDuration(info.duration)})`);
        resolve(info);
      } catch (err) {
        log.error('Failed to parse video info:', err.message);
        reject(new Error('Failed to parse yt-dlp info'));
      }
    });

    proc.on('error', (err) => {
      log.error('Failed to spawn yt-dlp:', err.message);
      reject(new Error(`Failed to run yt-dlp: ${err.message}`));
    });
  });
}

/**
 * Resolve a query to a song object. Handles both URLs and search terms.
 * @param {string} query - YouTube URL or search query
 * @returns {Promise<{url: string, title: string, duration: number, thumbnail: string, channel: string}>}
 */
async function resolve(query) {
  // Check if it's a URL
  if (query.match(/^https?:\/\//i) || query.match(/^(youtube\.com|youtu\.be)/i)) {
    return getInfo(query);
  }

  // Otherwise, search and return first result without double-fetching info
  const results = await search(query, 1);
  if (results.length === 0) {
    throw new Error(`No results found for: "${query}"`);
  }

  // yt-search already gives us full info (title, url, duration), so we don't need to call getInfo!
  return results[0];
}

/**
 * Format seconds into MM:SS or HH:MM:SS
 */
function formatDuration(seconds) {
  if (!seconds || seconds <= 0) return '0:00';
  const h = Math.floor(seconds / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  const s = Math.floor(seconds % 60);
  if (h > 0) {
    return `${h}:${m.toString().padStart(2, '0')}:${s.toString().padStart(2, '0')}`;
  }
  return `${m}:${s.toString().padStart(2, '0')}`;
}

module.exports = { search, getInfo, resolve, getYtdlpPath, formatDuration };
