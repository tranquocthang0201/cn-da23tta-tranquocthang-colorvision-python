"""Cửa sổ chính của ứng dụng ColorVision."""
from __future__ import annotations

import queue
import threading
from dataclasses import dataclass

import customtkinter as ctk

from . import theme
from .camera_page import CameraPage
from .image_page import ImagePage
from .result_panel import ResultPanel
from .widgets import LogoMark

APP_TITLE = "ColorVision — Nhận diện màu sắc vật thể"


@dataclass
class Settings:
    wb: bool = False   # cân bằng trắng Gray-World
    k: int = 5         # số màu chủ đạo


class App(ctk.CTk):
    def __init__(self):
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")
        super().__init__(fg_color=theme.BG)
        self.title(APP_TITLE)
        self.settings = Settings()
        self.current_page = "image"
        self._q: queue.Queue = queue.Queue()
        self._toast_job = None

        w, h = 1440, 880
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        w, h = min(w, sw - 60), min(h, sh - 90)
        self.geometry(f"{w}x{h}+{max(0, (sw - w) // 2)}+{max(0, (sh - h) // 2 - 20)}")
        self.minsize(1180, 700)

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self._build_sidebar()
        self.center = ctk.CTkFrame(self, fg_color="transparent", corner_radius=0)
        self.center.grid(row=0, column=1, sticky="nsew")
        self.center.grid_rowconfigure(0, weight=1)
        self.center.grid_columnconfigure(0, weight=1)

        self.panel = ResultPanel(self, self)
        self.panel.grid(row=0, column=2, sticky="ns")

        self.pages = {
            "image": ImagePage(self.center, self),
            "camera": CameraPage(self.center, self),
        }
        for p in self.pages.values():
            p.grid(row=0, column=0, sticky="nsew")
        self.show_page("image")

        self.toast_label = ctk.CTkLabel(self, text="", font=theme.font(13, "bold"), text_color="#FFFFFF",
                                        fg_color="#2B3150", corner_radius=18, height=36)

        self.bind("<Control-o>", lambda e: self.pages["image"].open_dialog() if self.current_page == "image" else None)
        self.bind("<Control-v>", lambda e: self._paste())
        self.bind("<Key-f>", lambda e: self.pages["image"].canvas.fit() if self.current_page == "image" else None)
        self.bind("<Escape>", lambda e: self.pages["image"].reset_selection() if self.current_page == "image" else None)
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.after(30, self._poll)

    # ------------------------------------------------------------------ thanh bên
    def _build_sidebar(self):
        sb = ctk.CTkFrame(self, fg_color=theme.SIDEBAR, corner_radius=0, width=236)
        sb.grid(row=0, column=0, sticky="ns")
        sb.grid_propagate(False)
        sb.pack_propagate(False)

        brand = ctk.CTkFrame(sb, fg_color="transparent")
        brand.pack(fill="x", padx=20, pady=(24, 22))
        self.logo = LogoMark(brand, 38, bg=theme.pick(theme.SIDEBAR))
        self.logo.pack(side="left")
        txt = ctk.CTkFrame(brand, fg_color="transparent")
        txt.pack(side="left", padx=12)
        ctk.CTkLabel(txt, text="ColorVision", font=theme.font(20, "bold"), text_color=theme.TEXT,
                     anchor="w").pack(fill="x")
        ctk.CTkLabel(txt, text="Nhận diện màu sắc", font=theme.font(12), text_color=theme.MUTED,
                     anchor="w").pack(fill="x")

        ctk.CTkLabel(sb, text="CHỨC NĂNG", font=theme.font(11, "bold"), text_color=theme.MUTED,
                     anchor="w").pack(fill="x", padx=24, pady=(0, 6))
        self.nav = {}
        for key, label in (("image", "🖼   Nhận diện từ ảnh"), ("camera", "📷   Nhận diện từ camera"), ("studio", "🔬   Phân tích nâng cao")):
            b = ctk.CTkButton(sb, text=label, anchor="w", height=44, corner_radius=12, font=theme.font(14, "bold"),
                              fg_color="transparent", hover_color=theme.ACCENT_SOFT, text_color=theme.TEXT,
                              command=lambda k=key: self.show_page(k))
            b.pack(fill="x", padx=14, pady=2)
            self.nav[key] = b

        # ----- Cài đặt
        bottom = ctk.CTkFrame(sb, fg_color="transparent")
        bottom.pack(side="bottom", fill="x", padx=20, pady=(0, 20))

        ctk.CTkLabel(bottom, text="Số màu chủ đạo", font=theme.font(12, "bold"), text_color=theme.MUTED,
                     anchor="w").pack(fill="x", pady=(0, 6))
        self.seg_k = ctk.CTkSegmentedButton(bottom, values=["3", "4", "5", "6"], command=self._on_k,
                                            font=theme.font(12, "bold"), height=30,
                                            selected_color=theme.ACCENT, selected_hover_color=theme.ACCENT_HOVER,
                                            unselected_color=theme.SURFACE2, unselected_hover_color=theme.BORDER,
                                            text_color=theme.TEXT)
        self.seg_k.pack(fill="x")
        self.seg_k.set(str(self.settings.k))

        self.sw_wb = ctk.CTkSwitch(bottom, text="Cân bằng trắng tự động", font=theme.font(13),
                                   text_color=theme.TEXT, progress_color=theme.ACCENT, command=self._on_wb)
        self.sw_wb.pack(fill="x", pady=(16, 2))
        ctk.CTkLabel(bottom, text="Gray-World: hiệu chỉnh ám màu khi đèn quá vàng/xanh. Tắt nếu cảnh bị chi phối bởi một màu.",
                     font=theme.font(11), text_color=theme.MUTED, anchor="w", justify="left",
                     wraplength=190).pack(fill="x", pady=(0, 12))

        self.sw_theme = ctk.CTkSwitch(bottom, text="Giao diện sáng", font=theme.font(13), text_color=theme.TEXT,
                                      progress_color=theme.ACCENT, command=self._on_theme)
        self.sw_theme.pack(fill="x", pady=(0, 14))

        ctk.CTkLabel(bottom, text="Đồ án chuyên ngành · CNTT\nPython · OpenCV · Pillow · CustomTkinter",
                     font=theme.font(11), text_color=theme.MUTED, anchor="w", justify="left").pack(fill="x")

    # ------------------------------------------------------------------ điều hướng
    def show_page(self, key: str):
        prev = self.current_page
        if prev == "camera" and key != "camera":
            self.pages["camera"].on_leave()
        self.current_page = key
        if key == "studio":
            if key not in self.pages:
                from .studio_page import StudioPage
                self.pages[key] = StudioPage(self.center, self)
                self.pages[key].grid(row=0, column=0, sticky="nsew")
            self.panel.grid_remove()
        else:
            self.panel.grid()
        self.pages[key].tkraise()
        if key == "image":
            self.panel.show_empty()
            if self.pages["image"].result is not None:
                self.panel.show_result(self.pages["image"].result, commit=False)

        for k, b in self.nav.items():
            active = k == key
            b.configure(fg_color=theme.ACCENT_SOFT if active else "transparent",
                        text_color=theme.ACCENT if active else theme.TEXT)
        if key == "camera":
            self.panel.show_empty()
            self.panel.clear_hover()

    def open_image_with_frame(self, frame_bgr):
        """Chuyển khung hình camera sang trang ảnh để phân tích sâu (vùng, đũa thần, tự động)."""
        self.show_page("image")
        self.pages["image"].load_capture(frame_bgr)
        self.toast("Đã chuyển khung hình sang trang phân tích ảnh")

    # ------------------------------------------------------------------ cài đặt
    def _on_k(self, v):
        self.settings.k = int(v)
        if self.current_page == "image":
            self.pages["image"].rerun()
        if "studio" in self.pages and not self.pages["studio"].busy:
            self.pages["studio"].palette = None
            self.pages["studio"].refresh_palette()
            self.pages["studio"].refresh_report()
        self.toast(f"Bảng màu chủ đạo: tối đa {int(v)} màu")

    def _on_wb(self):
        self.settings.wb = bool(self.sw_wb.get())
        ip = self.pages["image"]
        ip.on_settings_changed()
        if self.settings.wb:
            msg = "Đã bật cân bằng trắng"
            if ip.wb_gain is not None:
                msg += "  (" + ip.wb_text().replace("Cân bằng trắng: ", "") + ")"
            self.toast(msg)
        else:
            self.toast("Đã tắt cân bằng trắng")

    def _on_theme(self):
        ctk.set_appearance_mode("light" if self.sw_theme.get() else "dark")
        self.pages["image"].canvas.set_theme()
        self.pages["camera"].cv.configure(bg=theme.pick(theme.CANVAS_BG))
        self.pages["image"].canvas.redraw()
        self.panel.loupe.configure(bg=theme.pick(theme.CANVAS_BG))
        self.logo.configure(bg=theme.pick(theme.SIDEBAR))
        if "studio" in self.pages:
            for canvas in (self.pages["studio"].before, self.pages["studio"].after, self.pages["studio"].mask_canvas, self.pages["studio"].map_canvas, *self.pages["studio"].compare_canvases):
                canvas.set_theme()

    def _paste(self):
        if self.current_page == "image":
            self.pages["image"].paste_image()

    # ------------------------------------------------------------------ luồng nền
    def run_async(self, fn, done):
        """Chạy fn() ở luồng nền; gọi done(kết_quả, ngoại_lệ) ở luồng giao diện."""
        def work():
            try:
                self._q.put((done, fn(), None))
            except Exception as e:  # noqa: BLE001
                self._q.put((done, None, e))
        threading.Thread(target=work, daemon=True).start()

    def _poll(self):
        try:
            while True:
                done, res, exc = self._q.get_nowait()
                done(res, exc)
        except queue.Empty:
            pass
        self.after(30, self._poll)

    # ------------------------------------------------------------------ thông báo nhanh
    def toast(self, text: str, ms: int = 1800):
        if self._toast_job is not None:
            self.after_cancel(self._toast_job)
        self.toast_label.configure(text=f"  {text}  ")
        self.toast_label.place(relx=0.5, rely=0.955, anchor="center")
        self.toast_label.lift()
        self._toast_job = self.after(ms, self.toast_label.place_forget)

    def _on_close(self):
        try:
            self.pages["camera"].on_leave()
        finally:
            self.destroy()
