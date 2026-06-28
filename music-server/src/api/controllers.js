// ─────────────────────────────────────────────────────────────
// API Controllers — request handlers for all endpoints
// ─────────────────────────────────────────────────────────────
const fs = require('fs');
const path = require('path');
const { getBroadcaster } = require('../stream/broadcaster');
const ytdlp = require('../services/ytdlp');
const lyrics = require('../services/lyrics');
const history = require('../services/history');
const analytics = require('../services/analytics');
const { createLogger } = require('../utils/logger');

const log = createLogger('API');

const BOT_DIR = path.resolve(__dirname, '..', '..', '..', 'highrise-bot');
const USERS_PATH = path.join(BOT_DIR, 'users.json');
const BOT_CONFIG_PATH = path.join(BOT_DIR, 'config', 'bot_config.json');
const PERMISSIONS_PATH = path.join(BOT_DIR, 'config', 'permissions.json');
const ECONOMY_PATH = path.join(BOT_DIR, 'data', 'balances.json');
const OUTFITS_DIR = path.join(BOT_DIR, 'data', 'outfits');
const POSITIONS_DIR = path.join(BOT_DIR, 'data', 'positions');
const SHOP_ITEMS_PATH = path.join(BOT_DIR, 'data', 'shop_items.json');

/**
 * POST /api/play
 * Body: { query: "song name or URL", requestedBy: "username" }
 */
async function play(req, res) {
  try {
    const { query, requestedBy = 'Unknown' } = req.body;
    if (!query) {
      return res.status(400).json({ error: 'Missing "query" field' });
    }

    log.info(`Play request: "${query}" by ${requestedBy}`);

    const broadcaster = getBroadcaster();

    // If query is a number, treat as a queue index
    const idx = parseInt(query, 10);
    if (!isNaN(idx) && idx > 0) {
      const state = broadcaster.queue.getState();
      if (idx <= state.songs.length) {
        const songToPlay = state.songs[idx - 1];
        // Remove it from the queue before playing so it doesn't play twice
        broadcaster.queue.remove(idx);
        broadcaster.playNow(songToPlay, requestedBy);
        return res.json({
          status: 'playing',
          song: {
            title: songToPlay.title,
            url: songToPlay.url,
            duration: songToPlay.duration,
            durationFormatted: ytdlp.formatDuration(songToPlay.duration),
            channel: songToPlay.channel,
            thumbnail: songToPlay.thumbnail,
            requestedBy,
          },
        });
      }
    }

    // Resolve the query to a song
    const song = await ytdlp.resolve(query);

    // If nothing is playing, play immediately
    if (!broadcaster.isPlaying || broadcaster.isSilence) {
      broadcaster.playNow(song, requestedBy);
      return res.json({
        status: 'playing',
        song: {
          title: song.title,
          url: song.url,
          duration: song.duration,
          durationFormatted: ytdlp.formatDuration(song.duration),
          channel: song.channel,
          thumbnail: song.thumbnail,
          requestedBy,
        },
      });
    }

    // Otherwise, add to queue
    const { position } = broadcaster.queue.add(song, requestedBy);
    return res.json({
      status: 'queued',
      position,
      song: {
        title: song.title,
        url: song.url,
        duration: song.duration,
        durationFormatted: ytdlp.formatDuration(song.duration),
        channel: song.channel,
        thumbnail: song.thumbnail,
        requestedBy,
      },
    });
  } catch (err) {
    log.error('Play error:', err.message);
    return res.status(500).json({ error: err.message });
  }
}

/**
 * POST /api/queue
 * Body: { query: "song name or URL", requestedBy: "username" }
 */
async function addToQueue(req, res) {
  try {
    const { query, requestedBy = 'Unknown' } = req.body;
    if (!query) {
      return res.status(400).json({ error: 'Missing "query" field' });
    }

    log.info(`Queue request: "${query}" by ${requestedBy}`);

    const song = await ytdlp.resolve(query);
    const broadcaster = getBroadcaster();

    // If nothing is playing, play immediately instead of queueing
    if (!broadcaster.isPlaying || broadcaster.isSilence) {
      broadcaster.playNow(song, requestedBy);
      return res.json({
        status: 'playing',
        message: 'Queue was empty, playing immediately',
        song: {
          title: song.title,
          url: song.url,
          duration: song.duration,
          durationFormatted: ytdlp.formatDuration(song.duration),
          channel: song.channel,
          thumbnail: song.thumbnail,
          requestedBy,
        },
      });
    }

    const { position } = broadcaster.queue.add(song, requestedBy);
    return res.json({
      status: 'queued',
      position,
      song: {
        title: song.title,
        url: song.url,
        duration: song.duration,
        durationFormatted: ytdlp.formatDuration(song.duration),
        channel: song.channel,
        thumbnail: song.thumbnail,
        requestedBy,
      },
    });
  } catch (err) {
    log.error('Queue error:', err.message);
    return res.status(500).json({ error: err.message });
  }
}

/**
 * POST /api/skip
 */
function skip(req, res) {
  try {
    const broadcaster = getBroadcaster();
    const skippedSong = broadcaster.currentSong;
    const nextSong = broadcaster.skip();

    log.info(`Skip: "${skippedSong?.title || 'nothing'}"`);

    return res.json({
      status: 'skipped',
      skipped: skippedSong
        ? {
            title: skippedSong.title,
            url: skippedSong.url,
          }
        : null,
      nowPlaying: nextSong
        ? {
            title: nextSong.title,
            url: nextSong.url,
            duration: nextSong.duration,
            durationFormatted: ytdlp.formatDuration(nextSong.duration),
          }
        : null,
    });
  } catch (err) {
    log.error('Skip error:', err.message);
    return res.status(500).json({ error: err.message });
  }
}

/**
 * POST /api/volume
 * Body: { volume: 80 }
 */
function setVolume(req, res) {
  try {
    const { volume } = req.body;
    if (volume === undefined || volume === null) {
      return res.status(400).json({ error: 'Missing "volume" field' });
    }

    const vol = parseInt(volume, 10);
    if (isNaN(vol) || vol < 0 || vol > 100) {
      return res.status(400).json({ error: 'Volume must be 0-100' });
    }

    const broadcaster = getBroadcaster();
    broadcaster.setVolume(vol);

    log.info(`Volume set: ${vol}%`);
    return res.json({ status: 'ok', volume: vol });
  } catch (err) {
    log.error('Volume error:', err.message);
    return res.status(500).json({ error: err.message });
  }
}

/**
 * GET /api/nowplaying
 */
function nowPlaying(req, res) {
  try {
    const broadcaster = getBroadcaster();
    const status = broadcaster.getStatus();

    if (!status.currentSong) {
      return res.json({
        isPlaying: false,
        song: null,
        message: 'Nothing is playing',
      });
    }

    return res.json({
      isPlaying: status.isPlaying,
      isSilence: status.isSilence,
      song: {
        title: status.currentSong.title,
        url: status.currentSong.url,
        duration: status.currentSong.duration,
        durationFormatted: ytdlp.formatDuration(status.currentSong.duration),
        channel: status.currentSong.channel,
        thumbnail: status.currentSong.thumbnail,
        requestedBy: status.currentSong.requestedBy,
      },
      elapsed: status.elapsed,
      elapsedFormatted: ytdlp.formatDuration(status.elapsed),
      volume: status.volume,
    });
  } catch (err) {
    log.error('NowPlaying error:', err.message);
    return res.status(500).json({ error: err.message });
  }
}

/**
 * GET /api/queue
 */
function getQueue(req, res) {
  try {
    const broadcaster = getBroadcaster();
    const state = broadcaster.queue.getState();

    return res.json({
      currentSong: state.currentSong
        ? {
            title: state.currentSong.title,
            url: state.currentSong.url,
            duration: state.currentSong.duration,
            durationFormatted: ytdlp.formatDuration(state.currentSong.duration),
            requestedBy: state.currentSong.requestedBy,
          }
        : null,
      queue: state.songs.map((s, i) => ({
        position: i + 1,
        title: s.title,
        url: s.url,
        duration: s.duration,
        durationFormatted: ytdlp.formatDuration(s.duration),
        channel: s.channel,
        requestedBy: s.requestedBy,
      })),
      length: state.length,
      loopMode: state.loopMode,
    });
  } catch (err) {
    log.error('GetQueue error:', err.message);
    return res.status(500).json({ error: err.message });
  }
}

/**
 * DELETE /api/queue/:index
 */
function removeFromQueue(req, res) {
  try {
    const index = parseInt(req.params.index, 10);
    if (isNaN(index) || index < 1) {
      return res.status(400).json({ error: 'Invalid index (must be >= 1)' });
    }

    const broadcaster = getBroadcaster();
    const removed = broadcaster.queue.remove(index);

    log.info(`Removed #${index}: "${removed.title}"`);
    return res.json({
      status: 'removed',
      removed: {
        title: removed.title,
        url: removed.url,
        position: index,
      },
      queueLength: broadcaster.queue.length,
    });
  } catch (err) {
    log.error('Remove error:', err.message);
    return res.status(400).json({ error: err.message });
  }
}

/**
 * POST /api/shuffle
 */
function shuffle(req, res) {
  try {
    const broadcaster = getBroadcaster();
    broadcaster.queue.shuffle();

    log.info('Queue shuffled');
    return res.json({
      status: 'shuffled',
      queueLength: broadcaster.queue.length,
    });
  } catch (err) {
    log.error('Shuffle error:', err.message);
    return res.status(500).json({ error: err.message });
  }
}

/**
 * POST /api/loop
 * Body: { mode: "off" | "single" | "queue" } (optional — cycles if no mode given)
 */
function loop(req, res) {
  try {
    const broadcaster = getBroadcaster();
    let newMode;

    if (req.body.mode) {
      newMode = broadcaster.queue.setLoop(req.body.mode);
    } else {
      newMode = broadcaster.queue.cycleLoop();
    }

    log.info(`Loop mode: ${newMode}`);
    return res.json({ status: 'ok', loopMode: newMode });
  } catch (err) {
    log.error('Loop error:', err.message);
    return res.status(400).json({ error: err.message });
  }
}

/**
 * POST /api/clear
 */
function clearQueue(req, res) {
  try {
    const broadcaster = getBroadcaster();
    const count = broadcaster.queue.clear();

    log.info(`Queue cleared: ${count} songs removed`);
    return res.json({ status: 'cleared', removed: count });
  } catch (err) {
    log.error('Clear error:', err.message);
    return res.status(500).json({ error: err.message });
  }
}

/**
 * GET /api/search?q=query
 */
async function searchSongs(req, res) {
  try {
    const query = req.query.q;
    if (!query) {
      return res.status(400).json({ error: 'Missing "q" query parameter' });
    }

    const results = await ytdlp.search(query);
    return res.json({
      query,
      results: results.map((r, i) => ({
        index: i + 1,
        title: r.title,
        url: r.url,
        duration: r.duration,
        durationFormatted: ytdlp.formatDuration(r.duration),
        channel: r.channel,
        thumbnail: r.thumbnail,
      })),
    });
  } catch (err) {
    log.error('Search error:', err.message);
    return res.status(500).json({ error: err.message });
  }
}

/**
 * GET /api/lyrics?q=query
 */
async function getLyrics(req, res) {
  try {
    const query = req.query.q;
    if (!query) {
      // If no query, try current song
      const broadcaster = getBroadcaster();
      if (broadcaster.currentSong) {
        const result = await lyrics.fetchLyrics(broadcaster.currentSong.title);
        if (result) {
          return res.json(result);
        }
        return res.status(404).json({ error: 'No lyrics found for current song' });
      }
      return res.status(400).json({ error: 'Missing "q" query parameter and nothing is playing' });
    }

    const result = await lyrics.fetchLyrics(query);
    if (result) {
      return res.json(result);
    }
    return res.status(404).json({ error: `No lyrics found for "${query}"` });
  } catch (err) {
    log.error('Lyrics error:', err.message);
    return res.status(500).json({ error: err.message });
  }
}

/**
 * GET /api/history
 */
function getHistory(req, res) {
  try {
    const limit = parseInt(req.query.limit, 10) || 20;
    const entries = history.getRecent(limit);

    return res.json({
      entries: entries.map((e, i) => ({
        index: i + 1,
        title: e.title,
        url: e.url,
        duration: e.duration,
        durationFormatted: ytdlp.formatDuration(e.duration),
        channel: e.channel,
        requestedBy: e.requestedBy,
        playedAt: e.playedAt,
      })),
      total: entries.length,
    });
  } catch (err) {
    log.error('History error:', err.message);
    return res.status(500).json({ error: err.message });
  }
}

/**
 * GET /api/status
 */
function getStatus(req, res) {
  try {
    const broadcaster = getBroadcaster();
    const status = broadcaster.getStatus();

    return res.json({
      server: 'Highrise Music Server',
      version: '1.0.0',
      uptime: Math.floor(status.uptime),
      isPlaying: status.isPlaying,
      isSilence: status.isSilence,
      volume: status.volume,
      listeners: status.listeners,
      currentSong: status.currentSong
        ? {
            title: status.currentSong.title,
            elapsed: status.elapsed,
            elapsedFormatted: ytdlp.formatDuration(status.elapsed),
            duration: status.currentSong.duration,
            durationFormatted: ytdlp.formatDuration(status.currentSong.duration),
          }
        : null,
      queue: {
        length: status.queue.length,
        loopMode: status.queue.loopMode,
      },
    });
  } catch (err) {
    log.error('Status error:', err.message);
    return res.status(500).json({ error: err.message });
  }
}

/**
 * GET /api/analytics
 */
function getAnalytics(req, res) {
  try {
    const data = analytics.getAnalytics();
    return res.json(data);
  } catch (err) {
    log.error('Analytics error:', err.message);
    return res.status(500).json({ error: err.message });
  }
}

/**
 * GET /api/users — reads bot user list
 */
function getUsers(req, res) {
  try {
    let users = [];
    if (fs.existsSync(USERS_PATH)) {
      users = JSON.parse(fs.readFileSync(USERS_PATH, 'utf-8'));
    }

    // Also load roles from permissions
    let permissions = { roles: {} };
    if (fs.existsSync(PERMISSIONS_PATH)) {
      permissions = JSON.parse(fs.readFileSync(PERMISSIONS_PATH, 'utf-8'));
    }

    // Merge user list with their roles
    const enrichedUsers = users.map(u => {
      let role = permissions.default_role || 'user';
      for (const [roleName, userIds] of Object.entries(permissions.roles || {})) {
        if (Array.isArray(userIds) && userIds.includes(u.id)) {
          role = roleName;
          break;
        }
      }
      return { ...u, role };
    });

    return res.json({ users: enrichedUsers });
  } catch (err) {
    log.error('Users error:', err.message);
    return res.status(500).json({ error: err.message });
  }
}

/**
 * GET /api/bot-config
 */
function getBotConfig(req, res) {
  try {
    let config = {};
    if (fs.existsSync(BOT_CONFIG_PATH)) {
      config = JSON.parse(fs.readFileSync(BOT_CONFIG_PATH, 'utf-8'));
    }
    return res.json(config);
  } catch (err) {
    log.error('BotConfig read error:', err.message);
    return res.status(500).json({ error: err.message });
  }
}

/**
 * POST /api/bot-config — update bot config
 */
function updateBotConfig(req, res) {
  try {
    let existing = {};
    if (fs.existsSync(BOT_CONFIG_PATH)) {
      existing = JSON.parse(fs.readFileSync(BOT_CONFIG_PATH, 'utf-8'));
    }

    const updated = { ...existing, ...req.body };
    fs.writeFileSync(BOT_CONFIG_PATH, JSON.stringify(updated, null, 2), 'utf-8');

    log.info('Bot config updated from dashboard');
    return res.json({ status: 'ok', config: updated });
  } catch (err) {
    log.error('BotConfig write error:', err.message);
    return res.status(500).json({ error: err.message });
  }
}

/**
 * GET /api/permissions
 */
function getPermissions(req, res) {
  try {
    let perms = {};
    if (fs.existsSync(PERMISSIONS_PATH)) {
      perms = JSON.parse(fs.readFileSync(PERMISSIONS_PATH, 'utf-8'));
    }
    return res.json(perms);
  } catch (err) {
    log.error('Permissions read error:', err.message);
    return res.status(500).json({ error: err.message });
  }
}

/**
 * GET /api/economy
 */
function getEconomy(req, res) {
  try {
    let balances = {};
    if (fs.existsSync(ECONOMY_PATH)) {
      balances = JSON.parse(fs.readFileSync(ECONOMY_PATH, 'utf-8'));
    }
    return res.json(balances);
  } catch (err) {
    log.error('Economy read error:', err.message);
    return res.status(500).json({ error: err.message });
  }
}

/**
 * POST /api/economy
 * Body: { userId, amount, action: 'add' | 'remove' | 'set' }
 */
function updateEconomy(req, res) {
  try {
    const { userId, amount, action } = req.body;
    if (!userId || amount === undefined || !action) {
      return res.status(400).json({ error: 'Missing required fields' });
    }

    let balances = {};
    if (fs.existsSync(ECONOMY_PATH)) {
      balances = JSON.parse(fs.readFileSync(ECONOMY_PATH, 'utf-8'));
    }

    const current = balances[userId] || 0;
    let newBalance = current;

    if (action === 'add') newBalance += Number(amount);
    else if (action === 'remove') newBalance = Math.max(0, newBalance - Number(amount));
    else if (action === 'set') newBalance = Math.max(0, Number(amount));

    balances[userId] = newBalance;
    
    // Create dir if needed
    if (!fs.existsSync(path.dirname(ECONOMY_PATH))) {
      fs.mkdirSync(path.dirname(ECONOMY_PATH), { recursive: true });
    }
    fs.writeFileSync(ECONOMY_PATH, JSON.stringify(balances, null, 4), 'utf-8');

    log.info(`Economy updated: ${userId} balance is now ${newBalance}`);
    return res.json({ status: 'ok', userId, balance: newBalance });
  } catch (err) {
    log.error('Economy update error:', err.message);
    return res.status(500).json({ error: err.message });
  }
}

/**
 * GET /api/outfits
 */
function getOutfits(req, res) {
  try {
    const outfits = {};
    if (fs.existsSync(OUTFITS_DIR)) {
      const files = fs.readdirSync(OUTFITS_DIR).filter(f => f.endsWith('.json'));
      for (const file of files) {
        const name = file.replace('.json', '');
        const data = JSON.parse(fs.readFileSync(path.join(OUTFITS_DIR, file), 'utf-8'));
        outfits[name] = data;
      }
    }
    return res.json({ outfits });
  } catch (err) {
    log.error('Outfits error:', err.message);
    return res.status(500).json({ error: err.message });
  }
}

/**
 * GET /api/positions
 */
function getPositions(req, res) {
  try {
    const positions = {};
    if (fs.existsSync(POSITIONS_DIR)) {
      const files = fs.readdirSync(POSITIONS_DIR).filter(f => f.endsWith('.json'));
      for (const file of files) {
        const name = file.replace('.json', '');
        const data = JSON.parse(fs.readFileSync(path.join(POSITIONS_DIR, file), 'utf-8'));
        positions[name] = data;
      }
    }
    return res.json({ positions });
  } catch (err) {
    log.error('Positions error:', err.message);
    return res.status(500).json({ error: err.message });
  }
}

/**
 * GET /api/shop
 */
function getShopItems(req, res) {
  try {
    // Read from JSON file if it exists (editable from dashboard in future)
    if (fs.existsSync(SHOP_ITEMS_PATH)) {
      const data = JSON.parse(fs.readFileSync(SHOP_ITEMS_PATH, 'utf-8'));
      return res.json({ items: data });
    }
    // Fallback hardcoded items matching shop.py
    const items = [
      { id: 'skip',   name: 'Instant Skip',   cost: 200,  icon: '⏭️', desc: 'Instantly force-skips the current song.' },
      { id: 'emote1', name: 'Epic Dance',      cost: 100,  icon: '🕺', desc: 'Makes the bot do an epic dance emote.' },
      { id: 'emote2', name: 'Macarena',        cost: 100,  icon: '💃', desc: 'Makes the bot do the Macarena.' },
      { id: 'vip',    name: 'Temporary VIP',   cost: 1000, icon: '⭐', desc: 'Get VIP status for this session.' },
    ];
    return res.json({ items });
  } catch (err) {
    log.error('Shop items error:', err.message);
    return res.status(500).json({ error: err.message });
  }
}

/**
 * POST /api/shop — update shop items
 */
function updateShopItems(req, res) {
  try {
    const items = req.body.items;
    if (!Array.isArray(items)) {
      return res.status(400).json({ error: 'Expected items array' });
    }
    
    // Create dir if needed
    if (!fs.existsSync(path.dirname(SHOP_ITEMS_PATH))) {
      fs.mkdirSync(path.dirname(SHOP_ITEMS_PATH), { recursive: true });
    }
    
    fs.writeFileSync(SHOP_ITEMS_PATH, JSON.stringify(items, null, 2), 'utf-8');
    log.info('Shop items updated from dashboard');
    return res.json({ status: 'ok', items });
  } catch (err) {
    log.error('Shop items write error:', err.message);
    return res.status(500).json({ error: err.message });
  }
}

/**
 * POST /api/permissions — update permissions (roles, etc.)
 * Body: { userId, role } to assign a role, or full permissions object
 */
function updatePermissions(req, res) {
  try {
    let perms = {};
    if (fs.existsSync(PERMISSIONS_PATH)) {
      perms = JSON.parse(fs.readFileSync(PERMISSIONS_PATH, 'utf-8'));
    }

    // If promoting/demoting a specific user
    if (req.body.userId && req.body.role) {
      const { userId, role } = req.body;
      if (!perms.roles) perms.roles = {};

      // Remove user from all existing roles first
      for (const roleName of Object.keys(perms.roles)) {
        if (Array.isArray(perms.roles[roleName])) {
          perms.roles[roleName] = perms.roles[roleName].filter(id => id !== userId);
        }
      }

      // Add to new role (if not default "user")
      if (role !== 'user' && role !== perms.default_role) {
        if (!Array.isArray(perms.roles[role])) perms.roles[role] = [];
        perms.roles[role].push(userId);
      }

      fs.writeFileSync(PERMISSIONS_PATH, JSON.stringify(perms, null, 2), 'utf-8');
      log.info(`User ${userId} role changed to ${role}`);
      return res.json({ status: 'ok', userId, role, permissions: perms });
    }

    // Otherwise, overwrite whole permissions
    fs.writeFileSync(PERMISSIONS_PATH, JSON.stringify(req.body, null, 2), 'utf-8');
    log.info('Permissions updated from dashboard');
    return res.json({ status: 'ok', permissions: req.body });
  } catch (err) {
    log.error('Permissions write error:', err.message);
    return res.status(500).json({ error: err.message });
  }
}

/**
 * POST /api/dedicate
 * Body: { to: "username", from: "username" }
 */
async function dedicate(req, res) {
  try {
    const { to, from } = req.body;
    if (!to || !from) {
      return res.status(400).json({ error: 'Missing "to" or "from" field' });
    }

    const broadcaster = getBroadcaster();
    if (!broadcaster.currentSong || !broadcaster.isPlaying || broadcaster.isSilence) {
      return res.status(400).json({ error: 'Nothing is playing to dedicate' });
    }

    const success = await broadcaster.dedicateSong(to, from);
    if (success) {
      log.info(`Dedication: "${broadcaster.currentSong.title}" to ${to} by ${from}`);
      return res.json({
        status: 'dedicated',
        song: broadcaster.currentSong.title,
        to,
        from,
      });
    } else {
      return res.status(500).json({ error: 'Failed to generate dedication TTS' });
    }
  } catch (err) {
    log.error('Dedicate error:', err.message);
    return res.status(500).json({ error: err.message });
  }
}

/**
 * GET /api/listeners
 */
function getListeners(req, res) {
  try {
    const broadcaster = getBroadcaster();
    return res.json({ listeners: broadcaster.getListenersData() });
  } catch (err) {
    log.error('Listeners error:', err.message);
    return res.status(500).json({ error: err.message });
  }
}

module.exports = {
  play,
  addToQueue,
  skip,
  setVolume,
  nowPlaying,
  getQueue,
  removeFromQueue,
  shuffle,
  loop,
  clearQueue,
  searchSongs,
  getLyrics,
  getHistory,
  getStatus,
  getAnalytics,
  getUsers,
  getBotConfig,
  updateBotConfig,
  getPermissions,
  updatePermissions,
  dedicate,
  getListeners,
  getEconomy,
  updateEconomy,
  getOutfits,
  getPositions,
  getShopItems,
  updateShopItems,
};
