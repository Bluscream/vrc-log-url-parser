"""
HTTP request handler for asset server.
"""

import http.server
import mimetypes
import ssl
from pathlib import Path
from urllib.parse import urlparse, unquote
from typing import Dict, Any
import requests

from .processor import process_text_content
from .mapping import EXCLUDED_DOMAINS


class AssetRequestHandler(http.server.SimpleHTTPRequestHandler):
    """
    Custom request handler for serving assets with various response modes.
    """
    
    def __init__(self, *args, **kwargs):
        self.server_config: Dict[str, Any] = kwargs.pop('server_config', {})
        try:
            super().__init__(*args, **kwargs)
        except Exception as e:
            # Ignore SSL errors during connection setup
            if isinstance(e, ssl.SSLError):
                return
            raise
    
    def handle_one_request(self):
        """Handle a single HTTP request, catching SSL errors."""
        try:
            super().handle_one_request()
        except Exception as e:
            # Ignore SSL errors during request handling
            if isinstance(e, ssl.SSLError):
                return
            raise
    
    def do_GET(self):
        """Handle GET requests."""
        parsed_path = urlparse(self.path)
        path = unquote(parsed_path.path)
        
        # Remove leading slash
        if path.startswith('/'):
            path = path[1:]
        
        # Get Host header to determine domain
        host = self.headers.get('Host', '')
        if ':' in host:
            host = host.split(':')[0]
        
        # Prepend domain to path if we have a host
        if host and host not in ('localhost', '127.0.0.1', '0.0.0.0'):
            path = f"{host}/{path}" if path else host
        
        # Check for custom response code
        if respond_with := self.server_config.get('respond_with'):
            self.send_response(respond_with)
            self.send_header('Content-Type', 'text/plain')
            self.end_headers()
            self.wfile.write(f'{respond_with} Response'.encode())
            return
        
        # Check if it's an image request
        is_image = self._is_image_request(path)
        
        if is_image:
            if self.server_config.get('black_pixel'):
                self._send_black_pixel()
                return
            elif self.server_config.get('custom_image'):
                self._send_custom_image()
                return
        
        # Get local file path
        base_dir = Path(self.server_config.get('base_dir', 'www'))
        file_path = base_dir / path
        file_path_normalized = self._normalize_path(file_path, base_dir)
        
        # Try to fetch from original URL first
        url_map = self.server_config.get('url_map', {})
        original_url = url_map.get(str(file_path_normalized))
        
        # Skip fetching from excluded domains
        if original_url and not _is_excluded_domain(original_url):
            if self._try_fetch_from_original(original_url, file_path_normalized):
                return
        
        # Fall back to local file
        if file_path_normalized.exists() and file_path_normalized.is_file():
            if self._is_text_file(file_path_normalized):
                content = self._process_text_file(file_path_normalized, url_map, base_dir)
                self._send_text_response(content, file_path_normalized)
            else:
                self._send_file(file_path_normalized)
        else:
            self.send_response(404)
            self.send_header('Content-Type', 'text/plain')
            self.end_headers()
            self.wfile.write(b'404 Not Found')
    
    def _normalize_path(self, file_path: Path, base_dir: Path) -> Path:
        """Normalize file path for consistent matching."""
        try:
            base_dir_resolved = base_dir.resolve()
            file_path_resolved = file_path.resolve()
            relative_path = file_path_resolved.relative_to(base_dir_resolved)
            return base_dir_resolved / relative_path
        except (ValueError, OSError):
            return file_path
    
    def _try_fetch_from_original(self, original_url: str, file_path: Path) -> bool:
        """
        Try to fetch from original URL.
        
        Returns:
            True if successfully fetched and served, False otherwise
        """
        try:
            response = requests.get(original_url, timeout=1, stream=False)
            if response.status_code == 200:
                content = response.content
                content_type = response.headers.get('Content-Type', 'application/octet-stream')
                
                # Process text files
                if self._is_text_file(file_path):
                    try:
                        content_str = content.decode('utf-8', errors='ignore')
                        processed = self._process_text_content(
                            content_str, 
                            str(file_path), 
                            original_url
                        )
                        content = processed.encode('utf-8')
                    except Exception:
                        pass
                
                self.send_response(200)
                self.send_header('Content-Type', content_type)
                self.send_header('Content-Length', str(len(content)))
                self.end_headers()
                self.wfile.write(content)
                return True
        except (requests.exceptions.Timeout, requests.exceptions.RequestException):
            pass
        
        return False
    
    def _process_text_file(
        self, 
        file_path: Path, 
        url_map: Dict[str, str], 
        base_dir: Path
    ) -> str:
        """Process text file and inject custom names/IDs if needed."""
        content = file_path.read_text(encoding='utf-8', errors='ignore')
        
        # Get URL from url_map for rule matching
        file_path_normalized = self._normalize_path(file_path, base_dir)
        url = url_map.get(str(file_path_normalized))
        
        return self._process_text_content(content, str(file_path), url)
    
    def _process_text_content(
        self, 
        content: str, 
        file_path: str, 
        url: str | None
    ) -> str:
        """Process text content using processor module."""
        custom_names = self.server_config.get('custom_names', [])
        custom_ids = self.server_config.get('custom_ids', [])
        replace_mode = self.server_config.get('replace_mode', 'append')
        rules = self.server_config.get('rules', [])
        
        return process_text_content(
            content, file_path, url, 
            custom_names, custom_ids, replace_mode, rules
        )
    
    def _is_image_request(self, path: str) -> bool:
        """Check if the request is for an image."""
        image_extensions = {
            '.png', '.jpg', '.jpeg', '.gif', '.webp', '.bmp', '.svg', '.ico'
        }
        return any(path.lower().endswith(ext) for ext in image_extensions)
    
    def _is_text_file(self, file_path: Path) -> bool:
        """Check if file is a text file."""
        text_extensions = {
            '.txt', '.json', '.csv', '.cvs', '.xml', 
            '.html', '.htm', '.js', '.css'
        }
        return file_path.suffix.lower() in text_extensions or file_path.suffix.lower() == ''
    
    def _send_black_pixel(self):
        """Send a 1x1 black PNG pixel."""
        black_pixel = bytes([
            0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A, 0x00, 0x00, 0x00, 0x0D,
            0x49, 0x48, 0x44, 0x52, 0x00, 0x00, 0x00, 0x01, 0x00, 0x00, 0x00, 0x01,
            0x08, 0x02, 0x00, 0x00, 0x00, 0x90, 0x77, 0x53, 0xDE, 0x00, 0x00, 0x00,
            0x0C, 0x49, 0x44, 0x41, 0x54, 0x08, 0xD7, 0x63, 0xF8, 0xCF, 0xC0, 0x00,
            0x00, 0x03, 0x01, 0x01, 0x00, 0x18, 0xDD, 0x8D, 0xB4, 0x00, 0x00, 0x00,
            0x00, 0x49, 0x45, 0x4E, 0x44, 0xAE, 0x42, 0x60, 0x82
        ])
        
        self.send_response(200)
        self.send_header('Content-Type', 'image/png')
        self.send_header('Content-Length', str(len(black_pixel)))
        self.end_headers()
        self.wfile.write(black_pixel)
    
    def _send_custom_image(self):
        """Send a custom image."""
        custom_image_path = self.server_config.get('custom_image')
        if not custom_image_path:
            self.send_response(500)
            self.end_headers()
            return
        
        # Check if it's a URL or file path
        if custom_image_path.startswith(('http://', 'https://')):
            try:
                response = requests.get(custom_image_path, timeout=10)
                if response.status_code == 200:
                    content = response.content
                    content_type = response.headers.get('Content-Type', 'image/png')
                else:
                    self.send_response(500)
                    self.end_headers()
                    return
            except Exception:
                self.send_response(500)
                self.end_headers()
                return
        else:
            image_path = Path(custom_image_path)
            if not image_path.exists():
                self.send_response(404)
                self.end_headers()
                return
            
            content = image_path.read_bytes()
            content_type, _ = mimetypes.guess_type(str(image_path))
            if not content_type:
                content_type = 'image/png'
        
        self.send_response(200)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(content)))
        self.end_headers()
        self.wfile.write(content)
    
    def _send_text_response(self, content: str, file_path: Path):
        """Send text content as HTTP response."""
        content_bytes = content.encode('utf-8')
        content_type, _ = mimetypes.guess_type(str(file_path))
        if not content_type:
            content_type = 'text/plain'
        
        self.send_response(200)
        self.send_header('Content-Type', f'{content_type}; charset=utf-8')
        self.send_header('Content-Length', str(len(content_bytes)))
        self.end_headers()
        self.wfile.write(content_bytes)
    
    def _send_file(self, file_path: Path):
        """Send file as HTTP response."""
        content = file_path.read_bytes()
        content_type, _ = mimetypes.guess_type(str(file_path))
        if not content_type:
            content_type = 'application/octet-stream'
        
        self.send_response(200)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(content)))
        self.end_headers()
        self.wfile.write(content)
    
    def log_message(self, format, *args):
        """Override to customize logging with domain from Host header."""
        host = self.headers.get('Host', '')
        if ':' in host:
            host = host.split(':')[0]
        
        # Determine protocol
        try:
            server_port = self.server.socket.getsockname()[1]
            protocol = 'https' if server_port == 443 else 'http'
        except (AttributeError, IndexError):
            protocol = 'http'
        
        # Parse request line
        if len(args) >= 1:
            requestline = args[0] if len(args) > 0 else ''
            code = args[1] if len(args) > 1 else '-'
            
            parts = requestline.split(' ', 2)
            if len(parts) >= 3:
                method, path, protocol_version = parts[0], parts[1], parts[2]
            elif len(parts) >= 2:
                method, path = parts[0], parts[1]
                protocol_version = 'HTTP/1.1'
            else:
                method, path, protocol_version = 'GET', requestline, 'HTTP/1.1'
            
            # Build full URL with domain
            if host and host not in ('localhost', '127.0.0.1', '0.0.0.0'):
                full_url = f"{protocol}://{host}{path}"
            else:
                full_url = path
            
            client_ip = self.address_string()
            print(f'[{client_ip}] "{method} {full_url} {protocol_version}" {code} -')
        else:
            super().log_message(format, *args)


def _is_excluded_domain(url: str) -> bool:
    """Check if URL belongs to an excluded domain."""
    try:
        parsed = urlparse(url)
        return parsed.netloc in EXCLUDED_DOMAINS
    except Exception:
        return False
