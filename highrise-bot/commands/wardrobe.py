"""
Wardrobe Commands - Manage bot outfits and copy user outfits
"""

import json
import os
from highrise import Item
from commands.registry import register_command, CommandContext
from services.permissions import has_role
from utils.formatter import (
    format_outfit_list, format_outfit_applied, format_outfit_copied, fmt_error
)

def load_presets():
    try:
        path = "data/outfits/outfit_presets.json"
        if os.path.exists(path):
            with open(path, 'r', encoding='utf-8') as f:
                return json.load(f)
    except Exception as e:
        print(f"Error loading presets: {e}")
    return {}

@register_command(
    "outfit",
    description="Change the bot's outfit to a preset or list them (Admin only)",
    usage="!outfit <name> OR !outfit list",
    category="admin",
)
async def cmd_outfit(ctx: CommandContext):
    if not has_role(ctx.user.id, "admin"):
        await ctx.reply(fmt_error("Admin access required."))
        return

    if not ctx.raw_args:
        await ctx.reply(fmt_error("Usage: !outfit <name> OR !outfit list"))
        return

    name = ctx.raw_args.strip().lower()
    presets = load_presets()

    if not presets:
        await ctx.reply(fmt_error("No outfit presets found in database."))
        return

    if name == "list":
        await ctx.reply(format_outfit_list(presets))
        return

    # Check if preset exists
    if name not in presets:
        await ctx.reply(fmt_error(f"Outfit '{name}' not found. Use '!outfit list'"))
        return

    # To wear an outfit, we don't just send the 3 items, we should keep the current outfit
    # and REPLACE the matching categories. 
    # Highrise API set_outfit completely replaces the outfit.
    # So we need to fetch the bot's current outfit, override with preset, and save.
    try:
        # Get bot's current outfit
        current_outfit_res = await ctx.bot.highrise.get_user_outfit(ctx.bot.highrise.my_id)
        current_items = current_outfit_res.outfit
        
        preset_items = presets[name].values()
        
        # Build new outfit list
        new_outfit = []
        # Add all preset items
        for item_id in preset_items:
            new_outfit.append(Item(type="clothing", amount=1, id=item_id, account_bound=False, active_palette=-1))
            
        # We should really preserve things like body, head, eyes, mouth.
        # It's tricky to know which categories the preset overrides just by ID, 
        # but item IDs usually start with the category e.g., 'shirt-', 'pants-'.
        preset_categories = [item_id.split('-')[0] for item_id in preset_items]
        
        for item in current_items:
            cat = item.id.split('-')[0]
            if cat not in preset_categories:
                new_outfit.append(item)
                
        await ctx.bot.highrise.set_outfit(new_outfit)
        await ctx.reply(format_outfit_applied(name))
    except Exception as e:
        await ctx.reply(fmt_error(f"Error changing outfit: {e}"))

@register_command(
    "copyoutfit",
    description="Bot instantly copies a user's outfit (Admin/VIP only)",
    usage="!copyoutfit @username",
    category="admin",
)
async def cmd_copyoutfit(ctx: CommandContext):
    if not (has_role(ctx.user.id, "admin") or has_role(ctx.user.id, "vip")):
        await ctx.reply(fmt_error("VIP or Admin access required."))
        return

    if not ctx.raw_args:
        await ctx.reply(fmt_error("Usage: !copyoutfit @username"))
        return

    target_name = ctx.raw_args.strip().lstrip("@").lower()
    
    # Find user ID
    room_users = await ctx.bot.highrise.get_room_users()
    target_id = None
    if hasattr(room_users, "content"):
        for room_user, _ in room_users.content:
            if room_user.username.lower() == target_name:
                target_id = room_user.id
                break
                
    if not target_id:
        await ctx.reply(fmt_error(f"User '{target_name}' not found in room."))
        return
        
    try:
        # Get the target user's outfit
        outfit_res = await ctx.bot.highrise.get_user_outfit(target_id)
        if not outfit_res or not hasattr(outfit_res, 'outfit'):
            await ctx.reply(fmt_error("Could not read their outfit."))
            return
            
        # Set the bot's outfit to match exactly
        await ctx.bot.highrise.set_outfit(outfit_res.outfit)
        await ctx.reply(format_outfit_copied(target_name))
    except Exception as e:
        # Highrise will throw an error if the bot doesn't own all the items in the target's outfit.
        await ctx.reply(fmt_error("I don't own some of those clothing items!"))
        print(f"Copy outfit error: {e}")
