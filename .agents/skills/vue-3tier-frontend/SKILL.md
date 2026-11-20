---
name: vue-3tier-frontend
description: >-
  Enforces the Techzen 3-tier Vue 3 + Vite + Tailwind CSS frontend standards, strict API-only
  communication through VITE_API_BASE_URL (zero direct Supabase access or client secrets),
  Vietnamese HTTP error mapping, and human-in-the-loop approval UI patterns. Use this skill
  whenever creating, modifying, reviewing, or debugging anything under frontend/.
---

# Vue 3 Frontend Conventions (`frontend/`)

Áp dụng quy chuẩn này cho toàn bộ giao diện, router, API client và cấu hình trong `frontend/`.

---

## 1. Cấu trúc thư mục chuẩn & Tech Stack cố định

- **Stack bắt buộc:** `Vue 3` (Composition API với `<script setup>`), `Vite`, `Tailwind CSS`, `Vue Router` (HTML5 History Mode `createWebHistory()` tương thích trực tiếp với Cloudflare Pages — không cần hash `#`).
- **Bố cục thư mục trong `frontend/src/`:**
  - `api/` (hoặc `services/`): Chứa 01 module gọi API tập trung đọc `import.meta.env.VITE_API_BASE_URL` và tự động gắn header `Authorization: Bearer <token>`.
  - `views/`: Các màn hình chính theo phân hệ nghiệp vụ.
  - `components/`: Các thành phần giao diện tái sử dụng (nhãn cảnh báo hạn dùng, hộp xác nhận, thanh điều hướng).
  - `router/`: Định nghĩa đường dẫn và điều hướng bảo vệ giao diện theo trạng thái đăng nhập/vai trò.

---

## 2. Ranh giới bảo mật Tầng 1 (Bắt buộc)

1. **`frontend/.env.local` chỉ chứa cấu hình công khai:**
   - Chỉ khai báo `VITE_API_BASE_URL` (ví dụ cục bộ `http://localhost:8000`, triển khai thật `https://api.<ten-mien>`).
   - Cung cấp đầy đủ `frontend/.env.example` với giá trị mẫu cục bộ an toàn.
2. **Không bao giờ bỏ qua tầng Backend:**
   - Tuyệt đối **không** cài `@supabase/supabase-js` hoặc gọi trực tiếp tới Supabase từ trình duyệt.
   - Tuyệt đối **không** đặt khóa CSDL, khóa Email, khóa AI hay mật khẩu mặc định trong mã nguồn `frontend/`.
3. **Phân quyền trên giao diện chỉ là tiện ích UX:**
   - Ẩn/hiện nút quản trị theo vai trò để giao diện gọn gàng, nhưng **không** coi việc ẩn nút là lớp bảo mật — luôn xử lý chuẩn khi Backend trả `401` hoặc `403`.

---

## 3. Chuẩn giao tiếp API, Trạng thái & Thông báo tiếng Việt

- Mọi màn hình gọi API phải có đủ **3 trạng thái rõ ràng**: Đang tải (`loading`), Danh sách trống (`empty`), và Lỗi (`error` kèm nút thử lại).
- Ánh xạ mã lỗi HTTP sang thông báo tiếng Việt thân thiện, không làm trắng trang:
  - `401 Unauthorized`: Xóa phiên đăng nhập cũ và điều hướng về màn hình đăng nhập với thông báo phiên đã hết hạn.
  - `403 Forbidden`: Hiển thị rõ *"Bạn không có quyền thực hiện thao tác này"* (giữ nguyên trang hoặc quay lại khu vực hợp lệ).
  - `422 Unprocessable Entity` / `400 Bad Request`: Hiển thị rõ lý do nhập liệu chưa hợp lệ từ phản hồi Backend.
  - `500` hoặc lỗi mất kết nối mạng: Hiển thị thông báo thân thiện và gợi ý thử lại sau.
- **Luồng Con người phê duyệt (AI Suggestions):**
  - Mọi đề xuất AI (giảm giá lô cận date, dự báo nhập hàng, gợi ý combo) phải hiển thị rõ trạng thái `'Chờ duyệt'`, lý do đề xuất, số liệu tham chiếu và các nút **`Phê duyệt` / `Chỉnh sửa` / `Từ chối`** dành riêng cho Chủ cửa hàng.
- **Chuẩn ngôn ngữ giao diện tiếng Việt (UX Copy):**
  - Nút bấm dùng động từ trực tiếp, rõ hành động (ví dụ: `Đặt hàng`, `Lưu lô mới`, `Phê duyệt`, `Xuất CSV`), không dùng khẩu hiệu tiếp thị sáo rỗng hay câu giật tít.
  - Màn hình chào mừng, trạng thái trống (`empty`), nhãn cảnh báo và thông báo lỗi viết ngắn gọn bằng tiếng Việt đời thường, **không** dùng dấu gạch ngang dài (`—`), **không** nhồi emoji thừa và **không** dịch thô thuật ngữ kỹ thuật ra màn hình khách hàng.
  - Giữ đúng tên gọi vai trò, trạng thái đơn hàng và phân hệ đã chốt trong `PRD.md`.

---

## 4. Anti-patterns (Cấm thực hiện)

- **CẤM** hardcode `http://localhost:8000` rải rác trong component thay vì dùng `VITE_API_BASE_URL` qua module API tập trung.
- **CẤM** lưu hoặc in `JWT` / thông tin nhạy cảm ra `console.log` trên bản build.
- **CẤM** dùng `v-html` với dữ liệu nhập từ người dùng hoặc phản hồi thô từ AI (tránh XSS).
- **CẤM** gọi API trực tiếp bằng nhiều cách không đồng nhất khiến bỏ sót header `Authorization` hoặc bỏ sót xử lý lỗi `401/403`.

---

## 5. Bước kiểm chứng bắt buộc sau khi sửa `frontend/`

1. Chạy `npm run build` trong `frontend/` và xác nhận biên dịch thành công (`0` lỗi).
2. Kiểm tra nhanh bằng tìm kiếm toàn thư mục `frontend/`: không có khóa bí mật, không có `@supabase/supabase-js` hay URL kết nối DB trực tiếp.
3. Mở giao diện trên trình duyệt (`F12 → Network`): xác nhận mọi request dữ liệu chỉ đi tới `VITE_API_BASE_URL` và không có lỗi đỏ trên Console.
