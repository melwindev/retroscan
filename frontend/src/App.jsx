import { useEffect, useRef, useState } from "react";
import "./App.css";

const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";

export default function App() {
  const [scanId, setScanId] = useState(null);
  const [previewUrl, setPreviewUrl] = useState(null);
  const [polygons, setPolygons] = useState([]);
  const [selectedPoly, setSelectedPoly] = useState(null);
  const [dragging, setDragging] = useState(null); // { polyIdx, ptIdx }
  const [albumName, setAlbumName] = useState("album_01");
  const [restore, setRestore] = useState(true);
  const [albumCount, setAlbumCount] = useState(0);
  const [status, setStatus] = useState("Ready. Trigger HP 516 scan or upload a test scan.");
  const [busy, setBusy] = useState(false);

  const canvasRef = useRef(null);
  const imgRef = useRef(null);

  // Redraw canvas whenever image, polygons, or selection changes
  const draw = () => {
    const canvas = canvasRef.current;
    const img = imgRef.current;
    if (!canvas || !img) return;

    const ctx = canvas.getContext("2d");
    const w = canvas.width;
    const h = canvas.height;
    ctx.clearRect(0, 0, w, h);
    ctx.drawImage(img, 0, 0, w, h);

    polygons.forEach((poly, pIdx) => {
      const isSelected = pIdx === selectedPoly;
      ctx.beginPath();
      poly.forEach(([nx, ny], i) => {
        const x = nx * w;
        const y = ny * h;
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      });
      ctx.closePath();

      ctx.fillStyle = isSelected ? "rgba(56, 189, 248, 0.18)" : "rgba(34, 197, 94, 0.14)";
      ctx.fill();
      ctx.lineWidth = isSelected ? 3 : 2;
      ctx.strokeStyle = isSelected ? "#38bdf8" : "#22c55e";
      ctx.stroke();

      // Draw photo index badge
      const [bx, by] = poly[0];
      ctx.fillStyle = isSelected ? "#38bdf8" : "#22c55e";
      ctx.fillRect(bx * w, by * h - 22, 28, 22);
      ctx.fillStyle = "#09090b";
      ctx.font = "bold 13px monospace";
      ctx.fillText(`#${pIdx + 1}`, bx * w + 5, by * h - 6);

      // Draw draggable corner handles
      poly.forEach(([nx, ny]) => {
        ctx.beginPath();
        ctx.arc(nx * w, ny * h, 7, 0, Math.PI * 2);
        ctx.fillStyle = isSelected ? "#38bdf8" : "#22c55e";
        ctx.fill();
        ctx.lineWidth = 2;
        ctx.strokeStyle = "#09090b";
        ctx.stroke();
      });
    });
  };

  useEffect(() => {
    draw();
  }, [polygons, selectedPoly, previewUrl]);

  const loadScanResult = (data) => {
    setScanId(data.scan_id);
    setPolygons(data.polygons);
    setSelectedPoly(data.polygons.length > 0 ? 0 : null);
    setPreviewUrl(data.preview);

    const img = new Image();
    img.onload = () => {
      imgRef.current = img;
      const canvas = canvasRef.current;
      if (canvas) {
        const maxH = 720;
        const scale = Math.min(1, maxH / img.height);
        canvas.width = Math.round(img.width * scale);
        canvas.height = Math.round(img.height * scale);
        draw();
      }
    };
    img.src = data.preview;
    setStatus(`Loaded scan ${data.scan_id} (${data.width}x${data.height}) — detected ${data.polygons.length} photos.`);
  };

  const handleScan = async () => {
    setBusy(true);
    setStatus("Scanning at 600 DPI from HP Smart Tank 516 over Wi-Fi...");
    try {
      const res = await fetch(`${API_BASE}/api/scan?dpi=600`, { method: "POST" });
      if (!res.ok) throw new Error((await res.json()).detail || "Scan failed");
      loadScanResult(await res.json());
    } catch (err) {
      setStatus(`Error: ${err.message}`);
    } finally {
      setBusy(false);
    }
  };

  const handleUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setBusy(true);
    setStatus(`Uploading ${file.name} and running OpenCV segmentation...`);
    try {
      const form = new FormData();
      form.append("file", file);
      const res = await fetch(`${API_BASE}/api/upload`, { method: "POST", body: form });
      if (!res.ok) throw new Error((await res.json()).detail || "Upload failed");
      loadScanResult(await res.json());
    } catch (err) {
      setStatus(`Error: ${err.message}`);
    } finally {
      setBusy(false);
      e.target.value = "";
    }
  };

  const handleExport = async () => {
    if (!scanId || polygons.length === 0) return;
    setBusy(true);
    setStatus(`Exporting ${polygons.length} high-res crops...`);
    try {
      const res = await fetch(`${API_BASE}/api/export`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ scan_id: scanId, polygons, album_name: albumName, restore }),
      });
      if (!res.ok) throw new Error((await res.json()).detail || "Export failed");
      const data = await res.json();
      setAlbumCount(data.total_in_album);
      setStatus(`Saved +${data.added} photos! Album "${albumName}" now has ${data.total_in_album} photos. Swap photos & scan next page, or click Download ZIP.`);
    } catch (err) {
      setStatus(`Error: ${err.message}`);
    } finally {
      setBusy(false);
    }
  };

  const getNormCoords = (e) => {
    const rect = canvasRef.current.getBoundingClientRect();
    const nx = Math.min(1, Math.max(0, (e.clientX - rect.left) / rect.width));
    const ny = Math.min(1, Math.max(0, (e.clientY - rect.top) / rect.height));
    return [nx, ny];
  };

  const handleMouseDown = (e) => {
    if (!canvasRef.current) return;
    const rect = canvasRef.current.getBoundingClientRect();
    const mx = e.clientX - rect.left;
    const my = e.clientY - rect.top;

    // Hit-test corner handles (14px radius)
    for (let pIdx = 0; pIdx < polygons.length; pIdx++) {
      for (let ptIdx = 0; ptIdx < polygons[pIdx].length; ptIdx++) {
        const [nx, ny] = polygons[pIdx][ptIdx];
        const dist = Math.hypot(nx * rect.width - mx, ny * rect.height - my);
        if (dist <= 14) {
          setSelectedPoly(pIdx);
          setDragging({ polyIdx: pIdx, ptIdx });
          return;
        }
      }
    }
  };

  const handleMouseMove = (e) => {
    if (!dragging) return;
    const [nx, ny] = getNormCoords(e);
    setPolygons((prev) =>
      prev.map((poly, pIdx) =>
        pIdx === dragging.polyIdx
          ? poly.map((pt, ptIdx) => (ptIdx === dragging.ptIdx ? [nx, ny] : pt))
          : poly
      )
    );
  };

  const handleMouseUp = () => setDragging(null);

  const addBox = () => {
    const newBox = [
      [0.25, 0.25],
      [0.65, 0.25],
      [0.65, 0.65],
      [0.25, 0.65],
    ];
    setPolygons((prev) => [...prev, newBox]);
    setSelectedPoly(polygons.length);
  };

  const deleteSelected = () => {
    if (selectedPoly === null) return;
    setPolygons((prev) => prev.filter((_, i) => i !== selectedPoly));
    setSelectedPoly(null);
  };

  return (
    <div className="app">
      <header className="toolbar">
        <div className="brand">RetroScan</div>
        <div className="controls">
          <button className="btn primary" onClick={handleScan} disabled={busy}>
            Scan HP 516 (600 DPI)
          </button>
          <label className="btn">
            Upload Scan
            <input type="file" accept="image/*" onChange={handleUpload} hidden disabled={busy} />
          </label>
          <button className="btn" onClick={addBox} disabled={!previewUrl || busy}>
            + Add Box
          </button>
          <button className="btn danger" onClick={deleteSelected} disabled={selectedPoly === null || busy}>
            Delete Box
          </button>
          <input
            className="album-input"
            value={albumName}
            onChange={(e) => setAlbumName(e.target.value)}
            placeholder="Album folder"
          />
          <label className="btn" style={{ display: "flex", alignItems: "center", gap: "6px" }}><input type="checkbox" checked={restore} onChange={(e) => setRestore(e.target.checked)} /> Restore Colors</label>
          <button className="btn success" onClick={handleExport} disabled={!scanId || polygons.length === 0 || busy}>
            Save Page (+{polygons.length})
          </button>
          <a
            className="btn primary"
            href={`${API_BASE}/api/album/${encodeURIComponent(albumName || "album")}/zip`}
            style={{ textDecoration: "none", pointerEvents: albumCount === 0 ? "none" : "auto", opacity: albumCount === 0 ? 0.45 : 1 }}
          >
            Download ZIP ({albumCount})
          </a>
        </div>
      </header>

      <div className="status-bar">{status}</div>

      <main className="stage">
        {previewUrl ? (
          <canvas
            ref={canvasRef}
            className="scan-canvas"
            onMouseDown={handleMouseDown}
            onMouseMove={handleMouseMove}
            onMouseUp={handleMouseUp}
            onMouseLeave={handleMouseUp}
          />
        ) : (
          <div className="empty-state">
            Click <strong>Scan HP 516 (600 DPI)</strong> or <strong>Upload Scan</strong> (try{" "}
            <code>data/raw_scans/sample_01.png</code>) to begin.
          </div>
        )}
      </main>
    </div>
  );
}
