# Hướng dẫn chạy Agent 24/7 hoàn toàn miễn phí (\$0/tháng) sau khi bạn hồi phục

Vì máy ảo trong khung chat AI sẽ **tự tạm dừng khi ngắt phiên**, cách hợp pháp, ổn định và **không tốn 1 đồng tiền thuê server hay gói Ultra** để hệ thống chạy tự động định kỳ 24/7 là dùng **GitHub Actions Free Tier + Google AI Studio Free Tier**:

## Bước 1 — Tạo kho GitHub riêng tư (Private Repo)
1. Tải thư mục `/home/antigravity/agent-income-studio` về máy tính (hoặc đẩy lên 1 repo **Private** trên GitHub của bạn).
2. Sao chép file `deploy/github-actions-cycle.yml` vào `.github/workflows/scheduled-cycle.yml`.

## Bước 2 — Lấy API Key miễn phí (\$0)
1. Vào [aistudio.google.com](https://aistudio.google.com) → tạo `GEMINI_API_KEY` (dùng **Free Tier** với `gemini-3.8-flash` — không cần giữ gói Google AI Ultra).
2. Tạo 1 Telegram Bot miễn phí qua `@BotFather` để nhận thông báo kết quả về điện thoại.

## Bước 3 — Gắn Secrets vào GitHub (tự chạy định kỳ 24/7)
Vào **Settings → Secrets and variables → Actions** trên repo GitHub của bạn, thêm:
- `GEMINI_API_KEY`
- `TELEGRAM_BOT_TOKEN` (tùy chọn)
- `TELEGRAM_CHAT_ID` (tùy chọn)

Từ đó GitHub Actions sẽ tự động chạy Agent trưởng đều đặn mỗi ngày **ngay cả khi bạn tắt máy tính và đóng phiên chat**, đóng gói sản phẩm mới vào mục Artifacts và báo về Telegram của bạn.

## Bước 4 — Đưa trang bán hàng VietQR lên mạng miễn phí (2 phút)
1. Cập nhật dòng `OWNER_CONTACT` (Zalo hoặc Email của bạn để gửi file cho khách sau khi nhận tiền) trong file `.env` cục bộ.
2. Chạy `python3 scripts/build_storefront.py` để tạo `dist/storefront-vietqr/index.html`.
3. Kéo thả thư mục `dist/storefront-vietqr` vào [app.netlify.com/drop](https://app.netlify.com/drop) (miễn phí, có link HTTPS ngay lập tức).
