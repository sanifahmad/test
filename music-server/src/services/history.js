// ─────────────────────────────────────────────────────────────
// History Service — tracks recently played songs with persistence
// ─────────────────────────────────────────────────────────────
const fs = require('fs');
const path = require('path');
const { createLogger } = require('../utils/logger');
const { getConfig } = require('../utils/config');

const log = createLogger('History');

const HISTORY_PATH = path.join(__dirname, '..', '..', 'data', 'history.json');

let _history = [];

/**
 * Load history from disk.
 */
function load() {
  try {
    if (fs.existsSync(HISTORY_PATH)) {
      const data = JSON.parse(fs.readFileSync(HISTORY_PATH, 'utf-8'));
      _history = Array.isArray(data) ? data : [];
      log.info(`Loaded ${_history.length} history entries`);
    }
  } catch (err) {
    log.warn('Failed to load history, starting fresh:', err.message);
    _history = [];
  }
}

/**
 * Save history to disk.
 */
function save() {
  const config = getConfig();
  if (!config.history.persistState) return;

  try {
    const dir = path.dirname(HISTORY_PATH);
    if (!fs.existsSync(dir)) fs.mkdirSync(dir, { recursive: true });
    fs.writeFileSync(HISTORY_PATH, JSON.stringify(_history, null, 2), 'utf-8');
  } catch (err) {
    log.error('Failed to save history:', err.message);
  }
}

/**
 * Add a song to history.
 * @param {object} song - Song object with url, title, duration, etc.
 * @param {string} requestedBy - Username who requested the song
 */
function addEntry(song, requestedBy = 'System') {
  const config = getConfig();
  const entry = {
    title: song.title,
    url: song.url,
    duration: song.duration,
    channel: song.channel,
    requestedBy,
    playedAt: new Date().toISOString(),
  };

  _history.unshift(entry);

  // Trim to max entries
  if (_history.length > config.history.maxEntries) {
    _history = _history.slice(0, config.history.maxEntries);
  }

  save();
  log.info(`Added to history: "${song.title}" (requested by ${requestedBy})`);
}

/**
 * Get recent history.
 * @param {number} [limit=20] - Number of entries to return
 * @returns {Array}
 */
function getRecent(limit = 20) {
  return _history.slice(0, limit);
}

/**
 * Get full history.
 * @returns {Array}
 */
function getAll() {
  return [..._history];
}

/**
 * Clear all history.
 */
function clear() {
  _history = [];
  save();
  log.info('History cleared');
}

// Load on module init
load();

module.exports = { addEntry, getRecent, getAll, clear, load };
