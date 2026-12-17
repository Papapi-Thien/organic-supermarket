# Starter Repo 3 Tầng Quản Lý Cửa Hàng Thực Phẩm Hữu Cơ (Techzen Academy · AI Vibe Coding)

Kho mã nguồn khởi đầu dành cho học viên xây dựng ứng dụng quản lý cửa hàng thực phẩm hữu cơ theo kiến trúc 3 tầng rõ ràng, an toàn và dễ tự vận hành sau khóa học:

- **Tầng 1 (`frontend/`):** Giao diện web Vue 3 + Vite 7 + Tailwind CSS, chỉ gọi dữ liệu qua biến `VITE_API_BASE_URL` (không lưu khóa bí mật phía trình duyệt).
- **Tầng 2 (`backend/`):** Máy chủ Python 3.12 + FastAPI + Pydantic + SQLAlchemy 2.x đồng bộ (`psycopg` v3) + Alembic, xử lý kiểm tra phân quyền, tồn kho theo lô hạn dùng sớm nhất (FEFO) và tích hợp Email/AI.
- **Tầng 3 (Cơ sở dữ liệu):** Supabase PostgreSQL thuần, bật Row Level Security (RLS) và ràng buộc toàn vẹn `CHECK` ngay từ bước khởi tạo bảng.

## 1. Công cụ cần cài sẵn

Trước khi bắt đầu, hãy kiểm tra máy tính đã cài đúng hai công cụ sau:

- **Python 3.12** (khuyến nghị đúng nhánh `3.12.x` để tương thích trọn bộ thư viện biên dịch sẵn).
- **Node.js 22 LTS** (hoặc phiên bản `>= 20.19` theo yêu cầu của Vite 7).

## 2. Chạy thử trên máy cá nhân trong 5 phút

Mở cửa sổ dòng lệnh tại thư mục gốc của kho mã nguồn và thực hiện lần lượt theo hệ điều hành của bạn.

### Dành cho Windows (PowerShell)

```powershell
# Bước 1: Tạo môi trường ảo Python 3.12 tại backend/.venv và cài thư viện
py -3.12 -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install -r backend/requirements-dev.txt

# Bước 2: Cài đặt thư viện giao diện trong thư mục frontend/
Push-Location frontend
npm.cmd install
Pop-Location

# Bước 3: Sao chép tệp biến môi trường mẫu
Copy-Item backend\.env.example backend\.env
Copy-Item frontend\.env.example frontend\.env.local

# Bước 4: Làm mới ngày hạn sử dụng bộ dữ liệu mẫu CSV theo ngày hôm nay (UTC+7)
py -3.12 scripts/refresh_sample_dates.py
py -3.12 scripts/refresh_sample_dates.py --check

# Bước 5: Khởi chạy đồng thời Backend và Frontend bằng 1 lệnh
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\dev.ps1
```

*(Nếu bạn đang dùng cửa sổ **Git Bash** trên Windows, vẫn nên gọi trực tiếp script Windows bằng lệnh `powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/dev.ps1` để tự dọn sạch tiến trình con khi bấm `Ctrl + C`.)*

### Dành cho macOS và Linux (Terminal / Bash)

```bash
# Bước 1: Tạo môi trường ảo Python 3.12 tại backend/.venv và cài thư viện
python3 -m venv backend/.venv
backend/.venv/bin/pip install -r backend/requirements-dev.txt

# Bước 2: Cài đặt thư viện giao diện trong thư mục frontend/
(cd frontend && npm install)

# Bước 3: Sao chép tệp biến môi trường mẫu
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env.local

# Bước 4: Làm mới ngày hạn sử dụng bộ dữ liệu mẫu CSV theo ngày hôm nay (UTC+7)
python3 scripts/refresh_sample_dates.py
python3 scripts/refresh_sample_dates.py --check

# Bước 5: Khởi chạy đồng thời Backend và Frontend bằng 1 lệnh
bash scripts/dev.sh
```

## 3. Địa chỉ truy cập khi chạy thử

- **Giao diện ứng dụng:** Luôn mở trình duyệt tại **`http://localhost:5173`**. Tránh gõ `http://127.0.0.1:5173` vì Vite gắn với tên miền `localhost`, trên Windows dễ xảy ra lệch phân giải IPv6 và IPv4 khiến trình duyệt báo không kết nối được.
- **Tài liệu API tự động (Swagger UI):** `http://127.0.0.1:8000/docs`.
- **Kiểm tra nhanh trạng thái máy chủ:** `http://127.0.0.1:8000/api/v1/health/live`.
- Khi muốn dừng cả hai máy chủ, chỉ cần bấm `Ctrl + C` ngay tại cửa sổ đang chạy script.

### Đăng nhập khi chạy thử

Ứng dụng yêu cầu đăng nhập. Khi chạy cục bộ (không điền `DATABASE_URL`), hệ thống tự tạo 3 tài khoản mẫu:

| Vai trò | Email | Mật khẩu |
|---|---|---|
| Chủ cửa hàng | `owner@auaufood.vn` | `Owner@12345` |
| Nhân viên | `staff@auaufood.vn` | `Staff@12345` |
| Khách hàng | `customer@auaufood.vn` | `Customer@12345` |

Phiên đăng nhập hết hạn sau 3 giờ không thao tác, hoặc tối đa 12 giờ. Khi triển khai thật, tạo chủ cửa hàng đầu tiên bằng lệnh chạy một lần trong thư mục `backend/`: `python -m app.scripts.create_owner`.

## 4. Bộ dữ liệu mẫu thực hành FEFO và cảnh báo hạn dùng

Tệp `sample-data/organic_inventory_sample.csv` cung cấp sẵn 68 mặt hàng hữu cơ thuộc 6 nhóm hàng quen thuộc (Rau ăn lá, Củ quả hữu cơ, Trái cây theo mùa, Ngũ cốc và Hạt, Sữa hạt và Đồ uống, Gia vị tự nhiên) với nhiều lô hàng khác hạn dùng để bạn thực hành trừ kho FEFO và gửi email cảnh báo sáng sớm. Mỗi buổi học mới, chỉ cần chạy lại `scripts/refresh_sample_dates.py` để dịch toàn bộ ngày nhập và hạn dùng khớp với ngày hiện tại.

## 5. Tài liệu đồng hành trong kho mã nguồn

- [AGENTS.md](AGENTS.md): Quy tắc kiến trúc 3 tầng cố định, 3 luật làm việc an toàn cùng AI và bảng định tuyến kỹ năng trong `.agents/skills/`.
- [PRD.md](PRD.md): Bản đặc tả sản phẩm 1 trang giúp học viên chốt bài toán, 4 phân hệ lõi và 3 vai trò người dùng từ Buổi 1.
- [NOTES.md](NOTES.md): Nhật ký quyết định nghiệp vụ, bản đồ thư mục `backend/` và bảng theo dõi lỗi 5 bước.
- [deploy/vps/README.md](deploy/vps/README.md): Hướng dẫn triển khai thực tế lên Cloudflare Pages và CloudFly VPS qua Cloudflare Tunnel.

## 6. Tùy chọn từ Buổi 6: Dựng PostgreSQL kiểm thử cục bộ bằng Docker

Ở Buổi 2 đến Buổi 5 bạn **không cần cài hay chạy Docker** (khi triển khai thật lên CloudFly VPS cũng **không dùng Docker** mà chạy trực tiếp `venv` + `systemd` nối Supabase).

Từ Buổi 6, nếu máy cá nhân đã cài sẵn Docker Desktop và bạn muốn dựng một "kho nháp PostgreSQL" trống để chạy trọn bộ kiểm thử migration/RLS (`TEST_DATABASE_URL`) hoặc thử nghiệm tình huống biên mà không ảnh hưởng dữ liệu trên Supabase, chỉ cần dùng 2 lệnh sau với tệp `backend/docker-compose.test.yml` (cổng nội bộ `127.0.0.1:5439`, có thể đổi qua biến `TEST_PG_PORT`):

```powershell
# Bước 1: Dựng PostgreSQL kiểm thử trống trên cổng 127.0.0.1:5439
docker compose -f backend/docker-compose.test.yml up -d --wait

# Bước 2 (Windows PowerShell): Chạy đủ toàn bộ pytest kèm kiểm thử PostgreSQL + RLS thật
$env:TEST_DATABASE_URL = "postgresql://postgres:organic_test_local@127.0.0.1:5439/organic_test_db"
backend\.venv\Scripts\python.exe -m pytest backend/tests -q -rs
Remove-Item Env:TEST_DATABASE_URL

# Bước 3: Tắt và dọn sạch container kiểm thử sau khi xong
docker compose -f backend/docker-compose.test.yml down -v
```

Trên macOS hoặc Linux, thay Bước 2 bằng:

```bash
TEST_DATABASE_URL="postgresql://postgres:organic_test_local@127.0.0.1:5439/organic_test_db" \
  backend/.venv/bin/python -m pytest backend/tests -q -rs
```
