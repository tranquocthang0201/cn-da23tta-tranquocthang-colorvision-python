"""Các nghiệp vụ phân tích nâng cao, độc lập với giao diện.

Màu đo được là màu quan sát trong ảnh, không phải màu vật lý đã hiệu chuẩn.
"""
from __future__ import annotations
import csv
import time
from pathlib import Path
from io import BytesIO
from dataclasses import dataclass
import cv2
import numpy as np
from PIL import Image
from . import color_engine as ce
from .color_names import delta_e2000, rgb_to_lab
from .imageio import load_image_bgr

METHODS = ('Điểm', 'Vùng + GrabCut', 'Đũa thần', 'Tự động')
CORRECTIONS = ('Không hiệu chỉnh', 'Gray-World', 'Gamma 0.7', 'CLAHE (Lab)')
EXTENSIONS = {'.jpg', '.jpeg', '.png', '.bmp', '.webp', '.tif', '.tiff'}


def correct(img, method):
    if method == CORRECTIONS[0]:
        return img.copy()
    if method == CORRECTIONS[1]:
        return ce.gray_world(img)
    if method == CORRECTIONS[2]:
        lut = np.rint(255 * (np.arange(256) / 255) ** .7).astype(np.uint8)
        return cv2.LUT(img, lut)
    if method == CORRECTIONS[3]:
        lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
        lab[:, :, 0] = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(lab[:, :, 0])
        return cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)
    raise ValueError('Phương pháp hiệu chỉnh không hợp lệ')


def distances(a, b):
    """a, b là RGB; ΔE76 và ΔE00 được tính trong CIE Lab."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    la, lb = rgb_to_lab(a), rgb_to_lab(b)
    return float(np.linalg.norm(a-b)), float(np.linalg.norm(la-lb)), float(delta_e2000(la, lb))


def validate_mask(img, mask):
    if mask is None or mask.shape != img.shape[:2] or not np.any(mask):
        raise ValueError('Vùng phân tích rỗng hoặc không hợp lệ')
    return mask > 0


def point_mask(img, x, y, radius=3):
    h, w = img.shape[:2]
    x, y = int(np.clip(x, 0, w-1)), int(np.clip(y, 0, h-1))
    m = np.zeros((h, w), np.uint8)
    m[max(0,y-radius):min(h,y+radius+1), max(0,x-radius):min(w,x+radius+1)] = 255
    return m


def comparison(original, processed, mask=None, point=None, radius=3):
    """Cùng vùng trên hai ảnh. Dùng màu trung bình bền vững, không so hai mask khác nhau."""
    if original.shape != processed.shape:
        raise ValueError('Hai ảnh phải cùng kích thước')
    if point is not None:
        mask = point_mask(original, *point, radius)
    valid = validate_mask(original, mask)
    # Dùng cùng chỉ số mẫu trên hai ảnh để không đổi vùng so sánh.
    indices = np.flatnonzero(valid)
    if len(indices) > 12000:
        indices = np.random.default_rng(7).choice(indices, 12000, replace=False)
    a = ce.make_color_info(ce.robust_mean_rgb(original.reshape(-1,3)[indices]))
    b = ce.make_color_info(ce.robust_mean_rgb(processed.reshape(-1,3)[indices]))
    return a, b, distances(a.rgb, b.rgb)


class MaskEditor:
    """Mỗi nét cọ là một thao tác undo, tối đa 20 bước."""
    def __init__(self, mask):
        self.mask = (np.asarray(mask) > 0).astype(np.uint8) * 255
        self.initial = self.mask.copy()
        self.history = []
        self.last = None

    def begin(self, x, y, radius, keep):
        self.history.append(self.mask.copy())
        self.history = self.history[-20:]
        self.last = (x, y)
        self.paint(x, y, radius, keep)

    def paint(self, x, y, radius, keep):
        if self.last is None:
            return
        color = 255 if keep else 0
        cv2.line(self.mask, self.last, (x, y), color, max(1, 2*radius))
        cv2.circle(self.mask, (x,y), radius, color, -1)
        self.last = (x, y)

    def end(self):
        self.last = None

    def undo(self):
        self.end()
        if self.history:
            self.mask = self.history.pop()

    def reset(self):
        self.end()
        self.history.append(self.mask.copy())
        self.history = self.history[-20:]
        self.mask = self.initial.copy()


def transparent_image(img, mask):
    valid = validate_mask(img, mask)
    rgba = cv2.cvtColor(img, cv2.COLOR_BGR2RGBA)
    rgba[:,:,3] = valid.astype(np.uint8)*255
    return Image.fromarray(rgba)


@dataclass
class PaletteAnalysis:
    colors: list
    labels: np.ndarray  # -1 = nền; 0..n-1 = cụm màu
    mapped: np.ndarray  # ảnh BGR tái tạo từ các cụm
    count: int
    elapsed_ms: float


def palette_analysis(img, mask, k=5):
    """K-Means Lab trên mẫu; gán mọi pixel tiền cảnh vào tâm màu gần nhất (ΔE76).
    Không loại trắng/đen; tỷ lệ là số pixel thật được gán / tổng pixel mask.
    """
    t = time.perf_counter()
    valid = validate_mask(img, mask)
    pixels = img[valid]
    pal = ce.dominant_colors(pixels, k=k, min_fraction=0, remove_extremes=False)
    rgbs = np.array([np.rint(p[0]).clip(0,255) for p in pal], dtype=np.uint8)
    rgbs = np.unique(rgbs, axis=0)
    centers = rgb_to_lab(rgbs.astype(float))
    ids = np.empty(len(pixels), np.int16)
    for start in range(0, len(pixels), 50000):
        lab = rgb_to_lab(pixels[start:start+50000, ::-1].astype(float))
        ids[start:start+len(lab)] = np.argmin(np.sum((lab[:,None,:]-centers[None,:,:])**2, axis=2),axis=1)
    counts = np.bincount(ids, minlength=len(centers))
    order = [j for j in np.argsort(-counts, kind='stable') if counts[j]]
    lut = np.full(len(centers), -1, np.int16)
    lut[order] = np.arange(len(order))
    labels = np.full(valid.shape, -1, np.int16)
    labels[valid] = lut[ids]
    mapped = np.full_like(img, 120)
    mapped[valid] = rgbs[ids, ::-1]
    colors = [ce.make_color_info(rgbs[j], 100*counts[j]/len(ids)) for j in order]
    return PaletteAnalysis(colors, labels, mapped, len(ids), (time.perf_counter()-t)*1000)


def write_csv(path, rows):
    if not rows:
        raise ValueError('Chưa có dữ liệu để xuất')
    keys = list(dict.fromkeys(k for row in rows for k in row))
    with open(path, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)


def batch(folder, method=CORRECTIONS[0], k=5):
    rows = []
    for path in sorted(Path(folder).iterdir()):
        if not path.is_file() or path.suffix.lower() not in EXTENSIONS:
            continue
        t = time.perf_counter()
        row = {'file': path.name, 'hieu_chinh': method}
        try:
            img = correct(load_image_bgr(str(path)), method)
            result = ce.analyze_auto(img, k)
            c = result.primary
            row.update(hex=c.hex, rgb=c.rgb_text, hsv=c.hsv_text, nhom=c.family,
                       ten=c.name_vi, phuong_phap=result.method, ghi_chu=result.note,
                       bang_mau='; '.join(f'{p.hex}: {p.percent:.1f}%' for p in result.palette), trang_thai='OK' if not result.note else 'Vùng dự phòng')
        except Exception as e:
            row.update(trang_thai='Lỗi', ghi_chu=str(e))
        row['ms'] = round((time.perf_counter()-t)*1000,2)
        rows.append(row)
    return rows


def parse_hex(value):
    h = value.strip().removeprefix('#')
    if len(h) != 6 or any(c not in '0123456789abcdefABCDEF' for c in h):
        raise ValueError('HEX chuẩn phải có 6 ký tự')
    return tuple(int(h[i:i+2],16) for i in (0,2,4))


def evaluate(folder, truth_path, method=CORRECTIONS[0], k=5):
    """Bốn thuật toán trên cùng ảnh. Lỗi tính vào mẫu số accuracy; ΔE chỉ trên mẫu có kết quả."""
    with open(truth_path, encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        if not {'file','hex_chuan'}.issubset(reader.fieldnames or []):
            raise ValueError('CSV cần cột file, hex_chuan')
        truth = list(reader)
    if not truth:
        raise ValueError('CSV không có mẫu')
    rows = []
    root = Path(folder).resolve()
    for r in truth:
        base = dict(file=r['file'], dieu_kien=r.get('dieu_kien','') or 'Không rõ', hex_chuan=r['hex_chuan'], hieu_chinh=method)
        try:
            ref = ce.make_color_info(parse_hex(r['hex_chuan']))
            path = (root / r['file']).resolve()
            if not path.is_relative_to(root):
                raise ValueError('Tên ảnh ngoài thư mục')
            img = correct(load_image_bgr(str(path)), method)
            h,w = img.shape[:2]
            x,y = int(r.get('x') or w//2),int(r.get('y') or h//2)
            if not (0<=x<w and 0<=y<h):
                raise ValueError('Điểm tham chiếu ngoài ảnh đã nạp')
            rw,rh = int(r.get('w') or w//2), int(r.get('h') or h//2)
            rect = (max(0,x-rw//2), max(0,y-rh//2), rw,rh)
            jobs = (lambda: ce.analyze_point(img,x,y,4,with_palette=False),lambda: ce.analyze_rect(img,rect,k),lambda: ce.analyze_wand(img,x,y,18,k),lambda: ce.analyze_auto(img,k))
        except Exception as e:
            for name in METHODS:
                rows.append(dict(base, phuong_phap=name, dung_nhom=0, trang_thai='Lỗi', ghi_chu=str(e)))
            continue
        for name,job in zip(METHODS,jobs):
            t=time.perf_counter()
            try:
                res=job(); c=res.primary
                rows.append(dict(base, phuong_phap=name, hex_do=c.hex, nhom_chuan=ref.family, nhom_do=c.family,
                    dung_nhom=int(c.family==ref.family), dE00=round(distances(ref.rgb,c.rgb)[2],4), ms=round((time.perf_counter()-t)*1000,2),
                    trang_thai='Vùng dự phòng' if res.note else 'OK', ghi_chu=res.note))
            except Exception as e:
                rows.append(dict(base, phuong_phap=name, dung_nhom=0, ms=round((time.perf_counter()-t)*1000,2), trang_thai='Lỗi', ghi_chu=str(e)))
    return rows


def summarize(rows, by_condition=False):
    groups={}
    for r in rows:
        key=(r['phuong_phap'],r['dieu_kien']) if by_condition else (r['phuong_phap'],)
        groups.setdefault(key,[]).append(r)
    result=[]
    for key,rs in groups.items():
        ok=[r for r in rs if r['trang_thai']!='Lỗi']
        ds=[r['dE00'] for r in ok if 'dE00' in r]; ms=[r['ms'] for r in ok if 'ms' in r]
        result.append(dict(phuong_phap=key[0], dieu_kien=key[1] if by_condition else 'Tất cả', n=len(rs),
            thanh_cong=len(ok), loi=len(rs)-len(ok), du_phong=sum(r['trang_thai']=='Vùng dự phòng' for r in rs),
            accuracy=100*sum(r['dung_nhom'] for r in rs)/len(rs), mean_de=float(np.mean(ds)) if ds else None,
            median_de=float(np.median(ds)) if ds else None, mean_ms=float(np.mean(ms)) if ms else None))
    return result


def export_excel(path, original, processed, mask, analysis, name, correction, segmentation):
    """Xuất XLSX có ảnh gốc, hiệu chỉnh, PNG tách nền và bảng màu thật."""
    from openpyxl import Workbook
    from openpyxl.drawing.image import Image as XLImage
    from openpyxl.styles import Font, PatternFill, Alignment
    wb = Workbook(); ws=wb.active; ws.title='Phan tich'
    ws.append(['COLORVISION | BÁO CÁO PHÂN TÍCH'])
    ws.append(['Ảnh',name]); ws.append(['Hiệu chỉnh',correction]); ws.append(['Vùng',segmentation]); ws.append(['Thuật toán màu','K-Means Lab + gán pixel ΔE76']); ws.append(['Pixel',analysis.count]); ws.append(['Thời gian phân tích màu (ms)',round(analysis.elapsed_ms,2)])
    ws.append(['Lưu ý','Màu quan sát trong ảnh, không phải màu vật lý đã hiệu chuẩn.'])
    ws.append(['Thứ hạng','HEX','RGB','HSV','Tên màu','Nhóm màu','Tỷ lệ (%)'])
    for i,c in enumerate(analysis.colors,1):
        ws.append([i,c.hex,c.rgb_text,c.hsv_text,c.name_vi,c.family,round(c.percent,4)])
        cell=ws.cell(ws.max_row,2); cell.fill=PatternFill('solid',fgColor=c.hex[1:]); cell.font=Font(color=ce.best_text_color(c.rgb)[1:],bold=True)
    for row in (1,9):
        for cell in ws[row]:
            cell.fill=PatternFill('solid',fgColor='223A52'); cell.font=Font(color='FFFFFF',bold=True)
    for col,width in zip('ABCDEFG',[24,55,24,28,28,22,16]):ws.column_dimensions[col].width=width
    ws.freeze_panes='C10'
    pics=wb.create_sheet('Hinh anh')
    for title,img,anchor,row in [('Ảnh gốc',Image.fromarray(cv2.cvtColor(original,cv2.COLOR_BGR2RGB)),'A2',1),('Ảnh hiệu chỉnh',Image.fromarray(cv2.cvtColor(processed,cv2.COLOR_BGR2RGB)),'J2',1),('Ảnh tách nền',transparent_image(processed,mask),'A23',22),('Bản đồ cụm',Image.fromarray(cv2.cvtColor(analysis.mapped,cv2.COLOR_BGR2RGB)),'J23',22)]:
        pics[f'{anchor[0]}{row}']=title
        img.thumbnail((440,340)); buf=BytesIO(); img.save(buf,format='PNG');buf.seek(0)
        pics.add_image(XLImage(buf),anchor)
    wb.save(path)
