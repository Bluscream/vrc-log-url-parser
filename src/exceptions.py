"""
Custom exception classes for the VRChat log parser.
"""


class VRChatParserError(Exception):
    """Base exception for all VRChat parser errors."""
    pass


class LogParseError(VRChatParserError):
    """Error parsing log files."""
    pass


class DownloadError(VRChatParserError):
    """Error downloading assets."""
    pass


class ServerError(VRChatParserError):
    """Error in web server."""
    pass


class ConfigError(VRChatParserError):
    """Error in configuration."""
    pass


class StorageError(VRChatParserError):
    """Error loading or saving data."""
    pass
