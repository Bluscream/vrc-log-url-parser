# VRChat Log Parser

A Python tool for parsing VRChat log files, downloading assets, and serving them via a customizable web server.

## Features

- Parse VRChat log files to extract world IDs, names, string URLs, and image URLs
- Download assets with automatic retry and VRChat header support
- Web server with domain-specific content processing rules
- Customizable user list injection
- HTTPS support with self-signed certificates

## Installation

### From Source

```bash
# Clone or download the repository
cd vrc-log-string-url-parser

# Install in development mode
pip install -e .

# Or install normally
pip install .
```

### Requirements

- Python 3.10 or higher
- See `requirements.txt` for dependencies

## Usage

### As Installed Package

After installation, use the `vrc-log-parser` command:

```bash
# Parse logs and download assets
vrc-log-parser

# Only parse logs
vrc-log-parser --parse

# Only download assets
vrc-log-parser --download

# Start web server
vrc-log-parser --server

# With custom options
vrc-log-parser --server --custom-names "User1,User2" --custom-ids "usr_123,usr_456"
```

### Manual Invocation

You can still run it manually without installation:

```bash
# Using main.py
python main.py --parse --download

# Using module syntax
python -m src --parse --download
```

## Command Line Options

### Parsing & Downloading

- `--parse` - Parse log files
- `--download` - Download assets
- `--skip-strings` - Skip string URLs
- `--skip-images` - Skip image URLs
- `--skip-existing` - Skip files that already exist

### Server Options

- `--server` - Start web server
- `--port PORT` - HTTP port (default: 80)
- `--https-port PORT` - HTTPS port (default: 443)
- `--ssl-cert PATH` - SSL certificate file
- `--ssl-key PATH` - SSL private key file
- `--base-dir DIR` - Base directory for server (default: www)
- `--worlds-file PATH` - Path to worlds.json (default: worlds.json)

### Content Modification

- `--respond-with CODE` - Respond with HTTP status code
- `--black-pixel` - Return black pixel for all image requests
- `--custom-image PATH` - Custom image for image requests
- `--custom-names "Name1,Name2"` - Names to inject into user lists
- `--custom-ids "usr_123,usr_456"` - User IDs to inject into user lists
- `--replace-mode MODE` - How to handle lists: empty/prepend/append/inject

## Configuration

Configuration can be customized via environment variables or by modifying `src/config.py`:

- `VRC_LOG_DIR` - Log directory path
- `VRC_OUTPUT_DIR` - Output directory for downloads
- `VRC_WORLDS_FILE` - Path to worlds.json
- `VRC_HTTP_PORT` - HTTP server port
- `VRC_HTTPS_PORT` - HTTPS server port
- `VRC_BASE_DIR` - Base directory for web server

## Project Structure

```
.
├── src/
│   ├── cli.py              # CLI entry point
│   ├── config.py           # Configuration
│   ├── log_parser.py        # Log file parser
│   ├── downloader.py       # Asset downloader
│   ├── storage.py           # Data persistence
│   ├── exceptions.py        # Custom exceptions
│   ├── classes/             # Data classes
│   ├── server/              # Web server components
│   ├── utils/               # Utility functions
│   └── web/rules/           # Domain-specific rules
├── main.py                  # Manual entry point
├── pyproject.toml           # Package configuration
└── requirements.txt         # Dependencies
```

## License

MIT
