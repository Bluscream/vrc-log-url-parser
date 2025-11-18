"""
VRChat Asset Downloader
Downloads all strings and images from worlds.json and saves them
under www/<domain>/path/to/file structure.
Also updates the worlds with download metadata (code, content_type, size).
"""

import requests
from pathlib import Path
from typing import TypedDict, List, Set
import time

from .utils import get_file_path_from_url
from .classes import World
from .config import DownloadConfig, default_config


class DownloadResult(TypedDict, total=False):
    """Type definition for download result."""
    success: bool
    code: int
    content_type: str
    error: str | None
    requires_vrc_headers: bool
    size: int | None


class Downloader:
    """
    Downloader for VRChat asset URLs.
    """
    
    def __init__(self, config: DownloadConfig | None = None):
        """
        Initialize the downloader.
        
        Args:
            config: Download configuration (uses default if not provided)
        """
        self.config = config or default_config.download
        self.output_dir = self.config.output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.headers = self.config.headers
    
    def _guess_content_type(self, file_path: Path) -> str:
        """Guess content type from file extension."""
        suffix = file_path.suffix.lower()
        match suffix:
            case '.json':
                return "application/json"
            case '.png' | '.jpg' | '.jpeg' | '.gif' | '.webp':
                return f"image/{suffix[1:]}"
            case _:
                return "text/plain"
    
    def _handle_existing_file(
        self, 
        output_path: Path, 
        result: DownloadResult
    ) -> DownloadResult:
        """Handle case where file already exists."""
        file_size = output_path.stat().st_size
        print(f"  [SKIP] Already exists: {output_path.relative_to(self.output_dir)} ({file_size:,} bytes)")
        result["success"] = True
        result["code"] = 200
        result["size"] = file_size
        result["content_type"] = self._guess_content_type(output_path)
        return result
    
    def _save_response(
        self, 
        response: requests.Response, 
        output_path: Path, 
        is_string: bool
    ) -> int:
        """Save response content to file and return file size."""
        content_type_lower = response.headers.get('Content-Type', '').lower()
        is_text = (
            is_string 
            or 'text' in content_type_lower 
            or 'json' in content_type_lower 
            or 'xml' in content_type_lower
        )
        
        if is_text:
            output_path.write_text(response.text, encoding='utf-8')
        else:
            output_path.write_bytes(response.content)
        
        return output_path.stat().st_size
    
    def _try_download_without_headers(
        self, 
        url: str, 
        output_path: Path, 
        is_string: bool
    ) -> tuple[DownloadResult, bool, Exception | None]:
        """
        Try downloading without VRC headers.
        
        Returns:
            Tuple of (result, got_auth_error, first_error)
        """
        result: DownloadResult = {
            "success": False,
            "code": 0,
            "content_type": "",
            "error": None,
            "requires_vrc_headers": False,
            "size": None
        }
        got_auth_error = False
        first_error: Exception | None = None
        
        for attempt in range(self.config.max_retries):
            try:
                response = requests.get(
                    url, 
                    headers={}, 
                    timeout=self.config.request_timeout, 
                    stream=True
                )
                result["code"] = response.status_code
                result["content_type"] = response.headers.get('Content-Type', '').split(';')[0].strip()
                
                # Check for auth errors
                if result["code"] in (401, 403):
                    got_auth_error = True
                    first_error = requests.exceptions.HTTPError(
                        f"{result['code']} {response.reason}"
                    )
                    break
                
                response.raise_for_status()
                
                file_size = self._save_response(response, output_path, is_string)
                print(f"  [OK] Downloaded: {output_path.relative_to(self.output_dir)} ({file_size:,} bytes)")
                result["success"] = True
                result["requires_vrc_headers"] = False
                result["size"] = file_size
                return result, False, None
                
            except requests.exceptions.HTTPError as e:
                if hasattr(e.response, 'status_code') and e.response.status_code in (401, 403):
                    got_auth_error = True
                    first_error = e
                    break
                first_error = e
                if attempt < self.config.max_retries - 1:
                    time.sleep(self.config.request_delay * (attempt + 1))
                else:
                    break
            except requests.exceptions.RequestException as e:
                first_error = e
                if attempt < self.config.max_retries - 1:
                    time.sleep(self.config.request_delay * (attempt + 1))
                else:
                    break
            except Exception as e:
                first_error = e
                if attempt < self.config.max_retries - 1:
                    time.sleep(self.config.request_delay * (attempt + 1))
                else:
                    break
        
        return result, got_auth_error, first_error
    
    def _try_download_with_headers(
        self, 
        url: str, 
        output_path: Path, 
        is_string: bool
    ) -> DownloadResult:
        """Try downloading with VRC headers."""
        result: DownloadResult = {
            "success": False,
            "code": 0,
            "content_type": "",
            "error": None,
            "requires_vrc_headers": True,
            "size": None
        }
        
        for attempt in range(self.config.max_retries):
            try:
                response = requests.get(
                    url, 
                    headers=self.headers, 
                    timeout=self.config.request_timeout, 
                    stream=True
                )
                result["code"] = response.status_code
                result["content_type"] = response.headers.get('Content-Type', '').split(';')[0].strip()
                
                response.raise_for_status()
                
                file_size = self._save_response(response, output_path, is_string)
                print(f"  [OK] Downloaded (with VRC headers): {output_path.relative_to(self.output_dir)} ({file_size:,} bytes)")
                result["success"] = True
                result["size"] = file_size
                return result
                
            except requests.exceptions.RequestException as e:
                if attempt < self.config.max_retries - 1:
                    print(f"  [RETRY {attempt + 1}/{self.config.max_retries}] Error downloading {url} (with headers): {e}")
                    time.sleep(self.config.request_delay * (attempt + 1))
                else:
                    result["error"] = str(e)
                    return result
            except Exception as e:
                result["error"] = str(e)
                return result
        
        result["error"] = "All retries failed"
        return result
    
    def download_file(
        self, 
        url: str, 
        output_path: Path, 
        is_string: bool = False, 
        skip_existing: bool = False
    ) -> DownloadResult:
        """
        Download a file from URL and save it to the specified path.
        
        Args:
            url: URL to download
            output_path: Path where to save the file
            is_string: Whether this is a string/text file
            skip_existing: If True, skip download if file already exists
        
        Returns:
            Download result dictionary
        """
        result: DownloadResult = {
            "success": False,
            "code": 0,
            "content_type": "",
            "error": None,
            "requires_vrc_headers": False,
            "size": None
        }
        
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        if skip_existing and output_path.exists():
            return self._handle_existing_file(output_path, result)
        
        # Try without headers first
        result, got_auth_error, first_error = self._try_download_without_headers(
            url, output_path, is_string
        )
        
        if result["success"]:
            return result
        
        # Only try with headers if we got an auth error
        if got_auth_error:
            result = self._try_download_with_headers(url, output_path, is_string)
            return result
        
        # Failed without auth error - don't try headers
        result["error"] = str(first_error) if first_error else "Download failed"
        return result
    
    def _collect_urls(
        self, 
        worlds: List[World], 
        skip_strings: bool, 
        skip_images: bool
    ) -> tuple[Set[str], Set[str]]:
        """Collect unique URLs from worlds."""
        string_urls: Set[str] = set()
        image_urls: Set[str] = set()
        
        for world in worlds:
            if not skip_strings:
                string_urls.update(world.get_all_string_urls())
            if not skip_images:
                image_urls.update(world.get_all_image_urls())
        
        return string_urls, image_urls
    
    def _download_urls(
        self,
        urls: Set[str],
        is_string: bool,
        skip_existing: bool,
        worlds: List[World],
        label: str
    ) -> tuple[int, int]:
        """Download a set of URLs and return (success_count, failed_count)."""
        if not urls:
            return 0, 0
        
        print("=" * 60)
        print(f"Downloading {label.upper()}...")
        print("=" * 60)
        
        success_count = 0
        failed_count = 0
        
        for i, url in enumerate(sorted(urls), 1):
            print(f"[{i}/{len(urls)}] {url}")
            output_path = get_file_path_from_url(url, self.output_dir)
            result = self.download_file(url, output_path, is_string=is_string, skip_existing=skip_existing)
            
            # Update world metadata
            requires_vrc_headers = result.get("requires_vrc_headers", False)
            size = result.get("size")
            for world in worlds:
                if is_string:
                    world.update_string_metadata(url, result["code"], result["content_type"], requires_vrc_headers, size)
                else:
                    world.update_image_metadata(url, result["code"], result["content_type"], requires_vrc_headers, size)
            
            if result["success"]:
                success_count += 1
            else:
                failed_count += 1
            
            if i < len(urls):
                time.sleep(self.config.request_delay)
        
        return success_count, failed_count
    
    def run(
        self, 
        worlds: List[World], 
        skip_strings: bool = False, 
        skip_images: bool = False, 
        skip_existing: bool = False
    ) -> List[World]:
        """
        Download assets for the given worlds.
        
        Args:
            worlds: List of World instances
            skip_strings: If True, skip downloading string URLs
            skip_images: If True, skip downloading image URLs
            skip_existing: If True, skip downloading files that already exist
            
        Returns:
            Updated list of World instances
        """
        print(f"\nCollecting URLs from {len(worlds)} world(s)...")
        string_urls, image_urls = self._collect_urls(worlds, skip_strings, skip_images)
        
        total_urls = len(string_urls) + len(image_urls)
        print(f"Found {len(string_urls)} unique string URL(s) and {len(image_urls)} unique image URL(s)")
        print(f"Total: {total_urls} URL(s) to download\n")
        
        if total_urls == 0:
            print("No URLs to download.")
            return worlds
        
        # Download strings
        if skip_strings:
            print("Skipping strings")
            string_success, string_failed = 0, 0
        else:
            string_success, string_failed = self._download_urls(
                string_urls, True, skip_existing, worlds, "STRINGS"
            )
        
        # Download images
        if skip_images:
            print("\nSkipping images")
            image_success, image_failed = 0, 0
        else:
            image_success, image_failed = self._download_urls(
                image_urls, False, skip_existing, worlds, "IMAGES"
            )
        
        # Summary
        print("\n" + "=" * 60)
        print("DOWNLOAD SUMMARY")
        print("=" * 60)
        print(f"Strings: {string_success} succeeded, {string_failed} failed" if not skip_strings else "Strings: skipped")
        print(f"Images:  {image_success} succeeded, {image_failed} failed" if not skip_images else "Images:  skipped")
        print(f"Total:   {string_success + image_success} succeeded, {string_failed + image_failed} failed")
        print(f"\nFiles saved to: {self.output_dir.absolute()}")
        
        return worlds


def main() -> None:
    """Main function for standalone execution."""
    import argparse
    from .storage import load_worlds, save_worlds
    from .config import default_config
    
    parser = argparse.ArgumentParser(
        description="Download strings and images from worlds.json",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python -m src.downloader                    # Download both strings and images
  python -m src.downloader --skip-strings     # Download only images
  python -m src.downloader --skip-images      # Download only strings
  python -m src.downloader --skip-strings --skip-images  # (does nothing)
        """
    )
    parser.add_argument('--skip-strings', action='store_true', help='Skip downloading string URLs')
    parser.add_argument('--skip-images', action='store_true', help='Skip downloading image URLs')
    parser.add_argument('--skip-existing', action='store_true', help='Skip downloading files that already exist')
    args = parser.parse_args()
    
    worlds_file = default_config.parser.worlds_file
    try:
        worlds = load_worlds(worlds_file)
    except Exception as e:
        print(f"Error loading {worlds_file}: {e}")
        return
    
    downloader = Downloader()
    updated_worlds = downloader.run(
        worlds,
        skip_strings=args.skip_strings,
        skip_images=args.skip_images,
        skip_existing=args.skip_existing
    )
    
    save_worlds(worlds_file, updated_worlds)
    print(f"\nUpdated {worlds_file} with download metadata")


if __name__ == "__main__":
    main()
