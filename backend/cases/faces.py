"""
Face matching (image AI).

Two engines, chosen with FACE_MODEL in .env (see README, "Photo matching"):

  buffalo_l (default)  InsightFace buffalo_l: SCRFD-10G finds the face, ArcFace R50 (WebFace600K) turns it
                       into 512 numbers. Much stronger on side views, poor light and low-quality photos.
                       LICENCE: the model files are for NON-COMMERCIAL RESEARCH only. Used here for the
                       hackathon demo; a commercial licence from InsightFace is needed before any commercial use.
  sface                OpenCV Zoo YuNet + SFace (128 numbers). Apache-2.0, ~40 MB. The safe fallback.

Both run on a normal CPU (buffalo_l through onnxruntime, sface through OpenCV). Only the two buffalo_l files we need
(detector + recognizer) are kept; the age / gender / 3D-landmark models in the pack are not used.

    python manage.py download_face_models      (once; start_server.sh does it for you)
    python manage.py face_check a.jpg b.jpg    (prints the similarity of two photos)
    python manage.py process_faces             (after changing FACE_MODEL: redo every photo)

Flow:
  1. a photo is uploaded -> in the background its face is found and stored as `face_vector`
  2. matching compares every family photo with every police / hospital photo, keeps the best pair,
     and turns the cosine similarity into a 0-1 probability (calibrate)
  3. matching.score() blends it with the typed-in details: the fewer details both sides gave,
     the more the face decides (see matching.blend)
Numbers from one engine cannot be compared with the other's: photos done by the other engine are ignored
until `process_faces` redoes them.
"""
import io
import logging
import math
import threading
import urllib.request
import zipfile
from pathlib import Path

from django.conf import settings

log = logging.getLogger("shondhan.faces")

ENGINES = {
    "buffalo_l": {
        "label": "InsightFace buffalo_l (SCRFD-10G + ArcFace R50)",
        "size": 512,
        # ArcFace (WebFace600K) cosine: different people sit around 0-0.2, the same person usually above 0.35.
        "same": 0.30, "steep": 0.05,
        "files": {"detector": "buffalo_l/det_10g.onnx", "recognizer": "buffalo_l/w600k_r50.onnx"},
        "zip": ["https://github.com/deepinsight/insightface/releases/download/model-zoo/buffalo_l.zip",
                "https://github.com/deepinsight/insightface/releases/download/v0.7/buffalo_l.zip"],
    },
    "sface": {
        "label": "OpenCV YuNet + SFace",
        "size": 128,
        # SFace cosine: OpenCV's suggested "same person" threshold is 0.363 (higher = more alike).
        "same": 0.363, "steep": 0.05,
        "files": {"detector": "face_detection_yunet_2023mar.onnx", "recognizer": "face_recognition_sface_2021dec.onnx"},
        "urls": {
            "face_detection_yunet_2023mar.onnx": [
                "https://huggingface.co/opencv/face_detection_yunet/resolve/main/face_detection_yunet_2023mar.onnx",
                "https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx",
            ],
            "face_recognition_sface_2021dec.onnx": [
                "https://huggingface.co/opencv/face_recognition_sface/resolve/main/face_recognition_sface_2021dec.onnx",
                "https://github.com/opencv/opencv_zoo/raw/main/models/face_recognition_sface/face_recognition_sface_2021dec.onnx",
            ],
        },
    },
}

MIN_DETECT_SCORE = 0.75   # YuNet confidence needed to accept a face
MIN_SCRFD_SCORE = 0.5     # SCRFD confidence (InsightFace's own default)
MIN_FACE_PX = 36          # smaller faces are too blurry to compare
MAX_SIDE = 1280           # big photos are shrunk first (faster, same result)

_lock = threading.Lock()
_models = None


def engine_name():
    name = getattr(settings, "FACE_MODEL", "buffalo_l")
    return name if name in ENGINES else "buffalo_l"


def engine():
    return ENGINES[engine_name()]


def vector_size():
    return engine()["size"]


def __getattr__(name):  # faces.SAME_PERSON_COSINE follows the engine in use
    if name == "SAME_PERSON_COSINE":
        return engine()["same"]
    raise AttributeError(name)


def model_dir():
    return Path(getattr(settings, "FACE_MODEL_DIR", settings.BASE_DIR / "face_models"))


def enabled():
    return getattr(settings, "FACE_MATCHING", "on") == "on"


def models_present():
    return all((model_dir() / f).exists() for f in engine()["files"].values())


# ---------- downloading ----------

def _fetch(url, stdout):
    stdout(f"    downloading from {url.split('/')[2]} ...")
    with urllib.request.urlopen(url, timeout=60) as r:
        data = r.read()
    if len(data) < 100_000:  # an error page, not a model
        raise OSError("file too small")
    return data


def download_models(stdout=print):
    """Fetch the model files of the engine in use (official copies, with a backup source)."""
    eng = engine()
    model_dir().mkdir(parents=True, exist_ok=True)
    missing = [f for f in eng["files"].values() if not (model_dir() / f).exists()]
    if not missing:
        stdout(f"  {eng['label']}: already there")
        return
    if "zip" in eng:  # buffalo_l comes as one pack: keep only the detector and the recognizer
        stdout(f"  {eng['label']} (~280 MB pack, only 2 files are kept)")
        for url in eng["zip"]:
            try:
                pack = zipfile.ZipFile(io.BytesIO(_fetch(url, stdout)))
                names = {Path(n).name: n for n in pack.namelist()}
                for f in missing:
                    target = model_dir() / f
                    target.parent.mkdir(parents=True, exist_ok=True)
                    tmp = target.with_suffix(".part")
                    tmp.write_bytes(pack.read(names[Path(f).name]))
                    tmp.rename(target)
                    stdout(f"  {f}: saved")
                return
            except Exception as e:  # try the next source
                stdout(f"    failed: {e}")
        raise RuntimeError("Could not download buffalo_l")
    for f in missing:
        for url in eng["urls"][f]:
            try:
                stdout(f"  {f}:")
                target = model_dir() / f
                tmp = target.with_suffix(".part")
                tmp.write_bytes(_fetch(url, stdout))
                tmp.rename(target)
                break
            except Exception as e:
                stdout(f"    failed: {e}")
        else:
            raise RuntimeError(f"Could not download {f}")


# ---------- buffalo_l: SCRFD detector + ArcFace recognizer (onnxruntime) ----------
# Same steps as InsightFace's own scrfd.py / arcface_onnx.py / face_align.py, without the insightface package
# (it needs the full opencv-python, which clashes with opencv-python-headless, plus scipy and scikit-image).

ARCFACE_DST = [[38.2946, 51.6963], [73.5318, 51.5014], [56.0252, 71.7366], [41.5493, 92.3655], [70.7299, 92.2041]]


class _Buffalo:
    DET_SIZE = 640
    STRIDES = (8, 16, 32)
    ANCHORS = 2

    def __init__(self, cv2, np, ort):
        self.cv2, self.np = cv2, np
        files = ENGINES["buffalo_l"]["files"]
        opts = ort.SessionOptions()
        opts.log_severity_level = 3
        # small servers: a fixed number of threads, and no big memory pool kept between photos
        threads = getattr(settings, "FACE_THREADS", 0)
        if threads:
            opts.intra_op_num_threads = threads
        opts.inter_op_num_threads = 1
        opts.enable_cpu_mem_arena = False
        opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        cpu = ["CPUExecutionProvider"]
        self.det = ort.InferenceSession(str(model_dir() / files["detector"]), opts, providers=cpu)
        self.rec = ort.InferenceSession(str(model_dir() / files["recognizer"]), opts, providers=cpu)
        self.det_in = self.det.get_inputs()[0].name
        self.det_out = [o.name for o in self.det.get_outputs()]
        self.rec_in = self.rec.get_inputs()[0].name
        self.centers = {}

    def detect(self, img):
        """-> list of (x, y, w, h, score, landmarks 5x2) in image pixels."""
        cv2, np, S = self.cv2, self.np, self.DET_SIZE
        h, w = img.shape[:2]
        scale = S / max(h, w)
        nh, nw = int(round(h * scale)), int(round(w * scale))
        canvas = np.zeros((S, S, 3), dtype=np.uint8)
        canvas[:nh, :nw] = cv2.resize(img, (nw, nh))
        blob = cv2.dnn.blobFromImage(canvas, 1.0 / 128.0, (S, S), (127.5, 127.5, 127.5), swapRB=True)
        outs = self.det.run(self.det_out, {self.det_in: blob})
        outs = [o[0] if o.ndim == 3 else o for o in outs]
        n = len(self.STRIDES)
        boxes, scores, kpss = [], [], []
        for i, stride in enumerate(self.STRIDES):
            sc = outs[i].reshape(-1)
            keep = np.where(sc >= MIN_SCRFD_SCORE)[0]
            if not len(keep):
                continue
            key = (S // stride, stride)
            if key not in self.centers:
                g = S // stride
                c = np.stack(np.mgrid[:g, :g][::-1], axis=-1).astype(np.float32).reshape(-1, 2) * stride
                self.centers[key] = np.repeat(c, self.ANCHORS, axis=0)
            c = self.centers[key][keep]
            d = outs[i + n][keep] * stride
            k = (outs[i + 2 * n][keep] * stride).reshape(-1, 5, 2)
            boxes.append(np.hstack([c - d[:, :2], c + d[:, 2:]]))
            kpss.append(k + c[:, None, :])
            scores.append(sc[keep])
        if not scores:
            return []
        boxes, scores, kpss = np.vstack(boxes) / scale, np.concatenate(scores), np.vstack(kpss) / scale
        xywh = [[float(b[0]), float(b[1]), float(b[2] - b[0]), float(b[3] - b[1])] for b in boxes]
        idx = cv2.dnn.NMSBoxes(xywh, scores.tolist(), MIN_SCRFD_SCORE, 0.4)
        return [(*xywh[i], float(scores[i]), kpss[i]) for i in np.array(idx).reshape(-1)]

    def _similarity(self, src):
        """Least-squares similarity transform (Umeyama), as skimage's SimilarityTransform in face_align.py."""
        np = self.np
        dst = np.array(ARCFACE_DST, dtype=np.float64)
        src = np.asarray(src, dtype=np.float64)
        ms, md = src.mean(0), dst.mean(0)
        s0, d0 = src - ms, dst - md
        cov = d0.T @ s0 / len(src)
        U, D, Vt = np.linalg.svd(cov)
        S = np.eye(2)
        if np.linalg.det(cov) < 0:
            S[1, 1] = -1
        R = U @ S @ Vt
        scale = (D * np.diag(S)).sum() / s0.var(0).sum()
        t = md - scale * R @ ms
        return np.hstack([scale * R, t[:, None]])

    def embed(self, img, face):
        cv2 = self.cv2
        crop = cv2.warpAffine(img, self._similarity(face[5]), (112, 112), borderValue=0.0)
        blob = cv2.dnn.blobFromImage(crop, 1.0 / 127.5, (112, 112), (127.5, 127.5, 127.5), swapRB=True)
        return self.rec.run(None, {self.rec_in: blob})[0].flatten().astype(float)


class _SFace:
    def __init__(self, cv2, np):
        files = ENGINES["sface"]["files"]
        self.det = cv2.FaceDetectorYN.create(str(model_dir() / files["detector"]), "", (320, 320), MIN_DETECT_SCORE, 0.3, 50)
        self.rec = cv2.FaceRecognizerSF.create(str(model_dir() / files["recognizer"]), "")

    def detect(self, img):
        h, w = img.shape[:2]
        self.det.setInputSize((w, h))
        _, faces = self.det.detect(img)
        if faces is None:
            return []
        return [(f[0], f[1], f[2], f[3], float(f[14]), f) for f in faces]

    def embed(self, img, face):
        return self.rec.feature(self.rec.alignCrop(img, face[5])).flatten().astype(float)


def _load():
    """Load the models once (thread-safe). Returns None when face matching cannot run."""
    global _models
    if _models is not None:
        return _models or None
    with _lock:
        if _models is not None:
            return _models or None
        if not enabled() or not models_present():
            _models = False
            return None
        try:
            import cv2
            import numpy as np
            if engine_name() == "buffalo_l":
                import onnxruntime as ort
                _models = (cv2, np, _Buffalo(cv2, np, ort))
            else:
                _models = (cv2, np, _SFace(cv2, np))
        except Exception:
            log.exception("Face models could not be loaded; face matching is off")
            _models = False
        return _models or None


def ready():
    return _load() is not None


def preload():
    """Load the models in the background when the server starts (FACE_PRELOAD=1),
    so the first uploaded photo does not wait for them."""
    if enabled() and models_present():
        threading.Thread(target=_load, name="face-preload", daemon=True).start()


def embed_image(data):
    """Bytes of an image -> {"vector": [unit-length floats], "quality": 0-1} or None if no usable face.
    Raises when the models are not available."""
    loaded = _load()
    if not loaded:
        raise RuntimeError("face models not available")
    cv2, np, net = loaded
    img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        return None
    h, w = img.shape[:2]
    scale = min(1.0, MAX_SIDE / max(h, w))
    if scale < 1.0:
        img = cv2.resize(img, (int(w * scale), int(h * scale)))
    with _lock:  # one photo at a time: keeps memory and CPU use steady
        faces = net.detect(img)
        if not faces:
            return None
        face = max(faces, key=lambda f: f[2] * f[3])  # the biggest face is the person
        if min(face[2], face[3]) < MIN_FACE_PX:
            return None
        feat = net.embed(img, face)
    norm = math.sqrt(sum(x * x for x in feat)) or 1.0
    size_q = min(1.0, min(face[2], face[3]) / 160.0)  # bigger, sharper faces are more reliable
    return {"vector": [round(x / norm, 6) for x in feat], "quality": round(face[4] * (0.5 + 0.5 * size_q), 3)}


def process_photo(photo):
    """Find the face in one CasePhoto / RecordPhoto and store its numbers. Never raises."""
    if photo.kind != "photo":
        return photo
    try:
        with photo.image.open("rb") as fh:
            result = embed_image(fh.read())
        if result:
            photo.face_vector, photo.face_quality, photo.face_status = result["vector"], result["quality"], "ok"
        else:
            photo.face_vector, photo.face_quality, photo.face_status = None, None, "none"
    except FileNotFoundError:
        log.warning("photo %s: file is missing on disk (%s)", photo.pk, photo.image.name)
        photo.face_status = "missing"
    except RuntimeError:
        photo.face_status = "off"
    except Exception:
        log.exception("face processing failed for photo %s", photo.pk)
        photo.face_status = "error"
    photo.save(update_fields=["face_vector", "face_quality", "face_status"])
    return photo


# ---------- comparing ----------

def cosine(a, b):
    return sum(x * y for x, y in zip(a, b))  # vectors are stored with unit length


def calibrate(cos):
    """Cosine similarity -> 0-1 'looks like the same person'. 0.5 at the engine's threshold, steep around it."""
    eng = engine()
    return 1.0 / (1.0 + math.exp(-(cos - eng["same"]) / eng["steep"]))


def _vectors(obj):
    size = vector_size()  # numbers from the other engine cannot be compared: skipped until process_faces redoes them
    return [(p.id, p.face_vector, p.face_quality or 0.5) for p in obj.photos.all()
            if p.kind == "photo" and p.face_status == "ok" and p.face_vector and len(p.face_vector) == size]


def best_pair(a, b):
    """Best face pair between two people (case/record or record/record).
    Returns {"prob", "cos", "pair": [a_photo_id, b_photo_id]} or None when either side has no usable face."""
    va, vb = _vectors(a), _vectors(b)
    if not va or not vb:
        return None
    best = None
    for ida, fa, qa in va:
        for idb, fb, qb in vb:
            c = cosine(fa, fb)
            if best is None or c > best[0]:
                best = (c, ida, idb, min(qa, qb))
    cos, ida, idb, q = best
    prob = calibrate(cos)
    # a poor-quality pair (tiny / unsure face) pulls the result towards "don't know" (0.5) instead of a firm answer
    prob = 0.5 + (prob - 0.5) * max(0.4, min(1.0, q))
    return {"prob": round(prob, 3), "cos": round(cos, 3), "pair": [ida, idb]}


# ---------- running in the background ----------

def schedule(kind, obj_id):
    """After an upload: find faces in the new photos, then run matching again. Runs in a background
    thread (FACE_ASYNC=True) so the person is not kept waiting; in tests it runs straight away."""
    if not enabled():
        return

    def work():
        from django.db import close_old_connections
        try:
            run(kind, obj_id)
        finally:
            close_old_connections()

    if getattr(settings, "FACE_ASYNC", True):
        from django.db import transaction
        transaction.on_commit(lambda: threading.Thread(target=work, daemon=True).start())
    else:
        run(kind, obj_id)


def run(kind, obj_id):
    from .matching import find_duplicates, run_for_case, run_for_record
    from .models import FoundRecord, MissingCase
    model = MissingCase if kind == "case" else FoundRecord
    obj = model.objects.filter(pk=obj_id).first()
    if not obj:
        return
    pending = [p for p in obj.photos.all() if p.kind == "photo" and (p.face_status in ("pending", "off", "error", "missing")
               or (p.face_status == "ok" and len(p.face_vector or []) != vector_size()))]
    if not pending or not ready():
        return
    for p in pending:
        process_photo(p)
    if kind == "case":
        run_for_case(obj)
    else:
        run_for_record(obj)
        find_duplicates(obj)
