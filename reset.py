#!/usr/bin/env python3
"""
reset_config.py
- Deletes the resources/config/config.ini file if it exists
- Safe to run multiple times
"""

from pathlib import Path
import time

CONFIG_PATH = Path("resources") / "config" / "config.ini"

def main():
    if CONFIG_PATH.exists():
        CONFIG_PATH.unlink()
        print(f"Deleted config file: {CONFIG_PATH}, Scheduling tool is now Reset")
    else:
        print(f"No config file found at {CONFIG_PATH}. Nothing to delete or Reset.")

if __name__ == "__main__":
    main()

time.sleep(3)
