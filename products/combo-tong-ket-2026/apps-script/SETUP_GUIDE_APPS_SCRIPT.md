# Hướng dẫn cài đặt Google Apps Script (5 phút) / Apps Script Setup Guide

## Tiếng Việt

Script `AutoInvoiceAndDriveDelivery.gs` giúp bạn xuất trực tiếp sheet hóa đơn / sổ sách từ Google Sheets thành **file PDF chuẩn A4**, tự động lưu vào thư mục **Google Drive** và tạo sẵn **Gmail Draft (Thư nháp an toàn)** đính kèm file PDF.

### 5 bước cài đặt nhanh
1. **Tải file `.xlsx` lên Google Drive** và mở bằng **Google Sheets**, sau đó chọn `Tệp (File) → Lưu dưới dạng Google Trang tính (Save as Google Sheets)`.
2. Trên thanh menu Google Sheets, chọn **Tiện ích mở rộng (Extensions) → Apps Script**.
3. Xóa mã mặc định trong trình soạn thảo, dán toàn bộ nội dung file `AutoInvoiceAndDriveDelivery.gs` vào và nhấn **Lưu (Ctrl+S)**.
4. Chỉnh lại khối `CONFIG` ở đầu file:
   - `SHOP_NAME`: Tên cửa hàng / Hộ Kinh Doanh của bạn.
   - `DRIVE_FOLDER_NAME`: Tên thư mục Google Drive muốn lưu PDF (script tự tạo nếu chưa có).
   - `CELL_CLIENT_NAME`, `CELL_CLIENT_EMAIL`, `CELL_DOC_CODE`, `CELL_TOTAL_AMOUNT`: Tọa độ ô tương ứng trên sheet hóa đơn của bạn.
   - `BANK_ID`, `ACCOUNT_NO`, `ACCOUNT_NAME`: Tùy chọn điền thông tin tài khoản của chính bạn nếu muốn hiển thị trong email.
   - Giữ `SEND_IMMEDIATELY: false` để hàm `exportAndDeliverByConfig()` luôn tạo **Gmail Draft** cho bạn kiểm tra trước khi gửi (nếu đổi thành `true`, script vẫn yêu cầu xác nhận YES/NO).
5. Tải lại (Reload) trang Google Sheets → xuất hiện menu **Agent Income Studio (PDF & Gmail)** → chạy thử mục **2. Xuất PDF + Tạo Gmail Draft** và cấp quyền OAuth cho chính tài khoản Google của bạn ở lần chạy đầu tiên.

### Xử lý nhanh lỗi thường gặp
- **Báo lỗi HTTP 429 (Too Many Requests):** Chờ 30–60 giây rồi chạy lại nếu bạn bấm xuất PDF liên tục nhiều lần trong 1 phút.
- **Bảng rộng bị cắt cột:** Đổi `DEFAULT_PDF_PORTRAIT: false` trong `CONFIG` để xuất PDF ngang (Landscape A4).
- **Email không hợp lệ:** Kiểm tra lại đúng tọa độ `CELL_CLIENT_EMAIL` chứa địa chỉ email khách hàng.

---

## English

`AutoInvoiceAndDriveDelivery.gs` adds a custom Google Sheets menu to export the active sheet as a clean **A4 PDF**, archive it into a dedicated **Google Drive** folder, and create a safe-by-default **Gmail Draft** with the PDF attached.

### 5-Minute Setup
1. Upload either `.xlsx` workbook (or your own invoice sheet) to Google Drive, open it with **Google Sheets**, and click **File → Save as Google Sheets**.
2. Go to **Extensions → Apps Script**.
3. Replace the default code with the contents of `AutoInvoiceAndDriveDelivery.gs` and save (`Ctrl+S`).
4. Update the `CONFIG` block at the top (`SHOP_NAME`, `DRIVE_FOLDER_NAME`, cell coordinates, and your optional bank details). Keep `SEND_IMMEDIATELY: false` so `exportAndDeliverByConfig()` always creates a safe **Gmail Draft** for review (setting `true` still asks for YES/NO confirmation).
5. Reload Google Sheets → open the new **Agent Income Studio (PDF & Gmail)** menu → run **Export PDF + Create Gmail Draft** and approve OAuth permissions on first run.

### Troubleshooting
- **HTTP 429 rate limit:** Wait 30–60 seconds between rapid consecutive PDF exports.
- **Wide tables clipping horizontally:** Set `DEFAULT_PDF_PORTRAIT: false` to export in A4 Landscape.
- **Invalid email error:** Confirm `CELL_CLIENT_EMAIL` points to the cell containing the recipient email address.
