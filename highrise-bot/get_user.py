import asyncio
from highrise import WebAPI

async def run():
    w = WebAPI()
    # Mock bot session
    class MockBot:
        pass
    w.api_token = '41a91929d765df345ebca83e5d79b684832bd374d9ef6e3539239578f9bf1bca'
    
    try:
        res = await w.get_users(username='paul_sanif', limit=1)
        if isinstance(res, tuple):
            users = res[0].users
        else:
            users = res.users
        print("USER_ID=" + users[0].id)
    except Exception as e:
        print("Error:", e)

asyncio.run(run())
