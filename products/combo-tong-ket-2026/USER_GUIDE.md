# Combo Tổng Kết 2026 & Tết 2027 — Hướng Dẫn Tổng Quan / Master User Guide

Chào mừng bạn đến với **Combo Tổng Kết 2026 & Tết 2027** — bộ công cụ Offline & Excel/Google Sheets toàn diện dành cho Chủ Shop Shopee/TikTok, Hộ Kinh Doanh và Freelancer tại Việt Nam.

---

## 1. Cấu Trúc Thư Mục Bên Trong Gói Tải Về (`combo-tong-ket-2026-release.zip`)

```text
combo-tong-ket-2026/
├── USER_GUIDE.md                                      # Hướng dẫn tổng quan này
├── CUSTOM_SETUP_BRIEF.md                              # Bảng tiếp nhận gói Setup May Đo 24h (590k / 890k)
├── apps/
│   ├── billcraft-pro/
│   │   ├── index.html                                 # App Offline Tạo Hóa đơn, Báo giá & VietQR EMVCo 100% Offline
│   │   └── USER_GUIDE.md
│   ├── freelance-scope-shield-kit/
│   │   ├── index.html                                 # App Offline Tạo Hợp đồng, Phạm vi & Chống Scope Creep
│   │   ├── USER_GUIDE.md
│   │   └── templates/
│   │       ├── contract-vi.md                         # Mẫu hợp đồng dịch vụ Freelance (Tiếng Việt)
│   │       └── contract-en.md                         # Freelance Service Agreement template (English)
│   └── smallshop-profit-margin-calc/
│       ├── index.html                                 # App Offline Tính Lãi Shopee/TikTok 2026 & Thuế HKD 1 Tỷ
│       └── USER_GUIDE.md
├── workbooks/
│   ├── So_S1a_S2a_HKD_TT152_2025.xlsx                 # Bộ Sổ S1a-HKD, S2a-HKD, Tổng hợp 1 tỷ, Hoàn 1.5% & TNCN 5 bậc
│   └── Shopee_TikTok_2026_Va_Ke_Hoach_Tet_2027.xlsx   # Bảng Tính lãi SKU 2026, Đối soát đơn hàng & Dòng tiền 9 tuần Tết 2027
├── apps-script/
│   ├── AutoInvoiceAndDriveDelivery.gs                 # Google Apps Script xuất PDF A4 -> Google Drive -> Gmail Draft
│   └── SETUP_GUIDE_APPS_SCRIPT.md                     # Hướng dẫn cài đặt Apps Script trong 5 phút
└── manifest.json                                      # Danh sách file & mã kiểm tra SHA-256
```

---

## 2. Lộ Trình Bắt Đầu Trong 15 Phút / 15-Minute Quick Start

1. **Phút 1–5 — Rà soát Thuế HKD 2026 (Hạn chốt trước 31/01/2027):**
   - Mở `workbooks/So_S1a_S2a_HKD_TT152_2025.xlsx` bằng Microsoft Excel hoặc tải lên Google Sheets.
   - Nhập doanh thu Shopee, TikTok, Facebook/Zalo, Offline vào các ô **chữ màu xanh dương** để tự động xác định ngưỡng `<= 1 tỷ` (Sổ `S1a-HKD` + ước tính hoàn thuế sàn `1.5%`) hoặc `> 1 tỷ` (Sổ `S2a-HKD` + giảm `30%` TNCN kinh doanh theo NQ 43/2026).
2. **Phút 6–10 — Chặn Lỗ Ẩn Shopee/TikTok & Lập Kế Hoạch Vốn Tết Đinh Mùi 2027:**
   - Mở `apps/smallshop-profit-margin-calc/index.html` hoặc `workbooks/Shopee_TikTok_2026_Va_Ke_Hoach_Tet_2027.xlsx`.
   - Kiểm tra các SKU có lãi kỳ vọng âm hoặc `BE ROAS = N/A`, đối soát các đơn sàn chuyển thiếu tiền và theo dõi tồn quỹ 9 tuần Tết (`30/11/2026 → 31/01/2027`, trước Mùng 1 Tết `06/02/2027`).
3. **Phút 11–15 — Chuẩn Hóa Hóa Đơn VietQR Offline & Hợp Đồng:**
   - Mở `apps/billcraft-pro/index.html` để tạo hóa đơn/báo giá A4 có logo thương hiệu và mã VietQR hoạt động cả khi không có mạng.
   - Mở `apps/freelance-scope-shield-kit/index.html` và cài đặt `apps-script/AutoInvoiceAndDriveDelivery.gs` theo `SETUP_GUIDE_APPS_SCRIPT.md` nếu cần tự động hóa xuất PDF & gửi Gmail Draft.

---

## 3. Lưu Ý Pháp Lý Quan Trọng / Legal Estimation Disclaimer

- **Tiếng Việt:** Toàn bộ bảng tính (`.xlsx`), công cụ tính thuế và mẫu hợp đồng trong bộ Combo chỉ là **công cụ ước tính & hỗ trợ ghi sổ tham khảo** theo các văn bản năm 2026 (NĐ 68/2026, NĐ 141/2026, NĐ 117/2025, TT 152/2025, NQ 43/2026, NĐ 398/2026, Luật 109/2025/QH15) — **không thay thế tư vấn thuế hoặc tư vấn pháp lý chính thức**. Vui lòng luôn đối chiếu chứng từ thực tế và xác nhận hồ sơ kê khai/quyết toán chính thức tại `https://thuedientu.gdt.gov.vn` hoặc ứng dụng **eTax Mobile**.
- **English:** All spreadsheets (`.xlsx`), tax calculators, and contract templates in this bundle are **reference estimation and workflow tools only — not formal legal or tax advice**. Always verify official filings on `https://thuedientu.gdt.gov.vn` / **eTax Mobile** or consult a licensed tax advisor.

---

## 4. Hỗ Trợ & Nâng Cấp Setup 24h / Support

- **Zalo hỗ trợ:** `0343814123`
- **Email:** `baviet0502@gmail.com`
- **Thanh toán nâng cấp gói Setup 24h (nếu cần):** `MB Bank · STK: 0343814123` *(vui lòng kiểm tra trực tiếp tên người nhận hiển thị trong ứng dụng ngân hàng khi quét mã VietQR — xem chi tiết tại `CUSTOM_SETUP_BRIEF.md`)*.
