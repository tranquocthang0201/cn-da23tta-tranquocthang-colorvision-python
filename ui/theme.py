"""Chủ đề giao diện (sáng / tối). Mỗi màu là cặp (sáng, tối) theo chuẩn CustomTkinter."""
import customtkinter as ctk

FONT = "Segoe UI"
MONO = "Consolas"

# (light, dark)
BG = ("#EEF1F7", "#0D0F15")
SIDEBAR = ("#FFFFFF", "#12151C")
SURFACE = ("#FFFFFF", "#171B25")
SURFACE2 = ("#F0F2F9", "#1F2431")
BORDER = ("#DCE0EC", "#2A3043")
TEXT = ("#151925", "#E8EBF3")
MUTED = ("#69718D", "#8B93A9")
ACCENT = ("#5565F5", "#6C7CFF")
ACCENT_HOVER = ("#4352E0", "#8391FF")
ACCENT_SOFT = ("#E3E6FF", "#262C4D")
DANGER = ("#E5484D", "#F0565B")
DANGER_HOVER = ("#CF3A3F", "#F77277")
SUCCESS = ("#1FA971", "#2BC48A")

CANVAS_BG = ("#E4E8F2", "#090B10")

_fonts: dict = {}


def font(size: int = 13, weight: str = "normal", mono: bool = False) -> ctk.CTkFont:
    key = (size, weight, mono)
    if key not in _fonts:
        _fonts[key] = ctk.CTkFont(family=MONO if mono else FONT, size=size, weight=weight)
    return _fonts[key]


def pick(pair) -> str:
    """Lấy màu theo chế độ hiện tại - dùng cho widget tkinter thuần (Canvas...)."""
    if isinstance(pair, str):
        return pair
    return pair[0] if ctk.get_appearance_mode() == "Light" else pair[1]
