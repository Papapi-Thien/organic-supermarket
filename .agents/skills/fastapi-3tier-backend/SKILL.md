---
name: fastapi-3tier-backend
description: >-
  Enforces the Techzen 3-tier Python FastAPI backend architecture, synchronous SQLAlchemy 2.x +
  psycopg v3 database patterns, Supabase 2-layer security (Alembic RLS + CHECK constraints),
  JWT RBAC, FEFO row-locking transactions, APScheduler idempotency, HTTP Email APIs, and safe
  LLM Pydantic output validation. Use this skill whenever creating, modifying, reviewing, or
  debugging anything under backend/.
---

# FastAPI 3-Tier Backend Conventions (`backend/`)

Áp dụng quy chuẩn này cho toàn bộ mã nguồn, migration, test và tích hợp bên trong `backend/`.

---

## 1. Cấu trúc thư mục chuẩn & Tech Stack cố định

- **Stack bắt buộc:** `Python 3.12`, `FastAPI`, `Pydantic v2`, **`SQLAlchemy 2.x` (đồng bộ)**, **`psycopg` (v3)**, `Alembic`, `PyJWT`, băm mật khẩu (`pwdlib` hoặc `bcrypt`), `APScheduler`, `httpx`, `pytest`.
- **Bố cục thư mục trong `backend/`:**
  - `app/main.py`: Khởi tạo FastAPI, `CORSMiddleware`, đăng ký router, vòng đời scheduler.
  - `app/config.py`: Đọc cấu hình từ `backend/.env` bằng `pydantic-settings` (`Settings`), không dùng `os.getenv` rải rác không kiểm soát.
  - `app/database.py`: Khởi tạo `create_engine` đồng bộ (`postgresql+psycopg://...`) và `SessionLocal` / dependency `get_db`.
  - `app/models/`: Định nghĩa bảng SQLAlchemy ánh xạ sang PostgreSQL (`products`, `lots`, `orders`, `order_items`, các bảng phụ `users`, `suggestions`, `feedback`, bảng lưu vết gửi mail).
  - `app/schemas/`: Khuôn kiểm tra dữ liệu đầu vào/đầu ra `Pydantic` (`BaseModel`, `Field(gt=0)`, `ge/le`).
  - `app/routers/`: Tiếp nhận HTTP request, kiểm tra quyền `Depends(...)`, gọi xuống `services/`, trả mã HTTP chuẩn.
  - `app/services/`: Xử lý nghiệp vụ lõi (FEFO, tạo/hủy đơn, báo cáo doanh thu, nhập/xuất CSV, tổng hợp dữ liệu cho AI).
  - `app/integrations/`: Adapter độc lập cho HTTP Email API và LLM API (bọc `try/except` + timeout rõ ràng).
  - `alembic/`: Quản lý migration CSDL có phiên bản.

---

## 2. Cơ sở dữ liệu & Bảo mật 2 lớp trên Supabase PostgreSQL

1. **Chuỗi kết nối `DATABASE_URL`:**
   - Dùng driver đồng bộ `postgresql+psycopg://...` kết nối cổng **Session Pooler IPv4 `:5432` kèm `?sslmode=require`** khi chạy với Supabase.
   - SQLite tạm chỉ được dùng cho test logic thuần / schema không phụ thuộc khóa dòng. **Mọi bài test giao dịch FEFO, khóa dòng `.with_for_update()` (tranh chấp món cuối), ràng buộc `CHECK` PostgreSQL và migration `ENABLE ROW LEVEL SECURITY` bắt buộc chạy trên PostgreSQL thật** — tuyệt đối không dùng SQLite để tránh xanh giả vì SQLite bỏ qua `FOR UPDATE`.
2. **Bắt buộc bật RLS trong mọi Alembic migration:**
   - Bảng tạo bằng SQL/Alembic mặc định bị **tắt** Row Level Security trên Supabase. Do đó, mọi câu lệnh `CREATE TABLE` trong migration **bắt buộc** kèm ngay:
     ```sql
     ALTER TABLE public.<ten_bang> ENABLE ROW LEVEL SECURITY;
     ```
   - Kết hợp với việc tắt Data API công khai trên Supabase để đảm bảo `0` cảnh báo bảo mật công khai.
3. **Kiểm tra đầu vào kép (Pydantic + DB `CHECK`):**
   - Mọi giá bán, số lượng tồn, phần trăm giảm giá phải được chặn ở **cả hai lớp**: `Pydantic` tại cổng API (`422`) **và** ràng buộc `CHECK` trên cột PostgreSQL (ví dụ `price > 0`, `quantity >= 0`, `discount_percent BETWEEN 0 AND 100`).

---

## 3. Xác thực JWT & Phân quyền vai trò (`Depends`)

- Luôn băm mật khẩu trước khi lưu DB; không lưu mật khẩu dạng chữ thuần và không ghi mật khẩu/token vào log.
- Mọi endpoint quản trị (nhập/xuất CSV, tạo/sửa sản phẩm, xem báo cáo doanh thu, kích hoạt gửi Email chạy tay, duyệt đề xuất AI) **bắt buộc** gắn `Depends(require_role("owner"))` hoặc tập vai trò được phép (`owner`, `staff`).
- Endpoint của Khách hàng (`customer`) bắt buộc lọc truy vấn theo `current_user.id` từ token JWT đã xác thực — **không** tin `user_id` gửi từ body/query.
- Chỉ giữ mở không cần đăng nhập các route thực sự công khai: danh mục sản phẩm công khai (chỉ đọc), `POST /api/v1/auth/login`, và `GET /api/v1/health/live`. Riêng `GET /api/v1/health/ready` (chạy `SELECT 1` xác nhận kết nối PostgreSQL cho script deploy cục bộ) chỉ chấp nhận gọi trực tiếp từ loopback `127.0.0.1` / `::1` **và không có header `CF-Connecting-IP` / `X-Forwarded-For`** (trả `403`/`404` nếu gọi qua Tunnel/ngoài Internet) và không lộ thông tin DB/stacktrace.
- Thiếu/sai token trả `401 Unauthorized`; sai vai trò trả `403 Forbidden`.

---

## 4. Giao dịch FEFO & Toàn vẹn số liệu

- Khi tạo đơn hàng trừ tồn kho:
  1. Thực hiện toàn bộ trong **01 DB Transaction** duy nhất.
  2. Truy vấn các lô còn hàng (`quantity > 0`) sắp xếp theo `expires_at ASC` kèm khóa dòng **`.with_for_update()`**.
  3. Trừ lần lượt từng lô (tách nhiều dòng `order_items` có `lot_id` rõ ràng nếu 1 món lấy từ nhiều lô).
  4. Nếu tổng tồn không đủ, **`rollback` toàn bộ giao dịch** và trả lỗi nghiệp vụ `400`/`409` rõ ràng (không trừ dở dang).
- Khi hủy đơn hàng: kiểm tra đúng chủ sở hữu hoặc vai trò quản trị, khóa dòng đơn hàng (`with_for_update()`), kiểm tra trạng thái chưa hủy để **hoàn tồn kho đúng 1 lần duy nhất** (chống bấm hủy lặp cộng kho 2 lần).
- Báo cáo doanh thu phải loại trừ rõ các đơn trạng thái `'Đã hủy'`.

---

## 5. Lịch tự động (`APScheduler`), HTTP Email API & LLM API

- **Lịch tự động 07:00 sáng (`Asia/Ho_Chi_Minh`):**
  - Thiết kế cho môi trường chạy Uvicorn **`--workers 1`**.
  - Lưu dấu ngày đã gửi (`last_alert_sent_date`) **trong bảng PostgreSQL** (không lưu trong biến RAM) để chống gửi trùng khi máy chủ hoặc CI/CD khởi động lại.
- **Gửi Email cảnh báo:**
  - Dùng **HTTPS / HTTP Email API** qua `httpx` (ưu tiên Brevo HTTP API hoặc Google Apps Script Web App; Resend sau khi có tên miền riêng). Khóa API đọc từ `backend/.env`, luôn bọc `try/except` và đặt `timeout`.
- **Tích hợp LLM API *(đề xuất giảm giá cận date & phân tích nâng cao)*:**
  - Mọi phép cộng/trừ doanh thu, tốc độ bán 7–30 ngày, số ngày tồn còn lại phải do **Python/SQL tính sẵn** trước khi gửi cho LLM (không bắt LLM tự nhẩm toán).
  - Ép khuôn phản hồi JSON và xác thực bằng schema **`Pydantic`**, sau đó chạy **hậu kiểm Python** (mã SKU phải tồn tại trong DB, `% giảm giá` hoặc giá combo không thấp hơn ngưỡng sàn).
  - Lưu kết quả vào bảng `suggestions` ở trạng thái **`'Chờ duyệt'`**, chỉ áp dụng sau khi Chủ cửa hàng bấm `Phê duyệt`.
- **Chuẩn ngôn từ cho Email cảnh báo, lỗi nghiệp vụ & đề xuất AI:**
  - Tiêu đề/nội dung Email `07:00`, lý do đề xuất giảm giá/combo từ LLM và thông báo lỗi nghiệp vụ (`detail`) phải viết bằng tiếng Việt trực tiếp cho chủ cửa hàng, dẫn đúng số liệu thật do Python tính sẵn.
  - **Không** dùng dấu gạch ngang dài (`—`), câu mở đầu rào đón kiểu chào hàng hay thuật ngữ kỹ thuật nội bộ trong nội dung gửi ra người dùng cuối.

---

## 6. Anti-patterns (Cấm thực hiện)

- **CẤM** dùng `asyncpg` hoặc viết `async def` trộn lẫn với phiên `SQLAlchemy` đồng bộ gây block/lệch chuẩn giáo trình.
- **CẤM** viết nghiệp vụ FEFO, tính tiền hay gọi LLM trực tiếp trong file router (`routers/`) mà không tách xuống `services/` và `integrations/`.
- **CẤM** mở `CORS_ORIGINS=["*"]` kết hợp `allow_credentials=True` trên môi trường chạy thật.
- **CẤM** để endpoint chạy tay gửi Email hoặc nhập/xuất CSV không có `Depends(require_role("owner"))`.
- **CẤM** để sót bí mật (`DATABASE_URL`, `JWT_SECRET`, `AI_API_KEY`, `EMAIL_API_KEY`) trong code, test fixture thật hoặc log lỗi.

---

## 7. Bước kiểm chứng bắt buộc sau khi sửa `backend/`

1. Chạy `pytest` trong `backend/` và xác nhận toàn bộ bài test pass (riêng test FEFO/`with_for_update()`/migration phải xác nhận trên PostgreSQL thật).
2. Nếu có thay đổi model/migration: kiểm tra file migration có `ENABLE ROW LEVEL SECURITY` và chạy thử `alembic upgrade head`.
3. Xác nhận `GET /api/v1/health/live` và `GET /api/v1/health/ready` (cục bộ `127.0.0.1`) đều trả `200`, đồng thời kiểm tra `/docs` (Swagger UI) hiển thị đúng schema/phân quyền.
