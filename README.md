# ColorVision — Ứng dụng nhận diện màu sắc của vật thể

Đồ án chuyên ngành CNTT · Python · OpenCV · Pillow · CustomTkinter

Ứng dụng desktop có **3 khu vực chức năng chính**:

| Chức năng | Mô tả |
|---|---|
| 🖼 **Nhận diện từ ảnh** | Mở ảnh JPG/PNG/BMP/WEBP/TIFF (hoặc dán bằng Ctrl+V). Đo màu theo **điểm**, **vùng kéo thả** (tự tách vật thể khỏi nền) hoặc **đũa thần** (nhấp vào vật thể). Có nút **Tự động tách vật thể**. |
| 🔬 **Phân tích nâng cao (Studio 2.0)** | 7 công cụ hiệu chỉnh, chỉnh mask, phân bố màu, so sánh, báo cáo Excel, hàng loạt và thực nghiệm. |
| 📷 **Nhận diện từ camera** | Đọc màu **thời gian thực** trong ô vuông lấy mẫu (nhấp/kéo để di chuyển), làm mượt chống nhấp nháy, **đóng băng** khung hình, **chụp & phân tích sâu** sang trang ảnh, lưu ảnh. |

Mỗi kết quả đều hiển thị: **tên màu (Việt/Anh)**, **HEX, RGB, HSV, HSL, CMYK, CIE Lab**, nhóm màu, sắc độ, độ sai khác ΔE so với màu chuẩn gần nhất, **bảng màu chủ đạo** (kèm % diện tích), **kính lúp điểm ảnh**, **lịch sử** chọn màu (xuất CSV), nút sao chép từng mã.

---

## Mới trong ColorVision 2.0

Mở ảnh ở trang **Nhận diện từ ảnh**, chọn điểm/vùng hoặc tách tự động. Vào **Phân tích nâng cao** trên thanh bên và bấm **Lấy ảnh từ trang nhận diện** để chuyển ảnh gốc cùng mặt nạ hiện tại. Hoặc bấm **Mở ảnh mới** ngay trong Studio (mask ban đầu là toàn ảnh).

| Tab | Cách dùng |
|---|---|
| Hiệu chỉnh | Chọn Gray-World, Gamma 0.7, CLAHE trên L của Lab hoặc không hiệu chỉnh. Bấm một điểm trên ảnh để so sánh cùng vị trí hoặc dùng mask hiện tại. ΔE chỉ đo sự thay đổi; không khẳng định độ chính xác. |
| Tách nền | Tách tự động hoặc dùng toàn ảnh, vẽ cọ Giữ vật thể / Xóa nền. Thay đổi bán kính, xem mask trắng đen, hoàn tác tối đa 20 nét, khôi phục mask ban đầu và xuất PNG trong suốt. |
| Bảng màu | Bấm Phân tích bảng màu để xem cụm K-Means Lab, thanh tỷ lệ, màu chủ đạo và bản đồ màu. Tỷ lệ tính trên tất cả pixel được giữ trong mask, không loại trắng/đen. |
| So sánh màu | Nạp ảnh A/B hoặc chọn Dùng ảnh hiện tại ở cả hai bên; bấm hai điểm độc lập. Hiển thị khoảng cách RGB, ΔE76 và ΔE2000. |
| Xuất báo cáo | Xuất Excel (.xlsx) có ảnh gốc, ảnh hiệu chỉnh, ảnh tách nền, bản đồ cụm, bảng RGB/HEX/HSV/tên màu/tỷ lệ, thuật toán và thời gian phân tích. |
| Hàng loạt | Chọn thư mục ảnh, phương pháp hiệu chỉnh, bấm Chạy và xuất CSV. Tách nền tự động; nếu GrabCut thất bại, ghi chú vùng dự phòng. |
| Thực nghiệm | Chọn thư mục ảnh và CSV màu chuẩn; chạy Điểm, Vùng + GrabCut, Đũa thần, Tự động. Xem accuracy nhóm màu, ΔE00, thời gian, lỗi, fallback; xuất CSV chi tiết và tổng hợp theo phương pháp/điều kiện sáng. |

**Lưu ý:** Các tab Hiệu chỉnh, Tách nền, Bảng màu và Xuất báo cáo dùng chung ảnh và mask của Studio. Chỉnh mask/hiệu chỉnh sẽ vô hiệu hóa bảng màu cũ, cần phân tích lại. Các ảnh A/B trong tab so sánh là bản sao độc lập. Studio không tự ghi đè ảnh gốc hay vùng chọn của trang nhận diện.

CSV thực nghiệm: `file,vat_the,dieu_kien,hex_chuan,x,y,w,h`. `file,hex_chuan` bắt buộc, các cột còn lại tùy chọn. x/y là điểm thuộc vật thể trên ảnh đã nạp (ảnh dài hơn 3200 px bị thu nhỏ), w/h là kích thước vùng quanh điểm. Nếu bỏ trống dùng tâm ảnh và khung mặc định. Bấm Dữ liệu mẫu để dùng `anh_thuc/` + `chuan.csv` gốc; cần xác minh màu chuẩn trước khi dùng số liệu vào báo cáo. Lỗi được tính là không đúng nhóm trong accuracy; ΔE/time chỉ tổng hợp trên mẫu có kết quả. Fallback có nhãn riêng. Chỉ số không thay thế thiết bị đo màu hiệu chuẩn.

Chạy kiểm thử mới từ thư mục project:

```bash
python -m unittest discover -s tests -p test_studio.py -v
python tests/test_studio_gui.py
python tests/test_gui_logic.py
```

Hai script GUI dùng đối tượng giả lập, không thay cho kiểm tra cửa sổ thật và webcam trên máy tính.

---

## 1. Cài đặt & chạy trong VS Code

Yêu cầu: **Python 3.10 trở lên** (khuyên dùng 3.10–3.12), có tkinter (bản Python từ python.org trên Windows/macOS đã kèm sẵn).

```bash
# 1. Mở thư mục ColorVision bằng VS Code  (File > Open Folder)
# 2. Mở Terminal trong VS Code (Ctrl + `) rồi chạy:

python -m venv .venv

# Windows (PowerShell):
.venv\Scripts\Activate.ps1
# macOS / Linux:
source .venv/bin/activate

pip install -r requirements.txt
python main.py
```

Hoặc bấm **F5** trong VS Code (đã cấu hình sẵn trong `.vscode/launch.json`). Nhớ chọn đúng trình thông dịch: `Ctrl+Shift+P` → *Python: Select Interpreter* → chọn `.venv`.

> **Windows PowerShell báo lỗi "running scripts is disabled"?** Chạy một lần:
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`
>
> **Linux:** cần `sudo apt install python3-tk`. **macOS:** lần đầu dùng camera hãy cấp quyền cho VS Code/Terminal trong *System Settings → Privacy & Security → Camera*.

---

## 2. Hướng dẫn sử dụng

**Trang ảnh**
1. Bấm **Mở ảnh…** (Ctrl+O) hoặc **Ctrl+V** để dán ảnh từ clipboard.
2. Chọn chế độ:
   - **Điểm** — nhấp (hoặc giữ & rê chuột) để đo màu. Thanh *Bán kính mẫu* quyết định số điểm ảnh được lấy trung bình quanh con trỏ (0 = đúng 1 pixel).
   - **Vùng** — kéo khung quanh vật thể. Ứng dụng chạy **GrabCut** tách vật thể khỏi nền rồi K-Means; phần nền bị làm tối, viền vật thể được vẽ lên ảnh.
   - **Đũa thần** — nhấp vào vật thể; thanh *Dung sai* càng lớn thì vùng chọn càng rộng.
3. **✨ Tự động tách vật thể** — không cần thao tác, tự tìm vật thể chính ở giữa ảnh.
4. Cuộn chuột để zoom, kéo **chuột phải/giữa** để di chuyển ảnh, nút **Vừa khít** (hoặc phím F) để về khung nhìn ban đầu, **Esc** để đặt lại vùng chọn.

**Trang camera**
1. Chọn camera (Camera 0 là webcam mặc định) → **Bật camera**.
2. Đưa vật thể vào ô vuông (mặc định ở giữa), chỉnh *Ô lấy mẫu*. Nhấp/kéo trên hình để đổi vị trí ô.
3. **Đóng băng** để giữ khung hình và đo nhiều điểm; **Chụp & phân tích sâu** chuyển khung hình sang trang ảnh để dùng Vùng / Đũa thần / Tự động.

**Thanh bên:** chọn số màu chủ đạo (3–6), bật/tắt **cân bằng trắng Gray-World**, đổi giao diện sáng/tối.

---

## 3. Thuật toán (đối chiếu với đề cương)

```
Ảnh/khung hình ──► [Cân bằng trắng Gray-World (tuỳ chọn)]
                    │
                    ├─ Điểm: lấy mẫu (2r+1)², bỏ 25% điểm lệch xa trung vị (Lab)
                    ├─ Vùng: GrabCut ► lọc thành phần liên thông lớn nhất ► mặt nạ vật thể
                    ├─ Đũa thần: bộ lọc song phương ► floodFill trong Lab (dung sai theo L, a, b)
                    └─ Tự động: GrabCut vùng giữa ảnh
                    │
                    ▼
        Loại điểm chói (HSV: V cao, S thấp) & bóng tối sâu (V thấp)
                    │
                    ▼
        K-Means trong không gian Lab ► gộp cụm gần nhau (CIEDE2000 < 6)
                    │
                    ▼
        RGB / HEX / HSV / HSL / CMYK / Lab  +  tên màu (CIEDE2000 với ~180 màu Việt–Anh)
```

| Nội dung đề cương | Vị trí trong mã nguồn |
|---|---|
| ND1 – Không gian màu RGB/HSV/Lab, công thức chuyển đổi | `core/color_names.py` (`rgb_to_lab`), `core/color_engine.py` (`make_color_info`) |
| ND2 – Tiền xử lý, phân đoạn, trích xuất màu chủ đạo | `core/color_engine.py`: `gray_world`, `grabcut_segment`, `magic_wand`, `_drop_extremes`, `dominant_colors` |
| ND3 – Luồng xử lý | sơ đồ ở trên; các hàm `analyze_point / analyze_rect / analyze_wand / analyze_auto / analyze_box` |
| ND4 – Python + OpenCV + Pillow | `core/`, `core/imageio.py` (Pillow: đọc ảnh, EXIF, PNG trong suốt) |
| ND5 – Giao diện | `ui/` (CustomTkinter) |
| ND6 – Thử nghiệm đánh giá | `tests/test_engine.py` |

**Vì sao dùng Lab cho K-Means và so sánh màu?** Khoảng cách trong Lab (đặc biệt CIEDE2000) gần với cảm nhận của mắt người hơn RGB, nên gom cụm và đặt tên màu chính xác hơn.

**Vai trò của HSV:** dùng để loại các điểm chói (phản xạ) và vùng bóng đổ quá tối trước khi tính màu, và để suy ra *nhóm màu theo Hue* (Đỏ, Cam, Vàng, Xanh lá…) — nhóm này ít thay đổi khi độ sáng thay đổi.

---

## 4. Kiểm thử

```bash
python tests/test_engine.py
```

Gồm: đối chiếu CIEDE2000 với dữ liệu chuẩn Sharma, kiểm tra chuyển đổi Lab/HSV/CMYK, độ chính xác phân đoạn (IoU) và **thực nghiệm 10 màu × 6 điều kiện ánh sáng × 4 phương pháp** trên ảnh tổng hợp (có nền nhiều màu, đổ bóng, nhiễu). Kết quả mẫu:

| Điều kiện (ảnh tổng hợp) | ΔE2000 trung bình (phương pháp Điểm) |
|---|---|
| Ánh sáng thường | **0.33** (mắt người khó phân biệt) |
| Ánh vàng / ánh xanh | 7.2 / 6.3 |
| Ánh sáng mạnh | 10.8 |
| Có bóng đổ một phần | 11.2 |
| Thiếu sáng | 23.2 |

- Đúng **nhóm màu theo Hue ≈ 83%** trên toàn bộ điều kiện ánh sáng.
- Thời gian xử lý: Điểm ≈ 1 ms · Đũa thần ≈ 30 ms · Vùng + GrabCut ≈ 0.25 s · Tự động ≈ 0.8 s (có thể khác tuỳ máy).

**Cách đọc bảng:** ở các điều kiện ánh sáng thay đổi, bản thân điểm ảnh *đã bị đổi màu* (ví dụ thiếu sáng làm màu tối đi thật), nên ΔE tăng là hiện tượng vật lý chứ không hẳn lỗi thuật toán. Thuật toán chỉ phục hồi được một phần, nên với báo cáo hãy **chụp ảnh thật** ở nhiều điều kiện ánh sáng và so với màu đã biết (ví dụ bảng màu in sẵn, thẻ X-Rite/ColorChecker hoặc mã màu của sản phẩm), rồi điền vào bảng đánh giá.

⚠️ Cân bằng trắng Gray-World chỉ có lợi khi cảnh có nhiều màu trung hoà; với cảnh bị chi phối bởi một màu nó có thể làm sai lệch (trong thực nghiệm tổng hợp ở trên nó làm kết quả *kém hơn*), vì vậy mặc định để **tắt**.

---


### Kiểm thử bổ sung

```bash
python tests/test_gui_logic.py       # kiểm thử logic giao diện (không cần màn hình/camera): 15 kịch bản TC1–TC16 (trừ TC12)
python tests/evaluate_real.py --images thu_muc_anh --truth chuan.csv --out ketqua.csv   # đo trên ảnh thực tế
```

`evaluate_real.py` đọc tệp `chuan.csv` (cột: `file, vat_the, dieu_kien, hex_chuan` và tuỳ chọn `x, y, w, h`), chạy 4 phương pháp
(Điểm, Vùng + GrabCut, Đũa thần, Tự động) và in ΔE₀₀, nhóm màu, thời gian; có thêm tùy chọn `--wb` để bật cân bằng trắng.

## 5. Mẹo để màu chính xác hơn

- Dùng ánh sáng trắng, đều; tránh ngược sáng, tránh điểm chói trên vật bóng.
- Với camera, đặt vật thể sát ô lấy mẫu, nên dùng *Đóng băng* khi đo.
- Webcam tự động cân bằng trắng/phơi sáng nên màu có thể trôi — đặt một tờ giấy trắng cạnh vật thể và bật *Cân bằng trắng* nếu ánh sáng ám vàng/xanh.
- Tăng *Bán kính mẫu* để giảm nhiễu hạt; để 0 khi cần đúng 1 pixel.
- Vật thể nhiều màu: dùng chế độ **Vùng** hoặc **Tự động** và xem bảng màu chủ đạo.

## 6. Cấu trúc thư mục

```
ColorVision/
├── main.py                 # điểm khởi chạy
├── requirements.txt
├── core/
│   ├── color_names.py      # ~180 tên màu Việt/Anh, Lab, CIEDE2000, nhóm màu
│   ├── color_engine.py     # tách vật thể, K-Means, phân tích, mã màu
│   ├── imageio.py          # đọc ảnh (Unicode, EXIF, alpha)
│   └── camera.py           # luồng đọc camera nền
├── ui/
│   ├── app.py              # cửa sổ chính, thanh bên, cài đặt
│   ├── image_page.py       # trang nhận diện từ ảnh
│   ├── camera_page.py      # trang nhận diện từ camera
│   ├── result_panel.py     # bảng kết quả, bảng màu, lịch sử
│   ├── widgets.py          # canvas zoom/pan, kính lúp, logo
│   └── theme.py            # màu sắc & phông chữ
└── tests/test_engine.py
```

## 7. Hạn chế đã biết

- Ứng dụng đo màu **như camera/màn hình ghi nhận**; không thay thế máy đo màu chuyên dụng (không hiệu chuẩn theo profile của camera).
- GrabCut cần vật thể có độ tương phản tương đối với nền; nếu thất bại ứng dụng tự quay về dùng toàn bộ vùng chọn và báo trong thanh trạng thái.
- Tên màu lấy từ bảng ~180 màu; ΔE hiển thị cho biết tên gần đúng đến mức nào.
- Camera: một số webcam không hỗ trợ độ phân giải 1280×720, ứng dụng dùng độ phân giải mà driver trả về.
