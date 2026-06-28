"""
Formatter — Unified chat message formatting for Highrise Music Bot
══════════════════════════════════════════════════════════════════
All message styling lives here. Commands import format_* functions
instead of building inline strings.

Highrise colour syntax: <#RRGGBB>text<#ffffff>
"""

# ── Colour Palette ──────────────────────────────────────────────
C_RESET   = "<#ffffff>"
C_PRIMARY = "<#a78bfa>"   # soft purple  — headings / labels
C_ACCENT  = "<#34d399>"   # emerald green — success / playing
C_GOLD    = "<#fbbf24>"   # amber         — points / highlights
C_CYAN    = "<#22d3ee>"   # cyan          — info / titles
C_PINK    = "<#f472b6>"   # pink          — dedications / fun
C_MUTED   = "<#6b7280>"   # grey          — secondary info
C_ERROR   = "<#f87171>"   # red           — errors
C_WARN    = "<#fb923c>"   # orange        — warnings
C_WHITE   = "<#ffffff>"   # reset white


def _c(colour: str, text: str) -> str:
    """Wrap text in a Highrise colour tag, resetting to white after."""
    return f"{colour}{text}{C_WHITE}"


def _label(icon: str, label: str, value: str, label_colour: str = C_CYAN) -> str:
    """Return a formatted label-value line: e.g.  🔊 Volume: 80%"""
    return f"{_c(label_colour, icon + ' ' + label + ':')} {value}"


# ════════════════════════════════════════════════════════════════
# Shared helpers
# ════════════════════════════════════════════════════════════════

def format_duration(seconds: int) -> str:
    """Format seconds into M:SS or H:MM:SS."""
    if not seconds or seconds <= 0:
        return "0:00"
    h = seconds // 3600
    m = (seconds % 3600) // 60
    s = seconds % 60
    return f"{h}:{m:02d}:{s:02d}" if h > 0 else f"{m}:{s:02d}"


def format_song_inline(song: dict, include_requester: bool = True) -> str:
    """One-liner song info: 🎵 Title — Channel ⏱ 3:45 · by User"""
    title     = song.get("title", "Unknown")
    duration  = song.get("durationFormatted") or format_duration(song.get("duration", 0))
    channel   = song.get("channel", "")
    requester = song.get("requestedBy", "")

    out = f"{_c(C_GOLD, '🎵')} {title}"
    if channel:
        out += f"  {_c(C_MUTED, '—')}  {_c(C_CYAN, channel)}"
    out += f"  {_c(C_MUTED, '⏱ ' + duration)}"
    if include_requester and requester:
        out += f"  {_c(C_MUTED, '· by')} {requester}"
    return out


# Backwards-compat alias (old code used format_song)
format_song = format_song_inline


def chunk_text(text: str, max_length: int = 250) -> list:
    """Break text into chunks each under max_length characters."""
    lines = text.split("\n")
    chunks = []
    current = ""
    for line in lines:
        if len(current) + len(line) + 1 <= max_length:
            current = (current + "\n" + line) if current else line
        else:
            if current:
                chunks.append(current)
            while len(line) > max_length:
                chunks.append(line[:max_length])
                line = line[max_length:]
            current = line
    if current:
        chunks.append(current)
    return chunks


# ════════════════════════════════════════════════════════════════
# Music / Info formatters
# ════════════════════════════════════════════════════════════════

def format_now_playing(data: dict) -> str:
    """!np — current song card."""
    if not data.get("isPlaying") or not data.get("song"):
        return f"{_c(C_ERROR, '🔇')} Nothing is playing right now."

    song      = data["song"]
    elapsed   = data.get("elapsedFormatted", "0:00")
    duration  = song.get("durationFormatted", "0:00")
    volume    = data.get("volume", 80)
    title     = song.get("title", "Unknown")
    channel   = song.get("channel", "")
    requester = song.get("requestedBy", "")

    lines = [
        f"{_c(C_ACCENT, '▶ Now Playing')}",
        f"{_c(C_GOLD, '🎵')} {title}",
    ]
    if channel:
        lines.append(_label("🎤", "Artist", _c(C_CYAN, channel)))
    lines.append(_label("⏱", "Time", f"{elapsed} {_c(C_MUTED, '/')} {duration}"))
    lines.append(_label("🔊", "Volume", f"{volume}%"))
    if requester:
        lines.append(_label("👤", "Requested by", requester))
    return "\n".join(lines)


def format_queue(data: dict, max_display: int = 10) -> str:
    """!playlist / !queue — full queue view."""
    current   = data.get("currentSong")
    queue     = data.get("queue", [])
    loop_mode = data.get("loopMode", "off")
    total     = data.get("length", 0)

    loop_icons = {"off": "➡️", "single": "🔂", "queue": "🔁"}
    loop_icon  = loop_icons.get(loop_mode, "➡️")

    lines = []
    if current:
        dur = current.get("durationFormatted", "0:00")
        lines.append(
            f"{_c(C_ACCENT, '▶ Now:')} {current.get('title', 'Unknown')}"
            f"  {_c(C_MUTED, '[' + dur + ']')}"
        )
    else:
        lines.append(f"{_c(C_ERROR, '🔇')} Nothing playing")

    lines.append("")

    if not queue:
        lines.append(f"{_c(C_MUTED, '📭 Queue is empty')}")
    else:
        label = f"📋 Queue — {total} song{'s' if total != 1 else ''}"
        lines.append(f"{_c(C_GOLD, label)}:")
        for i, song in enumerate(queue[:max_display]):
            pos   = song.get("position", i + 1)
            title = song.get("title", "Unknown")
            dur   = song.get("durationFormatted", "0:00")
            lines.append(
                f"  {_c(C_CYAN, str(pos) + '.')} {title}  {_c(C_MUTED, '[' + dur + ']')}"
            )
        if total > max_display:
            lines.append(f"  {_c(C_MUTED, '... and ' + str(total - max_display) + ' more')}")

    lines.append(f"\n{loop_icon} Loop: {_c(C_GOLD, loop_mode)}")
    return "\n".join(lines)


def format_search_results(data: dict) -> str:
    """!search — YouTube results list."""
    results = data.get("results", [])
    query   = data.get("query", "")

    if not results:
        return f"{_c(C_ERROR, '🔍')} No results found for: \"{query}\""

    lines = [f"{_c(C_PRIMARY, '🔍 Search Results')} for \"{query}\":"]
    for r in results:
        idx      = r.get("index", 0)
        title    = r.get("title", "Unknown")
        duration = r.get("durationFormatted", "0:00")
        channel  = r.get("channel", "")
        line = f"  {_c(C_CYAN, str(idx) + '.')} {title}  {_c(C_MUTED, '[' + duration + ']')}"
        if channel:
            line += f"  {_c(C_GOLD, '— ' + channel)}"
        lines.append(line)

    lines.append(f"\n{_c(C_ACCENT, '💡 Use !play <number> or !play <name>')}")
    return "\n".join(lines)


def format_history(data: dict) -> str:
    """!history — recently played songs."""
    entries = data.get("entries", [])
    if not entries:
        return f"{_c(C_MUTED, '📜')} No play history yet."

    lines = [f"{_c(C_GOLD, '📜 Recently Played')}:"]
    for e in entries[:10]:
        idx       = e.get("index", 0)
        title     = e.get("title", "Unknown")
        requester = e.get("requestedBy", "Unknown")
        lines.append(
            f"  {_c(C_CYAN, str(idx) + '.')} {title}"
            f"  {_c(C_MUTED, '(by ' + requester + ')')}"
        )
    return "\n".join(lines)


def format_status(data: dict) -> str:
    """!status — server status overview."""
    uptime    = format_duration(data.get("uptime", 0))
    listeners = data.get("listeners", 0)
    volume    = data.get("volume", 0)
    current   = data.get("currentSong")
    queue     = data.get("queue", {})

    lines = [
        f"{_c(C_PRIMARY, '📡 ' + data.get('server', 'Music Server'))}"
        f"  {_c(C_MUTED, 'v' + str(data.get('version', '?')))}",
        _label("⏲", "Uptime",    uptime),
        _label("👥", "Listeners", str(listeners)),
        _label("🔊", "Volume",    f"{volume}%"),
    ]

    if current:
        elapsed  = current.get("elapsedFormatted", "?")
        dur      = current.get("durationFormatted", "?")
        lines.append(
            f"{_c(C_ACCENT, '▶ Playing:')} {current.get('title', 'Unknown')}"
            f"  {_c(C_MUTED, '[' + elapsed + ' / ' + dur + ']')}"
        )
    else:
        lines.append(f"{_c(C_MUTED, '🔇 Idle')}")

    q_len  = queue.get("length", 0)
    q_loop = queue.get("loopMode", "off")
    lines.append(
        _label("📋", "Queue", f"{q_len} songs  {_c(C_MUTED, '|')}  Loop: {q_loop}")
    )
    return "\n".join(lines)


def format_lyrics_header(artist: str, title: str) -> str:
    """Header line for the lyrics block."""
    if artist and title:
        return f"{_c(C_PRIMARY, '📝 Lyrics:')} {_c(C_CYAN, artist)}  {_c(C_MUTED, '—')}  {title}\n"
    return f"{_c(C_PRIMARY, '📝 Lyrics:')}\n"


def format_stream_url(base_url: str) -> str:
    """!streamurl — streaming link card."""
    stream = f"{base_url}/stream"
    lines = [
        f"{_c(C_PRIMARY, '🎧 Stream URL')}",
        f"{_c(C_CYAN, stream)}",
        f"{_c(C_MUTED, 'Open in browser, VLC, or any audio player.')}",
    ]
    return "\n".join(lines)


def format_users_list(usernames: list) -> str:
    """!users — room occupants."""
    count = len(usernames)
    if not usernames:
        return f"{_c(C_MUTED, '👥')} Nobody else is in the room."
    header = f"{_c(C_PRIMARY, '👥 In this room (' + str(count) + ')')}:"
    return f"{header}\n{', '.join(usernames)}"


# ════════════════════════════════════════════════════════════════
# Economy formatters
# ════════════════════════════════════════════════════════════════

def format_balance(user: str, balance: int) -> str:
    """!balance — point balance card."""
    lines = [
        f"{_c(C_GOLD, '💰 Your Balance')}",
        f"{user}  →  {_c(C_GOLD, str(balance) + ' pts')}",
    ]
    return "\n".join(lines)


def format_point_packs(packs: dict) -> str:
    """!packs — available tip packages."""
    lines = [f"{_c(C_PINK, '💎 Point Packages')}"]
    for pack in packs.values():
        lines.append(
            f"  {_c(C_GOLD, '•')} {_c(C_CYAN, pack['name'])}: {pack['desc']}"
        )
    lines.append(f"\n{_c(C_ACCENT, '💡 Tip the exact amount — 10G = 50 pts')}")
    return "\n".join(lines)


def format_command_costs(costs: dict) -> str:
    """!costs — per-command point prices."""
    cmd_icons = {"play": "▶️", "next": "⏭️", "skip": "⏭️", "dedicate": "💌", "clear": "🗑️"}
    lines = [f"{_c(C_PINK, '💸 Command Costs')}"]
    for cmd, cost in costs.items():
        icon = cmd_icons.get(cmd, "·")
        lines.append(
            f"  {icon} {_c(C_CYAN, '!' + cmd)}: {_c(C_GOLD, str(cost) + ' pts')}"
        )
    lines.append(
        f"\n{_c(C_ACCENT, '⭐ VIP / Admin:')} All commands FREE!"
    )
    return "\n".join(lines)


def format_shop(items: dict) -> str:
    """!shop — item catalogue."""
    lines = [f"{_c(C_PINK, '🛒 Point Shop')}"]
    for item_id, item in items.items():
        icon = item.get("icon", "🎁")
        name = item.get("name", item_id)
        cost = item.get("cost", 0)
        desc = item.get("desc", "")
        lines.append(
            f"\n  {icon} {_c(C_CYAN, name)}  {_c(C_GOLD, str(cost) + ' pts')}"
            f"\n     {_c(C_MUTED, desc)}"
            f"\n     {_c(C_MUTED, 'ID:')} {item_id}"
        )
    lines.append(f"\n{_c(C_ACCENT, '💡 Use !buy <id> to purchase')}")
    return "\n".join(lines)


def format_buy_success(item: dict, new_balance: int) -> str:
    """!buy — successful purchase confirmation."""
    icon = item.get("icon", "🎁")
    name = item.get("name", "Item")
    cost = item.get("cost", 0)
    lines = [
        f"{_c(C_ACCENT, '✅ Purchase Successful!')}",
        f"  {icon} {name}  {_c(C_MUTED, '—')}  {_c(C_GOLD, str(cost) + ' pts')}",
        _label("💰", "New Balance", _c(C_GOLD, str(new_balance) + " pts")),
    ]
    return "\n".join(lines)


def format_insufficient_points(have: int, need: int, cmd: str = "") -> str:
    """Insufficient points error with tip hint."""
    cmd_str = f"!{cmd}" if cmd else "this command"
    lines = [
        f"{_c(C_ERROR, '❌ Insufficient Points')}",
        f"  You have {_c(C_GOLD, str(have) + ' pts')}"
        f"  but {_c(C_CYAN, cmd_str)} costs {_c(C_GOLD, str(need) + ' pts')}",
        f"  {_c(C_MUTED, 'Use !packs to see tip packages.')}",
    ]
    return "\n".join(lines)


def format_points_granted(giver: str, amount: int, recipient: str) -> str:
    return (
        f"{_c(C_GOLD, '💎')} {_c(C_CYAN, giver)} gave "
        f"{_c(C_GOLD, '+' + str(amount) + ' pts')} to {recipient}!"
    )


# ════════════════════════════════════════════════════════════════
# Music action formatters
# ════════════════════════════════════════════════════════════════

def format_play_result(result: dict) -> str:
    """Shared formatter for !play / !queue success response."""
    status = result.get("status", "")
    song   = result.get("song", {})
    pos    = result.get("position", "?")

    if status == "playing":
        return (
            f"{_c(C_ACCENT, '▶ Now Playing')}\n"
            f"{format_song_inline(song)}"
        )
    if status == "queued":
        return (
            f"{_c(C_GOLD, '📋 Queued at #' + str(pos))}\n"
            f"{format_song_inline(song)}"
        )
    return ""


def format_skip(skipped: dict, now_playing: dict) -> str:
    """!skip result."""
    lines = []
    if skipped:
        lines.append(f"{_c(C_GOLD, '⏭️ Skipped:')} {skipped.get('title', 'Unknown')}")
    if now_playing:
        lines.append(f"{_c(C_ACCENT, '▶ Up next:')} {now_playing.get('title', 'Unknown')}")
    else:
        lines.append(f"{_c(C_MUTED, '📭 Queue is now empty')}")
    return "\n".join(lines)


def format_voteskip_vote(username: str, current: int, needed: int) -> str:
    bar = "█" * current + "░" * (needed - current)
    return (
        f"{_c(C_GOLD, '🗳️')} {username} voted to skip!\n"
        f"  {bar}  {_c(C_CYAN, str(current) + '/' + str(needed) + ' votes')}"
    )


def format_voteskip_pass() -> str:
    return f"{_c(C_ACCENT, '🗳️ Vote passed!')} Skipping..."


def format_shuffle(length: int) -> str:
    s = "s" if length != 1 else ""
    return f"{_c(C_GOLD, '🔀 Shuffled!')}  {_c(C_MUTED, str(length) + ' song' + s + ' in queue')}"


def format_loop(mode: str) -> str:
    icons = {"off": "➡️", "single": "🔂", "queue": "🔁"}
    return f"{icons.get(mode, '➡️')} Loop: {_c(C_GOLD, mode)}"


def format_clear(removed: int) -> str:
    s = "s" if removed != 1 else ""
    return f"{_c(C_WARN, '🗑️ Queue cleared!')}  {_c(C_MUTED, str(removed) + ' song' + s + ' removed')}"


def format_remove(index: int, title: str, remaining: int) -> str:
    s = "s" if remaining != 1 else ""
    return (
        f"{_c(C_WARN, '🗑️ Removed')} #{index}: {title}\n"
        f"  {_c(C_MUTED, str(remaining) + ' song' + s + ' remaining')}"
    )


def format_volume(volume: int) -> str:
    if volume == 0:    icon = "🔇"
    elif volume < 33:  icon = "🔈"
    elif volume < 66:  icon = "🔉"
    else:              icon = "🔊"
    return f"{icon} Volume: {_c(C_GOLD, str(volume) + '%')}"


def format_dedicate(song_title: str, to_user: str, from_user: str) -> str:
    lines = [
        f"{_c(C_PINK, '💝 Song Dedicated!')}",
        f"  {_c(C_GOLD, '🎵')} {song_title}",
        f"  {_c(C_PINK, '💌 To:')}  {_c(C_CYAN, to_user)}",
        f"  {_c(C_PINK, '💐 By:')}  {from_user}",
        f"  {_c(C_MUTED, '🔊 TTS playing on stream...')}",
    ]
    return "\n".join(lines)


# ════════════════════════════════════════════════════════════════
# Admin / Moderation formatters
# ════════════════════════════════════════════════════════════════

def format_promote(username: str, role: str) -> str:
    return f"{_c(C_ACCENT, '✅')} {username} promoted to {_c(C_GOLD, role)}"


def format_demote(username: str, old_role: str, new_role: str) -> str:
    return (
        f"{_c(C_WARN, '⬇️ Demoted:')} {username}\n"
        f"  {_c(C_MUTED, old_role + ' → ')}{_c(C_CYAN, new_role)}"
    )


def format_kick(username: str) -> str:
    return f"{_c(C_WARN, '👢 Kicked:')} {username}"


def format_ban(username: str) -> str:
    return f"{_c(C_ERROR, '🔨 Banned:')} {username}"


def format_mute(username: str, minutes: int) -> str:
    return f"{_c(C_WARN, '🔇 Muted:')} {username}  for {_c(C_GOLD, str(minutes) + ' min')}"


def format_config(config: dict, user_role: str) -> str:
    lines = [
        f"{_c(C_PRIMARY, '⚙️ Bot Configuration')}",
        _label("⌨️", "Prefix",           config.get("prefix", "!")),
        _label("⏱",  "Cooldown",         str(config.get("cooldown_seconds", 3)) + "s"),
        _label("📋", "Max queue display", str(config.get("max_queue_display", 10))),
        _label("📝", "Max lyrics length", str(config.get("max_lyrics_length", 500))),
        _label("🌐", "Server",            config.get("server_url", "?")),
        _label("🎖️", "Your role",         _c(C_GOLD, user_role)),
    ]
    return "\n".join(lines)


def format_prefix_changed(old: str, new: str) -> str:
    return (
        f"{_c(C_ACCENT, '✅ Prefix updated')}  {_c(C_MUTED, old + ' →')} {_c(C_GOLD, new)}\n"
        f"  Commands now use: {_c(C_CYAN, new + 'help')}"
    )


def format_free_mode_on(minutes: int) -> str:
    return (
        f"{_c(C_PINK, '🎉 FREE MUSIC MODE — ' + str(minutes) + ' mins!')}\n"
        f"  {_c(C_ACCENT, 'All commands are FREE!')}  💸"
    )


def format_free_mode_off() -> str:
    return (
        f"{_c(C_WARN, '🛑 Free music mode ended.')}\n"
        f"  {_c(C_MUTED, 'Normal pricing restored.')}"
    )


# ════════════════════════════════════════════════════════════════
# Wardrobe / Positions formatters
# ════════════════════════════════════════════════════════════════

def format_outfit_list(presets: dict) -> str:
    if not presets:
        return f"{_c(C_ERROR, '❌')} No outfit presets saved."
    lines = [f"{_c(C_PINK, '👗 Outfit Presets')}:"]
    for name in presets.keys():
        lines.append(f"  {_c(C_CYAN, '•')} {name}")
    lines.append(f"\n{_c(C_MUTED, 'Use !outfit <name> to apply')}")
    return "\n".join(lines)


def format_outfit_applied(name: str) -> str:
    return f"{_c(C_ACCENT, '✅ Outfit applied:')} {_c(C_CYAN, name)}"


def format_outfit_copied(username: str) -> str:
    return f"{_c(C_ACCENT, '✨ Copied outfit from')} {_c(C_CYAN, username)}!"


def format_positions_list(positions: dict) -> str:
    if not positions:
        return f"{_c(C_MUTED, '📍')} No saved positions yet."
    lines = [f"{_c(C_PRIMARY, '📍 Saved Positions')}:"]
    for name in positions.keys():
        lines.append(f"  {_c(C_CYAN, '•')} {name}")
    lines.append(f"\n{_c(C_MUTED, 'Use !tp <name> to teleport')}")
    return "\n".join(lines)


def format_teleport(name: str) -> str:
    return f"{_c(C_ACCENT, '📍 Teleported to:')} {_c(C_CYAN, name)}"


# ════════════════════════════════════════════════════════════════
# Generic one-liners
# ════════════════════════════════════════════════════════════════

def fmt_error(msg: str) -> str:
    return f"{_c(C_ERROR, '❌')} {msg}"


def fmt_warn(msg: str) -> str:
    return f"{_c(C_WARN, '⚠️')} {msg}"


def fmt_ok(msg: str) -> str:
    return f"{_c(C_ACCENT, '✅')} {msg}"


def fmt_searching(query: str) -> str:
    return f"{_c(C_CYAN, '🔍 Searching:')} \"{query}\"..."
