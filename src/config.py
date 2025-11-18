"""
Configuration management using modern Python patterns.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict
import os


@dataclass(frozen=True)
class DownloadConfig:
    """Configuration for asset downloading."""
    output_dir: Path = Path("www") # Directory to save downloaded files
    request_timeout: int = 2  # Timeout in seconds
    request_delay: float = 1  # Delay in seconds
    max_retries: int = 3  # Maximum number of retries
    
    headers: Dict[str, str] = field(default_factory=lambda: { # VRC/Unity headers for requests
        'User-Agent': 'UnityPlayer/2022.3.22f1-DWR (UnityWebRequest/1.0, libcurl/8.5.0-DEV)',
        'Accept': '*/*',
        'Accept-Encoding': 'deflate, gzip',
        'X-Unity-Version': '2022.3.22f1-DWR'
    })


@dataclass(frozen=True)
class ParserConfig:
    """Configuration for log parsing."""
    log_dir: Path = Path(os.path.expanduser("~")) / "AppData" / "LocalLow" / "VRChat" / "VRChat"
    worlds_file: Path = Path("worlds.json")


@dataclass(frozen=True)
class ServerConfig:
    """Configuration for web server."""
    port: int = 80
    https_port: int | None = None
    base_dir: Path = Path("www")
    worlds_file: Path = Path("worlds.json")
    ssl_cert: Path | None = None
    ssl_key: Path | None = None
    
    # Response modes
    respond_with: int | None = None
    black_pixel: bool = False
    custom_image: Path | str | None = None
    custom_names: list[str] = field(default_factory=list)
    custom_ids: list[str] = field(default_factory=list)
    replace_mode: str = "append"
    
    # Excluded domains (not served or fetched)
    excluded_domains: set[str] = field(default_factory=lambda: {
        "api.github.com",
        "assets.vrchat.com",
        "www.youtube.com",
        "i.imgur.com"
    })


@dataclass(frozen=True)
class Config:
    """Main configuration container."""
    download: DownloadConfig = field(default_factory=DownloadConfig)
    parser: ParserConfig = field(default_factory=ParserConfig)
    server: ServerConfig = field(default_factory=ServerConfig)
    
    @classmethod
    def from_env(cls) -> "Config":
        """Create config with environment variable overrides."""
        download = DownloadConfig(
            output_dir=Path(os.getenv("VRC_OUTPUT_DIR", "www")),
            request_timeout=int(os.getenv("VRC_REQUEST_TIMEOUT", "10")),
            request_delay=float(os.getenv("VRC_REQUEST_DELAY", "0.5")),
            max_retries=int(os.getenv("VRC_MAX_RETRIES", "3"))
        )
        
        default_log_dir = Path(os.path.expanduser("~")) / "AppData" / "LocalLow" / "VRChat" / "VRChat"
        parser = ParserConfig(
            log_dir=Path(os.getenv("VRC_LOG_DIR", str(default_log_dir))),
            worlds_file=Path(os.getenv("VRC_WORLDS_FILE", "worlds.json"))
        )
        
        server = ServerConfig(
            port=int(os.getenv("VRC_HTTP_PORT", "80")),
            https_port=int(os.getenv("VRC_HTTPS_PORT")) if os.getenv("VRC_HTTPS_PORT") else None,
            base_dir=Path(os.getenv("VRC_BASE_DIR", "www")),
            worlds_file=Path(os.getenv("VRC_WORLDS_FILE", "worlds.json"))
        )
        
        return cls(download=download, parser=parser, server=server)


# Global default config instance
default_config = Config()
