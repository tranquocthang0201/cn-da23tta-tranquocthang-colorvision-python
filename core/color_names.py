"""Cơ sở dữ liệu tên màu (Việt - Anh) và tra cứu màu gần nhất bằng CIEDE2000."""
from __future__ import annotations

import numpy as np

# (hex, tên tiếng Việt, tên tiếng Anh)
COLOR_TABLE = [
    # Trắng - xám - đen
    ("#FFFFFF", "Trắng", "White"), ("#FFFAFA", "Trắng tuyết", "Snow"),
    ("#F5F5F5", "Trắng khói", "White Smoke"), ("#F0F8FF", "Xanh trắng nhạt", "Alice Blue"),
    ("#FFFFF0", "Trắng ngà", "Ivory"), ("#FAF0E6", "Lanh", "Linen"),
    ("#DCDCDC", "Xám nhạt", "Gainsboro"), ("#D3D3D3", "Xám sáng", "Light Gray"),
    ("#C0C0C0", "Bạc", "Silver"), ("#A9A9A9", "Xám đậm vừa", "Dark Gray"),
    ("#808080", "Xám", "Gray"), ("#696969", "Xám tối", "Dim Gray"),
    ("#778899", "Xám xanh sáng", "Light Slate Gray"), ("#708090", "Xám xanh", "Slate Gray"),
    ("#2F4F4F", "Xám lục đậm", "Dark Slate Gray"), ("#333333", "Xám than", "Charcoal"),
    ("#000000", "Đen", "Black"),
    # Đỏ
    ("#FF0000", "Đỏ", "Red"), ("#DC143C", "Đỏ thẫm", "Crimson"), ("#B22222", "Đỏ gạch", "Firebrick"),
    ("#8B0000", "Đỏ sẫm", "Dark Red"), ("#800000", "Đỏ nâu", "Maroon"), ("#CD5C5C", "Đỏ Ấn Độ", "Indian Red"),
    ("#F08080", "San hô nhạt", "Light Coral"), ("#FA8072", "Cá hồi", "Salmon"),
    ("#E9967A", "Cá hồi đậm", "Dark Salmon"), ("#FFA07A", "Cá hồi sáng", "Light Salmon"),
    ("#FF6347", "Đỏ cà chua", "Tomato"), ("#FF7F50", "San hô", "Coral"), ("#E32636", "Đỏ hoa hồng", "Alizarin"),
    ("#C41E3A", "Đỏ ruby", "Cardinal"), ("#960018", "Đỏ cát lợi", "Carmine"), ("#722F37", "Đỏ rượu vang", "Wine"),
    ("#990000", "Đỏ máu", "Blood Red"), ("#E34234", "Đỏ son", "Vermilion"),
    # Cam
    ("#FF4500", "Đỏ cam", "Orange Red"), ("#FF8C00", "Cam đậm", "Dark Orange"), ("#FFA500", "Cam", "Orange"),
    ("#F4A460", "Nâu cát", "Sandy Brown"), ("#FF7518", "Cam bí ngô", "Pumpkin"), ("#CC5500", "Cam cháy", "Burnt Orange"),
    ("#FBCEB1", "Màu quả mơ", "Apricot"), ("#FFDAB9", "Đào", "Peach Puff"), ("#FFE4B5", "Da hươu", "Moccasin"),
    ("#FFDEAD", "Trắng Navajo", "Navajo White"), ("#FFE4C4", "Kem bánh quy", "Bisque"),
    # Vàng
    ("#FFFF00", "Vàng", "Yellow"), ("#FFD700", "Vàng kim", "Gold"), ("#FFFFE0", "Vàng nhạt", "Light Yellow"),
    ("#FFFACD", "Vàng chanh nhạt", "Lemon Chiffon"), ("#FAFAD2", "Vàng cúc nhạt", "Light Goldenrod"),
    ("#EEE8AA", "Vàng cúc", "Pale Goldenrod"), ("#F0E68C", "Vàng kaki", "Khaki"), ("#BDB76B", "Kaki đậm", "Dark Khaki"),
    ("#DAA520", "Vàng nghệ", "Goldenrod"), ("#B8860B", "Vàng nghệ đậm", "Dark Goldenrod"),
    ("#F5F5DC", "Be", "Beige"), ("#FFF8DC", "Kem bắp", "Cornsilk"), ("#FFEBCD", "Trắng hạnh nhân", "Blanched Almond"),
    ("#F5DEB3", "Lúa mì", "Wheat"), ("#FDF5E6", "Trắng cũ", "Old Lace"), ("#FFFDD0", "Kem", "Cream"),
    ("#FFDB58", "Vàng mù tạt", "Mustard"), ("#E4D00A", "Vàng chanh", "Citrine"), ("#FADA5E", "Vàng hoàng yến", "Naples Yellow"),
    # Lục
    ("#00FF00", "Xanh lá chói", "Lime"), ("#32CD32", "Xanh chanh", "Lime Green"), ("#008000", "Xanh lá", "Green"),
    ("#006400", "Xanh lá đậm", "Dark Green"), ("#228B22", "Xanh rừng", "Forest Green"), ("#2E8B57", "Xanh biển lục", "Sea Green"),
    ("#3CB371", "Xanh biển lục vừa", "Medium Sea Green"), ("#20B2AA", "Xanh biển nhạt", "Light Sea Green"),
    ("#90EE90", "Xanh lá nhạt", "Light Green"), ("#98FB98", "Xanh lá tái", "Pale Green"), ("#8FBC8F", "Xanh lục xám", "Dark Sea Green"),
    ("#00FA9A", "Xanh bạc hà", "Medium Spring Green"), ("#00FF7F", "Xanh mùa xuân", "Spring Green"),
    ("#7CFC00", "Xanh cỏ", "Lawn Green"), ("#7FFF00", "Xanh chartreuse", "Chartreuse"), ("#ADFF2F", "Xanh vàng", "Green Yellow"),
    ("#9ACD32", "Xanh lá vàng", "Yellow Green"), ("#6B8E23", "Xanh ô liu nhạt", "Olive Drab"), ("#808000", "Xanh ô liu", "Olive"),
    ("#556B2F", "Xanh ô liu đậm", "Dark Olive Green"), ("#4F7942", "Xanh lá cây tươi", "Fern Green"),
    ("#50C878", "Xanh ngọc lục bảo", "Emerald"), ("#98FF98", "Xanh bạc hà nhạt", "Mint Green"), ("#01796F", "Xanh lục bảo", "Pine Green"),
    ("#A8E4A0", "Xanh lá non", "Light Moss"), ("#8A9A5B", "Xanh rêu", "Moss Green"), ("#355E3B", "Xanh lá thông", "Hunter Green"),
    ("#B2D8B2", "Xanh lá pastel", "Pastel Green"), ("#9DC183", "Xanh lá cây nhạt", "Sage Green"),
    # Lam - Lơ
    ("#00FFFF", "Xanh lơ", "Cyan"), ("#E0FFFF", "Xanh lơ nhạt", "Light Cyan"), ("#AFEEEE", "Ngọc lam nhạt", "Pale Turquoise"),
    ("#7FFFD4", "Ngọc bích", "Aquamarine"), ("#40E0D0", "Ngọc lam", "Turquoise"), ("#48D1CC", "Ngọc lam vừa", "Medium Turquoise"),
    ("#00CED1", "Ngọc lam đậm", "Dark Turquoise"), ("#5F9EA0", "Xanh lam quân đội", "Cadet Blue"),
    ("#008B8B", "Xanh lơ đậm", "Dark Cyan"), ("#008080", "Xanh mòng két", "Teal"), ("#B0E0E6", "Xanh phấn", "Powder Blue"),
    ("#ADD8E6", "Xanh da trời nhạt", "Light Blue"), ("#87CEEB", "Xanh da trời", "Sky Blue"), ("#87CEFA", "Xanh da trời sáng", "Light Sky Blue"),
    ("#00BFFF", "Xanh da trời đậm", "Deep Sky Blue"), ("#1E90FF", "Xanh dương tươi", "Dodger Blue"), ("#6495ED", "Xanh hoa ngô", "Cornflower Blue"),
    ("#4682B4", "Xanh thép", "Steel Blue"), ("#B0C4DE", "Xanh thép nhạt", "Light Steel Blue"), ("#4169E1", "Xanh hoàng gia", "Royal Blue"),
    ("#0000FF", "Xanh dương", "Blue"), ("#0000CD", "Xanh dương vừa", "Medium Blue"), ("#00008B", "Xanh dương đậm", "Dark Blue"),
    ("#000080", "Xanh navy", "Navy"), ("#191970", "Xanh nửa đêm", "Midnight Blue"), ("#0047AB", "Xanh cobalt", "Cobalt"),
    ("#007FFF", "Xanh azure", "Azure"), ("#0F52BA", "Xanh sapphire", "Sapphire"), ("#1F75FE", "Xanh lam", "Bright Blue"),
    ("#89CFF0", "Xanh em bé", "Baby Blue"), ("#003153", "Xanh phổ", "Prussian Blue"), ("#120A8F", "Xanh chàm", "Ultramarine"),
    ("#CCCCFF", "Tím xanh nhạt", "Periwinkle"), ("#E6E6FA", "Oải hương nhạt", "Lavender"),
    # Tím - hồng
    ("#8A2BE2", "Tím xanh", "Blue Violet"), ("#4B0082", "Chàm", "Indigo"), ("#483D8B", "Xanh tím đá", "Dark Slate Blue"),
    ("#6A5ACD", "Xanh tím đá vừa", "Slate Blue"), ("#7B68EE", "Tím đá vừa", "Medium Slate Blue"), ("#9370DB", "Tím vừa", "Medium Purple"),
    ("#9400D3", "Tím tía", "Dark Violet"), ("#9932CC", "Lan tím đậm", "Dark Orchid"), ("#BA55D3", "Lan tím vừa", "Medium Orchid"),
    ("#800080", "Tím", "Purple"), ("#8B008B", "Tím sẫm", "Dark Magenta"), ("#D8BFD8", "Tím kế", "Thistle"),
    ("#DDA0DD", "Tím mận", "Plum"), ("#EE82EE", "Tím violet", "Violet"), ("#DA70D6", "Lan tím", "Orchid"),
    ("#FF00FF", "Hồng tím", "Magenta"), ("#C71585", "Đỏ tím vừa", "Medium Violet Red"), ("#DB7093", "Đỏ tím nhạt", "Pale Violet Red"),
    ("#FF1493", "Hồng đậm", "Deep Pink"), ("#FF69B4", "Hồng nóng", "Hot Pink"), ("#FFB6C1", "Hồng nhạt", "Light Pink"),
    ("#FFC0CB", "Hồng", "Pink"), ("#FFF0F5", "Hồng lavender", "Lavender Blush"), ("#FFE4E1", "Hồng sương", "Misty Rose"),
    ("#E75480", "Hồng đào", "Dark Pink"), ("#F4C2C2", "Hồng phấn", "Baby Pink"), ("#CF9FFF", "Tím oải hương", "Light Purple"),
    ("#E0B0FF", "Tím hoa cà", "Mauve"), ("#673147", "Tím cà", "Eggplant"), ("#4B3A71", "Tím than", "Deep Purple"),
    ("#FF007F", "Hồng cánh sen", "Rose"), ("#FF66CC", "Hồng cẩm chướng", "Carnation Pink"),
    # Nâu
    ("#A52A2A", "Nâu đỏ", "Brown"), ("#8B4513", "Nâu yên ngựa", "Saddle Brown"), ("#A0522D", "Nâu đất", "Sienna"),
    ("#D2691E", "Nâu sô-cô-la", "Chocolate"), ("#CD853F", "Nâu Peru", "Peru"), ("#BC8F8F", "Nâu hồng", "Rosy Brown"),
    ("#D2B48C", "Nâu da bò", "Tan"), ("#DEB887", "Gỗ cứng", "Burly Wood"), ("#8B5A2B", "Nâu gỗ", "Wood Brown"),
    ("#654321", "Nâu đậm", "Dark Brown"), ("#3B2F2F", "Nâu cà phê", "Coffee"), ("#4B3621", "Nâu cà phê đen", "Espresso"),
    ("#7B3F00", "Nâu sô-cô-la đen", "Dark Chocolate"), ("#964B00", "Nâu", "Brown (Classic)"), ("#C19A6B", "Nâu lạc đà", "Camel"),
    ("#C68E17", "Nâu caramel", "Caramel"), ("#E1A95F", "Nâu hổ phách", "Earth Yellow"), ("#704214", "Nâu sepia", "Sepia"),
    ("#E3B778", "Nâu cát nhạt", "Sand"), ("#C2B280", "Cát", "Desert Sand"), ("#FFE5B4", "Màu đào nhạt", "Peach"),
    ("#E0AC69", "Da rám nắng", "Tanned Skin"), ("#F1C27D", "Màu da", "Skin"),
]


def _hex_to_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


# ----------------------------------------------------------------------------
# Chuyển đổi sRGB -> CIE Lab (D65) - dùng numpy, không phụ thuộc OpenCV
# ----------------------------------------------------------------------------
def rgb_to_lab(rgb) -> np.ndarray:
    """rgb: mảng (...,3) giá trị 0-255 -> Lab (...,3) chuẩn CIE (L 0-100)."""
    c = np.asarray(rgb, dtype=np.float64) / 255.0
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    m = np.array([[0.4124564, 0.3575761, 0.1804375],
                  [0.2126729, 0.7151522, 0.0721750],
                  [0.0193339, 0.1191920, 0.9503041]])
    xyz = c @ m.T
    xyz = xyz / np.array([0.95047, 1.0, 1.08883])
    eps, kappa = 216 / 24389, 24389 / 27
    f = np.where(xyz > eps, np.cbrt(xyz), (kappa * xyz + 16) / 116)
    L = 116 * f[..., 1] - 16
    a = 500 * (f[..., 0] - f[..., 1])
    b = 200 * (f[..., 1] - f[..., 2])
    return np.stack([L, a, b], axis=-1)


def delta_e2000(lab1, lab2) -> np.ndarray:
    """CIEDE2000. lab1: (3,) hoặc (N,3); lab2: (M,3) -> broadcast theo hàng."""
    lab1 = np.asarray(lab1, dtype=np.float64)
    lab2 = np.asarray(lab2, dtype=np.float64)
    L1, a1, b1 = lab1[..., 0], lab1[..., 1], lab1[..., 2]
    L2, a2, b2 = lab2[..., 0], lab2[..., 1], lab2[..., 2]

    C1 = np.hypot(a1, b1)
    C2 = np.hypot(a2, b2)
    Cbar = (C1 + C2) / 2
    G = 0.5 * (1 - np.sqrt(Cbar ** 7 / (Cbar ** 7 + 25 ** 7)))
    a1p, a2p = (1 + G) * a1, (1 + G) * a2
    C1p, C2p = np.hypot(a1p, b1), np.hypot(a2p, b2)
    h1p = np.degrees(np.arctan2(b1, a1p)) % 360
    h2p = np.degrees(np.arctan2(b2, a2p)) % 360

    dLp = L2 - L1
    dCp = C2p - C1p
    dh = h2p - h1p
    dh = np.where(dh > 180, dh - 360, dh)
    dh = np.where(dh < -180, dh + 360, dh)
    dh = np.where((C1p * C2p) == 0, 0, dh)
    dHp = 2 * np.sqrt(C1p * C2p) * np.sin(np.radians(dh / 2))

    Lbp = (L1 + L2) / 2
    Cbp = (C1p + C2p) / 2
    hsum = h1p + h2p
    hbp = np.where(np.abs(h1p - h2p) <= 180, hsum / 2,
                   np.where(hsum < 360, (hsum + 360) / 2, (hsum - 360) / 2))
    hbp = np.where((C1p * C2p) == 0, hsum, hbp)

    T = (1 - 0.17 * np.cos(np.radians(hbp - 30)) + 0.24 * np.cos(np.radians(2 * hbp))
         + 0.32 * np.cos(np.radians(3 * hbp + 6)) - 0.20 * np.cos(np.radians(4 * hbp - 63)))
    dTheta = 30 * np.exp(-(((hbp - 275) / 25) ** 2))
    Rc = 2 * np.sqrt(Cbp ** 7 / (Cbp ** 7 + 25 ** 7))
    Sl = 1 + (0.015 * (Lbp - 50) ** 2) / np.sqrt(20 + (Lbp - 50) ** 2)
    Sc = 1 + 0.045 * Cbp
    Sh = 1 + 0.015 * Cbp * T
    Rt = -np.sin(np.radians(2 * dTheta)) * Rc

    return np.sqrt((dLp / Sl) ** 2 + (dCp / Sc) ** 2 + (dHp / Sh) ** 2
                   + Rt * (dCp / Sc) * (dHp / Sh))


_RGB = np.array([_hex_to_rgb(h) for h, _, _ in COLOR_TABLE], dtype=np.float64)
_LAB = rgb_to_lab(_RGB)


def nearest_names(rgb, k: int = 1):
    """Trả về k màu gần nhất: [(hex, tên_vi, tên_en, deltaE), ...]."""
    lab = rgb_to_lab(np.asarray(rgb, dtype=np.float64))
    d = delta_e2000(lab[None, :], _LAB)
    idx = np.argsort(d)[:k]
    return [(COLOR_TABLE[i][0], COLOR_TABLE[i][1], COLOR_TABLE[i][2], float(d[i])) for i in idx]


def describe_tone(h: float, s: float, v: float) -> str:
    """Mô tả sắc độ (sáng/tối/nhạt/đậm) từ HSV (h: 0-360, s và v: 0-100)."""
    if v < 18:
        return "rất tối"
    if s < 8 and v > 92:
        return "rất sáng"
    if v >= 85 and s >= 60:
        return "rực rỡ"
    if v >= 85 and s < 35:
        return "pastel / nhạt"
    if v < 40:
        return "tối"
    if v < 60:
        return "trầm"
    if s < 20:
        return "ngả xám"
    return "trung tính"


def color_family(h: float, s: float, v: float) -> str:
    """Nhóm màu theo sắc độ Hue (HSV) - ít phụ thuộc độ sáng nên ổn định khi ánh sáng thay đổi.

    h: 0-360, s và v: 0-100.
    """
    if v < 16:
        return "Đen"
    if s < 12:
        if v > 88:
            return "Trắng"
        return "Xám" if v > 28 else "Đen"
    if s < 22 and v < 30:
        return "Đen"
    # Nhóm màu có độ bão hoà thấp
    if (h < 15 or h >= 335) and s < 55 and v >= 70:
        return "Hồng"
    if 15 <= h < 50 and s < 35 and v >= 70:
        return "Be"
    if 10 <= h < 45 and v < 55 and s >= 30:
        return "Nâu"
    if 300 <= h < 335 and s < 55 and v >= 70:
        return "Hồng"
    if h < 15 or h >= 345:
        return "Đỏ"
    if h < 40:
        return "Cam"
    if h < 68:
        return "Vàng"
    if h < 165:
        return "Xanh lá"
    if h < 200:
        return "Xanh lơ"
    if h < 255:
        return "Xanh dương"
    if h < 295:
        return "Tím"
    if h < 345:
        return "Hồng"
    return "Đỏ"
