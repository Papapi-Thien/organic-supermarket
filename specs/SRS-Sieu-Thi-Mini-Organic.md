# Đặc Tả Nghiệp Vụ & Sơ Đồ Hệ Thống (SRS · Siêu Thị Mini Organic)

> **Vai trò tài liệu:** Đây là tài liệu **đặc tả nghiệp vụ và sơ đồ chi tiết (Docs-as-Code bằng Mermaid)** mở rộng từ bản [PRD mẫu 1 trang](../materials/buoi-01/mentor/02-PRD-Mau-Tham-Chieu-Sieu-Thi-Organic.md) của Buổi 1.  
> **Phạm vi sử dụng:** Dùng xuyên suốt từ **Buổi 3 đến Buổi 8 (`v1.0`)** và **Buổi 10–15 (`v2.0`)** để Mentor, học viên và AI Agent đối chiếu thống nhất về vòng đời trạng thái, trình tự trừ kho FEFO, mô hình dữ liệu ERD, phân quyền RBAC và các ca biên nghiệm thu.

---

## 1. Sơ đồ luồng nghiệp vụ tổng thể (Business Flow · 7 bước)

```mermaid
flowchart LR
    S1["1. Nhập lô hàng<br/>(SKU, SL, Hạn dùng)"] --> S2["2. Lưu kho CSDL<br/>(products & lots)"]
    S2 --> S3["3. Cảnh báo cận date<br/>(Đỏ/Vàng · Email 07:00<br/>· AI đề xuất Chờ duyệt)"]
    S3 --> S3A["3b. Chủ cửa hàng duyệt<br/>(Áp dụng / Sửa / Từ chối)"]
    S2 --> S4["4. Khách đặt hàng<br/>(Trừ kho FEFO khóa dòng)"]
    S4 --> S5["5. Nhân viên đóng gói<br/>(Lấy đúng lô đã trừ)"]
    S5 --> S6["6. Giao hàng &<br/>Hoàn thành đơn"]
    S6 --> S7["7. Báo cáo doanh thu<br/>(Loại đơn hủy · Xuất CSV)"]
```

---

## 2. Sơ đồ chuyển trạng thái (State Diagrams) & Quy tắc nghiệp vụ

### 2.1. Vòng đời trạng thái Đơn hàng (`orders.status`)

> **Chuỗi trạng thái chuẩn lưu trong CSDL (khớp `PRD.md` & `SKILL.md`):** `'Mới'`, `'Đang đóng gói'`, `'Đang giao'`, `'Hoàn thành'`, `'Đã hủy'`.

```mermaid
stateDiagram-v2
    state "Mới" as Moi
    state "Đang đóng gói" as DangDongGoi
    state "Đang giao" as DangGiao
    state "Hoàn thành" as HoanThanh
    state "Đã hủy" as DaHuy

    [*] --> Moi : Khách đặt đơn (trừ tồn FEFO theo từng lô)
    Moi --> DangDongGoi : Nhân viên / Chủ xác nhận đóng gói
    Moi --> DaHuy : Khách (chính chủ) hoặc Cửa hàng hủy (hoàn tồn đúng 1 lần)
    DangDongGoi --> DangGiao : Nhân viên / Chủ bàn giao vận chuyển
    DangDongGoi --> DaHuy : Chủ / Nhân viên hủy trước khi giao (hoàn tồn đúng 1 lần)
    DangGiao --> HoanThanh : Nhân viên / Chủ xác nhận giao thành công
    HoanThanh --> [*]
    DaHuy --> [*]
```

**Ma trận quy tắc chuyển trạng thái Đơn hàng (bắt buộc kiểm tra tại Backend FastAPI):**

| Từ trạng thái | Sang trạng thái | Vai trò được phép | Tác động tồn kho & báo cáo | Chuyển đổi bị chặn (`409 Conflict` / `403`) |
|---|---|---|---|---|
| *(Tạo mới)* | `'Mới'` | `customer`, `staff`, `owner` | Khóa dòng các lô còn hạn, trừ tồn theo thứ tự `expires_at ASC` (FEFO), ghi `order_items.lot_id`. | Từ chối nếu tổng tồn còn hạn < số lượng đặt (`409`). |
| `'Mới'` | `'Đang đóng gói'` | `staff`, `owner` | Giữ nguyên tồn đã trừ. | `customer` không được phép (`403`). |
| `'Mới'` | `'Đã hủy'` | `customer` *(chỉ đơn của mình)*, `staff`, `owner` | Hoàn tồn cộng lại đúng `lot_id` theo `order_items`, loại khỏi báo cáo doanh thu. | Không được hủy đơn của khách khác (`403`/`404`). |
| `'Đang đóng gói'` | `'Đang giao'` | `staff`, `owner` | Giữ nguyên tồn đã trừ. | `customer` không được phép (`403`). |
| `'Đang đóng gói'` | `'Đã hủy'` | `staff`, `owner` | Hoàn tồn cộng lại đúng `lot_id` theo `order_items`, loại khỏi doanh thu. | `customer` không được tự hủy khi hàng đã vào khâu đóng gói (`403`/`409`). |
| `'Đang giao'` | `'Hoàn thành'` | `staff`, `owner` | Chốt vào chỉ số **Doanh thu đã giao thành công (`status = 'Hoàn thành'`)** *(chỉ số **Tổng doanh thu đơn hợp lệ** tính mọi đơn `status != 'Đã hủy'`)*. | Không cho phép nhảy cóc từ `'Mới'` thẳng sang `'Hoàn thành'` (`409`). |
| `'Đang giao'` / `'Hoàn thành'` / `'Đã hủy'` | `'Đã hủy'` *(hoặc quay ngược)* | **Không ai được phép** | **Chặn tuyệt đối** để không hoàn tồn kho 2 lần hoặc sửa lịch sử đơn đã giao. | Mọi yêu cầu hủy lại hoặc đảo trạng thái trả `409 Conflict`. |

---

### 2.2. Vòng đời Đề xuất AI (`suggestions.status`)

Áp dụng cho cả đề xuất **giảm giá lô cận date (`v1.0`)** và **dự báo nhập hàng / combo xả hàng (`v2.0`)**. Chuỗi chuẩn lưu trong CSDL: `'Chờ duyệt'`, `'Đã duyệt'`, `'Từ chối'`.

```mermaid
stateDiagram-v2
    state "Chờ duyệt" as ChoDuyet
    state "Đã duyệt" as DaDuyet
    state "Từ chối" as TuChoi

    [*] --> ChoDuyet : AI hoặc Nhân viên tạo đề xuất (chưa thay đổi giá/tồn thật)
    ChoDuyet --> DaDuyet : Chủ cửa hàng bấm Duyệt hoặc Sửa & Duyệt (áp dụng đề xuất)
    ChoDuyet --> TuChoi : Chủ cửa hàng bấm Từ chối (giữ nguyên dữ liệu hiện tại)
    DaDuyet --> [*]
    TuChoi --> [*]
```

**Quy tắc khóa an toàn:**
- Mọi đề xuất mới tạo bắt buộc khởi điểm ở `'Chờ duyệt'`; hệ thống **tuyệt đối không tự động ghi đè** `lots.discount_percent` hay tạo đơn nhập hàng khi chưa có xác nhận.
- Chỉ vai trò `owner` được chuyển từ `'Chờ duyệt'` sang `'Đã duyệt'` hoặc `'Từ chối'`; vai trò `staff` và `customer` gọi API duyệt trả `403 Forbidden`.
- Đề xuất đã chốt (`'Đã duyệt'` hoặc `'Từ chối'`) không thể duyệt lại lần thứ 2 (`409 Conflict`).

---

### 2.3. Trạng thái Cảnh báo Lô hàng (tính động theo ngày hiện tại `Asia/Ho_Chi_Minh`)

```mermaid
stateDiagram-v2
    state "Xanh · Bình thường (> 7 ngày)" as Xanh
    state "Vàng · Sắp hết hạn (4–7 ngày)" as Vang
    state "Đỏ · Cần xả gấp (0–3 ngày)" as Do
    state "Hết hạn (< 0 ngày · Chặn bán)" as HetHan
    state "Hết tồn (quantity = 0)" as HetTon

    [*] --> Xanh : Nhập lô mới hạn dùng > 7 ngày
    [*] --> Vang : Nhập lô mới hạn dùng 4–7 ngày
    [*] --> Do : Nhập lô mới hạn dùng 0–3 ngày
    Xanh --> Vang : Còn 4 đến 7 ngày
    Vang --> Do : Còn 0 đến 3 ngày
    Do --> HetHan : Quá ngày hết hạn (không đưa vào luồng bán FEFO)
    Xanh --> HetTon : Bán hết tồn kho
    Vang --> HetTon : Bán hết tồn kho
    Do --> HetTon : Bán hết tồn kho
```

*(Ghi chú: Giá trị màu cảnh báo tính động từ `expires_at - today(Asia/Ho_Chi_Minh)` kết hợp `quantity > 0`, không lưu cứng thành cột tĩnh để tránh lệch màu khi sang ngày mới.)*

---

### 2.4. Luồng gửi Email cảnh báo `07:00` sáng chống gửi trùng (`APScheduler` + `alert_dispatch_logs`)

Áp dụng từ **Buổi 3 (`v0.3`)** và chạy định kỳ 24/7 trên VPS (`--workers 1`) từ **Buổi 7**:

```mermaid
flowchart LR
    T["07:00 sáng<br/>(APScheduler · Asia/Ho_Chi_Minh)"] --> C{"Hôm nay đã có bản ghi<br/>sent trong PostgreSQL?"}
    C -- "Rồi" --> S["Bỏ qua<br/>(Chống gửi trùng)"]
    C -- "Chưa" --> Q["Quét bảng lots<br/>(expires_at <= today + 3d<br/>& quantity > 0)"]
    Q --> H{"Có lô cần cảnh báo?"}
    H -- "Không" --> N["Ghi log không có lô cận date<br/>(Không gửi thư thừa)"]
    H -- "Có" --> E["Gửi Email qua HTTPS<br/>(Brevo / Apps Script / Resend)"]
    E -- "Thành công" --> L["Ghi status = 'sent'<br/>vào alert_dispatch_logs"]
    E -- "Lỗi mạng / HTTP" --> F["Ghi status = 'failed'<br/>(Không đánh dấu sent)"]
```

*(Ghi chú: Dấu chống gửi trùng `dispatch_date` bắt buộc lưu trên PostgreSQL trong bảng `alert_dispatch_logs` hoặc key `last_alert_sent_date` của `app_metadata`, tuyệt đối không lưu biến RAM để tránh gửi đúp khi CI/CD hoặc `systemd` khởi động lại dịch vụ.)*

---

## 3. Sơ đồ trình tự đặt hàng & Trừ kho FEFO chống bán âm (`sequenceDiagram`)

```mermaid
sequenceDiagram
    actor KH as Khách hàng (Vue 3)
    participant BE as Máy chủ FastAPI
    participant DB as Supabase PostgreSQL

    KH->>BE: POST /api/v1/orders (JWT + danh sách product_id, quantity)
    BE->>BE: Xác thực JWT, kiểm tra quantity > 0
    BE->>DB: BEGIN TRANSACTION
    BE->>DB: SELECT lots WHERE product_id = ? AND quantity > 0 AND expires_at >= today ORDER BY expires_at ASC FOR UPDATE
    DB-->>BE: Trả các lô hợp lệ đã khóa dòng (Lô A hết hạn sớm nhất, Lô B kế tiếp)

    alt Tổng tồn khả dụng < số lượng đặt
        BE->>DB: ROLLBACK
        BE-->>KH: 409 Conflict ("Không đủ tồn kho cho sản phẩm ...")
    else Đủ tồn kho (có thể tách nhiều lô)
        BE->>DB: UPDATE lots SET quantity = quantity - deducted_qty (trừ Lô A trước, thiếu trừ tiếp Lô B)
        BE->>DB: INSERT orders (status = 'Mới', total_amount tính tại Backend)
        BE->>DB: INSERT order_items (ghi rõ từng lot_id, quantity, unit_price theo giảm giá từng lô, line_total)
        BE->>DB: COMMIT
        DB-->>BE: Xác nhận lưu thành công
        BE-->>KH: 201 Created (mã đơn hàng + chi tiết lô đã giữ + tồn kho mới)
    end
```

**Công thức tính giá tại Backend khi tách nhiều lô (không tin giá gửi từ trình duyệt):**
- Đơn giá thực bán trên từng lô: `unit_price = round(product.price * (100 - lot.discount_percent) / 100)` *(áp đúng mức giảm giá cận date đã duyệt của riêng lô đó)*.
- Thành tiền dòng hàng: `line_total = quantity * unit_price`.
- Tổng tiền đơn hàng: `orders.total_amount = SUM(order_items.line_total)`.

---

## 4. Sơ đồ Thực thể Quan hệ (ERD) & Ràng buộc dữ liệu

```mermaid
erDiagram
    users ||--o{ user_sessions : "logs in (sid)"
    users ||--o{ password_reset_tokens : "requests reset"
    users ||--o{ orders : "places (customer_id)"
    users ||--o{ suggestions : "creates / reviews"
    users ||--o{ feedback : "submits"
    products ||--o{ lots : "has"
    products ||--o{ order_items : "referenced in"
    products ||--o{ suggestions : "restock / combo target"
    lots ||--o{ order_items : "deducted from (FEFO)"
    lots ||--o{ suggestions : "discount target"
    orders ||--|{ order_items : "contains"

    app_metadata {
        varchar key PK "có sẵn từ migration 0001"
        text value
        int schema_version "CHECK >= 1"
        timestamptz updated_at
    }

    users {
        int id PK
        varchar email UK
        varchar password_hash
        varchar full_name
        varchar role "owner | staff | customer"
        boolean is_active
        timestamptz created_at
    }

    user_sessions {
        uuid id PK "sid trong JWT"
        int user_id FK
        timestamptz created_at "trần tuyệt đối 12 giờ"
        timestamptz last_seen_at "quá 3 giờ không thao tác thì hết hạn"
        timestamptz revoked_at
        varchar user_agent
    }

    password_reset_tokens {
        int id PK
        int user_id FK
        varchar token_hash UK "SHA-256, không lưu mã gốc"
        timestamptz expires_at "+30 phút"
        timestamptz used_at "dùng một lần"
        timestamptz created_at
    }

    products {
        int id PK
        varchar sku UK
        varchar name
        varchar category
        varchar unit
        int price "CHECK > 0"
        int default_shelf_life_days "CHECK > 0"
        varchar origin_certification "tùy chọn từ BTVN B2"
        boolean is_active
        timestamptz created_at
    }

    lots {
        int id PK
        int product_id FK
        varchar lot_code UK
        int quantity "CHECK >= 0"
        date imported_at
        date expires_at "CHECK >= imported_at"
        int discount_percent "CHECK 0..100"
        timestamptz created_at
    }

    orders {
        int id PK
        varchar order_code UK
        int customer_id FK "nullable cho đơn bán tại quầy"
        varchar status "Mới | Đang đóng gói | Đang giao | Hoàn thành | Đã hủy"
        int total_amount "CHECK >= 0"
        text note
        timestamptz created_at
        timestamptz updated_at
    }

    order_items {
        int id PK
        int order_id FK
        int product_id FK
        int lot_id FK
        int quantity "CHECK > 0"
        int unit_price "CHECK > 0"
        int line_total "CHECK >= 0"
    }

    suggestions {
        int id PK
        int product_id FK "nullable · dùng cho restock"
        int lot_id FK "nullable · dùng cho discount"
        varchar suggestion_type "discount | restock | combo"
        int proposed_discount_percent "nullable · CHECK 0..100"
        jsonb payload_json "nullable · chi tiết nhập hàng / combo"
        text rationale
        varchar status "Chờ duyệt | Đã duyệt | Từ chối"
        int created_by FK
        int reviewed_by FK "nullable khi Chờ duyệt"
        timestamptz created_at
        timestamptz reviewed_at
    }

    feedback {
        int id PK
        int user_id FK
        varchar category
        text content
        timestamptz created_at
    }

    alert_dispatch_logs {
        int id PK
        date dispatch_date UK "chống gửi trùng Email 07:00"
        int red_lot_count
        int yellow_lot_count
        varchar status "sent | failed"
        timestamptz sent_at
    }
```

> **Quy tắc bảo mật CSDL bắt buộc (Buổi 3+):** Mọi bảng trong sơ đồ trên khi tạo qua Alembic migration đều phải bật `ALTER TABLE public.<ten_bang> ENABLE ROW LEVEL SECURITY;` (tắt Data API công khai từ trình duyệt, chỉ Backend FastAPI kết nối qua Session Pooler IPv4 `:5432?sslmode=require`).

---

## 5. Ma trận phân quyền RBAC chi tiết (kiểm soát tại FastAPI)

| Nhóm chức năng | Chủ cửa hàng (`owner`) | Nhân viên (`staff`) | Khách hàng (`customer`) |
|---|---|---|---|
| Xem danh mục sản phẩm công khai | Được phép | Được phép | Được phép |
| Thêm / sửa / ẩn sản phẩm (`products`) | Được phép | Không (`403`) | Không (`403`) |
| Nhập lô mới & xem chi tiết tồn từng lô (`lots`) | Được phép | Được phép | Không (`403`) |
| Nhập / xuất hàng loạt CSV hoặc Google Sheets | Được phép | Chỉ xuất danh sách kiểm kho *(tùy chọn)* | Không (`403`) |
| Đặt đơn hàng mới (`POST /orders`) | Được phép *(tại quầy: `customer_id = NULL` hoặc chọn khách)* | Được phép *(tại quầy: `customer_id = NULL` hoặc chọn khách)* | Được phép *(tự động gắn `customer_id = current_user.id`)* |
| Xem danh sách đơn hàng | Tất cả đơn | Tất cả đơn | **Chỉ đơn có `customer_id = current_user.id`** |
| Hủy đơn hàng | Khi `'Mới'` hoặc `'Đang đóng gói'` | Khi `'Mới'` hoặc `'Đang đóng gói'` | **Chỉ đơn của mình khi ở trạng thái `'Mới'`** |
| Cập nhật trạng thái đóng gói & giao hàng | Được phép | Được phép | Không (`403`) |
| Tạo đề xuất giảm giá cận date (`'Chờ duyệt'`) | Được phép | Được phép | Không (`403`) |
| Phê duyệt / Sửa / Từ chối đề xuất AI | **Chỉ `owner`** | Không (`403`) | Không (`403`) |
| Xem báo cáo doanh thu & xuất báo cáo đối soát | **Chỉ `owner`** | Không (`403`) | Không (`403`) |
| Kích hoạt gửi tay Email cảnh báo cận date | **Chỉ `owner`** | Không (`403`) | Không (`403`) |

---

## 6. Tiêu chí nghiệm thu & 10 ca biên bắt buộc (Acceptance Criteria)

Dùng làm bảng đối chiếu kiểm thử ở **Buổi 6–8** trước khi phát hành `v1.0`:

1. **FEFO tách nhiều lô & áp đúng giảm giá từng lô:** Sản phẩm X (giá gốc `40.000đ`) có Lô A (hết hạn sau 2 ngày, còn 3 bó, đang duyệt giảm `25%` → `30.000đ`) và Lô B (hết hạn sau 10 ngày, còn 10 bó, giảm `0%` → `40.000đ`). Khách đặt 5 bó → hệ thống trừ hết 3 bó Lô A (`quantity = 0`), trừ tiếp 2 bó Lô B (`quantity = 8`), tạo đúng 2 dòng `order_items` ghi rõ `lot_id` và `unit_price` riêng của từng lô (`3 × 30.000 + 2 × 40.000 = 170.000đ`).
2. **Bỏ qua lô đã hết hạn:** Lô có `expires_at < today` không bao giờ được trừ vào đơn mới dù `quantity > 0`.
3. **Chống bán âm khi đặt đồng thời:** Sản phẩm chỉ còn 1 bó cuối; 2 yêu cầu đặt mua gửi song song cùng lúc → chỉ đúng 1 đơn thành công (`201`), đơn còn lại bị từ chối sạch (`409`) và `lots.quantity` dừng ở `0` (không bao giờ `-1`).
4. **Hoàn tồn chính xác khi hủy đơn:** Hủy đơn tách 2 lô ở Ca #1 (khi còn ở `'Mới'` hoặc `'Đang đóng gói'`) → cộng trả đúng +3 vào Lô A và +2 vào Lô B.
5. **Chống hoàn tồn 2 lần (Idempotency):** Gửi lệnh hủy lần thứ 2 lên đơn đã có trạng thái `'Đã hủy'` → trả `409 Conflict`, số tồn kho giữ nguyên không bị cộng đúp.
6. **Chặn hủy đơn đã giao:** Gửi lệnh hủy đơn đang ở `'Đang giao'` hoặc `'Hoàn thành'` → trả `409 Conflict`.
7. **Doanh thu loại trừ đơn hủy & khớp 100% bảng tính:** Báo cáo hiển thị rõ **Tổng doanh thu đơn hợp lệ (`status != 'Đã hủy'`)** và **Doanh thu đã giao thành công (`status = 'Hoàn thành'`)**; xuất CSV ra Excel/Google Sheets dùng `SUMIF` kiểm tra chéo khớp đúng từng đồng.
8. **Chống gửi trùng Email `07:00` sáng:** Chạy lịch lúc `07:00` (`Asia/Ho_Chi_Minh`) với `--workers 1`; nếu ngày đó đã có bản ghi `sent` trong `alert_dispatch_logs`, lần chạy lại tự động sẽ bỏ qua không gửi trùng email thứ 2.
9. **Khóa phân quyền thật tại Backend:** Dùng token của `staff` gọi trực tiếp endpoint báo cáo doanh thu hoặc duyệt đề xuất AI → trả `403 Forbidden`; dùng token của `customer` A đọc/hủy đơn của `customer` B → trả `403`/`404`.
10. **Cơ chế `'Chờ duyệt'` cho AI:** Chạy gợi ý xả hàng cận date → mọi bản ghi sinh ra có `status = 'Chờ duyệt'`, cột `lots.discount_percent` chưa hề thay đổi cho tới khi `owner` bấm `Phê duyệt`.
