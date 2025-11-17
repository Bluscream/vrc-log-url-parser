#!/usr/bin/env python3
"""
Main entry point for VRChat log parser and asset downloader.
"""

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent))

from src.log_parser import LogParser
from src.downloader import Downloader
from src.classes import World

WORLDS_FILE = "worlds.json"


def load_worlds(file_path: Path) -> List[World]:
    """
    Load worlds from JSON file.
    
    Args:
        file_path: Path to worlds.json file
        
    Returns:
        List of World instances
    """
    if not file_path.exists():
        return []
    
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        if not isinstance(data, list):
            raise ValueError(f"Expected list, got {type(data).__name__}")
        
        worlds = [World.from_dict(world_data) for world_data in data]
        return worlds
    except Exception as e:
        print(f"Warning: Could not load {file_path}: {e}")
        return []


def save_worlds(file_path: Path, worlds: List[World]) -> None:
    """
    Save worlds to JSON file.
    
    Args:
        file_path: Path to worlds.json file
        worlds: List of World instances
    """
    result_data = [world.to_dict() for world in worlds]
    result_data.sort(key=lambda x: x.get("id", ""))
    
    with open(file_path, 'w', encoding='utf-8') as f:
        json.dump(result_data, f, indent=4, ensure_ascii=False)


def main():
    """Main function to run parser and/or downloader."""
    parser = argparse.ArgumentParser(
        description="VRChat log parser and asset downloader",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py                    # Parse logs and download assets
  python main.py --parse            # Only parse logs
  python main.py --download         # Only download assets
  python main.py --skip-strings     # Skip strings in both parser and downloader
  python main.py --skip-images      # Skip images in both parser and downloader
  python main.py --parse --skip-strings  # Only parse, skip strings
  python main.py --download --skip-images  # Only download, skip images
        """
    )
    parser.add_argument(
        '--parse',
        action='store_true',
        help='Parse log files'
    )
    parser.add_argument(
        '--download',
        action='store_true',
        help='Download assets'
    )
    parser.add_argument(
        '--skip-strings',
        action='store_true',
        help='Skip string URLs in parser and downloader'
    )
    parser.add_argument(
        '--skip-images',
        action='store_true',
        help='Skip image URLs in parser and downloader'
    )
    args = parser.parse_args()
    
    # If neither --parse nor --download is specified, do both
    do_parse = args.parse or (not args.parse and not args.download)
    do_download = args.download or (not args.parse and not args.download)
    
    # Load existing worlds
    worlds_file = Path(WORLDS_FILE)
    worlds = load_worlds(worlds_file)
    
    if worlds:
        print(f"Loaded {len(worlds)} existing world(s) from {WORLDS_FILE}")
    
    # Parse logs
    if do_parse:
        print("=" * 60)
        print("PARSING LOG FILES")
        print("=" * 60)
        log_parser = LogParser()
        worlds = log_parser.run(
            existing_worlds=worlds,
            skip_strings=args.skip_strings,
            skip_images=args.skip_images
        )
        save_worlds(worlds_file, worlds)
        print()
    
    # Download assets
    if do_download:
        print("=" * 60)
        print("DOWNLOADING ASSETS")
        print("=" * 60)
        downloader = Downloader()
        worlds = downloader.run(worlds, skip_strings=args.skip_strings, skip_images=args.skip_images)
        save_worlds(worlds_file, worlds)
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
