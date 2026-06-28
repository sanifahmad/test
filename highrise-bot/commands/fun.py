"""
Fun Commands — dance, emotes, vibes
"""

import random
from commands.registry import register_command, CommandContext
from utils.formatter import _c, C_GOLD, C_CYAN, C_ERROR, C_ACCENT, C_MUTED, C_WARN


@register_command(
    "dance",
    description="Make the bot dance",
    usage="!dance",
    category="fun",
)
async def cmd_dance(ctx: CommandContext):
    # Some common Highrise dance emotes
    dances = [
        "dance-macarena",
        "dance-tiktok8",
        "dance-blackpink",
        "dance-shoppingcart",
        "dance-russian",
        "dance-weird",
        "emote-lust",
        "emote-snake",
    ]
    dance = random.choice(dances)
    await ctx.bot.highrise.send_emote(dance, ctx.bot.highrise.my_id)
    await ctx.reply(_c(C_GOLD, "🕺 Let's groove!"))


@register_command(
    "vibe",
    description="Check the vibe of the room based on current song",
    usage="!vibe",
    category="fun",
)
async def cmd_vibe(ctx: CommandContext):
    np_res = await ctx.api_client.now_playing()
    if not np_res.get("isPlaying") or np_res.get("isSilence"):
        await ctx.reply(f"{_c(C_ERROR, '🔇 The room is quiet... type !play to start the party!')}")
        return

    song = np_res.get("song", {})
    title = song.get("title", "").lower()
    
    # Simple keyword checking for "vibes"
    if any(w in title for w in ["lofi", "chill", "relax", "study"]):
        msg = _c(C_CYAN, "☕ The vibes are chill and relaxed right now. Take a deep breath.")
        emote = "emote-peace"
    elif any(w in title for w in ["phonk", "bass", "party", "club", "remix"]):
        msg = _c(C_ERROR, "🔥 The vibes are crazy! Everyone to the dancefloor!")
        emote = "dance-tiktok8"
    elif any(w in title for w in ["sad", "cry", "broken", "lonely"]):
        msg = _c(C_MUTED, "🌧️ The vibes are in the feels...")
        emote = "emote-sad"
    else:
        msg = _c(C_GOLD, "🎶 The vibes are immaculate! We're jamming to") + f" {song.get('title')}"
        emote = "dance-macarena"

    await ctx.bot.highrise.send_emote(emote, ctx.bot.highrise.my_id)
    await ctx.reply(msg)
