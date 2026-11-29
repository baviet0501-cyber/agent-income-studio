# BillCraft Pro v2.0 — Hướng dẫn sử dụng / User Guide

## Tiếng Việt

### 1. Mở ứng dụng & Lưu tùy chọn cá nhân
- Nhấp đúp vào file `index.html` để mở trực tiếp trên Chrome, Edge, Safari (máy tính hoặc điện thoại). Không cần cài đặt, không cần tài khoản, không phí hàng tháng.
- Chọn ngôn ngữ (**Tiếng Việt / English**) và giao diện (**Indigo / Mono / Warm**) ở thanh công cụ — ứng dụng tự động lưu trên trình duyệt cho lần mở sau.

### 2. Tạo Hóa đơn, Báo giá & Biên nhận không trùng mã
- Chọn loại chứng từ (`Hóa đơn`, `Báo giá`, `Biên nhận`) và tiền tệ (`VND`, `USD`, `EUR`, `GBP`, `JPY`).
- Mã chứng từ tự động lấy **năm hiện tại** với tiền tố `INV` / `QUO` / `REC` và bộ đếm tăng dần — ngay cả khi bạn xóa chứng từ cũ, bấm **+ Tạo mới** sẽ không bao giờ tạo mã bị trùng hay ghi đè chứng từ đã lưu.

### 3. Logo doanh nghiệp & Danh bạ khách hàng
- **Logo doanh nghiệp**: Nhấn **Tải logo (≤512 KB)** (hỗ trợ PNG, JPG, WebP, SVG) để hiển thị trên góc phải hóa đơn và bản in A4; có thể gỡ bỏ bất cứ lúc nào.
- **Danh bạ khách hàng**: Nhập thông tin khách hàng rồi nhấn **Lưu KH** để tái sử dụng nhanh ở các hóa đơn tiếp theo.

### 4. VietQR 100% Offline (EMVCo + NAPAS 247)
- Ở mục **4. Thanh toán, VietQR Offline & Chữ ký**, chọn ngân hàng (hỗ trợ 20 ngân hàng phổ biến tại Việt Nam), nhập **Số tài khoản** của bạn và tùy chọn **Chủ tài khoản**.
- **Nội dung chuyển khoản VietQR**: Mặc định tự lấy theo Mã số chứng từ, hoặc bạn có thể nhập nội dung tùy chỉnh (tự động bỏ dấu tiếng Việt chuẩn NAPAS).
- **Chế độ tạo mã QR**:
  - *Tự động (Smart Auto)*: Hiển thị ngay lập tức mã **Offline EMVCo QR** (vector SVG sắc nét, quét được ngay cả khi mất mạng) và tự nâng cấp lên thẻ VietQR online khi có kết nối.
  - *100% Offline EMVCo QR*: Không gửi bất kỳ yêu cầu mạng nào, tối ưu cho máy nội bộ và bản in A4 vector.
  - *Lưu ý cho người thanh toán*: Luôn kiểm tra lại tên người nhận hiển thị trực tiếp trong ứng dụng ngân hàng khi quét mã VietQR.

### 5. Khung Chữ ký / Con dấu & In PDF chuẩn A4
- Bật/tắt khung **Chữ ký & Con dấu** (tùy chỉnh chức danh khách hàng, người lập phiếu và chữ trên con dấu như `ĐÃ XÁC NHẬN` / `PAID`).
- Nhấn **In / Lưu PDF** → chọn **Save as PDF** (khổ A4, giữ nguyên màu sắc và không bị cắt ngang bảng hay mã QR).

### 6. Theo dõi dòng tiền, Xuất CSV & Sao lưu JSON
- Thanh thống kê hiển thị **Đã thu / Chờ thanh toán / Số chứng từ** đồng bộ theo đúng loại tiền tệ đang chọn.
- Xóa chứng từ và khôi phục dữ liệu đều có hộp thoại xác nhận an toàn; khi **Khôi phục JSON**, bạn có thể chọn **Gộp (Merge)** để giữ chứng từ cũ hoặc **Thay thế toàn bộ**.
- **Xuất CSV** chuẩn RFC-4180 (có UTF-8 BOM) mở trực tiếp trên Excel/Google Sheets không lỗi font tiếng Việt.

---

## English

### 1. Launch & Persistent Preferences
- Double-click `index.html` in any modern desktop or mobile browser (Chrome, Edge, Safari). Runs 100% locally with zero subscriptions or accounts.
- Your selected language (**Vietnamese / English**), visual theme (**Indigo / Mono / Warm**), and QR rendering mode are automatically saved in `localStorage`.

### 2. Collision-Free Invoices, Quotations & Receipts
- Choose document type (`Invoice`, `Quotation`, `Receipt`) and currency (`VND`, `USD`, `EUR`, `GBP`, `JPY`).
- Document numbers automatically use the **current year**, type-specific prefixes (`INV` / `QUO` / `REC`), and a persisted monotonic counter so deleting older documents never causes numbering collisions or silent overwrites.

### 3. Business Logo & Saved Client Address Book
- **Business Logo**: Click **Upload Logo (<=512 KB)** (PNG, JPG, WebP, or SVG) to brand your invoice preview and A4 PDF output; remove anytime.
- **Client Address Book**: Save recurring clients locally and fill billing details with one click.

### 4. Genuine 100% Offline EMVCo VietQR
- When billing in `VND`, select any of the 20 supported Vietnamese banks and enter your own account number (account holder name is optional).
- **Custom Transfer Ref**: Defaults automatically to the Document Number, or set a custom reference (automatically ASCII-normalized to NAPAS 247 specifications).
- **QR Modes**:
  - *Smart Auto*: Renders a genuine, scannable **Offline EMVCo QR** vector SVG immediately (zero flicker, works offline) and optionally upgrades to the online VietQR bank card when connected.
  - *100% Offline EMVCo QR*: Operates with zero network requests and prints with razor-sharp vector clarity.
  - *Payer verification note*: Payers should always verify the recipient name shown directly inside their banking app upon scanning VietQR.

### 5. Signature / Stamp Block & A4 PDF Export
- Toggle the dual **Signature & Stamp Block** on or off, customize role titles, signer name, and optional stamp text (e.g., `APPROVED` / `PAID`).
- Click **Print / Save PDF** → select **Save as PDF** (A4 format with exact color preservation and clean page-break protection).

### 6. Currency-Consistent Dashboard, RFC-4180 CSV & Safe JSON Restore
- The top stats bar aligns Collected, Pending, and Document counts to the active currency.
- Delete actions and JSON restores include confirmation modals; **Restore JSON** lets you **Merge** into existing records or **Replace All**, while **Export CSV** outputs RFC-4180 compliant CSV with UTF-8 BOM.
