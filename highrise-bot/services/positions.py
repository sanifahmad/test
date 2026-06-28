import json
import os
from pathlib import Path
from highrise import Position

class PositionManager:
    """Manages saved teleport positions for the bot and users."""
    
    def __init__(self, positions_file="data/positions.json"):
        self.positions_file = positions_file
        self.positions = {}
        self.load_positions()
        
    def load_positions(self):
        try:
            if os.path.exists(self.positions_file):
                with open(self.positions_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    # Convert dicts back to highrise Position objects
                    self.positions = {
                        name: Position(pos["x"], pos["y"], pos["z"], pos.get("facing", "FrontRight"))
                        for name, pos in data.items()
                    }
            else:
                self.positions = {}
        except Exception as e:
            print(f"Error loading positions: {e}")
            self.positions = {}
            
    def save_positions(self):
        try:
            Path(self.positions_file).parent.mkdir(parents=True, exist_ok=True)
            # Convert Position objects to dicts for JSON
            data = {
                name: {"x": pos.x, "y": pos.y, "z": pos.z, "facing": pos.facing}
                for name, pos in self.positions.items()
            }
            with open(self.positions_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=4)
        except Exception as e:
            print(f"Error saving positions: {e}")

    def add_position(self, name: str, position: Position):
        self.positions[name.lower()] = position
        self.save_positions()
        
    def remove_position(self, name: str) -> bool:
        name_lower = name.lower()
        if name_lower in self.positions:
            del self.positions[name_lower]
            self.save_positions()
            return True
        return False
        
    def get_position(self, name: str) -> Position | None:
        return self.positions.get(name.lower())
        
    def get_all_names(self) -> list[str]:
        return list(self.positions.keys())

# Singleton instance
position_manager = PositionManager()
