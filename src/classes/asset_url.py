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
        content_type: Optional[str] = None
    ):
        """
        Initialize an AssetUrl instance.
        
        Args:
            url: The URL of the asset
            code: HTTP status code from download (None if not downloaded yet)
            content_type: Content type from response headers (None if not downloaded yet)
        """
        self.url = url
        self.code = code
        self.content_type = content_type
    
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
            content_type=data.get("content_type")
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
        return result
    
    def update(self, code: int, content_type: str) -> None:
        """
        Update the metadata with download information.
        
        Args:
            code: HTTP status code
            content_type: Content type
        """
        self.code = code
        self.content_type = content_type
    
    def is_downloaded(self) -> bool:
        """
        Check if this asset has been downloaded (has metadata).
        
        Returns:
            True if code and content_type are set
        """
        return self.code is not None and self.content_type is not None
    
    def __repr__(self) -> str:
        """String representation of the AssetUrl."""
        if self.is_downloaded():
            return f"AssetUrl(url='{self.url}', code={self.code}, content_type='{self.content_type}')"
        else:
            return f"AssetUrl(url='{self.url}', not downloaded)"
