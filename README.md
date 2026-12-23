# RetroScan — Automated Multi-Photo Flatbed Digitization & Restoration Engine

RetroScan is a full-stack local web application that turns a wireless flatbed scanner (HP Smart Tank 516 over eSCL/AirScan) into a high-speed batch photo archiver. Place multiple crooked prints or Polaroids on the scanner bed at 600 DPI, and RetroScan automatically segments, deskews, restores, and exports them as EXIF-tagged JPEGs—with an interactive HTML5 canvas in the middle for manual corner adjustments.

<!-- Add your demo GIF here once recorded:
![RetroScan Demo](docs/demo.gif)
-->

## Key Features
- **Driverless Wireless Scanning (Adapter Pattern):** Isolated behind `BaseScanner` (`backend/scanner/base.py`), with `SaneScanner` streaming lossless 600 DPI PNGs directly into RAM over Wi-Fi (`scanimage` via `subprocess`) while filtering out `v4l:` webcam devices.
- **Fast Multi-Photo Segmentation:** Runs Otsu thresholding, morphological closing, and `RETR_EXTERNAL` contour extraction on a `0.25x` downsampled proxy (**~300 ms** on 35.8 MP `7016×5100` scans), preserving white borders on Polaroids.
- **4-Point Homography & Zero-Copy Parallel Export:** Deterministically orders polygon vertices (`TL, TR, BR, BL`) and warps full-resolution crops via `cv2.warpPerspective` using a zero-copy `ThreadPoolExecutor` (avoiding 104 MB IPC pickling overhead).
- **Human-in-the-Loop React Canvas:** Renders a lightweight preview with draggable 4-point polygon handles in normalized `[0.0, 1.0]` coordinates, plus Add/Delete box controls.
- **Color Restoration & EXIF Tagging:** Optional LAB-space CLAHE contrast enhancement + 50% Gray-World white balance for faded prints, with album names and scan timestamps embedded via `piexif`.

## Architecture
```text
HP Smart Tank 516 (Wi-Fi / eSCL)
        │  600 DPI Lossless PNG (RAM)
        ▼
FastAPI Backend (backend/main.py)
  ├── SaneScanner (scanimage subprocess, filters v4l:)
  ├── OpenCV Segmenter (0.25x proxy -> normalized [0, 1] polygons)
  └── ThreadPool Export (4-pt Homography + LAB CLAHE + piexif)
        │  REST API (Preview JPEG + Normalized Polygons)
        ▼
React + Vite UI (frontend/src/App.jsx)
  └── Interactive HTML5 <canvas> (Draggable 4-point corner handles)
