---
name: deploy-and-verify
description: >-
  Guides Hybrid Cloud deployment (Cloudflare Pages frontend + CloudFly VPS FastAPI backend via
  Cloudflare Zero Trust Tunnel and GitHub Actions SSH), local 1-command run scripts, 5-step
  operational debugging, and high-risk boundary verification. Use this skill when editing
  deploy/, .github/workflows/, local runner scripts, environment templates, or running
  end-to-end verification and debugging.
---

# Hybrid Cloud Deployment, Local Runner & Verification (`deploy/`, CI/CD & Debug)

Quy chuẩn triển khai kế thừa thực chiến từ kiến trúc Hybrid Cloud (Zero Open App Ports), tinh gọn để học viên dễ vận hành và tự bảo trì sau khóa học.

---

## 1. Kiến trúc triển khai 3 tầng Hybrid Cloud

- **Frontend (`frontend/` → Cloudflare Pages):**
  - Build command: `npm run build`, Output directory: `dist`, Root directory: `frontend`.
  - Biến môi trường trên Cloudflare Pages chỉ có `VITE_API_BASE_URL=https://api.<ten-mien>`.
  - **SPA fallback tự động:** Không tạo tệp `404.html` ở gốc `frontend/public/` hoặc `dist/` — Cloudflare Pages sẽ tự kích hoạt chế độ SPA (trả `/index.html` với mã `200` cho mọi đường dẫn con). Không tạo `_redirects` với luật `/* /index.html 200` để tránh cảnh báo vòng lặp vô hạn từ trình kiểm tra của Cloudflare.
- **Backend (`backend/` → CloudFly VPS `Ubuntu 24.04`):**
  - Cấu hình tiêu chuẩn: `1 vCPU · 1 GB RAM · 20 GB NVMe`, bắt buộc bật **`1 GiB Swap`** (`vm.swappiness=10`) và gỡ/khóa `fwupd` để giải phóng RAM trống (`> 600 MiB`).
  - Chạy bằng `Python 3.12 .venv` + dịch vụ `systemd` với lệnh Uvicorn:
    `uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1 --proxy-headers --forwarded-allow-ips="127.0.0.1"`
    *(bắt buộc `--workers 1` để `APScheduler` không chạy nhân bản và tiết kiệm RAM trên VPS 1 GB; `--proxy-headers --forwarded-allow-ips="127.0.0.1"` để nhận đúng scheme HTTPS/IP khi đứng sau tunnel cục bộ)*.
  - Chỉ nghe nội bộ `127.0.0.1:8000`; đưa ra Internet qua **`cloudflared` Zero Trust Tunnel** trỏ thẳng `https://api.<ten-mien>` → `http://127.0.0.1:8000` (đóng toàn bộ cổng web/API công khai `80/443/8000`; chỉ mở SSH bằng khóa riêng cho CI/CD). *(Chủ đích tinh giản không dựng thêm Nginx reverse proxy để học viên dễ vận hành và tự bảo trì.)*
- **CORS trên môi trường thật:**
  - `CORS_ORIGINS` trong `backend/.env` chỉ liệt kê đúng tên miền Frontend được phép (ví dụ `["https://app.<ten-mien>","https://<du-an>.pages.dev"]`).

---

## 2. Chuẩn Script Triển Khai & GitHub Actions CI/CD

1. **`deploy/vps/deploy-backend.sh` (luôn lưu định dạng xuống dòng `LF`):**
   - Bắt đầu bằng `set -euo pipefail`.
   - Đọc đường dẫn ứng dụng và tên dịch vụ `systemd` từ biến cấu hình có giá trị mặc định an toàn (không hardcode tên dự án khác hay thông tin bí mật).
   - Trình tự 4 bước chuẩn:
     1. Kích hoạt `.venv` và cài/cập nhật thư viện `pip install -r requirements.txt`.
     2. Chạy `alembic upgrade head`.
     3. Khởi động lại dịch vụ `sudo systemctl restart <service-name>`.
     4. Chạy vòng lặp kiểm tra sức khỏe cục bộ (retry 3 lần) vào **`http://127.0.0.1:8000/api/v1/health/ready`** (xác nhận ứng dụng chạy **và** kết nối PostgreSQL thành công sau migration) — fail rõ ràng nếu sau tối đa số lần thử vẫn không trả `200`, **không** in nội dung `.env` hay log nhạy cảm ra màn hình CI.
2. **`.github/workflows/deploy-backend-vps.yml`:**
   - Kích hoạt trên `push` nhánh `main` (chỉ khi thay đổi `backend/**` hoặc `deploy/vps/**`, bỏ qua test/doc) và hỗ trợ chạy tay `workflow_dispatch`.
   - Đẩy qua SSH sử dụng GitHub Secrets (`VPS_HOST`, `VPS_USERNAME`, `SSH_PRIVATE_KEY`, `VPS_APP_DIR`) — tuyệt đối không ghi IP, user hay khóa riêng trực tiếp trong file YAML.
   - Sau bước SSH, kiểm tra công khai `GET https://api.<ten-mien>/api/v1/health/live` trả `200` (nếu có cấu hình biến `PUBLIC_API_BASE_URL`); giữ `/api/v1/health/ready` chỉ phục vụ kiểm tra loopback nội bộ (hoặc không trả chi tiết hạ tầng ra Internet).

---

## 3. Script chạy cục bộ 1 lệnh (Đa nền tảng Windows + macOS)

- Cung cấp script gọn cho cả **Windows PowerShell** (`scripts/dev.ps1`) và **macOS/Linux Bash** (`scripts/dev.sh`, định dạng `LF`):
  - Tự kiểm tra tồn tại `backend/.env` và `frontend/.env.local` (nếu thiếu thì nhắc rõ copy từ `.env.example`, không tự đoán bí mật).
  - Tự phát hiện hoặc nhắc cài `.venv` / `node_modules`.
  - Khởi chạy đồng thời Backend (`http://localhost:8000`, Swagger tại `/docs`) và Frontend (`http://localhost:5173`), dừng sạch cả hai khi bấm `Ctrl + C`.

---

## 4. Quy trình Debug 5 bước *(Giai đoạn chạy thử & vận hành)*

Khi gặp lỗi trong quá trình chạy thử hoặc vận hành thật, luôn lần dấu đúng 5 bước — **không đoán mò**:
1. **Tái hiện lỗi:** Ghi rõ thao tác bấm, tài khoản đang đăng nhập và kết quả sai so với kỳ vọng.
2. **Soi trình duyệt (`F12`):** Xem tab `Console` (lỗi giao diện) và `Network` (URL gọi, mã HTTP `400/401/403/422/500`, payload gửi/nhận).
3. **Đọc log máy chủ FastAPI:** Xem terminal cục bộ hoặc trên VPS chạy `sudo journalctl -u <ten-dich-vu> -n 100 --no-pager` (đọc `Traceback` từ dòng cuối ngược lên tệp trong `backend/app/`).
4. **Đối chiếu dữ liệu PostgreSQL:** Kiểm tra bản ghi thật trong bảng Supabase (`products`, `lots`, `orders`, `order_items`) xem lệch ở dữ liệu hay ở logic.
5. **Sửa nhỏ & Kiểm thử hồi quy:** Sửa đúng điểm gây lỗi, chạy lại ca lỗi vừa gặp + ít nhất 2 ca liên quan để chắc chắn không làm hỏng tính năng cũ.

---

## 5. Checklist kiểm định Vùng Rủi Ro Cao & Bàn giao sau khóa

- **3 ca biên tối thiểu trước khi chốt các tính năng nhạy cảm:**
  1. *Tiền & số lượng:* Giá/số lượng `<= 0`, làm tròn tiền, đơn có nhiều dòng hàng khác nhau.
  2. *Kho FEFO & đồng thời:* 1 món trừ xuyên qua 2 lô hạn dùng tăng dần; 2 người cùng mua món cuối; hủy đơn 2 lần liên tiếp chỉ hoàn kho đúng 1 lần.
  3. *Bảo mật & quyền:* Gọi API quản trị khi chưa đăng nhập (`401`), bằng tài khoản Nhân viên/Khách (`403`), kiểm tra `git status` & `git diff` chắc chắn không lọt `.env` hay khóa bí mật.
- **Lưu ý bàn giao VPS sau khóa học (trong tối đa 14 ngày):**
  - Dựng lại môi trường trên tài khoản CloudFly đứng tên học viên, nối lại Cloudflare Tunnel và **xoay mới toàn bộ 4 khóa bí mật** (`DATABASE_URL`, `JWT_SECRET`, `EMAIL_API_KEY`, `AI_API_KEY`) trước khi xóa VPS tạm.
  - Nhắc học viên gói **Supabase Free tự tạm dừng nếu không có truy cập liên tục 7 ngày**.
