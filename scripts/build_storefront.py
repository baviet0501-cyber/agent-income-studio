"""Build an all-in-one static Vietnamese digital storefront with VietQR from local .env."""

from __future__ import annotations

import html
import os
import sys
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from orchestrator.agents import CATALOG_SEEDS  # noqa: E402
from orchestrator.config import Settings  # noqa: E402


def build_storefront() -> Path:
    settings = Settings.load(ROOT)
    bank_id = os.getenv("VIETQR_BANK_ID", "").strip()
    account_no = os.getenv("VIETQR_ACCOUNT_NO", "").strip()
    account_name = os.getenv("VIETQR_ACCOUNT_NAME", "").strip()
    owner_contact = os.getenv("OWNER_CONTACT", "[Điền Zalo hoặc Email nhận biên lai]").strip()

    cards_html: list[str] = []
    for item in CATALOG_SEEDS:
        slug = item["slug"]
        title = html.escape(item["title"])
        pain_vi = html.escape(item["pain_point_vi"])
        vnd = int(item["suggested_price_vnd"])
        vnd_fmt = f"{vnd:,}".replace(",", ".")
        usd = float(item["suggested_price_usd"])
        memo = f"MUA {slug.upper().replace('-', '')[:18]}"

        if bank_id and account_no:
            qs = urllib.parse.urlencode(
                {
                    "amount": vnd,
                    "addInfo": memo,
                    **({"accountName": account_name} if account_name else {}),
                }
            )
            qr_url = f"https://img.vietqr.io/image/{urllib.parse.quote(bank_id)}-{urllib.parse.quote(account_no)}-compact2.png?{qs}"
            qr_section = f"""
            <div class="qr-box">
              <img src="{html.escape(qr_url)}" alt="VietQR {title}" loading="lazy" />
              <div class="qr-meta">
                <div><b>{html.escape(bank_id)} Bank</b> · STK: <code>{html.escape(account_no)}</code></div>
                <div>Số tiền: <b>{vnd_fmt} VNĐ</b></div>
                <div>Nội dung CK: <code>{html.escape(memo)}</code></div>
                <div class="muted">Chuyển khoản xong nhắn biên lai tới: <b>{html.escape(owner_contact)}</b></div>
              </div>
            </div>
            """
        else:
            qr_section = '<p class="muted">Cấu hình VIETQR_BANK_ID & VIETQR_ACCOUNT_NO trong .env để hiển thị mã QR.</p>'

        cards_html.append(
            f"""
            <article class="card">
              <div class="badge">Mua 1 lần · Chạy 100% Offline</div>
              <h2>{title}</h2>
              <p class="desc">{pain_vi}</p>
              <div class="price">{vnd_fmt} VNĐ <span class="usd">(~${usd:.0f} USD)</span></div>
              {qr_section}
            </article>
            """
        )

    out_dir = settings.output_dir / "storefront-vietqr"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / "index.html"
    out_file.write_text(
        f"""<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Bộ Công Cụ Offline Cho Freelancer &amp; Shop Nhỏ</title>
  <style>
    body {{ margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: #f1f5f9; color: #0f172a; line-height: 1.55; }}
    .header {{ background: #1e1b4b; color: #fff; padding: 36px 20px; text-align: center; }}
    .header h1 {{ margin: 0 0 8px; font-size: 28px; }}
    .header p {{ margin: 0 auto; max-width: 640px; color: #c7d2fe; }}
    .grid {{ max-width: 1080px; margin: 28px auto 48px; padding: 0 16px; display: grid; grid-template-columns: repeat(auto-fit, minmax(310px, 1fr)); gap: 20px; }}
    .card {{ background: #fff; border: 1px solid #e2e8f0; border-radius: 16px; padding: 22px; box-shadow: 0 10px 25px rgba(15,23,42,.05); display: flex; flex-direction: column; }}
    .badge {{ align-self: flex-start; background: #eef2ff; color: #3730a3; font-size: 12px; font-weight: 700; padding: 4px 10px; border-radius: 999px; }}
    h2 {{ font-size: 19px; margin: 12px 0 8px; }}
    .desc {{ color: #475569; font-size: 14px; flex: 1; }}
    .price {{ font-size: 24px; font-weight: 800; color: #4f46e5; margin: 10px 0 14px; }}
    .usd {{ font-size: 13px; color: #64748b; font-weight: 500; }}
    .qr-box {{ background: #f8fafc; border: 1px solid #cbd5e1; border-radius: 12px; padding: 12px; display: flex; gap: 12px; align-items: center; }}
    .qr-box img {{ width: 112px; height: 112px; border-radius: 8px; background: #fff; border: 1px solid #e2e8f0; flex-shrink: 0; }}
    .qr-meta {{ font-size: 12.5px; }}
    code {{ background: #e2e8f0; padding: 1px 5px; border-radius: 4px; font-size: 12px; }}
    .muted {{ color: #64748b; font-size: 12px; margin-top: 6px; }}
    footer {{ text-align: center; padding: 20px; color: #64748b; font-size: 13px; }}
  </style>
</head>
<body>
  <header class="header">
    <h1>Công Cụ Số Offline — Không Phí Thuê Bao Hàng Tháng</h1>
    <p>Mở trực tiếp trên trình duyệt máy tính &amp; điện thoại · Dữ liệu lưu cục bộ an toàn · Thanh toán 1 lần dùng trọn đời qua VietQR.</p>
  </header>
  <main class="grid">
    {''.join(cards_html)}
  </main>
  <footer>Hỗ trợ &amp; nhận file tải ngay sau chuyển khoản: {html.escape(owner_contact)}</footer>
</body>
</html>
""",
        encoding="utf-8",
    )
    return out_file


if __name__ == "__main__":
    path = build_storefront()
    print(f"Built storefront: {path}")
