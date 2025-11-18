"""
Time and timestamp utilities.
"""

import re


def convert_timestamp(timestamp_str: str) -> str | None:
    """
    Convert timestamp from VRChat log format to ISO 8601 format.
    
    Input: "2025.11.17 20:37:14"
    Output: "2025-11-17T20:37:14"
    
    Args:
        timestamp_str: Timestamp in VRChat format
        
    Returns:
        ISO 8601 formatted timestamp, or None if input is empty,
        or original string if format doesn't match
    """
    if not timestamp_str:
        return None
    
    # Parse format: YYYY.MM.DD HH:MM:SS
    match = re.match(r'^(\d{4})\.(\d{2})\.(\d{2}) (\d{2}):(\d{2}):(\d{2})$', timestamp_str)
    if match:
        year, month, day, hour, minute, second = match.groups()
        return f"{year}-{month}-{day}T{hour}:{minute}:{second}"
    
    return timestamp_str  # Return as-is if format doesn't match
