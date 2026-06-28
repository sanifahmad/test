// ─────────────────────────────────────────────────────────────
// Config — loads and merges .env + data/config.json
// ─────────────────────────────────────────────────────────────
const fs = require('fs');
const path = require('path');

const CONFIG_PATH = path.join(__dirname, '..', '..', 'data', 'config.json');

let _config = null;

function loadConfig() {
  const defaults = {
    server: { port: 3000, host: '0.0.0.0' },
    stream: { bitrate: 128, sampleRate: 44100, channels: 2, silenceOnEmpty: true },
    queue: { maxSize: 200, defaultLoop: 'off', persistState: true },
    history: { maxEntries: 100, persistState: true },
    search: { maxResults: 5 },
    volume: { default: 80, min: 0, max: 100 },
  };

  try {
    if (fs.existsSync(CONFIG_PATH)) {
      const fileConfig = JSON.parse(fs.readFileSync(CONFIG_PATH, 'utf-8'));
      _config = deepMerge(defaults, fileConfig);
    } else {
      _config = defaults;
    }
  } catch {
    _config = defaults;
  }

  // Override with env vars where set
  if (process.env.PORT) _config.server.port = parseInt(process.env.PORT, 10);
  if (process.env.HOST) _config.server.host = process.env.HOST;
  if (process.env.BITRATE) _config.stream.bitrate = parseInt(process.env.BITRATE, 10);
  if (process.env.SAMPLE_RATE) _config.stream.sampleRate = parseInt(process.env.SAMPLE_RATE, 10);
  if (process.env.CHANNELS) _config.stream.channels = parseInt(process.env.CHANNELS, 10);

  return _config;
}

function getConfig() {
  if (!_config) loadConfig();
  return _config;
}

function saveConfig() {
  try {
    const dir = path.dirname(CONFIG_PATH);
    if (!fs.existsSync(dir)) fs.mkdirSync(dir, { recursive: true });
    fs.writeFileSync(CONFIG_PATH, JSON.stringify(_config, null, 2), 'utf-8');
  } catch (err) {
    console.error('Failed to save config:', err.message);
  }
}

function deepMerge(target, source) {
  const output = { ...target };
  for (const key of Object.keys(source)) {
    if (
      source[key] &&
      typeof source[key] === 'object' &&
      !Array.isArray(source[key]) &&
      target[key] &&
      typeof target[key] === 'object'
    ) {
      output[key] = deepMerge(target[key], source[key]);
    } else {
      output[key] = source[key];
    }
  }
  return output;
}

module.exports = { loadConfig, getConfig, saveConfig };
