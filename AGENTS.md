# Hướng Dẫn Cho AI Agent — Starter Repo 3 Tầng (Techzen Academy · AI Vibe Coding v1.2)

Tệp này là điểm vào quy chuẩn duy nhất cho mọi AI Agent (Antigravity, Claude Code, Cursor, Codex) làm việc trên kho mã nguồn này.

---

## 1. Kiến trúc 3 tầng cố định (Không tự ý thay đổi)

```text
[Trình duyệt] -> Tầng 1: frontend/ (Vue 3 + Vite + Tailwind CSS · Cloudflare Pages)
                     │ HTTPS REST API (VITE_API_BASE_URL)
                     ▼
                 Tầng 2: backend/  (Python 3.12 + FastAPI + Pydantic + SQLAlchemy 2.x sync/psycopg + Alembic · CloudFly VPS qua Cloudflare Tunnel)
                     │ DATABASE_URL (Session Pooler IPv4 :5432?sslmode=require)
                     ▼
                 Tầng 3: Supabase PostgreSQL (chỉ dùng làm CSDL thuần, tắt Data API công khai)
```

- **`frontend/`**: Chỉ giao tiếp với `backend/` qua `VITE_API_BASE_URL` trong `frontend/.env.local`. Tuyệt đối **không** kết nối trực tiếp tới Supabase từ trình duyệt, **không** cài `@supabase/supabase-js`, **không** lưu khóa CSDL, khóa Email hay khóa AI trong `frontend/`.
- **`backend/`**: Sử dụng **SQLAlchemy 2.x đồng bộ + driver `psycopg` (v3)** để hỗ trợ trực tiếp `?sslmode=require` và giữ mã nguồn dễ đọc ở chặng học Python/FastAPI (không tự ý đổi sang `asyncpg` hay `SQLModel`). Mọi khóa bí mật nằm tập trung trong `backend/.env` (không bao giờ commit).
- **Cơ sở dữ liệu (Supabase PostgreSQL)**: Mọi bảng tạo mới qua Alembic/SQL migration **bắt buộc** đi kèm `ALTER TABLE public.<ten_bang> ENABLE ROW LEVEL SECURITY;` và ràng buộc `CHECK` cho số tiền/số lượng/phần trăm hợp lệ.

---

## 2. Ba Luật Vàng làm việc an toàn ("Harness Lite")

1. **Báo kế hoạch ngắn trước khi sửa code (Plan Gate):**
   - Luôn giao tiếp bằng **tiếng Việt** rõ ràng, giải thích theo ngôn ngữ nghiệp vụ (dễ hiểu cho người mới). Khi viết lời giải thích và các tệp tài liệu (`PRD.md`, `NOTES.md`, `README.md`), dùng câu chữ tự nhiên gần gũi với chủ cửa hàng, tránh lạm dụng dấu gạch ngang dài (`—`), tránh văn dịch thô và câu khẩu hiệu sáo rỗng.
   - Trước khi chỉnh sửa mã nguồn, trình bày kế hoạch ngắn gọn **3–5 gạch đầu dòng** (sửa/tạo tệp nào, làm gì) và **chờ người dùng xác nhận** mới thực thi. *(Ngoại lệ: Khi đang triển khai theo một Implementation Plan / Hardened Plan đã được người dùng phê duyệt rõ ràng trước đó, cổng xác nhận này coi như đã được thỏa mãn — chỉ dừng hỏi lại nếu phát sinh thay đổi vượt phạm vi đã duyệt.)*
   - Làm theo **lát cắt nhỏ**; sau mỗi bước sửa, nêu rõ **1–3 bước kiểm chứng cụ thể** để người dùng tự kiểm tra ngay.
2. **Không tự lưu mốc Git hoặc phá hủy dữ liệu:**
   - Tuyệt đối **không** tự chạy `git commit`, `git push`, `git reset --hard`, hoặc lệnh xóa bảng/xóa dữ liệu thật (`DROP TABLE`, `TRUNCATE`, `DELETE` không điều kiện). Người dùng tự kiểm tra `git diff` và tự commit.
   - Mọi tệp nháp hoặc ghi chú kiểm tra tạm đặt trong `temp/` (đã nằm trong `.gitignore`).
3. **Chốt chặn Vùng Rủi Ro Cao (High-Risk Guardrail):**
   - Bất kỳ thay đổi nào đụng tới **tính tiền/tổng đơn**, **trừ hoặc hoàn tồn kho theo lô hạn sử dụng (FEFO)**, **đăng nhập JWT & phân quyền vai trò**, **biến môi trường `.env`**, hoặc **tính năng AI đề xuất giá/nhập hàng**:
     - Bắt buộc nêu trước **ít nhất 3 ca biên cần kiểm thử** trước khi chốt xong.
     - Mọi đề xuất từ AI (giảm giá cận date, dự báo nhập hàng, gợi ý combo) bắt buộc lưu ở trạng thái `'Chờ duyệt'` và chỉ áp dụng sau khi vai trò Chủ cửa hàng bấm `Phê duyệt` — **tuyệt đối không tự động ghi đè giá hay tồn kho thật**.

---

## 3. Định tuyến Skill dự án (`.agents/skills/`)

Trước khi viết/sửa mã nguồn hoặc cấu hình triển khai, đọc và tuân thủ đúng skill tương ứng dưới đây:

| Phạm vi công việc | Skill bắt buộc đọc |
|---|---|
| Code `backend/` (FastAPI, Pydantic, SQLAlchemy, Alembic, JWT, FEFO, APScheduler, Email/LLM API) | `.agents/skills/fastapi-3tier-backend/SKILL.md` |
| Code `frontend/` (Vue 3, Vite, Tailwind CSS, gọi API qua `VITE_API_BASE_URL`, xử lý lỗi & vai trò) | `.agents/skills/vue-3tier-frontend/SKILL.md` |
| Triển khai CloudFly VPS / Cloudflare Pages, CI/CD, bảo mật `.env`, Debug 5 bước & kiểm thử biên | `.agents/skills/deploy-and-verify/SKILL.md` |

---

## 4. Tài liệu đồng hành trong kho mã nguồn

- `PRD.md`: Bản đặc tả 1 trang chốt mục tiêu, 4 phân hệ lõi, 3 vai trò và phạm vi phiên bản.
- `NOTES.md`: Nhật ký quyết định, bản đồ thư mục `backend/` và Nhật ký lỗi 5 bước trong quá trình vận hành.
