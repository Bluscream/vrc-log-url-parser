"""
URL mapping utilities for server.
"""

import json
from pathlib import Path
from urllib.parse import urlparse
from typing import Dict

from ..classes import World
from ..utils import get_file_path_from_url


EXCLUDED_DOMAINS = {
    "api.github.com",
    "assets.vrchat.com",
    "www.youtube.com",
    "i.imgur.com"
}


def build_url_map(worlds_file: Path, base_dir: Path) -> Dict[str, str]:
    """
    Build a mapping from local file paths to original URLs.
    
    Args:
        worlds_file: Path to worlds.json file
        base_dir: Base directory for downloaded files
        
    Returns:
        Dictionary mapping normalized file paths to original URLs
    """
    url_map: Dict[str, str] = {}
    
    if not worlds_file.exists():
        return url_map
    
    try:
        with open(worlds_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        if not isinstance(data, list):
            return url_map
        
        base_dir_resolved = base_dir.resolve()
        
        for world_data in data:
            world = World.from_dict(world_data)
            
            # Process string URLs
            for asset in world.strings:
                if _is_excluded_domain(asset.url):
                    continue
                
                file_path = get_file_path_from_url(asset.url, base_dir)
                normalized_path = _normalize_path(file_path, base_dir_resolved)
                url_map[str(normalized_path)] = asset.url
            
            # Process image URLs
            for asset in world.images:
                if _is_excluded_domain(asset.url):
                    continue
                
                file_path = get_file_path_from_url(asset.url, base_dir)
                normalized_path = _normalize_path(file_path, base_dir_resolved)
                url_map[str(normalized_path)] = asset.url
    
    except Exception as e:
        print(f"Warning: Could not build URL map from {worlds_file}: {e}")
    
    return url_map


def get_domains(url_map: Dict[str, str]) -> set[str]:
    """
    Extract all unique domains from the URL map.
    
    Args:
        url_map: Dictionary mapping file paths to URLs
        
    Returns:
        Set of domain names (excluding excluded domains)
    """
    domains: set[str] = set()
    
    for url in url_map.values():
        try:
            parsed = urlparse(url)
            if parsed.netloc and parsed.netloc not in EXCLUDED_DOMAINS:
                domains.add(parsed.netloc)
        except Exception:
            pass
    
    return domains


def _is_excluded_domain(url: str) -> bool:
    """Check if URL belongs to an excluded domain."""
    try:
        parsed = urlparse(url)
        return parsed.netloc in EXCLUDED_DOMAINS
    except Exception:
        return False


def _normalize_path(file_path: Path, base_dir_resolved: Path) -> Path:
    """Normalize file path for consistent matching."""
    try:
        file_path_resolved = file_path.resolve()
        relative_path = file_path_resolved.relative_to(base_dir_resolved)
        return base_dir_resolved / relative_path
    except (ValueError, OSError):
        return file_path
