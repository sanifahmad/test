"""
Info Commands — nowplaying, playlist, search, lyrics, help
"""

from commands.registry import register_command, get_all_commands, CommandContext
from config.settings import get_bot_config
from services.permissions import get_user_role, get_role_display, get_command_required_role, ROLE_LEVELS
from utils.formatter import (
    format_now_playing, format_queue, format_search_results,
    format_history, format_status, format_lyrics_header,
    format_stream_url, format_users_list, fmt_error, fmt_searching,
    C_PRIMARY, C_WHITE, C_CYAN, C_GOLD, C_MUTED, C_ACCENT, _c
)


@register_command(
    "nowplaying",
    aliases=["np"],
    description="Show the current song",
    usage="!np",
    category="info",
)
async def cmd_now_playing(ctx: CommandContext):
    data = await ctx.api_client.now_playing()
    msg = format_now_playing(data)
    await ctx.reply(msg)


@register_command(
    "playlist",
    aliases=["list"],
    description="Show the current queue",
    usage="!playlist",
    category="info",
)
async def cmd_playlist(ctx: CommandContext):
    config = get_bot_config()
    data = await ctx.api_client.get_queue()
    msg = format_queue(data, max_display=config.get("max_queue_display", 10))
    await ctx.reply(msg)


@register_command(
    "search",
    description="Search YouTube for songs",
    usage="!search <query>",
    category="info",
)
async def cmd_search(ctx: CommandContext):
    if not ctx.raw_args:
        await ctx.reply(fmt_error("Usage: !search <query>"))
        return

    await ctx.reply(fmt_searching(ctx.raw_args))

    data = await ctx.api_client.search(ctx.raw_args)
    msg = format_search_results(data)
    await ctx.reply(msg)


@register_command(
    "lyrics",
    description="Get lyrics for a song",
    usage="!lyrics [song name]",
    category="info",
)
async def cmd_lyrics(ctx: CommandContext):
    config = get_bot_config()
    max_len = config.get("max_lyrics_length", 500)

    query = ctx.raw_args.strip()

    try:
        data = await ctx.api_client.get_lyrics(query)
        lyrics_text = data.get("lyrics", "")
        artist = data.get("artist", "")
        title = data.get("title", "")

        if not lyrics_text:
            await ctx.reply(fmt_error("No lyrics found"))
            return

        header = format_lyrics_header(artist, title)
        msg = header + lyrics_text[:max_len]
        await ctx.reply(msg)
    except Exception as e:
        if "404" in str(e) or "No lyrics" in str(e):
            song_desc = f'"{query}"' if query else "the current song"
            await ctx.reply(fmt_error(f"No lyrics found for {song_desc}"))
        else:
            raise


@register_command(
    "history",
    description="Show recently played songs",
    usage="!history",
    category="info",
)
async def cmd_history(ctx: CommandContext):
    data = await ctx.api_client.get_history()
    msg = format_history(data)
    await ctx.reply(msg)


@register_command(
    "status",
    description="Show server status",
    usage="!status",
    category="info",
)
async def cmd_status(ctx: CommandContext):
    data = await ctx.api_client.get_status()
    msg = format_status(data)
    await ctx.reply(msg)


@register_command(
    "help",
    aliases=["h", "commands"],
    description="Show available commands",
    usage="!help",
    category="info",
)
async def cmd_help(ctx: CommandContext):
    config = get_bot_config()
    prefix = config.get("prefix", "!")
    user_role = get_user_role(ctx.user_id)

    # Get commands available to this user
    commands = get_all_commands(ctx.user_id)

    # Group by required role
    role_groups: dict[str, list] = {}
    for cmd in commands:
        req_role = get_command_required_role(cmd.name)
        role_groups.setdefault(req_role, []).append(cmd)

    lines = [
        f"{_c(C_PRIMARY, '🎵 Music Bot Commands')} {_c(C_MUTED, '|')} Your role: {_c(C_CYAN, get_role_display(user_role))}",
        "",
    ]

    # Sort roles from highest to lowest
    sorted_roles = sorted(role_groups.keys(), key=lambda r: ROLE_LEVELS.get(r, 0), reverse=True)

    for role in sorted_roles:
        cmds = role_groups[role]
        if not cmds:
            continue

        lines.append(f"{_c(C_GOLD, '━━ ' + get_role_display(role) + ' Commands ━━')}")

        for cmd in cmds:
            aliases = f" {_c(C_MUTED, '(' + ', '.join(prefix + a for a in cmd.aliases) + ')')}" if cmd.aliases else ""
            lines.append(f"  {_c(C_ACCENT, prefix + cmd.name)}{aliases} {_c(C_MUTED, '—')} {cmd.description}")

        lines.append("")

    await ctx.reply("\n".join(lines))


@register_command(
    "users",
    aliases=["who"],
    description="Show who is in the room",
    usage="!users",
    category="info",
)
async def cmd_users(ctx: CommandContext):
    try:
        response = await ctx.bot.highrise.get_room_users()
        if isinstance(response, tuple) and len(response) == 2 and hasattr(response[0], 'users'):
            # Some versions return (RoomUsersResponse, Error)
            users_list = response[0].users
        elif hasattr(response, 'users'):
            users_list = response.users
        else:
            # Just in case it returns the raw list of tuples
            users_list = response

        if isinstance(users_list, list):
            usernames = []
            for item in users_list:
                if isinstance(item, tuple) and len(item) >= 1:
                    user_obj = item[0]
                    if hasattr(user_obj, 'username'):
                        usernames.append(user_obj.username)
            
            if usernames:
                msg = format_users_list(usernames)
                await ctx.reply(msg)
            else:
                await ctx.reply(fmt_error("Could not parse the room users list."))
        else:
            await ctx.reply(fmt_error("Could not fetch room users."))
    except Exception as e:
        await ctx.reply(fmt_error(f"Error getting users: {e}"))


@register_command(
    "streamurl",
    aliases=["url", "link", "stream"],
    description="Get the direct streaming URL",
    usage="!streamurl",
    category="info",
)
async def cmd_streamurl(ctx: CommandContext):
    await ctx.reply(format_stream_url(ctx.api_client.base_url))
