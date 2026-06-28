"""
Settings — loads bot configuration from JSON and .env
"""

import json
import os
from pathlib import Path

CONFIG_DIR = Path(__file__).parent
BOT_CONFIG_PATH = CONFIG_DIR / "bot_config.json"
PERMISSIONS_PATH = CONFIG_DIR / "permissions.json"

_bot_config = None
_bot_config_mtime = 0.0

_permissions = None
_permissions_mtime = 0.0


def load_bot_config() -> dict:
    """Load bot configuration from JSON file."""
    global _bot_config
    defaults = {
        "prefix": "!",
        "server_url": "http://localhost:3000",
        "server_api_key": "",
        "cooldown_seconds": 3,
        "max_queue_display": 10,
        "max_lyrics_length": 500,
        "show_thumbnails": False,
        "embed_emojis": True,
        "messages": {
            "no_permission": "❌ You don't have permission to use this command.",
            "cooldown": "⏳ Please wait {remaining}s before using this command again.",
            "error": "❌ Something went wrong: {error}",
            "not_playing": "🔇 Nothing is playing right now.",
            "queue_empty": "📭 The queue is empty.",
            "unknown_command": "❓ Unknown command. Use {prefix}help to see available commands.",
        },
    }

    try:
        if BOT_CONFIG_PATH.exists():
            with open(BOT_CONFIG_PATH, "r", encoding="utf-8") as f:
                file_config = json.load(f)
            _bot_config = {**defaults, **file_config}
            # Deep merge messages
            if "messages" in file_config:
                _bot_config["messages"] = {**defaults["messages"], **file_config["messages"]}
        else:
            _bot_config = defaults
    except Exception:
        _bot_config = defaults

    # Override with env vars
    if os.getenv("MUSIC_SERVER_URL"):
        _bot_config["server_url"] = os.getenv("MUSIC_SERVER_URL")
    if os.getenv("MUSIC_SERVER_API_KEY"):
        _bot_config["server_api_key"] = os.getenv("MUSIC_SERVER_API_KEY")

    return _bot_config


def get_bot_config() -> dict:
    """Get cached bot config, reloading if file changed."""
    global _bot_config, _bot_config_mtime
    
    try:
        current_mtime = os.path.getmtime(BOT_CONFIG_PATH) if BOT_CONFIG_PATH.exists() else 0.0
    except OSError:
        current_mtime = 0.0

    if _bot_config is None or current_mtime > _bot_config_mtime:
        load_bot_config()
        _bot_config_mtime = current_mtime

    return _bot_config


def save_bot_config():
    """Save current bot config to JSON."""
    global _bot_config
    if _bot_config is None:
        return
    try:
        with open(BOT_CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(_bot_config, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"Failed to save bot config: {e}")


def load_permissions() -> dict:
    """Load permissions from JSON file."""
    global _permissions
    defaults = {
        "roles": {"owner": [], "admin": [], "vip": [], "user": []},
        "command_permissions": {
            "play": "vip", "queue": "vip", "q": "vip",
            "skip": "admin", "next": "admin",
            "volume": "admin", "vol": "admin",
            "nowplaying": "user", "np": "user",
            "playlist": "user",
            "remove": "admin",
            "shuffle": "vip", "loop": "vip",
            "clear": "admin",
            "search": "user", "lyrics": "user",
            "help": "user",
            "promote": "owner", "demote": "owner",
            "prefix": "owner", "config": "admin",
        },
        "default_role": "user",
    }

    try:
        if PERMISSIONS_PATH.exists():
            with open(PERMISSIONS_PATH, "r", encoding="utf-8") as f:
                file_perms = json.load(f)
            _permissions = {**defaults, **file_perms}
            if "roles" in file_perms:
                _permissions["roles"] = {**defaults["roles"], **file_perms["roles"]}
            if "command_permissions" in file_perms:
                _permissions["command_permissions"] = {
                    **defaults["command_permissions"],
                    **file_perms["command_permissions"],
                }
        else:
            _permissions = defaults
    except Exception:
        _permissions = defaults

    # Add owner from env
    owner_id = os.getenv("OWNER_USER_ID", "")
    if owner_id and owner_id not in _permissions["roles"]["owner"]:
        _permissions["roles"]["owner"].append(owner_id)

    return _permissions


def get_permissions() -> dict:
    """Get cached permissions, reloading if file changed."""
    global _permissions, _permissions_mtime
    
    try:
        current_mtime = os.path.getmtime(PERMISSIONS_PATH) if PERMISSIONS_PATH.exists() else 0.0
    except OSError:
        current_mtime = 0.0

    if _permissions is None or current_mtime > _permissions_mtime:
        load_permissions()
        _permissions_mtime = current_mtime

    return _permissions


def save_permissions():
    """Save current permissions to JSON."""
    global _permissions
    if _permissions is None:
        return
    try:
        with open(PERMISSIONS_PATH, "w", encoding="utf-8") as f:
            json.dump(_permissions, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"Failed to save permissions: {e}")
