#!/usr/bin/env python3
"""
Main entry point for VRChat log parser and asset downloader.
This file allows manual invocation: python main.py
For installed packages, use: vrc-log-parser
"""

import sys
from src.cli import main

if __name__ == "__main__":
    sys.exit(main())
