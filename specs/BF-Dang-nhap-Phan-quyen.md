# Business Flow: Đăng nhập và Phân quyền (AUAU Food)

> **Trạng thái:** Đã duyệt ngày 14/12/2026. **Cập nhật 15/12/2026:** đổi cơ chế phiên (3 giờ không thao tác, tối đa 12 giờ, lưu phiên trong DB). Bổ sung cho [SRS](./SRS-Sieu-Thi-Mini-Organic.md) mục 5 (RBAC). Thêm bảng `users`, `user_sessions` và `password_reset_tokens` vào ERD khi triển khai.

## 1. Mục đích
Biết **ai** đang dùng hệ thống (đăng nhập) và **được làm gì** (phân quyền). Mọi tính năng sau (đặt hàng, báo cáo, duyệt AI) đều dựa vào hai việc này.

## 2. Luồng tổng thể

```mermaid
flowchart TD
    A["Người dùng mở web"] --> B{"Đã có phiên đăng nhập còn hạn?<br/>(dưới 3 giờ không thao tác, dưới 12 giờ tổng)"}
    B -- "Chưa" --> C["Màn hình đăng nhập"]
    C --> D["Nhập email và mật khẩu"]
    D --> E{"Backend kiểm tra<br/>email, mật khẩu, tài khoản còn hoạt động"}
    E -- "Sai hoặc bị khóa" --> F["Báo lỗi chung chung<br/>Email hoặc mật khẩu không đúng"]
    F --> C
    E -- "Đúng" --> G["Backend tạo phiên trong DB<br/>và cấp JWT chứa id, mã phiên, giờ hết hạn tối đa"]
    B -- "Rồi" --> H["Vào trang theo vai trò"]
    G --> H
    H --> I["Chủ: Tổng quan"]
    H --> J["Nhân viên: Đơn hàng và Lô hàng"]
    H --> K["Khách: Danh mục và Đơn của tôi"]
    I --> L["Mỗi lần gọi API<br/>gửi kèm JWT"]
    J --> L
    K --> L
    L --> M{"Backend kiểm tra quyền"}
    M -- "Đủ quyền" --> N["Xử lý và trả dữ liệu"]
    M -- "Thiếu quyền" --> O["403 Không có quyền"]
    M -- "Phiên hết hạn hoặc bị thu hồi" --> P["401 → quay lại đăng nhập"]
    P --> C
```

## 3. Trình tự đăng nhập

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant FE as Vue 3
    participant BE as FastAPI
    participant DB as PostgreSQL

    U->>FE: Nhập email, mật khẩu
    FE->>BE: POST /api/v1/auth/login
    BE->>DB: Tìm user theo email
    DB-->>BE: Bản ghi user (hoặc rỗng)
    BE->>BE: So khớp mật khẩu bcrypt, kiểm tra is_active
    alt Sai thông tin hoặc bị khóa
        BE-->>FE: 401 "Email hoặc mật khẩu không đúng"
        FE-->>U: Hiện lỗi, giữ lại email đã nhập
    else Hợp lệ
        BE->>DB: Tạo phiên (last_seen_at = bây giờ)
        BE->>BE: Tạo JWT (sub, sid, exp tối đa 12 tiếng)
        BE-->>FE: 200 token + thông tin user
        FE->>FE: Lưu token, đọc vai trò
        FE-->>U: Chuyển tới trang theo vai trò
    end
```

## 4. Mỗi yêu cầu sau đăng nhập được kiểm tra thế nào

```mermaid
flowchart LR
    R["Yêu cầu API<br/>kèm Bearer token"] --> T{"Token hợp lệ<br/>và phiên còn sống?<br/>(chưa quá 3 giờ không thao tác,<br/>chưa bị thu hồi, tài khoản đang hoạt động)"}
    T -- "Không" --> E1["401"]
    T -- "Có" --> RL{"Vai trò nằm trong<br/>danh sách được phép?"}
    RL -- "Không" --> E2["403"]
    RL -- "Có" --> OW{"Dữ liệu thuộc về<br/>chính người này?<br/>(chỉ áp cho khách)"}
    OW -- "Không phải của họ" --> E3["404 hoặc 403"]
    OW -- "Đúng hoặc không cần" --> OK["Thực hiện"]
```

Mỗi yêu cầu hợp lệ sẽ cập nhật mốc "thao tác gần nhất" của phiên (tối đa 1 lần/phút để giảm ghi DB). Ba lớp kiểm tra theo thứ tự: **bạn là ai** (401) → **vai trò có được làm không** (403) → **dữ liệu có phải của bạn không** (khách chỉ xem đơn của mình).

## 5. Ai được làm gì (rút từ SRS mục 5)

| Chức năng | Chủ | Nhân viên | Khách |
|---|---|---|---|
| Xem danh mục sản phẩm | ✓ | ✓ | ✓ (không cần đăng nhập) |
| Thêm, sửa, ẩn sản phẩm | ✓ | ✕ | ✕ |
| Nhập lô, xem tồn từng lô | ✓ | ✓ | ✕ |
| Đặt, xử lý đơn hàng | ✓ | ✓ | Chỉ đơn của mình |
| Duyệt đề xuất AI | ✓ | ✕ | ✕ |
| Báo cáo doanh thu | ✓ | ✕ | ✕ |
| Gửi tay email cảnh báo | ✓ | ✕ | ✕ |

## 6. Vòng đời tài khoản

```mermaid
stateDiagram-v2
    state "Đang hoạt động" as Active
    state "Đã khóa" as Locked
    [*] --> Active : Chủ tạo tài khoản nhân viên hoặc khách tự đăng ký
    Active --> Locked : Chủ khóa tài khoản
    Locked --> Active : Chủ mở lại
    Active --> Active : Đổi mật khẩu
```

## 7. Các ca biên cần xử lý
1. **Sai mật khẩu hoặc email không tồn tại:** cùng một thông báo, để người ngoài không dò được email nào đã đăng ký.
2. **Tài khoản bị khóa:** không đăng nhập được, và mọi phiên đang mở của tài khoản đó bị thu hồi ngay. Backend kiểm tra phiên và `is_active` ở mỗi yêu cầu.
3. **Phiên hết hạn** (3 giờ không thao tác, hoặc đủ 12 giờ kể từ lúc đăng nhập): gặp 401, frontend xóa token, hiện thông báo "Phiên đăng nhập đã hết hạn", chuyển về đăng nhập và ghi nhớ trang đang mở để quay lại. Người đang thao tác liên tục vẫn bị đăng nhập lại một lần ở giờ thứ 12.
4. **Nhân viên gõ thẳng đường dẫn trang báo cáo:** frontend chặn bằng route guard, backend vẫn trả 403.
5. **Khách A đọc đơn của khách B:** trả 404 (không tiết lộ đơn có tồn tại).
6. **Mật khẩu quá 72 byte:** bcrypt giới hạn, đã có sẵn kiểm tra trong `security.py`.
7. **Gõ sai nhiều lần:** không giới hạn số lần thử (đã quyết định). Bù lại bằng mật khẩu tối thiểu 8 ký tự.
8. **Quên mật khẩu:** email lạ vẫn nhận phản hồi giống nhau; yêu cầu lặp trong vòng 1 phút cũng nhận phản hồi giống nhau nhưng không gửi thêm email. Mã đặt lại hết hạn sau 30 phút và chỉ dùng một lần.
9. **Chủ khóa chính mình hoặc khóa chủ cuối cùng:** bị chặn.

## 8. Đã có sẵn và cần làm mới

| Đã có trong code | Cần làm mới |
|---|---|
| Băm và kiểm tra mật khẩu bcrypt | Bảng `users` (migration 0003, bật RLS) |
| Tạo và giải mã JWT | Bảng `user_sessions`, kiểm tra phiên mỗi yêu cầu |
| | Endpoint `POST /auth/login`, `POST /auth/logout`, `GET /auth/me` |
| `get_current_principal`, `require_role` | Gắn `require_role` vào API lots và products |
| 3 vai trò `owner`, `staff`, `customer` | Seed 3 tài khoản mẫu |
| | Trang đăng nhập, lưu token, route guard, menu theo vai trò |

## 9. Quyết định đã chốt (14/12)

| # | Câu hỏi | Quyết định |
|---|---|---|
| 1 | Ai tạo tài khoản? | Khách tự đăng ký (vai trò cố định `customer`). Nhân viên do chủ tạo. |
| 2 | Màn hình quản lý nhân viên | **Có**, làm trong đợt này. |
| 3 | Thời hạn phiên | **(Cập nhật 15/12)** Hết hạn sau 3 giờ không thao tác, tối đa 12 giờ. Đang thao tác thì không bị gián đoạn. Phiên lưu trong DB, không dùng refresh token. Cho phép nhiều thiết bị cùng lúc. |
| 4 | Quên mật khẩu qua email | **Có.** |
| 5 | Giới hạn đăng nhập sai | **Không cần.** (Riêng "quên mật khẩu": mỗi tài khoản nhận tối đa 1 email/phút, chốt 15/12.) |
| 6 | Chủ đầu tiên ở production | Tạo bằng script chạy một lần, nhập email/mật khẩu lúc chạy (15/12). |
| 7 | Nhân viên tự đổi mật khẩu | Có, cần nhập mật khẩu cũ; các thiết bị khác bị đăng xuất (15/12). |
| 8 | Trang chủ hiện tại | Giữ làm Tổng quan, chỉ chủ xem được (15/12). |
| 9 | Khách chưa đăng nhập | Chuyển tới trang đăng nhập, có nút Đăng ký. Danh mục công khai làm ở phân hệ sau (15/12). |

### Luồng bổ sung: quên mật khẩu

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant FE as Vue 3
    participant BE as FastAPI
    participant DB as PostgreSQL
    participant M as Dịch vụ email

    U->>FE: Bấm "Quên mật khẩu", nhập email
    FE->>BE: POST /auth/forgot-password
    BE->>DB: Tìm user theo email
    alt Có tài khoản đang hoạt động
        BE->>DB: Lưu mã đặt lại (đã băm), hết hạn sau 30 phút
        BE->>M: Gửi email chứa đường dẫn đặt lại
    end
    BE-->>FE: 200 "Nếu email tồn tại, chúng tôi đã gửi hướng dẫn"
    U->>FE: Mở đường dẫn trong email, nhập mật khẩu mới
    FE->>BE: POST /auth/reset-password (mã, mật khẩu mới)
    BE->>DB: Kiểm tra mã còn hạn và chưa dùng
    alt Hợp lệ
        BE->>DB: Đổi mật khẩu, đánh dấu mã đã dùng
        BE-->>FE: 200, chuyển về trang đăng nhập
    else Hết hạn hoặc đã dùng
        BE-->>FE: 400 "Đường dẫn đã hết hạn, hãy yêu cầu lại"
    end
```

Điểm quan trọng: phản hồi luôn giống nhau dù email có tồn tại hay không, mã chỉ dùng được một lần, và hệ thống không lưu mã gốc (chỉ lưu bản băm).

### Luồng bổ sung: chủ quản lý nhân viên
Chủ vào màn hình **Nhân viên** → tạo tài khoản (họ tên, email, mật khẩu ban đầu) → nhân viên đăng nhập và tự đổi mật khẩu. Chủ có thể khóa hoặc mở lại tài khoản, nhưng **không được khóa chính mình**.
