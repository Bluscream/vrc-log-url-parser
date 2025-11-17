"""
Rule for umbra999.github.io domain.
Handles UserTags.txt and UserPermissions.txt formats.
"""

import sys
from pathlib import Path

# Import Rule base class
rules_init_path = Path(__file__).parent / '__init__.py'
if str(rules_init_path.parent.parent.parent) not in sys.path:
    sys.path.insert(0, str(rules_init_path.parent.parent.parent))

from src.web.rules import Rule
from typing import List
import random


class Umbra999Rule(Rule):
    """
    Rule for umbra999.github.io user lists.
    Formats:
    - UserTags.txt: "userid;tag,userid;tag,..."
    - UserPermissions.txt: "userid;level,userid;level,..."
    """
    
    def match(self, url: str) -> bool:
        """
        Check if URL is from umbra999.github.io and is a user list file.
        
        Args:
            url: URL to check
            
        Returns:
            True if this rule should process the URL
        """
        from urllib.parse import urlparse
        
        parsed = urlparse(url)
        # Match umbra999.github.io domain
        if 'umbra999.github.io' not in parsed.netloc:
            return False
        
        # Match user list files
        path_lower = parsed.path.lower()
        return 'usertags.txt' in path_lower or 'userpermissions.txt' in path_lower
    
    def process(self, content: str, custom_names: List[str], custom_ids: List[str], replace_mode: str) -> str:
        """
        Process umbra999.github.io user list format.
        Injects custom IDs with appropriate tags/permissions.
        """
        if not custom_names and not custom_ids:
            return content
        
        lines = content.split('\n')
        
        # Determine format based on content
        is_tags = False
        is_permissions = False
        
        # Check first non-empty line to determine format
        for line in lines:
            stripped = line.strip()
            if stripped and ';' in stripped:
                parts = stripped.split(';')
                if len(parts) == 2:
                    # Check if second part looks like a tag (contains color codes or text)
                    if '<color=' in parts[1] or not parts[1].isdigit():
                        is_tags = True
                    # Check if second part is a digit (permission level)
                    elif parts[1].isdigit():
                        is_permissions = True
                break
        
        # Extract existing entries
        existing_entries = []
        for line in lines:
            stripped = line.strip()
            if stripped and ';' in stripped:
                existing_entries.append(line)
        
        # Create new entries for custom IDs
        new_entries = []
        for user_id in custom_ids:
            if user_id:
                if is_tags:
                    # For tags, use a default tag or highest tier tag
                    new_entries.append(f"{user_id};<color=#FFD700>VIP</color>")
                elif is_permissions:
                    # For permissions, use level 3 (highest)
                    new_entries.append(f"{user_id};3")
        
        # Also add custom names as IDs if they look like user IDs
        for name in custom_names:
            if name and name.startswith('usr_'):
                if is_tags:
                    new_entries.append(f"{name};<color=#FFD700>VIP</color>")
                elif is_permissions:
                    new_entries.append(f"{name};3")
        
        # Process based on replace_mode
        if replace_mode == 'empty':
            result_entries = new_entries
        elif replace_mode == 'prepend':
            result_entries = new_entries + existing_entries
        elif replace_mode == 'inject':
            result_entries = list(existing_entries)
            for entry in new_entries:
                if result_entries:
                    insert_pos = random.randint(0, len(result_entries))
                    result_entries.insert(insert_pos, entry)
                else:
                    result_entries.append(entry)
        else:  # append
            result_entries = existing_entries + new_entries
        
        # Reconstruct content
        # Preserve any header/empty lines before entries
        header_lines = []
        for line in lines:
            stripped = line.strip()
            if not stripped or ';' not in stripped:
                header_lines.append(line)
            else:
                break
        
        return '\n'.join(header_lines + result_entries)


# Export for rule loader
Rule = Umbra999Rule
