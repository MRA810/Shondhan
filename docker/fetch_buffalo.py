"""Download InsightFace buffalo_l and keep only the 2 files Shondhan uses (face detector + ArcFace recognizer).
Runs while the Docker image is built, so the server never downloads anything at start-up.

The buffalo_l model files are licensed by InsightFace for NON-COMMERCIAL RESEARCH ONLY (see README, "Why buffalo_l").
Usage: python fetch_buffalo.py <target dir>      -> <target dir>/buffalo_l/det_10g.onnx, w600k_r50.onnx
"""
import io
import sys
import urllib.request
import zipfile
from pathlib import Path

# same sources as backend/cases/faces.py (official InsightFace releases)
URLS = [
    "https://github.com/deepinsight/insightface/releases/download/v0.7/buffalo_l.zip",
    "https://github.com/deepinsight/insightface/releases/download/model-zoo/buffalo_l.zip",
]
KEEP = ("det_10g.onnx", "w600k_r50.onnx")

target = Path(sys.argv[1] if len(sys.argv) > 1 else "face_models") / "buffalo_l"
target.mkdir(parents=True, exist_ok=True)
for url in URLS:
    try:
        print(f"downloading {url}", flush=True)
        with urllib.request.urlopen(url, timeout=120) as r:
            pack = zipfile.ZipFile(io.BytesIO(r.read()))
        names = {Path(n).name: n for n in pack.namelist()}
        for f in KEEP:
            (target / f).write_bytes(pack.read(names[f]))
            print(f"  kept {f} ({(target / f).stat().st_size // 1_000_000} MB)", flush=True)
        break
    except Exception as e:  # try the next source
        print(f"  failed: {e}", flush=True)
else:
    sys.exit("Could not download buffalo_l")
