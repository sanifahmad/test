"""
Main — Highrise Music Bot Entry Point

Usage:
    python main.py

Or using the Highrise CLI:
    highrise bot:MusicBot <room_id> <api_token>
"""

import os
import sys

from dotenv import load_dotenv

# Load .env before anything else
load_dotenv()

from config.settings import load_bot_config, load_permissions
from utils.logger import Logger

log = Logger("Main")


def main():
    """Start the Highrise Music Bot."""
    # Load configs
    load_bot_config()
    load_permissions()

    # Get credentials from environment
    room_id = os.getenv("HIGHRISE_ROOM_ID", "")
    api_token = os.getenv("HIGHRISE_API_TOKEN", "")

    if not room_id or room_id == "your-room-id-here":
        log.error("Missing HIGHRISE_ROOM_ID in .env file!")
        log.error("Get your Room ID from the Highrise app (Share this room)")
        sys.exit(1)

    if not api_token or api_token == "your-api-token-here":
        log.error("Missing HIGHRISE_API_TOKEN in .env file!")
        log.error("Get your API token from https://create.highrise.game")
        sys.exit(1)

    log.info("Starting Highrise Music Bot...")
    log.info(f"Room ID: {room_id}")
    log.info(f"API Token: {'*' * (len(api_token) - 4) + api_token[-4:]}")

    # Use the Highrise SDK's built-in runner
    import asyncio
    import sys
    from types import ModuleType

    # Monkey patch pkg_resources to fix Python 3.14 compat in Highrise SDK
    if "pkg_resources" not in sys.modules:
        mock_pkg = ModuleType("pkg_resources")
        class MockDist:
            version = "25.1.0"
        mock_pkg.get_distribution = lambda x: MockDist()
        sys.modules["pkg_resources"] = mock_pkg

    from highrise.__main__ import BotDefinition, main as hr_main, arun

    # Import bot to register commands
    from bot import MusicBot

    bot_definition = BotDefinition(
        bot=MusicBot(),
        room_id=room_id,
        api_token=api_token,
    )

    try:
        arun(hr_main([bot_definition]))
    except KeyboardInterrupt:
        log.warn("Bot stopped by user")
    except Exception as e:
        log.error(f"Bot crashed: {e}")
        if hasattr(e, "exceptions"):
            for idx, sub_e in enumerate(e.exceptions):
                log.error(f"Sub-exception {idx}: {sub_e}")
                import traceback
                traceback.print_exception(type(sub_e), sub_e, sub_e.__traceback__)
        sys.exit(1)


if __name__ == "__main__":
    main()
