"""
Lõi xử lý màu sắc - không phụ thuộc giao diện.

Quy trình (khớp với đề cương):
    ảnh đầu vào -> (cân bằng trắng tuỳ chọn) -> tách vật thể (GrabCut / đũa thần)
    -> lọc điểm chói/bóng tối tuỳ chọn (mặc định giữ mọi màu)
    -> K-Means trong không gian Lab -> gộp cụm gần nhau (CIEDE2000)
    -> mã màu RGB / HEX / HSV / HSL / CMYK / Lab + tên gọi màu.
"""
from __future__ import annotations

import colorsys
import time
from dataclasses import dataclass, field

import cv2
import numpy as np

from .color_names import color_family, describe_tone, delta_e2000, nearest_names, rgb_to_lab

SEED = 12345
cv2.setRNGSeed(SEED)  # kết quả K-Means / GrabCut ổn định giữa các lần chạy


# ============================================================================
# Cấu trúc dữ liệu
# ============================================================================
@dataclass
class ColorInfo:
    rgb: tuple[int, int, int]
    hex: str
    hsv: tuple[float, float, float]          # H: 0-360, S: 0-100, V: 0-100
    hsl: tuple[float, float, float]          # H: 0-360, S: 0-100, L: 0-100
    cmyk: tuple[float, float, float, float]  # 0-100
    lab: tuple[float, float, float]
    name_vi: str
    name_en: str
    ref_hex: str            # mã HEX của màu chuẩn gần nhất trong bảng tên
    delta_e: float          # sai khác CIEDE2000 so với màu chuẩn
    tone: str
    family: str = ""       # nhóm màu theo Hue (ổn định khi ánh sáng đổi)
    percent: float = 0.0    # tỉ lệ (%) trong vùng phân tích (dùng cho bảng màu)

    @property
    def rgb_text(self) -> str:
        return f"{self.rgb[0]}, {self.rgb[1]}, {self.rgb[2]}"

    @property
    def hsv_text(self) -> str:
        h, s, v = self.hsv
        return f"{h:.0f}°, {s:.0f}%, {v:.0f}%"

    @property
    def hsl_text(self) -> str:
        h, s, l = self.hsl
        return f"{h:.0f}°, {s:.0f}%, {l:.0f}%"

    @property
    def cmyk_text(self) -> str:
        c, m, y, k = self.cmyk
        return f"{c:.0f}%, {m:.0f}%, {y:.0f}%, {k:.0f}%"

    @property
    def lab_text(self) -> str:
        L, a, b = self.lab
        return f"{L:.1f}, {a:.1f}, {b:.1f}"

    @property
    def css_rgb(self) -> str:
        return f"rgb({self.rgb[0]}, {self.rgb[1]}, {self.rgb[2]})"

    @property
    def css_hsv(self) -> str:
        h, s, v = self.hsv
        return f"hsv({h:.0f}, {s:.0f}%, {v:.0f}%)"


@dataclass
class AnalysisResult:
    primary: ColorInfo
    palette: list[ColorInfo]
    mask: np.ndarray | None = None
    method: str = ""
    elapsed_ms: float = 0.0
    pixel_count: int = 0
    note: str = ""


# ============================================================================
# Chuyển đổi màu
# ============================================================================
def make_color_info(rgb, percent: float = 0.0) -> ColorInfo:
    r, g, b = (int(round(float(np.clip(c, 0, 255)))) for c in rgb)
    h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
    hh, ll, ss = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    k = 1 - max(r, g, b) / 255
    if k >= 1:
        c = m = y = 0.0
    else:
        c = (1 - r / 255 - k) / (1 - k)
        m = (1 - g / 255 - k) / (1 - k)
        y = (1 - b / 255 - k) / (1 - k)
    lab = rgb_to_lab(np.array([r, g, b], dtype=np.float64))
    ref_hex, name_vi, name_en, de = nearest_names((r, g, b), 1)[0]
    return ColorInfo(
        rgb=(r, g, b),
        hex=f"#{r:02X}{g:02X}{b:02X}",
        hsv=(h * 360, s * 100, v * 100),
        hsl=(hh * 360, ss * 100, ll * 100),
        cmyk=(c * 100, m * 100, y * 100, k * 100),
        lab=(float(lab[0]), float(lab[1]), float(lab[2])),
        name_vi=name_vi, name_en=name_en, ref_hex=ref_hex, delta_e=de,
        tone=describe_tone(h * 360, s * 100, v * 100),
        family=color_family(h * 360, s * 100, v * 100),
        percent=percent,
    )


def best_text_color(rgb) -> str:
    """Chọn chữ đen/trắng dễ đọc nhất trên nền màu rgb (theo độ sáng tương đối)."""
    r, g, b = (c / 255 for c in rgb)
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in (r, g, b)]
    lum = 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]
    return "#111318" if lum > 0.40 else "#FFFFFF"


# ============================================================================
# Tiền xử lý
# ============================================================================
def gray_world_gains(img_bgr: np.ndarray) -> np.ndarray:
    """Hệ số nhân (B, G, R) của cân bằng trắng Gray-World."""
    means = img_bgr.reshape(-1, 3).astype(np.float32).mean(axis=0)
    gain = means.mean() / np.maximum(means, 1e-3)
    return np.clip(gain, 0.6, 1.6)  # tránh khuếch đại quá đà


def gray_world(img_bgr: np.ndarray) -> np.ndarray:
    """Cân bằng trắng Gray-World: giả định trung bình cảnh là màu xám."""
    gain = gray_world_gains(img_bgr)
    return np.clip(img_bgr.astype(np.float32) * gain, 0, 255).astype(np.uint8)


def _drop_extremes(pix_bgr: np.ndarray) -> np.ndarray:
    """Loại điểm chói (V cao, S thấp) và vùng bóng quá tối trong không gian HSV.

    Nếu loại đi quá nửa số điểm (vật thể thật sự trắng/đen) thì giữ nguyên.
    """
    if len(pix_bgr) < 20:
        return pix_bgr
    hsv = cv2.cvtColor(pix_bgr.reshape(-1, 1, 3).astype(np.uint8), cv2.COLOR_BGR2HSV).reshape(-1, 3)
    s, v = hsv[:, 1], hsv[:, 2]
    specular = (v > 242) & (s < 30)
    deep_shadow = v < 22
    keep = ~(specular | deep_shadow)
    return pix_bgr[keep] if keep.mean() >= 0.5 else pix_bgr


# ============================================================================
# Lấy mẫu & trích xuất màu
# ============================================================================
def robust_mean_rgb(pix_bgr: np.ndarray) -> np.ndarray:
    """Trung bình bền vững: bỏ 25% điểm xa màu trung vị nhất (theo khoảng cách Lab)."""
    rgb = pix_bgr.reshape(-1, 3)[:, ::-1].astype(np.float64)
    if len(rgb) <= 4:
        return rgb.mean(axis=0)
    lab = rgb_to_lab(rgb)
    med = np.median(lab, axis=0)
    d = np.linalg.norm(lab - med, axis=1)
    keep = d <= np.percentile(d, 75)
    return rgb[keep].mean(axis=0)


def sample_patch(img_bgr: np.ndarray, x: int, y: int, radius: int = 3) -> tuple[np.ndarray, int]:
    h, w = img_bgr.shape[:2]
    x, y = int(np.clip(x, 0, w - 1)), int(np.clip(y, 0, h - 1))
    x0, x1 = max(0, x - radius), min(w, x + radius + 1)
    y0, y1 = max(0, y - radius), min(h, y + radius + 1)
    patch = img_bgr[y0:y1, x0:x1]
    n = patch.shape[0] * patch.shape[1]
    if n > 3000:  # vùng lớn: lấy mẫu thưa để giữ tốc độ thời gian thực
        step = int(np.ceil(np.sqrt(n / 3000)))
        patch = patch[::step, ::step]
    return robust_mean_rgb(patch), n


def dominant_colors(pix_bgr: np.ndarray, k: int = 5, max_samples: int = 12000,
                    merge_de: float = 6.0, min_fraction: float = 0.02, remove_extremes: bool = False):
    """K-Means trong Lab -> [(rgb_float(3,), tỉ_lệ), ...] sắp xếp giảm dần theo tỉ lệ."""
    pix = pix_bgr.reshape(-1, 3)
    if len(pix) == 0:
        return []
    if len(pix) > max_samples:
        rng = np.random.default_rng(7)
        pix = pix[rng.choice(len(pix), max_samples, replace=False)]
    pix = np.ascontiguousarray(_drop_extremes(pix) if remove_extremes else pix)

    k = int(max(1, min(k, len(pix) // 8)))
    if k == 1:
        return [(robust_mean_rgb(pix), 1.0)]

    lab = cv2.cvtColor((pix.reshape(-1, 1, 3).astype(np.float32) / 255.0), cv2.COLOR_BGR2Lab)
    lab = np.ascontiguousarray(lab.reshape(-1, 3), dtype=np.float32)
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 25, 0.5)
    cv2.setRNGSeed(SEED)  # cùng dữ liệu -> cùng kết quả
    _, labels, _ = cv2.kmeans(lab, k, None, criteria, 3, cv2.KMEANS_PP_CENTERS)
    labels = labels.ravel()

    clusters = []
    for j in range(k):
        members = pix[labels == j]
        if len(members) == 0:
            continue
        clusters.append([robust_mean_rgb(members), len(members) / len(pix)])
    clusters.sort(key=lambda c: -c[1])

    # Gộp các cụm có màu gần như giống nhau (ΔE2000 < merge_de)
    merged: list[list] = []
    for rgb, frac in clusters:
        lab_c = rgb_to_lab(rgb)
        for m in merged:
            if float(delta_e2000(lab_c, rgb_to_lab(m[0]))) < merge_de:
                tot = m[1] + frac
                m[0] = (m[0] * m[1] + rgb * frac) / tot
                m[1] = tot
                break
        else:
            merged.append([rgb, frac])
    merged.sort(key=lambda c: -c[1])

    kept = [m for m in merged if m[1] >= min_fraction] or merged[:1]
    total = sum(m[1] for m in kept)
    return [(m[0], m[1] / total) for m in kept]


# ============================================================================
# Tách vật thể khỏi nền
# ============================================================================
def _largest_component(mask: np.ndarray) -> np.ndarray | None:
    n, lab, stats, _ = cv2.connectedComponentsWithStats(mask)
    if n <= 1:
        return None
    j = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    return ((lab == j).astype(np.uint8)) * 255


def grabcut_segment(img_bgr: np.ndarray, rect=None, max_side: int = 420, iters: int = 4):
    """Tách vật thể bằng GrabCut. rect=(x, y, w, h) theo toạ độ ảnh gốc; None = vùng giữa ảnh."""
    h, w = img_bgr.shape[:2]
    scale = min(1.0, max_side / max(h, w))
    small = cv2.resize(img_bgr, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA) if scale < 1 else img_bgr
    sh, sw = small.shape[:2]

    if rect is None:
        rx, ry, rw, rh = int(sw * 0.08), int(sh * 0.08), int(sw * 0.84), int(sh * 0.84)
    else:
        rx, ry, rw, rh = (int(round(v * scale)) for v in rect)
    rx, ry = max(1, rx), max(1, ry)
    rw, rh = min(rw, sw - rx - 1), min(rh, sh - ry - 1)
    if rw < 12 or rh < 12:
        return None

    mask = np.zeros((sh, sw), np.uint8)
    bgd = np.zeros((1, 65), np.float64)
    fgd = np.zeros((1, 65), np.float64)
    cv2.setRNGSeed(SEED)  # GrabCut dùng bộ sinh ngẫu nhiên: cố định để kết quả lặp lại được
    try:
        cv2.grabCut(small, mask, (rx, ry, rw, rh), bgd, fgd, iters, cv2.GC_INIT_WITH_RECT)
    except cv2.error:
        return None

    fg = np.where((mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD), 255, 0).astype(np.uint8)
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    fg = cv2.morphologyEx(fg, cv2.MORPH_OPEN, k)
    fg = cv2.morphologyEx(fg, cv2.MORPH_CLOSE, k)
    fg = _largest_component(fg)
    if fg is None or fg.sum() / 255 < 0.03 * rw * rh:
        return None
    return cv2.resize(fg, (w, h), interpolation=cv2.INTER_NEAREST) if scale < 1 else fg


def magic_wand(img_bgr: np.ndarray, x: int, y: int, tol: int = 18, max_side: int = 640):
    """Đũa thần: lan vùng từ điểm chọn theo độ gần màu trong Lab (chịu được bóng sáng/tối)."""
    h, w = img_bgr.shape[:2]
    scale = min(1.0, max_side / max(h, w))
    small = cv2.resize(img_bgr, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA) if scale < 1 else img_bgr.copy()
    sh, sw = small.shape[:2]
    small = cv2.bilateralFilter(small, 7, 40, 7)
    lab = cv2.cvtColor(small, cv2.COLOR_BGR2Lab)
    sx, sy = int(np.clip(x * scale, 0, sw - 1)), int(np.clip(y * scale, 0, sh - 1))

    ff_mask = np.zeros((sh + 2, sw + 2), np.uint8)
    lo = (int(tol * 2.0), int(tol * 0.9), int(tol * 0.9))
    flags = 4 | cv2.FLOODFILL_MASK_ONLY | cv2.FLOODFILL_FIXED_RANGE | (255 << 8)
    cv2.floodFill(lab, ff_mask, (sx, sy), 0, lo, lo, flags)
    region = ff_mask[1:-1, 1:-1]
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    region = cv2.morphologyEx(region, cv2.MORPH_CLOSE, k)
    region = cv2.morphologyEx(region, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    if region[sy, sx] == 0:
        region[sy, sx] = 255
    return cv2.resize(region, (w, h), interpolation=cv2.INTER_NEAREST) if scale < 1 else region


# ============================================================================
# Các hàm phân tích mức cao
# ============================================================================
def _palette_to_infos(pal) -> list[ColorInfo]:
    return [make_color_info(rgb, percent=frac * 100) for rgb, frac in pal]


def analyze_point(img_bgr: np.ndarray, x: int, y: int, radius: int = 3, k: int = 5,
                  with_palette: bool = True) -> AnalysisResult:
    """Màu tại một điểm: lấy mẫu vùng (2r+1)² quanh điểm, bỏ điểm nhiễu."""
    t0 = time.perf_counter()
    rgb, n = sample_patch(img_bgr, x, y, radius)
    primary = make_color_info(rgb, 100.0)
    palette = [primary]
    if with_palette:
        h, w = img_bgr.shape[:2]
        r2 = max(radius * 3, 12)
        patch = img_bgr[max(0, y - r2):min(h, y + r2 + 1), max(0, x - r2):min(w, x + r2 + 1)]
        pal = dominant_colors(patch, k=k)
        if pal:
            palette = _palette_to_infos(pal)
    return AnalysisResult(primary, palette, None, f"Điểm ({x}, {y}) · mẫu {2 * radius + 1}×{2 * radius + 1}",
                          (time.perf_counter() - t0) * 1000, n)


def analyze_mask(img_bgr: np.ndarray, mask: np.ndarray, k: int = 5, method: str = "Vùng") -> AnalysisResult:
    t0 = time.perf_counter()
    pix = img_bgr[mask > 0]
    if len(pix) == 0:
        raise ValueError("Vùng chọn rỗng")
    pal = dominant_colors(pix, k=k)
    infos = _palette_to_infos(pal)
    return AnalysisResult(infos[0], infos, mask, method, (time.perf_counter() - t0) * 1000, int(len(pix)))


def analyze_rect(img_bgr: np.ndarray, rect, k: int = 5) -> AnalysisResult:
    """Vùng chữ nhật kéo thả -> GrabCut tách vật thể -> K-Means. Nếu GrabCut thất bại dùng cả vùng."""
    t0 = time.perf_counter()
    x, y, w, h = (int(v) for v in rect)
    ih, iw = img_bgr.shape[:2]
    x, y = max(0, x), max(0, y)
    w, h = min(w, iw - x), min(h, ih - y)
    if w < 4 or h < 4:
        raise ValueError("Vùng chọn quá nhỏ")
    note = ""
    mask = grabcut_segment(img_bgr, (x, y, w, h)) if (w >= 24 and h >= 24) else None
    if mask is None:
        mask = np.zeros((ih, iw), np.uint8)
        mask[y:y + h, x:x + w] = 255
        note = "Không tách được nền - dùng toàn bộ vùng chọn"
    res = analyze_mask(img_bgr, mask, k, "Vùng chọn + GrabCut" if not note else "Vùng chọn")
    res.note = note
    res.elapsed_ms = (time.perf_counter() - t0) * 1000
    return res


def analyze_wand(img_bgr: np.ndarray, x: int, y: int, tol: int = 18, k: int = 5) -> AnalysisResult:
    t0 = time.perf_counter()
    mask = magic_wand(img_bgr, x, y, tol)
    res = analyze_mask(img_bgr, mask, k, f"Đũa thần · dung sai {tol}")
    res.elapsed_ms = (time.perf_counter() - t0) * 1000
    return res


def analyze_auto(img_bgr: np.ndarray, k: int = 5) -> AnalysisResult:
    """Tự động tìm vật thể chính (GrabCut vùng giữa ảnh)."""
    t0 = time.perf_counter()
    mask = grabcut_segment(img_bgr, None, max_side=320, iters=3)
    note = ""
    if mask is None:
        h, w = img_bgr.shape[:2]
        mask = np.zeros((h, w), np.uint8)
        mask[h // 4: max(h // 4 + 1, 3 * h // 4), w // 4: max(w // 4 + 1, 3 * w // 4)] = 255
        note = "Không tách được vật thể - dùng vùng giữa ảnh"
    res = analyze_mask(img_bgr, mask, k, "Tự động (GrabCut)")
    res.note = note
    res.elapsed_ms = (time.perf_counter() - t0) * 1000
    return res


def analyze_box(img_bgr: np.ndarray, cx: int, cy: int, half: int, k: int = 4) -> AnalysisResult:
    """Dùng cho camera: phân tích ô vuông tâm (cx, cy), cạnh 2*half+1."""
    t0 = time.perf_counter()
    h, w = img_bgr.shape[:2]
    x0, x1 = max(0, cx - half), min(w, cx + half + 1)
    y0, y1 = max(0, cy - half), min(h, cy + half + 1)
    box = img_bgr[y0:y1, x0:x1]
    pal = dominant_colors(box, k=k, max_samples=4000)
    infos = _palette_to_infos(pal)
    return AnalysisResult(infos[0], infos, None, "Camera", (time.perf_counter() - t0) * 1000,
                          int(box.shape[0] * box.shape[1]))


# ============================================================================
# Hiển thị
# ============================================================================
def overlay_mask(img_bgr: np.ndarray, mask: np.ndarray, color=(255, 170, 40)) -> np.ndarray:
    """Làm tối vùng nền và vẽ viền quanh vật thể được chọn."""
    out = img_bgr.copy()
    inv = mask == 0
    out[inv] = (out[inv].astype(np.float32) * 0.40).astype(np.uint8)
    cnts, _ = cv2.findContours((mask > 0).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    thick = max(2, int(round(max(img_bgr.shape[:2]) / 400)))
    cv2.drawContours(out, cnts, -1, color, thick, cv2.LINE_AA)
    return out
