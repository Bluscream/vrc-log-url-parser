"""
Utility functions shared across modules.
"""

import re
from pathlib import Path
from urllib.parse import urlparse, unquote
from typing import Optional


def convert_timestamp(timestamp_str: str) -> Optional[str]:
    """
    Convert timestamp from VRChat log format to ISO 8601 format.
    
    Input: "2025.11.17 20:37:14"
    Output: "2025-11-17T20:37:14"
    """
    if not timestamp_str:
        return None
    
    # Parse format: YYYY.MM.DD HH:MM:SS
    match = re.match(r'^(\d{4})\.(\d{2})\.(\d{2}) (\d{2}):(\d{2}):(\d{2})$', timestamp_str)
    if match:
        year, month, day, hour, minute, second = match.groups()
        return f"{year}-{month}-{day}T{hour}:{minute}:{second}"
    
    return timestamp_str  # Return as-is if format doesn't match


def sanitize_filename(filename: str) -> str:
    """
    Sanitize filename to remove/replace invalid characters for filesystem.
    """
    # Remove or replace invalid characters
    filename = re.sub(r'[<>:"|?*\\]', '_', filename)
    # Remove leading/trailing dots and spaces
    filename = filename.strip('. ')
    # Replace multiple consecutive underscores/spaces with single underscore
    filename = re.sub(r'[_\s]+', '_', filename)
    return filename


def get_file_path_from_url(url: str, base_dir: Path) -> Path:
    """
    Convert URL to local file path under www/<domain>/path/to/file
    
    Example:
    https://example.com/path/to/file.txt -> www/example.com/path/to/file.txt
    """
    parsed = urlparse(url)
    
    # Get domain (handle subdomains)
    domain = parsed.netloc
    if not domain:
        # Fallback for malformed URLs
        domain = "unknown"
    
    # Get path (decode URL encoding)
    path = unquote(parsed.path)
    
    # Remove leading and trailing slashes
    path = path.strip('/')
    
    # Check if original path has a file extension (not in query)
    original_path = unquote(parsed.path).strip('/')
    has_extension = False
    original_ext = ""
    if original_path:
        # Get the last segment of the path
        last_segment = original_path.split('/')[-1]
        # Check if it has an extension (dot followed by alphanumeric)
        if '.' in last_segment and last_segment.split('.')[-1]:
            # Make sure it's a real extension (not just a dot at the end)
            parts = last_segment.split('.')
            if len(parts) > 1 and parts[-1]:
                has_extension = True
                original_ext = '.' + parts[-1]
    
    # If path is empty, use a default filename
    if not path:
        # Try to get filename from query or use index
        if parsed.query:
            path = f"index?{parsed.query}"
        else:
            path = "index"
    
    # Sanitize each part of the path
    path_parts = path.split('/')
    # Filter out empty parts (from trailing slashes)
    path_parts = [part for part in path_parts if part]
    sanitized_parts = [sanitize_filename(part) for part in path_parts]
    
    # Build full path
    full_path = base_dir / sanitize_filename(domain) / '/'.join(sanitized_parts)
    
    # Only add extension if the original URL had one
    if has_extension and original_ext and not full_path.suffix:
        full_path = full_path.with_suffix(original_ext)
    
    return full_path
