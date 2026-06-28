// ─────────────────────────────────────────────────────────────
// Logger — colored, leveled console logging
// ─────────────────────────────────────────────────────────────
const COLORS = {
  reset: '\x1b[0m',
  red: '\x1b[31m',
  green: '\x1b[32m',
  yellow: '\x1b[33m',
  blue: '\x1b[34m',
  magenta: '\x1b[35m',
  cyan: '\x1b[36m',
  gray: '\x1b[90m',
};

const LEVELS = {
  debug: { color: COLORS.gray, label: 'DEBUG' },
  info: { color: COLORS.cyan, label: 'INFO ' },
  warn: { color: COLORS.yellow, label: 'WARN ' },
  error: { color: COLORS.red, label: 'ERROR' },
  success: { color: COLORS.green, label: ' OK  ' },
  stream: { color: COLORS.magenta, label: 'STRM ' },
};

function timestamp() {
  return new Date().toISOString().replace('T', ' ').slice(0, 19);
}

function log(level, module, message, data = null) {
  const { color, label } = LEVELS[level] || LEVELS.info;
  const ts = COLORS.gray + timestamp() + COLORS.reset;
  const lvl = color + `[${label}]` + COLORS.reset;
  const mod = COLORS.blue + `[${module}]` + COLORS.reset;

  let line = `${ts} ${lvl} ${mod} ${message}`;
  if (data !== null && data !== undefined) {
    if (typeof data === 'object') {
      line += ' ' + COLORS.gray + JSON.stringify(data) + COLORS.reset;
    } else {
      line += ' ' + COLORS.gray + data + COLORS.reset;
    }
  }
  console.log(line);
}

function createLogger(module) {
  return {
    debug: (msg, data) => log('debug', module, msg, data),
    info: (msg, data) => log('info', module, msg, data),
    warn: (msg, data) => log('warn', module, msg, data),
    error: (msg, data) => log('error', module, msg, data),
    success: (msg, data) => log('success', module, msg, data),
    stream: (msg, data) => log('stream', module, msg, data),
  };
}

module.exports = { createLogger };
