"""Kiểm thử lõi xử lý màu. Chạy:  python tests/test_engine.py

Có 2 phần:
  1. Kiểm tra đúng đắn toán học (CIEDE2000 theo dữ liệu chuẩn Sharma, chuyển đổi màu, tên màu).
  2. Thực nghiệm độ chính xác trên ảnh tổng hợp với nhiều điều kiện ánh sáng
     (bình thường, chói, thiếu sáng, ánh vàng, ánh xanh, có bóng đổ, có nhiễu)
     -> in bảng kết quả dùng được cho phần "Thử nghiệm - đánh giá" của báo cáo.
"""
import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from core import color_engine as ce  # noqa: E402
from core.color_names import delta_e2000, rgb_to_lab  # noqa: E402


# ---------------------------------------------------------------- 1. Toán học
def test_ciede2000_reference():
    # Một số cặp trong bảng dữ liệu chuẩn của Sharma et al. (2005)
    pairs = [
        ((50.0, 2.6772, -79.7751), (50.0, 0.0, -82.7485), 2.0425),
        ((50.0, 3.1571, -77.2803), (50.0, 0.0, -82.7485), 2.8615),
        ((50.0, 2.8361, -74.0200), (50.0, 0.0, -82.7485), 3.4412),
        ((50.0, -1.3802, -84.2814), (50.0, 0.0, -82.7485), 1.0000),
        ((50.0, 2.5, 0.0), (50.0, 0.0, -2.5), 4.3065),
        ((60.2574, -34.0099, 36.2677), (60.4626, -34.1751, 39.4387), 1.2644),
        ((2.0776, 0.0795, -1.1350), (0.9033, -0.0636, -0.5514), 0.9082),
    ]
    for a, b, expect in pairs:
        got = float(delta_e2000(np.array(a), np.array(b)))
        assert abs(got - expect) < 1e-3, (a, b, got, expect)
    print("[OK] CIEDE2000 khớp dữ liệu chuẩn Sharma (7 cặp)")


def test_lab_conversion():
    assert np.allclose(rgb_to_lab([255, 255, 255]), [100, 0, 0], atol=0.05)
    assert np.allclose(rgb_to_lab([0, 0, 0]), [0, 0, 0], atol=0.05)
    red = rgb_to_lab([255, 0, 0])
    assert abs(red[0] - 53.24) < 0.1 and abs(red[1] - 80.09) < 0.1 and abs(red[2] - 67.20) < 0.1
    print("[OK] Chuyển RGB -> Lab đúng giá trị tham chiếu")


def test_color_info():
    c = ce.make_color_info((255, 0, 0))
    assert c.hex == "#FF0000" and c.name_en == "Red" and c.name_vi == "Đỏ"
    assert abs(c.hsv[0]) < 1e-6 and abs(c.hsv[1] - 100) < 1e-6 and abs(c.hsv[2] - 100) < 1e-6
    assert c.cmyk == (0.0, 100.0, 100.0, 0.0) or np.allclose(c.cmyk, (0, 100, 100, 0))
    k = ce.make_color_info((0, 0, 0))
    assert k.cmyk[3] == 100 and k.name_en == "Black"
    g = ce.make_color_info((0, 128, 0))
    assert g.name_en == "Green" and g.hsv[0] == 120
    b = ce.make_color_info((30, 144, 255))
    assert b.name_en == "Dodger Blue"
    print("[OK] ColorInfo: HEX / HSV / CMYK / tên màu đúng")


# ------------------------------------------------- 2. Thực nghiệm trên ảnh giả lập
def make_scene(obj_rgb, size=(480, 640), seed=0):
    """Nền nhiều sắc độ + vật thể hình tròn có shading nhẹ. Trả về (ảnh BGR, mask thật)."""
    rng = np.random.default_rng(seed)
    h, w = size
    yy, xx = np.mgrid[0:h, 0:w]
    bg = np.zeros((h, w, 3), np.float32)
    bg[..., 0] = 120 + 60 * np.sin(xx / 90.0)
    bg[..., 1] = 150 + 50 * np.cos(yy / 70.0)
    bg[..., 2] = 110 + 70 * np.sin((xx + yy) / 130.0)
    cx, cy, r = w // 2, h // 2, 120
    d = np.hypot(xx - cx, yy - cy)
    mask = (d <= r).astype(np.uint8) * 255
    shade = 1.0 - 0.18 * np.clip((xx - cx) / r, -1, 1) * 0.5 - 0.10 * np.clip((yy - cy) / r, -1, 1) * 0.5
    obj = np.zeros((h, w, 3), np.float32)
    for i in range(3):
        obj[..., i] = obj_rgb[i] * shade
    img = np.where(mask[..., None] > 0, obj, bg)
    img = cv2.GaussianBlur(img, (3, 3), 0)
    img += rng.normal(0, 2.0, img.shape)
    return np.clip(img[..., ::-1], 0, 255).astype(np.uint8), mask  # RGB -> BGR


def lighting(img_bgr, kind):
    f = img_bgr.astype(np.float32)
    if kind == "Ánh sáng thường":
        pass
    elif kind == "Ánh sáng mạnh":
        f = f * 1.25 + 8
    elif kind == "Thiếu sáng":
        f = f * 0.55
    elif kind == "Ánh vàng (đèn sợi đốt)":
        f = f * np.array([0.80, 1.0, 1.12])  # BGR
    elif kind == "Ánh xanh (bóng râm)":
        f = f * np.array([1.12, 1.0, 0.88])
    elif kind == "Có bóng đổ một phần":
        h, w = f.shape[:2]
        gradient = np.linspace(1.0, 0.55, w)[None, :, None]
        f = f * gradient
    return np.clip(f, 0, 255).astype(np.uint8)


def run_experiment():
    objects = {
        "Đỏ": (210, 30, 40), "Cam": (240, 130, 20), "Vàng": (245, 215, 30),
        "Xanh lá": (40, 160, 70), "Xanh dương": (30, 90, 200), "Tím": (130, 60, 170),
        "Hồng": (240, 130, 170), "Nâu": (120, 70, 40), "Trắng": (235, 235, 235), "Xám": (128, 128, 128),
    }
    conditions = ["Ánh sáng thường", "Ánh sáng mạnh", "Thiếu sáng", "Ánh vàng (đèn sợi đốt)",
                  "Ánh xanh (bóng râm)", "Có bóng đổ một phần"]
    methods = {
        "Điểm": lambda img, m: ce.analyze_point(img, img.shape[1] // 2, img.shape[0] // 2, 4, with_palette=False),
        "Vùng+GrabCut": lambda img, m: ce.analyze_rect(img, (img.shape[1] // 2 - 150, img.shape[0] // 2 - 150, 300, 300)),
        "Đũa thần": lambda img, m: ce.analyze_wand(img, img.shape[1] // 2, img.shape[0] // 2, 18),
        "Tự động": lambda img, m: ce.analyze_auto(img),
    }

    print("\n=== Thực nghiệm: ΔE2000 giữa màu nhận diện và màu gốc dưới ánh sáng chuẩn (nhỏ hơn = tốt hơn) ===")
    print("Ngưỡng tham khảo: ΔE<2 mắt khó phân biệt | <5 rất gần | <10 cùng nhóm màu\n")
    header = f"{'Điều kiện':<26}" + "".join(f"{m:>15}" for m in methods)
    print(header)
    print("-" * len(header))

    totals = {m: [] for m in methods}
    ok_name = {m: 0 for m in methods}
    n_name = {m: 0 for m in methods}
    times = {m: [] for m in methods}
    for cond in conditions:
        row = f"{cond:<26}"
        for mname, fn in methods.items():
            des = []
            for oi, (oname, rgb) in enumerate(objects.items()):
                img, mask = make_scene(rgb, seed=oi)
                img = lighting(img, cond)
                try:
                    res = fn(img, mask)
                except Exception as e:  # noqa: BLE001
                    print("  lỗi", mname, oname, e)
                    continue
                truth = rgb_to_lab(np.array(rgb, float))
                got = rgb_to_lab(np.array(res.primary.rgb, float))
                de = float(delta_e2000(truth, got))
                des.append(de)
                totals[mname].append(de)
                times[mname].append(res.elapsed_ms)
                # đúng nhóm màu = nhóm màu nhận diện trùng nhãn thật của vật thể
                n_name[mname] += 1
                if res.primary.family == oname:
                    ok_name[mname] += 1
            row += f"{np.mean(des):>15.2f}"
        print(row)
    print("-" * len(header))
    print(f"{'Trung bình':<26}" + "".join(f"{np.mean(totals[m]):>15.2f}" for m in methods))
    print(f"{'Đúng nhóm màu (%)':<26}" + "".join(f"{100 * ok_name[m] / max(1, n_name[m]):>14.0f}%" for m in methods))
    print(f"{'Thời gian TB (ms)':<26}" + "".join(f"{np.mean(times[m]):>15.1f}" for m in methods))

    print("\n=== Thêm: ảnh hưởng của cân bằng trắng Gray-World (ánh vàng / ánh xanh), phương pháp Điểm ===")
    for cond in ("Ánh vàng (đèn sợi đốt)", "Ánh xanh (bóng râm)"):
        a, b = [], []
        for oi, (oname, rgb) in enumerate(objects.items()):
            img, _ = make_scene(rgb, seed=oi)
            img = lighting(img, cond)
            truth = rgb_to_lab(np.array(rgb, float))
            r0 = ce.analyze_point(img, 320, 240, 4, with_palette=False).primary.rgb
            r1 = ce.analyze_point(ce.gray_world(img), 320, 240, 4, with_palette=False).primary.rgb
            a.append(float(delta_e2000(truth, rgb_to_lab(np.array(r0, float)))))
            b.append(float(delta_e2000(truth, rgb_to_lab(np.array(r1, float)))))
        print(f"{cond:<26} không cân bằng: {np.mean(a):6.2f}   Gray-World: {np.mean(b):6.2f}")


def test_segmentation_quality():
    img, mask = make_scene((210, 30, 40), seed=1)
    pred = ce.grabcut_segment(img, (170, 90, 300, 300))
    assert pred is not None
    inter = np.logical_and(pred > 0, mask > 0).sum()
    union = np.logical_or(pred > 0, mask > 0).sum()
    iou = inter / union
    print(f"[OK] GrabCut IoU trên ảnh giả lập = {iou:.3f}")
    assert iou > 0.85


def test_edge_cases():
    img = np.full((50, 60, 3), 255, np.uint8)
    r = ce.analyze_point(img, 0, 0, 5)
    assert r.primary.hex == "#FFFFFF"
    r = ce.analyze_point(img, 59, 49, 5)
    assert r.primary.name_en == "White"
    r = ce.analyze_rect(img, (5, 5, 20, 20))  # vùng nhỏ, đồng nhất
    assert r.primary.hex == "#FFFFFF"
    black = np.zeros((80, 80, 3), np.uint8)
    assert ce.analyze_rect(black, (10, 10, 40, 40)).primary.hex == "#000000"
    try:
        ce.analyze_rect(img, (5, 5, 2, 2))
        raise AssertionError("phải báo lỗi vùng quá nhỏ")
    except ValueError:
        pass
    print("[OK] Các trường hợp biên (trắng, đen, vùng nhỏ, sát mép ảnh)")


if __name__ == "__main__":
    test_ciede2000_reference()
    test_lab_conversion()
    test_color_info()
    test_segmentation_quality()
    test_edge_cases()
    run_experiment()
    print("\nHoàn tất.")
