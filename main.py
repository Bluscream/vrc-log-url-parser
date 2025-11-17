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
from src.server import AssetServer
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
  python main.py --skip-existing    # Skip downloading files that already exist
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
    parser.add_argument(
        '--skip-existing',
        action='store_true',
        help='Skip downloading files that already exist'
    )
    
    # Server arguments
    parser.add_argument(
        '--server',
        action='store_true',
        help='Start web server to serve downloaded assets'
    )
    parser.add_argument(
        '--port',
        type=int,
        default=80,
        help='HTTP port for web server (default: 80)'
    )
    parser.add_argument(
        '--https-port',
        type=int,
        default=None,
        help='HTTPS port for web server (default: 443, requires --ssl-cert and --ssl-key)'
    )
    parser.add_argument(
        '--ssl-cert',
        type=str,
        default=None,
        help='Path to SSL certificate file for HTTPS'
    )
    parser.add_argument(
        '--ssl-key',
        type=str,
        default=None,
        help='Path to SSL private key file for HTTPS'
    )
    parser.add_argument(
        '--base-dir',
        type=str,
        default='www',
        help='Base directory for web server (default: www)'
    )
    parser.add_argument(
        '--worlds-file',
        type=str,
        default='worlds.json',
        help='Path to worlds.json for URL mapping (default: worlds.json)'
    )
    parser.add_argument(
        '--respond-with',
        type=int,
        help='HTTP status code to respond with for all requests'
    )
    parser.add_argument(
        '--black-pixel',
        action='store_true',
        help='Respond to all image requests with a black pixel'
    )
    parser.add_argument(
        '--custom-image',
        type=str,
        help='Path or URL to custom image for image requests'
    )
    parser.add_argument(
        '--custom-names',
        type=str,
        help='Comma-separated list of names to inject into user lists'
    )
    parser.add_argument(
        '--custom-ids',
        type=str,
        help='Comma-separated list of user IDs to inject into user lists'
    )
    parser.add_argument(
        '--replace-mode',
        type=str,
        choices=['empty', 'prepend', 'append', 'inject'],
        default='append',
        help='How to handle user lists: empty/prepend/append/inject (default: append)'
    )
    
    args = parser.parse_args()
    
    # Validate server arguments
    if args.black_pixel and args.custom_image:
        print("Error: Cannot specify both --black-pixel and --custom-image")
        return 1
    
    # If neither --parse nor --download is specified, do both (unless --server is specified)
    do_parse = args.parse or (not args.parse and not args.download and not args.server)
    do_download = args.download or (not args.parse and not args.download and not args.server)
    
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
        worlds = downloader.run(
            worlds,
            skip_strings=args.skip_strings,
            skip_images=args.skip_images,
            skip_existing=args.skip_existing
        )
        save_worlds(worlds_file, worlds)
    
    # Start web server
    if args.server:
        print("=" * 60)
        print("STARTING WEB SERVER")
        print("=" * 60)
        
        # Parse custom names and IDs
        custom_names = [name.strip() for name in args.custom_names.split(',')] if args.custom_names else []
        custom_ids = [id.strip() for id in args.custom_ids.split(',')] if args.custom_ids else []
        
        # Enable HTTPS on port 443 by default if SSL cert/key are provided
        https_port = args.https_port
        if https_port is None and (args.ssl_cert or args.ssl_key):
            https_port = 443
        
        server = AssetServer(
            port=args.port,
            https_port=https_port,
            base_dir=args.base_dir,
            worlds_file=args.worlds_file,
            respond_with=args.respond_with,
            black_pixel=args.black_pixel,
            custom_image=args.custom_image,
            custom_names=custom_names,
            custom_ids=custom_ids,
            replace_mode=args.replace_mode,
            ssl_cert=args.ssl_cert,
            ssl_key=args.ssl_key
        )
        
        server.start()
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
