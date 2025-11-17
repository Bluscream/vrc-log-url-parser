"""
Rule for mattshark89.github.io domain.
Handles OpenFlight-VRC/data.json with contributors list.
"""

import sys
from pathlib import Path
import json

# Import Rule base class
rules_init_path = Path(__file__).parent / '__init__.py'
if str(rules_init_path.parent.parent.parent) not in sys.path:
    sys.path.insert(0, str(rules_init_path.parent.parent.parent))

from src.web.rules import Rule
from typing import List
import random


class Mattshark89Rule(Rule):
    """
    Rule for mattshark89.github.io OpenFlight-VRC data.json.
    Handles contributors list injection.
    """
    
    def match(self, url: str) -> bool:
        """
        Check if URL is from mattshark89.github.io and is the data.json file.
        
        Args:
            url: URL to check
            
        Returns:
            True if this rule should process the URL
        """
        from urllib.parse import urlparse
        
        parsed = urlparse(url)
        # Match mattshark89.github.io domain
        if 'mattshark89.github.io' not in parsed.netloc:
            return False
        
        # Match OpenFlight-VRC/data.json
        path_lower = parsed.path.lower()
        return 'openflight-vrc' in path_lower and 'data.json' in path_lower
    
    def process(self, content: str, custom_names: List[str], custom_ids: List[str], replace_mode: str) -> str:
        """
        Process mattshark89.github.io data.json.
        Injects custom names/IDs into the Contributors list.
        """
        if not custom_names and not custom_ids:
            return content
        
        try:
            data = json.loads(content)
        except json.JSONDecodeError:
            return content
        
        # Find Contributors list
        if 'Contributers' in data:  # Note: typo in original (Contributers vs Contributors)
            contributors = data['Contributers']
        elif 'Contributors' in data:
            contributors = data['Contributors']
        else:
            return content
        
        if not isinstance(contributors, list):
            return content
        
        # Process based on replace_mode
        if replace_mode == 'empty':
            new_contributors = []
        elif replace_mode == 'prepend':
            new_contributors = []
        elif replace_mode == 'append':
            new_contributors = list(contributors)
        elif replace_mode == 'inject':
            new_contributors = list(contributors)
        else:
            new_contributors = list(contributors)
        
        # Add custom names
        for name in custom_names:
            if name:
                if replace_mode == 'prepend':
                    new_contributors.insert(0, name)
                elif replace_mode == 'append':
                    new_contributors.append(name)
                elif replace_mode == 'inject':
                    if new_contributors:
                        insert_pos = random.randint(0, len(new_contributors))
                        new_contributors.insert(insert_pos, name)
                    else:
                        new_contributors.append(name)
                elif replace_mode == 'empty':
                    new_contributors.append(name)
        
        # Add custom IDs (treat as names)
        for user_id in custom_ids:
            if user_id:
                if replace_mode == 'prepend':
                    new_contributors.insert(0, user_id)
                elif replace_mode == 'append':
                    new_contributors.append(user_id)
                elif replace_mode == 'inject':
                    if new_contributors:
                        insert_pos = random.randint(0, len(new_contributors))
                        new_contributors.insert(insert_pos, user_id)
                    else:
                        new_contributors.append(user_id)
                elif replace_mode == 'empty':
                    new_contributors.append(user_id)
        
        # Update the data
        if 'Contributers' in data:
            data['Contributers'] = new_contributors
        if 'Contributors' in data:
            data['Contributors'] = new_contributors
        
        return json.dumps(data, indent=2, ensure_ascii=False)


# Export for rule loader
Rule = Mattshark89Rule
