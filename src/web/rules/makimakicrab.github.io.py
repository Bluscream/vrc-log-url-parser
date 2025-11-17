"""
Rule for makimakicrab.github.io domain.
Handles PatreonLoader/users file with encoded/hashed format.
"""

import sys
from pathlib import Path
import base64

# Import Rule base class
rules_init_path = Path(__file__).parent / '__init__.py'
if str(rules_init_path.parent.parent.parent) not in sys.path:
    sys.path.insert(0, str(rules_init_path.parent.parent.parent))

from src.web.rules import Rule
from typing import List
import random


class MakimakicrabRule(Rule):
    """
    Rule for makimakicrab.github.io PatreonLoader users file.
    Format appears to be base64 encoded with 🦀 separators.
    """
    
    def match(self, url: str) -> bool:
        """
        Check if URL is from makimakicrab.github.io and is the users file.
        
        Args:
            url: URL to check
            
        Returns:
            True if this rule should process the URL
        """
        from urllib.parse import urlparse
        
        parsed = urlparse(url)
        # Match makimakicrab.github.io domain
        if 'makimakicrab.github.io' not in parsed.netloc:
            return False
        
        # Match patreonloader/users file
        path_lower = parsed.path.lower()
        return 'patreonloader' in path_lower and 'users' in path_lower
    
    def process(self, content: str, custom_names: List[str], custom_ids: List[str], replace_mode: str) -> str:
        """
        Process makimakicrab.github.io users file.
        This file appears to be base64 encoded with special separators.
        For now, we'll append base64 encoded custom IDs to the content.
        """
        if not custom_names and not custom_ids:
            return content
        
        # The file uses 🦀 as separator
        separator = '🦀'
        parts = content.split(separator)
        
        if len(parts) < 2:
            # If format is unexpected, just return original
            return content
        
        # Try to decode the second part (usually contains user data)
        try:
            # The format seems to be: base64_data🦀base64_data🦀...
            # We'll add our custom IDs as base64 encoded entries
            new_parts = list(parts)
            
            # Create base64 encoded entries for custom IDs
            for user_id in custom_ids:
                if user_id:
                    # Encode user ID as base64
                    encoded = base64.b64encode(user_id.encode('utf-8')).decode('utf-8')
                    if replace_mode == 'prepend':
                        new_parts.insert(1, encoded)  # Insert after first part
                    elif replace_mode == 'append':
                        new_parts.append(encoded)
                    elif replace_mode == 'inject':
                        if len(new_parts) > 1:
                            insert_pos = random.randint(1, len(new_parts))
                            new_parts.insert(insert_pos, encoded)
                        else:
                            new_parts.append(encoded)
                    elif replace_mode == 'empty':
                        # Empty mode: keep first part, replace rest
                        new_parts = [new_parts[0], encoded]
                        break  # Only add first ID in empty mode
            
            # Also handle custom names that look like user IDs
            for name in custom_names:
                if name and name.startswith('usr_'):
                    encoded = base64.b64encode(name.encode('utf-8')).decode('utf-8')
                    if replace_mode == 'prepend':
                        new_parts.insert(1, encoded)
                    elif replace_mode == 'append':
                        new_parts.append(encoded)
                    elif replace_mode == 'inject':
                        if len(new_parts) > 1:
                            insert_pos = random.randint(1, len(new_parts))
                            new_parts.insert(insert_pos, encoded)
                        else:
                            new_parts.append(encoded)
            
            return separator.join(new_parts)
        except Exception:
            # If decoding fails, return original content
            return content


# Export for rule loader
Rule = MakimakicrabRule
