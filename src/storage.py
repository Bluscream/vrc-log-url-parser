"""
Storage operations for worlds data.
"""

import json
from pathlib import Path
from typing import List

from .classes import World
from .exceptions import StorageError


def load_worlds(file_path: Path) -> List[World]:
    """
    Load worlds from JSON file.
    
    Args:
        file_path: Path to worlds.json file
        
    Returns:
        List of World instances
        
    Raises:
        StorageError: If loading fails
    """
    if not file_path.exists():
        return []
    
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        if not isinstance(data, list):
            raise StorageError(f"Expected list, got {type(data).__name__}")
        
        return [World.from_dict(world_data) for world_data in data]
    except StorageError:
        raise
    except Exception as e:
        raise StorageError(f"Could not load {file_path}: {e}") from e


def save_worlds(file_path: Path, worlds: List[World]) -> None:
    """
    Save worlds to JSON file.
    
    Args:
        file_path: Path to worlds.json file
        worlds: List of World instances
        
    Raises:
        StorageError: If saving fails
    """
    try:
        result_data = [world.to_dict() for world in worlds]
        result_data.sort(key=lambda x: x.get("id", ""))
        
        # Ensure parent directory exists
        file_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(result_data, f, indent=4, ensure_ascii=False)
    except Exception as e:
        raise StorageError(f"Could not save {file_path}: {e}") from e
