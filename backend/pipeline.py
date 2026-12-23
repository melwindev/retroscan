from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import cv2
import numpy as np
from backend.cv.segmenter import warp_photo


def _process_single_crop(args: tuple[np.ndarray, list[list[float]], str, int]) -> str:
    image, polygon, out_path, jpeg_quality = args
    cropped = warp_photo(image, polygon)
    cv2.imwrite(out_path, cropped, [int(cv2.IMWRITE_JPEG_QUALITY), jpeg_quality])
    return out_path


def export_crops_sequential(
    image: np.ndarray,
    polygons: list[list[list[float]]],
    output_dir: str | Path,
    prefix: str = "photo",
    jpeg_quality: int = 95,
) -> list[str]:
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    saved = []
    for idx, poly in enumerate(polygons, start=1):
        out_path = str(out_dir / f"{prefix}_{idx:03d}.jpg")
        saved.append(_process_single_crop((image, poly, out_path, jpeg_quality)))
    return saved


def export_crops_parallel(
    image: np.ndarray,
    polygons: list[list[list[float]]],
    output_dir: str | Path,
    prefix: str = "photo",
    jpeg_quality: int = 95,
    max_workers: int | None = None,
) -> list[str]:
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    tasks = [
        (image, poly, str(out_dir / f"{prefix}_{idx:03d}.jpg"), jpeg_quality)
        for idx, poly in enumerate(polygons, start=1)
    ]
    if len(tasks) <= 1:
        return [_process_single_crop(t) for t in tasks]

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        return list(executor.map(_process_single_crop, tasks))
