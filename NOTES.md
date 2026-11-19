# NOTES — Nhật Ký Dự Án, Bản Đồ Backend & Nhật Ký Lỗi 5 Bước

## 1. Quyết định kỹ thuật & nghiệp vụ quan trọng
- *(Ghi lại mỗi lần chốt ngưỡng cảnh báo cận date, quy tắc làm tròn, hoặc thay đổi luồng nghiệp vụ.)*

## 2. Bản đồ thư mục `backend/` *(Cập nhật dần trong quá trình học)*
- `backend/app/main.py` — Cửa chính khởi động FastAPI & đăng ký router.
- `backend/app/config.py` — Đọc biến môi trường từ `backend/.env`.
- `backend/app/database.py` — Kết nối tới Supabase PostgreSQL (`SQLAlchemy` đồng bộ + `psycopg`).
- `backend/app/models/` — Định nghĩa cấu trúc bảng dữ liệu.
- `backend/app/schemas/` — Khuôn kiểm tra dữ liệu đầu vào/đầu ra (`Pydantic`).
- `backend/app/routers/` — Các cổng API tiếp nhận yêu cầu từ `frontend/`.
- `backend/app/services/` — Logic xử lý nghiệp vụ (FEFO, đơn hàng, báo cáo).
- `backend/app/integrations/` — Kết nối dịch vụ ngoài (HTTP Email API, LLM API).

## 3. Nhật ký lỗi 5 bước *(Dùng khi chạy thử & vận hành)*

| Ngày | 1. Tái hiện lỗi | 2. F12 Console/Network | 3. Log FastAPI (`Traceback`) | 4. Dữ liệu PostgreSQL | 5. Cách sửa & Ca test hồi quy |
|---|---|---|---|---|---|
| `YYYY-MM-DD` | *(Ví dụ)* | *(Mã HTTP / lỗi)* | *(Dòng file `.py`)* | *(Trạng thái bản ghi)* | *(Đã sửa & test lại)* |
