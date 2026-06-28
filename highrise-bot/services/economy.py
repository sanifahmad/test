import json
import os
from pathlib import Path
import asyncio

class EconomyManager:
    """Manages user point balances and tip transactions."""
    
    # Command costs
    COMMAND_COSTS = {
        "play": 10,
        "next": 10,
        "clear": 20
    }
    
    POINT_PACKS = {
        "starter": {"name": "Starter Pack", "gold": 10, "points": 50, "desc": "10 Gold = 50 pts"},
        "basic": {"name": "Basic Pack", "gold": 50, "points": 300, "desc": "50 Gold = 300 pts (50 bonus!)"},
        "premium": {"name": "Premium Pack", "gold": 100, "points": 700, "desc": "100 Gold = 700 pts (200 bonus!)"},
        "mega": {"name": "Mega Pack", "gold": 500, "points": 4000, "desc": "500 Gold = 4000 pts (1500 bonus!)"},
        "vip": {"name": "VIP Pack", "gold": 1000, "points": 10000, "desc": "1000 Gold = 10000 pts (5000 bonus!)"}
    }
    
    def __init__(self, balance_file="data/balances.json"):
        self.balance_file = balance_file
        self.balances = {}
        self.lock = asyncio.Lock()
        self.is_free_mode = False
        self.load_balances()
    
    def load_balances(self):
        try:
            if os.path.exists(self.balance_file):
                with open(self.balance_file, 'r', encoding='utf-8') as f:
                    self.balances = json.load(f)
            else:
                self.balances = {}
        except Exception as e:
            print(f"Economy load error: {e}")
            self.balances = {}
            
    def save_balances(self):
        try:
            Path(self.balance_file).parent.mkdir(parents=True, exist_ok=True)
            with open(self.balance_file, 'w', encoding='utf-8') as f:
                json.dump(self.balances, f, indent=4)
        except Exception as e:
            print(f"Economy save error: {e}")
            
    async def get_balance(self, user_id: str) -> int:
        async with self.lock:
            return self.balances.get(str(user_id), 0)
            
    async def add_points(self, user_id: str, amount: int) -> int:
        async with self.lock:
            uid = str(user_id)
            current = self.balances.get(uid, 0)
            self.balances[uid] = current + amount
            self.save_balances()
            return self.balances[uid]
            
    async def deduct_points(self, user_id: str, amount: int) -> bool:
        if self.is_free_mode:
            return True
            
        async with self.lock:
            uid = str(user_id)
            current = self.balances.get(uid, 0)
            if current < amount:
                return False
            self.balances[uid] = current - amount
            self.save_balances()
            return True
            
    def get_pack_by_gold(self, gold_amount: int):
        for pack_id, pack in self.POINT_PACKS.items():
            if pack["gold"] == gold_amount:
                return pack
        return None

    async def process_tip(self, user_id: str, gold_amount: int) -> tuple[int, str]:
        """
        Process a tip and convert to points.
        Returns: (points_added, pack_name_or_custom)
        """
        pack = self.get_pack_by_gold(gold_amount)
        if pack:
            points = pack["points"]
            await self.add_points(user_id, points)
            return points, pack["name"]
        
        # Custom amount: 10 gold = 50 points
        points = (gold_amount // 10) * 50
        if points > 0:
            await self.add_points(user_id, points)
            return points, "Custom Tip"
            
        return 0, ""

# Singleton instance
economy_manager = EconomyManager()
