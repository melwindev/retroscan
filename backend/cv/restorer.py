from datetime import datetime
import cv2
import numpy as np
import piexif


def restore_faded_photo(image: np.ndarray) -> np.ndarray:
    """
    Enhance faded physical prints using LAB-space CLAHE + mild Gray-World white balance.
    """
    # 1. Mild Gray-World white balance to reduce yellow/warm aging cast
    result = image.astype(np.float32)
    avg_b, avg_g, avg_r = result[:, :, 0].mean(), result[:, :, 1].mean(), result[:, :, 2].mean()
    avg_gray = (avg_b + avg_g + avg_r) / 3.0
    if avg_b > 0 and avg_g > 0 and avg_r > 0:
        # Blend 50% toward neutral gray so warm sunset/indoor photos stay natural
        result[:, :, 0] *= 0.5 + 0.5 * (avg_gray / avg_b)
        result[:, :, 1] *= 0.5 + 0.5 * (avg_gray / avg_g)
        result[:, :, 2] *= 0.5 + 0.5 * (avg_gray / avg_r)
    balanced = np.clip(result, 0, 255).astype(np.uint8)

    # 2. CLAHE on the L (lightness) channel in LAB space
    lab = cv2.cvtColor(balanced, cv2.COLOR_BGR2LAB)
    l_ch, a_ch, b_ch = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    l_enhanced = clahe.apply(l_ch)
    merged = cv2.merge((l_enhanced, a_ch, b_ch))
    return cv2.cvtColor(merged, cv2.COLOR_LAB2BGR)


def inject_exif(jpeg_path: str, album_name: str) -> None:
    """Embed album name, scanner model, and scan timestamp into JPEG EXIF headers."""
    now_str = datetime.now().strftime("%Y:%m:%d %H:%M:%S").encode("ascii")
    exif_dict = {
        "0th": {
            piexif.ImageIFD.Make: b"HP",
            piexif.ImageIFD.Model: b"HP Smart Tank 516 (RetroScan)",
            piexif.ImageIFD.Software: b"RetroScan Archival Engine",
            piexif.ImageIFD.ImageDescription: f"Album: {album_name}".encode("utf-8"),
            piexif.ImageIFD.DateTime: now_str,
        },
        "Exif": {
            piexif.ExifIFD.DateTimeOriginal: now_str,
        },
    }
    exif_bytes = piexif.dump(exif_dict)
    piexif.insert(exif_bytes, jpeg_path)
