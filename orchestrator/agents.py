"""Specialized worker agents coordinated by the LeadOrchestratorAgent."""

from __future__ import annotations

import html
import json
import os
import shutil
import zipfile
from pathlib import Path
from typing import Any

from .config import Settings
from .llm import LLMClient
from .models import (
    DistributionDraft,
    ListingPackage,
    MarketBrief,
    ProductArtifact,
    QualityReport,
)


CATALOG_SEEDS: list[dict[str, Any]] = [
    {
        "slug": "billcraft-pro",
        "title": "BillCraft Pro — Offline Invoice, Quotation & VietQR Studio",
        "target_audience": "Freelancers, solo designers/developers, and small online shops in Vietnam & worldwide",
        "pain_point": "SaaS invoicing tools cost $10-$20/month and rarely support instant VietQR + bilingual VI/EN A4 PDF invoices offline",
        "pain_point_vi": "Nhiều phần mềm tạo hóa đơn thu phí 250k–500k/tháng và ít hỗ trợ tạo mã VietQR kèm xuất PDF A4 song ngữ Việt – Anh ngay trên trình duyệt",
        "product_format": "Single-file offline HTML5 web app + User Guide + Sales Copy Bundle",
        "suggested_price_usd": 7.0,
        "suggested_price_vnd": 79000,
        "recommended_channels": [
            "Direct VietQR Landing Page (0% platform fee, instant VND)",
            "Ko-fi Shop via PayPal (no minimum payout threshold)",
            "Payhip via PayPal (direct instant payout, no threshold)",
        ],
        "keywords": [
            "offline invoice generator",
            "vietqr invoice template",
            "freelancer quotation tool",
            "báo giá hóa đơn freelancer",
            "quản lý công nợ không phí tháng",
        ],
        "rationale": (
            "Solves an immediate daily pain point (getting paid faster with clean PDF invoices + VietQR). "
            "Requires only 3-4 Vietnamese sales at 79,000 VND (or 2 international sales at $7) to reach the first $10."
        ),
    },
    {
        "slug": "freelance-scope-shield-kit",
        "title": "Freelance Scope Shield — Bilingual Contract, Brief & Milestone Tracker Kit",
        "target_audience": "Vietnamese & SEA freelancers working with domestic and overseas clients",
        "pain_point": "Scope creep and late payments happen because freelancers start projects without clear milestones or deposit clauses",
        "pain_point_vi": "Freelancer hay bị khách yêu cầu sửa vô hạn hoặc chậm thanh toán vì thiếu bảng phạm vi công việc và điều khoản đặt cọc rõ ràng ngay từ đầu",
        "product_format": "Offline Interactive Milestone Calculator + Bilingual VI/EN Scope Agreement Templates (Markdown/HTML)",
        "suggested_price_usd": 6.0,
        "suggested_price_vnd": 69000,
        "recommended_channels": [
            "Direct VietQR Landing Page (0% fee)",
            "Ko-fi Shop via PayPal",
            "Payhip via PayPal",
        ],
        "keywords": [
            "freelance contract template vietnam",
            "scope creep checklist",
            "mẫu hợp đồng freelancer song ngữ",
            "milestone payment tracker",
        ],
        "rationale": "High perceived value for freelancers protecting multi-million VND projects; lightweight digital download.",
    },
    {
        "slug": "smallshop-profit-margin-calc",
        "title": "ShopMargin Offline — Shopee/TikTok Shop Fee & True Net Profit Calculator",
        "target_audience": "Small Vietnamese e-commerce sellers on Shopee, TikTok Shop, and Facebook",
        "pain_point": "Sellers lose money without realizing platform commissions, voucher fees, ad spend, and return rates eat their margin",
        "pain_point_vi": "Chủ shop online dễ bán bị lỗ mà không hay vì phí sàn, freeship, quảng cáo và tỷ lệ hoàn hàng ăn mòn biên lợi nhuận",
        "product_format": "Single-file offline HTML5 calculator + CSV export + pricing cheat sheet",
        "suggested_price_usd": 5.0,
        "suggested_price_vnd": 59000,
        "recommended_channels": [
            "Direct VietQR Landing Page (0% fee)",
            "Facebook/Threads Vietnamese seller communities (human-approved value post)",
        ],
        "keywords": [
            "tính lợi nhuận shopee tiktok shop",
            "công cụ tính giá bán online",
            "ecommerce margin calculator offline",
        ],
        "rationale": "Strong recurring demand among small online sellers; easy to demonstrate value with a 30-second screenshot.",
    },
]


class MarketResearchAgent:
    """Agent 1: Identifies realistic, low-maintenance digital micro-product opportunities."""

    name = "MarketResearchAgent"

    def __init__(self, llm: LLMClient) -> None:
        self.llm = llm

    def run(self, niche_hint: str = "", cycle_index: int = 0) -> MarketBrief:
        seed = CATALOG_SEEDS[cycle_index % len(CATALOG_SEEDS)]
        if niche_hint:
            for item in CATALOG_SEEDS:
                if niche_hint.lower() in item["slug"] or niche_hint.lower() in item["title"].lower():
                    seed = item
                    break

        fallback_rationale = seed["rationale"]
        resp = self.llm.generate(
            system_prompt=(
                "You are a pragmatic digital-product market researcher focused on Vietnam and global micro-tools. "
                "Give a concise 2-sentence positioning rationale explaining why buyers will pay $5-$9 or 59k-99k VND."
            ),
            user_prompt=(
                f"Product: {seed['title']}\nAudience: {seed['target_audience']}\n"
                f"Pain point: {seed['pain_point']}\nNiche hint: {niche_hint or 'default'}"
            ),
            fallback_text=fallback_rationale,
        )

        return MarketBrief(
            slug=seed["slug"],
            title=seed["title"],
            target_audience=seed["target_audience"],
            pain_point=seed["pain_point"],
            pain_point_vi=seed["pain_point_vi"],
            product_format=seed["product_format"],
            suggested_price_usd=seed["suggested_price_usd"],
            suggested_price_vnd=seed["suggested_price_vnd"],
            recommended_channels=list(seed["recommended_channels"]),
            keywords=list(seed["keywords"]),
            rationale=resp.text.strip() or fallback_rationale,
        )


class ProductBuilderAgent:
    """Agent 2: Builds and packages sellable, zero-dependency digital product bundles."""

    name = "ProductBuilderAgent"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def run(self, brief: MarketBrief) -> ProductArtifact:
        bundle_dir = self.settings.output_dir / brief.slug
        bundle_dir.mkdir(parents=True, exist_ok=True)
        files_created: list[str] = []

        curated_source = self.settings.root_dir / "products" / brief.slug
        if curated_source.exists():
            for src_file in sorted(curated_source.iterdir()):
                if src_file.is_file():
                    dest = bundle_dir / src_file.name
                    shutil.copy2(src_file, dest)
                    files_created.append(dest.name)
        else:
            files_created.extend(self._generate_micro_tool_bundle(brief, bundle_dir))

        checkout_file = bundle_dir / "sales_page_vietqr.html"
        checkout_file.write_text(self._build_vietqr_sales_page(brief), encoding="utf-8")
        files_created.append(checkout_file.name)

        metadata_file = bundle_dir / "manifest.json"
        metadata_file.write_text(
            json.dumps(
                {
                    "slug": brief.slug,
                    "title": brief.title,
                    "price_usd": brief.suggested_price_usd,
                    "price_vnd": brief.suggested_price_vnd,
                    "files": files_created,
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        files_created.append(metadata_file.name)

        zip_path = self.settings.output_dir / f"{brief.slug}-release.zip"
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for fname in files_created:
                if fname == "sales_page_vietqr.html":
                    continue  # Sales page is hosted publicly; buyer download gets product files
                zf.write(bundle_dir / fname, arcname=f"{brief.slug}/{fname}")

        return ProductArtifact(
            slug=brief.slug,
            bundle_dir=str(bundle_dir),
            zip_path=str(zip_path),
            files_created=files_created,
            summary=f"Packaged {len(files_created)} files and release archive {zip_path.name}",
        )

    def _generate_micro_tool_bundle(self, brief: MarketBrief, bundle_dir: Path) -> list[str]:
        """Generate a clean standalone offline tool + bilingual guide for additional catalog items."""
        title_esc = html.escape(brief.title)
        pain_esc = html.escape(brief.pain_point)

        if brief.slug == "smallshop-profit-margin-calc":
            app_html = self._render_shop_margin_tool(title_esc)
        else:
            app_html = self._render_scope_shield_tool(title_esc, pain_esc)

        index_path = bundle_dir / "index.html"
        index_path.write_text(app_html, encoding="utf-8")

        guide_path = bundle_dir / "USER_GUIDE.md"
        guide_path.write_text(
            f"# {brief.title}\n\n"
            f"## Hướng dẫn nhanh / Quick Start\n\n"
            f"1. Mở `index.html` bằng trình duyệt Chrome, Edge hoặc Safari.\n"
            f"2. Nhập thông số dự án/sản phẩm — mọi phép tính chạy 100% offline trên thiết bị của bạn.\n"
            f"3. Nhấn **In / Lưu PDF** hoặc **Sao chép tóm tắt** để gửi khách hàng hoặc lưu trữ.\n",
            encoding="utf-8",
        )
        return [index_path.name, guide_path.name]

    @staticmethod
    def _render_shop_margin_tool(title_esc: str) -> str:
        return f"""<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{title_esc}</title>
  <style>
    body {{ font-family: system-ui, sans-serif; background: #f8fafc; color: #0f172a; margin: 0; padding: 24px; }}
    .wrap {{ max-width: 760px; margin: 0 auto; background: #fff; border: 1px solid #e2e8f0; border-radius: 14px; padding: 24px; }}
    h1 {{ margin-top: 0; font-size: 22px; color: #0f766e; }}
    .grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }}
    label {{ display: block; font-size: 13px; font-weight: 600; color: #475569; margin-bottom: 4px; }}
    input {{ width: 100%; padding: 9px; border: 1px solid #cbd5e1; border-radius: 8px; box-sizing: border-box; }}
    .result {{ margin-top: 20px; padding: 16px; border-radius: 12px; background: #f0fdfa; border: 1px solid #99f6e4; }}
    .big {{ font-size: 26px; font-weight: 800; color: #0f766e; }}
    @media (max-width: 600px) {{ .grid {{ grid-template-columns: 1fr; }} }}
  </style>
</head>
<body>
  <div class="wrap">
    <h1>{title_esc}</h1>
    <p>Tính lợi nhuận ròng thực tế sau phí sàn, phí thanh toán, mã giảm giá, đóng gói và tỷ lệ hoàn hàng.</p>
    <div class="grid">
      <div><label>Giá bán (VNĐ)</label><input id="price" type="number" value="199000" /></div>
      <div><label>Giá vốn nhập hàng (VNĐ)</label><input id="cogs" type="number" value="85000" /></div>
      <div><label>Tổng phí sàn + Freeship + Thanh toán (%)</label><input id="feePct" type="number" step="0.1" value="14.5" /></div>
      <div><label>Chi phí đóng gói + vận hành / đơn (VNĐ)</label><input id="pack" type="number" value="8000" /></div>
      <div><label>Chi phí quảng cáo / đơn (VNĐ)</label><input id="ads" type="number" value="25000" /></div>
      <div><label>Tỷ lệ hoàn hàng dự kiến (%)</label><input id="retPct" type="number" step="0.5" value="5" /></div>
    </div>
    <div class="result">
      <div>Lợi nhuận ròng / đơn: <span class="big" id="net">0 ₫</span></div>
      <div id="detail" style="margin-top:8px; font-size:14px; color:#334155;"></div>
    </div>
  </div>
  <script>
    const ids = ["price", "cogs", "feePct", "pack", "ads", "retPct"];
    function calc() {{
      const price = +document.getElementById("price").value || 0;
      const cogs = +document.getElementById("cogs").value || 0;
      const fee = price * ((+document.getElementById("feePct").value || 0) / 100);
      const pack = +document.getElementById("pack").value || 0;
      const ads = +document.getElementById("ads").value || 0;
      const retCost = (pack + ads) * ((+document.getElementById("retPct").value || 0) / 100);
      const net = price - cogs - fee - pack - ads - retCost;
      const margin = price > 0 ? ((net / price) * 100).toFixed(1) : "0.0";
      document.getElementById("net").textContent = Math.round(net).toLocaleString("vi-VN") + " ₫ (" + margin + "%)";
      document.getElementById("detail").textContent =
        "Phí sàn: " + Math.round(fee).toLocaleString("vi-VN") + " ₫ | Chi phí hoàn dự phòng: " + Math.round(retCost).toLocaleString("vi-VN") + " ₫";
    }}
    ids.forEach((id) => document.getElementById(id).addEventListener("input", calc));
    calc();
  </script>
</body>
</html>
"""

    @staticmethod
    def _render_scope_shield_tool(title_esc: str, pain_esc: str) -> str:
        return f"""<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{title_esc}</title>
  <style>
    body {{ font-family: system-ui, sans-serif; background: #f8fafc; color: #0f172a; margin: 0; padding: 24px; }}
    .wrap {{ max-width: 820px; margin: 0 auto; background: #fff; border: 1px solid #e2e8f0; border-radius: 14px; padding: 24px; }}
    h1 {{ margin-top: 0; font-size: 22px; color: #4338ca; }}
    .grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }}
    label {{ display: block; font-size: 13px; font-weight: 600; color: #475569; margin-bottom: 4px; }}
    input, textarea {{ width: 100%; padding: 8px; border: 1px solid #cbd5e1; border-radius: 8px; box-sizing: border-box; }}
    pre {{ background: #f1f5f9; padding: 16px; border-radius: 10px; white-space: pre-wrap; font-size: 13px; }}
    button {{ margin-top: 12px; background: #4338ca; color: #fff; border: none; padding: 10px 16px; border-radius: 8px; cursor: pointer; }}
  </style>
</head>
<body>
  <div class="wrap">
    <h1>{title_esc}</h1>
    <p>{pain_esc}</p>
    <div class="grid">
      <div><label>Tên dự án / Project</label><input id="proj" value="Thiết kế Website Landing Page" /></div>
      <div><label>Tổng giá trị (VNĐ)</label><input id="budget" type="number" value="5000000" /></div>
      <div><label>Đặt cọc đợt 1 (%)</label><input id="dep" type="number" value="40" /></div>
      <div><label>Số vòng chỉnh sửa miễn phí</label><input id="rev" type="number" value="2" /></div>
    </div>
    <button id="copyBtn">Sao chép bản thỏa thuận song ngữ</button>
    <pre id="out"></pre>
  </div>
  <script>
    function render() {{
      const proj = document.getElementById("proj").value;
      const budget = +document.getElementById("budget").value || 0;
      const dep = +document.getElementById("dep").value || 0;
      const rev = +document.getElementById("rev").value || 0;
      const m1 = Math.round(budget * dep / 100);
      const m2 = budget - m1;
      document.getElementById("out").textContent =
`THỎA THUẬN PHẠM VI CÔNG VIỆC / PROJECT SCOPE AGREEMENT
Dự án / Project: ${{proj}}
Tổng chi phí / Total Fee: ${{budget.toLocaleString("vi-VN")}} VNĐ
- Đợt 1 (Đặt cọc ${{dep}}% trước khi bắt đầu): ${{m1.toLocaleString("vi-VN")}} VNĐ
- Đợt 2 (Nghiệm thu & bàn giao file gốc): ${{m2.toLocaleString("vi-VN")}} VNĐ
Số vòng chỉnh sửa bao gồm / Included Revisions: ${{rev}} vòng.
Các yêu cầu phát sinh ngoài phạm vi sẽ được báo giá riêng trước khi thực hiện.`;
    }}
    ["proj", "budget", "dep", "rev"].forEach((id) => document.getElementById(id).addEventListener("input", render));
    document.getElementById("copyBtn").addEventListener("click", () => navigator.clipboard?.writeText(document.getElementById("out").textContent));
    render();
  </script>
</body>
</html>
"""

    @staticmethod
    def _build_vietqr_sales_page(brief: MarketBrief) -> str:
        """Build a ready-to-host bilingual landing page with configurable VietQR + Ko-fi checkout.

        Bank details are read exclusively from environment variables at build time
        (never hardcoded in repository source code).
        """
        bank_id = os.getenv("VIETQR_BANK_ID", "").strip()
        account_no = os.getenv("VIETQR_ACCOUNT_NO", "").strip()
        account_name = os.getenv("VIETQR_ACCOUNT_NAME", "").strip()
        contact_info = os.getenv("OWNER_CONTACT", "Nhập Zalo / Email của bạn trong .env").strip()
        kofi_url = os.getenv("KOFI_PRODUCT_URL", "").strip()

        title_esc = html.escape(brief.title)
        pain_esc = html.escape(brief.pain_point_vi)
        audience_esc = html.escape(brief.target_audience)
        contact_esc = html.escape(contact_info)
        price_vnd_fmt = f"{brief.suggested_price_vnd:,}".replace(",", ".")

        if bank_id and account_no:
            qr_url = (
                f"https://img.vietqr.io/image/{bank_id}-{account_no}-compact2.png"
                f"?amount={brief.suggested_price_vnd}&addInfo=MUA%20{brief.slug.upper()}"
                + (f"&accountName={account_name}" if account_name else "")
            )
            vietqr_block = f"""
            <div class="qr-card">
              <img src="{html.escape(qr_url)}" alt="VietQR Payment" class="qr" />
              <div>
                <strong>Chuyển khoản nhanh qua VietQR (0% phí nền tảng)</strong>
                <p>Ngân hàng: <b>{html.escape(bank_id)}</b> · STK: <b>{html.escape(account_no)}</b></p>
                <p>Số tiền: <b>{price_vnd_fmt} VNĐ</b> · Nội dung: <code>MUA {html.escape(brief.slug.upper())}</code></p>
                <p class="muted">Sau khi chuyển khoản, gửi ảnh biên lai tới: <b>{contact_esc}</b> để nhận file tải ngay.</p>
              </div>
            </div>
            """
        else:
            vietqr_block = f"""
            <div class="qr-card">
              <div>
                <strong>Cấu hình VietQR của riêng bạn</strong>
                <p class="muted">Thêm <code>VIETQR_BANK_ID</code>, <code>VIETQR_ACCOUNT_NO</code>, <code>VIETQR_ACCOUNT_NAME</code> và <code>OWNER_CONTACT</code> vào file <code>.env</code> cục bộ (không commit lên Git công khai) rồi chạy lại <code>python3 main.py --once</code> để tạo trang bán hàng có sẵn mã QR nhận tiền trực tiếp.</p>
              </div>
            </div>
            """

        kofi_btn = (
            f'<a class="btn-secondary" href="{html.escape(kofi_url)}" target="_blank" rel="noopener">'
            f'Buy Internationally (${brief.suggested_price_usd:.0f} USD via Ko-fi / PayPal)</a>'
            if kofi_url
            else '<span class="muted">Quốc tế: Gắn link Ko-fi / Payhip vào biến <code>KOFI_PRODUCT_URL</code> trong <code>.env</code>.</span>'
        )

        return f"""<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{title_esc}</title>
  <style>
    body {{ margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: #f8fafc; color: #0f172a; line-height: 1.6; }}
    .hero {{ max-width: 820px; margin: 32px auto; background: #fff; border: 1px solid #e2e8f0; border-radius: 16px; padding: 32px; box-shadow: 0 12px 32px rgba(15,23,42,.06); }}
    .tag {{ display: inline-block; background: #eef2ff; color: #3730a3; padding: 4px 12px; border-radius: 999px; font-size: 12px; font-weight: 700; }}
    h1 {{ font-size: 28px; margin: 12px 0 8px; line-height: 1.25; }}
    .price-row {{ display: flex; gap: 16px; align-items: baseline; margin: 18px 0; }}
    .price-vnd {{ font-size: 32px; font-weight: 800; color: #4f46e5; }}
    .price-usd {{ font-size: 15px; color: #64748b; }}
    ul {{ padding-left: 20px; }}
    .qr-card {{ margin-top: 22px; padding: 18px; border: 1px solid #cbd5e1; border-radius: 12px; background: #f8fafc; display: flex; gap: 18px; align-items: center; flex-wrap: wrap; }}
    .qr {{ width: 170px; height: 170px; border-radius: 10px; border: 1px solid #e2e8f0; background: #fff; }}
    .btn-secondary {{ display: inline-block; margin-top: 14px; padding: 10px 18px; border-radius: 8px; background: #0f172a; color: #fff; text-decoration: none; font-weight: 600; }}
    .muted {{ color: #64748b; font-size: 13px; }}
  </style>
</head>
<body>
  <main class="hero">
    <span class="tag">Mua 1 lần · Dùng trọn đời · Chạy 100% Offline</span>
    <h1>{title_esc}</h1>
    <p>{pain_esc}</p>
    <div class="price-row">
      <span class="price-vnd">{price_vnd_fmt} VNĐ</span>
      <span class="price-usd">(hoặc ${brief.suggested_price_usd:.0f} USD cho khách quốc tế)</span>
    </div>
    <ul>
      <li><strong>Dành cho:</strong> {audience_esc}</li>
      <li><strong>Không phí thuê bao hàng tháng:</strong> Mở trực tiếp trên trình duyệt máy tính hoặc điện thoại.</li>
      <li><strong>Riêng tư tuyệt đối:</strong> Dữ liệu lưu cục bộ trên máy bạn, có sao lưu JSON và xuất CSV.</li>
      <li><strong>Kèm hướng dẫn song ngữ Việt – Anh</strong> đầy đủ.</li>
    </ul>
    {vietqr_block}
    <div style="margin-top:16px">{kofi_btn}</div>
  </main>
</body>
</html>
"""


class ListingCopyAgent:
    """Agent 3: Writes honest, clear bilingual storefront copy (Ko-fi, Payhip, Gumroad, VietQR)."""

    name = "ListingCopyAgent"

    def __init__(self, llm: LLMClient) -> None:
        self.llm = llm

    def run(self, brief: MarketBrief, artifact: ProductArtifact) -> ListingPackage:
        price_vnd_fmt = f"{brief.suggested_price_vnd:,}".replace(",", ".")

        default_en = (
            f"Stop paying monthly subscriptions for simple business tools. **{brief.title}** runs 100% offline "
            f"in your browser with zero logins, full privacy, PDF printing, CSV export, and JSON backups. "
            f"Built for {brief.target_audience}."
        )
        default_vi = (
            f"Không còn tốn phí thuê bao hàng tháng cho các công cụ làm việc cơ bản. **{brief.title}** chạy 100% "
            f"trực tiếp trên trình duyệt (máy tính & điện thoại), không cần tạo tài khoản, bảo mật dữ liệu tuyệt đối, "
            f"hỗ trợ xuất PDF khổ A4, CSV và sao lưu JSON. Giá chỉ {price_vnd_fmt} VNĐ mua 1 lần dùng trọn đời."
        )

        en_resp = self.llm.generate(
            system_prompt="Write concise, honest, zero-hype digital product copy (3-4 sentences, English).",
            user_prompt=f"Title: {brief.title}\nPain: {brief.pain_point}\nPrice: ${brief.suggested_price_usd}",
            fallback_text=default_en,
        )
        vi_resp = self.llm.generate(
            system_prompt="Viết mô tả sản phẩm số trung thực, rõ ràng, không phóng đại (3-4 câu, tiếng Việt).",
            user_prompt=f"Sản phẩm: {brief.title}\nVấn đề: {brief.pain_point}\nGiá: {price_vnd_fmt} VNĐ",
            fallback_text=default_vi,
        )

        faq = (
            "## FAQ\n\n"
            "- **Có cần trả phí hàng tháng không?** Không, mua 1 lần dùng vĩnh viễn.\n"
            "- **Dữ liệu của tôi có bị gửi lên server không?** Không, toàn bộ dữ liệu lưu trên trình duyệt của bạn.\n"
            "- **Dùng được trên Windows, macOS và điện thoại không?** Có, chỉ cần trình duyệt web hiện đại.\n"
            "- **Refund Policy:** Full refund within 7 days if the file does not work as described.\n"
        )

        listing_path = Path(artifact.bundle_dir) / "LISTING_COPY.md"
        listing_path.write_text(
            f"# Storefront Listing Copy — {brief.title}\n\n"
            f"## Pricing\n- Vietnam Direct (VietQR): **{price_vnd_fmt} VNĐ**\n"
            f"- Global (Ko-fi / Payhip via PayPal): **${brief.suggested_price_usd:.0f} USD**\n\n"
            f"## Tiếng Việt\n{vi_resp.text.strip()}\n\n"
            f"## English\n{en_resp.text.strip()}\n\n"
            f"{faq}",
            encoding="utf-8",
        )

        return ListingPackage(
            slug=brief.slug,
            title_en=brief.title,
            title_vi=f"{brief.title} (Bản Song Ngữ Offline)",
            tagline_en="One-time purchase. 100% offline privacy. Instant download.",
            tagline_vi=f"Mua 1 lần {price_vnd_fmt}đ · Dùng trọn đời · Chạy 100% Offline",
            description_en=en_resp.text.strip(),
            description_vi=vi_resp.text.strip(),
            price_usd=brief.suggested_price_usd,
            price_vnd=brief.suggested_price_vnd,
            faq_markdown=faq,
            listing_file=str(listing_path),
        )


class QualityAuditAgent:
    """Agent 4: Runs deterministic quality, integrity, and policy-safety audits."""

    name = "QualityAuditAgent"

    BANNED_HYPE_PHRASES = (
        "guaranteed millionaire",
        "get rich overnight",
        "100% passive riches",
        "cam kết giàu nhanh",
    )

    def run(self, artifact: ProductArtifact, listing: ListingPackage) -> QualityReport:
        checks: list[dict[str, Any]] = []
        warnings: list[str] = []
        recommendations: list[str] = []

        bundle_dir = Path(artifact.bundle_dir)
        zip_path = Path(artifact.zip_path)
        index_html = bundle_dir / "index.html"
        guide_md = bundle_dir / "USER_GUIDE.md"
        listing_md = Path(listing.listing_file)

        checks.append({"name": "release_zip_exists", "ok": zip_path.exists() and zip_path.stat().st_size > 500})
        checks.append({"name": "index_html_exists", "ok": index_html.exists() and index_html.stat().st_size > 1000})
        checks.append({"name": "user_guide_exists", "ok": guide_md.exists()})
        checks.append({"name": "listing_copy_exists", "ok": listing_md.exists()})

        html_text = index_html.read_text(encoding="utf-8") if index_html.exists() else ""
        has_doctype = "<!DOCTYPE html>" in html_text and "</html>" in html_text
        checks.append({"name": "valid_html_shell", "ok": has_doctype})

        combined_copy = f"{listing.description_en}\n{listing.description_vi}".lower()
        clean_claims = not any(phrase in combined_copy for phrase in self.BANNED_HYPE_PHRASES)
        checks.append({"name": "honest_no_hype_claims", "ok": clean_claims})

        if not os.getenv("VIETQR_ACCOUNT_NO"):
            warnings.append(
                "VIETQR_ACCOUNT_NO chưa được thiết lập trong .env nên trang sales_page_vietqr.html đang ở chế độ hướng dẫn."
            )
            recommendations.append(
                "Điền VIETQR_BANK_ID, VIETQR_ACCOUNT_NO, OWNER_CONTACT vào .env cục bộ rồi chạy lại để nhúng QR nhận tiền."
            )

        if not os.getenv("KOFI_PRODUCT_URL"):
            recommendations.append(
                "Upload file ZIP lên Ko-fi hoặc Payhip (kết nối PayPal, không giới hạn rút tối thiểu) rồi gắn link vào KOFI_PRODUCT_URL."
            )

        passed_count = sum(1 for c in checks if c["ok"])
        score = int(round((passed_count / max(1, len(checks))) * 100))
        passed = all(c["ok"] for c in checks)

        return QualityReport(
            passed=passed,
            score=score,
            checks=checks,
            warnings=warnings,
            recommendations=recommendations,
        )


class DistributionDraftAgent:
    """Agent 5: Prepares value-first, human-approved launch posts (never auto-spams)."""

    name = "DistributionDraftAgent"

    def __init__(self, llm: LLMClient) -> None:
        self.llm = llm

    def run(self, brief: MarketBrief, listing: ListingPackage) -> list[DistributionDraft]:
        price_vnd_fmt = f"{brief.suggested_price_vnd:,}".replace(",", ".")

        vi_default = (
            f"Mình vừa đóng gói công cụ nhỏ **{brief.title}** chạy 100% offline trên trình duyệt "
            f"(không cần cài app, không phí hàng tháng). {brief.pain_point_vi}.\n\n"
            f"Tính năng chính:\n"
            f"- Tạo hóa đơn / báo giá song ngữ Việt – Anh, xuất PDF A4 sạch đẹp\n"
            f"- Tự tạo mã VietQR kèm số tiền + nội dung chuyển khoản\n"
            f"- Lưu lịch sử công nợ cục bộ & xuất CSV/JSON\n\n"
            f"Mình để giá trải nghiệm chỉ {price_vnd_fmt}đ (mua 1 lần dùng trọn đời). "
            f"Ai cần xem ảnh demo hoặc dùng thử có thể bình luận / nhắn tin nhé!"
        )

        en_default = (
            f"I built a tiny single-file offline web tool: **{brief.title}** — zero subscriptions, "
            f"zero cloud lock-in, works straight from your browser with print-ready A4 PDF export, "
            f"local invoice history, and CSV/JSON backup.\n\n"
            f"Available as a one-time ${brief.suggested_price_usd:.0f} download on Ko-fi / Payhip. "
            f"Happy to hear any feature requests from fellow freelancers!"
        )

        vi_resp = self.llm.generate(
            system_prompt="Viết 1 bài chia sẻ ngắn, tự nhiên, mang lại giá trị cho cộng đồng Freelancer Việt Nam trên Threads/Facebook. Không spam, không nói quá.",
            user_prompt=f"Sản phẩm: {brief.title}\nGiá: {price_vnd_fmt}đ\nVấn đề: {brief.pain_point_vi}",
            fallback_text=vi_default,
        )

        return [
            DistributionDraft(
                channel="threads_facebook_vn",
                language="vi",
                title=f"[Duyệt trước khi đăng] Giới thiệu {brief.slug} ({price_vnd_fmt}đ)",
                body=vi_resp.text.strip(),
                call_to_action="Đính kèm ảnh chụp màn hình thật + link trang VietQR hoặc nhắn Zalo nhận file",
                requires_human_approval=True,
            ),
            DistributionDraft(
                channel="reddit_x_indiehacker",
                language="en",
                title=f"[Human Approval Required] Launch post for {brief.slug} (${brief.suggested_price_usd:.0f})",
                body=en_default,
                call_to_action="Attach a live screenshot + your Ko-fi / Payhip checkout URL",
                requires_human_approval=True,
            ),
        ]
