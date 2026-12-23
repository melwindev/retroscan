from abc import ABC, abstractmethod
import numpy as np


class ScannerError(RuntimeError):
    """Raised when scanner discovery or image capture fails."""


class BaseScanner(ABC):
    """Abstract interface for platform-specific scanner adapters."""

    @abstractmethod
    def list_devices(self) -> list[str]:
        """Return a list of available flatbed scanner URIs."""

    @abstractmethod
    def scan_page(self, dpi: int = 600) -> np.ndarray:
        """
        Capture a full flatbed page at the requested DPI.

        Returns:
            np.ndarray: BGR uint8 image array of shape (H, W, 3).
        """
