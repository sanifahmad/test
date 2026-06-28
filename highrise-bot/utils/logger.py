"""
Logger — colored console logging for the Highrise bot
"""

import datetime
import sys
import io

# Fix Windows console encoding for Unicode characters
if sys.stdout.encoding != 'utf-8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
if sys.stderr.encoding != 'utf-8':
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

COLORS = {
    "reset": "\033[0m",
    "red": "\033[31m",
    "green": "\033[32m",
    "yellow": "\033[33m",
    "blue": "\033[34m",
    "magenta": "\033[35m",
    "cyan": "\033[36m",
    "gray": "\033[90m",
}

LEVELS = {
    "debug": {"color": COLORS["gray"], "label": "DEBUG"},
    "info": {"color": COLORS["cyan"], "label": "INFO "},
    "warn": {"color": COLORS["yellow"], "label": "WARN "},
    "error": {"color": COLORS["red"], "label": "ERROR"},
    "success": {"color": COLORS["green"], "label": " OK  "},
    "cmd": {"color": COLORS["magenta"], "label": " CMD "},
}


def _timestamp() -> str:
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _log(level: str, module: str, message: str, data=None):
    cfg = LEVELS.get(level, LEVELS["info"])
    ts = f"{COLORS['gray']}{_timestamp()}{COLORS['reset']}"
    lvl = f"{cfg['color']}[{cfg['label']}]{COLORS['reset']}"
    mod = f"{COLORS['blue']}[{module}]{COLORS['reset']}"
    line = f"{ts} {lvl} {mod} {message}"
    if data is not None:
        line += f" {COLORS['gray']}{data}{COLORS['reset']}"
    print(line, flush=True)


class Logger:
    """Module-scoped logger."""

    def __init__(self, module: str):
        self.module = module

    def debug(self, msg: str, data=None):
        _log("debug", self.module, msg, data)

    def info(self, msg: str, data=None):
        _log("info", self.module, msg, data)

    def warn(self, msg: str, data=None):
        _log("warn", self.module, msg, data)

    def error(self, msg: str, data=None):
        _log("error", self.module, msg, data)

    def success(self, msg: str, data=None):
        _log("success", self.module, msg, data)

    def cmd(self, msg: str, data=None):
        _log("cmd", self.module, msg, data)
