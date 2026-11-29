# ShopMargin & HKD Tax Pro 2026 — Hướng dẫn sử dụng / User Guide

## Tiếng Việt

### 1. Tổng quan công cụ
Nhấp đúp vào `index.html` để chạy 100% Offline trên mọi trình duyệt (máy tính & điện thoại). Công cụ gồm 3 phân hệ chính cho chủ shop TMĐT & Hộ Kinh Doanh tại Việt Nam năm 2026:

1. **Tab 1 — Tính Lãi SKU & Giải Giá Bán Ngược (Shopee / TikTok Shop 2026)**
   - Tích hợp sẵn **8 Preset ngành hàng 2026** (Shopee Thời trang, Mỹ phẩm, Gia dụng, Điện tử, Shopee Mall phí cao `16.1%`, TikTok Thời trang + KOC, TikTok Mỹ phẩm, và Bán trực tiếp FB/Zalo).
   - Tự động tách bạch **Đơn giao thành công** (`d = 1 - r`) và **Đơn bị hoàn hàng** (`r`) — tính đủ lỗ chìm gồm đóng gói, quảng cáo, ship chiều hoàn và % hàng hỏng.
   - Tính chuẩn **thuế sàn TMĐT 1.5% khấu trừ theo NĐ 117/2025**, **ROAS hòa vốn (Break-even ROAS)** và **Giải giá bán ngược** theo biên lợi nhuận mục tiêu (tự cảnh báo nếu mục tiêu bất khả thi).

2. **Tab 2 — Bảng Danh mục Đa SKU (Lưu cục bộ)**
   - Lưu không giới hạn số lượng SKU trên máy (`localStorage`), tự tính biên lợi nhuận bình quân gia quyền, tổng lãi kỳ vọng/tháng và đếm số SKU đang bị lỗ.
   - Hỗ trợ **Xuất / Nhập CSV chuẩn RFC-4180** (UTF-8 BOM mở chuẩn trên Excel) và **Sao lưu / Khôi phục JSON** (Gộp Merge hoặc Thay thế toàn bộ).

3. **Tab 3 — Rà soát Thuế HKD 2026 & Thuế TNCN 5 Bậc**
   - Cộng gộp doanh thu đa kênh (**Shopee + TikTok + Facebook/Zalo + Offline**) và tự động kiểm tra ngưỡng miễn thuế **1 tỷ VNĐ/năm** (NĐ 68/2026 & NĐ 141/2026).
   - Tự xác định mẫu sổ bắt buộc theo **TT 152/2025**: `S1a-HKD` (`≤ 1 tỷ`), `S2a-HKD` (`1–3 tỷ` phương pháp doanh thu), hoặc `S2b–S2e-HKD` (`> 3 tỷ` hoặc phương pháp lợi nhuận).
   - Ước tính số thuế **1.5% sàn đã khấu trừ được hoàn/bù trừ**, kiểm tra điều kiện **giảm 30% thuế TNCN kinh doanh** (`≤ 10 tỷ`, NQ 43/2026 & NĐ 398/2026), và tính **Thuế TNCN 5 bậc 2026** (giảm trừ bản thân `15.5 triệu`, người phụ thuộc `6.2 triệu` theo Luật 109/2025/QH15).

4. **Xuất Báo cáo PDF chuẩn A4**: Nhấn **In Báo cáo A4 / PDF** để xuất tổng hợp SKU + danh mục + ước tính thuế ra PDF.

> **Lưu ý pháp lý:** Công cụ này chỉ nhằm mục đích ước tính tham khảo theo quy định năm 2026 — **không thay thế tư vấn pháp lý hoặc tư vấn thuế chính thức**. Luôn kiểm tra, đối chiếu và quyết toán chính thức tại `https://thuedientu.gdt.gov.vn` hoặc ứng dụng **eTax Mobile**.

---

## English

### 1. Overview
Double-click `index.html` to run 100% offline on desktop or mobile browsers with bilingual VI/EN support:

1. **Tab 1 — SKU Profit & Target-Margin Reverse Pricing Solver**
   - Includes **8 realistic 2026 Shopee & TikTok Shop Vietnam presets** (commission 8%–16.1%, payment 5%–6%, Voucher Xtra 4%, fixed order fee, affiliate %, and 1.5% Decree 117/2025 platform tax withholding).
   - Models **expected net profit per placed order** accurately across delivered orders and returned orders (capturing packaging, ad spend, reverse shipping, and damaged-return COGS loss).
   - Computes **Break-even ROAS** (displaying `N/A` if unprofitable before ads) and a closed-form **Target-Margin Reverse Selling-Price Solver** with mathematical infeasibility detection.

2. **Tab 2 — Multi-SKU Catalog Table**
   - Persist unlimited SKUs in `localStorage`, monitor weighted average margin, expected monthly profit, and unprofitable SKU alerts.
   - Full RFC-4180 CSV export/import and JSON backup/restore (**Merge** or **Replace All**).

3. **Tab 3 — 2026 Vietnam HKD Tax, 1.5% Refund & 5-Bracket PIT Estimator**
   - Aggregates annual multi-channel revenue against the **1B VND exempt threshold** (Decrees 68/141/2026), selects mandatory **TT 152/2025** books (`S1a-HKD` / `S2a-HKD` / `S2b–S2e-HKD`), estimates **1.5% platform-withheld tax refunds**, evaluates the **30% Business PIT cut** (`<= 10B VND`, Res 43/2026 & Dec 398/2026), and calculates **2026 5-bracket PIT** (15.5M self / 6.2M dependent deductions under Law 109/2025/QH15).

> **Legal Estimation Disclaimer:** Reference estimation tool — not legal or tax advice. Always confirm official tax filings on `https://thuedientu.gdt.gov.vn` / **eTax Mobile** or with a licensed tax advisor.
