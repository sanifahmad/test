"""
Moderation Commands - kick, ban, mute
"""

from commands.registry import register_command, CommandContext
from services.permissions import has_role
from utils.formatter import (
    format_kick, format_ban, format_mute, fmt_error
)

async def _find_target_id(ctx: CommandContext, target_name: str) -> str | None:
    """Helper to find user ID by username in the room."""
    room_users = await ctx.bot.highrise.get_room_users()
    if hasattr(room_users, "content"):
        for room_user, _ in room_users.content:
            if room_user.username.lower() == target_name.lower():
                return room_user.id
    return None

@register_command(
    "kick",
    description="Kick a user from the room (Admin only)",
    usage="!kick @username",
    category="admin",
)
async def cmd_kick(ctx: CommandContext):
    if not has_role(ctx.user.id, "admin"):
        await ctx.reply(fmt_error("Admin access required."))
        return

    if not ctx.raw_args:
        await ctx.reply(fmt_error("Usage: !kick @username"))
        return

    target_name = ctx.raw_args.strip().lstrip("@")
    target_id = await _find_target_id(ctx, target_name)
    
    if not target_id:
        await ctx.reply(fmt_error(f"User '{target_name}' not found in room."))
        return
        
    try:
        await ctx.bot.highrise.moderate_room(target_id, "kick")
        await ctx.reply(format_kick(target_name))
    except Exception as e:
        await ctx.reply(fmt_error(f"Failed to kick (check bot permissions): {e}"))

@register_command(
    "ban",
    description="Ban a user from the room (Admin only)",
    usage="!ban @username",
    category="admin",
)
async def cmd_ban(ctx: CommandContext):
    if not has_role(ctx.user.id, "admin"):
        await ctx.reply(fmt_error("Admin access required."))
        return

    if not ctx.raw_args:
        await ctx.reply(fmt_error("Usage: !ban @username"))
        return

    target_name = ctx.raw_args.strip().lstrip("@")
    target_id = await _find_target_id(ctx, target_name)
    
    if not target_id:
        # Highrise API allows banning users not in the room if we know their ID,
        # but for simplicity we'll just require them to be in the room.
        await ctx.reply(fmt_error(f"User '{target_name}' not found in room."))
        return
        
    try:
        # 3600 = 1 hour, or Highrise might take an action duration. Usually ban is permanent if no duration or long duration.
        # We will use duration = 31536000 (1 year)
        await ctx.bot.highrise.moderate_room(target_id, "ban", 31536000)
        await ctx.reply(format_ban(target_name))
    except Exception as e:
        await ctx.reply(fmt_error(f"Failed to ban (check bot permissions): {e}"))

@register_command(
    "mute",
    description="Mute a user in the room (Admin only)",
    usage="!mute @username [minutes]",
    category="admin",
)
async def cmd_mute(ctx: CommandContext):
    if not has_role(ctx.user.id, "admin"):
        await ctx.reply(fmt_error("Admin access required."))
        return

    parts = ctx.raw_args.split()
    if not parts:
        await ctx.reply(fmt_error("Usage: !mute @username [minutes]"))
        return

    target_name = parts[0].lstrip("@")
    minutes = 5 # Default 5 mins
    if len(parts) > 1:
        try:
            minutes = int(parts[1])
        except ValueError:
            await ctx.reply(fmt_error("Minutes must be a number."))
            return
            
    target_id = await _find_target_id(ctx, target_name)
    
    if not target_id:
        await ctx.reply(fmt_error(f"User '{target_name}' not found in room."))
        return
        
    try:
        # action length is in seconds
        await ctx.bot.highrise.moderate_room(target_id, "mute", minutes * 60)
        await ctx.reply(format_mute(target_name, minutes))
    except Exception as e:
        await ctx.reply(fmt_error(f"Failed to mute (check bot permissions): {e}"))
