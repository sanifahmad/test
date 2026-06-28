"""
Positions Commands - Manage and teleport to saved positions
"""

from highrise import Position
from commands.registry import register_command, CommandContext
from services.positions import position_manager
from services.permissions import has_role
from utils.formatter import fmt_error, fmt_ok, format_teleport

@register_command(
    "savepos",
    description="Save your current position under a name (Admin only)",
    usage="!savepos <name>",
    category="admin",
)
async def cmd_savepos(ctx: CommandContext):
    if not has_role(ctx.user.id, "admin"):
        await ctx.reply(fmt_error("Admin access required."))
        return

    if not ctx.raw_args:
        await ctx.reply(fmt_error("Usage: !savepos <name>"))
        return

    name = ctx.raw_args.strip().lower()
    
    # Get user's position
    room_users = await ctx.bot.highrise.get_room_users()
    user_pos = None
    if hasattr(room_users, "content"):
        for room_user, pos in room_users.content:
            if room_user.id == ctx.user.id:
                user_pos = pos
                break
                
    if user_pos and isinstance(user_pos, Position):
        position_manager.add_position(name, user_pos)
        await ctx.reply(fmt_ok(f"Position '{name}' saved successfully!"))
    else:
        await ctx.reply(fmt_error("Could not find your position in the room."))

@register_command(
    "delpos",
    description="Delete a saved position (Admin only)",
    usage="!delpos <name>",
    category="admin",
)
async def cmd_delpos(ctx: CommandContext):
    if not has_role(ctx.user.id, "admin"):
        await ctx.reply(fmt_error("Admin access required."))
        return

    if not ctx.raw_args:
        await ctx.reply(fmt_error("Usage: !delpos <name>"))
        return

    name = ctx.raw_args.strip().lower()
    if position_manager.remove_position(name):
        await ctx.reply(fmt_ok(f"Position '{name}' deleted."))
    else:
        await ctx.reply(fmt_error(f"Position '{name}' not found."))

@register_command(
    "tp",
    aliases=["teleport"],
    description="Teleport bot or user to a saved position (Admin only)",
    usage="!tp <name> OR !tp @user <name>",
    category="admin",
)
async def cmd_tp(ctx: CommandContext):
    if not has_role(ctx.user.id, "admin"):
        await ctx.reply(fmt_error("Admin access required."))
        return

    parts = ctx.raw_args.split(maxsplit=1)
    if not parts:
        await ctx.reply(fmt_error("Usage: !tp <name> OR !tp @user <name>"))
        return

    target_user_id = ctx.bot.highrise.my_id # default to bot
    pos_name = parts[0].strip().lower()

    if len(parts) > 1 and parts[0].startswith("@"):
        # Target is a specific user
        target_name = parts[0].lstrip("@").lower()
        pos_name = parts[1].strip().lower()
        
        # Find user ID
        room_users = await ctx.bot.highrise.get_room_users()
        found = False
        if hasattr(room_users, "content"):
            for room_user, _ in room_users.content:
                if room_user.username.lower() == target_name:
                    target_user_id = room_user.id
                    found = True
                    break
        if not found:
            await ctx.reply(fmt_error(f"User '{target_name}' not found in room."))
            return

    # Special case: 'me' teleports to user's current pos, not saved pos.
    # Wait, in the old bot !setmusicbot me saved the pos. Here we just want to TP to a saved pos.
    
    pos = position_manager.get_position(pos_name)
    if not pos:
        await ctx.reply(fmt_error(f"Position '{pos_name}' not found.\nAvailable: {', '.join(position_manager.get_all_names())}"))
        return

    try:
        await ctx.bot.highrise.teleport(target_user_id, pos)
        await ctx.reply(format_teleport(pos_name))
    except Exception as e:
        await ctx.reply(fmt_error(f"Teleport failed: {e}"))
