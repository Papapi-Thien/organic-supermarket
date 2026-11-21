# Hướng Dẫn Triển Khai Hybrid Cloud (Cloudflare Pages và CloudFly VPS)

Tài liệu này tóm tắt quy trình dựng môi trường chạy thật cho kiến trúc 3 tầng không mở cổng ứng dụng ra công khai (Zero Open App Ports): giao diện tĩnh trên Cloudflare Pages, máy chủ FastAPI trên CloudFly VPS `Ubuntu 24.04` (`1 vCPU, 1 GB RAM, 20 GB NVMe`) đi qua Cloudflare Zero Trust Tunnel, và cơ sở dữ liệu Supabase PostgreSQL.

## 1. Tối ưu RAM trên VPS Ubuntu 24.04 (Swap 1 GiB và tắt fwupd)

Trên gói VPS `1 GB RAM`, hãy bật `1 GiB` Swap với `vm.swappiness=10` và khóa dịch vụ `fwupd` để giữ trên `600 MiB` RAM trống cho Python và hệ điều hành:

```bash
sudo fallocate -l 1G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
echo 'vm.swappiness=10' | sudo tee /etc/sysctl.d/99-swappiness.conf
sudo sysctl --system

sudo systemctl stop fwupd.service fwupd-refresh.timer || true
sudo systemctl disable fwupd.service fwupd-refresh.timer || true
sudo systemctl mask fwupd.service
```

## 2. Tài khoản deploy riêng và quyền sudoers tối thiểu

Không dùng tài khoản `root` cho GitHub Actions. Hãy tạo tài khoản riêng (ví dụ `deploy`), cấp quyền sở hữu thư mục `/opt/organic-store`, thêm khóa công khai SSH vào `/home/deploy/.ssh/authorized_keys`, và tạo tệp `/etc/sudoers.d/organic-backend` chỉ cấp `NOPASSWD` cho đúng hai lệnh quản lý dịch vụ:

```text
deploy ALL=(root) NOPASSWD: /usr/bin/systemctl restart organic-backend, /usr/bin/systemctl is-active organic-backend
```

Đặt quyền an toàn `sudo chmod 0440 /etc/sudoers.d/organic-backend` và kiểm tra cú pháp bằng `sudo visudo -cf /etc/sudoers.d/organic-backend`.

## 3. Dịch vụ systemd chạy Uvicorn nội bộ

Tạo môi trường ảo Python 3.12 tại `/opt/organic-store/backend/.venv`, điền `/opt/organic-store/backend/.env` với `ENVIRONMENT=production` và `CORS_ORIGINS=["https://app.<ten-mien>","https://<du-an>.pages.dev"]`, sau đó tạo `/etc/systemd/system/organic-backend.service`:

```ini
[Unit]
Description=Organic Store FastAPI Backend
After=network.target

[Service]
User=deploy
Group=deploy
WorkingDirectory=/opt/organic-store/backend
EnvironmentFile=/opt/organic-store/backend/.env
ExecStart=/opt/organic-store/backend/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1 --proxy-headers --forwarded-allow-ips="127.0.0.1"
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
```

Lưu ý: bắt buộc giữ `--workers 1` để tiết kiệm RAM và tránh chạy lặp công việc định kỳ `APScheduler`; cờ `--proxy-headers --forwarded-allow-ips="127.0.0.1"` giúp ứng dụng nhận đúng giao thức HTTPS từ tunnel nội bộ. Kích hoạt bằng `sudo systemctl daemon-reload && sudo systemctl enable --now organic-backend`.

## 4. Cloudflare Tunnel (HTTP/2) và tường lửa UFW

- Cấu hình `cloudflared` chạy với giao thức HTTP/2 ổn định trên mạng VPS (`cloudflared --protocol http2 tunnel run --token <TUNNEL_TOKEN>`), ánh xạ tên miền `https://api.<ten-mien>` trỏ thẳng vào `http://127.0.0.1:8000` (không dựng thêm Nginx và không mở cổng `80`, `443` hay `8000`).
- Khóa tường lửa UFW, chỉ mở duy nhất cổng SSH `22/tcp`:

```bash
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow 22/tcp
sudo ufw --force enable
```

## 5. Triển khai Frontend lên Cloudflare Pages (SPA)

- Kết nối kho mã nguồn lên Cloudflare Pages với `Root directory`: `frontend`, `Build command`: `npm run build`, và `Build output directory`: `dist`.
- Khai báo biến môi trường khi build: `NODE_VERSION=22` (tương thích Vite 7) và `VITE_API_BASE_URL=https://api.<ten-mien>`.
- Không tạo `404.html` hoặc `_redirects` trong `frontend/public/` để Cloudflare Pages tự kích hoạt chế độ SPA trả `/index.html` cho các đường dẫn con của Vue Router.

## 6. Biến GitHub Actions và bàn giao sau khóa học

- Khai báo GitHub Secrets cho workflow `.github/workflows/deploy-backend-vps.yml`: `VPS_HOST`, `VPS_USERNAME`, `SSH_PRIVATE_KEY`, `VPS_APP_DIR` (ví dụ `/opt/organic-store`), và biến tùy chọn `PUBLIC_API_BASE_URL` (`https://api.<ten-mien>`).
- **Quy trình bàn giao VPS trong tối đa 14 ngày sau khóa học:** Chuyển hệ thống sang VPS đứng tên học viên, nối lại Cloudflare Tunnel và xoay mới toàn bộ 4 khóa bí mật gồm `DATABASE_URL`, `JWT_SECRET`, `EMAIL_API_KEY`, `AI_API_KEY` trước khi xóa VPS thực hành tạm.
- **Lưu ý gói Supabase Free:** Dự án Supabase miễn phí sẽ tự động tạm dừng (pause) sau 7 ngày liên tiếp không phát sinh truy cập. Nếu thấy cảnh báo không kết nối được cơ sở dữ liệu sau kỳ nghỉ dài, hãy đăng nhập bảng điều khiển Supabase bấm khôi phục dự án trước khi chạy lại dịch vụ.
