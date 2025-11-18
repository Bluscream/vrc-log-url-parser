"""
World class for representing VRChat world data.
"""

from typing import Dict, List, Optional, Any

from .asset_url import AssetUrl


class World:
    """
    Represents a VRChat world with its metadata and asset URLs.
    """
    
    def __init__(
        self,
        id: str,
        name: str = "",
        timestamp: Optional[str] = None,
        instance: Optional[str] = None,
        source: Optional[str] = None,
        strings: Optional[List[AssetUrl]] = None,
        images: Optional[List[AssetUrl]] = None
    ):
        """
        Initialize a World instance.
        
        Args:
            id: The world ID (e.g., "wrld_...")
            name: World name
            timestamp: ISO 8601 timestamp of first encounter
            instance: Instance ID from first join
            source: Source log file and line number (e.g., "file.txt:123")
            strings: List of AssetUrl instances for strings
            images: List of AssetUrl instances for images
        """
        self.id = id
        self.name = name
        self.timestamp = timestamp
        self.instance = instance
        self.source = source
        self.strings = strings or []
        self.images = images or []
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'World':
        """
        Create a World instance from a dictionary (e.g., from JSON).
        
        Args:
            data: Dictionary containing world data (must include id)
            
        Returns:
            World instance
        """
        strings_data = data.get("strings", [])
        strings = [AssetUrl.from_dict(item) for item in strings_data if isinstance(item, dict)]
        
        images_data = data.get("images", [])
        images = [AssetUrl.from_dict(item) for item in images_data if isinstance(item, dict)]
        
        return cls(
            id=data.get("id", ""),
            name=data.get("name", ""),
            timestamp=data.get("timestamp"),
            instance=data.get("instance"),
            source=data.get("source"),
            strings=strings,
            images=images
        )
    
    def to_dict(self) -> Dict[str, Any]:
        """
        Convert World instance to dictionary for JSON serialization.
        
        Returns:
            Dictionary representation of the world
        """
        result = {
            "id": self.id,
            "name": self.name,
            "strings": [asset_url.to_dict() for asset_url in sorted(self.strings, key=lambda x: x.url)],
            "images": [asset_url.to_dict() for asset_url in sorted(self.images, key=lambda x: x.url)]
        }
        
        # Only include optional fields if they have values
        if self.timestamp:
            result["timestamp"] = self.timestamp
        else:
            result["timestamp"] = None
        
        if self.instance:
            result["instance"] = self.instance
        else:
            result["instance"] = None
        
        if self.source:
            result["source"] = self.source
        else:
            result["source"] = None
        
        return result
    
    def merge(self, other: 'World') -> None:
        """
        Merge another World instance into this one.
        Preserves first occurrence data (timestamp, instance, source).
        Merges strings and images, preserving existing metadata.
        
        Args:
            other: Another World instance to merge
        """
        # Only update if current value is empty/None
        if not self.name and other.name:
            self.name = other.name
        
        if not self.timestamp and other.timestamp:
            self.timestamp = other.timestamp
        
        if not self.instance and other.instance:
            self.instance = other.instance
        
        if not self.source and other.source:
            self.source = other.source
        
        # Merge strings and images (preserve existing metadata, avoid duplicates)
        existing_string_urls = {asset.url for asset in self.strings}
        existing_image_urls = {asset.url for asset in self.images}
        
        for asset in other.strings:
            if asset.url not in existing_string_urls:
                self.strings.append(asset)
        
        for asset in other.images:
            if asset.url not in existing_image_urls:
                self.images.append(asset)
    
    def add_string_url(self, url: str) -> None:
        """
        Add a string URL if it doesn't already exist.
        
        Args:
            url: URL to add
        """
        if url and not any(asset.url == url for asset in self.strings):
            self.strings.append(AssetUrl(url=url))
    
    def add_image_url(self, url: str) -> None:
        """
        Add an image URL if it doesn't already exist.
        
        Args:
            url: URL to add
        """
        if url and not any(asset.url == url for asset in self.images):
            self.images.append(AssetUrl(url=url))
    
    def update_string_metadata(self, url: str, code: int, content_type: str, requires_vrc_headers: bool = False, size: Optional[int] = None) -> None:
        """
        Update metadata for a string URL.
        
        Args:
            url: URL to update
            code: HTTP status code
            content_type: Content type
            requires_vrc_headers: Whether this URL requires VRC/Unity headers
            size: File size in bytes
        """
        for asset in self.strings:
            if asset.url == url:
                asset.update(code, content_type, requires_vrc_headers, size)
                break
    
    def update_image_metadata(self, url: str, code: int, content_type: str, requires_vrc_headers: bool = False, size: Optional[int] = None) -> None:
        """
        Update metadata for an image URL.
        
        Args:
            url: URL to update
            code: HTTP status code
            content_type: Content type
            requires_vrc_headers: Whether this URL requires VRC/Unity headers
            size: File size in bytes
        """
        for asset in self.images:
            if asset.url == url:
                asset.update(code, content_type, requires_vrc_headers, size)
                break
    
    def get_all_string_urls(self) -> list[str]:
        """
        Get all string URLs.
        
        Returns:
            List of string URLs
        """
        return [asset.url for asset in self.strings]
    
    def get_all_image_urls(self) -> list[str]:
        """
        Get all image URLs.
        
        Returns:
            List of image URLs
        """
        return [asset.url for asset in self.images]
    
    def __eq__(self, other: object) -> bool:
        """Check equality based on world ID."""
        if not isinstance(other, World):
            return False
        return self.id == other.id
    
    def __hash__(self) -> int:
        """Hash based on world ID."""
        return hash(self.id)
    
    def __repr__(self) -> str:
        """String representation of the World."""
        return f"World(id='{self.id}', name='{self.name}', strings={len(self.strings)}, images={len(self.images)})"
