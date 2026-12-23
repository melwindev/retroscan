import sys
from .base import BaseScanner, ScannerError
from .sane_scanner import SaneScanner
from .wia_scanner import WiaScanner


def get_scanner() -> BaseScanner:
    """Return the native scanner adapter for the current operating system."""
    if sys.platform == "win32":
        return WiaScanner()
    return SaneScanner()


__all__ = ["BaseScanner", "ScannerError", "SaneScanner", "WiaScanner", "get_scanner"]
