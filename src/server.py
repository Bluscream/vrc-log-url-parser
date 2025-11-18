"""
Web server for serving downloaded assets with various response modes.
"""

import argparse
import http.server
import socketserver
import mimetypes
import random
import json
import re
from pathlib import Path
from typing import Optional, List, Tuple, Dict
from urllib.parse import urlparse, unquote
import requests
from io import BytesIO
from .utils import get_file_path_from_url
from .classes import World
from .web.rules import load_all_rules, find_matching_rule

# Default ports
DEFAULT_HTTP_PORT = 80
DEFAULT_HTTPS_PORT = 443


class AssetRequestHandler(http.server.SimpleHTTPRequestHandler):
    """
    Custom request handler for serving assets with various response modes.
    """
    
    def __init__(self, *args, **kwargs):
        self.server_config = kwargs.pop('server_config', {})
        try:
            super().__init__(*args, **kwargs)
        except Exception as e:
            # Ignore SSL errors that occur during connection setup
            # These often happen when clients send malformed requests or try to reuse connections
            import ssl
            if isinstance(e, ssl.SSLError):
                # Silently ignore SSL errors - the connection will be closed
                return
            raise
    
    def handle_one_request(self):
        """Handle a single HTTP request, catching SSL errors."""
        try:
            super().handle_one_request()
        except Exception as e:
            # Ignore SSL errors that occur during request handling
            # These often happen when clients send malformed requests or try to reuse connections
            import ssl
            if isinstance(e, ssl.SSLError):
                # Silently ignore SSL errors - the connection will be closed
                return
            raise
    
    def do_GET(self):
        """Handle GET requests."""
        # Parse the request path
        parsed_path = urlparse(self.path)
        path = unquote(parsed_path.path)
        
        # Remove leading slash
        if path.startswith('/'):
            path = path[1:]
        
        # Get Host header to determine domain
        host = self.headers.get('Host', '')
        if ':' in host:
            host = host.split(':')[0]  # Remove port if present
        
        # Prepend domain to path if we have a host
        if host and host not in ('localhost', '127.0.0.1', '0.0.0.0'):
            path = f"{host}/{path}" if path else host
        
        # Check for custom response code
        respond_with = self.server_config.get('respond_with')
        if respond_with:
            self.send_response(respond_with)
            self.send_header('Content-Type', 'text/plain')
            self.end_headers()
            self.wfile.write(f'{respond_with} Response'.encode())
            return
        
        # Check if it's an image request
        is_image = self._is_image_request(path)
        
        if is_image:
            # Handle image requests
            if self.server_config.get('black_pixel'):
                self._send_black_pixel()
                return
            elif self.server_config.get('custom_image'):
                self._send_custom_image()
                return
        
        # Get local file path (normalize for matching)
        base_dir = Path(self.server_config.get('base_dir', 'www'))
        file_path = base_dir / path
        # Normalize the path (resolve relative paths, handle .., etc.)
        try:
            base_dir_resolved = base_dir.resolve()
            file_path_resolved = file_path.resolve()
            # Make path relative to base_dir for consistent matching
            relative_path = file_path_resolved.relative_to(base_dir_resolved)
            file_path_normalized = base_dir_resolved / relative_path
        except (ValueError, OSError):
            # If path resolution fails, use as-is
            file_path_normalized = file_path
            base_dir_resolved = base_dir
        
        # Try to fetch from original URL first
        url_map = self.server_config.get('url_map', {})
        original_url = url_map.get(str(file_path_normalized))
        
        if original_url:
            # Try to fetch from original URL with 1 second timeout
            try:
                response = requests.get(original_url, timeout=1, stream=False)
                if response.status_code == 200:
                    # Successfully fetched from original - serve it
                    content = response.content
                    content_type = response.headers.get('Content-Type', 'application/octet-stream')
                    
                    # If it's a text file, process it for user injection
                    if self._is_text_file(file_path_normalized):
                        try:
                            content_str = content.decode('utf-8', errors='ignore')
                            processed_content = self._process_text_content(content_str, file_path_normalized, original_url)
                            content = processed_content.encode('utf-8')
                        except:
                            pass  # If processing fails, use original content
                    
                    self.send_response(200)
                    self.send_header('Content-Type', content_type)
                    self.send_header('Content-Length', str(len(content)))
                    self.end_headers()
                    self.wfile.write(content)
                    return
            except (requests.exceptions.Timeout, requests.exceptions.RequestException):
                # Timeout or error - fall through to local file
                pass
        
        # Fall back to local file (use normalized path for file operations)
        if file_path_normalized.exists() and file_path_normalized.is_file():
            # Check if it's a text file that might contain user lists
            if self._is_text_file(file_path_normalized):
                content = self._process_text_file(file_path_normalized)
                self._send_text_response(content, file_path_normalized)
            else:
                # Serve binary file
                self._send_file(file_path_normalized)
        else:
            # File not found
            self.send_response(404)
            self.send_header('Content-Type', 'text/plain')
            self.end_headers()
            self.wfile.write(b'404 Not Found')
    
    def _is_image_request(self, path: str) -> bool:
        """Check if the request is for an image."""
        image_extensions = {'.png', '.jpg', '.jpeg', '.gif', '.webp', '.bmp', '.svg', '.ico'}
        return any(path.lower().endswith(ext) for ext in image_extensions)
    
    def _is_text_file(self, file_path: Path) -> bool:
        """Check if file is a text file."""
        text_extensions = {'.txt', '.json', '.csv', '.cvs', '.xml', '.html', '.htm', '.js', '.css'}
        return file_path.suffix.lower() in text_extensions or file_path.suffix.lower() == ''
    
    def _send_black_pixel(self):
        """Send a 1x1 black PNG pixel."""
        # 1x1 black PNG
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
        if custom_image_path.startswith('http://') or custom_image_path.startswith('https://'):
            # Download from URL
            try:
                response = requests.get(custom_image_path, timeout=10)
                if response.status_code == 200:
                    content = response.content
                    content_type = response.headers.get('Content-Type', 'image/png')
                else:
                    self.send_response(500)
                    self.end_headers()
                    return
            except Exception as e:
                self.send_response(500)
                self.end_headers()
                return
        else:
            # Read from file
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
    
    def _process_text_content(self, content: str, file_path: Path, url: Optional[str] = None) -> str:
        """Process text content and inject custom names/IDs if needed."""
        custom_names = self.server_config.get('custom_names', [])
        custom_ids = self.server_config.get('custom_ids', [])
        replace_mode = self.server_config.get('replace_mode', 'append')
        
        if not custom_names and not custom_ids:
            return content
        
        # Try to find a matching rule
        rules = self.server_config.get('rules', [])
        if rules and url:
            rule = find_matching_rule(url, rules)
            if rule:
                return rule.process(content, custom_names, custom_ids, replace_mode)
        
        # Fall back to default processing
        if self._is_json_format(content):
            return self._process_json(content, custom_names, custom_ids, replace_mode)
        elif self._is_newline_format(content):
            return self._process_newline(content, custom_names, custom_ids, replace_mode)
        else:
            # Try to process as newline-separated
            return self._process_newline(content, custom_names, custom_ids, replace_mode)
    
    def _process_text_file(self, file_path: Path) -> str:
        """Process text file and inject custom names/IDs if needed."""
        content = file_path.read_text(encoding='utf-8', errors='ignore')
        # Try to get URL from url_map for rule matching
        # Normalize path to match url_map keys
        base_dir = Path(self.server_config.get('base_dir', 'www'))
        try:
            base_dir_resolved = base_dir.resolve()
            file_path_resolved = file_path.resolve()
            relative_path = file_path_resolved.relative_to(base_dir_resolved)
            file_path_normalized = base_dir_resolved / relative_path
        except (ValueError, OSError):
            file_path_normalized = file_path
        
        url_map = self.server_config.get('url_map', {})
        url = url_map.get(str(file_path_normalized))
        return self._process_text_content(content, file_path, url)
    
    def _is_json_format(self, content: str) -> bool:
        """Check if content is JSON format."""
        content_stripped = content.strip()
        return (content_stripped.startswith('[') and content_stripped.endswith(']')) or \
               (content_stripped.startswith('{') and content_stripped.endswith('}'))
    
    def _is_newline_format(self, content: str) -> bool:
        """Check if content is newline-separated format."""
        lines = content.strip().split('\n')
        # If most lines are single values (not key-value pairs), it's likely newline format
        return len(lines) > 1 and all(':' not in line or line.count(':') == 1 for line in lines[:5])
    
    def _process_json(self, content: str, custom_names: List[str], custom_ids: List[str], replace_mode: str) -> str:
        """Process JSON content."""
        try:
            data = json.loads(content)
            
            if isinstance(data, list):
                # List of strings (usernames or IDs)
                # Only inject if we can determine the type
                if self._is_user_id_list(data) or self._is_name_list(data):
                    result = self._inject_into_list(data, custom_names, custom_ids, replace_mode)
                    return json.dumps(result, indent=2, ensure_ascii=False)
                return content
            elif isinstance(data, dict):
                # Dictionary - look for lists that might contain usernames/IDs
                result = data.copy()
                for key, value in result.items():
                    if isinstance(value, list) and value:
                        # Check if it looks like a username/ID list and determine type
                        # Only inject if we can determine it's a name list or ID list
                        if self._is_user_id_list(value) or self._is_name_list(value):
                            result[key] = self._inject_into_list(value, custom_names, custom_ids, replace_mode)
                return json.dumps(result, indent=2, ensure_ascii=False)
            else:
                return content
        except json.JSONDecodeError:
            return content
    
    def _process_newline(self, content: str, custom_names: List[str], custom_ids: List[str], replace_mode: str) -> str:
        """Process newline-separated content."""
        lines = [line.strip() for line in content.split('\n') if line.strip()]
        
        if not lines:
            # For empty files, can't determine type, so don't inject anything
            return content
        
        # Check if lines look like usernames/IDs and determine type
        if self._is_user_id_list(lines) or self._is_name_list(lines):
            result = self._inject_into_list(lines, custom_names, custom_ids, replace_mode)
            return '\n'.join(result) + '\n'
        
        return content
    
    def _looks_like_user_list(self, items: List[str]) -> bool:
        """Check if a list looks like it contains usernames or user IDs."""
        if not items:
            return False
        
        # Check for user ID pattern (usr_...)
        user_id_pattern = re.compile(r'^usr_[a-f0-9-]+$', re.IGNORECASE)
        id_count = sum(1 for item in items[:10] if user_id_pattern.match(str(item)))
        
        # If more than half look like IDs, it's probably a user list
        if id_count > len(items[:10]) / 2:
            return True
        
        # Check if items look like usernames (alphanumeric, underscores, reasonable length)
        username_pattern = re.compile(r'^[a-zA-Z0-9_]{1,50}$')
        username_count = sum(1 for item in items[:10] if username_pattern.match(str(item)))
        
        # If most look like usernames, it's probably a user list
        return username_count > len(items[:10]) * 0.7
    
    def _is_user_id_list(self, items: List[str]) -> bool:
        """Check if a list primarily contains user IDs (usr_...)."""
        if not items:
            return False
        
        # Check for user ID pattern (usr_...)
        user_id_pattern = re.compile(r'^usr_[a-f0-9-]+$', re.IGNORECASE)
        id_count = sum(1 for item in items[:10] if user_id_pattern.match(str(item)))
        
        # If more than half look like IDs, it's a user ID list
        return id_count > len(items[:10]) / 2
    
    def _is_name_list(self, items: List[str]) -> bool:
        """Check if a list primarily contains usernames (not user IDs)."""
        if not items:
            return False
        
        # Check for user ID pattern (usr_...)
        user_id_pattern = re.compile(r'^usr_[a-f0-9-]+$', re.IGNORECASE)
        id_count = sum(1 for item in items[:10] if user_id_pattern.match(str(item)))
        
        # If less than half are IDs, and items look like names, it's a name list
        if id_count <= len(items[:10]) / 2:
            username_pattern = re.compile(r'^[a-zA-Z0-9_]{1,50}$')
            username_count = sum(1 for item in items[:10] if username_pattern.match(str(item)))
            return username_count > len(items[:10]) * 0.7
        
        return False
    
    def _inject_into_list(self, original: List[str], custom_names: List[str], custom_ids: List[str], replace_mode: str) -> List[str]:
        """Inject custom names/IDs into a list based on replace_mode. Only injects matching types."""
        # Determine if this is a name list or ID list
        is_id_list = self._is_user_id_list(original)
        is_name_list = self._is_name_list(original)
        
        # Determine which items to inject
        if is_id_list:
            # Only inject user IDs into ID lists
            items_to_inject = custom_ids
        elif is_name_list:
            # Only inject names into name lists
            items_to_inject = custom_names
        else:
            # Can't determine type, don't inject anything
            return original
        
        if not items_to_inject:
            return original
        
        if replace_mode == 'empty':
            return items_to_inject
        elif replace_mode == 'prepend':
            return items_to_inject + original
        elif replace_mode == 'append':
            return original + items_to_inject
        elif replace_mode == 'inject':
            # Inject at random positions
            result = original.copy()
            for item in items_to_inject:
                if result:
                    pos = random.randint(0, len(result))
                    result.insert(pos, item)
                else:
                    result.append(item)
            return result
        else:
            return original
    
    def _send_text_response(self, content: str, file_path: Path):
        """Send text content as HTTP response."""
        content_bytes = content.encode('utf-8')
        
        # Guess content type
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
        # Get Host header for domain
        host = self.headers.get('Host', '')
        if ':' in host:
            host = host.split(':')[0]  # Remove port if present
        
        # Determine protocol (HTTP or HTTPS)
        try:
            server_port = self.server.socket.getsockname()[1]
            protocol = 'https' if server_port == 443 else 'http'
        except (AttributeError, IndexError):
            protocol = 'http'
        
        # Parse the format string and args
        # Standard format is: '"%s" %s %s' with args: (requestline, code, size)
        if len(args) >= 1:
            requestline = args[0] if len(args) > 0 else ''
            code = args[1] if len(args) > 1 else '-'
            size = args[2] if len(args) > 2 else '-'
            
            # Parse requestline (format: "METHOD /path HTTP/1.1")
            parts = requestline.split(' ', 2)
            if len(parts) >= 3:
                method = parts[0]
                path = parts[1]
                protocol_version = parts[2]
            elif len(parts) >= 2:
                method = parts[0]
                path = parts[1]
                protocol_version = 'HTTP/1.1'
            else:
                method = 'GET'
                path = requestline
                protocol_version = 'HTTP/1.1'
            
            # Build full URL with domain
            if host and host not in ('localhost', '127.0.0.1', '0.0.0.0'):
                full_url = f"{protocol}://{host}{path}"
            else:
                full_url = path
            
            # Log in the requested format
            client_ip = self.address_string()
            print(f'[{client_ip}] "{method} {full_url} {protocol_version}" {code} -')
        else:
            # Fallback to default logging if format is unexpected
            super().log_message(format, *args)


class AssetServer:
    """
    Web server for serving downloaded assets.
    """
    
    def __init__(
        self,
        port: int = DEFAULT_HTTP_PORT,
        https_port: Optional[int] = None,
        base_dir: str = "www",
        worlds_file: str = "worlds.json",
        respond_with: Optional[int] = None,
        black_pixel: bool = False,
        custom_image: Optional[str] = None,
        custom_names: Optional[List[str]] = None,
        custom_ids: Optional[List[str]] = None,
        replace_mode: str = "append",
        ssl_cert: Optional[str] = None,
        ssl_key: Optional[str] = None
    ):
        """
        Initialize the asset server.
        
        Args:
            port: HTTP port to listen on (default: 80)
            https_port: HTTPS port to listen on (default: 443, requires SSL cert/key)
            base_dir: Base directory to serve files from
            worlds_file: Path to worlds.json file for URL mapping
            respond_with: HTTP status code to respond with for all requests
            black_pixel: If True, respond to image requests with black pixel
            custom_image: Path or URL to custom image for image requests
            custom_names: List of custom names to inject
            custom_ids: List of custom user IDs to inject
            replace_mode: How to handle user lists (empty/prepend/append/inject)
            ssl_cert: Path to SSL certificate file for HTTPS
            ssl_key: Path to SSL private key file for HTTPS
        """
        self.port = port
        self.https_port = https_port
        self.ssl_cert = ssl_cert
        self.ssl_key = ssl_key
        self.base_dir = Path(base_dir)
        self.worlds_file = Path(worlds_file)
        self._temp_cert_file = None
        self._temp_key_file = None
        
        # Build URL mapping from worlds.json
        url_map = self._build_url_map()
        
        # Set up rules directory and load all rules
        rules_dir = Path(__file__).parent / 'web' / 'rules'
        rules = load_all_rules(rules_dir)
        
        self.server_config = {
            'base_dir': str(self.base_dir),
            'url_map': url_map,
            'rules': rules,
            'respond_with': respond_with,
            'black_pixel': black_pixel,
            'custom_image': custom_image,
            'custom_names': custom_names or [],
            'custom_ids': custom_ids or [],
            'replace_mode': replace_mode
        }
        self.httpd = None
        self.httpsd = None
    
    def _build_url_map(self) -> Dict[str, str]:
        """
        Build a mapping from file paths to original URLs.
        
        Returns:
            Dictionary mapping file paths (as strings) to original URLs
        """
        EXCLUDED_DOMAINS = {'api.github.com', 'assets.vrchat.com', 'www.youtube.com', 'i.imgur.com'}
        
        url_map = {}
        
        if not self.worlds_file.exists():
            return url_map
        
        try:
            with open(self.worlds_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            if not isinstance(data, list):
                return url_map
            
            # Iterate through all worlds and their assets
            base_dir_resolved = self.base_dir.resolve()
            for world_data in data:
                world = World.from_dict(world_data)
                
                # Add string URLs
                for asset in world.strings:
                    # Skip excluded domains
                    try:
                        parsed = urlparse(asset.url)
                        if parsed.netloc in EXCLUDED_DOMAINS:
                            continue
                    except Exception:
                        pass
                    
                    file_path = get_file_path_from_url(asset.url, self.base_dir)
                    # Normalize path for consistent matching
                    try:
                        file_path_resolved = file_path.resolve()
                        relative_path = file_path_resolved.relative_to(base_dir_resolved)
                        file_path_normalized = base_dir_resolved / relative_path
                    except (ValueError, OSError):
                        file_path_normalized = file_path
                    url_map[str(file_path_normalized)] = asset.url
                
                # Add image URLs
                for asset in world.images:
                    # Skip excluded domains
                    try:
                        parsed = urlparse(asset.url)
                        if parsed.netloc in EXCLUDED_DOMAINS:
                            continue
                    except Exception:
                        pass
                    
                    file_path = get_file_path_from_url(asset.url, self.base_dir)
                    # Normalize path for consistent matching
                    try:
                        file_path_resolved = file_path.resolve()
                        relative_path = file_path_resolved.relative_to(base_dir_resolved)
                        file_path_normalized = base_dir_resolved / relative_path
                    except (ValueError, OSError):
                        file_path_normalized = file_path
                    url_map[str(file_path_normalized)] = asset.url
        
        except Exception as e:
            print(f"Warning: Could not build URL map from {self.worlds_file}: {e}")
        
        return url_map
    
    def _get_domains(self) -> set[str]:
        """
        Extract all unique domains from the URL map.
        
        Returns:
            Set of domain names (excluding api.github.com and assets.vrchat.com)
        """
        EXCLUDED_DOMAINS = {'api.github.com', 'assets.vrchat.com', 'www.youtube.com', 'i.imgur.com'}
        domains = set()
        for url in self.server_config.get('url_map', {}).values():
            try:
                parsed = urlparse(url)
                if parsed.netloc and parsed.netloc not in EXCLUDED_DOMAINS:
                    domains.add(parsed.netloc)
            except Exception:
                pass
        return domains
    
    def _generate_self_signed_cert(self) -> tuple[str, str]:
        """
        Generate a self-signed SSL certificate.
        
        Returns:
            Tuple of (cert_file_path, key_file_path)
        """
        import tempfile
        import ipaddress
        from datetime import datetime, timedelta
        from cryptography import x509
        from cryptography.x509.oid import NameOID
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import rsa
        
        # Create temporary files for cert and key
        cert_file = tempfile.NamedTemporaryFile(mode='wb', delete=False, suffix='.pem')
        key_file = tempfile.NamedTemporaryFile(mode='wb', delete=False, suffix='.pem')
        
        try:
            # Generate private key
            private_key = rsa.generate_private_key(
                public_exponent=65537,
                key_size=2048,
            )
            
            # Create certificate
            subject = issuer = x509.Name([
                x509.NameAttribute(NameOID.COUNTRY_NAME, "US"),
                x509.NameAttribute(NameOID.STATE_OR_PROVINCE_NAME, "CA"),
                x509.NameAttribute(NameOID.LOCALITY_NAME, "San Francisco"),
                x509.NameAttribute(NameOID.ORGANIZATION_NAME, "VRChat Asset Server"),
                x509.NameAttribute(NameOID.COMMON_NAME, "localhost"),
            ])
            
            cert = x509.CertificateBuilder().subject_name(
                subject
            ).issuer_name(
                issuer
            ).public_key(
                private_key.public_key()
            ).serial_number(
                x509.random_serial_number()
            ).not_valid_before(
                datetime.utcnow()
            ).not_valid_after(
                datetime.utcnow() + timedelta(days=365)
            ).add_extension(
                x509.SubjectAlternativeName([
                    x509.DNSName("localhost"),
                    x509.DNSName("127.0.0.1"),
                    x509.IPAddress(ipaddress.IPv4Address("127.0.0.1")),
                    x509.IPAddress(ipaddress.IPv6Address("::1")),
                ]),
                critical=False,
            ).sign(private_key, hashes.SHA256())
            
            # Write certificate
            cert_file.write(cert.public_bytes(serialization.Encoding.PEM))
            cert_file.close()
            
            # Write private key
            key_file.write(private_key.private_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PrivateFormat.PKCS8,
                encryption_algorithm=serialization.NoEncryption()
            ))
            key_file.close()
            
            return cert_file.name, key_file.name
        except Exception as e:
            # Clean up on error
            import os
            try:
                os.unlink(cert_file.name)
            except:
                pass
            try:
                os.unlink(key_file.name)
            except:
                pass
            raise e
    
    def start(self):
        """Start the web server(s)."""
        import threading
        import ipaddress
        
        handler = lambda *args, **kwargs: AssetRequestHandler(*args, **kwargs, server_config=self.server_config)
        
        # Print configuration
        print(f"Serving files from: {self.base_dir.absolute()}")
        print(f"URL mapping: {len(self.server_config['url_map'])} URLs loaded")
        print("Fetching from original URLs first (1s timeout), falling back to local copies")
        
        # Print hosts file entries
        domains = sorted(self._get_domains())
        if domains:
            print("\n" + "=" * 60)
            print("Add this line to your hosts file (%WINDIR%\\System32\\drivers\\etc\\hosts):")
            print("=" * 60)
            domains_line = "127.0.0.1 " + " ".join(domains)
            print(domains_line)
            print("=" * 60)
            print("After adding, flush DNS cache: ipconfig /flushdns")
            print("For HTTPS, accept the self-signed certificate warning in your browser")
            print("=" * 60 + "\n")
        if self.server_config['respond_with']:
            print(f"All requests will respond with HTTP {self.server_config['respond_with']}")
        if self.server_config['black_pixel']:
            print("Image requests will return a black pixel")
        if self.server_config['custom_image']:
            print(f"Image requests will return: {self.server_config['custom_image']}")
        if self.server_config['custom_names'] or self.server_config['custom_ids']:
            print(f"User lists will be modified (mode: {self.server_config['replace_mode']})")
            if self.server_config['custom_names']:
                print(f"  Custom names: {', '.join(self.server_config['custom_names'])}")
            if self.server_config['custom_ids']:
                print(f"  Custom IDs: {', '.join(self.server_config['custom_ids'])}")
        
        # Start HTTP server
        try:
            self.httpd = socketserver.TCPServer(("", self.port), handler)
            self.httpd.allow_reuse_address = True
            print(f"\nHTTP server starting on port {self.port}")
            print(f"Server running at http://0.0.0.0:{self.port}/")
        except OSError as e:
            print(f"Error starting HTTP server on port {self.port}: {e}")
            if "Address already in use" in str(e):
                print(f"Port {self.port} is already in use. Try a different port with --port")
            self.httpd = None
        
        # Start HTTPS server (always enabled by default)
        https_port = self.https_port if self.https_port is not None else DEFAULT_HTTPS_PORT
        ssl_cert = self.ssl_cert
        ssl_key = self.ssl_key
        temp_cert_file = None
        temp_key_file = None
        
        # Generate self-signed cert if not provided
        if not ssl_cert or not ssl_key:
            try:
                print(f"\nGenerating self-signed SSL certificate...")
                temp_cert_file, temp_key_file = self._generate_self_signed_cert()
                ssl_cert = temp_cert_file
                ssl_key = temp_key_file
                print("Self-signed certificate generated (valid for 1 year)")
            except ImportError:
                print("\nWarning: 'cryptography' library not found. HTTPS disabled.")
                print("Install it with: pip install cryptography")
                print("Or provide --ssl-cert and --ssl-key for HTTPS")
                self.httpsd = None
            except Exception as e:
                print(f"\nWarning: Failed to generate self-signed certificate: {e}")
                print("HTTPS disabled. Provide --ssl-cert and --ssl-key for HTTPS")
                self.httpsd = None
        
        # Start HTTPS server if we have cert/key
        if ssl_cert and ssl_key:
            try:
                import ssl
                self.httpsd = socketserver.TCPServer(("", https_port), handler)
                self.httpsd.allow_reuse_address = True
                context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
                context.load_cert_chain(ssl_cert, ssl_key)
                self.httpsd.socket = context.wrap_socket(self.httpsd.socket, server_side=True)
                print(f"HTTPS server starting on port {https_port}")
                print(f"Server running at https://0.0.0.0:{https_port}/")
                if self._temp_cert_file:
                    print("Note: Using self-signed certificate (browsers will show security warning)")
            except OSError as e:
                print(f"Error starting HTTPS server on port {https_port}: {e}")
                if "Address already in use" in str(e):
                    print(f"Port {https_port} is already in use.")
                self.httpsd = None
                # Clean up temp files on error
                if self._temp_cert_file:
                    import os
                    try:
                        os.unlink(self._temp_cert_file)
                        os.unlink(self._temp_key_file)
                    except:
                        pass
                    self._temp_cert_file = None
                    self._temp_key_file = None
            except Exception as e:
                print(f"Error setting up SSL: {e}")
                self.httpsd = None
                # Clean up temp files on error
                if self._temp_cert_file:
                    import os
                    try:
                        os.unlink(self._temp_cert_file)
                        os.unlink(self._temp_key_file)
                    except:
                        pass
                    self._temp_cert_file = None
                    self._temp_key_file = None
        
        if not self.httpd and not self.httpsd:
            print("Failed to start any server.")
            return
        
        print("Press Ctrl+C to stop\n")
        
        # Run servers in separate threads
        def run_http():
            if self.httpd:
                self.httpd.serve_forever()
        
        def run_https():
            if self.httpsd:
                self.httpsd.serve_forever()
        
        threads = []
        if self.httpd:
            http_thread = threading.Thread(target=run_http, daemon=True)
            http_thread.start()
            threads.append(http_thread)
        
        if self.httpsd:
            https_thread = threading.Thread(target=run_https, daemon=True)
            https_thread.start()
            threads.append(https_thread)
        
        try:
            # Keep main thread alive
            for thread in threads:
                thread.join()
        except KeyboardInterrupt:
            print("\n\nServer stopped.")
            self.stop()
    
    def stop(self):
        """Stop the web server(s)."""
        if self.httpd:
            self.httpd.shutdown()
            self.httpd.server_close()
        if self.httpsd:
            self.httpsd.shutdown()
            self.httpsd.server_close()


def main():
    """Main function for standalone execution."""
    parser = argparse.ArgumentParser(
        description="Web server for serving downloaded assets",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python -m src.server                              # Start server on default port
  python -m src.server --port 8080                   # Start on custom port
  python -m src.server --respond-with 404           # Respond with 404 to all requests
  python -m src.server --black-pixel                # Return black pixel for images
  python -m src.server --custom-image image.png     # Return custom image for images
  python -m src.server --custom-names "User1,User2" # Inject names into user lists
  python -m src.server --custom-ids "usr_123..."    # Inject IDs into user lists
  python -m src.server --replace-mode prepend       # Prepend custom items
        """
    )
    parser.add_argument(
        '--port',
        type=int,
        default=DEFAULT_PORT,
        help=f'Port to listen on (default: {DEFAULT_PORT})'
    )
    parser.add_argument(
        '--base-dir',
        type=str,
        default='www',
        help='Base directory to serve files from (default: www)'
    )
    parser.add_argument(
        '--worlds-file',
        type=str,
        default='worlds.json',
        help='Path to worlds.json file for URL mapping (default: worlds.json)'
    )
    parser.add_argument(
        '--respond-with',
        type=int,
        help='HTTP status code to respond with for all requests'
    )
    parser.add_argument(
        '--black-pixel',
        action='store_true',
        help='Respond to all image requests with a black pixel'
    )
    parser.add_argument(
        '--custom-image',
        type=str,
        help='Path or URL to custom image for image requests'
    )
    parser.add_argument(
        '--custom-names',
        type=str,
        help='Comma-separated list of names to inject into user lists'
    )
    parser.add_argument(
        '--custom-ids',
        type=str,
        help='Comma-separated list of user IDs to inject into user lists'
    )
    parser.add_argument(
        '--replace-mode',
        type=str,
        choices=['empty', 'prepend', 'append', 'inject'],
        default='append',
        help='How to handle user lists: empty/prepend/append/inject (default: append)'
    )
    
    args = parser.parse_args()
    
    # Parse custom names and IDs
    custom_names = [name.strip() for name in args.custom_names.split(',')] if args.custom_names else []
    custom_ids = [id.strip() for id in args.custom_ids.split(',')] if args.custom_ids else []
    
    # Validate
    if args.black_pixel and args.custom_image:
        print("Error: Cannot specify both --black-pixel and --custom-image")
        return 1
    
    # Create and start server
    server = AssetServer(
        port=args.port,
        base_dir=args.base_dir,
        worlds_file=args.worlds_file,
        respond_with=args.respond_with,
        black_pixel=args.black_pixel,
        custom_image=args.custom_image,
        custom_names=custom_names,
        custom_ids=custom_ids,
        replace_mode=args.replace_mode
    )
    
    server.start()
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
