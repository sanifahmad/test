// ─────────────────────────────────────────────────────────────
// API Routes — Express router with auth middleware
// ─────────────────────────────────────────────────────────────
const express = require('express');
const controllers = require('./controllers');
const { getBroadcaster } = require('../stream/broadcaster');
const { createLogger } = require('../utils/logger');

const log = createLogger('Routes');
const router = express.Router();

// ── Auth Middleware ──
// Protects POST/DELETE endpoints with API key
function authMiddleware(req, res, next) {
  const apiKey = process.env.API_KEY;

  // If no API key is configured, skip auth
  if (!apiKey || apiKey === 'your-secret-api-key-change-me') {
    return next();
  }

  const providedKey =
    req.headers['x-api-key'] ||
    req.headers['authorization']?.replace('Bearer ', '') ||
    req.query.apiKey;

  if (providedKey !== apiKey) {
    log.warn(`Unauthorized request from ${req.ip}`);
    return res.status(401).json({ error: 'Unauthorized: Invalid API key' });
  }

  next();
}

// ── Stream Endpoint (no auth) ──
router.get('/stream', (req, res) => {
  const broadcaster = getBroadcaster();
  broadcaster.addListener(req, res);
});

// ── Public Read Endpoints (no auth) ──
router.get('/api/status', controllers.getStatus);
router.get('/api/nowplaying', controllers.nowPlaying);
router.get('/api/queue', controllers.getQueue);
router.get('/api/history', controllers.getHistory);
router.get('/api/analytics', controllers.getAnalytics);

// ── Protected Write Endpoints (require API key) ──
router.post('/api/play', authMiddleware, controllers.play);
router.post('/api/queue', authMiddleware, controllers.addToQueue);
router.post('/api/skip', authMiddleware, controllers.skip);
router.post('/api/volume', authMiddleware, controllers.setVolume);
router.delete('/api/queue/:index', authMiddleware, controllers.removeFromQueue);
router.post('/api/shuffle', authMiddleware, controllers.shuffle);
router.post('/api/loop', authMiddleware, controllers.loop);
router.post('/api/clear', authMiddleware, controllers.clearQueue);
router.post('/api/dedicate', authMiddleware, controllers.dedicate);

// ── Search & Lyrics (read-only, but auth'd to prevent abuse) ──
router.get('/api/search', authMiddleware, controllers.searchSongs);
router.get('/api/lyrics', authMiddleware, controllers.getLyrics);

// ── Admin Endpoints (dashboard management) ──
router.get('/api/users', controllers.getUsers);
router.get('/api/bot-config', controllers.getBotConfig);
router.post('/api/bot-config', authMiddleware, controllers.updateBotConfig);
router.get('/api/permissions', controllers.getPermissions);
router.post('/api/permissions', authMiddleware, controllers.updatePermissions);
router.get('/api/listeners', authMiddleware, controllers.getListeners);
router.get('/api/economy', authMiddleware, controllers.getEconomy);
router.post('/api/economy', authMiddleware, controllers.updateEconomy);
router.get('/api/outfits', authMiddleware, controllers.getOutfits);
router.get('/api/positions', authMiddleware, controllers.getPositions);
router.get('/api/shop', controllers.getShopItems);
router.post('/api/shop', authMiddleware, controllers.updateShopItems);

module.exports = router;
