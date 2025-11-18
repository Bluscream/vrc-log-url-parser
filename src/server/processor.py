"""
Content processing utilities for injecting custom names/IDs.
"""

import json
import re
import random
from typing import List
from ..web.rules import Rule, find_matching_rule


def process_text_content(
    content: str,
    file_path: str | None,
    url: str | None,
    custom_names: List[str],
    custom_ids: List[str],
    replace_mode: str,
    rules: List[Rule] | None = None
) -> str:
    """
    Process text content and inject custom names/IDs if needed.
    
    Args:
        content: Original content
        file_path: Path to the file (for context)
        url: Original URL (for rule matching)
        custom_names: List of custom names to inject
        custom_ids: List of custom user IDs to inject
        replace_mode: How to handle injection (empty/prepend/append/inject)
        rules: Optional list of rules to try first
        
    Returns:
        Processed content
    """
    if not custom_names and not custom_ids:
        return content
    
    # Try to find a matching rule
    if rules and url:
        rule = find_matching_rule(url, rules)
        if rule:
            return rule.process(content, custom_names, custom_ids, replace_mode)
    
    # Fall back to default processing
    if is_json_format(content):
        return process_json(content, custom_names, custom_ids, replace_mode)
    elif is_newline_format(content):
        return process_newline(content, custom_names, custom_ids, replace_mode)
    else:
        # Try to process as newline-separated
        return process_newline(content, custom_names, custom_ids, replace_mode)


def is_json_format(content: str) -> bool:
    """Check if content is JSON format."""
    content_stripped = content.strip()
    return (
        (content_stripped.startswith('[') and content_stripped.endswith(']')) or
        (content_stripped.startswith('{') and content_stripped.endswith('}'))
    )


def is_newline_format(content: str) -> bool:
    """Check if content is newline-separated format."""
    lines = content.strip().split('\n')
    # If most lines are single values (not key-value pairs), it's likely newline format
    return len(lines) > 1 and all(':' not in line or line.count(':') == 1 for line in lines[:5])


def process_json(
    content: str, 
    custom_names: List[str], 
    custom_ids: List[str], 
    replace_mode: str
) -> str:
    """Process JSON content."""
    try:
        data = json.loads(content)
        
        if isinstance(data, list):
            # List of strings (usernames or IDs)
            if is_user_id_list(data) or _is_name_list_check(data):
                result = inject_into_list(data, custom_names, custom_ids, replace_mode)
                return json.dumps(result, indent=2, ensure_ascii=False)
            return content
        elif isinstance(data, dict):
            # Dictionary - look for lists that might contain usernames/IDs
            result = data.copy()
            for key, value in result.items():
                if isinstance(value, list) and value:
                    if is_user_id_list(value) or _is_name_list_check(value):
                        result[key] = inject_into_list(value, custom_names, custom_ids, replace_mode)
            return json.dumps(result, indent=2, ensure_ascii=False)
        else:
            return content
    except json.JSONDecodeError:
        return content


def process_newline(
    content: str, 
    custom_names: List[str], 
    custom_ids: List[str], 
    replace_mode: str
) -> str:
    """Process newline-separated content."""
    lines = [line.strip() for line in content.split('\n') if line.strip()]
    
    if not lines:
        return content
    
    # Check if lines look like usernames/IDs and determine type
    if is_user_id_list(lines) or _is_name_list_check(lines):
        result = inject_into_list(lines, custom_names, custom_ids, replace_mode)
        return '\n'.join(result) + '\n'
    
    return content


def is_user_id_list(items: List[str]) -> bool:
    """Check if a list primarily contains user IDs (usr_...)."""
    if not items:
        return False
    
    user_id_pattern = re.compile(r'^usr_[a-f0-9-]+$', re.IGNORECASE)
    id_count = sum(1 for item in items[:10] if user_id_pattern.match(str(item)))
    
    return id_count > len(items[:10]) / 2


def is_name_list(items: List[str]) -> bool:
    """Check if a list primarily contains usernames (not user IDs)."""
    if not items:
        return False
    
    user_id_pattern = re.compile(r'^usr_[a-f0-9-]+$', re.IGNORECASE)
    id_count = sum(1 for item in items[:10] if user_id_pattern.match(str(item)))
    
    # If less than half are IDs, and items look like names, it's a name list
    if id_count <= len(items[:10]) / 2:
        username_pattern = re.compile(r'^[a-zA-Z0-9_]{1,50}$')
        username_count = sum(1 for item in items[:10] if username_pattern.match(str(item)))
        return username_count > len(items[:10]) * 0.7
    
    return False


def _is_name_list_check(items: List[str]) -> bool:
    """Helper to avoid name collision with function name."""
    return is_name_list(items)


def inject_into_list(
    original: List[str], 
    custom_names: List[str], 
    custom_ids: List[str], 
    replace_mode: str
) -> List[str]:
    """
    Inject custom names/IDs into a list based on replace_mode. 
    Only injects matching types (names into name lists, IDs into ID lists).
    """
    # Determine if this is a name list or ID list
    is_id_list = is_user_id_list(original)
    is_name_list_flag = _is_name_list_check(original)
    
    # Determine which items to inject
    if is_id_list:
        items_to_inject = custom_ids
    elif is_name_list_flag:
        items_to_inject = custom_names
    else:
        # Can't determine type, don't inject anything
        return original
    
    if not items_to_inject:
        return original
    
    match replace_mode:
        case 'empty':
            return items_to_inject
        case 'prepend':
            return items_to_inject + original
        case 'append':
            return original + items_to_inject
        case 'inject':
            # Inject at random positions
            result = original.copy()
            for item in items_to_inject:
                if result:
                    pos = random.randint(0, len(result))
                    result.insert(pos, item)
                else:
                    result.append(item)
            return result
        case _:
            return original
