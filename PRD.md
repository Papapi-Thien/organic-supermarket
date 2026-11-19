# PRD — Bản Đặc Tả Sản Phẩm 1 Trang (Chốt ở Buổi 1)

> **Hướng dẫn:** Học viên điền bản đặc tả này ở Buổi 1 cùng Mentor trước khi bắt đầu dùng AI xây dựng tính năng ở Buổi 2. Giữ gọn trong 1 trang để AI luôn bám đúng phạm vi.

## 1. Bài toán & Mục tiêu
- **Tên cửa hàng / ứng dụng:** `[Điền tên dự án]`
- **Nỗi đau lớn nhất cần giải quyết:** `[Ví dụ: thất thoát hàng cận date, kiểm tồn thủ công trên sổ/Excel, khó đối soát doanh thu]`
- **Quy mô dữ liệu mục tiêu:** `[Ví dụ: ~300 SKU, quản lý theo lô & hạn sử dụng]`

## 2. 4 Phân hệ lõi (Phạm vi v1.0 — Buổi 1 đến Buổi 8)
1. **Phân hệ 1 — Danh mục sản phẩm & Lô hàng (FEFO):** `[Mô tả ngắn]`
2. **Phân hệ 2 — Cảnh báo cận date & Gửi Email 07:00 sáng:** `[Mô tả ngắn]`
3. **Phân hệ 3 — Bán hàng / Đặt hàng & Trừ kho theo lô hạn sớm nhất:** `[Mô tả ngắn]`
4. **Phân hệ 4 — Báo cáo doanh thu & Nhập/xuất CSV – Google Sheets:** `[Mô tả ngắn]`

## 3. 3 Vai trò người dùng
- **Chủ cửa hàng (`owner`):** Toàn quyền quản trị, xem doanh thu, duyệt đề xuất AI, chạy/cấu hình cảnh báo.
- **Nhân viên (`staff`):** Xem sản phẩm/lô hàng, tạo & xử lý đơn hàng, không xem báo cáo doanh thu tổng và không tự duyệt giá giảm.
- **Khách hàng (`customer`):** Xem danh mục công khai, đặt đơn và chỉ xem được đơn hàng của chính mình.

## 4. Phạm vi ngoài v1.0 (Học phần nâng cao v2.0 hoặc Kế hoạch 30–60–90 ngày sau khóa)
- **Học phần nâng cao *(tùy chọn lên v2.0)*:** 01 Tính năng AI chuyên sâu (mặc định: Trợ lý AI Dự báo Nhập hàng 7–30 ngày & Gợi ý Combo Xả Cận Date theo luồng `'Chờ duyệt'`).
- **Tự mở rộng sau khóa:** VietQR, quầy mã vạch, tối ưu tuyến giao hàng...
