"""
Main server class for asset serving.
"""

import socketserver
import threading
from pathlib import Path
from typing import List

from .handler import AssetRequestHandler
from .mapping import build_url_map, get_domains
from .ssl import generate_self_signed_cert
from ..web.rules import load_all_rules
from ..config import ServerConfig, default_config


class AssetServer:
    """
    Web server for serving downloaded assets.
    """
    
    def __init__(
        self,
        config: ServerConfig | None = None,
        port: int | None = None,
        https_port: int | None = None,
        base_dir: str | Path | None = None,
        worlds_file: str | Path | None = None,
        respond_with: int | None = None,
        black_pixel: bool = False,
        custom_image: str | Path | None = None,
        custom_names: List[str] | None = None,
        custom_ids: List[str] | None = None,
        replace_mode: str = "append",
        ssl_cert: str | Path | None = None,
        ssl_key: str | Path | None = None
    ):
        """
        Initialize the asset server.
        
        Args:
            config: Server configuration (uses default if not provided)
            port: HTTP port (overrides config)
            https_port: HTTPS port (overrides config)
            base_dir: Base directory (overrides config)
            worlds_file: Path to worlds.json (overrides config)
            respond_with: HTTP status code for all requests (overrides config)
            black_pixel: Respond with black pixel for images (overrides config)
            custom_image: Custom image path/URL (overrides config)
            custom_names: Custom names list (overrides config)
            custom_ids: Custom IDs list (overrides config)
            replace_mode: Replace mode (overrides config)
            ssl_cert: SSL certificate path (overrides config)
            ssl_key: SSL key path (overrides config)
        """
        # Use provided config or default, with overrides
        self.config = config or default_config.server
        
        self.port = port if port is not None else self.config.port
        self.https_port = https_port if https_port is not None else self.config.https_port
        self.base_dir = Path(base_dir) if base_dir is not None else self.config.base_dir
        self.worlds_file = Path(worlds_file) if worlds_file is not None else self.config.worlds_file
        self.ssl_cert = Path(ssl_cert) if ssl_cert is not None else self.config.ssl_cert
        self.ssl_key = Path(ssl_key) if ssl_key is not None else self.config.ssl_key
        
        # Response mode overrides
        self.respond_with = respond_with if respond_with is not None else self.config.respond_with
        self.black_pixel = black_pixel if black_pixel else self.config.black_pixel
        self.custom_image = custom_image if custom_image is not None else self.config.custom_image
        self.custom_names = custom_names if custom_names is not None else self.config.custom_names
        self.custom_ids = custom_ids if custom_ids is not None else self.config.custom_ids
        self.replace_mode = replace_mode if replace_mode != "append" else self.config.replace_mode
        
        self._temp_cert_file: str | None = None
        self._temp_key_file: str | None = None
        
        # Build URL mapping from worlds.json
        url_map = build_url_map(self.worlds_file, self.base_dir)
        
        # Load rules
        rules_dir = Path(__file__).parent.parent / 'web' / 'rules'
        rules = load_all_rules(rules_dir)
        
        self.server_config = {
            'base_dir': str(self.base_dir),
            'url_map': url_map,
            'rules': rules,
            'respond_with': self.respond_with,
            'black_pixel': self.black_pixel,
            'custom_image': str(self.custom_image) if self.custom_image else None,
            'custom_names': self.custom_names,
            'custom_ids': self.custom_ids,
            'replace_mode': self.replace_mode
        }
        
        self.httpd: socketserver.TCPServer | None = None
        self.httpsd: socketserver.TCPServer | None = None
    
    def start(self) -> None:
        """Start the web server(s)."""
        handler = lambda *args, **kwargs: AssetRequestHandler(
            *args, **kwargs, server_config=self.server_config
        )
        
        # Print configuration
        print(f"Serving files from: {self.base_dir.absolute()}")
        print(f"URL mapping: {len(self.server_config['url_map'])} URLs loaded")
        print("Fetching from original URLs first (1s timeout), falling back to local copies")
        
        # Print hosts file entries
        domains = sorted(get_domains(self.server_config['url_map']))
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
        
        if self.respond_with:
            print(f"All requests will respond with HTTP {self.respond_with}")
        if self.black_pixel:
            print("Image requests will return a black pixel")
        if self.custom_image:
            print(f"Image requests will return: {self.custom_image}")
        if self.custom_names or self.custom_ids:
            print(f"User lists will be modified (mode: {self.replace_mode})")
            if self.custom_names:
                print(f"  Custom names: {', '.join(self.custom_names)}")
            if self.custom_ids:
                print(f"  Custom IDs: {', '.join(self.custom_ids)}")
        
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
        
        # Start HTTPS server
        https_port = self.https_port if self.https_port is not None else 443
        ssl_cert = str(self.ssl_cert) if self.ssl_cert else None
        ssl_key = str(self.ssl_key) if self.ssl_key else None
        
        # Generate self-signed cert if not provided
        if not ssl_cert or not ssl_key:
            try:
                print(f"\nGenerating self-signed SSL certificate...")
                self._temp_cert_file, self._temp_key_file = generate_self_signed_cert()
                ssl_cert = self._temp_cert_file
                ssl_key = self._temp_key_file
                print("Self-signed certificate generated (valid for 1 year)")
            except ImportError:
                print("\nWarning: 'cryptography' library not found. HTTPS disabled.")
                print("Install it with: pip install cryptography")
                ssl_cert = None
                ssl_key = None
            except Exception as e:
                print(f"\nWarning: Failed to generate self-signed certificate: {e}")
                print("HTTPS disabled. Provide --ssl-cert and --ssl-key for HTTPS")
                ssl_cert = None
                ssl_key = None
        
        # Start HTTPS server if we have cert/key
        if ssl_cert and ssl_key:
            try:
                import ssl as ssl_module
                self.httpsd = socketserver.TCPServer(("", https_port), handler)
                self.httpsd.allow_reuse_address = True
                context = ssl_module.SSLContext(ssl_module.PROTOCOL_TLS_SERVER)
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
                self._cleanup_temp_certs()
            except Exception as e:
                print(f"Error setting up SSL: {e}")
                self.httpsd = None
                self._cleanup_temp_certs()
        
        if not self.httpd and not self.httpsd:
            print("Failed to start any server.")
            return
        
        print("Press Ctrl+C to stop\n")
        
        # Run servers in separate threads
        threads: List[threading.Thread] = []
        
        if self.httpd:
            http_thread = threading.Thread(
                target=lambda: self.httpd.serve_forever() if self.httpd else None,
                daemon=True
            )
            http_thread.start()
            threads.append(http_thread)
        
        if self.httpsd:
            https_thread = threading.Thread(
                target=lambda: self.httpsd.serve_forever() if self.httpsd else None,
                daemon=True
            )
            https_thread.start()
            threads.append(https_thread)
        
        try:
            # Keep main thread alive
            for thread in threads:
                thread.join()
        except KeyboardInterrupt:
            print("\n\nServer stopped.")
            self.stop()
    
    def stop(self) -> None:
        """Stop the web server(s)."""
        if self.httpd:
            self.httpd.shutdown()
            self.httpd.server_close()
        if self.httpsd:
            self.httpsd.shutdown()
            self.httpsd.server_close()
        self._cleanup_temp_certs()
    
    def _cleanup_temp_certs(self) -> None:
        """Clean up temporary certificate files."""
        if self._temp_cert_file:
            import os
            try:
                os.unlink(self._temp_cert_file)
            except Exception:
                pass
            self._temp_cert_file = None
        if self._temp_key_file:
            import os
            try:
                os.unlink(self._temp_key_file)
            except Exception:
                pass
            self._temp_key_file = None
