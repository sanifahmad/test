// ─────────────────────────────────────────────────────────────
// WebSocket Server — real-time event broadcasting to dashboards
// ─────────────────────────────────────────────────────────────
const { WebSocketServer } = require('ws');
const { createLogger } = require('../utils/logger');

const log = createLogger('WebSocket');

let _wss = null;

/**
 * Initialize WebSocket server on the given HTTP server.
 * @param {http.Server} server - The HTTP server instance
 */
function initWebSocket(server) {
  _wss = new WebSocketServer({ server, path: '/ws' });

  _wss.on('connection', (ws, req) => {
    const ip = req.socket.remoteAddress;
    log.info(`Dashboard connected from ${ip} (total: ${_wss.clients.size})`);

    // Send welcome message
    ws.send(JSON.stringify({
      type: 'welcome',
      timestamp: Date.now(),
      message: 'Connected to Highrise Music Server',
    }));

    ws.on('close', () => {
      log.info(`Dashboard disconnected (total: ${_wss.clients.size})`);
    });

    ws.on('error', (err) => {
      log.error('WebSocket error:', err.message);
    });
  });

  log.success(`WebSocket server ready on /ws`);
  return _wss;
}

/**
 * Broadcast an event to all connected dashboard clients.
 * @param {string} type - Event type (e.g., 'songStart', 'skip', 'listenerJoin')
 * @param {object} data - Event payload
 */
function broadcast(type, data = {}) {
  if (!_wss) return;

  const message = JSON.stringify({
    type,
    timestamp: Date.now(),
    data,
  });

  let sent = 0;
  for (const client of _wss.clients) {
    if (client.readyState === 1) { // WebSocket.OPEN
      client.send(message);
      sent++;
    }
  }

  if (sent > 0) {
    log.info(`Broadcast "${type}" to ${sent} dashboard(s)`);
  }
}

/**
 * Get the number of connected dashboard clients.
 */
function getDashboardCount() {
  return _wss ? _wss.clients.size : 0;
}

module.exports = { initWebSocket, broadcast, getDashboardCount };
