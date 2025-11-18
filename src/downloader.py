"""
VRChat Asset Downloader
Downloads all strings and images from worlds.json and saves them
under www/<domain>/path/to/file structure.
Also updates the worlds with download metadata (code, content_type).
"""

import requests
from pathlib import Path
from typing import Set, Dict, List
import time

from .utils import get_file_path_from_url
from .classes import World

# Configuration
OUTPUT_DIR = "www"
REQUEST_TIMEOUT = 3  # Reduced from 30 to avoid long hangs
REQUEST_DELAY = 0.5  # Delay between requests to be respectful
MAX_RETRIES = 3


class Downloader:
    """
    Downloader for VRChat asset URLs.
    """
    
    def __init__(self, output_dir: str = OUTPUT_DIR):
        """
        Initialize the downloader.
        
        Args:
            output_dir: Directory to save downloaded files
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        # Headers matching Unity WebRequest format
        self.headers = {
            'User-Agent': 'UnityPlayer/2022.3.22f1-DWR (UnityWebRequest/1.0, libcurl/8.5.0-DEV)',
            'Accept': '*/*',
            'Accept-Encoding': 'deflate, gzip',
            'X-Unity-Version': '2022.3.22f1-DWR'
        }
    
    def download_file(self, url: str, output_path: Path, is_string: bool = False, skip_existing: bool = False) -> Dict[str, any]:
        """
        Download a file from URL and save it to the specified path.
        
        Args:
            url: URL to download
            output_path: Path where to save the file
            is_string: Whether this is a string/text file
            skip_existing: If True, skip download if file already exists
        
        Returns dict with 'success' (bool), 'code' (int), 'content_type' (str), 'error' (str), 'requires_vrc_headers' (bool), 'size' (int)
        """
        result = {
            "success": False,
            "code": 0,
            "content_type": "",
            "error": None,
            "requires_vrc_headers": False,
            "size": None
        }
        
        # Create parent directories
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Skip if file already exists and skip_existing is True
        if skip_existing and output_path.exists():
            file_size = output_path.stat().st_size
            print(f"  [SKIP] Already exists: {output_path.relative_to(self.output_dir)} ({file_size:,} bytes)")
            result["success"] = True
            result["code"] = 200  # Assume success if file exists
            result["size"] = file_size
            # Try to guess content type from file extension
            if output_path.suffix.lower() in ['.json']:
                result["content_type"] = "application/json"
            elif output_path.suffix.lower() in ['.png', '.jpg', '.jpeg', '.gif', '.webp']:
                result["content_type"] = f"image/{output_path.suffix[1:].lower()}"
            else:
                result["content_type"] = "text/plain"
            return result
        
        # Try downloading without headers first
        first_attempt_failed = False
        first_error = None
        got_auth_error = False  # Track if we got 401/403 (suggests headers might be needed)
        
        for attempt in range(MAX_RETRIES):
            try:
                # Try without custom headers first
                response = requests.get(url, headers={}, timeout=REQUEST_TIMEOUT, stream=True)
                result["code"] = response.status_code
                result["content_type"] = response.headers.get('Content-Type', '').split(';')[0].strip()
                
                # Check for authentication/authorization errors (401, 403) - these suggest headers might help
                if result["code"] in (401, 403):
                    got_auth_error = True
                    first_attempt_failed = True
                    first_error = requests.exceptions.HTTPError(f"{result['code']} {response.reason}")
                    break
                
                response.raise_for_status()
                
                # Determine if we should save as text or binary
                content_type_lower = result["content_type"].lower()
                is_text = is_string or 'text' in content_type_lower or 'json' in content_type_lower or 'xml' in content_type_lower
                
                if is_text:
                    # Save as text (UTF-8)
                    content = response.text
                    output_path.write_text(content, encoding='utf-8')
                else:
                    # Save as binary
                    output_path.write_bytes(response.content)
                
                file_size = output_path.stat().st_size
                print(f"  [OK] Downloaded: {output_path.relative_to(self.output_dir)} ({file_size:,} bytes)")
                result["success"] = True
                result["requires_vrc_headers"] = False
                result["size"] = file_size
                return result
                
            except requests.exceptions.HTTPError as e:
                # Check if it's an auth error
                if hasattr(e.response, 'status_code') and e.response.status_code in (401, 403):
                    got_auth_error = True
                    first_attempt_failed = True
                    first_error = e
                    break
                first_attempt_failed = True
                first_error = e
                if attempt < MAX_RETRIES - 1:
                    time.sleep(REQUEST_DELAY * (attempt + 1))  # Exponential backoff
                else:
                    # All retries failed without headers, but only try headers if we got auth error
                    break
            except requests.exceptions.RequestException as e:
                first_attempt_failed = True
                first_error = e
                if attempt < MAX_RETRIES - 1:
                    time.sleep(REQUEST_DELAY * (attempt + 1))  # Exponential backoff
                else:
                    # All retries failed without headers, but only try headers if we got auth error
                    break
            except Exception as e:
                first_attempt_failed = True
                first_error = e
                if attempt < MAX_RETRIES - 1:
                    time.sleep(REQUEST_DELAY * (attempt + 1))
                else:
                    break
        
        # Only try with VRC headers if we got an auth error (401/403)
        # This prevents false positives from transient network issues
        if first_attempt_failed and got_auth_error:
            for attempt in range(MAX_RETRIES):
                try:
                    response = requests.get(url, headers=self.headers, timeout=REQUEST_TIMEOUT, stream=True)
                    result["code"] = response.status_code
                    result["content_type"] = response.headers.get('Content-Type', '').split(';')[0].strip()
                    
                    response.raise_for_status()
                    
                    # Determine if we should save as text or binary
                    content_type_lower = result["content_type"].lower()
                    is_text = is_string or 'text' in content_type_lower or 'json' in content_type_lower or 'xml' in content_type_lower
                    
                    if is_text:
                        # Save as text (UTF-8)
                        content = response.text
                        output_path.write_text(content, encoding='utf-8')
                    else:
                        # Save as binary
                        output_path.write_bytes(response.content)
                    
                    file_size = output_path.stat().st_size
                    print(f"  [OK] Downloaded (with VRC headers): {output_path.relative_to(self.output_dir)} ({file_size:,} bytes)")
                    result["success"] = True
                    # Only mark as requiring headers if we got an auth error without headers
                    result["requires_vrc_headers"] = got_auth_error
                    result["size"] = file_size
                    return result
                    
                except requests.exceptions.RequestException as e:
                    if attempt < MAX_RETRIES - 1:
                        print(f"  [RETRY {attempt + 1}/{MAX_RETRIES}] Error downloading {url} (with headers): {e}")
                        time.sleep(REQUEST_DELAY * (attempt + 1))  # Exponential backoff
                    else:
                        print(f"  [FAIL] Error downloading {url}: {first_error} (without headers), {e} (with headers)")
                        result["error"] = str(e)
                        return result
                except Exception as e:
                    print(f"  [FAIL] Unexpected error downloading {url}: {e}")
                    result["error"] = str(e)
                    return result
        
        # If we failed but didn't get an auth error, don't try headers - just return failure
        if first_attempt_failed and not got_auth_error:
            result["error"] = str(first_error) if first_error else "Download failed"
            return result
        
        return result
    
    def run(self, worlds: List[World], skip_strings: bool = False, skip_images: bool = False, skip_existing: bool = False) -> List[World]:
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
        # Convert to dict for easier lookup
        worlds_dict: Dict[str, World] = {world.id: world for world in worlds}
    
        # Collect all unique URLs
        string_urls: Set[str] = set()
        image_urls: Set[str] = set()
        
        print(f"\nCollecting URLs from {len(worlds)} world(s)...")
        for world in worlds:
            if not skip_strings:
                for url in world.get_all_string_urls():
                    if url:
                        string_urls.add(url)
            if not skip_images:
                for url in world.get_all_image_urls():
                    if url:
                        image_urls.add(url)
        
        total_urls = len(string_urls) + len(image_urls)
        print(f"Found {len(string_urls)} unique string URL(s) and {len(image_urls)} unique image URL(s)")
        print(f"Total: {total_urls} URL(s) to download\n")
        
        if total_urls == 0:
            print("No URLs to download.")
            return worlds
        
        # Download strings
        string_success = 0
        string_failed = 0
        if not skip_strings and string_urls:
            print("=" * 60)
            print("Downloading STRINGS...")
            print("=" * 60)
            
            for i, url in enumerate(sorted(string_urls), 1):
                print(f"[{i}/{len(string_urls)}] {url}")
                output_path = get_file_path_from_url(url, self.output_dir)
                result = self.download_file(url, output_path, is_string=True, skip_existing=skip_existing)
                
                # Update World instances with download metadata
                # Always update requires_vrc_headers flag (set to False if download succeeded without headers)
                requires_vrc_headers = result.get("requires_vrc_headers", False)
                size = result.get("size")
                for world in worlds:
                    world.update_string_metadata(url, result["code"], result["content_type"], requires_vrc_headers, size)
                
                if result["success"]:
                    string_success += 1
                else:
                    string_failed += 1
                
                # Be respectful with delays
                if i < len(string_urls):
                    time.sleep(REQUEST_DELAY)
        elif skip_strings:
            print("Skipping strings")
        
        # Download images
        image_success = 0
        image_failed = 0
        if not skip_images and image_urls:
            print("\n" + "=" * 60)
            print("Downloading IMAGES...")
            print("=" * 60)
            
            for i, url in enumerate(sorted(image_urls), 1):
                print(f"[{i}/{len(image_urls)}] {url}")
                output_path = get_file_path_from_url(url, self.output_dir)
                result = self.download_file(url, output_path, is_string=False, skip_existing=skip_existing)
                
                # Update World instances with download metadata
                # Always update requires_vrc_headers flag (set to False if download succeeded without headers)
                requires_vrc_headers = result.get("requires_vrc_headers", False)
                size = result.get("size")
                for world in worlds:
                    world.update_image_metadata(url, result["code"], result["content_type"], requires_vrc_headers, size)
                
                if result["success"]:
                    image_success += 1
                else:
                    image_failed += 1
                
                # Be respectful with delays
                if i < len(image_urls):
                    time.sleep(REQUEST_DELAY)
        elif skip_images:
            print("Skipping images")
        
        # Summary
        print("\n" + "=" * 60)
        print("DOWNLOAD SUMMARY")
        print("=" * 60)
        if not skip_strings:
            print(f"Strings: {string_success} succeeded, {string_failed} failed")
        else:
            print(f"Strings: skipped")
        if not skip_images:
            print(f"Images:  {image_success} succeeded, {image_failed} failed")
        else:
            print(f"Images:  skipped")
        print(f"Total:   {string_success + image_success} succeeded, {string_failed + image_failed} failed")
        print(f"\nFiles saved to: {self.output_dir.absolute()}")
        
        return worlds


def main():
    """Main function for standalone execution."""
    import argparse
    import json
    from pathlib import Path
    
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
    parser.add_argument(
        '--skip-strings',
        action='store_true',
        help='Skip downloading string URLs'
    )
    parser.add_argument(
        '--skip-images',
        action='store_true',
        help='Skip downloading image URLs'
    )
    parser.add_argument(
        '--skip-existing',
        action='store_true',
        help='Skip downloading files that already exist'
    )
    args = parser.parse_args()
    
    # Load JSON file
    input_file = Path("worlds.json")
    if not input_file.exists():
        print(f"Error: {input_file} not found")
        return
    
    print(f"Loading {input_file}...")
    try:
        with open(input_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except Exception as e:
        print(f"Error loading {input_file}: {e}")
        return
    
    # Convert to World instances
    if not isinstance(data, list):
        print(f"Error: Expected list, got {type(data).__name__}")
        return
    
    worlds = [World.from_dict(world_data) for world_data in data]
    
    # Run downloader
    downloader = Downloader()
    updated_worlds = downloader.run(
        worlds,
        skip_strings=args.skip_strings,
        skip_images=args.skip_images,
        skip_existing=args.skip_existing
    )
    
    # Save updated JSON file
    result_data = [world.to_dict() for world in updated_worlds]
    result_data.sort(key=lambda x: x.get("id", ""))
    with open(input_file, 'w', encoding='utf-8') as f:
        json.dump(result_data, f, indent=4, ensure_ascii=False)
    print(f"\nUpdated {input_file} with download metadata")


if __name__ == "__main__":
    main()
