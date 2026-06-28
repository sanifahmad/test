// ─────────────────────────────────────────────────────────────
// Music Server — Entry Point
// ─────────────────────────────────────────────────────────────
require('dotenv').config();
const dns = require('dns');
dns.setDefaultResultOrder('ipv4first');

const http = require('http');
const path = require('path');
const express = require('express');
const cors = require('cors');
const routes = require('./api/routes');
const { loadConfig, getConfig } = require('./utils/config');
const { createLogger } = require('./utils/logger');
const { getBroadcaster } = require('./stream/broadcaster');
const { initWebSocket, broadcast } = require('./stream/websocket');
const analytics = require('./services/analytics');

const log = createLogger('Server');

// Load configuration
loadConfig();
const config = getConfig();

// Create Express app
const app = express();

// Middleware
app.use(cors());
app.use(express.json());

// Request logging
app.use((req, res, next) => {
  // Don't log stream requests (too noisy), health checks, or favicon
  if (req.path !== '/stream' && req.path !== '/favicon.ico') {
    log.info(`${req.method} ${req.path}`);
  }
  next();
});

// Dashboard — testing UI
app.get('/dashboard', (req, res) => {
  res.sendFile(path.join(__dirname, 'dashboard.html'));
});

// Mount routes
app.use('/', routes);

// Root route — server info page
app.get('/', (req, res) => {
  const broadcaster = getBroadcaster();
  const status = broadcaster.getStatus();

  res.json({
    name: '🎵 Highrise Music Server',
    version: '1.0.0',
    status: 'running',
    stream: `http://${req.hostname}:${config.server.port}/stream`,
    dashboard: `http://${req.hostname}:${config.server.port}/dashboard`,
    websocket: `ws://${req.hostname}:${config.server.port}/ws`,
    endpoints: {
      stream: 'GET /stream',
      play: 'POST /api/play',
      queue: 'POST /api/queue',
      skip: 'POST /api/skip',
      volume: 'POST /api/volume',
      nowPlaying: 'GET /api/nowplaying',
      getQueue: 'GET /api/queue',
      removeFromQueue: 'DELETE /api/queue/:index',
      shuffle: 'POST /api/shuffle',
      loop: 'POST /api/loop',
      clear: 'POST /api/clear',
      search: 'GET /api/search?q=query',
      lyrics: 'GET /api/lyrics?q=query',
      history: 'GET /api/history',
      status: 'GET /api/status',
      analytics: 'GET /api/analytics',
      users: 'GET /api/users',
      botConfig: 'GET|POST /api/bot-config',
      permissions: 'GET|POST /api/permissions',
    },
    currentListeners: status.listeners,
    isPlaying: status.isPlaying,
  });
});

// 404 handler
app.use((req, res) => {
  res.status(404).json({ error: 'Not found' });
});

// Error handler
app.use((err, req, res, next) => {
  log.error('Unhandled error:', err.stack);
  res.status(500).json({ error: 'Internal server error' });
});

// ── Start Server with WebSocket ──
const PORT = config.server.port;
const HOST = config.server.host;

// Create HTTP server (needed for WebSocket to share the same port)
const server = http.createServer(app);

// Initialize WebSocket
initWebSocket(server);

server.listen(PORT, HOST, () => {
  log.success(`════════════════════════════════════════════════`);
  log.success(`  🎵  Highrise Music Server v1.0.0`);
  log.success(`  🌐  http://${HOST}:${PORT}`);
  log.success(`  📻  Stream: http://${HOST}:${PORT}/stream`);
  log.success(`  📡  API:    http://${HOST}:${PORT}/api/status`);
  log.success(`  🖥️  Dashboard: http://${HOST}:${PORT}/dashboard`);
  log.success(`  🔌  WebSocket: ws://${HOST}:${PORT}/ws`);
  log.success(`════════════════════════════════════════════════`);

  // Initialize the broadcaster (starts silence loop)
  const broadcaster = getBroadcaster();

  // ── Hook broadcaster events → WebSocket + Analytics ──
  broadcaster.on('songStart', (song) => {
    analytics.recordSongPlayed(song, song.requestedBy);
    broadcast('songStart', {
      title: song.title,
      url: song.url,
      channel: song.channel,
      thumbnail: song.thumbnail,
      duration: song.duration,
      requestedBy: song.requestedBy,
    });
  });

  broadcaster.on('queueEmpty', () => {
    broadcast('queueEmpty', {});
  });

  broadcaster.on('listenerConnected', ({ clientId, total }) => {
    analytics.updateListenerCount(total);
    broadcast('listenerJoin', { clientId, total });
  });

  broadcaster.on('listenerDisconnected', ({ clientId, total }) => {
    analytics.updateListenerCount(total);
    broadcast('listenerLeave', { clientId, total });
  });

  broadcaster.on('volumeChanged', (volume) => {
    broadcast('volumeChanged', { volume });
  });

  // Queue events
  broadcaster.queue.on('songAdded', ({ position, song }) => {
    broadcast('queueUpdate', { action: 'add', position, title: song.title });
  });

  broadcaster.queue.on('songRemoved', ({ index, song }) => {
    broadcast('queueUpdate', { action: 'remove', index, title: song.title });
  });

  broadcaster.queue.on('queueShuffled', () => {
    broadcast('queueUpdate', { action: 'shuffle' });
  });

  broadcaster.queue.on('queueCleared', (count) => {
    broadcast('queueUpdate', { action: 'clear', removed: count });
  });

  broadcaster.queue.on('loopChanged', (mode) => {
    broadcast('loopChanged', { mode });
  });
});

// Graceful shutdown
process.on('SIGINT', () => {
  log.warn('Shutting down...');
  analytics.save();
  process.exit(0);
});

process.on('SIGTERM', () => {
  log.warn('Shutting down...');
  analytics.save();
  process.exit(0);
});

process.on('uncaughtException', (err) => {
  log.error('Uncaught exception:', err.message);
  // Don't crash the server on uncaught exceptions
});

process.on('unhandledRejection', (reason) => {
  log.error('Unhandled rejection:', reason?.message || reason);
});
