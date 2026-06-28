"""
Shop Commands - View and purchase items with points
"""

from commands.registry import register_command, CommandContext
from services.economy import economy_manager
from services.permissions import grant_temp_role
from utils.formatter import (
    format_shop, format_buy_success, format_insufficient_points, fmt_error
)
import json
import os

def load_shop_items():
    path = "data/shop.json"
    if os.path.exists(path):
        try:
            with open(path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            print(f"Error loading shop config: {e}")
    return {}

@register_command(
    "shop",
    description="View the point shop",
    usage="!shop",
    category="economy",
)
async def cmd_shop(ctx: CommandContext):
    shop_items = load_shop_items()
    if not shop_items:
        await ctx.reply(fmt_error("Shop is currently empty or unavailable."))
        return
    await ctx.reply(format_shop(shop_items))


@register_command(
    "buy",
    description="Purchase an item from the shop",
    usage="!buy <item_id>",
    category="economy",
)
async def cmd_buy(ctx: CommandContext):
    if not ctx.raw_args:
        await ctx.reply(fmt_error("Usage: !buy <item_id>\nUse !shop to see items."))
        return

    item_id = ctx.raw_args.strip().lower()
    shop_items = load_shop_items()

    if item_id not in shop_items:
        await ctx.reply(fmt_error(f"Item '{item_id}' not found. Use !shop to see valid IDs."))
        return

    item = shop_items[item_id]
    cost = item.get("cost", 0)

    # Try to deduct points
    balance = await economy_manager.get_balance(ctx.user.id)
    if balance < cost or not await economy_manager.deduct_points(ctx.user.id, cost):
        await ctx.reply(format_insufficient_points(balance, cost, f"buy {item_id}"))
        return

    # Purchase successful, execute effect
    new_balance = balance - cost
    await ctx.reply(format_buy_success(item, new_balance))

    try:
        if item_id == "skip":
            await ctx.api_client.skip_song()
            await ctx.bot.highrise.chat(f"⏭️ {ctx.username} used a shop item to force skip the song!")
            
        elif item_id.startswith("emote"):
            emote_id = item.get("emote_id")
            if emote_id:
                await ctx.bot.highrise.send_emote(emote_id, ctx.bot.highrise.my_id)
                await ctx.bot.highrise.chat(f"🕺 {ctx.username} made me dance!")
                
        elif item_id == "vip":
            grant_temp_role(ctx.user.id, "vip")
            await ctx.bot.highrise.chat(f"⭐ {ctx.username} just bought Temporary VIP status!")
            
    except Exception as e:
        print(f"Error executing shop item effect: {e}")
        # Refund points on failure?
        await economy_manager.add_points(ctx.user.id, cost)
        await ctx.reply(fmt_error("Failed to use item. Your points have been refunded."))
