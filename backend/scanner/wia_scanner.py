import cv2
import numpy as np
from .base import BaseScanner, ScannerError

WIA_FORMAT_PNG = "{B96B3CAF-0728-11D3-9D7B-0000F81EF32E}"
WIA_INTENT_COLOR = 1


class WiaScanner(BaseScanner):
    """Windows WIA (Windows Image Acquisition) scanner adapter."""

    def __init__(self, device_name: str | None = None):
        self.device_name = device_name

    def _get_manager(self):
        try:
            import win32com.client
        except ImportError as exc:
            raise ScannerError("pywin32 is not installed. Run: pip install pywin32") from exc
        return win32com.client.Dispatch("WIA.DeviceManager")

    def list_devices(self) -> list[str]:
        import pythoncom

        pythoncom.CoInitialize()
        try:
            manager = self._get_manager()
            devices = []
            for info in manager.DeviceInfos:
                # Type 1 == ScannerDeviceType
                if info.Type == 1:
                    devices.append(str(info.Properties("Name").Value))
            return devices
        except Exception as exc:
            raise ScannerError(f"Failed to enumerate WIA scanners: {exc}") from exc
        finally:
            pythoncom.CoUninitialize()

    def scan_page(self, dpi: int = 600) -> np.ndarray:
        import pythoncom

        pythoncom.CoInitialize()
        try:
            manager = self._get_manager()
            target_info = None
            for info in manager.DeviceInfos:
                if info.Type != 1:
                    continue
                name = str(info.Properties("Name").Value)
                if self.device_name is None or self.device_name.lower() in name.lower():
                    target_info = info
                    break

            if target_info is None:
                raise ScannerError(
                    "No WIA flatbed scanner found. Add your HP Smart Tank 516 in Windows Settings > Printers & scanners."
                )

            device = target_info.Connect()
            item = device.Items[1]

            # Configure resolution (DPI) and Color mode
            for prop in item.Properties:
                if prop.PropertyID in (6147, 6148):  # Horizontal & Vertical Resolution
                    prop.Value = dpi
                elif prop.PropertyID == 6146:        # Current Intent (Color)
                    prop.Value = WIA_INTENT_COLOR

            image_file = item.Transfer(WIA_FORMAT_PNG)
            raw_bytes = bytes(image_file.FileData.BinaryData)
            img_buffer = np.frombuffer(raw_bytes, dtype=np.uint8)
            img = cv2.imdecode(img_buffer, cv2.IMREAD_COLOR)
            if img is None:
                raise ScannerError("Failed to decode PNG bytes from WIA scanner.")
            return img
        except ScannerError:
            raise
        except Exception as exc:
            raise ScannerError(f"WIA scan failed: {exc}") from exc
        finally:
            pythoncom.CoUninitialize()
