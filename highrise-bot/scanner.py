import asyncio
import os
import json
from dotenv import load_dotenv

# Monkey patch pkg_resources to fix Python 3.14 compat in Highrise SDK
import sys
from types import ModuleType
if "pkg_resources" not in sys.modules:
    mock_pkg = ModuleType("pkg_resources")
    class MockDist:
        version = "25.1.0"
    mock_pkg.get_distribution = lambda x: MockDist()
    sys.modules["pkg_resources"] = mock_pkg

from highrise.__main__ import BotDefinition, main as hr_main, arun
from highrise import BaseBot, SessionMetadata

load_dotenv()
room_id = os.getenv("HIGHRISE_ROOM_ID", "")
api_token = os.getenv("HIGHRISE_API_TOKEN", "")

class ScannerBot(BaseBot):
    async def on_start(self, session_metadata: SessionMetadata) -> None:
        try:
            res = await self.highrise.get_room_users()
            if isinstance(res, tuple):
                users = res[0].content
            elif hasattr(res, 'content'):
                users = res.content
            else:
                users = res.users
            
            output = []
            for item in users:
                user = item[0]
                output.append({"username": user.username, "id": user.id})
                
            with open("users.json", "w") as f:
                json.dump(output, f)
                
        except Exception as e:
            with open("users.json", "w") as f:
                json.dump({"error": str(e)}, f)
        finally:
            os._exit(0)

bot_def = BotDefinition(ScannerBot(), room_id, api_token)
arun(hr_main([bot_def]))
