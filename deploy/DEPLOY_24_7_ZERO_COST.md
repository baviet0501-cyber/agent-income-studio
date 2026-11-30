# Hướng dẫn vận hành Agent Income Studio 24/7 miễn phí ($0/tháng)

Hệ thống được thiết kế chạy **thuần Python 3.12 stdlib (0 thư viện ngoài)**, vận hành bền bỉ qua **GitHub Actions + GitHub Pages + Google Drive riêng tư + Gmail**, hướng tới mục tiêu **$100 USD (~2.585.000 VNĐ tại tỷ giá 25.850 VNĐ/USD)** đến hết ngày **2026-12-05** (chỉ tính doanh thu đã xác thực).

## 1. Kiến trúc công khai vs. Riêng tư (Zero Leak)
- **GitHub Public Repo (`baviet0501-cyber/agent-income-studio`)**: Chứa mã nguồn orchestrator, công cụ miễn phí & storefront song ngữ trên **GitHub Pages (`/docs`)** tại `https://baviet0501-cyber.github.io/agent-income-studio/`.
- **Google Drive riêng tư**: Lưu trữ các gói sản phẩm trả phí (`dist/*-release.zip` và `.xlsx` công thức sống). Dùng `python3 main.py --sync-drive --folder-id <GDRIVE_FOLDER_ID>` để tải lên hoặc cập nhật tại chỗ (giữ nguyên quyền riêng tư).
- **Không bao giờ commit**: `.env`, `.agents/`, `data/`, `dist/` đã được loại trừ trong `.gitignore`.

## 2. Chạy tự động 24/7 trên GitHub Actions (Hoạt động ngay cả với 0 Secrets)
Workflow `.github/workflows/scheduled-cycle.yml` (đồng bộ từng byte với `deploy/github-actions-cycle.yml`) chạy mỗi ngày lúc `02:00` và `14:00 UTC` hoặc chạy tay qua **Actions → workflow_dispatch**:
1. Chạy toàn bộ bộ test tự động (`python3 -m unittest discover -s tests -v`).
2. Phục hồi trạng thái SQLite (`data/studio.db`) qua `actions/cache@v4` để luân phiên đề xuất sản phẩm mà không trùng lặp vô hạn.
3. Chạy 1 chu kỳ `python3 main.py --once` — khi **chưa cấu hình bất kỳ Secret nào**, hệ thống tự động chạy chế độ Offline Template xác định và thoát cleanly (`exit 0`).
4. Đánh giá quy tắc pivot 48 giờ (`python3 main.py --evaluate-pivots --json`) và in báo cáo trạng thái (`python3 main.py --status --json`).

### Cấu hình nâng cao tùy chọn (Settings → Secrets and variables → Actions)
- **Secrets (tùy chọn)**:
  - `GEMINI_API_KEY`: Lấy miễn phí tại [aistudio.google.com](https://aistudio.google.com) (mặc định `gemini-3-flash-preview` — Active Free Tier).
  - `OPENAI_API_KEY` (tùy chọn nếu dùng OpenAI/compatible API).
  - `TELEGRAM_BOT_TOKEN` & `TELEGRAM_CHAT_ID` (tùy chọn báo kết quả về điện thoại).
- **Variables (tùy chọn)**:
  - `VIETQR_BANK_ID`, `VIETQR_ACCOUNT_NO`, `VIETQR_ACCOUNT_NAME` (để trống nếu chưa xác nhận tên chủ tài khoản — người mua đối chiếu trực tiếp trên app ngân hàng).
  - `OWNER_ZALO`, `OWNER_EMAIL`, `OWNER_CONTACT`.
  - `PAYHIP_STORE_URL`, `KOFI_PAGE_URL` (kênh USD quốc tế qua PayPal, không yêu cầu ngưỡng rút $100).

## 3. Xây dựng Storefront & Đóng gói sản phẩm cục bộ
```bash
# Đóng gói toàn bộ file release ZIP + manifest SHA256 vào dist/
python3 main.py --package-all

# Cập nhật storefront & công cụ miễn phí vào docs/ (GitHub Pages)
python3 main.py --build-storefront --output-dir docs

# Quét Gmail tìm thông báo biến động số dư MB Bank (mặc định CHỈ tạo Gmail Draft, không tự gửi)
python3 main.py --sync-orders --dry-run

# Đồng bộ bản phát hành lên Google Drive riêng tư
python3 main.py --sync-drive --dry-run

# Quét BountyHub PayPal nghiêm ngặt (<12h, 0 PR, <3 bình luận, Python/JS/TS)
python3 main.py --scan-bounties --json
```

## 4. Chạy Dashboard & Webhooks xác thực doanh thu (SePay / Payhip / Ko-fi)
```bash
cp .env.example .env
# Điền AIS_DASHBOARD_TOKEN, SEPAY_WEBHOOK_TOKEN, PAYHIP_WEBHOOK_SECRET, KOFI_VERIFICATION_TOKEN trong .env
python3 main.py --dashboard --port 8765
```
- Webhooks tự động ghi nhận doanh thu **đã xác thực (`verified=True`)**:
  - `POST /webhooks/sepay` (`Authorization: Apikey <SEPAY_WEBHOOK_TOKEN>`, chỉ nhận `transferType == "in"` khớp mã memo `AIS BILLCRAFT`, `AIS COMBO2026`, `AIS SETUP590`, `AIS SETUP890`,...).
  - `POST /webhooks/payhip` (`signature` SHA-256 / `X-Payhip-Signature` HMAC-SHA256).
  - `POST /webhooks/kofi` (`verification_token` + `shop_items` + quy đổi ngoại tệ).
- Nếu triển khai 24/7 trên VPS Linux, dùng file systemd mẫu `deploy/agent-income-studio.service` và đặt Dashboard sau reverse proxy HTTPS với `AIS_DASHBOARD_TOKEN`.
