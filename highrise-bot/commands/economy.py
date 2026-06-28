"""
Economy commands — balance, packs, costs, givepoints
"""

from commands.registry import register_command, CommandContext
from services.economy import economy_manager
from services.permissions import has_role
from utils.formatter import (
    format_balance, format_point_packs, format_command_costs,
    format_points_granted, fmt_error
)

@register_command(
    "balance",
    aliases=["bal", "points"],
    description="Check your current point balance",
    usage="!balance",
    category="economy",
)
async def cmd_balance(ctx: CommandContext):
    bal = await economy_manager.get_balance(ctx.user.id)
    await ctx.reply(format_balance(ctx.username, bal))


@register_command(
    "packs",
    aliases=["packages"],
    description="View point packages available for tipping",
    usage="!packs",
    category="economy",
)
async def cmd_packs(ctx: CommandContext):
    await ctx.reply(format_point_packs(economy_manager.POINT_PACKS))


@register_command(
    "costs",
    aliases=["prices"],
    description="View point costs for music commands",
    usage="!costs",
    category="economy",
)
async def cmd_costs(ctx: CommandContext):
    await ctx.reply(format_command_costs(economy_manager.COMMAND_COSTS))


@register_command(
    "givepoints",
    description="Give points to a user or everyone (Admin only)",
    usage="!givepoints <amount> <@user/all>",
    category="admin",
)
async def cmd_givepoints(ctx: CommandContext):
    if not has_role(ctx.user.id, "admin"):
        await ctx.reply(fmt_error("Admin access required."))
        return

    parts = ctx.raw_args.split(maxsplit=1)
    if len(parts) < 2:
        await ctx.reply(fmt_error("Usage: !givepoints <amount> <@user/all>"))
        return

    try:
        points = int(parts[0])
        target = parts[1].strip()
    except ValueError:
        await ctx.reply(fmt_error("Amount must be a number."))
        return

    if points <= 0:
        await ctx.reply(fmt_error("Amount must be greater than 0."))
        return

    count = 0
    room_users = await ctx.bot.highrise.get_room_users()
    
    if target.lower() == "all":
        if hasattr(room_users, "content"):
            for room_user, _ in room_users.content:
                if room_user.id != ctx.bot.highrise.my_id:
                    await economy_manager.add_points(room_user.id, points)
                    count += 1
            await ctx.bot.highrise.chat(format_points_granted(ctx.username, points, f"{count} users"))
    else:
        # Give to specific user
        target_name = target.lstrip("@").lower()
        if hasattr(room_users, "content"):
            for room_user, _ in room_users.content:
                if room_user.username.lower() == target_name:
                    await economy_manager.add_points(room_user.id, points)
                    await ctx.bot.highrise.chat(format_points_granted(ctx.username, points, room_user.username))
                    return
            await ctx.reply(fmt_error(f"User {target_name} not found in room."))
