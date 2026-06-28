"""
Admin Commands — volume, remove, promote, demote, prefix, config
"""

from commands.registry import register_command, CommandContext
from config.settings import get_bot_config, save_bot_config
from services.permissions import (
    promote_user,
    demote_user,
    get_user_role,
    get_role_display,
    ROLE_NAMES,
)
from services.economy import economy_manager
from utils.formatter import (
    format_volume, format_remove, format_promote, format_demote,
    format_prefix_changed, format_config, format_free_mode_on,
    format_free_mode_off, fmt_error, fmt_warn, fmt_ok
)
import asyncio
import sys


@register_command(
    "volume",
    aliases=["vol", "v"],
    description="Set stream volume (0-100)",
    usage="!volume <0-100>",
    category="admin",
)
async def cmd_volume(ctx: CommandContext):
    if not ctx.args:
        # Show current volume
        data = await ctx.api_client.get_status()
        vol = data.get("volume", "?")
        await ctx.bot.highrise.chat(f"🔊 Current volume: {vol}%")
        return

    try:
        vol = int(ctx.args[0])
    except ValueError:
        await ctx.bot.highrise.chat(fmt_error("Volume must be a number (0-100)"))
        return

    if vol < 0 or vol > 100:
        await ctx.bot.highrise.chat(fmt_error("Volume must be between 0 and 100"))
        return

    await ctx.api_client.set_volume(vol)
    await ctx.bot.highrise.chat(format_volume(vol))


@register_command(
    "remove",
    aliases=["rm"],
    description="Remove a song from the queue",
    usage="!remove <queue position>",
    category="admin",
)
async def cmd_remove(ctx: CommandContext):
    if not ctx.args:
        await ctx.bot.highrise.chat(fmt_error("Usage: !remove <position number>"))
        return

    try:
        index = int(ctx.args[0])
    except ValueError:
        await ctx.bot.highrise.chat(fmt_error("Position must be a number"))
        return

    result = await ctx.api_client.remove_from_queue(index)
    removed = result.get("removed", {})
    title = removed.get("title", "Unknown")
    remaining = result.get("queueLength", 0)
    await ctx.bot.highrise.chat(format_remove(index, title, remaining))


@register_command(
    "promote",
    description="Promote a user to a role",
    usage="!promote <username> <role>",
    category="admin",
)
async def cmd_promote(ctx: CommandContext):
    if len(ctx.args) < 2:
        roles_str = ", ".join(ROLE_NAMES[1:])  # Exclude owner
        await ctx.bot.highrise.chat(fmt_error(f"Usage: !promote <username> <{roles_str}>"))
        return

    # Get the target username and role
    target_username = ctx.args[0].lstrip("@")
    target_role = ctx.args[1].lower()

    # We need to find the user's ID by username
    # The Highrise SDK provides room users list
    try:
        room_users = await ctx.bot.highrise.get_room_users()
        target_user = None

        for user_data in room_users.content:
            user_obj = user_data[0]
            if user_obj.username.lower() == target_username.lower():
                target_user = user_obj
                break

        if not target_user:
            await ctx.bot.highrise.chat(fmt_error(f"User \"{target_username}\" not found in the room"))
            return

        success, message = promote_user(target_user.id, target_role, ctx.user_id)
        if success:
            await ctx.bot.highrise.chat(format_promote(target_user.username, get_role_display(target_role)))
        else:
            await ctx.bot.highrise.chat(fmt_error(message))

    except Exception as e:
        await ctx.bot.highrise.chat(fmt_error(f"Failed to promote: {str(e)}"))


@register_command(
    "demote",
    description="Demote a user by one role level",
    usage="!demote <username>",
    category="admin",
)
async def cmd_demote(ctx: CommandContext):
    if not ctx.args:
        await ctx.bot.highrise.chat(fmt_error("Usage: !demote <username>"))
        return

    target_username = ctx.args[0].lstrip("@")

    try:
        room_users = await ctx.bot.highrise.get_room_users()
        target_user = None

        for user_data in room_users.content:
            user_obj = user_data[0]
            if user_obj.username.lower() == target_username.lower():
                target_user = user_obj
                break

        if not target_user:
            await ctx.bot.highrise.chat(fmt_error(f"User \"{target_username}\" not found in the room"))
            return

        current_role = get_user_role(target_user.id)
        success, message = demote_user(target_user.id, ctx.user_id)
        if success:
            new_role = get_user_role(target_user.id)
            await ctx.bot.highrise.chat(format_demote(
                target_user.username, get_role_display(current_role), get_role_display(new_role)
            ))
        else:
            await ctx.bot.highrise.chat(fmt_error(message))

    except Exception as e:
        await ctx.bot.highrise.chat(fmt_error(f"Failed to demote: {str(e)}"))


@register_command(
    "prefix",
    description="Change the command prefix",
    usage="!prefix <new_prefix>",
    category="admin",
)
async def cmd_prefix(ctx: CommandContext):
    if not ctx.args:
        config = get_bot_config()
        await ctx.bot.highrise.chat(f"⚙️ Current prefix: {config.get('prefix', '!')}")
        return

    new_prefix = ctx.args[0]
    if len(new_prefix) > 3:
        await ctx.bot.highrise.chat(fmt_error("Prefix must be 1-3 characters"))
        return

    config = get_bot_config()
    old_prefix = config.get("prefix", "!")
    config["prefix"] = new_prefix
    save_bot_config()

    await ctx.bot.highrise.chat(format_prefix_changed(old_prefix, new_prefix))


@register_command("say", description="Make the bot say something", category="admin")
async def cmd_say(ctx: CommandContext):
    if not ctx.args:
        await ctx.bot.highrise.chat(fmt_error("What do you want me to say?"))
        return
    
    text = " ".join(ctx.args)
    await ctx.bot.highrise.chat(text)


@register_command(
    "config",
    aliases=["settings"],
    description="View current bot configuration",
    usage="!config",
    category="admin",
)
async def cmd_config(ctx: CommandContext):
    config = get_bot_config()
    user_role = get_user_role(ctx.user_id)
    await ctx.bot.highrise.chat(format_config(config, get_role_display(user_role)))


@register_command(
    "freemusic",
    description="Temporarily make all commands free (Admin only)",
    usage="!freemusic <minutes>",
    category="admin",
)
async def cmd_freemusic(ctx: CommandContext):
    if not ctx.args:
        await ctx.bot.highrise.chat(fmt_error("Usage: !freemusic <minutes>"))
        return

    try:
        minutes = int(ctx.args[0])
    except ValueError:
        await ctx.bot.highrise.chat(fmt_error("Minutes must be a number"))
        return

    if minutes <= 0:
        await ctx.bot.highrise.chat(fmt_error("Minutes must be greater than 0"))
        return

    economy_manager.is_free_mode = True
    await ctx.bot.highrise.chat(format_free_mode_on(minutes))

    # Schedule turning it off
    async def turn_off_later():
        await asyncio.sleep(minutes * 60)
        if economy_manager.is_free_mode:
            economy_manager.is_free_mode = False
            await ctx.bot.highrise.chat(format_free_mode_off())

    asyncio.create_task(turn_off_later())


@register_command(
    "stopfreemusic",
    description="Instantly disable free music mode (Admin only)",
    usage="!stopfreemusic",
    category="admin",
)
async def cmd_stopfreemusic(ctx: CommandContext):
    if economy_manager.is_free_mode:
        economy_manager.is_free_mode = False
        await ctx.bot.highrise.chat(format_free_mode_off())
    else:
        await ctx.bot.highrise.chat(fmt_warn("Free music mode is not currently active."))


@register_command(
    "restart",
    aliases=["restartbot"],
    description="Restart the bot (Admin only)",
    usage="!restart",
    category="admin",
)
async def cmd_restart(ctx: CommandContext):
    await ctx.bot.highrise.chat("🔄 Restarting bot... I will be back in a moment!")
    await asyncio.sleep(1)
    sys.exit(0)
