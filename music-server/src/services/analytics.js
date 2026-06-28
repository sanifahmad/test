// ─────────────────────────────────────────────────────────────
// Analytics Service — tracks server metrics with persistence
// ─────────────────────────────────────────────────────────────
const fs = require('fs');
const path = require('path');
const { createLogger } = require('../utils/logger');

const log = createLogger('Analytics');

const ANALYTICS_PATH = path.join(__dirname, '..', '..', 'data', 'analytics.json');

let _stats = {
  totalSongsPlayed: 0,
  totalSkips: 0,
  peakListeners: 0,
  currentListeners: 0,
  topSongs: {},            // { title: { count, lastPlayed, channel, url } }
  topRequesters: {},       // { username: count }
  hourlyActivity: new Array(24).fill(0),  // songs played per hour [0-23]
  listenerHistory: [],     // [{ timestamp, count }] — last 100 data points
  dailySongsPlayed: 0,
  lastResetDay: new Date().toDateString(),
  serverStartTime: Date.now(),
};

/**
 * Load analytics from disk.
 */
function load() {
  try {
    if (fs.existsSync(ANALYTICS_PATH)) {
      const data = JSON.parse(fs.readFileSync(ANALYTICS_PATH, 'utf-8'));
      _stats = { ..._stats, ...data };
      // Reset daily counter if day changed
      if (_stats.lastResetDay !== new Date().toDateString()) {
        _stats.dailySongsPlayed = 0;
        _stats.lastResetDay = new Date().toDateString();
      }
      log.info(`Loaded analytics: ${_stats.totalSongsPlayed} total songs played`);
    }
  } catch (err) {
    log.warn('Failed to load analytics, starting fresh:', err.message);
  }
}

/**
 * Save analytics to disk.
 */
function save() {
  try {
    const dir = path.dirname(ANALYTICS_PATH);
    if (!fs.existsSync(dir)) fs.mkdirSync(dir, { recursive: true });
    fs.writeFileSync(ANALYTICS_PATH, JSON.stringify(_stats, null, 2), 'utf-8');
  } catch (err) {
    log.error('Failed to save analytics:', err.message);
  }
}

/**
 * Record a song being played.
 * @param {object} song - { title, url, channel }
 * @param {string} requestedBy - Who requested it
 */
function recordSongPlayed(song, requestedBy = 'System') {
  _stats.totalSongsPlayed++;
  _stats.dailySongsPlayed++;

  // Track top songs
  const key = song.title || song.url;
  if (!_stats.topSongs[key]) {
    _stats.topSongs[key] = { count: 0, channel: song.channel, url: song.url };
  }
  _stats.topSongs[key].count++;
  _stats.topSongs[key].lastPlayed = Date.now();

  // Track top requesters
  if (!_stats.topRequesters[requestedBy]) {
    _stats.topRequesters[requestedBy] = 0;
  }
  _stats.topRequesters[requestedBy]++;

  // Track hourly activity
  const hour = new Date().getHours();
  _stats.hourlyActivity[hour]++;

  save();
}

/**
 * Record a skip event.
 */
function recordSkip() {
  _stats.totalSkips++;
  save();
}

/**
 * Update listener count and track peak.
 * @param {number} count - Current listener count
 */
function updateListenerCount(count) {
  _stats.currentListeners = count;
  if (count > _stats.peakListeners) {
    _stats.peakListeners = count;
  }

  // Add to history (keep last 200 data points)
  _stats.listenerHistory.push({
    timestamp: Date.now(),
    count,
  });
  if (_stats.listenerHistory.length > 200) {
    _stats.listenerHistory = _stats.listenerHistory.slice(-200);
  }

  // Don't save on every listener change (too frequent), save periodically
}

/**
 * Get all analytics data for the dashboard.
 */
function getAnalytics() {
  // Get top 10 songs sorted by play count
  const topSongs = Object.entries(_stats.topSongs)
    .map(([title, data]) => ({ title, ...data }))
    .sort((a, b) => b.count - a.count)
    .slice(0, 10);

  // Get top requesters
  const topRequesters = Object.entries(_stats.topRequesters)
    .map(([username, count]) => ({ username, count }))
    .sort((a, b) => b.count - a.count)
    .slice(0, 10);

  // Find peak hour
  const peakHour = _stats.hourlyActivity.indexOf(Math.max(..._stats.hourlyActivity));

  return {
    totalSongsPlayed: _stats.totalSongsPlayed,
    dailySongsPlayed: _stats.dailySongsPlayed,
    totalSkips: _stats.totalSkips,
    peakListeners: _stats.peakListeners,
    currentListeners: _stats.currentListeners,
    topSongs,
    topRequesters,
    hourlyActivity: _stats.hourlyActivity,
    peakHour,
    listenerHistory: _stats.listenerHistory.slice(-100),
    serverStartTime: _stats.serverStartTime,
    uptimeMs: Date.now() - _stats.serverStartTime,
  };
}

// Auto-save analytics periodically (every 30 seconds)
setInterval(() => save(), 30000);

// Load on init
load();

module.exports = { recordSongPlayed, recordSkip, updateListenerCount, getAnalytics, save };
