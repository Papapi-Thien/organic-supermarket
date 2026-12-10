# NOTES: Nhật Ký Dự Án, Bản Đồ Backend và Nhật Ký Lỗi 5 Bước

## 1. Quyết định kỹ thuật và nghiệp vụ quan trọng
- **Ngưỡng cảnh báo hạn sử dụng (Phân hệ 1: Màn hình Lô hàng):**
  - Lô còn hàng (`quantity > 0`) và còn `<= 3` ngày (gồm cả lô hết hạn hôm nay `0` ngày và lô cũ đã quá hạn `< 0` ngày): nhóm `urgent`, tô nền đỏ nhạt.
  - Lô còn hàng (`quantity > 0`) và còn từ `4` đến `7` ngày: nhóm `warning`, tô nền vàng nhạt.
  - Lô còn hàng (`quantity > 0`) và còn `> 7` ngày: nhóm `safe`, nền trắng.
  - Lô đã hết hàng (`quantity == 0`): tách riêng nhóm `depleted` (`Đã hết hàng`, nền trung tính, xếp cuối bảng) để không báo động đỏ giả.
- **Quy tắc nhập lô mới:**
  - Chặn ngày hết hạn trước hôm nay theo múi giờ cửa hàng `Asia/Ho_Chi_Minh` (trả `422` tiếng Việt), vẫn cho phép nhập lô hết hạn trong ngày hôm nay; ràng buộc DB `CHECK (expires_at >= received_at)`.
  - Giới hạn số lượng mỗi lô từ `1` đến `100.000` (API `POST`) và `0..100.000` ở DB `CHECK` để đồng nhất giữa SQLite và PostgreSQL.
  - Mã lô `lot_code` tự sinh theo mẫu `LOT-YYYYMMDD-<6 ký tự hex>` đảm bảo duy nhất.
- **Chế độ chạy thử cục bộ với dữ liệu mẫu:**
  - Khi `ENVIRONMENT=development` và `DATABASE_URL` trong `backend/.env` đang trống, phân hệ Lô hàng tự động dùng tệp SQLite tạm tại `temp/local_dev.sqlite3` (khóa khởi tạo bằng `threading.Lock`) và nạp sẵn 68 SKU, 88 lô từ `sample-data/organic_inventory_sample.csv` (dịch ngày ngay trong bộ nhớ, không sửa tệp CSV gốc).
  - Sau khi dịch ngày theo ngày hiện tại, 88 lô gồm 14 lô đỏ, 18 lô vàng, 52 lô an toàn và 4 lô đã hết hàng. Khi muốn làm mới lại ngày của dữ liệu mẫu cục bộ, chỉ cần xóa `temp/local_dev.sqlite3` và tải lại trang.
  - Khi điền `DATABASE_URL` trỏ tới Supabase PostgreSQL, hệ thống không tự gọi `create_all` hay tự nạp CSV mẫu; hãy chạy `alembic upgrade head` để tạo bảng kèm RLS.

## 2. Bản đồ thư mục `backend/`
- `backend/app/main.py`: Cửa chính khởi động FastAPI, handler dịch lỗi 422 tiếng Việt và đăng ký router.
- `backend/app/config.py`: Đọc biến môi trường từ `backend/.env` (24 trường cấu hình chuẩn).
- `backend/app/database.py`: Kết nối SQLAlchemy đồng bộ (`psycopg` v3) và `get_inventory_db` hỗ trợ dữ liệu cục bộ ở môi trường `development`.
- `backend/app/models/`: Định nghĩa bảng dữ liệu (`app_metadata.py`, `product.py`, `lot.py`).
- `backend/app/schemas/`: Khuôn kiểm tra dữ liệu đầu vào/đầu ra Pydantic v2 (`auth.py`, `common.py`, `lot.py`).
- `backend/app/routers/`: Các cổng API đồng bộ (`health.py`, `lots.py`).
- `backend/app/services/`: Logic xử lý nghiệp vụ (`health_service.py`, `lot_service.py`, `seed_service.py`).
- `backend/app/integrations/`: Kết nối dịch vụ ngoài (`email_client.py`, `llm_client.py`).
- `backend/alembic/versions/`: Migration lược đồ (`0001_starter_rls_baseline.py`, `0002_create_products_and_lots.py`).

## 3. Nhật ký lỗi 5 bước *(Dùng khi chạy thử và vận hành)*

| Ngày | 1. Tái hiện lỗi | 2. F12 Console/Network | 3. Log FastAPI (`Traceback`) | 4. Dữ liệu PostgreSQL | 5. Cách sửa và Ca test hồi quy |
|---|---|---|---|---|---|
| `YYYY-MM-DD` | *(Ví dụ)* | *(Mã HTTP / lỗi)* | *(Dòng file `.py`)* | *(Trạng thái bản ghi)* | *(Đã sửa và test lại)* |
