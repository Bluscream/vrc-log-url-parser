"""
VRChat Log Parser
Reads output_log_*.txt files and extracts world IDs, names, string URLs, and image URLs.
"""

import re
from pathlib import Path
from typing import Dict, List, Optional

from .utils import convert_timestamp
from .classes import World
from .config import ParserConfig, default_config
from .exceptions import LogParseError


# Regex patterns compiled at module level for performance
TIMESTAMP_PATTERN = re.compile(r'^(\d{4}\.\d{2}\.\d{2} \d{2}:\d{2}:\d{2})')
WORLD_UNPACK_PATTERN = re.compile(r'Unpacking World \((wrld_[a-f0-9-]+)\)')
WORLD_JOIN_PATTERN = re.compile(r'Joining (wrld_[a-f0-9-]+):(.+)')
WORLD_NAME_PATTERN = re.compile(r'Entering Room: (.+)')
STRING_URL_PATTERN = re.compile(r"\[String Download\] Attempting to load String from URL '([^']+)'")
IMAGE_URL_PATTERN = re.compile(r"\[Image Download\] Attempting to load image from URL '([^']+)'")


class LogParser:
    """
    Parser for VRChat log files.
    """
    
    def __init__(self, config: ParserConfig | None = None):
        """
        Initialize the log parser.
        
        Args:
            config: Parser configuration (uses default if not provided)
        """
        self.config = config or default_config.parser
        self.log_dir = self.config.log_dir
    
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
        current_world_id: str | None = None
        file_name = file_path.name
        
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                for line_num, line in enumerate(f, start=1):
                    timestamp = self._extract_timestamp(line)
                    current_world_id = self._process_line(
                        line, line_num, file_name, worlds, current_world_id, 
                        timestamp, skip_strings, skip_images
                    )
        except Exception as e:
            raise LogParseError(f"Error reading {file_path}: {e}") from e
        
        return worlds
    
    @staticmethod
    def _extract_timestamp(line: str) -> str:
        """Extract and convert timestamp from log line."""
        match = TIMESTAMP_PATTERN.match(line)
        if match:
            return convert_timestamp(match.group(1)) or ""
        return ""
    
    def _process_line(
        self,
        line: str,
        line_num: int,
        file_name: str,
        worlds: Dict[str, World],
        current_world_id: str | None,
        timestamp: str,
        skip_strings: bool,
        skip_images: bool
    ) -> str | None:
        """Process a single log line and return updated current_world_id."""
        # Check for world unpacking
        if match := WORLD_UNPACK_PATTERN.search(line):
            world_id = match.group(1)
            self._handle_world_unpack(worlds, world_id, timestamp, file_name, line_num)
            return world_id
        
        # Check for world joining
        if match := WORLD_JOIN_PATTERN.search(line):
            world_id = match.group(1)
            instance_id = match.group(2).strip()
            self._handle_world_join(worlds, world_id, instance_id, timestamp, file_name, line_num)
            return world_id
        
        # Check for world name
        if current_world_id and (match := WORLD_NAME_PATTERN.search(line)):
            self._handle_world_name(worlds, current_world_id, match.group(1))
            return current_world_id
        
        # Check for string URL
        if not skip_strings and current_world_id and (match := STRING_URL_PATTERN.search(line)):
            worlds[current_world_id].add_string_url(match.group(1))
            return current_world_id
        
        # Check for image URL
        if not skip_images and current_world_id and (match := IMAGE_URL_PATTERN.search(line)):
            worlds[current_world_id].add_image_url(match.group(1))
            return current_world_id
        
        return current_world_id
    
    @staticmethod
    def _handle_world_unpack(
        worlds: Dict[str, World],
        world_id: str,
        timestamp: str,
        file_name: str,
        line_num: int
    ) -> None:
        """Handle world unpacking event."""
        if world_id not in worlds:
            worlds[world_id] = World(
                id=world_id,
                timestamp=timestamp,
                source=f"{file_name}:{line_num}"
            )
        elif not worlds[world_id].timestamp:
            worlds[world_id].timestamp = timestamp
            worlds[world_id].source = f"{file_name}:{line_num}"
    
    @staticmethod
    def _handle_world_join(
        worlds: Dict[str, World],
        world_id: str,
        instance_id: str,
        timestamp: str,
        file_name: str,
        line_num: int
    ) -> None:
        """Handle world join event."""
        if world_id not in worlds:
            worlds[world_id] = World(
                id=world_id,
                timestamp=timestamp,
                instance=instance_id,
                source=f"{file_name}:{line_num}"
            )
        else:
            if not worlds[world_id].timestamp:
                worlds[world_id].timestamp = timestamp
                worlds[world_id].source = f"{file_name}:{line_num}"
            if not worlds[world_id].instance:
                worlds[world_id].instance = instance_id
    
    @staticmethod
    def _handle_world_name(worlds: Dict[str, World], world_id: str, name: str) -> None:
        """Handle world name discovery."""
        if world_id in worlds and not worlds[world_id].name:
            worlds[world_id].name = name
    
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
            raise LogParseError(f"Directory not found: {self.log_dir}")
        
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


def main() -> None:
    """Main function for standalone execution."""
    from .storage import save_worlds
    
    parser = LogParser()
    worlds = parser.run()
    
    save_worlds(default_config.parser.worlds_file, worlds)
    print(f"Output written to: {default_config.parser.worlds_file.absolute()}")


if __name__ == "__main__":
    main()
