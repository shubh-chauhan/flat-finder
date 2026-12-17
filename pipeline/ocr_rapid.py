"""Local OCR on Windows or Linux with RapidOCR (PaddleOCR models on onnxruntime; free, offline, no upload).
Same interface as ocr.py (macOS Vision), so plan_ocr.py can use either.

pip install --user rapidocr-onnxruntime pillow

Tested on Magicbricks plan images (about 570 x 710 px): read at native size with the text-rotation
classifier off. Upscaling lost sizes, and the classifier flipped "11'0"X9'10"" upside down.
Large pages are read in overlapping tiles like ocr.py does.
"""
import threading

import numpy as np
from PIL import Image
from rapidocr_onnxruntime import RapidOCR

TILE = 1600
_local = threading.local()


def _engine():
    if not hasattr(_local, "eng"):  # one engine per thread
        _local.eng = RapidOCR()
    return _local.eng


def _read(img):
    """[(text, cx, cy, height, confidence)] in 0..1 of `img`."""
    w, h = img.size
    res, _ = _engine()(np.array(img), use_cls=False)
    out = []
    for pts, text, conf in res or []:
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        out.append((text, (min(xs) + max(xs)) / 2 / w, (min(ys) + max(ys)) / 2 / h, (max(ys) - min(ys)) / h, float(conf)))
    return out


def ocr(path):
    """[(text, cx, cy, height, confidence)] with x, y in 0..1 of the whole image, from the top-left."""
    img = Image.open(path).convert("RGB")
    W, H = img.size
    if W <= TILE * 1.25 and H <= TILE * 1.25:
        return _read(img)
    out, step = [], int(TILE * 0.8)
    for y0 in range(0, max(1, H - TILE // 5), step):
        for x0 in range(0, max(1, W - TILE // 5), step):
            w, h = min(TILE, W - x0), min(TILE, H - y0)
            for t, cx, cy, bh, conf in _read(img.crop((x0, y0, x0 + w, y0 + h))):
                X, Y = (x0 + cx * w) / W, (y0 + cy * h) / H
                if any(o[0] == t and abs(o[1] - X) < 0.01 and abs(o[2] - Y) < 0.01 for o in out):
                    continue
                out.append((t, X, Y, bh * h / H, conf))
    return out


if __name__ == "__main__":
    import sys
    for t in ocr(sys.argv[1]):
        print(f"{t[1]:.3f} {t[2]:.3f} {t[0]}")
