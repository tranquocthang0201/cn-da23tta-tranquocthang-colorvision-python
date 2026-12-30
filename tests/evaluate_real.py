"""Đánh giá ColorVision trên ẢNH THỰC TẾ có màu chuẩn đã biết.

Cách dùng:
    python tests/evaluate_real.py --images thu_muc_anh --truth chuan.csv [--out ketqua.csv]

Tệp `chuan.csv` (UTF-8) có các cột (dòng đầu là tên cột):
    file        tên tệp ảnh trong thư mục --images                       (bắt buộc)
    vat_the     tên vật thể, ví dụ "Ô màu đỏ"                            (bắt buộc)
    dieu_kien   điều kiện chụp, ví dụ "Ban ngày" / "Đèn trong nhà"       (bắt buộc)
    hex_chuan   màu chuẩn của vật thể, ví dụ #C8102E                      (bắt buộc)
    x, y        toạ độ điểm nằm TRONG vật thể (pixel)                     (tuỳ chọn; mặc định: tâm ảnh)
    w, h        kích thước khung quanh vật thể cho phương pháp “Vùng”     (tuỳ chọn; mặc định: 50% ảnh, đặt ở tâm)

Với mỗi ảnh, chương trình chạy 4 phương pháp (Điểm, Vùng + GrabCut, Đũa thần, Tự động) và in ra:
màu đo được, ΔE₀₀ so với màu chuẩn, nhận đúng nhóm màu hay không, thời gian xử lý; cuối cùng là bảng trung bình theo điều kiện.
Kết quả cũng được ghi ra tệp CSV (UTF-8 có BOM) để dán vào Bảng “Kết quả thử nghiệm trên ảnh thực tế” của báo cáo.
"""
import argparse
import csv
import os
import sys
import time
from collections import defaultdict

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np

from core import color_engine as ce
from core.color_names import color_family, delta_e2000, rgb_to_lab
from core.imageio import load_image_bgr
import colorsys

METHODS = ["Điểm", "Vùng + GrabCut", "Đũa thần", "Tự động"]


def hex_to_rgb(h):
    h = h.strip().lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def family_of(rgb):
    h, s, v = colorsys.rgb_to_hsv(*(c / 255 for c in rgb))
    return color_family(h * 360, s * 100, v * 100)


def run_methods(img, x, y, rect, radius=4, tol=18):
    h, w = img.shape[:2]
    out = {}
    jobs = {
        "Điểm": lambda: ce.analyze_point(img, x, y, radius, with_palette=False),
        "Vùng + GrabCut": lambda: ce.analyze_rect(img, rect),
        "Đũa thần": lambda: ce.analyze_wand(img, x, y, tol),
        "Tự động": lambda: ce.analyze_auto(img),
    }
    for name, fn in jobs.items():
        t0 = time.perf_counter()
        try:
            res = fn()
            out[name] = (res.primary, (time.perf_counter() - t0) * 1000)
        except Exception as e:  # noqa: BLE001
            out[name] = (None, str(e))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--images", required=True, help="thư mục chứa ảnh")
    ap.add_argument("--truth", required=True, help="tệp CSV màu chuẩn")
    ap.add_argument("--out", default="ketqua_anh_thuc.csv", help="tệp CSV kết quả")
    ap.add_argument("--wb", action="store_true", help="bật cân bằng trắng Gray-World trước khi đo")
    a = ap.parse_args()

    rows_out, by_cond = [], defaultdict(lambda: defaultdict(list))
    with open(a.truth, encoding="utf-8-sig", newline="") as f:
        truth = list(csv.DictReader(f))
    print(f"{'Vật thể':<18}{'Điều kiện':<16}{'Chuẩn':<9}" + "".join(f"{m:>22}" for m in METHODS))
    for r in truth:
        path = os.path.join(a.images, r["file"])
        img = load_image_bgr(path)
        if a.wb:
            img = ce.gray_world(img)
        h, w = img.shape[:2]
        x = int(r.get("x") or w // 2)
        y = int(r.get("y") or h // 2)
        if r.get("w") and r.get("h"):
            rw, rh = int(r["w"]), int(r["h"])
            rect = (max(0, x - rw // 2), max(0, y - rh // 2), rw, rh)
        else:
            rect = (w // 4, h // 4, w // 2, h // 2)
        std = hex_to_rgb(r["hex_chuan"])
        std_lab, std_fam = rgb_to_lab(np.array(std, float)), family_of(std)
        res = run_methods(img, x, y, rect)
        line = f"{r['vat_the'][:17]:<18}{r['dieu_kien'][:15]:<16}{r['hex_chuan'].upper():<9}"
        row = {"file": r["file"], "vat_the": r["vat_the"], "dieu_kien": r["dieu_kien"], "hex_chuan": r["hex_chuan"].upper(), "nhom_chuan": std_fam}
        for m in METHODS:
            info, ms = res[m]
            if info is None:
                line += f"{'lỗi: ' + str(ms)[:16]:>22}"
                continue
            de = float(delta_e2000(std_lab, rgb_to_lab(np.array(info.rgb, float))))
            ok = info.family == std_fam
            line += f"{info.hex + f' ΔE={de:.1f} {ms:.0f}ms' + (' ✓' if ok else ' ✗'):>22}"
            row.update({f"{m}: hex": info.hex, f"{m}: dE00": round(de, 2), f"{m}: dung_nhom": int(ok), f"{m}: ms": round(ms, 1)})
            by_cond[r["dieu_kien"]][m].append((de, ok, ms))
        print(line)
        rows_out.append(row)

    print("\nTrung bình theo điều kiện:  ΔE₀₀ | đúng nhóm màu | thời gian (ms)")
    for cond, d in by_cond.items():
        print(f"  {cond}")
        for m in METHODS:
            v = d.get(m)
            if v:
                print(f"    {m:<16} {np.mean([t[0] for t in v]):6.2f} | {100 * np.mean([t[1] for t in v]):5.0f}% | {np.mean([t[2] for t in v]):7.1f}")
    if rows_out:
        keys = list(dict.fromkeys(k for r in rows_out for k in r))
        with open(a.out, "w", encoding="utf-8-sig", newline="") as f:
            wr = csv.DictWriter(f, fieldnames=keys)
            wr.writeheader()
            wr.writerows(rows_out)
        print(f"\nĐã ghi {len(rows_out)} dòng ra {a.out}")


if __name__ == "__main__":
    main()
