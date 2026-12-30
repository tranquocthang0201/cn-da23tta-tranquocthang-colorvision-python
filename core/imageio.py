"""Đọc ảnh an toàn: hỗ trợ đường dẫn Unicode (tiếng Việt), xoay theo EXIF, PNG trong suốt."""
from __future__ import annotations

import cv2
import numpy as np
from PIL import Image, ImageOps

MAX_SIDE = 3200  # giới hạn cạnh dài để giữ giao diện mượt


def pil_to_bgr(im: Image.Image) -> np.ndarray:
    im = ImageOps.exif_transpose(im)
    if im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info):
        im = im.convert("RGBA")
        bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
        bg.alpha_composite(im)
        im = bg
    rgb = np.asarray(im.convert("RGB"))
    bgr = np.ascontiguousarray(rgb[..., ::-1])
    h, w = bgr.shape[:2]
    if max(h, w) > MAX_SIDE:
        s = MAX_SIDE / max(h, w)
        bgr = cv2.resize(bgr, (max(1, int(w * s)), max(1, int(h * s))), interpolation=cv2.INTER_AREA)
    return bgr


def load_image_bgr(path: str) -> np.ndarray:
    with Image.open(path) as im:
        im.load()
        return pil_to_bgr(im)
