"""Trang 2: nhận diện màu sắc thời gian thực qua camera."""
from __future__ import annotations

import time
from tkinter import filedialog, messagebox
import tkinter as tk

import cv2
import customtkinter as ctk
import numpy as np
from PIL import Image, ImageTk

from core import color_engine as ce
from core.camera import CameraStream
from . import theme

CAMERAS = [f"Camera {i}" for i in range(4)]


class CameraPage(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.stream: CameraStream | None = None
        self.running = False
        self.opening = False
        self.frozen = False
        self.frame: np.ndarray | None = None      # khung hình hiển thị gần nhất (BGR, đã lật nếu bật)
        self.nx, self.ny = 0.5, 0.5               # vị trí ô lấy mẫu (chuẩn hoá 0-1)
        self._ema = None
        self._info = None
        self._palette = None
        self._t_an = 0.0
        self._t_pal = 0.0
        self._t_fps = time.time()
        self._frames = 0
        self._tick_id = None
        self._photo = None
        self._disp = (0, 0, 1.0)                  # (x0, y0, scale) khung hình trên canvas

        self.grid_rowconfigure(2, weight=1)
        self.grid_columnconfigure(0, weight=1)
        self._build_toolbar()
        self._build_view()
        self._build_status()

    # ------------------------------------------------------------------ UI
    def _build_toolbar(self):
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=0, column=0, sticky="ew", padx=20, pady=(18, 8))
        ctk.CTkLabel(bar, text="Nhận diện màu qua camera", font=theme.font(22, "bold"),
                     text_color=theme.TEXT).pack(side="left")
        self.lbl_fps = ctk.CTkLabel(bar, text="", font=theme.font(12, mono=True), text_color=theme.MUTED)
        self.lbl_fps.pack(side="right")

        tools = ctk.CTkFrame(self, fg_color=theme.SURFACE, corner_radius=14, border_width=1,
                             border_color=theme.BORDER)
        tools.grid(row=1, column=0, sticky="ew", padx=20, pady=(0, 10))

        self.cam_var = ctk.StringVar(value=CAMERAS[0])
        ctk.CTkOptionMenu(tools, values=CAMERAS, variable=self.cam_var, width=118, height=34,
                          font=theme.font(13), dropdown_font=theme.font(13), fg_color=theme.SURFACE2,
                          button_color=theme.SURFACE2, button_hover_color=theme.BORDER,
                          text_color=theme.TEXT).pack(side="left", padx=(14, 8), pady=12)

        self.btn_power = ctk.CTkButton(tools, text="▶  Bật camera", width=140, height=36, corner_radius=10,
                                       font=theme.font(13, "bold"), fg_color=theme.ACCENT,
                                       hover_color=theme.ACCENT_HOVER, text_color="#FFFFFF",
                                       command=self.toggle_camera)
        self.btn_power.pack(side="left", padx=(0, 8))

        self.btn_freeze = ctk.CTkButton(tools, text="⏸  Đóng băng", width=118, height=36, corner_radius=10,
                                        font=theme.font(13, "bold"), fg_color=theme.SURFACE, border_width=1,
                                        border_color=theme.BORDER, hover_color=theme.BORDER,
                                        text_color=theme.TEXT, command=self.toggle_freeze, state="disabled")
        self.btn_freeze.pack(side="left", padx=(0, 8))

        self.btn_cap = ctk.CTkButton(tools, text="📸  Chụp & phân tích sâu", width=186, height=36,
                                     corner_radius=10, font=theme.font(13, "bold"), fg_color=theme.SURFACE,
                                     border_width=1, border_color=theme.BORDER, hover_color=theme.BORDER,
                                     text_color=theme.TEXT, command=self.capture, state="disabled")
        self.btn_cap.pack(side="left", padx=(0, 8))

        self.btn_save = ctk.CTkButton(tools, text="💾", width=40, height=36, corner_radius=10,
                                      font=theme.font(14), fg_color=theme.SURFACE, border_width=1,
                                      border_color=theme.BORDER, hover_color=theme.BORDER,
                                      text_color=theme.TEXT, command=self.save_frame, state="disabled")
        self.btn_save.pack(side="left", padx=(0, 14))

        self.sw_mirror = ctk.CTkSwitch(tools, text="Lật gương", font=theme.font(12), text_color=theme.TEXT,
                                       progress_color=theme.ACCENT, width=40)
        self.sw_mirror.pack(side="right", padx=(8, 16))

        self.lbl_size = ctk.CTkLabel(tools, text="Ô lấy mẫu: 20 px", font=theme.font(12),
                                     text_color=theme.MUTED, width=104, anchor="e")
        self.lbl_size.pack(side="right", padx=(0, 4))
        self.sl_size = ctk.CTkSlider(tools, from_=3, to=80, number_of_steps=77, width=130,
                                     button_color=theme.ACCENT, progress_color=theme.ACCENT,
                                     command=self._on_size)
        self.sl_size.set(20)
        self.sl_size.pack(side="right", padx=(0, 4))

    def _build_view(self):
        holder = ctk.CTkFrame(self, fg_color=theme.CANVAS_BG, corner_radius=16, border_width=1,
                              border_color=theme.BORDER)
        holder.grid(row=2, column=0, sticky="nsew", padx=20, pady=(0, 8))
        holder.grid_rowconfigure(0, weight=1)
        holder.grid_columnconfigure(0, weight=1)
        self.cv = tk.Canvas(holder, bg=theme.pick(theme.CANVAS_BG), highlightthickness=0, bd=0,
                            cursor="crosshair")
        self.cv.grid(row=0, column=0, sticky="nsew", padx=2, pady=2)
        self.cv.bind("<Button-1>", self._on_click)
        self.cv.bind("<B1-Motion>", self._on_click)
        self.cv.bind("<Configure>", lambda e: self._render_idle())

        self.empty = ctk.CTkFrame(holder, fg_color="transparent")
        self.empty.place(relx=0.5, rely=0.5, anchor="center")
        ctk.CTkLabel(self.empty, text="📷", font=ctk.CTkFont(size=56)).pack()
        ctk.CTkLabel(self.empty, text="Camera đang tắt", font=theme.font(20, "bold"),
                     text_color=theme.TEXT).pack(pady=(6, 2))
        ctk.CTkLabel(self.empty, text="Bật camera, đưa vật thể vào ô vuông giữa khung hình để đọc màu ngay lập tức",
                     font=theme.font(13), text_color=theme.MUTED).pack()

    def _build_status(self):
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=3, column=0, sticky="ew", padx=24, pady=(0, 12))
        self.lbl_status = ctk.CTkLabel(bar, text="", font=theme.font(12), text_color=theme.MUTED, anchor="w")
        self.lbl_status.pack(side="left")
        ctk.CTkLabel(bar, text="Nhấp / kéo trên hình để di chuyển ô lấy mẫu  ·  Mẹo: dùng ánh sáng đều, tránh chói",
                     font=theme.font(12), text_color=theme.MUTED, anchor="e").pack(side="right")

    def _on_size(self, v):
        self.lbl_size.configure(text=f"Ô lấy mẫu: {int(v)} px")
        if self.frozen:
            self._analyze(force_palette=True)
        self._render_idle()

    # ------------------------------------------------------------------ bật / tắt camera
    def toggle_camera(self):
        if self.opening:
            return
        if self.running:
            self.stop_camera()
        else:
            self.start_camera()

    def start_camera(self):
        idx = int(self.cam_var.get().split()[-1])
        self.opening = True
        self.btn_power.configure(text="⏳  Đang mở…", state="disabled")
        self.lbl_status.configure(text=f"Đang mở {self.cam_var.get()}…")
        stream = CameraStream(idx)

        def done(ok, exc):
            self.opening = False
            self.btn_power.configure(state="normal")
            if exc is not None or not ok:
                self.btn_power.configure(text="▶  Bật camera")
                self.lbl_status.configure(text="")
                messagebox.showwarning(
                    "Không mở được camera",
                    "Không thể truy cập camera. Hãy kiểm tra:\n"
                    "• Camera đã cắm / không bị ứng dụng khác chiếm dụng\n"
                    "• Đã cấp quyền camera cho Python / VS Code trong hệ điều hành\n"
                    "• Thử chọn Camera 1, 2… trong danh sách")
                return
            if self.app.current_page != "camera":  # người dùng đã chuyển trang trong lúc mở camera
                stream.stop()
                self.btn_power.configure(text="▶  Bật camera")
                return
            self.stream = stream
            self.running = True
            self.frozen = False
            self._ema = None
            self.empty.place_forget()
            self.btn_power.configure(text="⏹  Tắt camera", fg_color=theme.DANGER, hover_color=theme.DANGER_HOVER)
            for b in (self.btn_freeze, self.btn_cap, self.btn_save):
                b.configure(state="normal")
            w, h = stream.resolution()
            self.lbl_status.configure(text=f"{self.cam_var.get()}  ·  {w}×{h}")
            self._tick()

        self.app.run_async(stream.open, done)

    def stop_camera(self):
        self.running = False
        self.frozen = False
        if self._tick_id is not None:
            try:
                self.after_cancel(self._tick_id)
            except Exception:  # noqa: BLE001
                pass
            self._tick_id = None
        if self.stream is not None:
            self.stream.stop()
            self.stream = None
        self.btn_power.configure(text="▶  Bật camera", fg_color=theme.ACCENT, hover_color=theme.ACCENT_HOVER)
        self.btn_freeze.configure(text="⏸  Đóng băng", state="disabled")
        for b in (self.btn_cap, self.btn_save):
            b.configure(state="disabled")
        self.cv.delete("all")
        self.frame = None
        self.empty.place(relx=0.5, rely=0.5, anchor="center")
        self.lbl_fps.configure(text="")
        self.lbl_status.configure(text="Camera đã tắt")

    def toggle_freeze(self):
        if not self.running:
            return
        self.frozen = not self.frozen
        self.btn_freeze.configure(text="▶  Tiếp tục" if self.frozen else "⏸  Đóng băng")
        if self.frozen:
            self._analyze(force_palette=True)
            if self._info is not None:
                self.app.panel.add_history(self._info, "Camera (đóng băng)")
            self.lbl_status.configure(text="Đã đóng băng khung hình - nhấp để đo màu tại điểm khác")
        else:
            self._ema = None

    def on_leave(self):
        """Gọi khi chuyển sang trang khác: nhả camera để không chiếm tài nguyên."""
        if self.running:
            self.stop_camera()

    # ------------------------------------------------------------------ vòng lặp khung hình
    def _tick(self):
        if not self.running or self.stream is None:
            return
        if not self.frozen:
            raw = self.stream.read()
            if raw is not None:
                if self.sw_mirror.get():
                    raw = cv2.flip(raw, 1)
                if self.app.settings.wb:
                    raw = ce.gray_world(raw)
                self.frame = raw
                self._frames += 1
                now = time.time()
                if now - self._t_an >= 0.12:
                    self._t_an = now
                    self._analyze(force_palette=(now - self._t_pal >= 0.5))
                if now - self._t_fps >= 1.0:
                    self.lbl_fps.configure(text=f"{self._frames / (now - self._t_fps):.0f} FPS")
                    self._frames, self._t_fps = 0, now
        self._render()
        self._tick_id = self.after(15, self._tick)

    def _half(self) -> int:
        return int(self.sl_size.get())

    def _analyze(self, force_palette: bool = False):
        f = self.frame
        if f is None:
            return
        h, w = f.shape[:2]
        cx, cy = int(self.nx * w), int(self.ny * h)
        rgb, _ = ce.sample_patch(f, cx, cy, self._half())
        # làm mượt theo thời gian để số liệu không nhấp nháy
        self._ema = rgb if (self._ema is None or self.frozen) else 0.6 * self._ema + 0.4 * rgb
        self._info = ce.make_color_info(self._ema, 100.0)
        pal = None
        if force_palette:
            self._t_pal = time.time()
            res = ce.analyze_box(f, cx, cy, self._half(), k=self.app.settings.k)
            pal = res.palette
        self.app.panel.show_info(self._info, pal)

    def _on_click(self, e):
        if self.frame is None:
            return
        x0, y0, s = self._disp
        h, w = self.frame.shape[:2]
        fx, fy = (e.x - x0) / s, (e.y - y0) / s
        self.nx = float(min(max(fx / w, 0.02), 0.98))
        self.ny = float(min(max(fy / h, 0.02), 0.98))
        self._ema = None
        if self.frozen:
            self._analyze(force_palette=True)
        self._render_idle()

    # ------------------------------------------------------------------ vẽ
    def _render_idle(self):
        if self.running and self.frozen:
            self._render()

    def _render(self):
        f = self.frame
        if f is None:
            return
        cw, ch = self.cv.winfo_width(), self.cv.winfo_height()
        if cw < 10 or ch < 10:
            return
        h, w = f.shape[:2]
        s = min(cw / w, ch / h)
        dw, dh = max(1, int(w * s)), max(1, int(h * s))
        x0, y0 = (cw - dw) // 2, (ch - dh) // 2
        self._disp = (x0, y0, s)
        small = cv2.resize(f, (dw, dh), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR)
        self._photo = ImageTk.PhotoImage(Image.fromarray(cv2.cvtColor(small, cv2.COLOR_BGR2RGB)))
        self.cv.delete("all")
        self.cv.create_image(x0, y0, anchor="nw", image=self._photo)
        self._render_reticle(x0, y0, s, w, h)

    def _render_reticle(self, x0, y0, s, w, h):
        cx, cy = x0 + self.nx * w * s, y0 + self.ny * h * s
        half = max(6, self._half() * s)
        l, t, r, b = cx - half, cy - half, cx + half, cy + half
        corner = min(16, half * 0.6)
        for col, wd in (("#000000", 4), ("#FFFFFF", 2)):
            self.cv.create_rectangle(l, t, r, b, outline=col, width=1 if wd == 2 else 3)
            for (px, py, dx, dy) in ((l, t, 1, 1), (r, t, -1, 1), (l, b, 1, -1), (r, b, -1, -1)):
                self.cv.create_line(px, py, px + dx * corner, py, fill=col, width=wd)
                self.cv.create_line(px, py, px, py + dy * corner, fill=col, width=wd)
            self.cv.create_line(cx - 6, cy, cx + 6, cy, fill=col, width=1 if wd == 2 else 3)
            self.cv.create_line(cx, cy - 6, cx, cy + 6, fill=col, width=1 if wd == 2 else 3)

        info = self._info
        if info is not None:
            text = f"{info.name_vi}  {info.hex}"
            lw = 11 * len(text) * 0.62 + 36
            lx0 = min(max(cx - lw / 2, 6), self.cv.winfo_width() - lw - 6)
            ly0 = min(b + 12, self.cv.winfo_height() - 40)
            self.cv.create_rectangle(lx0, ly0, lx0 + lw, ly0 + 28, fill="#0D0F15", outline="#FFFFFF", width=1)
            self.cv.create_rectangle(lx0 + 5, ly0 + 5, lx0 + 23, ly0 + 23, fill=info.hex, outline="#FFFFFF")
            self.cv.create_text(lx0 + 30, ly0 + 14, text=text, anchor="w", fill="#FFFFFF",
                                font=(theme.FONT, 11, "bold"))

    # ------------------------------------------------------------------ chụp / lưu
    def capture(self):
        if self.frame is None:
            return
        frame = self.frame.copy()
        self.app.open_image_with_frame(frame)

    def save_frame(self):
        if self.frame is None:
            return
        path = filedialog.asksaveasfilename(defaultextension=".png", initialfile=time.strftime("camera_%Y%m%d_%H%M%S.png"),
                                            filetypes=[("PNG", "*.png"), ("JPEG", "*.jpg")])
        if not path:
            return
        ok, buf = cv2.imencode("." + path.rsplit(".", 1)[-1].lower().replace("jpeg", "jpg"), self.frame)
        if ok:
            buf.tofile(path)  # hỗ trợ đường dẫn Unicode
            self.app.toast("Đã lưu ảnh")
