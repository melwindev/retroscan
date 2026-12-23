import base64
import io
import zipfile
import uuid
from pathlib import Path

import cv2
import numpy as np
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel

from backend.cv.segmenter import detect_photos
from backend.pipeline import export_crops_parallel
from backend.scanner import ScannerError, get_scanner

app = FastAPI(title="RetroScan API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory cache of full-resolution 600 DPI scans keyed by scan_id
SCAN_CACHE: dict[str, np.ndarray] = {}


class ExportRequest(BaseModel):
    scan_id: str
    polygons: list[list[list[float]]]
    album_name: str = "album_01"
    restore: bool = False


def _make_preview_base64(image: np.ndarray, max_dim: int = 1200) -> str:
    h, w = image.shape[:2]
    scale = min(1.0, max_dim / max(h, w))
    preview = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".jpg", preview, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
    if not ok:
        raise RuntimeError("Failed to encode preview JPEG.")
    return base64.b64encode(buf.tobytes()).decode("ascii")


def _register_scan(image: np.ndarray) -> dict:
    # Keep only the 3 most recent full-res scans in RAM (~300 MB cap)
    if len(SCAN_CACHE) >= 3:
        oldest_key = next(iter(SCAN_CACHE))
        del SCAN_CACHE[oldest_key]

    scan_id = uuid.uuid4().hex[:8]
    SCAN_CACHE[scan_id] = image
    polygons = detect_photos(image)
    h, w = image.shape[:2]

    return {
        "scan_id": scan_id,
        "width": w,
        "height": h,
        "polygons": polygons,
        "preview": f"data:image/jpeg;base64,{_make_preview_base64(image)}",
    }


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.post("/api/scan")
def trigger_scan(dpi: int = 600):
    try:
        scanner = get_scanner()
        image = scanner.scan_page(dpi=dpi)
    except ScannerError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return _register_scan(image)


@app.post("/api/upload")
async def upload_scan(file: UploadFile = File(...)):
    raw = await file.read()
    arr = np.frombuffer(raw, dtype=np.uint8)
    image = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if image is None:
        raise HTTPException(status_code=400, detail="Invalid image file.")
    return _register_scan(image)


@app.post("/api/export")
def export_photos(req: ExportRequest):
    image = SCAN_CACHE.get(req.scan_id)
    if image is None:
        raise HTTPException(status_code=404, detail="Scan expired or not found.")

    safe_album = "".join(c for c in req.album_name if c.isalnum() or c in ("-", "_")) or "album"
    out_dir = Path("data/exported") / safe_album
    files = export_crops_parallel(image, req.polygons, out_dir, prefix=safe_album, restore=req.restore)
    total = len(list(out_dir.glob("*.jpg")))
    return {"added": len(files), "total_in_album": total}


@app.get("/api/album/{album_name}/zip")
def download_album_zip(album_name: str):
    safe_album = "".join(c for c in album_name if c.isalnum() or c in ("-", "_")) or "album"
    out_dir = Path("data/exported") / safe_album
    jpgs = sorted(out_dir.glob("*.jpg"))
    if not jpgs:
        raise HTTPException(status_code=404, detail="No photos saved in this album yet.")

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for file_path in jpgs:
            zf.write(file_path, arcname=file_path.name)
    return Response(
        content=buf.getvalue(),
        media_type="application/zip",
        headers={"Content-Disposition": f"attachment; filename=\"{safe_album}.zip\""},
    )


# Serve built React frontend if present (for single-container Docker / HF Spaces deployment)
_frontend_dist = Path("frontend/dist")
if _frontend_dist.exists():
    app.mount("/", StaticFiles(directory=str(_frontend_dist), html=True), name="frontend")
