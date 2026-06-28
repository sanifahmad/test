"""
Music Commands — play, queue, skip, shuffle, loop, clear
"""

from commands.registry import register_command, CommandContext
from utils.formatter import (
    format_song, format_play_result, format_skip, 
    format_voteskip_vote, format_voteskip_pass, format_shuffle, 
    format_loop, format_clear, format_remove, 
    fmt_error, fmt_searching, format_insufficient_points
)
from services.economy import economy_manager
from services.permissions import has_role

_voteskip_voters = set()
_voteskip_current_song = None


@register_command(
    "play",
    aliases=["p"],
    description="Play a song (search or YouTube URL)",
    usage="!play <song name or URL>",
    category="music",
)
async def cmd_play(ctx: CommandContext):
    if not ctx.raw_args:
        await ctx.reply(fmt_error("Usage: !play <song name or URL>"))
        return

    # Check Economy
    if not (has_role(ctx.user.id, "admin") or has_role(ctx.user.id, "vip")):
        cost = economy_manager.COMMAND_COSTS["play"]
        if not await economy_manager.deduct_points(ctx.user.id, cost):
            await ctx.reply(format_insufficient_points(
                await economy_manager.get_balance(ctx.user.id), cost, "play"
            ))
            return

    await ctx.reply(fmt_searching(ctx.raw_args))

    result = await ctx.api_client.play(ctx.raw_args, ctx.username)
    await ctx.reply(format_play_result(result))


@register_command(
    "queue",
    aliases=["q"],
    description="Add a song to the queue (or view it if no song is provided)",
    usage="!queue [song name or URL]",
    category="music",
)
async def cmd_queue(ctx: CommandContext):
    if not ctx.raw_args:
        # Instead of failing, show the playlist
        from config.settings import get_bot_config
        from utils.formatter import format_queue
        config = get_bot_config()
        data = await ctx.api_client.get_queue()
        msg = format_queue(data, max_display=config.get("max_queue_display", 10))
        await ctx.reply(msg)
        return

    # Check Economy
    if not (has_role(ctx.user.id, "admin") or has_role(ctx.user.id, "vip")):
        cost = 10
        if not await economy_manager.deduct_points(ctx.user.id, cost):
            await ctx.reply(format_insufficient_points(
                await economy_manager.get_balance(ctx.user.id), cost, "queue"
            ))
            return

    await ctx.reply(fmt_searching(ctx.raw_args))

    result = await ctx.api_client.add_to_queue(ctx.raw_args, ctx.username)
    await ctx.reply(format_play_result(result))


@register_command(
    "remove",
    aliases=["rm"],
    description="Remove a song from the queue by its number",
    usage="!remove <number>",
    category="admin",
)
async def cmd_remove(ctx: CommandContext):
    if not ctx.raw_args or not ctx.raw_args.isdigit():
        await ctx.reply(fmt_error("Usage: !remove <number>"))
        return

    index = int(ctx.raw_args)
    try:
        result = await ctx.api_client.remove_from_queue(index)
        removed = result.get("removed", {})
        remaining = result.get("queueLength", 0)
        await ctx.reply(format_remove(index, removed.get('title', 'Unknown'), remaining))
    except Exception as e:
        await ctx.reply(fmt_error(str(e)))


@register_command(
    "skip",
    aliases=["next", "s"],
    description="Skip the current song",
    usage="!skip",
    category="music",
)
async def cmd_skip(ctx: CommandContext):
    # Check Economy
    if not (has_role(ctx.user.id, "admin") or has_role(ctx.user.id, "vip")):
        cost = economy_manager.COMMAND_COSTS["next"]
        if not await economy_manager.deduct_points(ctx.user.id, cost):
            await ctx.reply(format_insufficient_points(
                await economy_manager.get_balance(ctx.user.id), cost, "skip"
            ))
            return
    result = await ctx.api_client.skip()
    skipped = result.get("skipped")
    now_playing = result.get("nowPlaying")

    if skipped:
        await ctx.reply(format_skip(skipped, now_playing))
    else:
        await ctx.reply(fmt_error("Nothing was playing to skip"))


@register_command(
    "voteskip",
    aliases=["vs"],
    description="Vote to skip the current song (3 votes needed)",
    usage="!voteskip",
    category="music",
)
async def cmd_voteskip(ctx: CommandContext):
    global _voteskip_voters, _voteskip_current_song

    # 1. Get current song
    np_res = await ctx.api_client.now_playing()
    if not np_res.get("isPlaying") or np_res.get("isSilence"):
        await ctx.reply(fmt_error("Nothing is playing to skip."))
        return

    song_url = np_res.get("song", {}).get("url")

    # 2. Check if song changed since last vote
    if song_url != _voteskip_current_song:
        _voteskip_current_song = song_url
        _voteskip_voters.clear()

    # 3. Add vote
    if ctx.user_id in _voteskip_voters:
        await ctx.reply(fmt_error("You have already voted to skip this song."))
        return

    _voteskip_voters.add(ctx.user_id)
    needed = 3
    current = len(_voteskip_voters)

    if current >= needed:
        # Trigger skip
        await ctx.reply(format_voteskip_pass())
        _voteskip_voters.clear()
        result = await ctx.api_client.skip()
        skipped = result.get("skipped", {})
        now_playing = result.get("nowPlaying")
        await ctx.reply(format_skip(skipped, now_playing))  # Announce to room even if whispered
    else:
        await ctx.reply(format_voteskip_vote(ctx.username, current, needed))


@register_command(
    "shuffle",
    description="Shuffle the queue",
    usage="!shuffle",
    category="music",
)
async def cmd_shuffle(ctx: CommandContext):
    result = await ctx.api_client.shuffle()
    length = result.get("queueLength", 0)
    await ctx.reply(format_shuffle(length))


@register_command(
    "loop",
    description="Toggle loop mode (off → single → queue)",
    usage="!loop [off|single|queue]",
    category="music",
)
async def cmd_loop(ctx: CommandContext):
    mode = ctx.raw_args.strip().lower() if ctx.raw_args else None

    # Validate mode if provided
    if mode and mode not in ("off", "single", "queue"):
        await ctx.reply(fmt_error("Invalid mode. Use: off, single, or queue"))
        return

    result = await ctx.api_client.toggle_loop(mode)
    new_mode = result.get("loopMode", "off")
    await ctx.reply(format_loop(new_mode))


@register_command(
    "clear",
    description="Clear the entire queue",
    usage="!clear",
    category="music",
)
async def cmd_clear(ctx: CommandContext):
    result = await ctx.api_client.clear_queue()
    removed = result.get("removed", 0)
    await ctx.reply(format_clear(removed))
