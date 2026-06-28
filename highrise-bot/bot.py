"""
MusicBot — Highrise BaseBot subclass with command dispatch
"""

from highrise import BaseBot, User, SessionMetadata, CurrencyItem, Item

from commands.registry import dispatch
from services.api_client import MusicServerClient
from services.permissions import grant_temp_role
from config.settings import get_bot_config
from utils.logger import Logger

# Import command modules to trigger registration via decorators
import commands.music      # noqa: F401
import commands.info       # noqa: F401
import commands.admin      # noqa: F401
import commands.fun        # noqa: F401
import commands.dedicate   # noqa: F401
import commands.economy    # noqa: F401
import commands.wardrobe   # noqa: F401
import commands.positions  # noqa: F401
import commands.moderation # noqa: F401
import commands.shop       # noqa: F401

from services.economy import economy_manager

log = Logger("MusicBot")


class MusicBot(BaseBot):
    """Highrise music bot with command-based control of the streaming server."""

    api_client: MusicServerClient | None = None

    async def on_start(self, session_metadata: SessionMetadata) -> None:
        """Called when the bot connects to the room."""
        config = get_bot_config()

        # Initialize the music server API client
        self.api_client = MusicServerClient(
            base_url=config.get("server_url", "http://localhost:3000"),
            api_key=config.get("server_api_key", ""),
        )

        log.success("════════════════════════════════════════════════")
        log.success("  🎵  Highrise Music Bot Connected!")
        log.success(f"  🆔  Bot ID: {session_metadata.user_id}")
        log.success(f"  🔗  Server: {config.get('server_url')}")
        log.success(f"  ⚡  Prefix: {config.get('prefix', '!')}")
        log.success("════════════════════════════════════════════════")

        # Send a welcome message to the room, including the stream link so
        # users who are already present can connect without rejoining.
        prefix = config.get("prefix", "!")
        server_url = config.get("server_url", "http://localhost:3000").rstrip("/")
        listen_url = f"{server_url}/stream"

        await self.highrise.chat(
            f"🎵 Music Bot is online! Type {prefix}help to see commands.\n"
            f"🔗 Stream link (tap to listen): {listen_url}"
        )

    async def on_chat(self, user: User, message: str) -> None:
        """Called when any user sends a chat message."""
        if not self.api_client:
            return

        # Dispatch to command system
        try:
            await dispatch(message, user, self, self.api_client)
        except Exception as e:
            log.error(f"Dispatch error: {e}")
            try:
                await self.highrise.chat(f"❌ An error occurred: {str(e)}")
            except Exception:
                pass

    async def on_whisper(self, user: User, message: str) -> None:
        """Called when a user whispers the bot."""
        if not self.api_client:
            return

        # Dispatch with is_whisper=True
        try:
            await dispatch(message, user, self, self.api_client, is_whisper=True)
        except Exception as e:
            log.error(f"Whisper dispatch error: {e}")
            try:
                await self.highrise.send_whisper(user.id, f"❌ An error occurred: {str(e)}")
            except Exception:
                pass

    async def on_tip(self, sender: User, receiver: User, tip: CurrencyItem | Item) -> None:
        """Called when a tip is sent in the room."""
        # Only care if the bot is the receiver and it's gold
        if receiver.id != self.highrise.my_id:
            return
            
        if not isinstance(tip, CurrencyItem) or tip.type != "gold":
            return
            
        amount = tip.amount
        log.success(f"Received {amount} gold tip from {sender.username}!")
        
        # Tipping rewards logic
        points, pack_name = await economy_manager.process_tip(sender.id, amount)
        
        if amount >= 100:
            grant_temp_role(sender.id, "vip")
            await self.highrise.chat(f"👑 LEGENDARY! Thank you {sender.username} for {amount}g! You got the {pack_name} (+{points}pts) & VIP role!")
            await self.highrise.send_emote("emote-lust", self.highrise.my_id)
        elif amount >= 50:
            grant_temp_role(sender.id, "vip")
            await self.highrise.chat(f"🎉 INCREDIBLE! Thank you {sender.username} for {amount}g! You got the {pack_name} (+{points}pts) & VIP role!")
            await self.highrise.send_emote("dance-tiktok8", self.highrise.my_id)
        elif amount >= 10:
            grant_temp_role(sender.id, "vip")
            await self.highrise.chat(f"💖 Thank you {sender.username} for {amount}g! You got the {pack_name} (+{points}pts) & VIP role!")
            await self.highrise.send_emote("dance-macarena", self.highrise.my_id)
        else:
            await self.highrise.chat(f"🙏 Thanks for the {amount}g tip, {sender.username}! (+{points}pts)")
            await self.highrise.send_emote("emote-hello", self.highrise.my_id)

    async def on_user_join(self, user: User, position: getattr(getattr(__import__('highrise'), 'models', None), 'Position', object) | str) -> None:
        """Called when a user joins the room."""
        log.info(f"User joined: {user.username}")

    async def on_user_leave(self, user: User) -> None:
        """Called when a user leaves the room."""
        log.info(f"User left: {user.username}")
