"""Bảng kết quả bên phải: kính lúp, thẻ màu lớn, các mã màu, bảng màu chủ đạo, lịch sử."""
from __future__ import annotations

import csv
import time
from tkinter import filedialog, messagebox

import customtkinter as ctk

from core.color_engine import ColorInfo, best_text_color
from . import theme
from .widgets import Loupe

MAX_HISTORY = 24


class ResultPanel(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color=theme.SIDEBAR, corner_radius=0, width=380)
        self.app = app
        self.grid_propagate(False)
        self.pack_propagate(False)

        self._cur_hex = None
        self._cur_info: ColorInfo | None = None
        self._palette: list[ColorInfo] = []
        self._pal_rows: list[dict] = []
        self.history: list[dict] = []

        head = ctk.CTkFrame(self, fg_color="transparent")
        head.pack(fill="x", padx=18, pady=(16, 6))
        ctk.CTkLabel(head, text="Kết quả phân tích", font=theme.font(16, "bold"),
                     text_color=theme.TEXT).pack(side="left")
        self.btn_copy_all = ctk.CTkButton(head, text="Sao chép tất cả", width=118, height=28, corner_radius=8,
                                          font=theme.font(12), fg_color=theme.ACCENT_SOFT,
                                          hover_color=theme.BORDER, text_color=theme.ACCENT,
                                          command=self.copy_all)
        self.btn_copy_all.pack(side="right")

        self.body = ctk.CTkScrollableFrame(self, fg_color="transparent", corner_radius=0)
        self.body.pack(fill="both", expand=True, padx=(8, 4), pady=(0, 8))

        self._build_loupe()
        self._build_swatch()
        self._build_values()
        self._build_palette()
        self._build_history()
        self.show_empty()

    # ------------------------------------------------------------------ dựng UI
    def _card(self, title: str | None = None, pad_top: int = 10):
        card = ctk.CTkFrame(self.body, fg_color=theme.SURFACE2, corner_radius=14)
        card.pack(fill="x", padx=8, pady=(pad_top, 0))
        if title:
            ctk.CTkLabel(card, text=title.upper(), font=theme.font(11, "bold"), text_color=theme.MUTED,
                         anchor="w").pack(fill="x", padx=14, pady=(10, 4))
        return card

    def _build_loupe(self):
        card = self._card("Kính lúp điểm ảnh", pad_top=2)
        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=14, pady=(0, 12))
        self.loupe = Loupe(row, size=118, cells=11)
        self.loupe.pack(side="left")
        info = ctk.CTkFrame(row, fg_color="transparent")
        info.pack(side="left", fill="both", expand=True, padx=(12, 0))
        self.hover_chip = ctk.CTkFrame(info, fg_color="#444444", corner_radius=8, height=34)
        self.hover_chip.pack(fill="x")
        self.hover_hex = ctk.CTkLabel(self.hover_chip, text="—", font=theme.font(14, "bold", mono=True))
        self.hover_hex.pack(expand=True, pady=5)
        self.hover_pos = ctk.CTkLabel(info, text="Vị trí: —", font=theme.font(12), text_color=theme.MUTED,
                                      anchor="w")
        self.hover_pos.pack(fill="x", pady=(8, 0))
        self.hover_rgb = ctk.CTkLabel(info, text="RGB: —", font=theme.font(12, mono=True),
                                      text_color=theme.TEXT, anchor="w")
        self.hover_rgb.pack(fill="x", pady=(2, 0))

    def _build_swatch(self):
        self.swatch = ctk.CTkFrame(self.body, fg_color="#808080", corner_radius=16, height=132)
        self.swatch.pack(fill="x", padx=8, pady=(10, 0))
        self.swatch.pack_propagate(False)
        inner = ctk.CTkFrame(self.swatch, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=18, pady=14)
        self.lbl_name = ctk.CTkLabel(inner, text="Chưa có kết quả", font=theme.font(22, "bold"), anchor="w")
        self.lbl_name.pack(fill="x")
        self.lbl_name_en = ctk.CTkLabel(inner, text="Nhấp vào ảnh để bắt đầu", font=theme.font(13), anchor="w")
        self.lbl_name_en.pack(fill="x")
        self.lbl_hex = ctk.CTkLabel(inner, text="#------", font=theme.font(30, "bold", mono=True), anchor="w")
        self.lbl_hex.pack(fill="x", side="bottom")

    def _build_values(self):
        card = self._card("Mã màu chi tiết")
        self.rows = {}
        for key, label in (("hex", "HEX"), ("rgb", "RGB"), ("hsv", "HSV"), ("hsl", "HSL"),
                           ("cmyk", "CMYK"), ("lab", "CIE Lab")):
            r = ctk.CTkFrame(card, fg_color="transparent")
            r.pack(fill="x", padx=14, pady=2)
            ctk.CTkLabel(r, text=label, width=52, anchor="w", font=theme.font(12, "bold"),
                         text_color=theme.MUTED).pack(side="left")
            val = ctk.CTkLabel(r, text="—", anchor="w", font=theme.font(14, mono=True), text_color=theme.TEXT)
            val.pack(side="left", fill="x", expand=True)
            btn = ctk.CTkButton(r, text="Chép", width=46, height=26, corner_radius=7, font=theme.font(11),
                                fg_color="transparent", hover_color=theme.BORDER, text_color=theme.MUTED,
                                command=lambda k=key: self.copy_value(k))
            btn.pack(side="right")
            self.rows[key] = val
        self.lbl_meta = ctk.CTkLabel(card, text="", anchor="w", justify="left", wraplength=320,
                                     font=theme.font(12), text_color=theme.MUTED)
        self.lbl_meta.pack(fill="x", padx=14, pady=(6, 12))

    def _build_palette(self):
        self.pal_card = self._card("Bảng màu chủ đạo")
        self.pal_holder = ctk.CTkFrame(self.pal_card, fg_color="transparent")
        self.pal_holder.pack(fill="x", padx=10, pady=(0, 10))

    def _build_history(self):
        card = self._card("Lịch sử chọn màu")
        top = ctk.CTkFrame(card, fg_color="transparent")
        top.pack(fill="x", padx=14, pady=(0, 6))
        ctk.CTkButton(top, text="Xuất CSV", width=84, height=26, corner_radius=8, font=theme.font(12),
                      fg_color=theme.ACCENT_SOFT, hover_color=theme.BORDER, text_color=theme.ACCENT,
                      command=self.export_csv).pack(side="left")
        ctk.CTkButton(top, text="Xoá", width=56, height=26, corner_radius=8, font=theme.font(12),
                      fg_color="transparent", hover_color=theme.BORDER, text_color=theme.MUTED,
                      command=self.clear_history).pack(side="left", padx=6)
        self.hist_holder = ctk.CTkFrame(card, fg_color="transparent")
        self.hist_holder.pack(fill="x", padx=12, pady=(0, 12))
        self.hist_empty = ctk.CTkLabel(self.hist_holder, text="Các màu bạn đã chọn sẽ hiện ở đây.",
                                       font=theme.font(12), text_color=theme.MUTED, anchor="w")
        self.hist_empty.grid(row=0, column=0, sticky="w", padx=2)

    # ------------------------------------------------------------------ hiển thị
    def show_empty(self):
        self._cur_hex = None
        self._cur_info = None
        self.swatch.configure(fg_color=theme.SURFACE2)
        self.lbl_name.configure(text="Chưa có kết quả", text_color=theme.TEXT)
        self.lbl_name_en.configure(text="Nhấp vào ảnh để bắt đầu", text_color=theme.MUTED)
        self.lbl_hex.configure(text="#------", text_color=theme.MUTED)
        for v in self.rows.values():
            v.configure(text="—")
        self.lbl_meta.configure(text="")
        self._set_palette([])

    def show_info(self, info: ColorInfo, palette: list[ColorInfo] | None = None, force: bool = False):
        if palette is not None:
            self._set_palette(palette)
        if not force and info.hex == self._cur_hex:
            return
        self._cur_hex = info.hex
        self._cur_info = info
        fg = best_text_color(info.rgb)
        self.swatch.configure(fg_color=info.hex)
        self.lbl_name.configure(text=info.name_vi, text_color=fg)
        self.lbl_name_en.configure(text=f"{info.name_en}  ·  nhóm {info.family}", text_color=fg)
        self.lbl_hex.configure(text=info.hex, text_color=fg)
        self.rows["hex"].configure(text=info.hex)
        self.rows["rgb"].configure(text=info.rgb_text)
        self.rows["hsv"].configure(text=info.hsv_text)
        self.rows["hsl"].configure(text=info.hsl_text)
        self.rows["cmyk"].configure(text=info.cmyk_text)
        self.rows["lab"].configure(text=info.lab_text)
        quality = "rất khớp" if info.delta_e < 2 else "khớp" if info.delta_e < 6 else "gần đúng"
        self.lbl_meta.configure(
            text=f"Sắc độ: {info.tone}\nMàu chuẩn gần nhất: {info.name_vi} ({info.ref_hex}) · ΔE {info.delta_e:.1f} ({quality})")

    def show_result(self, res, source: str = "", commit: bool = True):
        self.show_info(res.primary, res.palette, force=True)
        if commit:
            self.add_history(res.primary, source or res.method)

    def set_hover(self, x: int, y: int, rgb: tuple[int, int, int]):
        hx = f"#{rgb[0]:02X}{rgb[1]:02X}{rgb[2]:02X}"
        self.hover_chip.configure(fg_color=hx)
        self.hover_hex.configure(text=hx, text_color=best_text_color(rgb))
        self.hover_pos.configure(text=f"Vị trí: ({x}, {y})")
        self.hover_rgb.configure(text=f"RGB: {rgb[0]}, {rgb[1]}, {rgb[2]}")

    def clear_hover(self):
        self.hover_chip.configure(fg_color="#444444")
        self.hover_hex.configure(text="—", text_color="#FFFFFF")
        self.hover_pos.configure(text="Vị trí: —")
        self.hover_rgb.configure(text="RGB: —")
        self.loupe.clear()

    # ------------------------------------------------------------------ bảng màu
    def _set_palette(self, pal: list[ColorInfo]):
        self._palette = pal
        if len(pal) != len(self._pal_rows):
            for r in self._pal_rows:
                r["frame"].destroy()
            self._pal_rows = []
            for i, _ in enumerate(pal):
                self._pal_rows.append(self._make_pal_row(i))
        for r, c in zip(self._pal_rows, pal):
            r["chip"].configure(fg_color=c.hex)
            r["name"].configure(text=c.name_vi)
            r["hex"].configure(text=f"{c.hex}  ·  {c.rgb_text}")
            r["pct"].configure(text=f"{c.percent:.0f}%")
            r["bar"].configure(progress_color=c.hex)
            r["bar"].set(max(0.02, min(1.0, c.percent / 100)))

    def _make_pal_row(self, i: int) -> dict:
        f = ctk.CTkFrame(self.pal_holder, fg_color="transparent", corner_radius=10)
        f.pack(fill="x", pady=2)
        chip = ctk.CTkFrame(f, width=40, height=40, corner_radius=10, fg_color="#888888")
        chip.pack(side="left", padx=(4, 10), pady=4)
        chip.pack_propagate(False)
        mid = ctk.CTkFrame(f, fg_color="transparent")
        mid.pack(side="left", fill="x", expand=True)
        name = ctk.CTkLabel(mid, text="", anchor="w", font=theme.font(13, "bold"), text_color=theme.TEXT)
        name.pack(fill="x")
        hx = ctk.CTkLabel(mid, text="", anchor="w", font=theme.font(11, mono=True), text_color=theme.MUTED)
        hx.pack(fill="x")
        bar = ctk.CTkProgressBar(mid, height=5, corner_radius=3, fg_color=theme.BORDER, progress_color="#888888")
        bar.pack(fill="x", pady=(3, 4))
        pct = ctk.CTkLabel(f, text="", width=44, anchor="e", font=theme.font(13, "bold"), text_color=theme.TEXT)
        pct.pack(side="right", padx=(0, 8))

        def pick(_e=None, idx=i):
            if idx < len(self._palette):
                self.show_info(self._palette[idx], force=True)
        for w in (f, chip, mid, name, hx, pct, bar):
            w.bind("<Button-1>", pick)
        return {"frame": f, "chip": chip, "name": name, "hex": hx, "pct": pct, "bar": bar}

    # ------------------------------------------------------------------ lịch sử
    def add_history(self, info: ColorInfo, source: str):
        if self.history and self.history[0]["info"].hex == info.hex:
            return
        self.history.insert(0, {"info": info, "source": source, "time": time.strftime("%Y-%m-%d %H:%M:%S")})
        del self.history[MAX_HISTORY:]
        self._render_history()

    def _render_history(self):
        for w in self.hist_holder.winfo_children():
            w.destroy()
        if not self.history:
            ctk.CTkLabel(self.hist_holder, text="Các màu bạn đã chọn sẽ hiện ở đây.", font=theme.font(12),
                         text_color=theme.MUTED, anchor="w").grid(row=0, column=0, sticky="w", padx=2)
            return
        cols = 6
        for i, h in enumerate(self.history):
            c = h["info"]
            b = ctk.CTkButton(self.hist_holder, text="", width=46, height=34, corner_radius=8,
                              fg_color=c.hex, hover_color=c.hex, border_width=1, border_color=theme.BORDER,
                              command=lambda inf=c: self.show_info(inf, force=True))
            b.grid(row=i // cols, column=i % cols, padx=2, pady=2)

    def clear_history(self):
        self.history.clear()
        self._render_history()

    def export_csv(self):
        if not self.history:
            messagebox.showinfo("Xuất CSV", "Chưa có màu nào trong lịch sử.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".csv", initialfile="lich_su_mau.csv",
                                            filetypes=[("CSV", "*.csv")])
        if not path:
            return
        with open(path, "w", newline="", encoding="utf-8-sig") as f:  # utf-8-sig: Excel đọc đúng tiếng Việt
            w = csv.writer(f)
            w.writerow(["Thời gian", "Nguồn", "Tên (VI)", "Tên (EN)", "Nhóm màu", "HEX", "R", "G", "B",
                        "H", "S%", "V%", "C%", "M%", "Y%", "K%", "L", "a", "b"])
            for h in reversed(self.history):
                c = h["info"]
                w.writerow([h["time"], h["source"], c.name_vi, c.name_en, c.family, c.hex, *c.rgb,
                            f"{c.hsv[0]:.0f}", f"{c.hsv[1]:.0f}", f"{c.hsv[2]:.0f}",
                            *(f"{v:.0f}" for v in c.cmyk), *(f"{v:.1f}" for v in c.lab)])
        self.app.toast(f"Đã xuất {len(self.history)} màu ra CSV")

    # ------------------------------------------------------------------ sao chép
    def _copy(self, text: str, what: str):
        self.clipboard_clear()
        self.clipboard_append(text)
        self.app.toast(f"Đã sao chép {what}: {text}" if len(text) < 40 else f"Đã sao chép {what}")

    def copy_value(self, key: str):
        c = self._cur_info
        if c is None:
            return
        text = {"hex": c.hex, "rgb": c.css_rgb, "hsv": c.css_hsv,
                "hsl": f"hsl({c.hsl[0]:.0f}, {c.hsl[1]:.0f}%, {c.hsl[2]:.0f}%)",
                "cmyk": f"cmyk({c.cmyk_text})", "lab": f"lab({c.lab_text})"}[key]
        self._copy(text, key.upper())

    def copy_all(self):
        c = self._cur_info
        if c is None:
            return
        text = (f"{c.name_vi} ({c.name_en})\nHEX: {c.hex}\nRGB: {c.rgb_text}\nHSV: {c.hsv_text}\n"
                f"HSL: {c.hsl_text}\nCMYK: {c.cmyk_text}\nLab: {c.lab_text}")
        self._copy(text, "toàn bộ thông tin màu")
