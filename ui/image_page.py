"""Trang 1: nhận diện màu sắc từ ảnh (điểm / vùng / đũa thần / tự động)."""
from __future__ import annotations

import os
import time
from tkinter import filedialog, messagebox

import cv2
import customtkinter as ctk
import numpy as np
from PIL import Image, ImageGrab

from core import color_engine as ce
from core.imageio import load_image_bgr, pil_to_bgr
from . import theme
from .widgets import ImageCanvas

MODES = ["Điểm", "Vùng", "Đũa thần"]
MODE_HINT = {
    "Điểm": "Nhấp hoặc giữ chuột để đo màu tại một điểm (lấy trung bình bền vững quanh điểm).",
    "Vùng": "Kéo chuột quanh vật thể: ứng dụng tự tách vật thể khỏi nền (GrabCut) rồi phân tích màu.",
    "Đũa thần": "Nhấp vào vật thể: vùng có màu tương tự được chọn tự động, điều chỉnh bằng thanh Dung sai.",
}
FILETYPES = [("Ảnh", "*.jpg *.jpeg *.png *.bmp *.webp *.tif *.tiff"), ("Tất cả", "*.*")]


class ImagePage(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.orig: np.ndarray | None = None   # ảnh gốc BGR
        self.work: np.ndarray | None = None   # ảnh đang phân tích (sau cân bằng trắng nếu bật)
        self.result = None
        self.img_name = ""
        self._busy = False
        self._generation = 0
        self._overlay_on = False
        self._hover = None
        self.wb_gain = None
        self._last = None                      # thao tác phân tích gần nhất, để chạy lại khi đổi số màu
        self.mode = "Điểm"

        self.grid_rowconfigure(2, weight=1)
        self.grid_columnconfigure(0, weight=1)
        self._build_toolbar()
        self._build_canvas()
        self._build_status()
        self._apply_mode()

    # ------------------------------------------------------------------ UI
    def _btn(self, parent, text, cmd, primary=False, width=None):
        kw = dict(text=text, command=cmd, height=36, corner_radius=10, font=theme.font(13, "bold"))
        if width:
            kw["width"] = width
        if primary:
            return ctk.CTkButton(parent, fg_color=theme.ACCENT, hover_color=theme.ACCENT_HOVER,
                                 text_color="#FFFFFF", **kw)
        return ctk.CTkButton(parent, fg_color=theme.SURFACE, hover_color=theme.BORDER, text_color=theme.TEXT,
                             border_width=1, border_color=theme.BORDER, **kw)

    def _build_toolbar(self):
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=0, column=0, sticky="ew", padx=20, pady=(18, 8))
        ctk.CTkLabel(bar, text="Nhận diện màu từ ảnh", font=theme.font(22, "bold"),
                     text_color=theme.TEXT).pack(anchor="w")
        right = ctk.CTkFrame(bar, fg_color="transparent")
        right.pack(anchor="e", pady=(4,0))
        self._btn(right, "Vừa khít", lambda: self.canvas.fit(), width=84).pack(side="left", padx=(0, 8))
        self._btn(right, "Dán ảnh", self.paste_image, width=84).pack(side="left", padx=(0, 8))
        self._btn(right, "📂  Mở ảnh…", self.open_dialog, primary=True, width=120).pack(side="left")

        tools = ctk.CTkFrame(self, fg_color=theme.SURFACE, corner_radius=14, border_width=1,
                             border_color=theme.BORDER)
        tools.grid(row=1, column=0, sticky="ew", padx=20, pady=(0, 10))
        tools.grid_columnconfigure(5, weight=1)

        ctk.CTkLabel(tools, text="Chế độ", font=theme.font(12, "bold"), text_color=theme.MUTED).grid(
            row=0, column=0, padx=(16, 8), pady=12)
        self.seg = ctk.CTkSegmentedButton(
            tools, values=MODES, command=self._on_mode, font=theme.font(13, "bold"), height=34,
            selected_color=theme.ACCENT, selected_hover_color=theme.ACCENT_HOVER,
            unselected_color=theme.SURFACE2, unselected_hover_color=theme.BORDER, text_color=theme.TEXT)
        self.seg.grid(row=0, column=1, padx=(0, 18), pady=12)
        self.seg.set(self.mode)

        self.lbl_r = ctk.CTkLabel(tools, text="Bán kính mẫu: 3 px", font=theme.font(12), text_color=theme.MUTED,
                                  width=118, anchor="w")
        self.lbl_r.grid(row=0, column=2, padx=(0, 4))
        self.sl_r = ctk.CTkSlider(tools, from_=0, to=15, number_of_steps=15, width=120,
                                  button_color=theme.ACCENT, progress_color=theme.ACCENT,
                                  command=self._on_radius)
        self.sl_r.set(3)
        self.sl_r.grid(row=0, column=3, padx=(0, 18))

        self.lbl_t = ctk.CTkLabel(tools, text="Dung sai: 18", font=theme.font(12), text_color=theme.MUTED,
                                  width=92, anchor="w")
        self.lbl_t.grid(row=1, column=0, padx=(8, 4), pady=(0,8))
        self.sl_t = ctk.CTkSlider(tools, from_=4, to=50, number_of_steps=46, width=120,
                                  button_color=theme.ACCENT, progress_color=theme.ACCENT,
                                  command=self._on_tol)
        self.sl_t.set(18)
        self.sl_t.grid(row=1, column=1, padx=(0, 8), pady=(0,8), sticky="w")

        self._btn(tools, "✨  Tự động tách vật thể", self.auto_detect, primary=True, width=190).grid(
            row=1, column=2, columnspan=2, padx=(0, 8), pady=(0,8), sticky="e")
        self._btn(tools, "Đặt lại", self.reset_selection, width=76).grid(row=1, column=4, padx=(0, 14), pady=(0,8))

    def _build_canvas(self):
        holder = ctk.CTkFrame(self, fg_color=theme.CANVAS_BG, corner_radius=16, border_width=1,
                              border_color=theme.BORDER)
        holder.grid(row=2, column=0, sticky="nsew", padx=20, pady=(0, 8))
        holder.grid_rowconfigure(0, weight=1)
        holder.grid_columnconfigure(0, weight=1)
        self.canvas = ImageCanvas(holder)
        self.canvas.grid(row=0, column=0, sticky="nsew", padx=2, pady=2)
        self.canvas.on_hover = self._on_hover
        self.canvas.on_leave = self._on_leave
        self.canvas.on_press = self._on_press
        self.canvas.on_drag = self._on_drag
        self.canvas.on_release = self._on_release

        # Màn hình chờ khi chưa có ảnh
        self.empty = ctk.CTkFrame(holder, fg_color="transparent")
        self.empty.place(relx=0.5, rely=0.5, anchor="center")
        ctk.CTkLabel(self.empty, text="🎨", font=ctk.CTkFont(size=56)).pack()
        ctk.CTkLabel(self.empty, text="Mở một bức ảnh để bắt đầu", font=theme.font(20, "bold"),
                     text_color=theme.TEXT).pack(pady=(6, 2))
        ctk.CTkLabel(self.empty, text="Hỗ trợ JPG · PNG · BMP · WEBP · TIFF   |   hoặc dán ảnh bằng Ctrl+V",
                     font=theme.font(13), text_color=theme.MUTED).pack(pady=(0, 14))
        self._btn(self.empty, "📂  Chọn ảnh từ máy tính", self.open_dialog, primary=True, width=230).pack()

    def _build_status(self):
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=3, column=0, sticky="ew", padx=24, pady=(0, 12))
        self.lbl_status = ctk.CTkLabel(bar, text="", font=theme.font(12), text_color=theme.MUTED, anchor="w")
        self.lbl_status.pack(side="left", fill="x", expand=True)
        self.lbl_hint = ctk.CTkLabel(bar, text="Cuộn chuột: phóng to/thu nhỏ  ·  Kéo chuột phải: di chuyển ảnh",
                                     font=theme.font(12), text_color=theme.MUTED, anchor="e")
        self.lbl_hint.pack(side="right")

    # ------------------------------------------------------------------ nạp ảnh
    def open_dialog(self):
        path = filedialog.askopenfilename(title="Chọn ảnh", filetypes=FILETYPES)
        if path:
            self.load_path(path)

    def load_path(self, path: str):
        try:
            img = load_image_bgr(path)
        except Exception as e:  # noqa: BLE001
            messagebox.showerror("Không mở được ảnh", f"{os.path.basename(path)}\n\n{e}")
            return
        self.set_image(img, os.path.basename(path))

    def paste_image(self, _e=None):
        try:
            data = ImageGrab.grabclipboard()
        except Exception:  # noqa: BLE001
            data = None
        if isinstance(data, Image.Image):
            self.set_image(pil_to_bgr(data), "Ảnh từ clipboard")
        elif isinstance(data, list) and data and os.path.isfile(data[0]):
            self.load_path(data[0])
        else:
            self.app.toast("Clipboard không chứa ảnh")

    def set_image(self, bgr: np.ndarray, name: str = ""):
        self._generation += 1
        self._busy = False
        self._hover = None
        self.canvas.configure(cursor="crosshair")
        self.orig = bgr
        self.img_name = name
        self.result = None
        self._last = None
        self._overlay_on = False
        self.empty.place_forget()
        self._rebuild_work()
        self.canvas.set_image(cv2.cvtColor(self.work, cv2.COLOR_BGR2RGB))
        self.app.panel.show_empty()
        self.app.panel.clear_hover()
        h, w = bgr.shape[:2]
        self._set_status(f"{name}  ·  {w}×{h} px")

    def _rebuild_work(self):
        if self.orig is None:
            return
        if self.app.settings.wb:
            self.wb_gain = ce.gray_world_gains(self.orig)
            self.work = ce.gray_world(self.orig)
        else:
            self.wb_gain = None
            self.work = self.orig

    def wb_text(self) -> str:
        if self.wb_gain is None:
            return ""
        b, g, r = (float(v) for v in self.wb_gain)
        return f"Cân bằng trắng: R×{r:.2f}  G×{g:.2f}  B×{b:.2f}"

    def _show_clean(self):
        """Hiển thị ảnh đang phân tích, không có lớp phủ vùng chọn."""
        self._overlay_on = False
        self.canvas.set_image(cv2.cvtColor(self.work, cv2.COLOR_BGR2RGB), keep_view=True)

    def on_settings_changed(self):
        """Gọi khi bật/tắt cân bằng trắng: dựng lại ảnh rồi đo lại thao tác gần nhất."""
        if self.orig is None:
            return
        self._generation += 1
        self._busy = False
        self.canvas.configure(cursor="crosshair")
        self._rebuild_work()
        self.result = None
        self._show_clean()
        self.canvas.clear_marker()
        self.canvas.set_selection(None)
        if self._hover is not None:
            self.app.panel.loupe.show(self.work, self._hover[0], self._hover[1], int(self.sl_r.get()))
        if self._last is not None and not self._busy:
            self.rerun()
        else:
            self.app.panel.show_empty()
        extra = self.wb_text() or "Cân bằng trắng: tắt"
        self._set_status(f"{self.img_name}  ·  {extra}")

    # ------------------------------------------------------------------ chế độ & thanh trượt
    def _on_mode(self, value):
        self.mode = value
        self._apply_mode()

    def _apply_mode(self):
        self.canvas.drag_rect_enabled = self.mode == "Vùng"
        self.canvas.set_selection(None)
        self.lbl_hint.configure(text=MODE_HINT[self.mode])

    def _on_radius(self, v):
        self.lbl_r.configure(text=f"Bán kính mẫu: {int(v)} px")
        if self.work is not None and self._hover is not None:
            self.app.panel.loupe.show(self.work, self._hover[0], self._hover[1], int(v))

    def _on_tol(self, v):
        self.lbl_t.configure(text=f"Dung sai: {int(v)}")

    def _set_status(self, text: str):
        self.lbl_status.configure(text=text)

    # ------------------------------------------------------------------ sự kiện canvas
    def _on_hover(self, x, y):
        if self.work is None:
            return
        self._hover = (x, y)
        self.app.panel.loupe.show(self.work, x, y, int(self.sl_r.get()))
        b, g, r = (int(v) for v in self.work[y, x])
        self.app.panel.set_hover(x, y, (r, g, b))

    def _on_leave(self):
        self._hover = None
        self.app.panel.clear_hover()

    def _on_press(self, x, y):
        if self.work is None or self._busy:
            return
        if self.mode == "Điểm":
            self._pick_point(x, y, commit=False, palette=False)
        elif self.mode == "Đũa thần":
            self._last = ("wand", x, y)
            self._run(lambda img=self.work, tol=int(self.sl_t.get()), k=self.app.settings.k: ce.analyze_wand(img, x, y, tol, k),
                      "Đũa thần", marker=(x, y))

    def _on_drag(self, x, y):
        if self.work is None or self._busy or self.mode != "Điểm":
            return
        self._pick_point(x, y, commit=False, palette=False)

    def _on_release(self, x0, y0, x1, y1):
        if self.work is None or self._busy:
            return
        if self.mode == "Điểm":
            self._last = ("point", x1, y1)
            self._pick_point(x1, y1, commit=True, palette=True)
        elif self.mode == "Vùng":
            x, y = min(x0, x1), min(y0, y1)
            w, h = abs(x1 - x0), abs(y1 - y0)
            if w < 6 or h < 6:
                self.canvas.set_selection(None)
                self.app.toast("Hãy kéo chuột để chọn vùng lớn hơn")
                return
            self._last = ("rect", x, y, w, h)
            self._run(lambda img=self.work, k=self.app.settings.k: ce.analyze_rect(img, (x, y, w, h), k), "Vùng chọn")

    # ------------------------------------------------------------------ phân tích
    def _pick_point(self, x, y, commit: bool, palette: bool):
        if self._overlay_on:
            self._show_clean()
        res = ce.analyze_point(self.work, x, y, int(self.sl_r.get()), self.app.settings.k, with_palette=palette)
        self.result = res
        self.canvas.set_marker(x, y, res.primary.hex)
        if palette:
            self.app.panel.show_result(res, source=f"{self.img_name} · điểm ({x},{y})", commit=commit)
        else:
            self.app.panel.show_info(res.primary)
        self._set_status(f"{res.method}  ·  {res.elapsed_ms:.1f} ms" + (f"  ·  {self.wb_text()}" if self.wb_gain is not None else ""))

    def auto_detect(self):
        if self.work is None:
            self.app.toast("Hãy mở một ảnh trước")
            return
        if self._busy:
            return
        self._last = ("auto",)
        self._run(lambda img=self.work, k=self.app.settings.k: ce.analyze_auto(img, k), "Tự động")

    def _run(self, fn, label, marker=None):
        self._generation += 1
        generation = self._generation
        self._busy = True
        self._set_status(f"⏳ Đang phân tích ({label})…")
        self.canvas.configure(cursor="watch")

        def done(res, exc):
            if generation != self._generation:
                return
            self._busy = False
            self.canvas.configure(cursor="crosshair")
            if exc is not None:
                self.canvas.set_selection(None)
                self._set_status("")
                self.app.toast(f"Không phân tích được: {exc}")
                return
            self.result = res
            self.canvas.set_selection(None)
            if res.mask is not None:
                disp = ce.overlay_mask(self.work, res.mask)
                self._overlay_on = True
                self.canvas.set_image(cv2.cvtColor(disp, cv2.COLOR_BGR2RGB), keep_view=True)
            if marker is not None:
                self.canvas.set_marker(marker[0], marker[1], res.primary.hex)
            else:
                self.canvas.clear_marker()
            if self.app.current_page == "image":
                self.app.panel.show_result(res, source=f"{self.img_name} · {label}", commit=True)
            extra = f"  ·  {res.note}" if res.note else ""
            wb = f"  ·  {self.wb_text()}" if self.wb_gain is not None else ""
            self._set_status(f"{res.method}  ·  {res.pixel_count:,} px  ·  {res.elapsed_ms:.0f} ms{extra}{wb}")

        self.app.run_async(fn, done)

    def rerun(self):
        """Phân tích lại thao tác gần nhất (dùng khi đổi số màu chủ đạo)."""
        if self.work is None or self._last is None or self._busy:
            return
        kind, *a = self._last
        k = self.app.settings.k
        if kind == "point":
            self._pick_point(a[0], a[1], commit=False, palette=True)
        elif kind == "rect":
            self._run(lambda img=self.work: ce.analyze_rect(img, tuple(a), k), "Vùng chọn")
        elif kind == "wand":
            self._run(lambda img=self.work, tol=int(self.sl_t.get()): ce.analyze_wand(img, a[0], a[1], tol, k), "Đũa thần",
                      marker=(a[0], a[1]))
        elif kind == "auto":
            self._run(lambda img=self.work: ce.analyze_auto(img, k), "Tự động")

    def reset_selection(self):
        if self.work is None:
            return
        self._generation += 1
        self._busy = False
        self.canvas.configure(cursor="crosshair")
        self._last = None
        self.result = None
        self._show_clean()
        self.canvas.clear_marker()
        self.canvas.set_selection(None)
        self.app.panel.show_empty()
        self._set_status(f"{self.img_name}  ·  đã đặt lại vùng chọn")

    # ------------------------------------------------------------------ nhận ảnh từ camera
    def load_capture(self, frame_bgr: np.ndarray):
        self.set_image(frame_bgr.copy(), "Camera " + time.strftime("%H:%M:%S"))
