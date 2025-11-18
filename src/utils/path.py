"""
Path and filename utilities.
"""

import re
from pathlib import Path
from urllib.parse import urlparse, unquote


def sanitize_filename(filename: str) -> str:
    """
    Sanitize filename to remove/replace invalid characters for filesystem.
    
    Args:
        filename: Original filename
        
    Returns:
        Sanitized filename safe for filesystem use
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
    Convert URL to local file path under base_dir/<domain>/path/to/file.
    
    Example:
        https://example.com/path/to/file.txt -> base_dir/example.com/path/to/file.txt
    
    Args:
        url: URL to convert
        base_dir: Base directory for file storage
        
    Returns:
        Path object for the local file
    """
    parsed = urlparse(url)
    
    # Get domain (handle subdomains)
    domain = parsed.netloc or "unknown"
    
    # Get path (decode URL encoding)
    path = unquote(parsed.path).strip('/')
    
    # Check if original path has a file extension
    original_path = unquote(parsed.path).strip('/')
    has_extension = False
    original_ext = ""
    if original_path:
        last_segment = original_path.split('/')[-1]
        if '.' in last_segment:
            parts = last_segment.split('.')
            if len(parts) > 1 and parts[-1]:
                has_extension = True
                original_ext = '.' + parts[-1]
    
    # If path is empty, use a default filename
    if not path:
        path = f"index?{parsed.query}" if parsed.query else "index"
    
    # Sanitize each part of the path
    path_parts = [part for part in path.split('/') if part]
    sanitized_parts = [sanitize_filename(part) for part in path_parts]
    
    # Build full path
    full_path = base_dir / sanitize_filename(domain) / '/'.join(sanitized_parts)
    
    # Only add extension if the original URL had one
    if has_extension and original_ext and not full_path.suffix:
        full_path = full_path.with_suffix(original_ext)
    
    return full_path
