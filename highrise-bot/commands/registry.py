"""
Command Registry — decorator-based command system with aliases, cooldowns, and dispatch

Usage:
    @register_command("play", aliases=["p"], description="Play a song")
    async def cmd_play(ctx):
        # ctx contains: user, args, bot, api_client, message
        ...
"""

import time
from dataclasses import dataclass, field
from typing import Callable, Any

from config.settings import get_bot_config
from services.permissions import has_permission, get_user_role, get_role_display
from utils.logger import Logger

log = Logger("Registry")

# Global command storage
_commands: dict[str, "CommandInfo"] = {}
_aliases: dict[str, str] = {}  # alias → canonical name
_cooldowns: dict[str, dict[str, float]] = {}  # command → { user_id → last_used_timestamp }


@dataclass
class CommandInfo:
    """Metadata for a registered command."""
    name: str
    handler: Callable
    description: str = ""
    usage: str = ""
    aliases: list[str] = field(default_factory=list)
    category: str = "general"
    hidden: bool = False


@dataclass
class CommandContext:
    """Context passed to command handlers."""
    user: Any           # Highrise User object
    user_id: str        # User's Highrise ID
    username: str       # User's display name
    args: list[str]     # Command arguments (split by space)
    raw_args: str       # Raw argument string (everything after the command name)
    message: str        # Full original message
    bot: Any            # The bot instance (for sending messages)
    api_client: Any     # Music server API client
    is_whisper: bool = False

    async def reply(self, text: str):
        """Helper to reply to the user. Always uses whisper per requirements."""
        from utils.formatter import chunk_text
        import asyncio
        
        chunks = chunk_text(text, max_length=250)
        try:
            for chunk in chunks:
                await self.bot.highrise.send_whisper(self.user_id, chunk)
                await asyncio.sleep(0.3)  # Anti-spam delay
        except Exception as e:
            log.error(f"Failed to send reply: {e}")


def register_command(
    name: str,
    aliases: list[str] | None = None,
    description: str = "",
    usage: str = "",
    category: str = "general",
    hidden: bool = False,
):
    """Decorator to register a command handler."""
    def decorator(func: Callable):
        cmd = CommandInfo(
            name=name.lower(),
            handler=func,
            description=description,
            usage=usage,
            aliases=[a.lower() for a in (aliases or [])],
            category=category,
            hidden=hidden,
        )

        _commands[name.lower()] = cmd

        # Register aliases
        for alias in cmd.aliases:
            _aliases[alias] = name.lower()

        log.debug(f"Registered: !{name}" + (f" (aliases: {', '.join(cmd.aliases)})" if cmd.aliases else ""))
        return func

    return decorator


def resolve_command(name: str) -> CommandInfo | None:
    """Resolve a command name (or alias) to its CommandInfo."""
    name = name.lower()
    # Direct match
    if name in _commands:
        return _commands[name]
    # Alias match
    if name in _aliases:
        return _commands.get(_aliases[name])
    return None


def check_cooldown(command_name: str, user_id: str) -> tuple[bool, float]:
    """
    Check if a user is on cooldown for a command.
    Returns (is_allowed, remaining_seconds).
    """
    config = get_bot_config()
    cooldown_secs = config.get("cooldown_seconds", 3)

    if cooldown_secs <= 0:
        return True, 0

    now = time.time()
    cmd_cooldowns = _cooldowns.setdefault(command_name, {})
    last_used = cmd_cooldowns.get(user_id, 0)
    elapsed = now - last_used

    if elapsed < cooldown_secs:
        return False, round(cooldown_secs - elapsed, 1)

    cmd_cooldowns[user_id] = now
    return True, 0


async def dispatch(message: str, user, bot, api_client, is_whisper: bool = False) -> bool:
    """
    Parse and dispatch a command message.
    Returns True if a command was handled, False otherwise.
    """
    async def send_msg(text: str):
        try:
            await bot.highrise.send_whisper(user.id, text)
        except Exception as e:
            log.error(f"Failed to send dispatch message: {e}")
    config = get_bot_config()
    prefix = config.get("prefix", "!")

    # Check if message starts with prefix
    if not message.startswith(prefix):
        return False

    # Parse command and args
    stripped = message[len(prefix):].strip()
    if not stripped:
        return False

    parts = stripped.split(maxsplit=1)
    cmd_name = parts[0].lower()
    raw_args = parts[1] if len(parts) > 1 else ""
    args = raw_args.split() if raw_args else []

    # Resolve command
    cmd = resolve_command(cmd_name)
    if cmd is None:
        if is_whisper:  # Only complain about unknown commands in whispers
            msg = config["messages"]["unknown_command"].replace("{prefix}", prefix)
            await send_msg(msg)
        return True

    # Check permission
    user_id = user.id
    if not has_permission(user_id, cmd.name):
        await send_msg(config["messages"]["no_permission"])
        log.warn(f"Permission denied: {user.username} tried !{cmd.name} (role: {get_user_role(user_id)})")
        return True

    # Check cooldown
    allowed, remaining = check_cooldown(cmd.name, user_id)
    if not allowed:
        msg = config["messages"]["cooldown"].replace("{remaining}", str(remaining))
        await send_msg(msg)
        return True

    # Build context
    ctx = CommandContext(
        user=user,
        user_id=user_id,
        username=user.username,
        args=args,
        raw_args=raw_args,
        message=message,
        bot=bot,
        api_client=api_client,
        is_whisper=is_whisper,
    )

    # Execute command
    try:
        source = "whisper" if is_whisper else "chat"
        log.cmd(f"{user.username} ({user.id}) [{source}] -> !{cmd.name} {raw_args}".strip())
        await cmd.handler(ctx)
    except Exception as e:
        error_msg = config["messages"]["error"].replace("{error}", str(e))
        await send_msg(error_msg)
        log.error(f"Command !{cmd.name} failed: {e}")

    return True


def get_all_commands(user_id: str | None = None) -> list[CommandInfo]:
    """
    Get all registered commands, optionally filtered by user permissions.
    """
    commands = [cmd for cmd in _commands.values() if not cmd.hidden]

    if user_id:
        commands = [cmd for cmd in commands if has_permission(user_id, cmd.name)]

    # Sort by category, then name
    commands.sort(key=lambda c: (c.category, c.name))
    return commands
