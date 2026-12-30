"""Các widget tuỳ biến: logo, kính lúp điểm ảnh, canvas ảnh có zoom/pan/chọn vùng."""
from __future__ import annotations

import math
import tkinter as tk

import cv2
import numpy as np
from PIL import Image, ImageTk

from . import theme


# ============================================================================
class LogoMark(tk.Canvas):
    """Biểu tượng 4 ô màu."""

    def __init__(self, master, size: int = 38, bg="#12151C"):
        super().__init__(master, width=size, height=size, bg=bg, highlightthickness=0, bd=0)
        g, s = 3, (size - 3) // 2
        cols = [["#FF5A5F", "#FFC145"], ["#2EC4B6", "#6C7CFF"]]
        for r in range(2):
            for c in range(2):
                x0, y0 = c * (s + g), r * (s + g)
                self.create_rectangle(x0, y0, x0 + s, y0 + s, fill=cols[r][c], outline="")


# ============================================================================
class Loupe(tk.Canvas):
    """Kính lúp: phóng to vùng điểm ảnh quanh con trỏ để chọn chính xác từng pixel."""

    def __init__(self, master, size: int = 132, cells: int = 11, bg="#090B10"):
        super().__init__(master, width=size, height=size, bg=bg, highlightthickness=0, bd=0)
        self.size, self.cells = size, cells
        self._photo = None
        self._item = None
        self.clear()

    def clear(self):
        self.delete("all")
        self._item = None
        self.create_text(self.size / 2, self.size / 2, text="Di chuyển chuột\nlên ảnh", fill="#6B7390",
                         font=(theme.FONT, 10), justify="center")

    def show(self, img_bgr: np.ndarray, x: int, y: int, radius: int = 0):
        """Hiển thị vùng quanh (x, y). Khung viền = vùng lấy mẫu (2*radius+1)² điểm ảnh."""
        cells = min(41, max(11, 2 * radius + 5))
        if cells % 2 == 0:
            cells += 1
        r = cells // 2
        h, w = img_bgr.shape[:2]
        xs = np.clip(np.arange(x - r, x + r + 1), 0, w - 1)
        ys = np.clip(np.arange(y - r, y + r + 1), 0, h - 1)
        win = img_bgr[np.ix_(ys, xs)][..., ::-1]
        up = cv2.resize(np.ascontiguousarray(win), (self.size, self.size), interpolation=cv2.INTER_NEAREST)
        self._photo = ImageTk.PhotoImage(Image.fromarray(up))
        self.delete("all")
        self.create_image(0, 0, anchor="nw", image=self._photo)
        cell = self.size / cells
        c0, c1 = (r - radius) * cell, (r + radius + 1) * cell
        self.create_rectangle(c0 - 1, c0 - 1, c1 + 1, c1 + 1, outline="#000000", width=3)
        self.create_rectangle(c0, c0, c1, c1, outline="#FFFFFF", width=1)
        self.create_text(self.size - 4, self.size - 3, anchor="se", fill="#FFFFFF", font=(theme.FONT, 8, "bold"),
                         text=f"{2 * radius + 1}×{2 * radius + 1} px")


# ============================================================================
class ImageCanvas(tk.Canvas):
    """Canvas hiển thị ảnh: cuộn chuột = zoom, kéo chuột phải/giữa = di chuyển.

    Gọi lại (toạ độ ảnh gốc, số nguyên):
        on_hover(x, y) / on_leave()
        on_press(x, y) / on_drag(x, y) / on_release(x0, y0, x1, y1)
    Nếu ``drag_rect_enabled`` bật, kéo chuột trái sẽ vẽ khung chọn vùng.
    """

    def __init__(self, master, **kw):
        super().__init__(master, bg=theme.pick(theme.CANVAS_BG), highlightthickness=0, bd=0,
                         cursor="crosshair", **kw)
        self.img_rgb: np.ndarray | None = None
        self.scale = 1.0
        self.ox = 0.0
        self.oy = 0.0
        self._fit_mode = True
        self._photo = None
        self._press = None
        self._pan = None
        self._marker = None      # (x, y, '#hex')
        self._sel = None         # (x0, y0, x1, y1)
        self.drag_rect_enabled = False
        self.on_hover = self.on_leave = self.on_press = self.on_drag = self.on_release = None

        self.bind("<Configure>", self._on_configure)
        self.bind("<Motion>", self._on_motion)
        self.bind("<Leave>", lambda e: self.on_leave and self.on_leave())
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<B1-Motion>", self._on_drag)
        self.bind("<ButtonRelease-1>", self._on_release)
        for b in (2, 3):
            self.bind(f"<ButtonPress-{b}>", self._pan_start)
            self.bind(f"<B{b}-Motion>", self._pan_move)
            self.bind(f"<ButtonRelease-{b}>", self._pan_end)
        self.bind("<MouseWheel>", self._on_wheel)      # Windows / macOS
        self.bind("<Button-4>", lambda e: self._zoom_at(e.x, e.y, 1.15))  # Linux
        self.bind("<Button-5>", lambda e: self._zoom_at(e.x, e.y, 1 / 1.15))
        self.bind("<Double-Button-1>", lambda e: None)

    # ------------------------------------------------------------ ảnh & khung nhìn
    def set_theme(self):
        self.configure(bg=theme.pick(theme.CANVAS_BG))

    def set_image(self, rgb: np.ndarray, keep_view: bool = False):
        first = self.img_rgb is None or self.img_rgb.shape[:2] != rgb.shape[:2]
        self.img_rgb = rgb
        if first or not keep_view:
            self._fit_mode = True
            self._marker = self._sel = None
            self.fit()
        else:
            self.redraw()

    def clear_image(self):
        self.img_rgb = None
        self._marker = self._sel = None
        self.delete("all")

    def fit(self):
        if self.img_rgb is None:
            return
        cw, ch = max(self.winfo_width(), 2), max(self.winfo_height(), 2)
        h, w = self.img_rgb.shape[:2]
        pad = 24
        self.scale = max(0.02, min((cw - pad) / w, (ch - pad) / h))
        self.ox = (cw - w * self.scale) / 2
        self.oy = (ch - h * self.scale) / 2
        self._fit_mode = True
        self.redraw()

    def _on_configure(self, _e):
        if self._fit_mode:
            self.fit()
        else:
            self.redraw()

    def to_img(self, cx, cy):
        return (cx - self.ox) / self.scale, (cy - self.oy) / self.scale

    def to_screen(self, x, y):
        return self.ox + x * self.scale, self.oy + y * self.scale

    def _inside(self, x, y):
        if self.img_rgb is None:
            return False
        h, w = self.img_rgb.shape[:2]
        return 0 <= x < w and 0 <= y < h

    def _clamp_pt(self, x, y):
        h, w = self.img_rgb.shape[:2]
        return int(min(max(x, 0), w - 1)), int(min(max(y, 0), h - 1))

    # ------------------------------------------------------------ vẽ
    def redraw(self):
        self.delete("all")
        if self.img_rgb is None:
            return
        cw, ch = self.winfo_width(), self.winfo_height()
        H, W = self.img_rgb.shape[:2]
        s = self.scale
        ix0 = max(0, int(math.floor(-self.ox / s)))
        iy0 = max(0, int(math.floor(-self.oy / s)))
        ix1 = min(W, int(math.ceil((cw - self.ox) / s)))
        iy1 = min(H, int(math.ceil((ch - self.oy) / s)))
        if ix1 > ix0 and iy1 > iy0:
            crop = self.img_rgb[iy0:iy1, ix0:ix1]
            dw, dh = max(1, int(round((ix1 - ix0) * s))), max(1, int(round((iy1 - iy0) * s)))
            interp = cv2.INTER_AREA if s < 1 else (cv2.INTER_NEAREST if s >= 6 else cv2.INTER_LINEAR)
            out = cv2.resize(crop, (dw, dh), interpolation=interp)
            self._photo = ImageTk.PhotoImage(Image.fromarray(out))
            self.create_image(self.ox + ix0 * s, self.oy + iy0 * s, anchor="nw", image=self._photo)
        self._draw_overlay()

    def _draw_overlay(self):
        self.delete("ov")
        if self._sel is not None:
            x0, y0, x1, y1 = self._sel
            a, b = self.to_screen(min(x0, x1), min(y0, y1))
            c, d = self.to_screen(max(x0, x1) + 1, max(y0, y1) + 1)
            self.create_rectangle(a, b, c, d, outline="#000000", width=3, tags="ov")
            self.create_rectangle(a, b, c, d, outline="#FFFFFF", width=1, dash=(5, 3), tags="ov")
        if self._marker is not None:
            x, y, col = self._marker
            sx, sy = self.to_screen(x + 0.5, y + 0.5)
            self.create_oval(sx - 13, sy - 13, sx + 13, sy + 13, outline="#000000", width=1, tags="ov")
            self.create_oval(sx - 11, sy - 11, sx + 11, sy + 11, outline="#FFFFFF", width=3, tags="ov")
            self.create_oval(sx - 8, sy - 8, sx + 8, sy + 8, fill=col, outline="#000000", width=1, tags="ov")

    def set_marker(self, x, y, color_hex):
        self._marker = (x, y, color_hex)
        self._draw_overlay()

    def clear_marker(self):
        self._marker = None
        self._draw_overlay()

    def set_selection(self, rect):
        self._sel = rect
        self._draw_overlay()

    # ------------------------------------------------------------ sự kiện chuột
    def _on_motion(self, e):
        if self.img_rgb is None or self.on_hover is None:
            return
        x, y = self.to_img(e.x, e.y)
        if self._inside(x, y):
            self.on_hover(int(x), int(y))
        elif self.on_leave:
            self.on_leave()

    def _on_press(self, e):
        if self.img_rgb is None:
            return
        x, y = self._clamp_pt(*self.to_img(e.x, e.y))
        self._press = (x, y)
        if self.drag_rect_enabled:
            self._sel = (x, y, x, y)
            self._draw_overlay()
        if self.on_press:
            self.on_press(x, y)

    def _on_drag(self, e):
        if self.img_rgb is None or self._press is None:
            return
        x, y = self._clamp_pt(*self.to_img(e.x, e.y))
        if self.drag_rect_enabled:
            self._sel = (self._press[0], self._press[1], x, y)
            self._draw_overlay()
        if self.on_drag:
            self.on_drag(x, y)
        if self.on_hover:
            self.on_hover(x, y)

    def _on_release(self, e):
        if self.img_rgb is None or self._press is None:
            return
        x, y = self._clamp_pt(*self.to_img(e.x, e.y))
        x0, y0 = self._press
        self._press = None
        if self.on_release:
            self.on_release(x0, y0, x, y)

    def _pan_start(self, e):
        self._pan = (e.x, e.y, self.ox, self.oy)
        self.configure(cursor="fleur")

    def _pan_move(self, e):
        if self._pan is None or self.img_rgb is None:
            return
        px, py, ox, oy = self._pan
        self.ox, self.oy = ox + (e.x - px), oy + (e.y - py)
        self._fit_mode = False
        self.redraw()

    def _pan_end(self, _e):
        self._pan = None
        self.configure(cursor="crosshair")

    def _on_wheel(self, e):
        self._zoom_at(e.x, e.y, 1.15 if e.delta > 0 else 1 / 1.15)

    def _zoom_at(self, cx, cy, factor):
        if self.img_rgb is None:
            return
        new = min(60.0, max(0.02, self.scale * factor))
        factor = new / self.scale
        self.ox = cx - (cx - self.ox) * factor
        self.oy = cy - (cy - self.oy) * factor
        self.scale = new
        self._fit_mode = False
        self.redraw()
