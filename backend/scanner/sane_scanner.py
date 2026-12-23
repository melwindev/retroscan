import subprocess
import cv2
import numpy as np
from .base import BaseScanner, ScannerError


class SaneScanner(BaseScanner):
    """Linux SANE / AirScan (eSCL) Wi-Fi scanner adapter."""

    def __init__(self, device_uri: str | None = None):
        if device_uri:
            self.device_uri = device_uri
        else:
            devices = self.list_devices()
            if not devices:
                raise ScannerError(
                    "No flatbed scanners found. Ensure your HP Smart Tank 516 is on and avahi-daemon is running."
                )
            self.device_uri = devices[0]

    def list_devices(self) -> list[str]:
        try:
            result = subprocess.run(
                ["scanimage", "-f", "%d%n"],
                capture_output=True,
                text=True,
                check=True,
                timeout=15,
            )
        except (subprocess.CalledProcessError, FileNotFoundError, subprocess.TimeoutExpired) as exc:
            raise ScannerError(f"Failed to enumerate SANE devices: {exc}") from exc

        devices = []
        for line in result.stdout.splitlines():
            uri = line.strip()
            # Filter out Video4Linux webcams (e.g., v4l:/dev/video1)
            if uri and not uri.startswith("v4l:"):
                devices.append(uri)
        return devices

    def scan_page(self, dpi: int = 600) -> np.ndarray:
        cmd = [
            "scanimage",
            "-d",
            self.device_uri,
            "--resolution",
            str(dpi),
            "--mode",
            "Color",
            "--format=png",
        ]
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                check=True,
                timeout=120,
            )
        except subprocess.CalledProcessError as exc:
            err_msg = exc.stderr.decode("utf-8", errors="ignore").strip()
            raise ScannerError(f"scanimage failed: {err_msg}") from exc
        except subprocess.TimeoutExpired as exc:
            raise ScannerError("Scanner timed out over Wi-Fi.") from exc

        if not result.stdout:
            raise ScannerError("Scanner returned empty image data.")

        img_buffer = np.frombuffer(result.stdout, dtype=np.uint8)
        img = cv2.imdecode(img_buffer, cv2.IMREAD_COLOR)
        if img is None:
            raise ScannerError("Failed to decode PNG bytes from scanner.")

        return img
