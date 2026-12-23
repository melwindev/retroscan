from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import cv2
import numpy as np
from backend.cv.segmenter import warp_photo
from backend.cv.restorer import restore_faded_photo, inject_exif


def _process_single_crop(args: tuple[np.ndarray, list[list[float]], str, int, bool, str]) -> str:
    image, polygon, out_path, jpeg_quality, restore, album_name = args
    cropped = warp_photo(image, polygon)
    if restore:
        cropped = restore_faded_photo(cropped)
    cv2.imwrite(out_path, cropped, [int(cv2.IMWRITE_JPEG_QUALITY), jpeg_quality])
    inject_exif(out_path, album_name)
    return out_path


def export_crops_parallel(
    image: np.ndarray,
    polygons: list[list[list[float]]],
    output_dir: str | Path,
    prefix: str = "photo",
    jpeg_quality: int = 95,
    restore: bool = False,
    max_workers: int | None = None,
) -> list[str]:
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    start_idx = len(list(out_dir.glob(f"{prefix}_*.jpg"))) + 1
    tasks = [
        (image, poly, str(out_dir / f"{prefix}_{idx:03d}.jpg"), jpeg_quality, restore, prefix)
        for idx, poly in enumerate(polygons, start=start_idx)
    ]
    if len(tasks) <= 1:
        return [_process_single_crop(t) for t in tasks]

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        return list(executor.map(_process_single_crop, tasks))
