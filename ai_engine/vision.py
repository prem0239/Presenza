"""In-memory YuNet/SFace inference. No log or disk sink for decoded images."""
import base64
import hashlib
import io
import json
import os
from functools import lru_cache
from pathlib import Path
from threading import Lock
from time import perf_counter

import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError
from scipy.optimize import linear_sum_assignment

MODELS = Path(os.getenv("PRESENZA_MODELS", "models"))
VERSION = "yunet-2023mar+sface-2021dec/v1"
FILES = {
    "face_detection_yunet_2023mar.onnx": "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4",
    "face_recognition_sface_2021dec.onnx": "0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79",
}
LOCK = Lock()


def available():
    import importlib.util
    return (os.getenv("PRESENZA_VISION") == "on" and all((MODELS/f).is_file() for f in FILES)
            and importlib.util.find_spec("cv2") is not None)


def decode(payload):
    if len(payload) > 14_000_000:
        raise ValueError("Photo too large.")
    try:
        data = base64.b64decode(payload, validate=True)
        with Image.open(io.BytesIO(data), formats=("JPEG","PNG")) as image:
            if image.width*image.height > 24_000_000 or max(image.size) > 8000 or image.is_animated:
                raise ValueError("Choose a single image of at most 24 MP.")
            return np.asarray(ImageOps.exif_transpose(image).convert("RGB"))[:,:,::-1].copy()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, ValueError) as exc:
        raise ValueError("Use a valid JPG or PNG under 10 MB and 24 MP.") from exc


def unit(x):
    x = np.asarray(x, dtype=np.float32)
    norm = np.linalg.norm(x, axis=-1, keepdims=True)
    if not np.isfinite(norm).all() or np.any(norm < 1e-8):
        raise ValueError("Invalid descriptor.")
    return x / norm


def policy(version=VERSION):
    path = MODELS / ("calibration.json" if version == VERSION else "voice.json")
    if not path.is_file():
        return None
    doc = json.loads(path.read_text())
    if (doc.get("version") != version or not doc.get("approved") or
            not 0 < doc.get("threshold",0) <= 1 or not 0 < doc.get("margin",0) <= 2):
        return None
    return doc


def scores(probes, references):
    """Best reference per identity. Compare all probes in one matrix product."""
    vectors = np.concatenate(list(references.values()), axis=0)
    boundaries = np.cumsum([len(v) for v in references.values()])[:-1]
    return np.maximum.reduceat(unit(probes) @ unit(vectors).T, np.r_[0,boundaries].astype(int), axis=1)


def assign(matrix, ids, config):
    """Dummy columns let each face remain unknown. Never promote its second choice."""
    matrix = np.asarray(matrix, dtype=float)
    n = len(matrix)
    if not ids or config is None:
        return [dict(category="review", reason="No calibrated roster") for _ in range(n)]
    if not np.isfinite(matrix).all():
        raise ValueError("Invalid similarity result.")
    best = np.argmax(matrix, axis=1)
    high = matrix[np.arange(n),best]
    second = np.sort(matrix, axis=1)[:,-2] if len(ids)>1 else -np.ones(n)
    eligible = (high >= config["threshold"]) & ((high-second) >= config["margin"])
    utility = np.zeros((n,len(ids)+n))
    utility[np.arange(n),best] = np.where(eligible,high+1,0)
    row,col = linear_sum_assignment(-utility)
    chosen = {i:j for i,j in zip(row,col) if utility[i,j]>0}
    result = []
    for i in range(n):
        item = {"score": round(float(high[i]),4)}
        if i in chosen:
            item.update(category="match",student=ids[chosen[i]])
        elif high[i] < config["threshold"]:
            item.update(category="unknown",reason="Below threshold")
        else:
            item.update(category="review",reason="Competing match" if eligible[i] else "Small margin")
        result.append(item)
    return result


def nms(rows, iou=0.35):
    if len(rows)==0:
        return []
    rows = np.asarray(rows)
    x,y,w,h = rows[:,:4].T
    order = rows[:,-1].argsort()[::-1]
    keep = []
    while len(order) and len(keep)<250:
        i, other = order[0],order[1:]
        keep.append(rows[i])
        overlap = (np.maximum(0,np.minimum(x[i]+w[i],x[other]+w[other])-np.maximum(x[i],x[other]))
                   * np.maximum(0,np.minimum(y[i]+h[i],y[other]+h[other])-np.maximum(y[i],y[other])))
        order = other[overlap/(w[i]*h[i]+w[other]*h[other]-overlap+1e-8) < iou]
    return keep


@lru_cache(maxsize=1)
def models():
    import cv2
    for name,expected in FILES.items():
        if hashlib.sha256((MODELS/name).read_bytes()).hexdigest() != expected:
            raise RuntimeError("Model integrity check failed.")
    gpu = os.getenv("PRESENZA_DEVICE") == "cuda"
    if gpu and not cv2.cuda.getCudaEnabledDeviceCount():
        raise RuntimeError("No CUDA-capable OpenCV device.")
    backend = cv2.dnn.DNN_BACKEND_CUDA if gpu else cv2.dnn.DNN_BACKEND_OPENCV
    target = cv2.dnn.DNN_TARGET_CUDA if gpu else cv2.dnn.DNN_TARGET_CPU
    detector,encoder = [str(MODELS/f) for f in FILES]
    return (cv2.FaceDetectorYN.create(detector,"",(320,320),0.8,0.3,5000,backend,target),
            cv2.FaceRecognizerSF.create(encoder,"",backend,target))


def windows(image):
    h,w = image.shape[:2]
    yield 0,0,image
    if max(h,w) > 1500:
        for y in range(0,h,984):
            for x in range(0,w,984):
                tile = image[y:y+1200,x:x+1200]
                if min(tile.shape[:2]) >= 100:
                    yield x,y,tile


def quality(crop, face):
    import cv2
    if min(face[2:4])<48 or min(crop.shape[:2])<44:
        return "Face too small", 0
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    normalized = cv2.resize(gray, (112,112))
    if not 40 <= gray.mean() <= 220 or gray.std() < 12:
        return "Uneven or poor lighting", 0
    if cv2.Laplacian(normalized,cv2.CV_64F).var() < 45:
        return "Blurred face", 0
    eyes = face[4:8].reshape(2,2)
    span = np.linalg.norm(eyes[0]-eyes[1])
    yaw = float((face[8]-eyes[:,0].mean()) / max(span,1))
    if span < 0.18*face[2] or abs(yaw) > 0.48 or abs(eyes[1,1]-eyes[0,1]) > span*0.5:
        return "Check angle or obstruction", yaw
    return "", yaw


def extract(image):
    import cv2
    start = perf_counter()
    h,w = image.shape[:2]
    faces = []
    with LOCK:
        detector, encoder = models()
        for left,top,tile in windows(image):
            factor = min(1.,1280/max(tile.shape[:2]))
            frame = cv2.resize(tile,None,fx=factor,fy=factor) if factor<1 else np.ascontiguousarray(tile)
            detector.setInputSize((frame.shape[1],frame.shape[0]))
            _,found = detector.detect(frame)
            if found is None:
                continue
            for f in found:
                f[:14] /= factor
                f[[0,4,6,8,10,12]] += left
                f[[1,5,7,9,11,13]] += top
                faces.append(f)
        detected = nms(faces)
        middle = perf_counter()
        output = []
        for f in detected:
            x,y,bw,bh = map(int,f[:4])
            x1,y1,x2,y2 = max(0,x),max(0,y),min(w,x+bw),min(h,y+bh)
            if x2<=x1 or y2<=y1:
                continue
            reason, yaw = quality(image[y1:y2,x1:x2],f)
            vec = None
            if not reason:
                aligned = encoder.alignCrop(image,f)
                vec = unit(encoder.feature(aligned).reshape(-1))
            output.append(dict(box=[x1/w,y1/h,(x2-x1)/w,(y2-y1)/h], vector=vec, reason=reason,yaw=yaw))
    return output, {"detection_ms":round(1000*(middle-start),2),
                    "embedding_ms":round(1000*(perf_counter()-middle),2)}


def analyze(image, refs, config):
    faces, timing = extract(image)
    good = [i for i,f in enumerate(faces) if f["vector"] is not None]
    result = [dict(box=f["box"],category="quality",reason=f["reason"]) for f in faces]
    if good:
        matrix = scores([faces[i]["vector"] for i in good], refs) if refs else np.empty((len(good),0))
        for idx,match in zip(good, assign(matrix, list(refs), config)):
            result[idx].update(match)
    return result,timing


def single(image):
    faces,_ = extract(image)
    if len(faces) != 1:
        raise ValueError("Include exactly one face in every sample.")
    if faces[0]["reason"]:
        raise ValueError(faces[0]["reason"])
    return faces[0]
