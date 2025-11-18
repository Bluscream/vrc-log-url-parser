"""
VRChat Log Parser
Reads output_log_*.txt files and extracts world IDs, names, string URLs, and image URLs.
"""

import re
import json
from pathlib import Path
from typing import Dict, List, Optional

from .utils import convert_timestamp
from .classes import World

# Directory containing VRChat log files
LOG_DIR = r"C:\Users\Bluscream\AppData\LocalLow\VRChat\VRChat"


class LogParser:
    """
    Parser for VRChat log files.
    """
    
    def __init__(self, log_dir: str = LOG_DIR):
        """
        Initialize the log parser.
        
        Args:
            log_dir: Directory containing VRChat log files
        """
        self.log_dir = Path(log_dir)
    
    def parse_log_file(
        self,
        file_path: Path,
        skip_strings: bool = False,
        skip_images: bool = False
    ) -> Dict[str, World]:
        """
        Parse a single log file and extract world information.
        
        Args:
            file_path: Path to the log file
            skip_strings: If True, skip parsing string URLs
            skip_images: If True, skip parsing image URLs
        
        Returns a dictionary mapping world IDs to World instances.
        """
        worlds: Dict[str, World] = {}
        
        current_world_id = None
        file_name = file_path.name
        
        # Regex patterns
        timestamp_pattern = re.compile(r'^(\d{4}\.\d{2}\.\d{2} \d{2}:\d{2}:\d{2})')
        world_unpack_pattern = re.compile(r'Unpacking World \((wrld_[a-f0-9-]+)\)')
        world_join_pattern = re.compile(r'Joining (wrld_[a-f0-9-]+):(.+)')
        world_name_pattern = re.compile(r'Entering Room: (.+)')
        string_url_pattern = re.compile(r"\[String Download\] Attempting to load String from URL '([^']+)'")
        image_url_pattern = re.compile(r"\[Image Download\] Attempting to load image from URL '([^']+)'")
        
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                for line_num, line in enumerate(f, start=1):
                    # Extract timestamp from line start
                    timestamp_match = timestamp_pattern.match(line)
                    timestamp_raw = timestamp_match.group(1) if timestamp_match else ""
                    timestamp = convert_timestamp(timestamp_raw) if timestamp_raw else ""
                    
                    # Check for world unpacking
                    match = world_unpack_pattern.search(line)
                    if match:
                        current_world_id = match.group(1)
                        if current_world_id not in worlds:
                            worlds[current_world_id] = World(
                                id=current_world_id,
                                timestamp=timestamp,
                                source=f"{file_name}:{line_num}"
                            )
                        # Update timestamp if this is the first encounter
                        elif not worlds[current_world_id].timestamp:
                            worlds[current_world_id].timestamp = timestamp
                            worlds[current_world_id].source = f"{file_name}:{line_num}"
                        continue
                    
                    # Check for world joining (alternative way to detect world ID)
                    match = world_join_pattern.search(line)
                    if match:
                        current_world_id = match.group(1)
                        instance_id = match.group(2).strip()
                        
                        if current_world_id not in worlds:
                            worlds[current_world_id] = World(
                                id=current_world_id,
                                timestamp=timestamp,
                                instance=instance_id,
                                source=f"{file_name}:{line_num}"
                            )
                        else:
                            # Update timestamp and instance if this is the first encounter
                            if not worlds[current_world_id].timestamp:
                                worlds[current_world_id].timestamp = timestamp
                                worlds[current_world_id].source = f"{file_name}:{line_num}"
                            if not worlds[current_world_id].instance:
                                worlds[current_world_id].instance = instance_id
                        continue
                    
                    # Check for world name
                    match = world_name_pattern.search(line)
                    if match and current_world_id:
                        if not worlds[current_world_id].name:
                            worlds[current_world_id].name = match.group(1)
                        continue
                    
                    # Check for string URL
                    if not skip_strings:
                        match = string_url_pattern.search(line)
                        if match and current_world_id:
                            url = match.group(1)
                            worlds[current_world_id].add_string_url(url)
                            continue
                    
                    # Check for image URL
                    if not skip_images:
                        match = image_url_pattern.search(line)
                        if match and current_world_id:
                            url = match.group(1)
                            worlds[current_world_id].add_image_url(url)
                            continue
                        
        except Exception as e:
            print(f"Error reading {file_path}: {e}")
        
        return worlds
    
    def run(
        self,
        existing_worlds: Optional[List[World]] = None,
        skip_strings: bool = False,
        skip_images: bool = False
    ) -> List[World]:
        """
        Process all log files and return updated list of worlds.
        
        Args:
            existing_worlds: Optional list of existing World instances to merge with
            skip_strings: If True, skip parsing string URLs
            skip_images: If True, skip parsing image URLs
            
        Returns:
            List of World instances
        """
        if not self.log_dir.exists():
            print(f"Error: Directory not found: {self.log_dir}")
            return existing_worlds or []
        
        # Find all output_log_*.txt files and sort by name (chronological order)
        log_files = sorted(self.log_dir.glob("output_log_*.txt"), key=lambda x: x.name)
        
        if not log_files:
            print(f"No output_log_*.txt files found in {self.log_dir}")
            return existing_worlds or []
        
        print(f"Found {len(log_files)} log file(s)")
        
        # Convert existing worlds to dict for easier lookup
        all_worlds: Dict[str, World] = {}
        if existing_worlds:
            for world in existing_worlds:
                all_worlds[world.id] = world
        
        existing_count = len(all_worlds)
        
        # Process all log files
        for log_file in log_files:
            print(f"Processing {log_file.name}...")
            worlds = self.parse_log_file(log_file, skip_strings=skip_strings, skip_images=skip_images)
            
            # Merge results and track counts
            for world_id, world in worlds.items():
                # Count strings and images found in this log file
                string_count = len(world.strings)
                image_count = len(world.images)
                
                if world_id not in all_worlds:
                    # First time seeing this world - create new World instance
                    all_worlds[world_id] = World(
                        id=world.id,
                        name=world.name,
                        timestamp=world.timestamp,
                        instance=world.instance,
                        source=world.source,
                        strings=world.strings.copy(),
                        images=world.images.copy()
                    )
                else:
                    # World already exists - merge it
                    # Get counts before merge to show what was added
                    old_string_count = len(all_worlds[world_id].strings)
                    old_image_count = len(all_worlds[world_id].images)
                    all_worlds[world_id].merge(world)
                    # Calculate new counts after merge
                    string_count = len(all_worlds[world_id].strings) - old_string_count
                    image_count = len(all_worlds[world_id].images) - old_image_count
                
                # Print counts for this world
                if string_count > 0 or image_count > 0:
                    print(f"  Found {string_count} strings, {image_count} images for world {world_id}")
        
        # Convert back to list
        result = [world for world_id, world in all_worlds.items() if world_id]
        result.sort(key=lambda x: x.id)
        
        new_count = len(result) - existing_count
        print(f"\nTotal: {len(result)} unique world(s) (existing: {existing_count}, new/updated: {new_count})")
        
        return result


def main():
    """Main function for standalone execution."""
    parser = LogParser()
    worlds = parser.run()
    
    # Save to file
    output_file = Path("worlds.json")
    result_data = [world.to_dict() for world in worlds]
    result_data.sort(key=lambda x: x.get("id", ""))
    
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(result_data, f, indent=4, ensure_ascii=False)
    
    print(f"Output written to: {output_file.absolute()}")


if __name__ == "__main__":
    main()
