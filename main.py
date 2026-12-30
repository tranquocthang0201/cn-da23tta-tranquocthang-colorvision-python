"""ColorVision - Ứng dụng nhận diện màu sắc của vật thể (qua ảnh & camera).

Chạy:  python main.py
"""
import sys


def _check_dependencies():
    missing = []
    for mod, pip_name in (("cv2", "opencv-python"), ("numpy", "numpy"), ("PIL", "Pillow"),
                          ("customtkinter", "customtkinter"), ("openpyxl", "openpyxl")):
        try:
            __import__(mod)
        except ImportError:
            missing.append(pip_name)
    if missing:
        print("Thiếu thư viện:", ", ".join(missing))
        print("Cài đặt bằng lệnh:  pip install -r requirements.txt")
        sys.exit(1)


if __name__ == "__main__":
    _check_dependencies()
    from ui.app import App
    App().mainloop()
