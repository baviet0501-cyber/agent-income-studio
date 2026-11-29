# vLance.vn & Fastlance.vn Prototype-Led Proposal Kit (2026-11-29 → 2026-12-05)

> **Mục tiêu chiến thuật:** Chuyển hóa kỹ năng Google Sheets/Excel công thức sống, Google Apps Script, VietQR & web app tính toán offline thành đơn dịch vụ triển khai nhanh `24h` (đóng góp trực tiếp vào giả thuyết **`H2`** — mục tiêu `>=3` phản hồi và `>=1` đơn cọc trong 48 giờ, hướng tới mục tiêu sprint **$100 USD / ~2,585,000 VND** trước **2026-12-05**).
>
> **Storefront & Demo sống:** https://baviet0501-cyber.github.io/agent-income-studio/ · **Portfolio tương tác 3 bản mẫu:** [../opportunities/freelance-pitches/DESIGN_MICROSERVICE_PORTFOLIO.html](../opportunities/freelance-pitches/DESIGN_MICROSERVICE_PORTFOLIO.html)

---

## 1. Quy Tắc Tuân Thủ Nền Tảng & Tính Phí Escrow (Bắt Buộc)

### 1.1 Quy Tắc Chống Lộ Thông Tin Liên Hệ Trên vLance.vn (HARD RULE)
Trên **vLance.vn**, hệ thống kiểm duyệt tự động chặn hoặc khóa tài khoản nếu bạn đưa thông tin liên hệ cá nhân vào khung chào giá hoặc mô tả gói dịch vụ `/goi-dich-vu/`:

- **TUYỆT ĐỐI KHÔNG ĐƯA VÀO KHUNG BID / GÓI DỊCH VỤ TRÊN VLANCE:**
  - Số điện thoại hoặc Zalo (`0343814123`, `zalo.me/...`)
  - Địa chỉ email (`baviet0502@gmail.com`)
  - Link Facebook, Telegram cá nhân, hoặc bất kỳ trang thu thập thông tin liên hệ bên ngoài nào nhằm lách thanh toán ký quỹ của sàn
- **ĐƯỢC PHÉP ĐƯA VÀO KHUNG BID VLANCE:**
  - Mô tả kỹ thuật rõ ràng, quy trình bàn giao 24h và đề nghị **gửi bản xem trước hoạt động (working preview) ngay trong hộp chat nội bộ của vLance**
  - Chỉ dùng gói tài khoản miễn phí **`FBASIC`** — **KHÔNG** mua gói Credits hay nâng cấp `FVIP` trong giai đoạn sprint 6 ngày

### 1.2 Công Thức Bù Phí Ký Quỹ 15% Trên vLance (`~18%` Markup)
vLance thu **15% phí dịch vụ escrow** trên giá trị đơn hàng. Để giữ đúng mức thu ròng mục tiêu ngang với bảng giá trực tiếp, luôn báo giá gross theo bảng sau:

| Gói dịch vụ | Giá trực tiếp (VietQR 0% phí) | Giá chào trên vLance (đã bù 15% escrow) | Thực nhận sau phí 15% | Chênh lệch so với giá trực tiếp |
|---|---:|---:|---:|---|
| **Pivot / Excel & Sheets Fix 24h** | `399,000 VND` | **`490,000 VND`** | `416,500 VND` | `+17,500 VND` (đạt biên an toàn) |
| **Gói Setup May Đo 24h (Standard)** (`AIS SETUP590`) | `590,000 VND` | **`690,000 VND`** | `586,500 VND` | `-3,500 VND` (gần như hòa vốn phí) |
| **Gói Setup Full Automation 24h (Pro)** (`AIS SETUP890`) | `890,000 VND` | **`1,050,000 VND`** | `892,500 VND` | `+2,500 VND` (đạt đủ biên mục tiêu) |

### 1.3 Fastlance.vn & Các Sàn Đã Loại Bỏ (Xác Minh Ngày 2026-11-29)
- **Fastlance.vn** (`8,235` tin/gói dịch vụ đang hoạt động tại Việt Nam — lưu ý đúng tên miền `fastlance.vn`, không phải tên cũ đã chuyển hướng): xác minh CCCD + tài khoản ngân hàng nội địa, kiểm tra tỷ lệ phí người bán mới nhất trong Seller Center, đăng **2 gói dịch vụ 3 tầng giá** (`490k` / `690k` / `1,050k`) và lọc `jobboard.fastlance.vn/jobs` mỗi ngày.
- **Loại bỏ khỏi sprint 6 ngày:** `50k.vn`, `vieclamfreelance.com` (thanh khoản thấp/ngừng hoạt động), `topdev.vn` (tuyển dụng full-time), Upwork/Fiverr (tốn Connects và giữ tiền 5–14 ngày). Chi tiết khảo sát sàn xem tại [../opportunities/OPPORTUNITY_RADAR.md](../opportunities/OPPORTUNITY_RADAR.md).

---

## 2. Danh Mục Dự Án Mục Tiêu & Quy Trình Chào Giá 20 Phút/Ngày

### 2.1 6 Danh Mục vLance Ưu Tiên Quét Hằng Ngày
1. `/viec/xu-ly-du-lieu` — File Excel/Google Sheets quản lý đơn hàng, tính lãi Shopee/TikTok, sổ thu chi HKD
2. `/viec/lap-trinh-web` — Landing page bán hàng tĩnh gọn nhẹ, tích hợp mã VietQR
3. `/viec/lap-trinh-phan-mem` — Tool web offline tính giá, tạo báo giá/hóa đơn PDF A4
4. `/viec/san-thuong-mai-dien-tu` — Tối ưu bảng tính phí sàn 18%–28%, kiểm soát tỷ lệ hoàn và ROAS
5. `/viec/ke-toan-thue-luat` — Bảng theo dõi doanh thu S1a/S2a-HKD tham khảo cho hộ kinh doanh
6. `/viec/ai-tu-dong-hoa-bang-ai` — Google Apps Script tự động xuất hóa đơn PDF → lưu Google Drive → soạn Gmail

### 2.2 Quy Trình 5 Bước Prototype-Led Bidding (20 Phút Mỗi Sáng)
1. **Lọc việc nóng (`0:00–0:05`):** Chọn bài đăng `<24 giờ`, có `<10` hồ sơ chào giá, ngân sách `400k–2,000k VND`, yêu cầu rõ về Excel/Sheets, Apps Script, Landing Page VietQR hoặc Web Calculator.
2. **Chọn đúng khuôn mẫu chào giá (`0:05–0:10`):** Lấy đúng phần **"Khối 1 — Chào giá tuân thủ trên sàn (Zero-Contact)"** của `Mẫu 1`–`Mẫu 4` trong [../opportunities/freelance-pitches/VLANCE_AND_VN_GIG_PITCHES.md](../opportunities/freelance-pitches/VLANCE_AND_VN_GIG_PITCHES.md).
3. **Cá nhân hóa 2 dòng đầu (`0:10–0:14`):** Nhắc đích danh 2 cột/nghiệp vụ khách ghi trong brief (ví dụ: *"bóc tách phí Voucher Xtra + lỗ hoàn hàng theo SKU"* hoặc *"tự xuất PDF từ dòng mới trong Google Sheet"*).
4. **Hứa bản mẫu chạy thử trong chat sàn (`0:14–0:18`):** Đề xuất gửi bản preview tương tác dựng theo dữ liệu giả lập của khách trong vòng 15–30 phút ngay khi khách phản hồi trong khung chat nội bộ vLance/Fastlance — lấy lợi thế vượt trội so với các bid chung chung.
5. **Cập nhật KPI cho giả thuyết `H2` (`0:18–0:20`):** Ghi nhận số `outreach_sent` và `inquiries` để chạy `python3 main.py --evaluate-pivots --json` ở mốc 48 giờ (xem [./KPI_AND_PIVOT_PLAYBOOK.md](./KPI_AND_PIVOT_PLAYBOOK.md)).

---

## 3. Bản Đồ 4 Mẫu Chào Giá & 2 Gói Dịch Vụ `/goi-dich-vu/`

Toàn bộ văn bản copy-paste (đã tách bạch hoàn toàn phần **trên sàn không thông tin liên hệ** và phần **chốt trực tiếp ngoài sàn**) nằm tại [../opportunities/freelance-pitches/VLANCE_AND_VN_GIG_PITCHES.md](../opportunities/freelance-pitches/VLANCE_AND_VN_GIG_PITCHES.md):

| Mẫu / Gói | Nhu cầu khách hàng | Giá vLance (Gross) | Giá trực tiếp (VietQR) | Công cụ/Mẫu chứng minh năng lực sẵn có |
|---|---|---:|---:|---|
| **Mẫu 1** | File Excel/Google Sheets tính lãi Shopee/TikTok 2026 & sổ doanh thu S1a/S2a-HKD | `490k–690k` | `399k–590k` (`AIS SETUP590`) | Live Tool: https://baviet0501-cyber.github.io/agent-income-studio/tools/shopee-hkd-2026.html + 2 file `.xlsx` công thức sống |
| **Mẫu 2** | Tự động hóa Google Sheets + Apps Script xuất PDF → lưu Drive → soạn Gmail | `690k–1,050k` | `590k–890k` (`AIS SETUP890`) | Script thực tế `AutoInvoiceAndDriveDelivery.gs` + Mockup #2 trong [DESIGN_MICROSERVICE_PORTFOLIO.html](../opportunities/freelance-pitches/DESIGN_MICROSERVICE_PORTFOLIO.html) |
| **Mẫu 3** | Landing Page bán hàng tĩnh có VietQR (0đ phí hosting trên GitHub Pages) | `690k–1,050k` | `590k–890k` (`AIS SETUP890`) | Storefront live + Mockup #1 trong [DESIGN_MICROSERVICE_PORTFOLIO.html](../opportunities/freelance-pitches/DESIGN_MICROSERVICE_PORTFOLIO.html) |
| **Mẫu 4** | Web App tính báo giá / hóa đơn A4 / biên lợi nhuận chạy offline 100% | `490k–690k` | `399k–590k` (`AIS SETUP590`) | Live Tools `billcraft-lite.html` & `scope-estimator.html` + Mockup #3 trong Portfolio |
| **Gói A (`/goi-dich-vu/` & Fastlance)** | Thiết lập Google Sheets Shopee/TikTok 2026 + Sổ HKD S1a/S2a & Tết 2027 (3 tầng) | `490k` / `690k` / `1,050k` | `399k` / `590k` / `890k` | Chụp ảnh trực tiếp từ bảng tính công thức & công cụ miễn phí |
| **Gói B (`/goi-dich-vu/` & Fastlance)** | Thiết lập Landing Page VietQR + Apps Script xuất hóa đơn PDF tự động (3 tầng) | `490k` / `690k` / `1,050k` | `399k` / `590k` / `890k` | Chụp ảnh màn hình A4 PDF hóa đơn VietQR + Portfolio HTML |

---

## 4. Quy Trình Chốt Đơn Trực Tiếp Qua VietQR (Dành Riêng Cho Khách Ngoài Sàn)

> **Phân tách đạo đức tuyệt đối:** Quy trình VietQR dưới đây **CHỈ áp dụng cho khách hàng chủ động nhắn từ Facebook, Zalo, LinkedIn, Email, hoặc giới thiệu trực tiếp (off-platform referrals)** — tuyệt đối **KHÔNG** dùng để kéo khách đang đấu thầu từ vLance/Fastlance ra ngoài lách phí ký quỹ.

1. **Tư vấn & chọn gói Setup 24h:**
   - **Gói Standard (`590,000 VND`, memo `AIS SETUP590`):** đặt cọc `50%` = **`295,000 VND`**.
   - **Gói Full Automation (`890,000 VND`, memo `AIS SETUP890`):** đặt cọc `50%` = **`445,000 VND`**.
   - **Gói Pivot Excel/Sheets Fix (`399,000 VND` — kích hoạt nếu H2 pivot ở mốc 48h):** đặt cọc `50%` = `200,000 VND`.
2. **Thông tin chuyển khoản VietQR chuẩn:**
   - Ngân hàng: **`MB Bank · STK: 0343814123`** (liên hệ xác nhận: Zalo [https://zalo.me/0343814123](https://zalo.me/0343814123) hoặc Email `baviet0502@gmail.com`).
   - Luôn nhắc khách hàng **kiểm tra đúng tên chủ tài khoản hiển thị trên ứng dụng ngân hàng khi quét mã VietQR** trước khi xác nhận giao dịch.
3. **Bàn giao ngay sau khi xác nhận tiền cọc 50%:**
   - Ghi nhận khoản cọc thực nhận vào SQLite:
     ```bash
     python3 main.py --record-sale-vnd 295000 \
       --product setup-may-do-24h \
       --buyer "<zalo-hoac-email-khach>" \
       --ref "<MA_GD_MB_BANK>" \
       --verified
     ```
   - Giao ngay bộ tặng kèm `combo-tong-ket-2026-release.zip` (chia sẻ quyền `reader` riêng tư theo email trên Google Drive `14SU6Vtf4jQWEG_U0kiFePG7_d6h9izmR`).
   - Gửi biểu mẫu tiếp nhận **6 thông tin triển khai 24h** từ [../products/combo-tong-ket-2026/CUSTOM_SETUP_BRIEF.md](../products/combo-tong-ket-2026/CUSTOM_SETUP_BRIEF.md) và Gmail Draft **`DRAFT-03-SETUP-24H-INTAKE`** trong [../marketing/GMAIL_SALES_DRAFTS.md](../marketing/GMAIL_SALES_DRAFTS.md).
4. **Nghiệm thu trong 24 giờ & thanh toán 50% còn lại:**
   - Gửi link bản xem trước hoạt động cho khách kiểm tra trực tiếp; chỉnh sửa tối đa 2 vòng nhỏ theo đúng phạm vi đã chốt (mọi yêu cầu ngoài phạm vi áp dụng nguyên tắc Change Order minh bạch trong bộ 2 mẫu hợp đồng `contract-vi.md` & `contract-en.md`).
   - Sau khi khách nghiệm thu và chuyển nốt `50%` còn lại, ghi nhận tiếp giao dịch xác minh và bàn giao toàn bộ file nguồn/Sheets/Apps Script. Tham khảo thêm kịch bản chat tại [../marketing/SALES_PLAYBOOK.md](../marketing/SALES_PLAYBOOK.md) và kế hoạch Wave 1 tại [./VN_LAUNCH_KIT.md](./VN_LAUNCH_KIT.md).

---

## 5. Lưu Ý Miễn Trừ Trách Nhiệm Thuế 2026 (Cho Các Gói Thiết Lập Sổ S1a/S2a-HKD)

> **Lưu ý tham khảo (Tax Disclaimer):** Mọi bảng tính Excel/Google Sheets theo dõi doanh thu S1a/S2a-HKD (TT 152/2025), ngưỡng 1 tỷ đồng (NĐ 68/141/2026), ước tính hoàn thuế sàn 1,5% (NĐ 117/2025) và giảm 30% TNCN (NQ 43/2026) được thiết kế **chỉ mang tính công cụ đối soát và ước tính tham khảo, không thay thế tư vấn thuế hoặc kế toán pháp lý** (*reference estimation only, not legal/tax advice*). Khách hàng cần đối chiếu số liệu chính thức trên **`https://thuedientu.gdt.gov.vn`**, **`eTax Mobile`**, hoặc kế toán trưởng/đại lý thuế trước khi nộp tờ khai.
