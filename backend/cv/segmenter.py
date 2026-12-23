import cv2
import numpy as np


def order_points(pts: np.ndarray) -> np.ndarray:
    """Order 4 (x, y) points deterministically: top-left, top-right, bottom-right, bottom-left."""
    rect = np.zeros((4, 2), dtype=np.float32)
    s = pts.sum(axis=1)
    diff = np.diff(pts, axis=1).ravel()

    rect[0] = pts[np.argmin(s)]      # top-left
    rect[2] = pts[np.argmax(s)]      # bottom-right
    rect[1] = pts[np.argmin(diff)]   # top-right
    rect[3] = pts[np.argmax(diff)]   # bottom-left
    return rect


def detect_photos(
    image: np.ndarray,
    scale: float = 0.25,
    min_area_ratio: float = 0.025,
    max_area_ratio: float = 0.92,
) -> list[list[list[float]]]:
    """
    Detect multiple photographs on a flatbed scan.

    Returns:
        List of 4-point polygons in normalized [0.0, 1.0] coordinates:
        [[[x1, y1], [x2, y2], [x3, y3], [x4, y4]], ...]
    """
    orig_h, orig_w = image.shape[:2]
    small = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    sh, sw = small.shape[:2]
    total_area = sh * sw

    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)

    # Combine Otsu thresholding with Canny edges + morphological closing for dark/white borders
    _, thresh = cv2.threshold(blurred, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    # If background is bright (white lid), invert so photos are white foreground
    border_pixels = np.concatenate([thresh[0, :], thresh[-1, :], thresh[:, 0], thresh[:, -1]])
    if np.mean(border_pixels) > 127:
        thresh = cv2.bitwise_not(thresh)

    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11))
    closed = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel, iterations=2)

    contours, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    polygons: list[list[list[float]]] = []
    for cnt in contours:
        area = cv2.contourArea(cnt)
        if area < total_area * min_area_ratio or area > total_area * max_area_ratio:
            continue

        peri = cv2.arcLength(cnt, True)
        approx = cv2.approxPolyDP(cnt, 0.02 * peri, True)

        if len(approx) == 4:
            pts = approx.reshape(4, 2).astype(np.float32)
        else:
            # Fallback for slightly curled prints or rounded Polaroid corners
            rect = cv2.minAreaRect(cnt)
            pts = cv2.boxPoints(rect).astype(np.float32)

        ordered = order_points(pts)
        # Normalize to [0.0, 1.0] relative to proxy dimensions
        normalized = [
            [float(np.clip(x / sw, 0.0, 1.0)), float(np.clip(y / sh, 0.0, 1.0))]
            for x, y in ordered
        ]
        polygons.append(normalized)

    # Sort top-to-bottom, then left-to-right for predictable export ordering
    polygons.sort(key=lambda poly: (round(poly[0][1], 1), poly[0][0]))
    return polygons


def warp_photo(image: np.ndarray, norm_polygon: list[list[float]]) -> np.ndarray:
    """Apply a 4-point homography transform on the full-resolution scan."""
    h, w = image.shape[:2]
    src = np.array([[x * w, y * h] for x, y in norm_polygon], dtype=np.float32)
    src = order_points(src)
    tl, tr, br, bl = src

    width_top = np.linalg.norm(tr - tl)
    width_bot = np.linalg.norm(br - bl)
    max_w = max(1, int(round(max(width_top, width_bot))))

    height_right = np.linalg.norm(tr - br)
    height_left = np.linalg.norm(tl - bl)
    max_h = max(1, int(round(max(height_right, height_left))))

    dst = np.array(
        [[0, 0], [max_w - 1, 0], [max_w - 1, max_h - 1], [0, max_h - 1]],
        dtype=np.float32,
    )
    matrix = cv2.getPerspectiveTransform(src, dst)
    return cv2.warpPerspective(image, matrix, (max_w, max_h), flags=cv2.INTER_CUBIC)
