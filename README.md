# Agent Income Studio — Hệ thống Multi-Agent tạo sản phẩm số (Human-in-the-Loop)

Dự án Python 3.12 (0 thư viện ngoài bắt buộc) với **Agent Trưởng (`LeadOrchestratorAgent`)** điều phối **5 Agent chuyên trách** để nghiên cứu, đóng gói sản phẩm số chạy offline, viết mô tả song ngữ Việt – Anh, kiểm duyệt chất lượng và chuẩn bị bài đăng giới thiệu chờ bạn duyệt trước khi phát hành.

> **Minh bạch quan trọng:** AI không tự tạo tài khoản mạng xã hội, không vượt CAPTCHA/KYC, không spam, và không thể tự chuyển tiền vào tài khoản ngân hàng khi chưa có người thật đứng tên đăng bán và nhận thanh toán. Mọi hành động phát hành và thu tiền đều đi qua **hàng chờ duyệt của chủ sở hữu (Human-in-the-Loop)**.

## Kiến trúc 1 Agent Trưởng + 5 Sub-Agents

1. **`LeadOrchestratorAgent`** (`orchestrator/lead.py`) — Điều phối toàn bộ chu kỳ, kiểm soát ngân sách API mỗi ngày, ghi log SQLite và gửi thông báo Telegram.
2. **`MarketResearchAgent`** — Chọn ngách sản phẩm số micro-tool thực dụng (giá 59k–99k VNĐ hoặc \$5–\$9 USD).
3. **`ProductBuilderAgent`** — Đóng gói ứng dụng offline (kèm sẵn **BillCraft Pro** — công cụ tạo Hóa đơn, Báo giá & VietQR song ngữ), file hướng dẫn, trang bán hàng VietQR và file `.zip` sẵn sàng upload.
4. **`ListingCopyAgent`** — Viết mô tả bán hàng trung thực (Tiếng Việt + English) và FAQ cho VietQR / Ko-fi / Payhip.
5. **`QualityAuditAgent`** — Kiểm tra file đầy đủ, HTML hợp lệ và chặn câu chữ phóng đại/vi phạm chính sách.
6. **`DistributionDraftAgent`** — Soạn sẵn bài giới thiệu mang giá trị thật (Threads/Facebook VN & Reddit/X EN) đưa vào hàng chờ duyệt.

## Chạy nhanh (0 đồng chi phí)

```bash
# 1. Sao chép file cấu hình mẫu (tùy chọn, không cần API key vẫn chạy được)
cp .env.example .env

# 2. Chạy 1 chu kỳ đầy đủ của Agent trưởng (đóng gói sẵn BillCraft Pro ra thư mục dist/)
python3 main.py --once

# 3. Mở bảng điều khiển duyệt bài & theo dõi doanh thu thực tế
python3 main.py --dashboard
```

## Cấu hình nhận tiền Việt (VietQR — 0% phí nền tảng)

Mở file `.env` cục bộ (file này nằm trong `.gitignore`, không đẩy lên Git công khai) và điền:

```env
VIETQR_BANK_ID=MB
VIETQR_ACCOUNT_NO=<so-tai-khoan-cua-ban>
VIETQR_ACCOUNT_NAME=<TEN CHU TAI KHOAN KHONG DAU>
OWNER_CONTACT=Zalo/Email cua ban
```

Sau đó chạy lại `python3 main.py --once --force` để tạo trang `dist/billcraft-pro/sales_page_vietqr.html` có sẵn mã QR nhận tiền trực tiếp. Bạn có thể kéo thả file HTML đó lên Netlify Drop hoặc GitHub Pages hoàn toàn miễn phí.

## Chạy tự động 24/7 (khi triển khai lên máy thật / VPS miễn phí)

- **Linux VPS (systemd):** Xem mẫu tại `deploy/agent-income-studio.service` hoặc chạy:
  ```bash
  python3 main.py --daemon --interval 21600
  ```
- **GitHub Actions (Miễn phí):** Sao chép `deploy/github-actions-cycle.yml` vào `.github/workflows/`.
- **LLM Miễn phí:** Dùng `GEMINI_API_KEY` từ Google AI Studio Free Tier (không cần duy trì gói Ultra đắt tiền).

## Chạy kiểm thử

```bash
python3 -m unittest discover -s tests -v
```
