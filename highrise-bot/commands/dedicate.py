"""
Dedicate Command — dedicate the current song to someone with TTS
"""

from commands.registry import register_command, CommandContext
from services.economy import economy_manager
from services.permissions import has_role
from utils.formatter import (
    format_dedicate, fmt_error, format_insufficient_points
)


@register_command(
    "dedicate",
    aliases=["ded"],
    description="Dedicate the current song to someone (TTS on stream)",
    usage="!dedicate <username>",
    category="music",
)
async def cmd_dedicate(ctx: CommandContext):
    if not ctx.raw_args:
        await ctx.reply(fmt_error("Usage: !dedicate <username>"))
        return

    target = ctx.raw_args.strip().lstrip("@")

    if not target:
        await ctx.reply(fmt_error("Please specify who to dedicate to."))
        return

    # Check Economy
    if not (has_role(ctx.user.id, "admin") or has_role(ctx.user.id, "vip")):
        cost = economy_manager.COMMAND_COSTS["play"] # dedicate is same cost as play
        if not await economy_manager.deduct_points(ctx.user.id, cost):
            await ctx.reply(format_insufficient_points(
                await economy_manager.get_balance(ctx.user.id), cost, "dedicate"
            ))
            return

    try:
        result = await ctx.api_client.dedicate(to=target, from_user=ctx.username)

        if result.get("status") == "dedicated":
            song = result.get("song", "this song")
            await ctx.reply(format_dedicate(song, target, ctx.username))
        else:
            await ctx.reply(fmt_error("Could not dedicate. Is a song playing?"))
    except Exception as e:
        error_msg = str(e)
        if "Nothing is playing" in error_msg:
            await ctx.reply(fmt_error("Nothing is playing to dedicate!"))
        else:
            raise
