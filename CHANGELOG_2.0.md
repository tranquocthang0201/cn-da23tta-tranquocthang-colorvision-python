# ColorVision 2.0 — nâng cấp đồ án

- Giữ trang nhận diện ảnh, camera, lịch sử và mã nguồn gốc trong cấu trúc cũ.
- Thêm `core/studio.py`, `ui/studio_page.py`: 7 công cụ nâng cao.
- Thêm `openpyxl` để xuất Excel; không cần máy chủ, API key hay internet khi sử dụng.
- Giữ trắng/đen khi trích xuất palette mặc định; bảo vệ ảnh kích thước rất nhỏ.
- Tránh tác vụ nhận diện cũ cập nhật kết quả lên ảnh mới; đọc widget trước khi chạy luồng nền.
- Giữ nguyên `chuan.csv` và `ketqua.csv` gốc để không tự thay đổi dữ liệu nghiên cứu. `ketqua.csv` là kết quả cũ, hãy chạy lại sau khi xác minh màu chuẩn.
- Báo cáo hỗ trợ Excel; chưa có PDF. Batch và thực nghiệm xuất CSV. Batch duyệt ảnh trong thư mục đã chọn, không duyệt thư mục con.
- Các phép đo phụ thuộc thiết bị và ánh sáng; không tuyên bố độ chính xác màu vật lý.
- Kiểm thử core và GUI giả lập; chưa xác nhận hiển thị CustomTkinter thật/webcam vật lý trong môi trường kiểm thử.
