"""
AssetUrl class for representing URL metadata.
"""

from typing import Optional, Dict, Any


class AssetUrl:
    """
    Represents metadata for a downloaded asset URL.
    """
    
    def __init__(
        self,
        url: str,
        code: Optional[int] = None,
        content_type: Optional[str] = None,
        requires_vrc_headers: bool = False,
        size: Optional[int] = None
    ):
        """
        Initialize an AssetUrl instance.
        
        Args:
            url: The URL of the asset
            code: HTTP status code from download (None if not downloaded yet)
            content_type: Content type from response headers (None if not downloaded yet)
            requires_vrc_headers: Whether this URL requires VRC/Unity headers to download
            size: File size in bytes (None if not downloaded yet)
        """
        self.url = url
        self.code = code
        self.content_type = content_type
        self.requires_vrc_headers = requires_vrc_headers
        self.size = size
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'AssetUrl':
        """
        Create an AssetUrl instance from a dictionary.
        
        Args:
            data: Dictionary containing url and optional metadata
            
        Returns:
            AssetUrl instance
        """
        return cls(
            url=data.get("url", ""),
            code=data.get("code"),
            content_type=data.get("content_type"),
            requires_vrc_headers=data.get("requires_vrc_headers", False),
            size=data.get("size")
        )
    
    def to_dict(self) -> Dict[str, Any]:
        """
        Convert AssetUrl instance to dictionary for JSON serialization.
        
        Returns:
            Dictionary representation of the asset URL
        """
        result = {"url": self.url}
        if self.code is not None:
            result["code"] = self.code
        if self.content_type is not None:
            result["content_type"] = self.content_type
        if self.requires_vrc_headers:
            result["requires_vrc_headers"] = True
        if self.size is not None:
            result["size"] = self.size
        return result
    
    def update(self, code: int, content_type: str, requires_vrc_headers: bool = False, size: Optional[int] = None) -> None:
        """
        Update the metadata with download information.
        
        Args:
            code: HTTP status code
            content_type: Content type
            requires_vrc_headers: Whether this URL requires VRC/Unity headers
            size: File size in bytes
        """
        self.code = code
        self.content_type = content_type
        self.requires_vrc_headers = requires_vrc_headers
        if size is not None:
            self.size = size
    
    def is_downloaded(self) -> bool:
        """
        Check if this asset has been downloaded (has metadata).
        
        Returns:
            True if code and content_type are set
        """
        return self.code is not None and self.content_type is not None
    
    def __eq__(self, other: object) -> bool:
        """Check equality based on URL."""
        if not isinstance(other, AssetUrl):
            return False
        return self.url == other.url
    
    def __hash__(self) -> int:
        """Hash based on URL."""
        return hash(self.url)
    
    def __repr__(self) -> str:
        """String representation of the AssetUrl."""
        if self.is_downloaded():
            return f"AssetUrl(url='{self.url}', code={self.code}, content_type='{self.content_type}')"
        else:
            return f"AssetUrl(url='{self.url}', not downloaded)"
