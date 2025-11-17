"""
Rule for zigg0r.github.io domain.
Handles patreon supporter list format with rank injection.
"""

import sys
from pathlib import Path

# Import Rule base class
rules_init_path = Path(__file__).parent / '__init__.py'
if str(rules_init_path.parent.parent.parent) not in sys.path:
    sys.path.insert(0, str(rules_init_path.parent.parent.parent))

from src.web.rules import Rule


class Zigg0rRule(Rule):
    """
    Rule for zigg0r.github.io supporter lists.
    Format: "Name,Rank" where Rank 30 is top tier.
    """
    
    def match(self, url: str) -> bool:
        """
        Check if URL is from zigg0r.github.io and is a patreon supporter list.
        
        Args:
            url: URL to check
            
        Returns:
            True if this rule should process the URL
        """
        from urllib.parse import urlparse
        
        parsed = urlparse(url)
        # Match zigg0r.github.io domain
        if 'zigg0r.github.io' not in parsed.netloc:
            return False
        
        # Match patreon/supporter list files
        path_lower = parsed.path.lower()
        return 'patreon' in path_lower or 'supporter' in path_lower or 'patreons.txt' in path_lower
    
    def process(self, content: str, custom_names: list[str], custom_ids: list[str], replace_mode: str) -> str:
        """
        Process zigg0r.github.io supporter list format.
        Injects custom names as top tier donors (rank 30) at the end.
        """
        if not custom_names and not custom_ids:
            return content
        
        lines = content.split('\n')
        
        # Find where the actual supporter list starts (after comments)
        supporter_start = 0
        for i, line in enumerate(lines):
            stripped = line.strip()
            # Look for the first line that looks like "Name,Rank"
            if stripped and not stripped.startswith('//') and ',' in stripped:
                # Check if it matches the format
                parts = stripped.split(',')
                if len(parts) == 2 and parts[1].strip().isdigit():
                    supporter_start = i
                    break
        
        # Split into header (comments) and supporter list
        header_lines = lines[:supporter_start]
        # Keep all lines after header, including empty lines and comments
        supporter_lines = lines[supporter_start:]
        
        # Filter out only comment lines, keep empty lines and actual supporter entries
        filtered_supporter_lines = []
        for line in supporter_lines:
            stripped = line.strip()
            if not stripped.startswith('//'):
                filtered_supporter_lines.append(line)
        
        # Process based on replace_mode
        if replace_mode == 'empty':
            new_supporter_lines = []
        elif replace_mode == 'prepend':
            new_supporter_lines = []
        elif replace_mode == 'append':
            new_supporter_lines = filtered_supporter_lines.copy()
        elif replace_mode == 'inject':
            new_supporter_lines = filtered_supporter_lines.copy()
        else:
            new_supporter_lines = filtered_supporter_lines.copy()
        
        # Add custom names as top tier (rank 30)
        for name in custom_names:
            if name:
                new_line = f"{name},30"
                if replace_mode == 'prepend':
                    new_supporter_lines.insert(0, new_line)
                elif replace_mode == 'append':
                    new_supporter_lines.append(new_line)
                elif replace_mode == 'inject':
                    # Inject at random position
                    import random
                    if new_supporter_lines:
                        pos = random.randint(0, len(new_supporter_lines))
                        new_supporter_lines.insert(pos, new_line)
                    else:
                        new_supporter_lines.append(new_line)
                elif replace_mode == 'empty':
                    new_supporter_lines.append(new_line)
        
        # Add custom IDs (treat as names for this format)
        for user_id in custom_ids:
            if user_id:
                new_line = f"{user_id},30"
                if replace_mode == 'prepend':
                    new_supporter_lines.insert(0, new_line)
                elif replace_mode == 'append':
                    new_supporter_lines.append(new_line)
                elif replace_mode == 'inject':
                    import random
                    if new_supporter_lines:
                        pos = random.randint(0, len(new_supporter_lines))
                        new_supporter_lines.insert(pos, new_line)
                    else:
                        new_supporter_lines.append(new_line)
                elif replace_mode == 'empty':
                    new_supporter_lines.append(new_line)
        
        # Reconstruct the file
        result_lines = header_lines.copy()
        if new_supporter_lines:
            result_lines.extend(new_supporter_lines)
        
        return '\n'.join(result_lines)


# Export for rule loader
Rule = Zigg0rRule
