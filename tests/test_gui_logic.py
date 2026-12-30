"""Kiểm thử LOGIC của giao diện mà không cần màn hình hay camera.

Chạy:  python tests/test_gui_logic.py

Cách làm: thay thế `tkinter` / `customtkinter` bằng các đối tượng giả lập ghi lại lời gọi, camera bằng nguồn
khung hình giả lập; còn toàn bộ mã của ứng dụng (ui/*.py, core/*.py) được chạy thật. Vì vậy kiểm thử này xác nhận
logic xử lý (tính toán, trạng thái, thông báo, tệp xuất ra) nhưng KHÔNG thay thế việc nhìn giao diện thật.
"""
import os
import sys
import tempfile
import time
import types
import csv

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import cv2
import numpy as np


# ----------------------------------------------------------------------------- đối tượng giả lập
class Dummy:
    def __init__(self, *a, **k):
        self._cfg = dict(k)
        self.calls = []

    def configure(self, **k):
        self._cfg.update(k)

    config = configure

    def cget(self, key):
        return self._cfg.get(key)

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)

        def rec(*a, **k):
            self.calls.append((name, a, k))
            return Dummy()
        return rec

    def winfo_width(self): return 900
    def winfo_height(self): return 600
    def winfo_screenwidth(self): return 1920
    def winfo_screenheight(self): return 1080
    def winfo_children(self): return []
    def get(self): return self._cfg.get("_value", 3)
    def after(self, *a, **k): return "job"
    def clipboard_append(self, t): self.clip = t


def install_fakes():
    def mod(name, **attrs):
        m = types.ModuleType(name)
        m.__dict__.update(attrs)
        sys.modules[name] = m
        return m
    names = ["CTk", "CTkFrame", "CTkButton", "CTkLabel", "CTkSlider", "CTkSwitch", "CTkSegmentedButton",
             "CTkOptionMenu", "CTkScrollableFrame", "CTkProgressBar", "CTkFont", "StringVar"]
    ctk = mod("customtkinter", **{n: type(n, (Dummy,), {}) for n in names})
    ctk.mode_log = []
    ctk.set_appearance_mode = lambda m: ctk.mode_log.append(m)
    ctk.set_default_color_theme = lambda m: None
    ctk.get_appearance_mode = lambda: "Dark"
    fd = mod("tkinter.filedialog", askopenfilename=lambda **k: "", asksaveasfilename=lambda **k: "")
    mb = mod("tkinter.messagebox", showinfo=lambda *a, **k: None, showerror=lambda *a, **k: None, showwarning=lambda *a, **k: None)
    mod("tkinter", Canvas=type("Canvas", (Dummy,), {}), filedialog=fd, messagebox=mb)
    mod("PIL.ImageTk", PhotoImage=lambda im: object())
    import PIL
    PIL.ImageTk = sys.modules["PIL.ImageTk"]
    return ctk, mb


CTK, MB = install_fakes()
from core import color_engine as ce  # noqa: E402
from core.camera import CameraStream  # noqa: E402
from tests.test_engine import make_scene  # noqa: E402
from ui.app import App  # noqa: E402
import ui.result_panel as result_panel  # noqa: E402

RESULTS = {}


def check(tc, cond, detail=""):
    RESULTS[tc] = (bool(cond), detail)
    print(f"[{'ĐẠT' if cond else 'LỖI'}] {tc}: {detail}")


def make_app():
    app = App()
    app.toasts = []
    app.toast = lambda text, ms=1800: app.toasts.append(text)
    return app


def drain(app, page, secs=10):
    t0 = time.time()
    while time.time() - t0 < secs:
        time.sleep(0.02)
        app._poll()
        if not page._busy:
            return


def multi_scene():
    """Quả cầu sọc cam – trắng trên nền nhiều màu (nhiều màu để kiểm tra bảng màu chủ đạo)."""
    h, w = 360, 480
    yy, xx = np.mgrid[0:h, 0:w]
    bg = np.zeros((h, w, 3), np.float32)
    bg[..., 0] = 150 + 30 * np.sin(xx / 70.0); bg[..., 1] = 165 + 25 * np.cos(yy / 60.0); bg[..., 2] = 175 + 25 * np.sin((xx + yy) / 90.0)
    cx, cy, r = 250, 190, 120
    mask = np.hypot(xx - cx, yy - cy) <= r
    obj = np.zeros((h, w, 3), np.float32)
    obj[:] = (225, 120, 30)
    obj[((xx - cx) // 38) % 2 == 0] = (245, 245, 240)
    obj *= (1.0 - 0.28 * np.clip(((xx - cx) + (yy - cy)) / (2 * r), -1, 1))[..., None]
    img = np.where(mask[..., None], obj, bg)
    img = cv2.GaussianBlur(img, (3, 3), 0) + np.random.default_rng(1).normal(0, 1.5, img.shape)
    return np.clip(img[..., ::-1], 0, 255).astype(np.uint8)


def main():
    app = make_app()
    ip = app.pages["image"]
    red, _ = make_scene((210, 30, 40), seed=3)

    # TC1 - đường dẫn có dấu tiếng Việt
    with tempfile.TemporaryDirectory() as tmp:
        d = os.path.join(tmp, "Ảnh thử nghiệm Việt")
        os.makedirs(d)
        p_png, p_jpg = os.path.join(d, "ảnh đỏ.png"), os.path.join(d, "ảnh đỏ.jpg")
        ok1, buf = cv2.imencode(".png", red); buf.tofile(p_png)
        ok2, buf = cv2.imencode(".jpg", red); buf.tofile(p_jpg)
        ip.load_path(p_png)
        a = ip.orig is not None and ip.orig.shape == red.shape
        ip.load_path(p_jpg)
        b = ip.orig is not None and ip.orig.shape == red.shape
        check("TC1", a and b and ip.canvas.img_rgb is not None, "mở PNG và JPG từ thư mục “Ảnh thử nghiệm Việt”; ảnh được nạp vào canvas")

    # TC2 - chế độ Điểm
    ip.set_image(red, "do.png"); ip.mode = "Điểm"
    ip._on_press(320, 240); ip._on_release(320, 240, 320, 240)
    r = ip.result.primary
    check("TC2", r.family == "Đỏ" and ip.canvas._marker is not None and app.panel._cur_hex == r.hex and len(app.panel.history) >= 1,
          f"nhấp vào vùng đỏ → {r.hex} ({r.name_vi}, nhóm {r.family}); có marker; thẻ kết quả và lịch sử được cập nhật")

    # TC3 - bán kính mẫu: khung kính lúp đổi theo, kết quả ổn định hơn
    boxes = {}
    for rad in (0, 15):
        ip.sl_r._cfg["_value"] = rad
        ip._hover = None
        ip._on_hover(320, 240)
        calls = [c for c in app.panel.loupe.calls if c[0] == "create_rectangle"]
        x0, y0, x1, y1 = calls[-1][1][:4]          # khung trắng (vẽ sau cùng)
        boxes[rad] = (x1 - x0)
        app.panel.loupe.calls.clear()
    noisy = np.clip(np.full((200, 200, 3), (60, 120, 200), np.float32) + np.random.default_rng(5).normal(0, 12, (200, 200, 3)), 0, 255).astype(np.uint8)
    pts = [(int(x), int(y)) for x, y in np.random.default_rng(6).integers(30, 170, (40, 2))]
    s0 = np.std([ce.analyze_point(noisy, x, y, 0, with_palette=False).primary.rgb for x, y in pts], axis=0).mean()
    s15 = np.std([ce.analyze_point(noisy, x, y, 15, with_palette=False).primary.rgb for x, y in pts], axis=0).mean()
    exp = lambda r: (2 * r + 1) * 118 / min(41, max(11, 2 * r + 5))   # kính lúp 118 px, số ô = min(41, max(11, 2r+5))
    check("TC3", abs(boxes[0] - exp(0)) < 1 and abs(boxes[15] - exp(15)) < 1 and s15 < s0 / 3,
          f"độ rộng khung kính lúp: r=0 → {boxes[0]:.1f}px, r=15 → {boxes[15]:.1f}px; độ lệch chuẩn màu đo trên vùng nhiễu: {s0:.1f} (r=0) → {s15:.1f} (r=15)")

    # TC4 - chế độ Vùng
    scene = multi_scene()
    ip.set_image(scene, "qua_cau.png"); ip.mode = "Vùng"; ip._apply_mode()
    ip._on_press(110, 50); ip._on_release(110, 50, 390, 330); drain(app, ip)
    res = ip.result
    check("TC4", res is not None and res.mask is not None and ip._overlay_on and len(res.palette) >= 3,
          f"{res.method}: {res.pixel_count:,} điểm ảnh; lớp phủ vật thể bật; bảng màu {len(res.palette)} màu; {res.elapsed_ms:.0f} ms")

    # TC5 - vùng chọn quá nhỏ
    app.toasts.clear()
    ip._on_release(100, 100, 103, 102)
    check("TC5", any("vùng lớn hơn" in t for t in app.toasts), f"thông báo: “{app.toasts[-1] if app.toasts else ''}”; không phát sinh lỗi")

    # TC6 - đũa thần: dung sai lớn → vùng chọn rộng hơn
    areas = [int((ce.magic_wand(scene, 250, 190, tol) > 0).sum()) for tol in (6, 18, 40)]
    ip.mode = "Đũa thần"; ip.sl_t._cfg["_value"] = 18
    ip._on_press(300, 190); drain(app, ip)
    check("TC6", areas[0] <= areas[1] <= areas[2] and areas[0] < areas[2] and ip.result.mask is not None,
          f"diện tích vùng chọn theo dung sai 6 / 18 / 40: {areas[0]:,} / {areas[1]:,} / {areas[2]:,} điểm ảnh")

    # TC7 - tự động tách vật thể
    ip.mode = "Điểm"; ip.auto_detect()
    started = ip.lbl_status._cfg.get("text", "")
    drain(app, ip)
    check("TC7", "Đang phân tích" in started and ip.result is not None and "Tự động" in ip.result.method,
          f"trạng thái ban đầu “{started}”; xong sau {ip.result.elapsed_ms:.0f} ms; màu chính {ip.result.primary.hex}")

    # TC8 - đổi số màu chủ đạo
    ip.set_image(scene, "qua_cau.png"); ip.mode = "Vùng"
    ip._on_press(110, 50); ip._on_release(110, 50, 390, 330); drain(app, ip)
    n = {}
    for k in (3, 6):
        app.seg_k.set(str(k)); app._on_k(str(k)); drain(app, ip)
        n[k] = len(app.panel._palette)
    check("TC8", n[3] <= 3 and n[6] <= 6 and n[3] <= n[6] and n[6] >= 4,
          f"số màu trong bảng sau khi đổi: K=3 → {n[3]} màu, K=6 → {n[6]} màu (không vượt lựa chọn, tự phân tích lại)")

    # TC9 - cân bằng trắng
    tinted = np.clip(scene.astype(np.float32) * np.array([0.72, 0.95, 1.18]), 0, 255).astype(np.uint8)
    ip.set_image(tinted, "am_vang.png"); ip.mode = "Điểm"; ip._last = None
    ip._on_release(20, 20, 20, 20)
    before = app.panel._cur_hex
    app.sw_wb._cfg["_value"] = 1; app._on_wb()
    after = app.panel._cur_hex
    status = ip.lbl_status._cfg.get("text", "")
    check("TC9", before != after and ip.wb_gain is not None and "Cân bằng trắng: R×" in status,
          f"màu đo {before} → {after}; trạng thái: “{status}”")
    app.sw_wb._cfg["_value"] = 0; app._on_wb()

    # TC10 - sao chép
    ip.set_image(red, "do.png"); ip._on_release(320, 240, 320, 240)
    p = app.panel
    p.copy_value("hex"); c_hex = p.clip
    p.copy_value("rgb"); c_rgb = p.clip
    p.copy_all(); c_all = p.clip
    import re
    check("TC10", re.fullmatch(r"#[0-9A-F]{6}", c_hex) and c_rgb.startswith("rgb(") and "HEX:" in c_all and "CMYK:" in c_all and any("sao chép" in t for t in app.toasts),
          f"clipboard: {c_hex} | {c_rgb} | {len(c_all.splitlines())} dòng thông tin; có thông báo “Đã sao chép”")

    # TC11 - xuất CSV
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "lịch sử màu.csv")
        result_panel.filedialog = types.SimpleNamespace(asksaveasfilename=lambda **k: path)
        p.add_history(ce.make_color_info((10, 20, 30)), "thử"); p.add_history(ce.make_color_info((250, 20, 30)), "thử")
        p.export_csv()
        raw = open(path, "rb").read()
        rows = list(csv.reader(open(path, encoding="utf-8-sig")))
        check("TC11", raw[:3] == b"\xef\xbb\xbf" and len(rows[0]) == 19 and all(len(r) == 19 for r in rows) and any("Đỏ" in "".join(r) for r in rows),
              f"tệp có BOM UTF-8; {len(rows) - 1} dòng dữ liệu × {len(rows[0])} cột; tiếng Việt đọc lại đúng")

    # TC13 - camera: dời ô, đóng băng, chụp (nguồn khung hình giả lập)
    class FakeStream:
        def __init__(self): self.n = 0; self.stopped = False
        def read(self):
            self.n += 1
            return make_scene((30, 90, 200), seed=self.n % 3)[0]
        def resolution(self): return (640, 480)
        def stop(self): self.stopped = True
    cp = app.pages["camera"]
    app.show_page("camera")
    fs = FakeStream(); cp.stream = fs; cp.running = True
    for _ in range(10):
        cp._t_an = 0; cp._tick()
    live_hex = cp._info.hex
    ev = types.SimpleNamespace(x=300, y=200)
    n0 = (cp.nx, cp.ny); cp._on_click(ev); moved = (cp.nx, cp.ny) != n0
    cp.toggle_freeze(); frozen_frame = cp.frame; cp._tick(); same = cp.frame is frozen_frame
    cp.capture()
    check("TC13", moved and same and app.current_page == "image" and ip.orig is not None and live_hex.startswith("#"),
          f"ô lấy mẫu dời theo nhấp chuột; khi đóng băng khung hình không đổi; “Chụp & phân tích sâu” chuyển sang trang ảnh (màu camera {live_hex})")

    # TC14 - không có camera
    warns = []
    sys.modules["ui.camera_page"].messagebox = types.SimpleNamespace(showwarning=lambda *a, **k: warns.append(a))
    app.show_page("camera"); cp.stream = None; cp.running = False
    cp.cam_var.get = lambda: "Camera 0"
    t0 = time.time()
    ok_cam = CameraStream(0).open()
    cp.start_camera()
    for _ in range(300):
        time.sleep(0.02); app._poll()
        if not cp.opening: break
    check("TC14", (not ok_cam) and warns and not cp.running and (time.time() - t0) < 15,
          f"CameraStream.open() = {ok_cam} (máy kiểm thử không có camera); hiện hộp thoại cảnh báo; ứng dụng không treo ({time.time() - t0:.1f}s)")

    # TC15 - đóng ứng dụng khi camera đang chạy
    fs2 = FakeStream(); cp.stream = fs2; cp.running = True
    destroyed = []
    app.destroy = lambda: destroyed.append(True)
    app._on_close()
    check("TC15", fs2.stopped and destroyed and not cp.running, "camera được nhả (stop) trước khi hủy cửa sổ")

    # TC16 - chủ đề sáng/tối (chỉ kiểm tra logic gọi đổi chủ đề)
    app.sw_theme._cfg["_value"] = 1; app._on_theme()
    check("TC16", CTK.mode_log and CTK.mode_log[-1] == "light", "công tắc “Giao diện sáng” gọi đổi chủ đề sang light (hiển thị thực tế cần xem bằng mắt)")

    print("\nTổng kết:", sum(v[0] for v in RESULTS.values()), "/", len(RESULTS), "kịch bản đạt")
    return all(v[0] for v in RESULTS.values())


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
