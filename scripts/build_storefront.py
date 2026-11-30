"""Build the Agent Income Studio bilingual static storefront, free tools, and SEO assets.

Zero external Python dependencies (Python 3.12 stdlib only) and zero imports from
``orchestrator/`` so storefront generation remains completely isolated and reliable.

Public API:
    parse_dotenv(dotenv_path: Path) -> dict[str, str]
    load_config(env=None, dotenv_path=None, environ=None) -> StorefrontConfig
    build_storefront(output_dir=None, env=None, guides_source_dir=None) -> dict[str, Any]

CLI:
    python3 scripts/build_storefront.py [--output-dir docs] [--json]
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import html
import json
import math
import os
from pathlib import Path
import re
import struct
import sys
from typing import Any, Mapping
import unicodedata
import urllib.parse
from xml.sax.saxutils import escape as xml_escape
import zlib

# =============================================================================
# Section 1: Constants, Dataclasses & Canonical 6-Offer / 3-Tool Catalog
# =============================================================================

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT_DIR = ROOT / "docs"
DEFAULT_GUIDES_SOURCE_DIR = ROOT / "marketing" / "seo_guides"
BUILD_LASTMOD = "2026-11-29"

DEFAULT_BANK_ID = "MB"
DEFAULT_ACCOUNT_NO = "0343814123"
DEFAULT_ACCOUNT_NAME = ""  # Guardrail #1: NEVER hardcode an unverified account holder name.
DEFAULT_OWNER_ZALO = "0343814123"
DEFAULT_OWNER_EMAIL = "baviet0502@gmail.com"
DEFAULT_SITE_BASE_URL = "https://baviet0501-cyber.github.io/agent-income-studio/"
DEFAULT_VND_PER_USD = 25850.0
MIN_VND_PER_USD = 100.0
MAX_VND_PER_USD = 1_000_000.0
REPO_GITHUB_URL = "https://github.com/baviet0501-cyber/agent-income-studio"

TAX_DISCLAIMER_VI = (
    "Công cụ ước tính tham khảo, không thay thế tư vấn thuế/pháp lý — "
    "đối chiếu lại trên thuedientu.gdt.gov.vn / eTax Mobile"
)
TAX_DISCLAIMER_EN = (
    "Reference estimation tool only, not tax or legal advice — verify official "
    "filings on thuedientu.gdt.gov.vn / eTax Mobile or with a licensed tax advisor."
)

BANK_VERIFY_NOTE_VI = (
    "Vui lòng kiểm tra kỹ tên chủ tài khoản hiển thị trực tiếp trên ứng dụng "
    "ngân hàng của bạn khi quét mã VietQR trước khi xác nhận chuyển khoản."
)
BANK_VERIFY_NOTE_EN = (
    "Please verify the recipient account holder name shown directly in your "
    "banking app when scanning VietQR before confirming payment."
)

BANK_DISPLAY_NAMES: dict[str, str] = {
    "MB": "MB Bank",
    "VCB": "Vietcombank",
    "TCB": "Techcombank",
    "ACB": "ACB",
    "BIDV": "BIDV",
    "ICB": "VietinBank",
    "VPB": "VPBank",
    "TPB": "TPBank",
    "VIB": "VIB",
    "MSB": "MSB",
    "SHB": "SHB",
}


@dataclass(frozen=True)
class StorefrontConfig:
    bank_id: str
    account_no: str
    account_name: str
    owner_zalo: str
    owner_email: str
    owner_contact: str
    payhip_url: str
    kofi_url: str
    site_base_url: str
    vnd_per_usd: float

    @property
    def bank_display_name(self) -> str:
        return BANK_DISPLAY_NAMES.get(self.bank_id.upper(), f"{self.bank_id} Bank")

    @property
    def contact_summary(self) -> str:
        if self.owner_contact:
            return self.owner_contact
        return f"Zalo: {self.owner_zalo} · Email: {self.owner_email}"


@dataclass(frozen=True)
class OfferSpec:
    slug: str
    tier: str  # "hero", "single", "service"
    name_vi: str
    name_en: str
    tagline_vi: str
    tagline_en: str
    badge_vi: str
    badge_en: str
    price_vnd: int
    deposit_vnd: int | None
    global_usd: int
    memo: str
    deliverable_vi: str
    deliverable_en: str
    features_vi: tuple[str, ...]
    features_en: tuple[str, ...]


@dataclass(frozen=True)
class ToolSpec:
    slug: str
    filename: str
    title_vi: str
    title_en: str
    summary_vi: str
    summary_en: str
    bullets_vi: tuple[str, ...]
    bullets_en: tuple[str, ...]
    cta_vi: str
    cta_en: str
    upgrade_anchor: str


CANONICAL_OFFERS: tuple[OfferSpec, ...] = (
    OfferSpec(
        slug="combo-tong-ket-2026",
        tier="hero",
        name_vi="Combo Tổng Kết 2026 & Tết 2027",
        name_en="2026 Year-End & Tet 2027 Complete Bundle",
        tagline_vi=(
            "Trọn bộ 3 App Pro Offline + File Excel/Google Sheets sổ S1a/S2a-HKD "
            "(TT 152/2025) & Kế hoạch nhập hàng Tết 2027 + Apps Script tự động gửi PDF."
        ),
        tagline_en=(
            "All 3 Offline Pro HTML Apps + Formula-Driven Excel/Google Sheets "
            "(S1a/S2a-HKD & Tet 2027 Planner) + Apps Script PDF-to-Drive-Gmail Automation."
        ),
        badge_vi="GÓI CHỦ LỰC · TIẾT KIỆM >50%",
        badge_en="HERO BUNDLE · BEST VALUE",
        price_vnd=249000,
        deposit_vnd=None,
        global_usd=19,
        memo="AIS COMBO2026",
        deliverable_vi="File ZIP qua Google Drive + Gmail ngay sau khi xác nhận CK",
        deliverable_en="Private ZIP download via Google Drive + Email after confirmation",
        features_vi=(
            "Trọn bộ 3 App Pro Offline: BillCraft Pro v2.0, Scope Shield Pro & ShopMargin HKD 2026",
            "Workbook Excel/Sheets công thức sống: So_S1a_S2a_HKD_TT152_2025.xlsx & Kế hoạch Tết 2027",
            "Google Apps Script tự xuất hóa đơn PDF → lưu Google Drive → soạn/gửi Gmail tự động",
            "Bộ mẫu Hợp đồng Freelance song ngữ VI/EN (.md/.html) + Checklist quyết toán 31/01/2027",
            "Hỗ trợ cài đặt qua Zalo/Email 7 ngày + miễn phí cập nhật Q1/2027",
        ),
        features_en=(
            "All 3 Offline Pro Apps: BillCraft Pro v2.0, Freelance Scope Shield Pro & ShopMargin HKD 2026",
            "Formula-driven Excel/Google Sheets workbooks: S1a/S2a-HKD (TT 152/2025) & Tet 2027 Planner",
            "Google Apps Script (AutoInvoiceAndDriveDelivery.gs) for PDF -> Drive -> Gmail automation",
            "Bilingual VI/EN Freelance Contract Templates + Jan 31, 2027 reconciliation checklist",
            "7-day Zalo/Email onboarding support + free Q1 2027 updates",
        ),
    ),
    OfferSpec(
        slug="billcraft-pro",
        tier="single",
        name_vi="BillCraft Pro v2.0",
        name_en="BillCraft Pro v2.0",
        tagline_vi=(
            "App tạo hóa đơn / báo giá / biên nhận A4 có VietQR offline hoàn chỉnh "
            "(không watermark, tải logo, lưu danh bạ khách & lịch sử hóa đơn cục bộ)."
        ),
        tagline_en=(
            "White-label offline A4 invoice, quotation & receipt builder with custom logo, "
            "client address book, local history dashboard & offline EMVCo VietQR."
        ),
        badge_vi="APP PRO OFFLINE · MUA 1 LẦN",
        badge_en="OFFLINE PRO APP · ONE-TIME",
        price_vnd=99000,
        deposit_vnd=None,
        global_usd=9,
        memo="AIS BILLCRAFT",
        deliverable_vi="1 file HTML Pro offline + Hướng dẫn song ngữ (ZIP)",
        deliverable_en="Standalone Offline Pro HTML App + Bilingual Guide (ZIP)",
        features_vi=(
            "Bỏ hoàn toàn chữ ký Lite · Tải logo shop & khung chữ ký / con dấu",
            "VietQR EMVCo nội bộ chạy 100% không cần mạng + 3 giao diện A4 chuẩn in PDF",
            "Danh bạ khách hàng, thống kê công nợ localStorage, sao lưu CSV/JSON an toàn",
        ),
        features_en=(
            "100% white-label · Upload custom studio/shop logo + signature & stamp block",
            "Embedded offline EMVCo VietQR fallback + 3 crisp A4 PDF print themes",
            "Client address book, local invoice history dashboard & safe CSV/JSON backup",
        ),
    ),
    OfferSpec(
        slug="freelance-scope-shield-kit",
        tier="single",
        name_vi="Freelance Scope Shield Pro",
        name_en="Freelance Scope Shield Pro",
        tagline_vi=(
            "Bộ tạo SOW & hợp đồng dịch vụ song ngữ VI/EN chống phát sinh vô hạn: "
            "chia đợt cọc, phí chỉnh sửa ngoài scope, kill fee & chuyển giao IP."
        ),
        tagline_en=(
            "Offline bilingual VI/EN SOW & freelance contract generator with milestone splits, "
            "change-request pricing, IP transfer, kill fee & A4 PDF signing blocks."
        ),
        badge_vi="APP PRO OFFLINE · MUA 1 LẦN",
        badge_en="OFFLINE PRO APP · ONE-TIME",
        price_vnd=99000,
        deposit_vnd=None,
        global_usd=9,
        memo="AIS SCOPESHIELD",
        deliverable_vi="App HTML Pro offline + Bộ mẫu hợp đồng .md song ngữ (ZIP)",
        deliverable_en="Offline Pro HTML App + Standalone Bilingual .md Templates (ZIP)",
        features_vi=(
            "Sinh hợp đồng SOW song ngữ đầy đủ điều khoản IP, phí trễ hạn, bảo mật & kill fee",
            "Lưu lịch sử nhiều dự án trên máy, xuất PDF A4 2 cột chữ ký, Markdown & JSON",
            "Kèm sẵn 2 mẫu hợp đồng song ngữ VI/EN + Phụ lục Change Order (contract-vi.md & contract-en.md)",
        ),
        features_en=(
            "Full bilingual SOW contracts covering IP transfer, late fees, NDA & kill fee",
            "Local multi-project history, A4 PDF dual signature blocks, Markdown & JSON export",
            "Includes 2 bilingual VI/EN contract templates + Change Order Addendum (contract-vi.md & contract-en.md)",
        ),
    ),
    OfferSpec(
        slug="smallshop-profit-margin-calc",
        tier="single",
        name_vi="ShopMargin & HKD Tax Pro 2026",
        name_en="ShopMargin & HKD Tax Pro 2026",
        tagline_vi=(
            "App quản trị biên lãi đa SKU Shopee/TikTok 2026 (phí 18–29%, hoàn hàng, "
            "ROAS hòa vốn) kết hợp ước tính thuế HKD 1 tỷ & TNCN 5 bậc lưu cục bộ."
        ),
        tagline_en=(
            "Multi-SKU Shopee/TikTok 2026 net margin & reverse-pricing offline app "
            "with CSV import/export, 1B VND HKD tax/refund & 5-bracket PIT calculator."
        ),
        badge_vi="APP PRO OFFLINE · MUA 1 LẦN",
        badge_en="OFFLINE PRO APP · ONE-TIME",
        price_vnd=99000,
        deposit_vnd=None,
        global_usd=9,
        memo="AIS SHOPMARGIN",
        deliverable_vi="App HTML Pro offline + Hướng dẫn đối soát 2026 (ZIP)",
        deliverable_en="Offline Pro HTML App + 2026 Margin & Tax Guide (ZIP)",
        features_vi=(
            "Bảng quản lý hàng trăm SKU lưu cục bộ + nhập/xuất CSV hàng loạt & JSON backup",
            "Preset phí sàn 2026 thực tế (18%–29%), hoàn hàng/hư hỏng, giải ngược giá bán tối ưu",
            "Tích hợp đầy đủ bộ kiểm tra HKD 1 tỷ (S1a/S2a), hoàn 1.5%, giảm 30% TNCN & 5 bậc",
        ),
        features_en=(
            "Multi-SKU local catalog table with bulk CSV import/export & JSON backup",
            "Realistic 2026 18%–29% platform presets, return/damage loss & reverse price solver",
            "Integrated HKD 1B (S1a/S2a), 1.5% refund, 30% PIT reduction & 5-bracket PIT",
        ),
    ),
    OfferSpec(
        slug="setup-may-do-24h",
        tier="service",
        name_vi="Gói Setup May Đo 24h (Standard)",
        name_en="24h Custom Branded Setup (Standard)",
        tagline_vi=(
            "Cá nhân hóa toàn bộ thương hiệu (logo, màu sắc, mẫu hóa đơn VietQR, "
            "bảng giá SKU & sổ S1a/S2a-HKD Google Sheets) bàn giao trong 24 giờ."
        ),
        tagline_en=(
            "Done-for-you 24h setup: custom branding across all tools, configured VietQR "
            "templates, SKU profit sheet & Google Sheets S1a/S2a-HKD ledger."
        ),
        badge_vi="DỊCH VỤ 24H · CỌC TRƯỚC 50%",
        badge_en="24H SERVICE · 50% DEPOSIT",
        price_vnd=590000,
        deposit_vnd=295000,
        global_usd=49,
        memo="AIS SETUP590",
        deliverable_vi="Bao gồm trọn gói Combo 249k + Thiết lập riêng bàn giao 24h",
        deliverable_en="Includes full 249k Combo + Custom 24h branded setup",
        features_vi=(
            "Tặng kèm toàn bộ Combo Tổng Kết 2026 & Tết 2027 (trị giá 249.000đ)",
            "Gắn sẵn logo, thông tin hộ kinh doanh/freelancer, VietQR & bộ SKU thực tế của shop",
            "Thanh toán linh hoạt: cọc 50% (295.000đ) trước, thanh toán 50% khi nghiệm thu xong",
        ),
        features_en=(
            "Includes the complete 2026 Year-End & Tet 2027 Bundle (249,000 VND value)",
            "Pre-configured with your logo, shop/freelance details, VietQR & real SKU sheet",
            "Flexible milestone: 50% deposit (295,000 VND) upfront, 50% on delivery sign-off",
        ),
    ),
    OfferSpec(
        slug="setup-automation-24h",
        tier="service",
        name_vi="Gói Setup Full Automation 24h (Pro)",
        name_en="24h Full Automation Setup (Pro)",
        tagline_vi=(
            "Toàn bộ gói Standard + triển khai Landing Page VietQR GitHub Pages riêng, "
            "Google Apps Script PDF→Drive→Gmail & kết nối webhook đối soát SePay/Gmail."
        ),
        tagline_en=(
            "Everything in Standard + custom GitHub Pages VietQR storefront, Google Apps "
            "Script PDF-Drive-Gmail pipeline & automated SePay/Gmail order verification."
        ),
        badge_vi="DỊCH VỤ CAO CẤP · CỌC 50%",
        badge_en="FULL AUTOMATION · 50% DEPOSIT",
        price_vnd=890000,
        deposit_vnd=445000,
        global_usd=79,
        memo="AIS SETUP890",
        deliverable_vi="Bàn giao toàn bộ mã nguồn, Sheets, Apps Script & hướng dẫn vận hành",
        deliverable_en="Full handover of static site, Sheets, Apps Script & runbook",
        features_vi=(
            "Bao gồm trọn gói Setup Standard 590k + Landing Page bán hàng VietQR riêng cho bạn",
            "Cấu hình tự động Google Apps Script xuất PDF → lưu Drive → gửi email khách hàng",
            "Cọc trước 50% (445.000đ), hỗ trợ kỹ thuật trực tiếp 14 ngày qua Zalo/Email",
        ),
        features_en=(
            "Includes everything in 590k Standard + your own custom VietQR GitHub Pages site",
            "Live Google Apps Script automation: PDF generation -> Drive archive -> Gmail delivery",
            "50% deposit (445,000 VND) upfront + 14-day direct Zalo/Email technical support",
        ),
    ),
)

CANONICAL_TOOLS: tuple[ToolSpec, ...] = (
    ToolSpec(
        slug="shopee-hkd-2026",
        filename="tools/shopee-hkd-2026.html",
        title_vi="Tính Lãi Shopee/TikTok 2026, Thuế HKD 1 Tỷ & TNCN 5 Bậc",
        title_en="2026 Shopee/TikTok Margin, 1B HKD Tax & 5-Bracket PIT Calculator",
        summary_vi=(
            "Tính lãi ròng kỳ vọng sau phí sàn 18–29%, hoàn hàng/hư hỏng, giải ngược giá bán, "
            "kiểm tra ngưỡng 1 tỷ HKD (sổ S1a/S2a, hoàn 1.5%, giảm 30% TNCN) và TNCN 5 bậc mới."
        ),
        summary_en=(
            "Calculate expected net profit after 18%–29% platform fees & returns, reverse-solve "
            "selling price, check the 1B VND HKD threshold (S1a/S2a, 1.5% refund, 30% PIT cut) "
            "and 2026 5-bracket PIT."
        ),
        bullets_vi=(
            "5 cấu hình phí Shopee/TikTok 2026 thực tế + Break-even ROAS & định giá ngược",
            "Kiểm tra ngưỡng 1 tỷ (NĐ 68/141/2026), sổ S1a/S2a (TT 152/2025) & hoàn thuế 1.5%",
            "Biểu thuế TNCN 5 bậc Luật 109/2025/QH15 (15,5 triệu bản thân · 6,2 triệu người phụ thuộc)",
        ),
        bullets_en=(
            "5 realistic 2026 Shopee/TikTok presets + Break-even ROAS & reverse price solver",
            "1B VND threshold check (ND 68/141/2026), S1a/S2a books (TT 152/2025) & 1.5% refund",
            "2026 5-bracket PIT schedule (15.5M self · 6.2M/dependent deductions)",
        ),
        cta_vi="Mở công cụ Shopee & Thuế 2026",
        cta_en="Open 2026 Margin & Tax Tool",
        upgrade_anchor="#offer-combo-tong-ket-2026",
    ),
    ToolSpec(
        slug="billcraft-lite",
        filename="tools/billcraft-lite.html",
        title_vi="BillCraft Lite — Tạo Hóa Đơn A4 & VietQR Trực Tiếp",
        title_en="BillCraft Lite — Live A4 Invoice & VietQR Builder",
        summary_vi=(
            "Soạn Hóa đơn, Báo giá, Biên nhận song ngữ VI/EN với nhiều dòng sản phẩm, "
            "chiết khấu, VAT, mã VietQR đúng tỉ lệ 540×640 và in/lưu PDF khổ A4 sắc nét."
        ),
        summary_en=(
            "Build bilingual VI/EN Invoices, Quotations & Receipts with dynamic line items, "
            "discount, VAT, crisp un-squished 540x640 VietQR preview & clean A4 PDF print CSS."
        ),
        bullets_vi=(
            "Thêm/xóa dòng hàng không giới hạn, tự tính chiết khấu % & thuế VAT theo thời gian thực",
            "Hỗ trợ 11 ngân hàng VN, tự nhập STK/nội dung CK riêng · không ép tên tài khoản mặc định",
            "Định dạng in A4 chuẩn @page + print-color-adjust, xuất PDF đẹp trên máy tính & điện thoại",
        ),
        bullets_en=(
            "Unlimited dynamic line items with live discount % and VAT calculation",
            "11 major VN banks with your own custom account & memo (no hardcoded recipient name)",
            "Production A4 @page print/PDF layout with exact color preservation",
        ),
        cta_vi="Mở BillCraft Lite miễn phí",
        cta_en="Open Free BillCraft Lite",
        upgrade_anchor="#offer-billcraft-pro",
    ),
    ToolSpec(
        slug="scope-estimator",
        filename="tools/scope-estimator.html",
        title_vi="Dự Toán Scope, Chia Cọc & Phí Phát Sinh Freelance",
        title_en="Freelance Scope, Milestone Deposit & Change-Request Estimator",
        summary_vi=(
            "Chia mốc thanh toán tự kiểm tra tổng 100%, ước tính phí làm gấp (Rush Fee), "
            "phí hủy ngang (Kill Fee) và phụ phí chỉnh sửa ngoài phạm vi để gửi khách chốt ngay."
        ),
        summary_en=(
            "Configure milestone splits with 100% validation & auto-balance, calculate rush fees, "
            "kill fees, and out-of-scope change-request costs, and copy a bilingual agreement summary."
        ),
        bullets_vi=(
            "Chia mốc 50/50, 40/30/30, 30/40/30 hoặc tùy biến 2–4 đợt có nút tự cân bằng 100%",
            "Tính minh bạch phí chỉnh sửa thêm lượt, giờ phát sinh ngoài scope, Rush Fee & Kill Fee",
            "Sao chép nhanh bản tóm tắt VI / EN / Song ngữ (chạy tốt cả file://) hoặc in PDF A4",
        ),
        bullets_en=(
            "50/50, 40/30/30, 30/40/30 presets or custom 2–4 milestones with 1-click 100% auto-balance",
            "Transparent extra-revision fees, out-of-scope hourly add-ons, rush & kill fee estimates",
            "1-click copyable VI / EN / Bilingual summary (file:// safe) & A4 PDF print",
        ),
        cta_vi="Mở Dự Toán Scope miễn phí",
        cta_en="Open Free Scope Estimator",
        upgrade_anchor="#offer-freelance-scope-shield-kit",
    ),
)


@dataclass(frozen=True)
class GuideSpec:
    slug: str
    filename: str
    badge_vi: str
    badge_en: str
    title_vi: str
    title_en: str
    summary_vi: str
    summary_en: str
    bullets_vi: tuple[str, ...]
    bullets_en: tuple[str, ...]
    cta_vi: str
    cta_en: str

    @property
    def rel_path(self) -> str:
        return f"guides/{self.filename}"


CANONICAL_GUIDES: tuple[GuideSpec, ...] = (
    GuideSpec(
        slug="hkd-2026-s1a-s2a",
        filename="huong-dan-thue-ho-kinh-doanh-2026-s1a-s2a.html",
        badge_vi="THUẾ HKD 2026 · NĐ 68/141",
        badge_en="VN HKD TAX 2026 · DECREE 68/141",
        title_vi="Hướng Dẫn Thuế Hộ Kinh Doanh 2026: Ngưỡng 1 Tỷ, Sổ S1a/S2a & Hoàn 1,5%",
        title_en="Vietnam 2026 Household Business (HKD) Tax Guide: 1B Threshold, S1a/S2a & 1.5% Refund",
        summary_vi=(
            "Lộ trình chuyển đổi sau khi bỏ thuế khoán: phân loại ngưỡng 1 tỷ đồng (NĐ 68/141/2026), "
            "chọn đúng sổ S1a/S2a-HKD (TT 152/2025), hoàn thuế sàn 1,5% và giảm 30% TNCN trước hạn 31/01/2027."
        ),
        summary_en=(
            "Step-by-step Vietnamese guide after lump-sum tax abolition: 1B VND exemption threshold "
            "(Decree 68/141/2026), S1a/S2a-HKD books (Circular 152/2025), 1.5% platform-tax refund "
            "& 30% PIT cut before Jan 31, 2027."
        ),
        bullets_vi=(
            "Phân biệt rõ ngưỡng miễn thuế ≤1 tỷ, mức 1–3 tỷ (S2a-HKD) và >3 tỷ (S2b–S2e-HKD)",
            "Ví dụ tính hoàn thuế sàn 1,5% (NĐ 117/2025), giảm 30% TNCN (NQ 43/2026) & TNCN 5 bậc mới",
            "Kèm 6 câu hỏi FAQ chuẩn hóa và liên kết mở ngay công cụ tính thuế HKD miễn phí",
        ),
        bullets_en=(
            "Clear breakdown of <=1B VND exempt, 1B–3B (S2a-HKD), and >3B (S2b–S2e-HKD) tiers",
            "Worked examples for 1.5% platform-tax refund, 30% PIT reduction & 5-bracket PIT",
            "Includes 6 structured FAQs and direct launch links to the free HKD tax calculator (VN article)",
        ),
        cta_vi="Đọc hướng dẫn Thuế HKD 2026",
        cta_en="Read 2026 HKD Tax Guide (VI)",
    ),
    GuideSpec(
        slug="shopee-tiktok-2026",
        filename="huong-dan-tinh-phi-san-shopee-tiktok-2026.html",
        badge_vi="PHÍ SÀN TMĐT 2026 · TẾT 2027",
        badge_en="E-COMMERCE FEES 2026 · TET 2027",
        title_vi="Hướng Dẫn Tính Phí Sàn Shopee & TikTok Shop 2026 (18%–28%+) & Lãi Ròng",
        title_en="2026 Shopee & TikTok Shop Real Fee Guide (18%–28%+) & True Net Margin",
        summary_vi=(
            "Bóc tách cấu trúc phí sàn 2026 thực tế (hoa hồng, thanh toán, Voucher Xtra, affiliate, thuế 1,5%), "
            "công thức lỗ chìm hoàn hàng, Break-even ROAS và kế hoạch vốn Tết Đinh Mùi 06/02/2027."
        ),
        summary_en=(
            "Complete Vietnamese breakdown of 2026 platform fees (18%–28%+), return-rate & reverse-shipping "
            "sunk losses, Break-even ROAS, reverse price solving & Tet 2027 inventory planning."
        ),
        bullets_vi=(
            "Công thức lãi ròng kỳ vọng có tính tỉ lệ hoàn, phí ship hoàn và tỉ lệ hàng hư hỏng",
            "Cách giải ngược giá bán mục tiêu khi phí sàn tăng lên 22%–29% dịp cao điểm Tết",
            "Mở ngay bộ tính Shopee/TikTok 2026 miễn phí trực tiếp từ bài hướng dẫn",
        ),
        bullets_en=(
            "Expected net profit model including return rate, reverse shipping & damaged-return loss",
            "Reverse pricing method to protect margin when platform fees hit 22%–29% during Tet peak",
            "Direct CTA into the free interactive Shopee/TikTok 2026 calculator (VN article)",
        ),
        cta_vi="Đọc hướng dẫn Phí Sàn 2026",
        cta_en="Read 2026 Platform Fees Guide (VI)",
    ),
    GuideSpec(
        slug="freelance-vietqr",
        filename="huong-dan-bao-gia-hop-dong-freelance-vietqr.html",
        badge_vi="FREELANCE SOW · VIETQR A4",
        badge_en="FREELANCE SOW · VIETQR A4",
        title_vi="Hướng Dẫn Báo Giá, Hợp Đồng Freelance Song Ngữ & Hóa Đơn VietQR A4",
        title_en="Bilingual Freelance Pricing, SOW Contracts & A4 VietQR Invoicing Guide",
        summary_vi=(
            "Quy trình chốt dự án không bị sửa vô hạn: cấu trúc mốc cọc 40/40/20, phụ lục Change Request, "
            "điều khoản mẫu bảo vệ IP/Kill Fee, lưu ý khấu trừ TNCN 10% và xuất hóa đơn VietQR chuẩn in A4."
        ),
        summary_en=(
            "Practical Vietnamese playbook to eliminate scope creep: 40/40/20 milestone splits, Change Request "
            "addenda, IP/kill-fee clauses, 10% withholding tax note & crisp A4 VietQR invoices."
        ),
        bullets_vi=(
            "Khung chia đợt cọc chuẩn, cách báo giá phát sinh ngoài scope và điều khoản bàn giao IP",
            "Hướng dẫn tạo hóa đơn VietQR chuẩn tỉ lệ 540×640 không bị méo khi in PDF A4",
            "Kết nối trực tiếp BillCraft Lite và Scope Estimator miễn phí ngay trong bài",
        ),
        bullets_en=(
            "Proven milestone deposit structure, out-of-scope Change Request fees & IP handover rules",
            "How to generate crisp un-squished 540x640 VietQR A4 PDF invoices with zero login",
            "Direct launch links into free BillCraft Lite & Scope Estimator tools (VN article)",
        ),
        cta_vi="Đọc hướng dẫn Freelance & VietQR",
        cta_en="Read Freelance & VietQR Guide (VI)",
    ),
)

# =============================================================================
# Section 2: Self-Contained .env Parser, Env Layering, Sanitization & Helpers
# =============================================================================

_ENV_LINE_RE = re.compile(r"^(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$")
_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
_BAD_URL_CHARS_RE = re.compile(r'[\s<>"\'`\\\x00-\x1f\x7f]')


def _parse_dotenv_value(raw: str) -> str:
    val = raw.strip()
    if not val:
        return ""
    if val[0] == '"':
        out: list[str] = []
        i = 1
        n = len(val)
        while i < n:
            ch = val[i]
            if ch == "\\" and i + 1 < n:
                nxt = val[i + 1]
                escapes = {"n": "\n", "r": "\r", "t": "\t", '"': '"', "\\": "\\"}
                out.append(escapes.get(nxt, nxt))
                i += 2
                continue
            if ch == '"':
                break
            out.append(ch)
            i += 1
        return "".join(out)
    if val[0] == "'":
        end_idx = val.find("'", 1)
        if end_idx == -1:
            return val[1:]
        return val[1:end_idx]
    if val.startswith("#"):
        return ""
    # Unquoted: strip inline `# comment` only when preceded by whitespace.
    parts = re.split(r"\s+#", val, maxsplit=1)
    return parts[0].strip()


def parse_dotenv(dotenv_path: Path | str) -> dict[str, str]:
    """Parse a .env file cleanly without mutating ``os.environ``."""
    path = Path(dotenv_path)
    if not path.is_file():
        return {}
    result: dict[str, str] = {}
    try:
        text = path.read_text(encoding="utf-8-sig", errors="replace")
    except (OSError, UnicodeDecodeError):
        return {}
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        match = _ENV_LINE_RE.match(stripped)
        if not match:
            continue
        key, raw_val = match.group(1), match.group(2)
        result[key] = _parse_dotenv_value(raw_val)
    return result


def _sanitize_http_url(raw: str) -> str:
    candidate = raw.strip()
    if not candidate or candidate.startswith("#"):
        return ""
    upper = candidate.upper()
    if upper in {"TODO", "TBD", "COMING SOON", "NONE", "NULL"}:
        return ""
    if _BAD_URL_CHARS_RE.search(candidate):
        return ""
    try:
        parsed = urllib.parse.urlsplit(candidate)
    except ValueError:
        return ""
    if parsed.scheme.lower() not in ("http", "https"):
        return ""
    if not parsed.netloc or "@" in parsed.netloc:
        return ""
    try:
        port = parsed.port
    except ValueError:
        return ""
    if port is not None and port == 0:
        return ""
    host = parsed.hostname
    if not host or host.startswith(".") or host.endswith(".") or ".." in host:
        return ""
    if _BAD_URL_CHARS_RE.search(host):
        return ""
    return candidate


def _sanitize_base_url(raw: str, default: str = DEFAULT_SITE_BASE_URL) -> str:
    """Sanitize SITE_BASE_URL, rejecting query strings, fragments, and malformed hosts."""
    sanitized = _sanitize_http_url(raw)
    if not sanitized:
        return default.rstrip("/") + "/"
    parsed = urllib.parse.urlsplit(sanitized)
    if parsed.query or parsed.fragment or "?" in sanitized or "#" in sanitized:
        return default.rstrip("/") + "/"
    return sanitized.rstrip("/") + "/"


def _sanitize_token(raw: str, default: str, pattern: str, *, upper: bool = False) -> str:
    cleaned = re.sub(r"\s+", "", raw.strip())
    if upper:
        cleaned = cleaned.upper()
    if cleaned and re.fullmatch(pattern, cleaned):
        return cleaned
    return default


def _sanitize_email(raw: str, default: str) -> str:
    candidate = raw.strip()
    if not candidate or _BAD_URL_CHARS_RE.search(candidate):
        return default
    if _EMAIL_RE.fullmatch(candidate):
        return candidate
    return default


def _parse_fx_rate(raw: str, default: float = DEFAULT_VND_PER_USD) -> float:
    cleaned = raw.strip().replace(",", "")
    if not cleaned:
        return default
    try:
        val = float(cleaned)
    except ValueError:
        return default
    if not math.isfinite(val) or val < MIN_VND_PER_USD or val > MAX_VND_PER_USD:
        return default
    return val


def _safe_json_for_script(payload: Any) -> str:
    """Serialize RFC 8259 JSON safe for embedding inside HTML ``<script>`` tags."""
    raw = json.dumps(payload, ensure_ascii=False, indent=2)
    return (
        raw.replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def _resolve_layered(
    layers: tuple[Mapping[str, str], ...],
    keys: tuple[str, ...],
    default: str,
    *,
    allow_blank_override: bool = False,
) -> str:
    for layer in layers:
        saw_key = False
        for key in keys:
            if key in layer:
                saw_key = True
                val = str(layer[key]).strip()
                if val:
                    return val
        if saw_key and allow_blank_override:
            return ""
    return default


def load_config(
    env: dict[str, str] | None = None,
    dotenv_path: Path | None = None,
    environ: Mapping[str, str] | None = None,
) -> StorefrontConfig:
    """Resolve StorefrontConfig with strict hermetic semantics.

    - When ``env is None`` (default CLI / production): ``environ`` (or ``os.environ``)
      overrides ``dotenv_path`` (or ``<repo_root>/.env``), falling back to defaults.
    - When ``env is not None`` and neither ``dotenv_path`` nor ``environ`` is passed:
      hermetic mode — uses strictly ``env`` > defaults so unit tests never leak local
      machine ``.env`` or ``os.environ``.
    - When ``env is not None`` alongside explicit ``dotenv_path``/``environ``:
      layers ``env`` > ``environ`` > ``dotenv_path`` > defaults.
    """
    layers_list: list[Mapping[str, str]] = []
    if env is None:
        layers_list.append(dict(os.environ) if environ is None else dict(environ))
        layers_list.append(parse_dotenv(dotenv_path if dotenv_path is not None else ROOT / ".env"))
    else:
        layers_list.append(dict(env))
        if environ is not None:
            layers_list.append(dict(environ))
        if dotenv_path is not None:
            layers_list.append(parse_dotenv(dotenv_path))
    layers = tuple(layers_list)

    bank_id = _sanitize_token(
        _resolve_layered(layers, ("VIETQR_BANK_ID",), DEFAULT_BANK_ID),
        DEFAULT_BANK_ID,
        r"[A-Za-z0-9_-]{2,20}",
        upper=True,
    )
    account_no = _sanitize_token(
        _resolve_layered(layers, ("VIETQR_ACCOUNT_NO",), DEFAULT_ACCOUNT_NO),
        DEFAULT_ACCOUNT_NO,
        r"[A-Za-z0-9_-]{4,32}",
    )
    raw_account_name = _resolve_layered(
        layers,
        ("VIETQR_ACCOUNT_NAME",),
        DEFAULT_ACCOUNT_NAME,
        allow_blank_override=True,
    )
    account_name = re.sub(r"[\r\n\t]+", " ", raw_account_name).strip()

    owner_zalo = _sanitize_token(
        _resolve_layered(layers, ("OWNER_ZALO",), DEFAULT_OWNER_ZALO),
        DEFAULT_OWNER_ZALO,
        r"[A-Za-z0-9._-]{3,40}",
    )
    owner_email = _sanitize_email(
        _resolve_layered(layers, ("OWNER_EMAIL",), DEFAULT_OWNER_EMAIL),
        DEFAULT_OWNER_EMAIL,
    )
    raw_owner_contact = _resolve_layered(
        layers,
        ("OWNER_CONTACT",),
        "",
        allow_blank_override=True,
    )
    owner_contact = re.sub(r"[\r\n]+", " ", raw_owner_contact).strip()

    payhip_url = _sanitize_http_url(
        _resolve_layered(
            layers,
            ("PAYHIP_STORE_URL", "PAYHIP_URL"),
            "",
            allow_blank_override=True,
        )
    )
    kofi_url = _sanitize_http_url(
        _resolve_layered(
            layers,
            ("KOFI_PAGE_URL", "KOFI_URL", "KOFI_PRODUCT_URL"),
            "",
            allow_blank_override=True,
        )
    )
    raw_site_url = _resolve_layered(layers, ("SITE_BASE_URL",), DEFAULT_SITE_BASE_URL)
    site_base_url = _sanitize_base_url(raw_site_url, DEFAULT_SITE_BASE_URL)

    vnd_per_usd = _parse_fx_rate(
        _resolve_layered(layers, ("AIS_VND_PER_USD",), str(int(DEFAULT_VND_PER_USD))),
        DEFAULT_VND_PER_USD,
    )

    return StorefrontConfig(
        bank_id=bank_id,
        account_no=account_no,
        account_name=account_name,
        owner_zalo=owner_zalo,
        owner_email=owner_email,
        owner_contact=owner_contact,
        payhip_url=payhip_url,
        kofi_url=kofi_url,
        site_base_url=site_base_url,
        vnd_per_usd=vnd_per_usd,
    )


def format_vnd(amount: int) -> str:
    return f"{int(amount):,}".replace(",", ".")


def approx_usd_str(vnd: int, fx_rate: float) -> str:
    """Compute rounded approx USD string matching PROJECT.md §1 (~$3.80 / ~$9.60 / ~$22.80 / ~$34.40)."""
    rate = float(fx_rate)
    if not math.isfinite(rate) or rate < MIN_VND_PER_USD or rate > MAX_VND_PER_USD:
        rate = DEFAULT_VND_PER_USD
    usd = float(vnd) / rate
    if not math.isfinite(usd):
        usd = float(vnd) / DEFAULT_VND_PER_USD
    return f"{round(usd, 1):.2f}"


def build_vietqr_url(cfg: StorefrontConfig, amount_vnd: int, memo: str) -> str:
    bank = urllib.parse.quote(cfg.bank_id, safe="")
    acct = urllib.parse.quote(cfg.account_no, safe="")
    parts = [
        f"amount={max(0, int(amount_vnd))}",
        f"addInfo={urllib.parse.quote(memo, safe='')}",
    ]
    if cfg.account_name:
        parts.append(f"accountName={urllib.parse.quote(cfg.account_name, safe='')}")
    return f"https://img.vietqr.io/image/{bank}-{acct}-compact2.png?{'&'.join(parts)}"


def build_mailto_url(email: str, subject: str, body: str) -> str:
    q_subject = urllib.parse.quote(subject, safe="")
    q_body = urllib.parse.quote(body, safe="")
    return f"mailto:{email}?subject={q_subject}&body={q_body}"


# =============================================================================
# Section 3: Pure-Python 1200x630 PNG Social Preview Card Generator (zlib+struct)
# =============================================================================

_FONT_5X7: dict[str, tuple[int, ...]] = {
    " ": (0, 0, 0, 0, 0, 0, 0),
    "A": (0b01110, 0b10001, 0b10001, 0b11111, 0b10001, 0b10001, 0b10001),
    "B": (0b11110, 0b10001, 0b10001, 0b11110, 0b10001, 0b10001, 0b11110),
    "C": (0b01111, 0b10000, 0b10000, 0b10000, 0b10000, 0b10000, 0b01111),
    "D": (0b11110, 0b10001, 0b10001, 0b10001, 0b10001, 0b10001, 0b11110),
    "E": (0b11111, 0b10000, 0b10000, 0b11110, 0b10000, 0b10000, 0b11111),
    "F": (0b11111, 0b10000, 0b10000, 0b11110, 0b10000, 0b10000, 0b10000),
    "G": (0b01111, 0b10000, 0b10000, 0b10111, 0b10001, 0b10001, 0b01110),
    "H": (0b10001, 0b10001, 0b10001, 0b11111, 0b10001, 0b10001, 0b10001),
    "I": (0b01110, 0b00100, 0b00100, 0b00100, 0b00100, 0b00100, 0b01110),
    "J": (0b00111, 0b00010, 0b00010, 0b00010, 0b10010, 0b10010, 0b01100),
    "K": (0b10001, 0b10010, 0b10100, 0b11000, 0b10100, 0b10010, 0b10001),
    "L": (0b10000, 0b10000, 0b10000, 0b10000, 0b10000, 0b10000, 0b11111),
    "M": (0b10001, 0b11011, 0b10101, 0b10101, 0b10001, 0b10001, 0b10001),
    "N": (0b10001, 0b11001, 0b10101, 0b10011, 0b10001, 0b10001, 0b10001),
    "O": (0b01110, 0b10001, 0b10001, 0b10001, 0b10001, 0b10001, 0b01110),
    "P": (0b11110, 0b10001, 0b10001, 0b11110, 0b10000, 0b10000, 0b10000),
    "Q": (0b01110, 0b10001, 0b10001, 0b10001, 0b10101, 0b10010, 0b01101),
    "R": (0b11110, 0b10001, 0b10001, 0b11110, 0b10100, 0b10010, 0b10001),
    "S": (0b01111, 0b10000, 0b10000, 0b01110, 0b00001, 0b00001, 0b11110),
    "T": (0b11111, 0b00100, 0b00100, 0b00100, 0b00100, 0b00100, 0b00100),
    "U": (0b10001, 0b10001, 0b10001, 0b10001, 0b10001, 0b10001, 0b01110),
    "V": (0b10001, 0b10001, 0b10001, 0b10001, 0b10001, 0b01010, 0b00100),
    "W": (0b10001, 0b10001, 0b10001, 0b10101, 0b10101, 0b11011, 0b10001),
    "X": (0b10001, 0b10001, 0b01010, 0b00100, 0b01010, 0b10001, 0b10001),
    "Y": (0b10001, 0b10001, 0b01010, 0b00100, 0b00100, 0b00100, 0b00100),
    "Z": (0b11111, 0b00001, 0b00010, 0b00100, 0b01000, 0b10000, 0b11111),
    "0": (0b01110, 0b10001, 0b10011, 0b10101, 0b11001, 0b10001, 0b01110),
    "1": (0b00100, 0b01100, 0b00100, 0b00100, 0b00100, 0b00100, 0b01110),
    "2": (0b01110, 0b10001, 0b00001, 0b00110, 0b01000, 0b10000, 0b11111),
    "3": (0b11110, 0b00001, 0b00001, 0b01110, 0b00001, 0b00001, 0b11110),
    "4": (0b00010, 0b00110, 0b01010, 0b10010, 0b11111, 0b00010, 0b00010),
    "5": (0b11111, 0b10000, 0b11110, 0b00001, 0b00001, 0b10001, 0b01110),
    "6": (0b01110, 0b10000, 0b11110, 0b10001, 0b10001, 0b10001, 0b01110),
    "7": (0b11111, 0b00001, 0b00010, 0b00100, 0b01000, 0b01000, 0b01000),
    "8": (0b01110, 0b10001, 0b10001, 0b01110, 0b10001, 0b10001, 0b01110),
    "9": (0b01110, 0b10001, 0b10001, 0b01111, 0b00001, 0b00001, 0b01110),
    ".": (0b00000, 0b00000, 0b00000, 0b00000, 0b00000, 0b01100, 0b01100),
    ",": (0b00000, 0b00000, 0b00000, 0b00000, 0b00110, 0b00100, 0b01000),
    ":": (0b00000, 0b01100, 0b01100, 0b00000, 0b01100, 0b01100, 0b00000),
    "-": (0b00000, 0b00000, 0b00000, 0b11111, 0b00000, 0b00000, 0b00000),
    "+": (0b00000, 0b00100, 0b00100, 0b11111, 0b00100, 0b00100, 0b00000),
    "/": (0b00001, 0b00010, 0b00100, 0b00100, 0b01000, 0b10000, 0b00000),
    "|": (0b00100, 0b00100, 0b00100, 0b00100, 0b00100, 0b00100, 0b00100),
    "&": (0b01100, 0b10010, 0b10100, 0b01000, 0b10101, 0b10010, 0b01101),
    "%": (0b11001, 0b11010, 0b00100, 0b00100, 0b01011, 0b10011, 0b00000),
    "$": (0b00100, 0b01111, 0b10100, 0b01110, 0b00101, 0b11110, 0b00100),
    "<": (0b00010, 0b00100, 0b01000, 0b10000, 0b01000, 0b00100, 0b00010),
    ">": (0b01000, 0b00100, 0b00010, 0b00001, 0b00010, 0b00100, 0b01000),
    "=": (0b00000, 0b00000, 0b11111, 0b00000, 0b11111, 0b00000, 0b00000),
    "(": (0b00010, 0b00100, 0b01000, 0b01000, 0b01000, 0b00100, 0b00010),
    ")": (0b01000, 0b00100, 0b00010, 0b00010, 0b00010, 0b00100, 0b01000),
    "!": (0b00100, 0b00100, 0b00100, 0b00100, 0b00100, 0b00000, 0b00100),
    "_": (0b00000, 0b00000, 0b00000, 0b00000, 0b00000, 0b00000, 0b11111),
    "·": (0b00000, 0b00000, 0b00100, 0b01110, 0b00100, 0b00000, 0b00000),
}


def _fold_ascii_upper(text: str) -> str:
    replaced = text.replace("Đ", "D").replace("đ", "D").replace("•", "·")
    normalized = unicodedata.normalize("NFKD", replaced)
    out_chars: list[str] = []
    for ch in normalized:
        if unicodedata.category(ch) == "Mn":
            continue
        up = ch.upper()
        out_chars.append(up if up in _FONT_5X7 else " ")
    return "".join(out_chars)


class _RgbCanvas:
    """Fast pure-Python bytearray RGB canvas optimized for 1200x630 cards."""

    def __init__(self, width: int, height: int) -> None:
        self.w = width
        self.h = height
        self.stride = width * 3
        self.buf = bytearray(width * height * 3)

    def fill_vgrad(self, c_top: tuple[int, int, int], c_bot: tuple[int, int, int]) -> None:
        w, h = self.w, self.h
        buf = self.buf
        r0, g0, b0 = c_top
        r1, g1, b1 = c_bot
        denom = max(1, h - 1)
        for y in range(h):
            t = y / denom
            r = int(r0 + (r1 - r0) * t)
            g = int(g0 + (g1 - g0) * t)
            b = int(b0 + (b1 - b0) * t)
            row = bytes((r, g, b)) * w
            off = y * self.stride
            buf[off : off + self.stride] = row

    def fill_rect(self, x: int, y: int, w: int, h: int, color: tuple[int, int, int]) -> None:
        x0 = max(0, x)
        y0 = max(0, y)
        x1 = min(self.w, x + w)
        y1 = min(self.h, y + h)
        if x0 >= x1 or y0 >= y1:
            return
        span_w = x1 - x0
        row = bytes(color) * span_w
        row_bytes = span_w * 3
        buf = self.buf
        stride = self.stride
        x0_3 = x0 * 3
        for yy in range(y0, y1):
            off = yy * stride + x0_3
            buf[off : off + row_bytes] = row

    def fill_hgrad_rect(
        self,
        x: int,
        y: int,
        w: int,
        h: int,
        stops: tuple[tuple[int, int, int], ...],
    ) -> None:
        x0 = max(0, x)
        y0 = max(0, y)
        x1 = min(self.w, x + w)
        y1 = min(self.h, y + h)
        if x0 >= x1 or y0 >= y1 or len(stops) < 2:
            return
        span_w = x1 - x0
        row = bytearray(span_w * 3)
        segs = len(stops) - 1
        denom = max(1, w - 1)
        for dx in range(span_w):
            t = ((x0 + dx) - x) / denom
            scaled = min(segs - 1e-9, max(0.0, t * segs))
            idx = int(scaled)
            frac = scaled - idx
            c0 = stops[idx]
            c1 = stops[idx + 1]
            p = dx * 3
            row[p] = int(c0[0] + (c1[0] - c0[0]) * frac)
            row[p + 1] = int(c0[1] + (c1[1] - c0[1]) * frac)
            row[p + 2] = int(c0[2] + (c1[2] - c0[2]) * frac)
        row_bytes = bytes(row)
        buf = self.buf
        stride = self.stride
        x0_3 = x0 * 3
        n = len(row_bytes)
        for yy in range(y0, y1):
            off = yy * stride + x0_3
            buf[off : off + n] = row_bytes

    def fill_rounded_rect(
        self,
        x: int,
        y: int,
        w: int,
        h: int,
        r: int,
        fill: tuple[int, int, int],
        border: tuple[int, int, int] | None = None,
        border_w: int = 2,
    ) -> None:
        rad = max(0, min(r, w // 2, h // 2))
        if border is not None and border_w > 0:
            self._fill_rounded_raw(x, y, w, h, rad, border)
            inner_r = max(0, rad - border_w)
            self._fill_rounded_raw(
                x + border_w,
                y + border_w,
                w - 2 * border_w,
                h - 2 * border_w,
                inner_r,
                fill,
            )
        else:
            self._fill_rounded_raw(x, y, w, h, rad, fill)

    def _fill_rounded_raw(
        self, x: int, y: int, w: int, h: int, r: int, color: tuple[int, int, int]
    ) -> None:
        if w <= 0 or h <= 0:
            return
        if r <= 0:
            self.fill_rect(x, y, w, h, color)
            return
        # Middle straight band
        self.fill_rect(x, y + r, w, h - 2 * r, color)
        # Top and bottom curved rows
        rr = r * r
        for dy in range(r):
            cy = r - dy - 0.5
            dx = int(r - math.sqrt(max(0.0, rr - cy * cy)))
            span_w = w - 2 * dx
            if span_w > 0:
                self.fill_rect(x + dx, y + dy, span_w, 1, color)
                self.fill_rect(x + dx, y + h - 1 - dy, span_w, 1, color)

    def fill_circle(self, cx: int, cy: int, r: int, color: tuple[int, int, int]) -> None:
        rr = r * r
        for dy in range(-r, r + 1):
            span = int(math.sqrt(max(0, rr - dy * dy)))
            self.fill_rect(cx - span, cy + dy, span * 2 + 1, 1, color)

    def add_radial_glow_4x4(
        self,
        cx: int,
        cy: int,
        radius: int,
        color: tuple[int, int, int],
        alpha: float,
    ) -> None:
        """4x4 block-accelerated additive/alpha radial glow (~25ms per glow)."""
        cr, cg, cb = color
        x0 = max(0, (cx - radius) // 4 * 4)
        y0 = max(0, (cy - radius) // 4 * 4)
        x1 = min(self.w, cx + radius)
        y1 = min(self.h, cy + radius)
        r2 = float(radius * radius)
        buf = self.buf
        stride = self.stride
        w = self.w
        h = self.h
        for by in range(y0, y1, 4):
            dy = (by + 2) - cy
            dy2 = dy * dy
            bh = min(4, h - by)
            for bx in range(x0, x1, 4):
                dx = (bx + 2) - cx
                dist2 = dx * dx + dy2
                if dist2 >= r2:
                    continue
                falloff = 1.0 - math.sqrt(dist2) / radius
                a = alpha * falloff * falloff
                if a <= 0.004:
                    continue
                inv = 1.0 - a
                bw = min(4, w - bx)
                sample_p = by * stride + bx * 3
                nr = min(255, int(buf[sample_p] * inv + cr * a))
                ng = min(255, int(buf[sample_p + 1] * inv + cg * a))
                nb = min(255, int(buf[sample_p + 2] * inv + cb * a))
                block_row = bytes((nr, ng, nb)) * bw
                row_len = bw * 3
                bx3 = bx * 3
                for yy in range(by, by + bh):
                    off = yy * stride + bx3
                    buf[off : off + row_len] = block_row

    def draw_dot_grid(
        self, step: int, color: tuple[int, int, int], dot_size: int = 2
    ) -> None:
        for y in range(step // 2, self.h, step):
            for x in range(step // 2, self.w, step):
                self.fill_rect(x, y, dot_size, dot_size, color)

    @staticmethod
    def measure_text(text: str, scale: int, letter_gap: int = 1) -> int:
        clean = _fold_ascii_upper(text)
        if not clean:
            return 0
        return len(clean) * (5 + letter_gap) * scale - letter_gap * scale

    def draw_text(
        self,
        x: int,
        y: int,
        text: str,
        scale: int,
        color: tuple[int, int, int],
        *,
        shadow: tuple[int, int, int] | None = None,
        letter_gap: int = 1,
    ) -> int:
        clean = _fold_ascii_upper(text)
        step_x = (5 + letter_gap) * scale
        if shadow is not None:
            sx = x + max(1, scale // 2)
            sy = y + max(1, scale // 2)
            cur = sx
            for ch in clean:
                glyph = _FONT_5X7.get(ch, _FONT_5X7[" "])
                for row_idx, bits in enumerate(glyph):
                    if not bits:
                        continue
                    py = sy + row_idx * scale
                    for col_idx in range(5):
                        if bits & (1 << (4 - col_idx)):
                            self.fill_rect(cur + col_idx * scale, py, scale, scale, shadow)
                cur += step_x
        cur = x
        for ch in clean:
            glyph = _FONT_5X7.get(ch, _FONT_5X7[" "])
            for row_idx, bits in enumerate(glyph):
                if not bits:
                    continue
                py = y + row_idx * scale
                for col_idx in range(5):
                    if bits & (1 << (4 - col_idx)):
                        self.fill_rect(cur + col_idx * scale, py, scale, scale, color)
            cur += step_x
        return cur - x


def _png_chunk(chunk_type: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(chunk_type)
    crc = zlib.crc32(data, crc) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + chunk_type + data + struct.pack(">I", crc)


def _encode_png_rgb(width: int, height: int, rgb: bytes | bytearray) -> bytes:
    stride = width * 3
    raw = bytearray((stride + 1) * height)
    for y in range(height):
        src = y * stride
        dst = y * (stride + 1)
        raw[dst] = 0  # Filter type 0 (None)
        raw[dst + 1 : dst + 1 + stride] = rgb[src : src + stride]
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    idat = zlib.compress(bytes(raw), level=6)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", idat)
        + _png_chunk(b"IEND", b"")
    )


def _draw_stylized_qr(canvas: _RgbCanvas, x: int, y: int, size: int) -> None:
    """Draw a crisp 96x96 stylized VietQR finder-pattern + module card."""
    canvas.fill_rounded_rect(x, y, size, size, 10, (255, 255, 255))
    modules = 21
    cell = (size - 12) // modules
    ox = x + (size - cell * modules) // 2
    oy = y + (size - cell * modules) // 2
    dark = (15, 23, 42)
    accent = (4, 120, 87)

    def draw_finder(mx: int, my: int) -> None:
        canvas.fill_rect(ox + mx * cell, oy + my * cell, 7 * cell, 7 * cell, dark)
        canvas.fill_rect(ox + (mx + 1) * cell, oy + (my + 1) * cell, 5 * cell, 5 * cell, (255, 255, 255))
        canvas.fill_rect(ox + (mx + 2) * cell, oy + (my + 2) * cell, 3 * cell, 3 * cell, accent)

    draw_finder(0, 0)
    draw_finder(modules - 7, 0)
    draw_finder(0, modules - 7)

    # Deterministic decorative data modules
    for gy in range(modules):
        for gx in range(modules):
            in_tl = gx < 8 and gy < 8
            in_tr = gx >= modules - 8 and gy < 8
            in_bl = gx < 8 and gy >= modules - 8
            if in_tl or in_tr or in_bl:
                continue
            if ((gx * 7 + gy * 13 + gx * gy) % 5) in (0, 2):
                canvas.fill_rect(ox + gx * cell, oy + gy * cell, cell, cell, dark)


def generate_og_preview_png(cfg: StorefrontConfig) -> bytes:
    """Generate a branded 1200x630 RGB PNG social preview card using stdlib only."""
    w, h = 1200, 630
    c = _RgbCanvas(w, h)

    # Background gradient, 4x4 block-accelerated emerald/gold glows, and subtle dot grid
    c.fill_vgrad((8, 14, 28), (18, 27, 48))
    c.add_radial_glow_4x4(1060, 105, 300, (16, 185, 129), 0.28)
    c.add_radial_glow_4x4(150, 555, 260, (245, 158, 11), 0.18)
    c.draw_dot_grid(28, (30, 41, 59), dot_size=2)

    # Top 6px 3-segment accent bar (emerald -> cyan -> gold)
    c.fill_hgrad_rect(0, 0, w, 6, ((16, 185, 129), (6, 182, 212), (245, 158, 11)))

    # Outer card container
    c.fill_rounded_rect(36, 34, 1128, 562, 24, (15, 23, 42), border=(30, 41, 59), border_w=2)

    # Left Column: Top Pill
    pill_txt = "FREE 2026 TOOLS + OFFLINE PRO APPS"
    pill_w = c.measure_text(pill_txt, 2) + 46
    c.fill_rounded_rect(76, 74, pill_w, 34, 17, (6, 78, 59), border=(16, 185, 129), border_w=2)
    c.fill_circle(96, 91, 5, (52, 211, 153))
    c.draw_text(110, 84, pill_txt, 2, (209, 250, 229))

    # Left Column: Headline (scale=6 with shadow)
    c.draw_text(76, 134, "AGENT INCOME", 6, (248, 250, 252), shadow=(2, 6, 23))
    studio_w = c.draw_text(76, 198, "STUDIO ", 6, (248, 250, 252), shadow=(2, 6, 23))
    c.draw_text(76 + studio_w, 198, "2026", 6, (52, 211, 153), shadow=(2, 6, 23))

    # Left Column: Subtitle
    c.draw_text(76, 276, "SHOPEE / TIKTOK MARGIN & HKD 1-TY TAX HUB", 2, (203, 213, 225))
    c.draw_text(76, 304, "BILLCRAFT VIETQR · SCOPE SHIELD · EXCEL S1A/S2A", 2, (148, 163, 184))

    # Left Column: 3 Value Pills
    pills = (
        ("3 FREE LIVE TOOLS", (16, 185, 129), (167, 243, 208)),
        ("100% OFFLINE HTML", (6, 182, 212), (165, 243, 252)),
        ("0% FEE VIETQR", (245, 158, 11), (253, 230, 138)),
    )
    px = 76
    for label, border_col, txt_col in pills:
        pw = c.measure_text(label, 2) + 26
        c.fill_rounded_rect(px, 356, pw, 38, 10, (22, 34, 58), border=border_col, border_w=2)
        c.draw_text(px + 13, 368, label, 2, txt_col)
        px += pw + 12

    # Left Column: Pricing Callout Box
    c.fill_rounded_rect(76, 422, 646, 82, 14, (22, 34, 58), border=(51, 65, 85), border_w=2)
    c.fill_rect(76, 422, 8, 82, (245, 158, 11))
    c.draw_text(100, 440, "PRO APPS 99K VND | HERO COMBO 249K VND", 2, (253, 230, 138))
    c.draw_text(100, 470, "24H CUSTOM SETUP 590K-890K · 7-DAY REFUND", 2, (148, 163, 184))

    # Left Column: Footer URL (ASCII-folded & width-capped)
    parsed = urllib.parse.urlsplit(cfg.site_base_url)
    display_url = (parsed.netloc + parsed.path).rstrip("/") or "AGENT-INCOME-STUDIO"
    folded_url = _fold_ascii_upper(display_url)
    if len(folded_url) > 48:
        folded_url = folded_url[:48]
    c.draw_text(76, 534, folded_url, 2, (148, 163, 184))

    # Right Visual Mockup Panel
    c.fill_rounded_rect(764, 74, 360, 482, 20, (22, 34, 58), border=(51, 65, 85), border_w=2)
    # Window dots + header
    c.fill_circle(792, 102, 6, (244, 63, 94))
    c.fill_circle(812, 102, 6, (245, 158, 11))
    c.fill_circle(832, 102, 6, (16, 185, 129))
    c.draw_text(856, 95, "LIVE 2026 HUB", 2, (203, 213, 225))
    c.fill_rect(784, 122, 320, 2, (30, 41, 59))

    # Mini Analytics Bar Chart
    chart_x, chart_y, chart_w, chart_h = 788, 138, 312, 114
    c.fill_rounded_rect(chart_x, chart_y, chart_w, chart_h, 12, (15, 23, 42), border=(30, 41, 59), border_w=1)
    for gy in (chart_y + 28, chart_y + 56, chart_y + 84):
        c.fill_rect(chart_x + 14, gy, chart_w - 28, 1, (30, 41, 59))
    bars = (
        (42, (71, 85, 105)),
        (58, (99, 102, 241)),
        (74, (6, 182, 212)),
        (88, (16, 185, 129)),
        (96, (245, 158, 11)),
    )
    bx = chart_x + 28
    base_y = chart_y + chart_h - 10
    for bh, bcol in bars:
        c.fill_rounded_rect(bx, base_y - bh, 38, bh, 6, bcol)
        bx += 54

    # HKD 2026 Highlight Tile
    c.fill_rounded_rect(788, 270, 312, 86, 14, (6, 78, 59), border=(16, 185, 129), border_w=2)
    c.draw_text(808, 290, "HKD <= 1 TY VND", 2, (167, 243, 208))
    c.draw_text(808, 322, "EXEMPT VAT/PIT · S1A", 2, (248, 250, 252))

    # Stylized VietQR Tile
    c.fill_rounded_rect(788, 376, 312, 152, 14, (15, 23, 42), border=(51, 65, 85), border_w=2)
    _draw_stylized_qr(c, 806, 404, 96)
    bank_label = _fold_ascii_upper(cfg.bank_display_name)[:14] or "VIETQR BANK"
    c.draw_text(918, 410, bank_label, 2, (248, 250, 252))
    c.draw_text(918, 438, "VIETQR 0%", 2, (52, 211, 153))
    c.draw_text(918, 466, "INSTANT", 2, (253, 230, 138))
    c.draw_text(918, 492, "CHECKOUT", 2, (148, 163, 184))

    return _encode_png_rgb(w, h, c.buf)


# =============================================================================
# Section 4: Static SEO Assets & Shared HTML/CSS/JS Building Blocks
# =============================================================================


def render_favicon_svg() -> str:
    return """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="64" height="64" role="img" aria-label="Agent Income Studio">
  <defs>
    <linearGradient id="bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#312e81"/>
      <stop offset="100%" stop-color="#4f46e5"/>
    </linearGradient>
  </defs>
  <rect width="64" height="64" rx="16" fill="url(#bg)"/>
  <rect x="14" y="34" width="8" height="16" rx="2.5" fill="#a5b4fc"/>
  <rect x="27" y="24" width="8" height="26" rx="2.5" fill="#e0e7ff"/>
  <rect x="40" y="14" width="10" height="36" rx="2.5" fill="#34d399"/>
  <circle cx="45" cy="19" r="2.2" fill="#064e3b"/>
</svg>
"""


def render_robots_txt(cfg: StorefrontConfig) -> str:
    return f"User-agent: *\nAllow: /\n\nSitemap: {cfg.site_base_url}sitemap.xml\n"


def render_sitemap_xml(
    cfg: StorefrontConfig,
    guide_rel_paths: tuple[str, ...] | None = None,
) -> str:
    if guide_rel_paths is None:
        guide_rel_paths = tuple(g.rel_path for g in CANONICAL_GUIDES)
    urls: list[tuple[str, str]] = [
        (cfg.site_base_url, "1.0"),
        (f"{cfg.site_base_url}tools/shopee-hkd-2026.html", "0.9"),
        (f"{cfg.site_base_url}tools/billcraft-lite.html", "0.8"),
        (f"{cfg.site_base_url}tools/scope-estimator.html", "0.8"),
    ]
    for rel in guide_rel_paths:
        clean_rel = rel.lstrip("/")
        urls.append((f"{cfg.site_base_url}{clean_rel}", "0.8"))
    entries = []
    for loc, priority in urls:
        entries.append(
            "  <url>\n"
            f"    <loc>{xml_escape(loc)}</loc>\n"
            f"    <lastmod>{BUILD_LASTMOD}</lastmod>\n"
            "    <changefreq>weekly</changefreq>\n"
            f"    <priority>{priority}</priority>\n"
            "  </url>"
        )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(entries)
        + "\n</urlset>\n"
    )


JS_LANG_BOOT = r"""(function () {
  "use strict";
  try {
    var params = new URLSearchParams(window.location.search);
    var q = params.get("lang");
    var lang = "vi";
    if (q === "en" || q === "vi") {
      lang = q;
      try { localStorage.setItem("ais_lang", lang); } catch (_) {}
    } else {
      try {
        var saved = localStorage.getItem("ais_lang");
        if (saved === "en" || saved === "vi") lang = saved;
      } catch (_) {}
    }
    document.documentElement.dataset.lang = lang;
    document.documentElement.lang = lang;
  } catch (_) {
    document.documentElement.dataset.lang = "vi";
    document.documentElement.lang = "vi";
  }
})();"""


def render_seo_head(
    cfg: StorefrontConfig,
    *,
    title: str,
    description: str,
    rel_path: str,
    favicon_href: str,
    json_ld: dict[str, Any],
    og_type: str = "website",
) -> str:
    canonical = cfg.site_base_url + rel_path.lstrip("/")
    og_image = f"{cfg.site_base_url}og-preview.png"
    e = lambda s: html.escape(s, quote=True)
    return f"""  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{e(title)}</title>
  <meta name="description" content="{e(description)}" />
  <meta name="robots" content="index, follow" />
  <meta name="theme-color" content="#4338ca" />
  <link rel="canonical" href="{e(canonical)}" />
  <link rel="icon" type="image/svg+xml" href="{e(favicon_href)}" />
  <meta property="og:type" content="{e(og_type)}" />
  <meta property="og:site_name" content="Agent Income Studio" />
  <meta property="og:locale" content="vi_VN" />
  <meta property="og:locale:alternate" content="en_US" />
  <meta property="og:title" content="{e(title)}" />
  <meta property="og:description" content="{e(description)}" />
  <meta property="og:url" content="{e(canonical)}" />
  <meta property="og:image" content="{e(og_image)}" />
  <meta property="og:image:type" content="image/png" />
  <meta property="og:image:width" content="1200" />
  <meta property="og:image:height" content="630" />
  <meta property="og:image:alt" content="Agent Income Studio — Vietnam 2026 E-Commerce Margin, HKD Tax &amp; Offline VietQR Toolkit" />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content="{e(title)}" />
  <meta name="twitter:description" content="{e(description)}" />
  <meta name="twitter:image" content="{e(og_image)}" />
  <script type="application/ld+json">
{_safe_json_for_script(json_ld)}
  </script>
  <script>
{JS_LANG_BOOT}
  </script>"""


CSS_SHARED_BASE = r"""
    :root {
      --bg: #f8fafc;
      --surface: #ffffff;
      --surface-alt: #f1f5f9;
      --ink: #0f172a;
      --muted: #475569;
      --border: #e2e8f0;
      --border-strong: #cbd5e1;
      --primary: #4338ca;
      --primary-hover: #3730a3;
      --primary-soft: #eef2ff;
      --hero-bg: #0f172a;
      --hero-surface: #1e293b;
      --hero-ink: #f8fafc;
      --hero-muted: #cbd5e1;
      --emerald: #047857;
      --emerald-soft: #ecfdf5;
      --amber: #b45309;
      --amber-soft: #fffbeb;
      --danger: #b91c1c;
      --danger-soft: #fef2f2;
      --radius-sm: 8px;
      --radius: 14px;
      --radius-lg: 20px;
      --shadow-sm: 0 1px 3px rgba(15, 23, 42, 0.06);
      --shadow: 0 12px 32px rgba(15, 23, 42, 0.08);
    }
    *, *::before, *::after { box-sizing: border-box; }
    html { scroll-behavior: smooth; }
    html[data-lang="vi"] .lang-en { display: none !important; }
    html[data-lang="en"] .lang-vi { display: none !important; }
    [hidden] { display: none !important; }
    section[id], article[id] { scroll-margin-top: 76px; }
    body {
      margin: 0;
      font-family: system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, "Noto Sans", sans-serif;
      background: var(--bg);
      color: var(--ink);
      line-height: 1.55;
      -webkit-font-smoothing: antialiased;
    }
    .mono {
      font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", monospace;
    }
    .tnum { font-variant-numeric: tabular-nums; }
    .table-scroll { overflow-x: auto; -webkit-overflow-scrolling: touch; max-width: 100%; }
    .panel, .card, .hero-card, .checkout-card, .quick-calc-card, .checkout-shell, .checkout-details, .tool-card, .guide-card, .offer-card, .trust-card, .paper { min-width: 0; }
    a { color: var(--primary); }
    :focus-visible { outline: 3px solid #6366f1; outline-offset: 2px; }
    .container { max-width: 1180px; margin: 0 auto; padding: 0 16px; }
    .site-nav {
      position: sticky;
      top: 0;
      z-index: 40;
      background: rgba(255, 255, 255, 0.94);
      backdrop-filter: blur(10px);
      border-bottom: 1px solid var(--border);
    }
    @media (max-width: 720px) { .site-nav { position: static; } }
    .nav-inner {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      min-height: 62px;
      flex-wrap: wrap;
      padding: 8px 0;
    }
    .brand {
      display: inline-flex;
      align-items: center;
      gap: 10px;
      text-decoration: none;
      color: var(--ink);
      font-weight: 800;
      font-size: 16px;
      letter-spacing: -0.01em;
    }
    .nav-links {
      display: flex;
      align-items: center;
      gap: 6px;
      flex-wrap: wrap;
    }
    .nav-links a {
      text-decoration: none;
      color: var(--muted);
      font-weight: 600;
      font-size: 13.5px;
      padding: 8px 10px;
      border-radius: var(--radius-sm);
      min-height: 44px;
      display: inline-flex;
      align-items: center;
    }
    .nav-links a:hover, .nav-links a.active {
      background: var(--primary-soft);
      color: var(--primary);
    }
    .nav-actions { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
    .lang-toggle {
      display: inline-flex;
      background: var(--surface-alt);
      border: 1px solid var(--border);
      border-radius: 999px;
      padding: 2px;
    }
    .lang-toggle button {
      border: 0;
      background: transparent;
      color: var(--muted);
      font-weight: 700;
      font-size: 12.5px;
      padding: 6px 12px;
      border-radius: 999px;
      cursor: pointer;
      min-height: 38px;
      min-width: 44px;
    }
    .lang-toggle button[aria-pressed="true"] {
      background: var(--primary);
      color: #ffffff;
    }
    .btn {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 8px;
      min-height: 44px;
      padding: 10px 16px;
      border-radius: 10px;
      border: 1px solid transparent;
      font-weight: 700;
      font-size: 14px;
      text-decoration: none;
      cursor: pointer;
      transition: background 0.15s ease, border-color 0.15s ease, transform 0.1s ease;
    }
    .btn:active { transform: translateY(1px); }
    .btn-primary { background: var(--primary); color: #ffffff; }
    .btn-primary:hover { background: var(--primary-hover); }
    .btn-emerald { background: var(--emerald); color: #ffffff; }
    .btn-emerald:hover { background: #065f46; }
    .btn-outline { background: var(--surface); color: var(--ink); border-color: var(--border-strong); }
    .btn-outline:hover { background: var(--surface-alt); }
    .btn-ghost-dark {
      background: rgba(255, 255, 255, 0.1);
      color: #ffffff;
      border-color: rgba(255, 255, 255, 0.25);
    }
    .btn-ghost-dark:hover { background: rgba(255, 255, 255, 0.18); }
    .btn-sm { min-height: 44px; padding: 8px 13px; font-size: 13px; }
    .disclaimer-box {
      background: var(--amber-soft);
      border: 1px solid #fcd34d;
      border-left: 4px solid var(--amber);
      color: #78350f;
      border-radius: 10px;
      padding: 12px 14px;
      font-size: 13px;
      line-height: 1.5;
    }
    .toast {
      position: fixed;
      bottom: 20px;
      right: 20px;
      z-index: 90;
      background: #0f172a;
      color: #f8fafc;
      padding: 12px 16px;
      border-radius: 12px;
      font-size: 13.5px;
      font-weight: 600;
      box-shadow: 0 12px 28px rgba(15, 23, 42, 0.25);
      opacity: 0;
      pointer-events: none;
      transform: translateY(8px);
      transition: opacity 0.2s ease, transform 0.2s ease;
    }
    .toast.show { opacity: 1; transform: translateY(0); }
    input, select, textarea { font-family: inherit; font-size: 16px; }
"""

# Shared zero-DOM pure-JS calculation engine (embedded identically in index.html & shopee-hkd-2026.html).
# Exports BOTH globalThis.AISCalc and alias globalThis.AISMath (and module.exports for Node).
JS_CALC_ENGINE = r"""(function (root) {
  "use strict";

  var toNum = function (v, fallback) {
    if (fallback === undefined) fallback = 0;
    if (v === "" || v === null || v === undefined) return fallback;
    var n = Number(v);
    return Number.isFinite(n) ? n : fallback;
  };
  var nonNeg = function (v, fallback) {
    return Math.max(0, toNum(v, fallback === undefined ? 0 : fallback));
  };
  var clampPct = function (v, fallback, max) {
    var mx = max === undefined ? 100 : max;
    return Math.min(mx, Math.max(0, toNum(v, fallback === undefined ? 0 : fallback)));
  };
  var pick = function (obj, k1, k2, k3) {
    if (!obj) return undefined;
    if (obj[k1] !== undefined && obj[k1] !== null && obj[k1] !== "") return obj[k1];
    if (k2 && obj[k2] !== undefined && obj[k2] !== null && obj[k2] !== "") return obj[k2];
    if (k3 && obj[k3] !== undefined && obj[k3] !== null && obj[k3] !== "") return obj[k3];
    return undefined;
  };

  var SHOPEE_PRESETS = {
    shopee_standard: {
      key: "shopee_standard",
      label_vi: "Shopee Thường 2026 (~19.5%)",
      label_en: "Shopee Standard 2026 (~19.5%)",
      platform_fee_pct: 18.0,
      fixed_order_fee: 3000,
      tax_withhold_pct: 1.5,
      affiliate_pct: 0.0
    },
    shopee_xtra: {
      key: "shopee_xtra",
      label_vi: "Shopee Freeship/Voucher Xtra (~24.5%)",
      label_en: "Shopee Freeship/Voucher Xtra (~24.5%)",
      platform_fee_pct: 23.0,
      fixed_order_fee: 3000,
      tax_withhold_pct: 1.5,
      affiliate_pct: 0.0
    },
    shopee_mall: {
      key: "shopee_mall",
      label_vi: "Shopee Mall + Affiliate (~28.5%)",
      label_en: "Shopee Mall + Affiliate (~28.5%)",
      platform_fee_pct: 22.0,
      fixed_order_fee: 3000,
      tax_withhold_pct: 1.5,
      affiliate_pct: 5.0
    },
    tiktok_standard: {
      key: "tiktok_standard",
      label_vi: "TikTok Shop Thường 2026 (~21.0%)",
      label_en: "TikTok Shop Standard 2026 (~21.0%)",
      platform_fee_pct: 19.5,
      fixed_order_fee: 3000,
      tax_withhold_pct: 1.5,
      affiliate_pct: 0.0
    },
    tiktok_affiliate: {
      key: "tiktok_affiliate",
      label_vi: "TikTok Shop + KOC Affiliate (~29.0%)",
      label_en: "TikTok Shop + KOC Affiliate (~29.0%)",
      platform_fee_pct: 19.5,
      fixed_order_fee: 3000,
      tax_withhold_pct: 1.5,
      affiliate_pct: 8.0
    }
  };

  var HKD_THRESHOLDS = {
    EXEMPT_THRESHOLD: 1000000000,
    PROFIT_BOOK_THRESHOLD: 3000000000,
    PIT_CUT_MAX_REVENUE: 10000000000,
    PIT_REDUCTION_RATE: 0.30,
    DEFAULT_PLATFORM_WITHHOLD_PCT: 1.5
  };

  var HKD_SECTORS = {
    goods: {
      key: "goods",
      vat_rate: 0.01,
      pit_rate: 0.005,
      label_vi: "Phân phối, cung cấp hàng hóa (Shopee/TikTok/Bán lẻ — 1% GTGT + 0.5% TNCN)",
      label_en: "Goods Distribution & E-Commerce (1% VAT + 0.5% PIT)"
    },
    services: {
      key: "services",
      vat_rate: 0.05,
      pit_rate: 0.02,
      label_vi: "Dịch vụ, tư vấn, thiết kế, xây dựng không bao thầu NVL (5% GTGT + 2% TNCN)",
      label_en: "Services, Freelance & Consulting (5% VAT + 2% PIT)"
    },
    production: {
      key: "production",
      vat_rate: 0.03,
      pit_rate: 0.015,
      label_vi: "Sản xuất, vận tải, ăn uống F&B, dịch vụ gắn hàng hóa (3% GTGT + 1.5% TNCN)",
      label_en: "Production, Transport & F&B (3% VAT + 1.5% PIT)"
    },
    other: {
      key: "other",
      vat_rate: 0.02,
      pit_rate: 0.01,
      label_vi: "Hoạt động kinh doanh khác (2% GTGT + 1% TNCN)",
      label_en: "Other Business Activities (2% VAT + 1% PIT)"
    }
  };

  var PIT_CONSTANTS = {
    SELF_DEDUCTION: 15500000,
    DEPENDENT_DEDUCTION: 6200000,
    BRACKETS: [
      { level: 1, lower: 0, upper: 10000000, rate: 0.05, rate_pct: 5 },
      { level: 2, lower: 10000000, upper: 30000000, rate: 0.10, rate_pct: 10 },
      { level: 3, lower: 30000000, upper: 60000000, rate: 0.20, rate_pct: 20 },
      { level: 4, lower: 60000000, upper: 100000000, rate: 0.30, rate_pct: 30 },
      { level: 5, lower: 100000000, upper: Infinity, rate: 0.35, rate_pct: 35 }
    ]
  };

  function calcShopeeOrder(input) {
    var inp = input || {};
    var price = nonNeg(pick(inp, "price"), 0);
    var cogs = nonNeg(pick(inp, "cogs"), 0);
    var platform_fee_pct = clampPct(pick(inp, "platform_fee_pct", "platformFeePct"), 0, 100);
    var fixed_order_fee = nonNeg(pick(inp, "fixed_order_fee", "fixedOrderFee"), 0);
    var rawTax = pick(inp, "tax_withhold_pct", "taxWithholdPct");
    var tax_withhold_pct = rawTax === undefined ? 1.5 : clampPct(rawTax, 1.5, 100);
    var voucher_shop = nonNeg(pick(inp, "voucher_shop", "voucherShop"), 0);
    var affiliate_pct = clampPct(pick(inp, "affiliate_pct", "affiliatePct"), 0, 100);
    var pack_cost = nonNeg(pick(inp, "pack_cost", "packCost"), 0);
    var ads_per_order = nonNeg(pick(inp, "ads_per_order", "adsPerOrder"), 0);
    var return_rate_pct = clampPct(pick(inp, "return_rate_pct", "returnRatePct"), 0, 100);
    var reverse_ship_cost = nonNeg(pick(inp, "reverse_ship_cost", "reverseShipCost"), 0);
    var damaged_return_pct = clampPct(pick(inp, "damaged_return_pct", "damagedReturnPct"), 0, 100);
    var rawOrders = pick(inp, "monthly_orders", "monthlyOrders");
    var monthly_orders = rawOrders === undefined ? 100 : nonNeg(rawOrders, 100);

    var r = return_rate_pct / 100;
    var d = 1 - r;
    var net_rev = Math.max(0, price - voucher_shop);
    var total_variable_fee_pct = platform_fee_pct + affiliate_pct + tax_withhold_pct;

    var platform_fee_amt = (net_rev * platform_fee_pct) / 100;
    var affiliate_fee_amt = (net_rev * affiliate_pct) / 100;
    var tax_withhold_amt = (net_rev * tax_withhold_pct) / 100;
    var fees_and_tax = (net_rev * total_variable_fee_pct) / 100 + fixed_order_fee;

    var profit_if_delivered = net_rev - cogs - fees_and_tax - pack_cost - ads_per_order;
    var damaged_cogs_loss = (cogs * damaged_return_pct) / 100;
    var sunk_loss = pack_cost + ads_per_order + reverse_ship_cost + damaged_cogs_loss;
    var profit_if_returned = -sunk_loss;

    var expected_profit = d * profit_if_delivered + r * profit_if_returned;
    var profit_before_ads_delivered = net_rev - cogs - fees_and_tax - pack_cost;
    var sunk_before_ads = pack_cost + reverse_ship_cost + damaged_cogs_loss;
    var profit_before_ads_expected = d * profit_before_ads_delivered + r * (-sunk_before_ads);

    var max_cpa_per_order = Math.max(0, profit_before_ads_expected);
    var break_even_roas =
      profit_before_ads_expected > 0 && net_rev > 0
        ? net_rev / Math.max(1, profit_before_ads_expected)
        : null;
    var break_even_roas_display =
      break_even_roas === null ? "N/A" : break_even_roas.toFixed(2) + "x";

    var expected_margin_pct = net_rev > 0 ? (expected_profit / net_rev) * 100 : 0;
    var expected_margin_on_price_pct = price > 0 ? (expected_profit / price) * 100 : 0;

    var batch = {
      orders_placed: monthly_orders,
      orders_delivered: monthly_orders * d,
      orders_returned: monthly_orders * r,
      monthly_net_rev: monthly_orders * d * net_rev,
      monthly_expected_profit: monthly_orders * expected_profit,
      monthly_total_ads: monthly_orders * ads_per_order,
      monthly_tax_withheld: monthly_orders * d * tax_withhold_amt,
      monthly_return_loss: monthly_orders * r * sunk_loss
    };

    return {
      d: d,
      r: r,
      net_rev: net_rev,
      total_variable_fee_pct: total_variable_fee_pct,
      platform_fee_amt: platform_fee_amt,
      affiliate_fee_amt: affiliate_fee_amt,
      tax_withhold_amt: tax_withhold_amt,
      fees_and_tax: fees_and_tax,
      profit_if_delivered: profit_if_delivered,
      sunk_loss: sunk_loss,
      profit_if_returned: profit_if_returned,
      expected_profit: expected_profit,
      profit_before_ads_expected: profit_before_ads_expected,
      max_cpa_per_order: max_cpa_per_order,
      break_even_roas: break_even_roas,
      break_even_roas_display: break_even_roas_display,
      expected_margin_pct: expected_margin_pct,
      expected_margin_on_price_pct: expected_margin_on_price_pct,
      batch: batch,
      // CamelCase compatibility aliases
      netRev: net_rev,
      feesAndTax: fees_and_tax,
      profitIfDelivered: profit_if_delivered,
      profitIfReturned: profit_if_returned,
      expectedProfit: expected_profit,
      profitBeforeAdsExpected: profit_before_ads_expected,
      breakEvenRoas: break_even_roas
    };
  }

  function solveShopeePrice(input) {
    var inp = input || {};
    var mode = inp.mode === "profit" ? "profit" : "margin";
    var target_value = toNum(pick(inp, "target_value", "targetValue"), mode === "margin" ? 20 : 30000);
    var cogs = nonNeg(pick(inp, "cogs"), 0);
    var platform_fee_pct = clampPct(pick(inp, "platform_fee_pct", "platformFeePct"), 0, 100);
    var fixed_order_fee = nonNeg(pick(inp, "fixed_order_fee", "fixedOrderFee"), 0);
    var rawTax = pick(inp, "tax_withhold_pct", "taxWithholdPct");
    var tax_withhold_pct = rawTax === undefined ? 1.5 : clampPct(rawTax, 1.5, 100);
    var voucher_shop = nonNeg(pick(inp, "voucher_shop", "voucherShop"), 0);
    var affiliate_pct = clampPct(pick(inp, "affiliate_pct", "affiliatePct"), 0, 100);
    var pack_cost = nonNeg(pick(inp, "pack_cost", "packCost"), 0);
    var ads_per_order = nonNeg(pick(inp, "ads_per_order", "adsPerOrder"), 0);
    var return_rate_pct = clampPct(pick(inp, "return_rate_pct", "returnRatePct"), 0, 100);
    var reverse_ship_cost = nonNeg(pick(inp, "reverse_ship_cost", "reverseShipCost"), 0);
    var damaged_return_pct = clampPct(pick(inp, "damaged_return_pct", "damagedReturnPct"), 0, 100);

    var r = return_rate_pct / 100;
    var d = 1 - r;
    var f = (platform_fee_pct + affiliate_pct + tax_withhold_pct) / 100;
    var K =
      d * (cogs + fixed_order_fee) +
      pack_cost +
      ads_per_order +
      r * (reverse_ship_cost + (cogs * damaged_return_pct) / 100);
    var beDenom = d * (1 - f);
    var break_even_price = null;
    if (beDenom > 0) {
      var beCand = K / beDenom + voucher_shop;
      if (Number.isFinite(beCand)) break_even_price = beCand;
    }

    var required_price = null;
    if (mode === "profit") {
      if (beDenom > 0 && target_value >= -K) {
        var pCand = Math.max(0, (K + target_value) / beDenom) + voucher_shop;
        if (Number.isFinite(pCand)) required_price = pCand;
      }
    } else {
      var m = target_value / 100;
      var denom = beDenom - m;
      if (beDenom > 0) {
        var mCand = null;
        if (K > 0) {
          if (denom > 0) mCand = K / denom + voucher_shop;
        } else if (Math.abs(m) < 1e-9) {
          mCand = voucher_shop;
        } else if (Math.abs(denom) < 1e-9) {
          mCand = voucher_shop + 1;
        }
        if (mCand !== null && Number.isFinite(mCand)) required_price = mCand;
      }
    }

    return {
      mode: mode,
      target_value: target_value,
      solvable: required_price !== null,
      break_even_price: break_even_price,
      required_price: required_price
    };
  }

  function calcHkdTax2026(input) {
    var inp = input || {};
    var shopee = nonNeg(pick(inp, "shopee"), 0);
    var tiktok = nonNeg(pick(inp, "tiktok"), 0);
    var fb_zalo = nonNeg(pick(inp, "fb_zalo", "fbZalo"), 0);
    var offline = nonNeg(pick(inp, "offline"), 0);
    var sectorKey =
      typeof inp.sector === "string" &&
      Object.prototype.hasOwnProperty.call(HKD_SECTORS, inp.sector)
        ? inp.sector
        : "goods";
    var sec = HKD_SECTORS[sectorKey];
    var use_profit_method = Boolean(pick(inp, "use_profit_method", "useProfitMethod"));
    var rawWithhold = pick(inp, "platform_withhold_pct", "platformWithholdPct");
    var platform_withhold_pct =
      rawWithhold === undefined
        ? HKD_THRESHOLDS.DEFAULT_PLATFORM_WITHHOLD_PCT
        : clampPct(rawWithhold, HKD_THRESHOLDS.DEFAULT_PLATFORM_WITHHOLD_PCT, 100);

    var platform_revenue = shopee + tiktok;
    var direct_revenue = fb_zalo + offline;
    var total_revenue = platform_revenue + direct_revenue;
    var platform_tax_withheld = (platform_revenue * platform_withhold_pct) / 100;
    var distance_to_1b = HKD_THRESHOLDS.EXEMPT_THRESHOLD - total_revenue;

    var is_exempt = total_revenue <= HKD_THRESHOLDS.EXEMPT_THRESHOLD;
    var status_code;
    var accounting_book;
    var vat_payable = 0;
    var pit_gross = 0;
    var pit_reduction_eligible = false;
    var pit_reduction_amount = 0;
    var pit_net_payable = 0;
    var total_tax_before_reduction = 0;
    var total_tax_payable = 0;
    var remaining_tax_due = 0;
    var estimated_refund = 0;
    var refundable_platform_tax = 0;

    if (is_exempt) {
      status_code = "EXEMPT";
      accounting_book = "S1a-HKD";
      estimated_refund = platform_tax_withheld;
      refundable_platform_tax = platform_tax_withheld;
    } else {
      status_code =
        total_revenue > HKD_THRESHOLDS.PROFIT_BOOK_THRESHOLD
          ? "TAXABLE_OVER_3B"
          : "TAXABLE_1B_TO_3B";
      accounting_book =
        total_revenue > HKD_THRESHOLDS.PROFIT_BOOK_THRESHOLD || use_profit_method
          ? "S2b-S2e-HKD"
          : "S2a-HKD";
      vat_payable = total_revenue * sec.vat_rate;
      pit_gross = total_revenue * sec.pit_rate;
      pit_reduction_eligible = total_revenue <= HKD_THRESHOLDS.PIT_CUT_MAX_REVENUE;
      pit_reduction_amount = pit_reduction_eligible
        ? pit_gross * HKD_THRESHOLDS.PIT_REDUCTION_RATE
        : 0;
      pit_net_payable = pit_gross - pit_reduction_amount;
      total_tax_before_reduction = vat_payable + pit_gross;
      total_tax_payable = vat_payable + pit_net_payable;
      var net_balance = total_tax_payable - platform_tax_withheld;
      remaining_tax_due = net_balance > 0 ? net_balance : 0;
      estimated_refund = net_balance < 0 ? -net_balance : 0;
      refundable_platform_tax = 0;
    }

    return {
      sector: sectorKey,
      platform_revenue: platform_revenue,
      direct_revenue: direct_revenue,
      total_revenue: total_revenue,
      platform_tax_withheld: platform_tax_withheld,
      distance_to_1b: distance_to_1b,
      is_exempt: is_exempt,
      status_code: status_code,
      accounting_book: accounting_book,
      vat_payable: vat_payable,
      pit_gross: pit_gross,
      pit_reduction_eligible: pit_reduction_eligible,
      pit_reduction_amount: pit_reduction_amount,
      pit_net_payable: pit_net_payable,
      total_tax_before_reduction: total_tax_before_reduction,
      total_tax_payable: total_tax_payable,
      remaining_tax_due: remaining_tax_due,
      estimated_refund: estimated_refund,
      // CamelCase compatibility aliases
      totalRevenue: total_revenue,
      platformRevenue: platform_revenue,
      exempt: is_exempt,
      mandatoryBook: accounting_book,
      refundablePlatformTax: refundable_platform_tax,
      eligible30PctPitCut: pit_reduction_eligible
    };
  }

  function calcPit2026(input) {
    var inp = input || {};
    var gross_monthly = nonNeg(pick(inp, "gross_monthly", "grossMonthly"), 0);
    var insurance_monthly = nonNeg(
      pick(inp, "insurance_monthly", "mandatoryInsurance", "insuranceMonthly"),
      0
    );
    var dependents = Math.max(0, Math.floor(toNum(pick(inp, "dependents"), 0)));

    var self_deduction = PIT_CONSTANTS.SELF_DEDUCTION;
    var dependent_deduction = dependents * PIT_CONSTANTS.DEPENDENT_DEDUCTION;
    var total_deductions = insurance_monthly + self_deduction + dependent_deduction;
    var taxable_income = Math.max(0, gross_monthly - total_deductions);

    var breakdown = [];
    var pit_monthly = 0;
    for (var i = 0; i < PIT_CONSTANTS.BRACKETS.length; i++) {
      var b = PIT_CONSTANTS.BRACKETS[i];
      var slice =
        taxable_income > b.lower
          ? Math.min(taxable_income, b.upper) - b.lower
          : 0;
      var tax = slice * b.rate;
      pit_monthly += tax;
      breakdown.push({
        level: b.level,
        lower: b.lower,
        upper: b.upper,
        rate: b.rate,
        rate_pct: b.rate_pct,
        taxable_slice: slice,
        tax: tax
      });
    }

    var net_monthly = Math.max(0, gross_monthly - insurance_monthly - pit_monthly);
    var effective_rate_pct = gross_monthly > 0 ? (pit_monthly / gross_monthly) * 100 : 0;
    var pit_annual = pit_monthly * 12;
    var net_annual = net_monthly * 12;
    var freelance_withhold_10pct = gross_monthly * 0.10;

    return {
      gross_monthly: gross_monthly,
      insurance_monthly: insurance_monthly,
      dependents: dependents,
      self_deduction: self_deduction,
      dependent_deduction: dependent_deduction,
      total_deductions: total_deductions,
      taxable_income: taxable_income,
      pit_monthly: pit_monthly,
      net_monthly: net_monthly,
      effective_rate_pct: effective_rate_pct,
      pit_annual: pit_annual,
      net_annual: net_annual,
      freelance_withhold_10pct: freelance_withhold_10pct,
      breakdown: breakdown,
      // CamelCase compatibility aliases
      taxableIncome: taxable_income,
      totalTax: pit_monthly,
      netMonthly: net_monthly,
      effectiveRate: effective_rate_pct
    };
  }

  var AISCalc = {
    VERSION: "2026.1",
    SHOPEE_PRESETS: SHOPEE_PRESETS,
    HKD_SECTORS: HKD_SECTORS,
    HKD_THRESHOLDS: HKD_THRESHOLDS,
    PIT_CONSTANTS: PIT_CONSTANTS,
    calcShopeeOrder: calcShopeeOrder,
    solveShopeePrice: solveShopeePrice,
    calcHkdTax2026: calcHkdTax2026,
    calcPit2026: calcPit2026
  };

  root.AISCalc = AISCalc;
  root.AISMath = AISCalc;
  if (typeof module !== "undefined" && module.exports) {
    module.exports = AISCalc;
  }
})(typeof globalThis !== "undefined" ? globalThis : this);"""

# Shared browser utilities: bilingual toggle, privacy-safe funnel tracker, copyTextSafe, toast, fmtVnd
JS_SHARED_BROWSER_UTILS = r"""(function () {
  "use strict";
  if (typeof document === "undefined") return;

  var LANG_KEY = "ais_lang";
  var FUNNEL_KEY = "ais_funnel_v1";

  function getLang() {
    var l = document.documentElement.dataset.lang;
    return l === "en" ? "en" : "vi";
  }

  function syncLangButtons(lang) {
    var btnVi = document.getElementById("btn-lang-vi");
    var btnEn = document.getElementById("btn-lang-en");
    if (btnVi) btnVi.setAttribute("aria-pressed", lang === "vi" ? "true" : "false");
    if (btnEn) btnEn.setAttribute("aria-pressed", lang === "en" ? "true" : "false");
  }

  function setLang(lang) {
    var next = lang === "en" ? "en" : "vi";
    document.documentElement.dataset.lang = next;
    document.documentElement.lang = next;
    try { localStorage.setItem(LANG_KEY, next); } catch (_) {}
    syncLangButtons(next);
    document.dispatchEvent(new CustomEvent("ais:langchange", { detail: { lang: next } }));
  }

  function readFunnelStore() {
    try {
      var raw = localStorage.getItem(FUNNEL_KEY);
      if (raw) {
        var parsed = JSON.parse(raw);
        if (parsed && typeof parsed === "object" && Array.isArray(parsed.events)) {
          return parsed;
        }
      }
    } catch (_) {}
    return { utm: {}, counts: {}, events: [] };
  }

  function saveFunnelStore(store) {
    try { localStorage.setItem(FUNNEL_KEY, JSON.stringify(store)); } catch (_) {}
  }

  function captureUtm() {
    try {
      var params = new URLSearchParams(window.location.search);
      var keys = ["utm_source", "utm_medium", "utm_campaign", "utm_content"];
      var found = {};
      var hasAny = false;
      for (var i = 0; i < keys.length; i++) {
        var v = params.get(keys[i]);
        if (v) {
          found[keys[i]] = v.slice(0, 80);
          hasAny = true;
        }
      }
      if (hasAny) {
        var st = readFunnelStore();
        st.utm = Object.assign({}, st.utm, found);
        saveFunnelStore(st);
      }
    } catch (_) {}
  }

  function trackEvent(eventName, meta) {
    try {
      var st = readFunnelStore();
      st.counts = st.counts || {};
      st.counts[eventName] = (st.counts[eventName] || 0) + 1;
      st.events = st.events || [];
      st.events.push({
        ts: new Date().toISOString(),
        page: window.location.pathname || "/",
        event: eventName,
        meta: meta || {}
      });
      if (st.events.length > 200) {
        st.events = st.events.slice(st.events.length - 200);
      }
      saveFunnelStore(st);
    } catch (_) {}
  }

  var toastTimer = null;
  function showToast(msg) {
    var el = document.getElementById("ais-toast");
    if (!el) return;
    el.textContent = msg;
    el.classList.add("show");
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(function () {
      el.classList.remove("show");
    }, 2200);
  }

  function fallbackCopy(text, onDone) {
    var ta = document.createElement("textarea");
    ta.value = text;
    ta.setAttribute("readonly", "");
    ta.style.position = "fixed";
    ta.style.left = "-9999px";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    try { document.execCommand("copy"); } catch (_) {}
    document.body.removeChild(ta);
    if (onDone) onDone();
  }

  function copyTextSafe(text, toastVi, toastEn) {
    var done = function () {
      var msg = getLang() === "en" ? (toastEn || "Copied!") : (toastVi || "Đã sao chép!");
      showToast(msg);
    };
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(text).then(done).catch(function () {
        fallbackCopy(text, done);
      });
    } else {
      fallbackCopy(text, done);
    }
  }

  function fmtVnd(amount) {
    var raw = Number(amount);
    var n = Number.isFinite(raw) ? Math.round(raw) : 0;
    if (n === 0) n = 0;
    var sign = n < 0 ? "-" : "";
    var absStr = String(Math.abs(n)).replace(/\B(?=(\d{3})+(?!\d))/g, ".");
    return sign + absStr + " đ";
  }

  function fmtNumber(amount) {
    var raw = Number(amount);
    var n = Number.isFinite(raw) ? Math.round(raw) : 0;
    if (n === 0) n = 0;
    var sign = n < 0 ? "-" : "";
    return sign + String(Math.abs(n)).replace(/\B(?=(\d{3})+(?!\d))/g, ".");
  }

  function bindGlobalUi() {
    syncLangButtons(getLang());
    captureUtm();
    trackEvent("page_view", { lang: getLang() });

    var btnVi = document.getElementById("btn-lang-vi");
    var btnEn = document.getElementById("btn-lang-en");
    if (btnVi) btnVi.addEventListener("click", function () { setLang("vi"); });
    if (btnEn) btnEn.addEventListener("click", function () { setLang("en"); });

    document.addEventListener("click", function (ev) {
      var target = ev.target && ev.target.closest ? ev.target.closest("[data-track]") : null;
      if (target) {
        var evName = target.getAttribute("data-track");
        var evMeta = target.getAttribute("data-track-meta") || "";
        trackEvent(evName, { detail: evMeta });
      }
    });
  }

  window.AISUtils = {
    getLang: getLang,
    setLang: setLang,
    trackEvent: trackEvent,
    readFunnelStore: readFunnelStore,
    saveFunnelStore: saveFunnelStore,
    showToast: showToast,
    copyTextSafe: copyTextSafe,
    fmtVnd: fmtVnd,
    fmtNumber: fmtNumber
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bindGlobalUi);
  } else {
    bindGlobalUi();
  }
})();"""


def _render_brand_logo_svg() -> str:
    return (
        '<svg width="28" height="28" viewBox="0 0 64 64" aria-hidden="true">'
        '<defs><linearGradient id="navbg" x1="0%" y1="0%" x2="100%" y2="100%">'
        '<stop offset="0%" stop-color="#312e81"/><stop offset="100%" stop-color="#4f46e5"/>'
        "</linearGradient></defs>"
        '<rect width="64" height="64" rx="16" fill="url(#navbg)"/>'
        '<rect x="14" y="34" width="8" height="16" rx="2.5" fill="#a5b4fc"/>'
        '<rect x="27" y="24" width="8" height="26" rx="2.5" fill="#e0e7ff"/>'
        '<rect x="40" y="14" width="10" height="36" rx="2.5" fill="#34d399"/>'
        "</svg>"
    )


def _render_tool_navbar(active_slug: str, upgrade_anchor: str) -> str:
    def cls(slug: str) -> str:
        return ' class="active"' if slug == active_slug else ""

    return f"""<header class="site-nav no-print">
  <div class="container nav-inner">
    <a class="brand" href="../index.html">
      {_render_brand_logo_svg()}
      <span>Agent Income Studio</span>
    </a>
    <nav class="nav-links" aria-label="Tool Navigation">
      <a href="../index.html"><span class="lang-vi">Trang chủ</span><span class="lang-en">Storefront</span></a>
      <a href="shopee-hkd-2026.html"{cls("shopee-hkd-2026")}><span class="lang-vi">Shopee &amp; HKD 2026</span><span class="lang-en">Shopee &amp; HKD 2026</span></a>
      <a href="billcraft-lite.html"{cls("billcraft-lite")}>BillCraft Lite</a>
      <a href="scope-estimator.html"{cls("scope-estimator")}><span class="lang-vi">Dự toán Scope</span><span class="lang-en">Scope Estimator</span></a>
    </nav>
    <div class="nav-actions">
      <div class="lang-toggle" role="group" aria-label="Language">
        <button type="button" id="btn-lang-vi" aria-pressed="true">VI</button>
        <button type="button" id="btn-lang-en" aria-pressed="false">EN</button>
      </div>
      <a class="btn btn-primary btn-sm" href="../index.html{upgrade_anchor}" data-track="upgrade_cta_click" data-track-meta="nav_{active_slug}">
        <span class="lang-vi">Combo 249k</span><span class="lang-en">249k Bundle</span>
      </a>
    </div>
  </div>
</header>"""


def _render_tool_preview_svg(slug: str) -> str:
    if slug == "shopee-hkd-2026":
        return """<svg viewBox="0 0 320 150" width="320" height="150" role="img" aria-label="Shopee 2026 &amp; HKD Tax Preview" style="width:100%;height:auto;display:block;border-radius:10px;border:1px solid #e2e8f0;background:#0f172a;">
  <rect width="320" height="150" rx="10" fill="#0f172a"/>
  <rect x="14" y="14" width="136" height="54" rx="8" fill="#1e293b"/>
  <text x="24" y="33" fill="#94a3b8" font-size="9" font-family="sans-serif">EXPECTED PROFIT / ORDER</text>
  <text x="24" y="55" fill="#34d399" font-size="16" font-weight="700" font-family="monospace">+40.260 đ</text>
  <rect x="162" y="14" width="144" height="54" rx="8" fill="#064e3b"/>
  <text x="172" y="33" fill="#a7f3d0" font-size="9" font-family="sans-serif">HKD 2026 &lt;= 1 TY</text>
  <text x="172" y="55" fill="#ffffff" font-size="11.5" font-weight="700" font-family="sans-serif">S1a-HKD · REFUND 1.5%</text>
  <rect x="14" y="80" width="292" height="56" rx="8" fill="#1e293b"/>
  <rect x="28" y="108" width="38" height="18" rx="3" fill="#6366f1"/>
  <rect x="78" y="98" width="38" height="28" rx="3" fill="#06b6d4"/>
  <rect x="128" y="92" width="38" height="34" rx="3" fill="#10b981"/>
  <rect x="178" y="88" width="38" height="38" rx="3" fill="#f59e0b"/>
  <rect x="228" y="100" width="64" height="26" rx="4" fill="#334155"/>
  <text x="236" y="117" fill="#fde68a" font-size="10" font-weight="700" font-family="monospace">ROAS 3.68x</text>
</svg>"""
    if slug == "billcraft-lite":
        return """<svg viewBox="0 0 320 150" width="320" height="150" role="img" aria-label="BillCraft Lite A4 VietQR Preview" style="width:100%;height:auto;display:block;border-radius:10px;border:1px solid #e2e8f0;background:#f8fafc;">
  <rect width="320" height="150" rx="10" fill="#eef2ff"/>
  <rect x="16" y="12" width="288" height="126" rx="8" fill="#ffffff" stroke="#cbd5e1"/>
  <rect x="16" y="12" width="288" height="26" rx="8" fill="#4338ca"/>
  <text x="28" y="29" fill="#ffffff" font-size="11" font-weight="700" font-family="sans-serif">INVOICE #INV-2026-001</text>
  <rect x="28" y="48" width="160" height="10" rx="3" fill="#e2e8f0"/>
  <rect x="28" y="65" width="140" height="8" rx="3" fill="#f1f5f9"/>
  <rect x="28" y="80" width="150" height="8" rx="3" fill="#f1f5f9"/>
  <rect x="28" y="102" width="120" height="22" rx="5" fill="#ecfdf5"/>
  <text x="36" y="117" fill="#047857" font-size="11" font-weight="700" font-family="monospace">3.402.000 VND</text>
  <rect x="222" y="46" width="66" height="78" rx="6" fill="#f8fafc" stroke="#94a3b8"/>
  <rect x="232" y="54" width="16" height="16" fill="#0f172a"/>
  <rect x="262" y="54" width="16" height="16" fill="#0f172a"/>
  <rect x="232" y="84" width="16" height="16" fill="#0f172a"/>
  <rect x="252" y="72" width="12" height="12" fill="#047857"/>
  <text x="233" y="115" fill="#475569" font-size="8" font-weight="700" font-family="monospace">540/640 QR</text>
</svg>"""
    return """<svg viewBox="0 0 320 150" width="320" height="150" role="img" aria-label="Scope Estimator Preview" style="width:100%;height:auto;display:block;border-radius:10px;border:1px solid #e2e8f0;background:#f8fafc;">
  <rect width="320" height="150" rx="10" fill="#f1f5f9"/>
  <rect x="16" y="14" width="288" height="122" rx="8" fill="#ffffff" stroke="#cbd5e1"/>
  <text x="28" y="34" fill="#0f172a" font-size="11" font-weight="700" font-family="sans-serif">MILESTONE SPLIT (100% VALID)</text>
  <rect x="28" y="44" width="106" height="22" rx="5" fill="#4338ca"/>
  <text x="42" y="59" fill="#ffffff" font-size="10" font-weight="700" font-family="monospace">40% DEPOSIT</text>
  <rect x="138" y="44" width="80" height="22" rx="5" fill="#047857"/>
  <text x="150" y="59" fill="#ffffff" font-size="10" font-weight="700" font-family="monospace">30% BETA</text>
  <rect x="222" y="44" width="70" height="22" rx="5" fill="#0284c7"/>
  <text x="232" y="59" fill="#ffffff" font-size="10" font-weight="700" font-family="monospace">30% FINAL</text>
  <rect x="28" y="80" width="128" height="44" rx="6" fill="#fffbeb" stroke="#fcd34d"/>
  <text x="38" y="98" fill="#b45309" font-size="8.2" font-weight="700" font-family="sans-serif">EXTRA REVISION + HOURS</text>
  <text x="38" y="114" fill="#78350f" font-size="11" font-weight="700" font-family="monospace">+2.200.000 đ</text>
  <rect x="164" y="80" width="128" height="44" rx="6" fill="#eef2ff" stroke="#c7d2fe"/>
  <text x="174" y="98" fill="#4338ca" font-size="9" font-weight="700" font-family="sans-serif">RUSH + KILL FEE SHIELD</text>
  <text x="174" y="114" fill="#312e81" font-size="11" font-weight="700" font-family="monospace">VI / EN READY</text>
</svg>"""


# =============================================================================
# Section 5A: Main Bilingual Storefront Renderer (docs/index.html)
# =============================================================================


def _render_global_usd_cta(cfg: StorefrontConfig, offer: OfferSpec) -> str:
    """Guardrail #2: Render Payhip/Ko-fi buttons when configured, or clean mailto fallback (zero #/TODO)."""
    buttons: list[str] = []
    if cfg.payhip_url:
        buttons.append(
            f'<a class="btn btn-outline btn-sm" href="{html.escape(cfg.payhip_url, quote=True)}" '
            f'target="_blank" rel="noopener noreferrer" data-track="usd_click" data-track-meta="payhip_{offer.slug}">'
            f'<span class="lang-vi">Thanh toán USD qua Payhip (${offer.global_usd})</span>'
            f'<span class="lang-en">Buy USD on Payhip (${offer.global_usd})</span></a>'
        )
    if cfg.kofi_url:
        buttons.append(
            f'<a class="btn btn-outline btn-sm" href="{html.escape(cfg.kofi_url, quote=True)}" '
            f'target="_blank" rel="noopener noreferrer" data-track="usd_click" data-track-meta="kofi_{offer.slug}">'
            f'<span class="lang-vi">Mua USD qua Ko-fi (${offer.global_usd})</span>'
            f'<span class="lang-en">Buy USD on Ko-fi (${offer.global_usd})</span></a>'
        )
    if not buttons:
        subject = f"[USD Invoice Request] {offer.name_en} (${offer.global_usd})"
        body = (
            f"Hi Agent Income Studio,\n\n"
            f"I would like to request an international USD invoice/order link for:\n"
            f"- Offer: {offer.name_en} ({offer.slug})\n"
            f"- Global Price: ${offer.global_usd} USD\n"
            f"- Preferred payment method (PayPal / Wise / International Bank): \n\n"
            f"Thank you!"
        )
        mailto_href = build_mailto_url(cfg.owner_email, subject, body)
        buttons.append(
            f'<a class="btn btn-outline btn-sm" href="{html.escape(mailto_href, quote=True)}" '
            f'data-track="usd_click" data-track-meta="mailto_usd_{offer.slug}">'
            f'<span class="lang-vi">Khách quốc tế: Yêu cầu hóa đơn USD (${offer.global_usd}) qua Email</span>'
            f'<span class="lang-en">International Buyers: Request ${offer.global_usd} USD Invoice via Email</span></a>'
        )
    return '<div class="usd-cta-row">' + "".join(buttons) + "</div>"


def render_index_html(
    cfg: StorefrontConfig,
    guides: tuple[GuideSpec, ...] = CANONICAL_GUIDES,
) -> str:
    e = lambda s: html.escape(s, quote=True)
    fx_fmt = format_vnd(int(round(cfg.vnd_per_usd)))
    hero_offer = CANONICAL_OFFERS[0]
    default_qr_url = build_vietqr_url(cfg, hero_offer.price_vnd, hero_offer.memo)
    default_order_id = "AIS-COMBO2026-READY"
    default_mailto = build_mailto_url(
        cfg.owner_email,
        f"[Xác nhận đơn {default_order_id}] {hero_offer.name_vi}",
        (
            f"Xin chào Agent Income Studio,\n\n"
            f"Tôi đã chuyển khoản VietQR cho đơn hàng:\n"
            f"- Mã đơn hàng (Order ID): {default_order_id}\n"
            f"- Gói sản phẩm: {hero_offer.name_vi}\n"
            f"- Số tiền: {format_vnd(hero_offer.price_vnd)} VNĐ\n"
            f"- Nội dung CK: {hero_offer.memo}\n"
            f"- Email/Zalo nhận link tải Google Drive: \n\n"
            f"(Vui lòng đính kèm ảnh chụp màn hình biên lai chuyển khoản)"
        ),
    )
    zalo_href = f"https://zalo.me/{urllib.parse.quote(cfg.owner_zalo, safe='')}"

    json_ld_offers: list[dict[str, Any]] = [
        {
            "@type": "Offer",
            "sku": "free-tools-lite",
            "name": "3 Free Browser Tools (Shopee/HKD 2026, BillCraft Lite, Scope Estimator)",
            "price": "0",
            "priceCurrency": "VND",
            "availability": "https://schema.org/InStock",
            "url": f"{cfg.site_base_url}#free-tools",
        }
    ]
    for off in CANONICAL_OFFERS:
        json_ld_offers.append(
            {
                "@type": "Offer",
                "sku": off.slug,
                "name": off.name_vi,
                "price": str(off.price_vnd),
                "priceCurrency": "VND",
                "availability": "https://schema.org/InStock",
                "url": f"{cfg.site_base_url}#offer-{off.slug}",
            }
        )

    json_ld = {
        "@context": "https://schema.org",
        "@type": "SoftwareApplication",
        "name": "Agent Income Studio — Vietnam 2026 E-Commerce, HKD Tax & VietQR Offline Toolkit",
        "applicationCategory": "BusinessApplication",
        "operatingSystem": "Web, Windows, macOS, Linux, iOS, Android",
        "url": cfg.site_base_url,
        "image": f"{cfg.site_base_url}og-preview.png",
        "inLanguage": ["vi", "en"],
        "description": (
            "Free zero-login browser calculators for 2026 Shopee/TikTok net profit, "
            "Vietnam HKD 1B VND tax & 5-bracket PIT, VietQR A4 invoicing, and freelance "
            "scope estimation — plus offline Pro suite and Excel S1a/S2a-HKD workbooks."
        ),
        "offers": json_ld_offers,
    }

    head_seo = render_seo_head(
        cfg,
        title="Agent Income Studio — Công Cụ Shopee/TikTok 2026, Thuế HKD 1 Tỷ & Hóa Đơn VietQR Offline",
        description=(
            "3 công cụ trình duyệt miễn phí không đăng nhập: tính lãi ròng Shopee/TikTok 2026, "
            "rà soát ngưỡng thuế HKD 1 tỷ (S1a/S2a-HKD) & TNCN 5 bậc, tạo hóa đơn VietQR A4 và "
            "dự toán hợp đồng Freelance."
        ),
        rel_path="",
        favicon_href="favicon.svg",
        json_ld=json_ld,
    )

    # Tool showcase cards
    tool_cards_html: list[str] = []
    for tool in CANONICAL_TOOLS:
        bullets_vi = "".join(f"<li>{e(b)}</li>" for b in tool.bullets_vi)
        bullets_en = "".join(f"<li>{e(b)}</li>" for b in tool.bullets_en)
        tool_cards_html.append(
            f"""      <article class="tool-card">
        <div class="tool-preview">{_render_tool_preview_svg(tool.slug)}</div>
        <div class="pill-free"><span class="lang-vi">MIỄN PHÍ · KHÔNG ĐĂNG NHẬP</span><span class="lang-en">FREE · NO LOGIN</span></div>
        <h3><span class="lang-vi">{e(tool.title_vi)}</span><span class="lang-en">{e(tool.title_en)}</span></h3>
        <p class="card-desc"><span class="lang-vi">{e(tool.summary_vi)}</span><span class="lang-en">{e(tool.summary_en)}</span></p>
        <ul class="feat-list lang-vi">{bullets_vi}</ul>
        <ul class="feat-list lang-en">{bullets_en}</ul>
        <div class="card-actions">
          <a class="btn btn-primary" href="{e(tool.filename)}" data-track="tool_open" data-track-meta="{e(tool.slug)}">
            <span class="lang-vi">{e(tool.cta_vi)} →</span><span class="lang-en">{e(tool.cta_en)} →</span>
          </a>
        </div>
      </article>"""
        )

    # Offer cards split cleanly into Hero, Singles, Services
    def render_offer_card(off: OfferSpec) -> str:
        vnd_fmt = format_vnd(off.price_vnd)
        usd_approx = approx_usd_str(off.price_vnd, cfg.vnd_per_usd)
        feats_vi = "".join(f"<li>{e(f)}</li>" for f in off.features_vi)
        feats_en = "".join(f"<li>{e(f)}</li>" for f in off.features_en)
        card_cls = "offer-card offer-hero" if off.tier == "hero" else "offer-card"
        deposit_html = ""
        action_btns = (
            f'<button type="button" class="btn btn-primary" data-select-offer="{e(off.slug)}" data-deposit="0">'
            f'<span class="lang-vi">Thanh toán VietQR ({vnd_fmt}đ)</span>'
            f'<span class="lang-en">Pay via VietQR ({vnd_fmt} VND)</span></button>'
        )
        if off.deposit_vnd is not None:
            dep_fmt = format_vnd(off.deposit_vnd)
            dep_usd = approx_usd_str(off.deposit_vnd, cfg.vnd_per_usd)
            deposit_html = (
                f'<div class="deposit-pill tnum">'
                f'<span class="lang-vi">Cọc 50% trước: <strong>{dep_fmt} VNĐ</strong> (~${dep_usd} USD) · 50% sau nghiệm thu</span>'
                f'<span class="lang-en">50% Deposit Upfront: <strong>{dep_fmt} VND</strong> (~${dep_usd} USD) · 50% on sign-off</span>'
                f"</div>"
            )
            action_btns = (
                f'<button type="button" class="btn btn-primary" data-select-offer="{e(off.slug)}" data-deposit="1">'
                f'<span class="lang-vi">Cọc 50% VietQR ({dep_fmt}đ)</span>'
                f'<span class="lang-en">50% Deposit VietQR ({dep_fmt} VND)</span></button>'
                f'<button type="button" class="btn btn-outline" data-select-offer="{e(off.slug)}" data-deposit="0">'
                f'<span class="lang-vi">Thanh toán đủ ({vnd_fmt}đ)</span>'
                f'<span class="lang-en">Pay Full ({vnd_fmt} VND)</span></button>'
                f'<a class="btn btn-emerald btn-sm" href="{e(zalo_href)}" target="_blank" rel="noopener noreferrer" data-track="zalo_click" data-track-meta="consult_{e(off.slug)}">'
                f'<span class="lang-vi">Tư vấn nhanh Zalo</span><span class="lang-en">Quick Zalo Consult</span></a>'
            )

        return f"""      <article id="offer-{e(off.slug)}" class="{card_cls}">
        <div class="offer-badge"><span class="lang-vi">{e(off.badge_vi)}</span><span class="lang-en">{e(off.badge_en)}</span></div>
        <h3><span class="lang-vi">{e(off.name_vi)}</span><span class="lang-en">{e(off.name_en)}</span></h3>
        <p class="card-desc"><span class="lang-vi">{e(off.tagline_vi)}</span><span class="lang-en">{e(off.tagline_en)}</span></p>
        <div class="price-row tnum">
          <span class="price-vnd">{vnd_fmt} VNĐ</span>
          <span class="price-usd">(~${usd_approx} USD · Global ${off.global_usd})</span>
        </div>
        {deposit_html}
        <div class="memo-chip"><span class="lang-vi">Nội dung CK:</span><span class="lang-en">Transfer Memo:</span> <code class="mono">{e(off.memo)}</code></div>
        <ul class="feat-list lang-vi">{feats_vi}</ul>
        <ul class="feat-list lang-en">{feats_en}</ul>
        <div class="deliver-note"><span class="lang-vi">📦 {e(off.deliverable_vi)}</span><span class="lang-en">📦 {e(off.deliverable_en)}</span></div>
        <div class="offer-btn-row">{action_btns}</div>
        {_render_global_usd_cta(cfg, off)}
      </article>"""

    hero_card_html = render_offer_card(CANONICAL_OFFERS[0])
    single_cards_html = "\n".join(render_offer_card(o) for o in CANONICAL_OFFERS if o.tier == "single")
    service_cards_html = "\n".join(render_offer_card(o) for o in CANONICAL_OFFERS if o.tier == "service")

    # Checkout selector pills
    selector_pills_html = []
    for idx, off in enumerate(CANONICAL_OFFERS):
        pressed = "true" if idx == 0 else "false"
        selector_pills_html.append(
            f'<button type="button" class="pill-btn" data-checkout-pill="{e(off.slug)}" aria-pressed="{pressed}">'
            f'<span class="lang-vi">{e(off.name_vi)} · {format_vnd(off.price_vnd)}đ</span>'
            f'<span class="lang-en">{e(off.name_en)} · {format_vnd(off.price_vnd)} VND</span></button>'
        )

    # Account holder block (Guardrail #1: omitted when empty; escaped when configured)
    if cfg.account_name:
        account_holder_html = (
            f'<div class="bank-line" id="checkout-account-name-row">'
            f'<span class="lang-vi">Chủ TK:</span><span class="lang-en">Account Holder:</span> '
            f'<strong>{e(cfg.account_name)}</strong></div>'
        )
    else:
        account_holder_html = ""

    # Runtime JSON config for index.html JS
    runtime_config = {
        "bankId": cfg.bank_id,
        "bankDisplayName": cfg.bank_display_name,
        "accountNo": cfg.account_no,
        "accountName": cfg.account_name,
        "ownerZalo": cfg.owner_zalo,
        "ownerEmail": cfg.owner_email,
        "vndPerUsd": cfg.vnd_per_usd,
        "offers": [
            {
                "slug": o.slug,
                "tier": o.tier,
                "nameVi": o.name_vi,
                "nameEn": o.name_en,
                "priceVnd": o.price_vnd,
                "depositVnd": o.deposit_vnd,
                "globalUsd": o.global_usd,
                "memo": o.memo,
            }
            for o in CANONICAL_OFFERS
        ],
    }

    js_index_app = r"""(function () {
  "use strict";
  if (typeof document === "undefined") return;

  var CFG = __STOREFRONT_CONFIG_JSON__;
  var CALC = window.AISCalc;
  var U = window.AISUtils;

  function approxUsd(vnd) {
    var rate = Number(CFG.vndPerUsd);
    if (!Number.isFinite(rate) || rate < 100 || rate > 1000000) rate = 25850;
    var usd = Number(vnd) / rate;
    if (!Number.isFinite(usd)) usd = 0;
    return (Math.round(usd * 10) / 10).toFixed(2);
  }

  function buildQrUrl(amountVnd, memo) {
    var bank = encodeURIComponent(CFG.bankId);
    var acct = encodeURIComponent(CFG.accountNo);
    var parts = [
      "amount=" + Math.max(0, Math.round(Number(amountVnd) || 0)),
      "addInfo=" + encodeURIComponent(memo)
    ];
    if (CFG.accountName) {
      parts.push("accountName=" + encodeURIComponent(CFG.accountName));
    }
    return "https://img.vietqr.io/image/" + bank + "-" + acct + "-compact2.png?" + parts.join("&");
  }

  // ---- Hero 2-Tab Quick Calculator (powered by exact shared AISCalc) ----
  function syncQuickPresetLabels() {
    var lang = U.getLang();
    var sel = document.getElementById("qc-preset");
    if (!sel) return;
    for (var i = 0; i < sel.options.length; i++) {
      var opt = sel.options[i];
      if (Object.prototype.hasOwnProperty.call(CALC.SHOPEE_PRESETS, opt.value)) {
        var pr = CALC.SHOPEE_PRESETS[opt.value];
        opt.textContent = lang === "en" ? pr.label_en : pr.label_vi;
      }
    }
  }

  function renderQuickShopee() {
    var presetKey = document.getElementById("qc-preset").value;
    var preset = Object.prototype.hasOwnProperty.call(CALC.SHOPEE_PRESETS, presetKey)
      ? CALC.SHOPEE_PRESETS[presetKey]
      : CALC.SHOPEE_PRESETS.shopee_xtra;
    var res = CALC.calcShopeeOrder({
      price: document.getElementById("qc-price").value,
      cogs: document.getElementById("qc-cogs").value,
      platform_fee_pct: preset.platform_fee_pct,
      fixed_order_fee: preset.fixed_order_fee,
      tax_withhold_pct: preset.tax_withhold_pct,
      affiliate_pct: preset.affiliate_pct,
      ads_per_order: document.getElementById("qc-ads").value,
      voucher_shop: 10000,
      pack_cost: 6000,
      return_rate_pct: 8,
      reverse_ship_cost: 20000,
      damaged_return_pct: 15
    });
    var lang = U.getLang();
    var isBreakEven = Math.abs(res.expected_profit) < 1e-9;
    var pEl = document.getElementById("qc-profit-out");
    pEl.textContent = U.fmtVnd(res.expected_profit);
    pEl.className = "kpi-val tnum " + (res.expected_profit >= -1e-9 ? "val-pos" : "val-neg");
    document.getElementById("qc-margin-out").textContent = (isBreakEven ? 0 : res.expected_margin_pct).toFixed(1) + "%";
    document.getElementById("qc-roas-out").textContent = res.break_even_roas_display;

    var badge = document.getElementById("qc-health-badge");
    if (res.expected_profit < -1e-9) {
      badge.className = "health-badge bad";
      badge.textContent = lang === "en" ? "Unprofitable — adjust price/ads!" : "Cảnh báo: Đang bán lỗ mỗi đơn!";
    } else if (isBreakEven) {
      badge.className = "health-badge warn";
      badge.textContent = lang === "en" ? "Break-even (0%) — raise price or cut costs" : "Hòa vốn (0%) — cần tối ưu giá hoặc chi phí";
    } else if (res.expected_margin_pct < 12) {
      badge.className = "health-badge warn";
      badge.textContent = lang === "en" ? "Thin margin (<12%) — watch returns" : "Biên lãi mỏng (<12%) — cẩn thận hoàn hàng";
    } else {
      badge.className = "health-badge good";
      badge.textContent = lang === "en" ? "Healthy margin (>=12%)" : "Biên lãi an toàn (>=12%)";
    }
  }

  function renderQuickHkd() {
    var plat = Number(document.getElementById("qc-hkd-plat").value) || 0;
    var direct = Number(document.getElementById("qc-hkd-direct").value) || 0;
    var res = CALC.calcHkdTax2026({
      shopee: plat,
      tiktok: 0,
      fb_zalo: direct,
      offline: 0,
      sector: "goods"
    });
    var lang = U.getLang();
    var statusEl = document.getElementById("qc-hkd-status");
    var mainLbl = document.getElementById("qc-hkd-main-lbl");
    var mainVal = document.getElementById("qc-hkd-main-val");
    var subVal = document.getElementById("qc-hkd-sub-val");
    if (res.is_exempt) {
      statusEl.className = "health-badge good";
      statusEl.textContent = lang === "en"
        ? "EXEMPT VAT & PIT (<= 1B VND) · Book: " + res.accounting_book
        : "MIỄN THUẾ GTGT & TNCN (<= 1 tỷ) · Sổ: " + res.accounting_book;
      mainLbl.textContent =
        lang === "en" ? "Est. 1.5% Platform Refund" : "Ước tính hoàn thuế sàn 1.5%";
      mainVal.textContent = U.fmtVnd(res.estimated_refund);
      mainVal.className = "kpi-val val-pos tnum";
      subVal.textContent =
        (lang === "en" ? "Headroom to 1B: " : "Còn cách ngưỡng 1 tỷ: ") + U.fmtVnd(res.distance_to_1b);
    } else {
      statusEl.className = "health-badge warn";
      statusEl.textContent = lang === "en"
        ? "TAXABLE (> 1B VND) · Book: " + res.accounting_book
        : "CHỊU THUẾ (> 1 tỷ) · Sổ: " + res.accounting_book;
      if (res.pit_reduction_eligible) {
        mainLbl.textContent =
          lang === "en" ? "Est. Tax After 30% PIT Cut" : "Thuế ước tính (sau giảm 30% TNCN)";
        subVal.textContent =
          (lang === "en" ? "30% PIT cut saved: " : "Giảm 30% TNCN: ") + U.fmtVnd(res.pit_reduction_amount);
      } else {
        mainLbl.textContent =
          lang === "en" ? "Est. Annual Tax (>10B — No 30% PIT Cut)" : "Thuế ước tính (>10 tỷ — không giảm 30% TNCN)";
        subVal.textContent =
          lang === "en" ? "Revenue > 10B VND: not eligible for 30% PIT cut" : "Doanh thu > 10 tỷ: không thuộc diện giảm 30% TNCN";
      }
      mainVal.textContent = U.fmtVnd(res.total_tax_payable);
      mainVal.className = "kpi-val val-neg tnum";
    }
  }

  function setupQuickCalc() {
    var tabBtns = document.querySelectorAll("[data-qc-tab]");
    for (var i = 0; i < tabBtns.length; i++) {
      tabBtns[i].addEventListener("click", function () {
        var target = this.getAttribute("data-qc-tab");
        for (var j = 0; j < tabBtns.length; j++) {
          tabBtns[j].setAttribute("aria-selected", tabBtns[j] === this ? "true" : "false");
        }
        document.getElementById("qc-panel-shopee").hidden = target !== "shopee";
        document.getElementById("qc-panel-hkd").hidden = target !== "hkd";
        U.trackEvent("quick_calc", { tab: target });
      });
    }
    var shopeeIds = ["qc-price", "qc-cogs", "qc-preset", "qc-ads"];
    for (var s = 0; s < shopeeIds.length; s++) {
      document.getElementById(shopeeIds[s]).addEventListener("input", renderQuickShopee);
      document.getElementById(shopeeIds[s]).addEventListener("change", renderQuickShopee);
    }
    var hkdIds = ["qc-hkd-plat", "qc-hkd-direct"];
    for (var h = 0; h < hkdIds.length; h++) {
      document.getElementById(hkdIds[h]).addEventListener("input", renderQuickHkd);
      document.getElementById(hkdIds[h]).addEventListener("change", renderQuickHkd);
    }
    syncQuickPresetLabels();
    renderQuickShopee();
    renderQuickHkd();
  }

  // ---- Checkout Workbench (VietQR + Deposit Toggle + Order ID + 1-Tap Copy) ----
  var activeOffer = CFG.offers[0];
  var depositMode = false;

  function getOrderId(offer) {
    var tag = offer.memo.replace(/^AIS\s+/i, "").replace(/[^A-Z0-9]/gi, "").toUpperCase();
    var key = "ais_oid_" + offer.slug;
    try {
      var saved = sessionStorage.getItem(key);
      if (saved) return saved;
    } catch (_) {}
    var alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789";
    var suffix = "";
    for (var i = 0; i < 4; i++) {
      suffix += alphabet.charAt(Math.floor(Math.random() * alphabet.length));
    }
    var oid = "AIS-" + tag + "-" + suffix;
    try { sessionStorage.setItem(key, oid); } catch (_) {}
    return oid;
  }

  function renderCheckout() {
    var lang = U.getLang();
    var hasDeposit = activeOffer.depositVnd !== null && activeOffer.depositVnd !== undefined;
    if (!hasDeposit) depositMode = false;

    var amountVnd = depositMode && hasDeposit ? activeOffer.depositVnd : activeOffer.priceVnd;
    var qrUrl = buildQrUrl(amountVnd, activeOffer.memo);
    var orderId = getOrderId(activeOffer);

    var pills = document.querySelectorAll("[data-checkout-pill]");
    for (var i = 0; i < pills.length; i++) {
      var isAct = pills[i].getAttribute("data-checkout-pill") === activeOffer.slug;
      pills[i].setAttribute("aria-pressed", isAct ? "true" : "false");
    }

    var depWrap = document.getElementById("checkout-deposit-wrap");
    depWrap.hidden = !hasDeposit;
    if (hasDeposit) {
      document.getElementById("btn-mode-deposit").setAttribute("aria-pressed", depositMode ? "true" : "false");
      document.getElementById("btn-mode-full").setAttribute("aria-pressed", !depositMode ? "true" : "false");
    }

    var qrImg = document.getElementById("checkout-qr-img");
    qrImg.src = qrUrl;
    qrImg.alt = "VietQR " + activeOffer.memo;

    document.getElementById("checkout-offer-title").textContent =
      lang === "en" ? activeOffer.nameEn : activeOffer.nameVi;
    document.getElementById("checkout-amount-display").textContent =
      U.fmtNumber(amountVnd) + (lang === "en" ? " VND (~$" : " VNĐ (~$") + approxUsd(amountVnd) + " USD)";
    document.getElementById("checkout-memo-code").textContent = activeOffer.memo;
    document.getElementById("checkout-order-id").textContent = orderId;

    var dlBtn = document.getElementById("checkout-download-qr");
    dlBtn.href = qrUrl;
    dlBtn.setAttribute("download", "vietqr-" + activeOffer.memo.replace(/\s+/g, "-") + ".png");

    var payLabelVi = depositMode ? "Cọc 50%" : "Thanh toán đủ";
    var payLabelEn = depositMode ? "50% Deposit" : "Full Payment";
    var subj = lang === "en"
      ? "[Order Confirmation " + orderId + "] " + activeOffer.nameEn
      : "[Xác nhận đơn " + orderId + "] " + activeOffer.nameVi;
    var body = lang === "en"
      ? "Hello Agent Income Studio,\n\nI have completed the VietQR transfer:\n- Order ID: " + orderId +
        "\n- Offer: " + activeOffer.nameEn + " (" + payLabelEn + ")" +
        "\n- Amount: " + U.fmtNumber(amountVnd) + " VND" +
        "\n- Transfer Memo: " + activeOffer.memo +
        "\n- Email/Zalo to receive files: \n\n(Screenshot of transfer receipt attached)"
      : "Xin chào Agent Income Studio,\n\nTôi đã chuyển khoản VietQR cho đơn hàng:\n- Mã đơn hàng (Order ID): " + orderId +
        "\n- Gói sản phẩm: " + activeOffer.nameVi + " (" + payLabelVi + ")" +
        "\n- Số tiền: " + U.fmtNumber(amountVnd) + " VNĐ" +
        "\n- Nội dung CK: " + activeOffer.memo +
        "\n- Email/Zalo nhận link tải Google Drive: \n\n(Đính kèm ảnh chụp màn hình biên lai chuyển khoản)";
    document.getElementById("checkout-email-btn").href =
      "mailto:" + CFG.ownerEmail + "?subject=" + encodeURIComponent(subj) + "&body=" + encodeURIComponent(body);
  }

  function setupCheckout() {
    var pills = document.querySelectorAll("[data-checkout-pill]");
    for (var i = 0; i < pills.length; i++) {
      pills[i].addEventListener("click", function () {
        var slug = this.getAttribute("data-checkout-pill");
        for (var k = 0; k < CFG.offers.length; k++) {
          if (CFG.offers[k].slug === slug) {
            activeOffer = CFG.offers[k];
            depositMode = activeOffer.depositVnd !== null;
            break;
          }
        }
        renderCheckout();
        U.trackEvent("checkout_open", { slug: slug, deposit: depositMode });
      });
    }

    var offerBtns = document.querySelectorAll("[data-select-offer]");
    for (var b = 0; b < offerBtns.length; b++) {
      offerBtns[b].addEventListener("click", function () {
        var slug = this.getAttribute("data-select-offer");
        var dep = this.getAttribute("data-deposit") === "1";
        for (var k = 0; k < CFG.offers.length; k++) {
          if (CFG.offers[k].slug === slug) {
            activeOffer = CFG.offers[k];
            depositMode = dep && activeOffer.depositVnd !== null;
            break;
          }
        }
        renderCheckout();
        U.trackEvent("checkout_open", { slug: slug, deposit: depositMode });
        var sec = document.getElementById("checkout");
        if (sec && sec.scrollIntoView) sec.scrollIntoView({ behavior: "smooth", block: "start" });
      });
    }

    document.getElementById("btn-mode-deposit").addEventListener("click", function () {
      depositMode = true;
      renderCheckout();
    });
    document.getElementById("btn-mode-full").addEventListener("click", function () {
      depositMode = false;
      renderCheckout();
    });

    document.getElementById("btn-copy-stk").addEventListener("click", function () {
      U.copyTextSafe(CFG.accountNo, "Đã sao chép STK: " + CFG.accountNo, "Copied Account No: " + CFG.accountNo);
      U.trackEvent("copy_stk", { slug: activeOffer.slug });
    });
    document.getElementById("btn-copy-memo").addEventListener("click", function () {
      U.copyTextSafe(activeOffer.memo, "Đã sao chép nội dung CK: " + activeOffer.memo, "Copied Memo: " + activeOffer.memo);
      U.trackEvent("copy_memo", { slug: activeOffer.slug });
    });
    document.getElementById("btn-copy-amount").addEventListener("click", function () {
      var amt = depositMode && activeOffer.depositVnd ? activeOffer.depositVnd : activeOffer.priceVnd;
      U.copyTextSafe(String(amt), "Đã sao chép số tiền: " + amt, "Copied Amount: " + amt);
      U.trackEvent("copy_amount", { slug: activeOffer.slug, amount: amt });
    });

    var dlBtn = document.getElementById("checkout-download-qr");
    dlBtn.addEventListener("click", function (ev) {
      U.trackEvent("qr_download", { slug: activeOffer.slug });
      if (typeof fetch !== "function" || typeof Blob === "undefined") return;
      var url = dlBtn.href;
      var fname = dlBtn.getAttribute("download") || "vietqr.png";
      ev.preventDefault();
      fetch(url)
        .then(function (r) {
          if (!r.ok) throw new Error("http");
          return r.blob();
        })
        .then(function (blob) {
          var objUrl = URL.createObjectURL(blob);
          var a = document.createElement("a");
          a.href = objUrl;
          a.download = fname;
          document.body.appendChild(a);
          a.click();
          document.body.removeChild(a);
          setTimeout(function () { URL.revokeObjectURL(objUrl); }, 1500);
        })
        .catch(function () {
          window.open(url, "_blank", "noopener,noreferrer");
        });
    });

    var faqItems = document.querySelectorAll("details.faq-item");
    for (var f = 0; f < faqItems.length; f++) {
      faqItems[f].addEventListener("toggle", function () {
        if (this.open) U.trackEvent("faq_toggle", { id: this.id || "faq" });
      });
    }

    renderCheckout();
  }

  // ---- Privacy-Safe Local Stats Diagnostics Panel (?stats=1) ----
  function setupStatsPanel() {
    var params = new URLSearchParams(window.location.search);
    if (params.get("stats") !== "1") return;
    var panel = document.getElementById("ais-stats-panel");
    if (!panel) return;
    panel.hidden = false;

    function refreshStats() {
      var st = U.readFunnelStore();
      document.getElementById("ais-stats-pre").textContent = JSON.stringify(st, null, 2);
    }
    refreshStats();

    document.getElementById("btn-stats-export").addEventListener("click", function () {
      var st = U.readFunnelStore();
      U.copyTextSafe(JSON.stringify(st, null, 2), "Đã sao chép JSON thống kê!", "Copied stats JSON!");
    });
    document.getElementById("btn-stats-reset").addEventListener("click", function () {
      U.saveFunnelStore({ utm: {}, counts: {}, events: [] });
      refreshStats();
      U.showToast(U.getLang() === "en" ? "Local telemetry reset." : "Đã xóa thống kê cục bộ.");
    });
  }

  function init() {
    setupQuickCalc();
    setupCheckout();
    setupStatsPanel();
    document.addEventListener("ais:langchange", function () {
      syncQuickPresetLabels();
      renderQuickShopee();
      renderQuickHkd();
      renderCheckout();
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();""".replace("__STOREFRONT_CONFIG_JSON__", _safe_json_for_script(runtime_config))

    css_index_extra = r"""
    .hero {
      background: linear-gradient(135deg, #0b1120 0%, #172554 55%, #1e1b4b 100%);
      color: var(--hero-ink);
      padding: 40px 0 48px;
    }
    .hero-grid {
      display: grid;
      grid-template-columns: minmax(0, 1.08fr) minmax(0, 0.92fr);
      gap: 28px;
      align-items: start;
    }
    .hero-grid > * { min-width: 0; }
    @media (max-width: 940px) { .hero-grid { grid-template-columns: minmax(0, 1fr); } }
    .hero-badge {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      background: rgba(16, 185, 129, 0.16);
      border: 1px solid rgba(52, 211, 153, 0.45);
      color: #a7f3d0;
      padding: 6px 12px;
      border-radius: 999px;
      font-size: 12.5px;
      font-weight: 700;
      margin-bottom: 14px;
    }
    .hero h1 {
      margin: 0 0 14px;
      font-size: clamp(26px, 3.8vw, 40px);
      line-height: 1.18;
      letter-spacing: -0.02em;
    }
    .hero-lead { color: var(--hero-muted); font-size: 16px; margin: 0 0 20px; max-width: 60ch; }
    .hero-ctas { display: flex; gap: 10px; flex-wrap: wrap; margin-bottom: 20px; }
    .trust-pills { display: flex; gap: 8px; flex-wrap: wrap; }
    .trust-pills span {
      background: rgba(255, 255, 255, 0.08);
      border: 1px solid rgba(255, 255, 255, 0.14);
      color: #e2e8f0;
      font-size: 12.5px;
      font-weight: 600;
      padding: 5px 10px;
      border-radius: 8px;
    }
    .quick-calc-card {
      background: #ffffff;
      color: var(--ink);
      border-radius: var(--radius-lg);
      padding: 20px;
      box-shadow: 0 20px 44px rgba(2, 6, 23, 0.35);
      border: 1px solid rgba(255, 255, 255, 0.15);
    }
    .qc-tabs {
      display: grid;
      grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
      gap: 6px;
      background: var(--surface-alt);
      padding: 4px;
      border-radius: 12px;
      margin-bottom: 14px;
    }
    .qc-tabs button {
      border: 0;
      background: transparent;
      color: var(--muted);
      font-weight: 700;
      font-size: 13px;
      min-height: 44px;
      border-radius: 9px;
      cursor: pointer;
      padding: 6px 8px;
    }
    .qc-tabs button[aria-selected="true"] {
      background: var(--primary);
      color: #ffffff;
    }
    .qc-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(min(100%, 170px), 1fr));
      gap: 10px;
      margin-bottom: 12px;
    }
    .field label {
      display: block;
      font-size: 12px;
      font-weight: 700;
      color: var(--muted);
      margin-bottom: 4px;
    }
    .field input, .field select {
      width: 100%;
      padding: 9px 10px;
      border: 1px solid var(--border-strong);
      border-radius: 9px;
      background: #ffffff;
      color: var(--ink);
    }
    .qc-kpis {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 8px;
      margin: 12px 0 10px;
    }
    .kpi-box {
      background: var(--surface-alt);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 10px 8px;
      text-align: center;
    }
    .kpi-lbl { font-size: 11px; font-weight: 700; color: var(--muted); }
    .kpi-val { font-size: 16px; font-weight: 800; margin-top: 2px; }
    .val-pos { color: var(--emerald); }
    .val-neg { color: var(--danger); }
    .health-badge {
      display: block;
      text-align: center;
      font-size: 12.5px;
      font-weight: 700;
      padding: 7px 10px;
      border-radius: 8px;
      margin-bottom: 10px;
    }
    .health-badge.good { background: var(--emerald-soft); color: var(--emerald); }
    .health-badge.warn { background: var(--amber-soft); color: var(--amber); }
    .health-badge.bad { background: var(--danger-soft); color: var(--danger); }
    .qc-note { font-size: 11.5px; color: var(--muted); margin: 0 0 10px; }
    .qc-links { display: flex; gap: 8px; flex-wrap: wrap; margin-top: 10px; }
    .section { padding: 52px 0; }
    .section-alt { background: var(--surface); border-top: 1px solid var(--border); border-bottom: 1px solid var(--border); }
    .sec-head { max-width: 740px; margin: 0 auto 28px; text-align: center; }
    .sec-head h2 { margin: 0 0 8px; font-size: clamp(22px, 3vw, 30px); letter-spacing: -0.02em; }
    .sec-head p { margin: 0; color: var(--muted); font-size: 15px; }
    .cards-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(min(100%, 280px), 1fr));
      gap: 20px;
    }
    .tool-card, .guide-card, .offer-card, .trust-card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius-lg);
      padding: 22px;
      box-shadow: var(--shadow-sm);
      display: flex;
      flex-direction: column;
    }
    .tool-preview { margin-bottom: 14px; }
    .pill-free {
      align-self: flex-start;
      background: var(--emerald-soft);
      color: var(--emerald);
      font-size: 11.5px;
      font-weight: 800;
      padding: 4px 10px;
      border-radius: 999px;
      margin-bottom: 10px;
    }
    .pill-guide {
      align-self: flex-start;
      background: var(--primary-soft);
      color: var(--primary);
      font-size: 11.5px;
      font-weight: 800;
      padding: 4px 10px;
      border-radius: 999px;
      margin-bottom: 10px;
    }
    .tool-card h3, .guide-card h3, .offer-card h3 { margin: 0 0 8px; font-size: 19px; line-height: 1.3; }
    .card-desc { margin: 0 0 12px; color: var(--muted); font-size: 14px; }
    .feat-list { margin: 0 0 16px; padding-left: 18px; color: var(--ink); font-size: 13.5px; flex: 1; }
    .feat-list li { margin-bottom: 6px; }
    .fx-banner {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      background: var(--primary-soft);
      color: var(--primary);
      border: 1px solid #c7d2fe;
      padding: 7px 14px;
      border-radius: 999px;
      font-size: 13px;
      font-weight: 700;
      margin-top: 12px;
    }
    .tier-label {
      font-size: 14px;
      font-weight: 800;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      color: var(--primary);
      margin: 28px 0 12px;
    }
    .offer-hero {
      border: 2px solid var(--primary);
      background: linear-gradient(180deg, #ffffff 0%, #f5f3ff 100%);
      box-shadow: var(--shadow);
    }
    .offer-badge {
      align-self: flex-start;
      background: var(--primary-soft);
      color: var(--primary);
      font-size: 11.5px;
      font-weight: 800;
      padding: 5px 11px;
      border-radius: 999px;
      margin-bottom: 10px;
    }
    .offer-hero .offer-badge { background: var(--primary); color: #ffffff; }
    .price-row { display: flex; align-items: baseline; gap: 10px; flex-wrap: wrap; margin: 6px 0 10px; }
    .price-vnd { font-size: 28px; font-weight: 900; color: var(--primary); }
    .price-usd { font-size: 13px; font-weight: 600; color: var(--muted); }
    .deposit-pill {
      background: var(--amber-soft);
      border: 1px solid #fde68a;
      color: #92400e;
      font-size: 12.5px;
      padding: 8px 10px;
      border-radius: 9px;
      margin-bottom: 10px;
    }
    .memo-chip { font-size: 12.5px; color: var(--muted); margin-bottom: 12px; }
    .memo-chip code {
      background: var(--surface-alt);
      border: 1px solid var(--border);
      padding: 2px 7px;
      border-radius: 6px;
      color: var(--ink);
      font-weight: 700;
    }
    .deliver-note {
      font-size: 12.5px;
      color: var(--emerald);
      font-weight: 600;
      background: var(--emerald-soft);
      padding: 8px 10px;
      border-radius: 8px;
      margin-bottom: 14px;
    }
    .offer-btn-row { display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 10px; }
    .usd-cta-row { display: flex; gap: 8px; flex-wrap: wrap; }
    .table-scroll { overflow-x: auto; -webkit-overflow-scrolling: touch; }
    .compare-table {
      width: 100%;
      min-width: 680px;
      border-collapse: collapse;
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      overflow: hidden;
      font-size: 13.5px;
    }
    .compare-table th, .compare-table td {
      padding: 12px 14px;
      border-bottom: 1px solid var(--border);
      text-align: left;
      vertical-align: top;
    }
    .compare-table thead th { background: var(--surface-alt); font-weight: 800; }
    .compare-table .col-hero { background: #eef2ff; }
    .checkout-shell {
      background: var(--surface);
      border: 2px solid var(--primary);
      border-radius: var(--radius-lg);
      padding: 24px;
      box-shadow: var(--shadow);
    }
    .pill-row { display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 18px; }
    .pill-btn {
      min-height: 44px;
      padding: 8px 13px;
      border-radius: 999px;
      border: 1px solid var(--border-strong);
      background: var(--surface-alt);
      color: var(--ink);
      font-weight: 700;
      font-size: 12.5px;
      cursor: pointer;
    }
    .pill-btn[aria-pressed="true"] {
      background: var(--primary);
      border-color: var(--primary);
      color: #ffffff;
    }
    .checkout-grid {
      display: grid;
      grid-template-columns: minmax(240px, 310px) minmax(0, 1fr);
      gap: 24px;
      align-items: start;
    }
    .checkout-grid > * { min-width: 0; }
    @media (max-width: 780px) { .checkout-grid { grid-template-columns: minmax(0, 1fr); } }
    .vietqr-frame {
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      background: #ffffff;
      border: 1px solid var(--border-strong);
      border-radius: var(--radius);
      padding: 14px;
    }
    .vietqr-img {
      display: block;
      width: min(100%, 270px);
      min-width: 220px;
      max-width: 300px;
      height: auto;
      aspect-ratio: 540 / 640;
      object-fit: contain;
      border-radius: 8px;
      background: #ffffff;
    }
    .checkout-details h3 { margin: 0 0 8px; font-size: 20px; }
    .bank-box {
      background: var(--surface-alt);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 14px;
      margin: 12px 0;
    }
    .bank-line { font-size: 14.5px; margin-bottom: 6px; }
    .bank-line:last-child { margin-bottom: 0; }
    .verify-note {
      background: var(--emerald-soft);
      border: 1px solid #a7f3d0;
      color: #065f46;
      border-radius: 10px;
      padding: 10px 12px;
      font-size: 12.5px;
      margin: 10px 0 14px;
    }
    .copy-row { display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 14px; }
    .confirm-row { display: flex; gap: 10px; flex-wrap: wrap; }
    .deposit-toggle { display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 12px; }
    .faq-list { max-width: 820px; margin: 0 auto; display: grid; gap: 10px; }
    details.faq-item {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 4px 16px;
    }
    details.faq-item summary {
      cursor: pointer;
      font-weight: 700;
      font-size: 15px;
      min-height: 48px;
      display: flex;
      align-items: center;
      list-style: none;
    }
    details.faq-item summary::-webkit-details-marker { display: none; }
    details.faq-item summary::after { content: "+"; margin-left: auto; font-size: 20px; color: var(--primary); }
    details.faq-item[open] summary::after { content: "−"; }
    details.faq-item p { margin: 0 0 14px; color: var(--muted); font-size: 14px; }
    .stats-panel {
      background: #0f172a;
      color: #e2e8f0;
      border-radius: var(--radius);
      padding: 20px;
      margin: 24px auto;
    }
    .stats-panel pre {
      background: #1e293b;
      padding: 12px;
      border-radius: 10px;
      overflow-x: auto;
      font-size: 12px;
      max-height: 280px;
    }
    footer.site-footer {
      background: #0f172a;
      color: #cbd5e1;
      padding: 36px 0;
      font-size: 13.5px;
    }
    footer.site-footer a { color: #93c5fd; }
    .footer-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(min(100%, 240px), 1fr));
      gap: 20px;
      margin-bottom: 20px;
    }
"""

    guide_nav_html = (
        '\n        <a href="#guides"><span class="lang-vi">Hướng dẫn 2026</span>'
        '<span class="lang-en">2026 Guides</span></a>'
        if guides
        else ""
    )

    guide_cards_parts: list[str] = []
    for guide in guides:
        bullets_vi_html = "".join(f"<li>{e(item)}</li>" for item in guide.bullets_vi)
        bullets_en_html = "".join(f"<li>{e(item)}</li>" for item in guide.bullets_en)
        guide_cards_parts.append(
            f"""          <article class="guide-card" id="guide-{e(guide.slug)}">
            <span class="pill-guide"><span class="lang-vi">{e(guide.badge_vi)}</span><span class="lang-en">{e(guide.badge_en)}</span></span>
            <h3>
              <span class="lang-vi">{e(guide.title_vi)}</span>
              <span class="lang-en">{e(guide.title_en)}</span>
            </h3>
            <p class="card-desc">
              <span class="lang-vi">{e(guide.summary_vi)}</span>
              <span class="lang-en">{e(guide.summary_en)}</span>
            </p>
            <ul class="feat-list lang-vi">{bullets_vi_html}</ul>
            <ul class="feat-list lang-en">{bullets_en_html}</ul>
            <a class="btn btn-primary" href="{e(guide.rel_path)}" data-track="guide_open" data-track-meta="{e(guide.slug)}">
              <span class="lang-vi">{e(guide.cta_vi)} →</span>
              <span class="lang-en">{e(guide.cta_en)} →</span>
            </a>
          </article>"""
        )

    guides_section_html = (
        f"""
    <section id="guides" class="section">
      <div class="container">
        <div class="sec-head">
          <h2>
            <span class="lang-vi">Hướng dẫn chi tiết 2026 — Thuế HKD, Phí Sàn &amp; Hợp Đồng Freelance</span>
            <span class="lang-en">In-Depth 2026 Guides — HKD Tax, Platform Fees &amp; Freelance Contracts</span>
          </h2>
          <p>
            <span class="lang-vi">3 bài hướng dẫn thực chiến kèm ví dụ tính toán minh bạch, FAQ chuẩn hóa và liên kết mở ngay công cụ miễn phí.</span>
            <span class="lang-en">3 practical Vietnamese deep-dive guides with worked 2026 math examples, structured FAQs, and direct links to our free calculators.</span>
          </p>
        </div>
        <div class="cards-grid">
{chr(10).join(guide_cards_parts)}
        </div>
      </div>
    </section>"""
        if guides
        else ""
    )

    footer_guides_links_html = "\n            ".join(
        f'<a href="{e(guide.rel_path)}" data-track="guide_open" data-track-meta="footer_{e(guide.slug)}">'
        f'<span class="lang-vi">{e(guide.title_vi)}</span>'
        f'<span class="lang-en">{e(guide.title_en)}</span></a>'
        for guide in guides
    )
    footer_guides_col_html = (
        f"""
        <div>
          <strong style="color:#ffffff;"><span class="lang-vi">Hướng dẫn chi tiết 2026</span><span class="lang-en">In-Depth 2026 Guides</span></strong>
          <div style="margin-top:8px;display:grid;gap:6px;">
            {footer_guides_links_html}
          </div>
        </div>"""
        if guides
        else ""
    )

    return f"""<!DOCTYPE html>
<html lang="vi" data-lang="vi">
<head>
{head_seo}
  <style>
{CSS_SHARED_BASE}
{css_index_extra}
  </style>
</head>
<body>
  <header class="site-nav">
    <div class="container nav-inner">
      <a class="brand" href="#hero">
        {_render_brand_logo_svg()}
        <span>Agent Income Studio</span>
      </a>
      <nav class="nav-links" aria-label="Main Navigation">
        <a href="#free-tools"><span class="lang-vi">Công cụ miễn phí</span><span class="lang-en">Free Tools</span></a>{guide_nav_html}
        <a href="#pricing"><span class="lang-vi">Bảng giá</span><span class="lang-en">Pricing</span></a>
        <a href="#compare"><span class="lang-vi">So sánh</span><span class="lang-en">Compare</span></a>
        <a href="#checkout">VietQR</a>
        <a href="#faq">FAQ</a>
      </nav>
      <div class="nav-actions">
        <div class="lang-toggle" role="group" aria-label="Language Switch">
          <button type="button" id="btn-lang-vi" aria-pressed="true">VI</button>
          <button type="button" id="btn-lang-en" aria-pressed="false">EN</button>
        </div>
        <a class="btn btn-primary btn-sm" href="#offer-combo-tong-ket-2026">
          <span class="lang-vi">Combo 249k</span><span class="lang-en">249k Bundle</span>
        </a>
      </div>
    </div>
  </header>

  <main>
    <section id="hero" class="hero">
      <div class="container hero-grid">
        <div>
          <div class="hero-badge">
            <span class="lang-vi">⚡ 2026–2027 · Bỏ thuế khoán · Ngưỡng 1 tỷ NĐ 68/141/2026 · Tết Đinh Mùi</span>
            <span class="lang-en">⚡ 2026–2027 · Vietnam 1B HKD Tax, Shopee/TikTok Margin &amp; Offline VietQR Hub</span>
          </div>
          <h1>
            <span class="lang-vi">Bộ Công Cụ Tính Lãi Shopee/TikTok, Thuế HKD 1 Tỷ &amp; Hóa Đơn VietQR Chạy 100% Cục Bộ</span>
            <span class="lang-en">Local-First Shopee/TikTok Margin, Vietnam 1B HKD Tax &amp; VietQR Invoice Toolkit</span>
          </h1>
          <p class="hero-lead">
            <span class="lang-vi">Dùng ngay <strong>3 công cụ trình duyệt miễn phí không cần đăng nhập</strong> trước khi mua. Khi cần quản trị đa SKU, file Excel/Google Sheets sổ S1a/S2a-HKD (TT 152/2025) và App Pro offline trọn đời — nâng cấp chỉ từ 99.000đ qua VietQR 0% phí.</span>
            <span class="lang-en">Start with <strong>3 genuine zero-login browser tools</strong> for free. Upgrade to white-label Offline Pro HTML apps, formula-driven Excel/Google Sheets S1a/S2a-HKD workbooks, or 24h custom setup anytime — zero monthly subscriptions.</span>
          </p>
          <div class="hero-ctas">
            <a class="btn btn-emerald" href="#free-tools">
              <span class="lang-vi">Dùng 3 công cụ miễn phí →</span>
              <span class="lang-en">Try 3 Free Live Tools →</span>
            </a>
            <a class="btn btn-ghost-dark" href="#offer-combo-tong-ket-2026">
              <span class="lang-vi">Xem Combo Tổng Kết 2026 (249.000đ)</span>
              <span class="lang-en">View 2026 Hero Bundle (249k VND)</span>
            </a>
          </div>
          <div class="trust-pills">
            <span><span class="lang-vi">🔒 100% cục bộ · Không thu thập dữ liệu</span><span class="lang-en">🔒 100% Local-First Privacy</span></span>
            <span><span class="lang-vi">💸 Thanh toán 1 lần · Không thuê bao</span><span class="lang-en">💸 One-Time Payment</span></span>
            <span><span class="lang-vi">🛡️ Hoàn tiền 100% trong 7 ngày</span><span class="lang-en">🛡️ 7-Day 100% Refund</span></span>
          </div>
        </div>

        <aside id="quick-calc" class="quick-calc-card" aria-label="Quick 2026 Calculator">
          <div class="qc-tabs" role="tablist">
            <button type="button" role="tab" data-qc-tab="shopee" aria-selected="true">
              <span class="lang-vi">Tính nhanh lãi Shopee</span><span class="lang-en">Quick Shopee Profit</span>
            </button>
            <button type="button" role="tab" data-qc-tab="hkd" aria-selected="false">
              <span class="lang-vi">Kiểm tra ngưỡng 1 tỷ HKD</span><span class="lang-en">Quick 1B HKD Check</span>
            </button>
          </div>

          <div id="qc-panel-shopee">
            <div class="qc-grid">
              <div class="field">
                <label for="qc-price"><span class="lang-vi">Giá bán (VNĐ)</span><span class="lang-en">Selling Price (VND)</span></label>
                <input id="qc-price" type="number" min="0" step="1000" value="250000" />
              </div>
              <div class="field">
                <label for="qc-cogs"><span class="lang-vi">Giá vốn COGS (VNĐ)</span><span class="lang-en">Unit COGS (VND)</span></label>
                <input id="qc-cogs" type="number" min="0" step="1000" value="90000" />
              </div>
              <div class="field">
                <label for="qc-preset"><span class="lang-vi">Cấu hình phí sàn 2026</span><span class="lang-en">2026 Platform Preset</span></label>
                <select id="qc-preset">
                  <option value="shopee_standard">Shopee Thường (~19.5%)</option>
                  <option value="shopee_xtra" selected>Shopee Xtra (~24.5%)</option>
                  <option value="shopee_mall">Shopee Mall + Aff (~28.5%)</option>
                  <option value="tiktok_standard">TikTok Shop (~21.0%)</option>
                  <option value="tiktok_affiliate">TikTok + KOC (~29.0%)</option>
                </select>
              </div>
              <div class="field">
                <label for="qc-ads"><span class="lang-vi">Chi phí Ads/đơn (VNĐ)</span><span class="lang-en">Ads Cost/Order (VND)</span></label>
                <input id="qc-ads" type="number" min="0" step="1000" value="25000" />
              </div>
            </div>
            <p class="qc-note">
              <span class="lang-vi">Mặc định nhanh: Voucher shop 10k · Đóng gói 6k · Hoàn hàng 8% (ship hoàn 20k, hư hỏng 15%) · Thuế sàn 1.5%.</span>
              <span class="lang-en">Quick defaults: 10k shop voucher · 6k packing · 8% return (20k reverse ship, 15% damage) · 1.5% platform tax.</span>
            </p>
            <div class="qc-kpis">
              <div class="kpi-box">
                <div class="kpi-lbl"><span class="lang-vi">Lãi kỳ vọng/đơn</span><span class="lang-en">Exp. Profit/Order</span></div>
                <div id="qc-profit-out" class="kpi-val tnum">--</div>
              </div>
              <div class="kpi-box">
                <div class="kpi-lbl"><span class="lang-vi">Biên lãi ròng</span><span class="lang-en">Net Margin</span></div>
                <div id="qc-margin-out" class="kpi-val tnum">--</div>
              </div>
              <div class="kpi-box">
                <div class="kpi-lbl"><span class="lang-vi">ROAS Hòa Vốn</span><span class="lang-en">Break-Even ROAS</span></div>
                <div id="qc-roas-out" class="kpi-val tnum">--</div>
              </div>
            </div>
            <div id="qc-health-badge" class="health-badge good">--</div>
          </div>

          <div id="qc-panel-hkd" hidden>
            <div class="qc-grid">
              <div class="field">
                <label for="qc-hkd-plat"><span class="lang-vi">Doanh thu Sàn Shopee+TikTok/năm</span><span class="lang-en">Annual Shopee+TikTok Rev</span></label>
                <input id="qc-hkd-plat" type="number" min="0" step="10000000" value="800000000" />
              </div>
              <div class="field">
                <label for="qc-hkd-direct"><span class="lang-vi">Doanh thu FB/Zalo/Offline/năm</span><span class="lang-en">Annual FB/Zalo/Offline Rev</span></label>
                <input id="qc-hkd-direct" type="number" min="0" step="10000000" value="150000000" />
              </div>
            </div>
            <div id="qc-hkd-status" class="health-badge good">--</div>
            <div class="kpi-box" style="margin-bottom:10px;">
              <div id="qc-hkd-main-lbl" class="kpi-lbl">--</div>
              <div id="qc-hkd-main-val" class="kpi-val val-pos tnum">--</div>
              <div id="qc-hkd-sub-val" class="qc-note" style="margin:4px 0 0;">--</div>
            </div>
          </div>

          <div class="disclaimer-box">
            <span class="lang-vi">⚠️ {e(TAX_DISCLAIMER_VI)}</span>
            <span class="lang-en">⚠️ {e(TAX_DISCLAIMER_EN)}</span>
          </div>

          <div class="qc-links">
            <a class="btn btn-primary btn-sm" href="tools/shopee-hkd-2026.html" data-track="tool_open" data-track-meta="hero_shopee_full">
              <span class="lang-vi">Mở bản đầy đủ (12 biến + TNCN 5 bậc) →</span>
              <span class="lang-en">Open Full 3-Tab Calculator →</span>
            </a>
            <a class="btn btn-outline btn-sm" href="tools/billcraft-lite.html" data-track="tool_open" data-track-meta="hero_billcraft">BillCraft Lite</a>
            <a class="btn btn-outline btn-sm" href="tools/scope-estimator.html" data-track="tool_open" data-track-meta="hero_scope">Scope Estimator</a>
          </div>
        </aside>
      </div>
    </section>

    <section id="free-tools" class="section">
      <div class="container">
        <div class="sec-head">
          <h2>
            <span class="lang-vi">3 Công Cụ Trình Duyệt Miễn Phí — Dùng Ngay Không Cần Tài Khoản</span>
            <span class="lang-en">3 Live Free Browser Tools — Zero Login, Zero Paywalls</span>
          </h2>
          <p>
            <span class="lang-vi">Mọi phép tính chạy trực tiếp trên trình duyệt của bạn, dữ liệu không bao giờ gửi về máy chủ.</span>
            <span class="lang-en">All calculations run 100% locally in your browser with zero server uploads or ads.</span>
          </p>
        </div>
        <div class="cards-grid">
{chr(10).join(tool_cards_html)}
        </div>
      </div>
    </section>

    <section id="pricing" class="section section-alt">
      <div class="container">
        <div class="sec-head">
          <h2>
            <span class="lang-vi">Bảng Giá Minh Bạch 3 Tầng — Thanh Toán 1 Lần Dùng Trọn Đời</span>
            <span class="lang-en">Transparent 3-Tier Offer Ladder — One-Time Payment, Lifetime Local Use</span>
          </h2>
          <p>
            <span class="lang-vi">Thanh toán VietQR 0% phí (nhận link Google Drive qua Zalo/Email) hoặc yêu cầu hóa đơn USD cho khách quốc tế.</span>
            <span class="lang-en">Instant 0%-fee VietQR in VND or USD checkout/invoice for international buyers.</span>
          </p>
          <div class="fx-banner tnum">
            <span class="lang-vi">Tỷ giá tham chiếu: 1 USD ≈ {fx_fmt} VNĐ</span>
            <span class="lang-en">Reference FX Rate: 1 USD ≈ {fx_fmt} VND</span>
          </div>
        </div>

        <div class="tier-label">
          <span class="lang-vi">Tầng 1 (Khuyên dùng) · Gói Chủ Lực Tổng Kết 2026 &amp; Tết 2027</span>
          <span class="lang-en">Tier 1 (Recommended) · 2026 Year-End &amp; Tet 2027 Hero Bundle</span>
        </div>
{hero_card_html}

        <div class="tier-label">
          <span class="lang-vi">Tầng 2 · Mua Lẻ Từng App Pro Offline (99.000 VNĐ / App)</span>
          <span class="lang-en">Tier 2 · Single Offline Pro Apps (99,000 VND Each)</span>
        </div>
        <div class="cards-grid">
{single_cards_html}
        </div>

        <div class="tier-label">
          <span class="lang-vi">Tầng 3 · Dịch Vụ Setup May Đo &amp; Tự Động Hóa Trong 24 Giờ (Cọc 50%)</span>
          <span class="lang-en">Tier 3 · Done-For-You 24h Custom Branded Setup (50% Deposit)</span>
        </div>
        <div class="cards-grid">
{service_cards_html}
        </div>
      </div>
    </section>

    <section id="compare" class="section">
      <div class="container">
        <div class="sec-head">
          <h2>
            <span class="lang-vi">So Sánh Chi Tiết: Free Lite vs App Lẻ 99k vs Combo 249k vs Setup 24h</span>
            <span class="lang-en">Feature Comparison: Free Lite vs 99k Pro vs 249k Bundle vs 24h Setup</span>
          </h2>
        </div>
        <div class="table-scroll">
          <table class="compare-table">
            <thead>
              <tr>
                <th><span class="lang-vi">Tính năng</span><span class="lang-en">Capability</span></th>
                <th><span class="lang-vi">Free Lite (0đ)</span><span class="lang-en">Free Lite ($0)</span></th>
                <th><span class="lang-vi">App Lẻ Pro (99k)</span><span class="lang-en">Single Pro (99k)</span></th>
                <th class="col-hero"><span class="lang-vi">★ Combo 2026 (249k)</span><span class="lang-en">★ Hero Combo (249k)</span></th>
                <th><span class="lang-vi">Setup 24h (590k–890k)</span><span class="lang-en">24h Setup (590k–890k)</span></th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td><strong><span class="lang-vi">Công cụ tính Shopee/HKD/TNCN 2026</span><span class="lang-en">2026 Shopee/HKD/PIT Calculators</span></strong></td>
                <td>✓ <span class="lang-vi">Bản web trực tuyến</span><span class="lang-en">Live web</span></td>
                <td>✓ <span class="lang-vi">1 App chọn lẻ</span><span class="lang-en">1 chosen app</span></td>
                <td class="col-hero"><strong>✓ <span class="lang-vi">Cả 3 App Pro Offline</span><span class="lang-en">All 3 Offline Pro Apps</span></strong></td>
                <td>✓ <span class="lang-vi">Cả 3 App + cài sẵn dữ liệu</span><span class="lang-en">All 3 + pre-configured</span></td>
              </tr>
              <tr>
                <td><strong><span class="lang-vi">Quản lý đa SKU + Nhập/Xuất CSV</span><span class="lang-en">Multi-SKU Catalog + CSV Export</span></strong></td>
                <td>—</td>
                <td>✓ (ShopMargin Pro)</td>
                <td class="col-hero"><strong>✓</strong></td>
                <td>✓</td>
              </tr>
              <tr>
                <td><strong><span class="lang-vi">Hóa đơn bỏ chữ ký Lite + Logo + VietQR Offline</span><span class="lang-en">White-Label Logo + Offline VietQR</span></strong></td>
                <td><span class="lang-vi">Có dòng BillCraft Lite</span><span class="lang-en">Lite footer</span></td>
                <td>✓ (BillCraft Pro)</td>
                <td class="col-hero"><strong>✓</strong></td>
                <td>✓ <span class="lang-vi">Gắn sẵn logo thương hiệu</span><span class="lang-en">Branded for you</span></td>
              </tr>
              <tr>
                <td><strong><span class="lang-vi">Hợp đồng SOW song ngữ đầy đủ + mẫu .md</span><span class="lang-en">Full Bilingual SOW + .md Templates</span></strong></td>
                <td><span class="lang-vi">Tóm tắt Scope</span><span class="lang-en">Scope summary</span></td>
                <td>✓ (Scope Shield Pro)</td>
                <td class="col-hero"><strong>✓</strong></td>
                <td>✓</td>
              </tr>
              <tr>
                <td><strong><span class="lang-vi">Excel/Sheets S1a/S2a-HKD &amp; Kế hoạch Tết 2027</span><span class="lang-en">Excel/Sheets S1a/S2a &amp; Tet 2027</span></strong></td>
                <td>—</td>
                <td>—</td>
                <td class="col-hero"><strong>✓ <span class="lang-vi">Công thức sống .xlsx</span><span class="lang-en">Live .xlsx formulas</span></strong></td>
                <td>✓ <span class="lang-vi">Tùy biến theo ngành hàng</span><span class="lang-en">Tailored to your shop</span></td>
              </tr>
              <tr>
                <td><strong><span class="lang-vi">Google Apps Script PDF → Drive → Gmail</span><span class="lang-en">Apps Script PDF → Drive → Gmail</span></strong></td>
                <td>—</td>
                <td>—</td>
                <td class="col-hero"><strong>✓ <span class="lang-vi">Kèm mã nguồn + hướng dẫn</span><span class="lang-en">Script + guide</span></strong></td>
                <td>✓ <span class="lang-vi">Triển khai chạy thực tế (890k)</span><span class="lang-en">Deployed live (890k)</span></td>
              </tr>
              <tr>
                <td><strong><span class="lang-vi">Hỗ trợ &amp; Bảo hành hoàn tiền 7 ngày</span><span class="lang-en">Support &amp; 7-Day Refund Guarantee</span></strong></td>
                <td><span class="lang-vi">Miễn phí</span><span class="lang-en">Free</span></td>
                <td>✓ <span class="lang-vi">7 ngày hoàn tiền</span><span class="lang-en">7-day refund</span></td>
                <td class="col-hero"><strong>✓ <span class="lang-vi">Hỗ trợ 7 ngày + update Q1/27</span><span class="lang-en">7d support + Q1/27 updates</span></strong></td>
                <td>✓ <span class="lang-vi">Bàn giao 24h + hỗ trợ 14 ngày</span><span class="lang-en">24h delivery + 14d support</span></td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </section>

    <section id="checkout" class="section section-alt">
      <div class="container">
        <div class="sec-head">
          <h2>
            <span class="lang-vi">Thanh Toán VietQR 1 Chạm — Quét Nhanh Trên Điện Thoại</span>
            <span class="lang-en">1-Tap Mobile-First VietQR Checkout</span>
          </h2>
          <p>
            <span class="lang-vi">Chọn gói sản phẩm bên dưới để tạo mã VietQR đúng số tiền và đúng nội dung chuyển khoản chuẩn không bị cắt chữ.</span>
            <span class="lang-en">Select an offer below to generate an un-squished VietQR with exact amount, untruncated transfer memo, and Order ID.</span>
          </p>
        </div>

        <div class="checkout-shell">
          <div class="pill-row" role="group" aria-label="Select Offer">
            {"".join(selector_pills_html)}
          </div>

          <div id="checkout-deposit-wrap" class="deposit-toggle" hidden>
            <button type="button" id="btn-mode-deposit" class="pill-btn" aria-pressed="false">
              <span class="lang-vi">Chuyển cọc trước 50%</span><span class="lang-en">Pay 50% Deposit</span>
            </button>
            <button type="button" id="btn-mode-full" class="pill-btn" aria-pressed="true">
              <span class="lang-vi">Thanh toán 100%</span><span class="lang-en">Pay 100% Full</span>
            </button>
          </div>

          <div class="checkout-grid">
            <div class="vietqr-frame">
              <img id="checkout-qr-img" class="vietqr-img" src="{e(default_qr_url)}" alt="VietQR {e(hero_offer.memo)}" width="270" height="320" loading="eager" />
              <div style="margin-top:10px;width:100%;display:flex;justify-content:center;">
                <a id="checkout-download-qr" class="btn btn-outline btn-sm" href="{e(default_qr_url)}" download="vietqr-AIS-COMBO2026.png" target="_blank" rel="noopener noreferrer">
                  <span class="lang-vi">⬇ Tải / Mở ảnh mã QR</span><span class="lang-en">⬇ Download / Open QR</span>
                </a>
              </div>
            </div>

            <div class="checkout-details">
              <h3 id="checkout-offer-title">{e(hero_offer.name_vi)}</h3>
              <div class="bank-box tnum">
                <div class="bank-line"><strong>{e(cfg.bank_display_name)} · STK: <code class="mono">{e(cfg.account_no)}</code></strong></div>
                {account_holder_html}
                <div class="bank-line"><span class="lang-vi">Số tiền:</span><span class="lang-en">Amount:</span> <strong id="checkout-amount-display">{format_vnd(hero_offer.price_vnd)} VNĐ (~${approx_usd_str(hero_offer.price_vnd, cfg.vnd_per_usd)} USD)</strong></div>
                <div class="bank-line"><span class="lang-vi">Nội dung CK chính xác:</span><span class="lang-en">Exact Transfer Memo:</span> <code id="checkout-memo-code" class="mono" style="font-weight:800;font-size:15px;">{e(hero_offer.memo)}</code></div>
                <div class="bank-line"><span class="lang-vi">Mã đơn hàng (Order ID):</span><span class="lang-en">Order Reference ID:</span> <code id="checkout-order-id" class="mono">{default_order_id}</code></div>
              </div>

              <div class="verify-note">
                <span class="lang-vi">✅ {e(BANK_VERIFY_NOTE_VI)}</span>
                <span class="lang-en">✅ {e(BANK_VERIFY_NOTE_EN)}</span>
              </div>

              <div class="copy-row">
                <button type="button" id="btn-copy-stk" class="btn btn-outline btn-sm">
                  <span class="lang-vi">📋 Sao chép STK</span><span class="lang-en">📋 Copy Account No</span>
                </button>
                <button type="button" id="btn-copy-memo" class="btn btn-outline btn-sm">
                  <span class="lang-vi">📋 Sao chép Nội dung CK</span><span class="lang-en">📋 Copy Memo</span>
                </button>
                <button type="button" id="btn-copy-amount" class="btn btn-outline btn-sm">
                  <span class="lang-vi">📋 Sao chép Số tiền</span><span class="lang-en">📋 Copy Amount</span>
                </button>
              </div>

              <p style="font-size:13.5px;color:var(--muted);margin:0 0 12px;">
                <span class="lang-vi">Sau khi chuyển khoản thành công, bấm 1 trong 2 nút dưới để gửi biên lai &amp; nhận link tải Google Drive:</span>
                <span class="lang-en">After completing the transfer, send your receipt via Zalo or pre-filled Email to receive your Google Drive download link:</span>
              </p>

              <div class="confirm-row">
                <a id="checkout-zalo-btn" class="btn btn-emerald" href="{e(zalo_href)}" target="_blank" rel="noopener noreferrer" data-track="zalo_click" data-track-meta="checkout_zalo">
                  <span class="lang-vi">💬 Nhắn biên lai qua Zalo ({e(cfg.owner_zalo)})</span>
                  <span class="lang-en">💬 Send Receipt via Zalo ({e(cfg.owner_zalo)})</span>
                </a>
                <a id="checkout-email-btn" class="btn btn-primary" href="{e(default_mailto)}" data-track="email_click" data-track-meta="checkout_email">
                  <span class="lang-vi">✉️ Gửi Email xác nhận có sẵn Mã Đơn</span>
                  <span class="lang-en">✉️ Send Pre-Filled Order Email</span>
                </a>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>

    <section id="trust" class="section">
      <div class="container">
        <div class="sec-head">
          <h2>
            <span class="lang-vi">Cam Kết Minh Bạch — Không Đánh Giá Ảo, Không Ràng Buộc</span>
            <span class="lang-en">Honest Guarantees — Zero Fake Testimonials, Zero Lock-In</span>
          </h2>
        </div>
        <div class="cards-grid">
          <article class="trust-card">
            <h3>🛡️ <span class="lang-vi">Hoàn tiền 100% trong 7 ngày</span><span class="lang-en">7-Day 100% Refund Policy</span></h3>
            <p class="card-desc"><span class="lang-vi">Nếu file Pro hoặc workbook Excel/Sheets không mở được, lỗi công thức hoặc không đúng như mô tả, hoàn lại 100% qua chuyển khoản ngân hàng trong vòng 24 giờ kể từ lúc nhắn Zalo/Email.</span><span class="lang-en">If any Pro app or workbook fails to run or differs from what is described, we refund 100% within 24 hours of your Zalo or email request.</span></p>
          </article>
          <article class="trust-card">
            <h3>🔒 <span class="lang-vi">Riêng tư cục bộ 100%</span><span class="lang-en">100% Local-First Privacy</span></h3>
            <p class="card-desc"><span class="lang-vi">Không Google Analytics, không pixel quảng cáo, không yêu cầu tải doanh thu hay thông tin khách hàng lên server. Dữ liệu chỉ nằm trên máy tính/điện thoại của chính bạn.</span><span class="lang-en">No third-party trackers, no ad pixels, and no cloud uploads of your revenue or client lists. Everything runs and saves locally on your own device.</span></p>
          </article>
          <article class="trust-card">
            <h3>🧪 <span class="lang-vi">Dùng thử bản thật trước khi mua</span><span class="lang-en">Try Real Live Tools First</span></h3>
            <p class="card-desc"><span class="lang-vi">Chúng tôi không bịa lời khen hay con số người dùng ảo. Bạn có thể kiểm chứng ngay chất lượng sản phẩm qua 3 công cụ sống miễn phí ngay trên trang này.</span><span class="lang-en">We publish zero fabricated reviews or vanity counters. Judge quality directly by using all 3 live browser tools above before spending a cent.</span></p>
          </article>
          <article class="trust-card">
            <h3>📑 <span class="lang-vi">Minh bạch tham chiếu thuế 2026</span><span class="lang-en">2026 Tax Transparency</span></h3>
            <p class="card-desc"><span class="lang-vi">Công thức tham chiếu theo ngưỡng 1 tỷ (NĐ 68/141/2026), sổ S1a/S2a (TT 152/2025), giảm 30% TNCN (NQ 43/2026) và TNCN 5 bậc (Luật 109/2025/QH15) — luôn khuyến nghị đối chiếu chính thức trên thuedientu.gdt.gov.vn / eTax Mobile.</span><span class="lang-en">Formulas reference Vietnam 2026 1B HKD threshold, S1a/S2a books, 30% PIT reduction, and 5-bracket PIT — always paired with a clear reminder to verify official filings on thuedientu.gdt.gov.vn / eTax Mobile.</span></p>
          </article>
        </div>
      </div>
    </section>

    <section id="faq" class="section section-alt">
      <div class="container">
        <div class="sec-head">
          <h2><span class="lang-vi">Câu Hỏi Thường Gặp (FAQ)</span><span class="lang-en">Frequently Asked Questions</span></h2>
        </div>
        <div class="faq-list">
          <details class="faq-item" id="faq-delivery">
            <summary><span class="lang-vi">1. Thanh toán VietQR xong tôi nhận sản phẩm như thế nào và mất bao lâu?</span><span class="lang-en">1. How and when do I receive my files after VietQR transfer?</span></summary>
            <p><span class="lang-vi">Ngay sau khi quét mã VietQR với đúng nội dung chuyển khoản (ví dụ AIS COMBO2026), bạn nhắn ảnh biên lai qua Zalo {e(cfg.owner_zalo)} hoặc bấm nút Email có sẵn Mã Đơn. Link tải Google Drive riêng chứa gói ZIP + hướng dẫn sẽ được gửi lại trong vòng 15 phút – 2 giờ (tối đa trong ngày).</span><span class="lang-en">Right after transferring with the exact memo (e.g. AIS COMBO2026), send your receipt via Zalo or the pre-filled Email button. Your private Google Drive ZIP download link is delivered within 15 minutes to 2 hours.</span></p>
          </details>
          <details class="faq-item" id="faq-offline">
            <summary><span class="lang-vi">2. Các App Pro Offline chạy trên máy nào? Có cần cài phần mềm hay đóng phí hàng tháng không?</span><span class="lang-en">2. Which devices run the Offline Pro Apps? Are there recurring fees?</span></summary>
            <p><span class="lang-vi">Mỗi App Pro là 1 file HTML độc lập, mở trực tiếp bằng Chrome, Edge, Safari trên Windows, macOS, Linux hoặc điện thoại — không cần cài đặt, không cần mạng sau khi tải, trả tiền 1 lần dùng vĩnh viễn.</span><span class="lang-en">Each Pro App is a self-contained HTML file that opens in Chrome, Edge, or Safari on Windows, macOS, Linux, iOS, or Android — zero installation, works completely offline, one-time payment forever.</span></p>
          </details>
          <details class="faq-item" id="faq-tax">
            <summary><span class="lang-vi">3. Số liệu thuế HKD 1 tỷ và TNCN 5 bậc trong công cụ có dùng để nộp thuế trực tiếp không?</span><span class="lang-en">3. Are the 2026 HKD &amp; PIT outputs official tax filings?</span></summary>
            <p><span class="lang-vi">{e(TAX_DISCLAIMER_VI)}. Công cụ giúp chủ shop nắm nhanh biên lợi nhuận thực và chuẩn bị số liệu đối soát sổ S1a/S2a-HKD trước kỳ quyết toán 31/01/2027.</span><span class="lang-en">{e(TAX_DISCLAIMER_EN)} Use the tool for fast planning and preparing S1a/S2a-HKD reconciliation ahead of the Jan 31, 2027 deadline.</span></p>
          </details>
          <details class="faq-item" id="faq-deposit">
            <summary><span class="lang-vi">4. Gói Setup May Đo 24h (590k / 890k) triển khai theo quy trình nào?</span><span class="lang-en">4. How does the 24h Custom Setup service (590k / 890k) work?</span></summary>
            <p><span class="lang-vi">Bạn chọn chế độ Cọc 50% (295.000đ hoặc 445.000đ), gửi logo + thông tin shop/ngành hàng qua Zalo hoặc Email. Trong vòng 24 giờ chúng tôi bàn giao toàn bộ bản đã gắn thương hiệu &amp; thiết lập sẵn; bạn kiểm tra ưng ý mới thanh toán 50% còn lại.</span><span class="lang-en">Start with a 50% deposit (295,000 or 445,000 VND) and send your logo/shop details via Zalo or Email. Within 24 hours you receive the fully configured deliverables and only pay the remaining 50% after reviewing.</span></p>
          </details>
          <details class="faq-item" id="faq-refund">
            <summary><span class="lang-vi">5. Chính sách hoàn tiền 7 ngày áp dụng như thế nào?</span><span class="lang-en">5. How does the 7-day refund guarantee work?</span></summary>
            <p><span class="lang-vi">Trong vòng 7 ngày kể từ ngày mua, nếu công cụ gặp lỗi kỹ thuật không khắc phục được hoặc không đúng mô tả trên trang này, chỉ cần nhắn Mã Đơn Hàng qua Zalo/Email để nhận hoàn tiền 100%.</span><span class="lang-en">Within 7 days of purchase, if a tool has an unresolved defect or does not match its description, message your Order ID via Zalo or Email for a full 100% refund.</span></p>
          </details>
          <details class="faq-item" id="faq-usd">
            <summary><span class="lang-vi">6. Khách hàng ở nước ngoài thanh toán bằng USD như thế nào?</span><span class="lang-en">6. How can international buyers pay in USD?</span></summary>
            <p><span class="lang-vi">Khách quốc tế có thể dùng nút Payhip/Ko-fi (khi đã kích hoạt) hoặc bấm nút Yêu cầu hóa đơn USD gửi trực tiếp tới {e(cfg.owner_email)} để nhận link thanh toán quốc tế &amp; bộ file song ngữ EN/VI.</span><span class="lang-en">International buyers can use the Payhip/Ko-fi checkout buttons (when active) or click the USD Invoice Request button to email {e(cfg.owner_email)} directly for an international invoice and bilingual EN/VI delivery.</span></p>
          </details>
        </div>

        <section id="ais-stats-panel" class="stats-panel" hidden>
          <h3 style="margin-top:0;">Local Funnel Telemetry (<code>localStorage["ais_funnel_v1"]</code>)</h3>
          <p style="margin:0 0 10px;color:#94a3b8;font-size:13px;">Stored strictly in this browser — zero third-party requests.</p>
          <pre id="ais-stats-pre" class="mono"></pre>
          <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:10px;">
            <button type="button" id="btn-stats-export" class="btn btn-primary btn-sm">Copy / Export JSON</button>
            <button type="button" id="btn-stats-reset" class="btn btn-outline btn-sm">Reset Local Stats</button>
          </div>
        </section>
      </div>
    </section>{guides_section_html}
  </main>

  <footer class="site-footer">
    <div class="container">
      <div class="footer-grid">
        <div>
          <strong style="color:#ffffff;font-size:15px;">Agent Income Studio</strong>
          <p style="margin:8px 0 0;color:#94a3b8;">
            <span class="lang-vi">Bộ công cụ số cục bộ cho chủ shop TMĐT, hộ kinh doanh &amp; freelancer Việt Nam (2026–2027).</span>
            <span class="lang-en">Local-first digital toolkit for e-commerce sellers, household businesses &amp; freelancers (2026–2027).</span>
          </p>
        </div>
        <div>
          <strong style="color:#ffffff;"><span class="lang-vi">Công cụ miễn phí</span><span class="lang-en">Free Live Tools</span></strong>
          <div style="margin-top:8px;display:grid;gap:6px;">
            <a href="tools/shopee-hkd-2026.html">Shopee/TikTok &amp; HKD Tax 2026</a>
            <a href="tools/billcraft-lite.html">BillCraft Lite (A4 VietQR)</a>
            <a href="tools/scope-estimator.html">Freelance Scope Estimator</a>
          </div>
        </div>{footer_guides_col_html}
        <div>
          <strong style="color:#ffffff;"><span class="lang-vi">Liên hệ &amp; Xác nhận đơn</span><span class="lang-en">Contact &amp; Support</span></strong>
          <div style="margin-top:8px;display:grid;gap:6px;">
            <div>{e(cfg.contact_summary)}</div>
            <a href="{e(zalo_href)}" target="_blank" rel="noopener noreferrer">Zalo: https://zalo.me/{e(cfg.owner_zalo)}</a>
            <a href="mailto:{e(cfg.owner_email)}">Email: {e(cfg.owner_email)}</a>
            <a href="{REPO_GITHUB_URL}" target="_blank" rel="noopener noreferrer">GitHub Open-Source Repo</a>
            <a href="index.html?stats=1">Local Funnel Diagnostics (?stats=1)</a>
          </div>
        </div>
      </div>
      <div style="border-top:1px solid #1e293b;padding-top:14px;color:#94a3b8;font-size:12px;">
        <span class="lang-vi">{e(TAX_DISCLAIMER_VI)}</span>
        <span class="lang-en">{e(TAX_DISCLAIMER_EN)}</span>
      </div>
    </div>
  </footer>

  <div id="ais-toast" class="toast" role="status" aria-live="polite"></div>

  <script id="ais-calc-engine">
{JS_CALC_ENGINE}
  </script>
  <script id="ais-shared-utils">
{JS_SHARED_BROWSER_UTILS}
  </script>
  <script id="ais-index-app">
{js_index_app}
  </script>
</body>
</html>
"""


# =============================================================================
# Section 5B: Free Tool 1 — docs/tools/shopee-hkd-2026.html
# =============================================================================


def render_shopee_hkd_tool_html(cfg: StorefrontConfig) -> str:
    e = lambda s: html.escape(s, quote=True)
    json_ld = {
        "@context": "https://schema.org",
        "@type": "SoftwareApplication",
        "name": "Shopee/TikTok 2026 Net Margin, Vietnam HKD 1B Tax & 5-Bracket PIT Calculator",
        "applicationCategory": "BusinessApplication",
        "operatingSystem": "Web",
        "isAccessibleForFree": True,
        "url": f"{cfg.site_base_url}tools/shopee-hkd-2026.html",
        "image": f"{cfg.site_base_url}og-preview.png",
        "inLanguage": ["vi", "en"],
        "offers": {
            "@type": "Offer",
            "price": "0",
            "priceCurrency": "VND",
            "availability": "https://schema.org/InStock",
        },
    }
    head_seo = render_seo_head(
        cfg,
        title="Tính Lãi Shopee/TikTok 2026, Thuế HKD 1 Tỷ (S1a/S2a) & TNCN 5 Bậc — Miễn Phí",
        description=(
            "Công cụ trình duyệt miễn phí tính lãi ròng kỳ vọng Shopee/TikTok 2026 (phí 18–29%, "
            "hoàn hàng, ROAS hòa vốn, giải ngược giá), rà soát ngưỡng thuế HKD 1 tỷ (hoàn 1.5%, "
            "giảm 30% TNCN) và biểu thuế TNCN 5 bậc 2026."
        ),
        rel_path="tools/shopee-hkd-2026.html",
        favicon_href="../favicon.svg",
        json_ld=json_ld,
    )

    js_shopee_app = r"""(function () {
  "use strict";
  if (typeof document === "undefined") return;

  var CALC = window.AISCalc;
  var U = window.AISUtils;
  var activeTab = "shopee";
  var lastShopeeRes = null;
  var lastSolveRes = null;
  var lastHkdRes = null;
  var lastPitRes = null;

  function setTab(tab) {
    var allowed = { shopee: true, hkd: true, pit: true };
    activeTab = Object.prototype.hasOwnProperty.call(allowed, tab) ? tab : "shopee";
    var btns = document.querySelectorAll("[data-tool-tab]");
    for (var i = 0; i < btns.length; i++) {
      var isAct = btns[i].getAttribute("data-tool-tab") === activeTab;
      btns[i].setAttribute("aria-selected", isAct ? "true" : "false");
    }
    document.getElementById("shopee").hidden = activeTab !== "shopee";
    document.getElementById("hkd").hidden = activeTab !== "hkd";
    document.getElementById("pit").hidden = activeTab !== "pit";
    if (window.location.hash !== "#" + activeTab) {
      try { history.replaceState(null, "", "#" + activeTab); } catch (_) {}
    }
  }

  function clearPresetPressed() {
    var chips = document.querySelectorAll("[data-preset]");
    for (var i = 0; i < chips.length; i++) {
      chips[i].setAttribute("aria-pressed", "false");
    }
  }

  function syncSelectLabels() {
    var lang = U.getLang();
    var svMode = document.getElementById("sv-mode");
    if (svMode) {
      for (var i = 0; i < svMode.options.length; i++) {
        var o = svMode.options[i];
        if (o.value === "margin") {
          o.textContent = lang === "en" ? "Target Net Margin (%)" : "Biên lãi ròng mục tiêu (%)";
        } else if (o.value === "profit") {
          o.textContent = lang === "en" ? "Target Profit / Order (VND)" : "Lãi kỳ vọng mục tiêu / đơn (VNĐ)";
        }
      }
    }
    var secSel = document.getElementById("hkd-sector");
    if (secSel) {
      for (var j = 0; j < secSel.options.length; j++) {
        var opt = secSel.options[j];
        if (Object.prototype.hasOwnProperty.call(CALC.HKD_SECTORS, opt.value)) {
          var s = CALC.HKD_SECTORS[opt.value];
          opt.textContent = lang === "en" ? s.label_en : s.label_vi;
        }
      }
    }
  }

  function applyPreset(presetKey) {
    if (!Object.prototype.hasOwnProperty.call(CALC.SHOPEE_PRESETS, presetKey)) return;
    var p = CALC.SHOPEE_PRESETS[presetKey];
    document.getElementById("sp-fee-pct").value = p.platform_fee_pct;
    document.getElementById("sp-fixed-fee").value = p.fixed_order_fee;
    document.getElementById("sp-tax-pct").value = p.tax_withhold_pct;
    document.getElementById("sp-aff-pct").value = p.affiliate_pct;
    var chips = document.querySelectorAll("[data-preset]");
    for (var i = 0; i < chips.length; i++) {
      chips[i].setAttribute("aria-pressed", chips[i].getAttribute("data-preset") === presetKey ? "true" : "false");
    }
    renderShopee();
  }

  function readShopeeInputs() {
    return {
      price: document.getElementById("sp-price").value,
      cogs: document.getElementById("sp-cogs").value,
      platform_fee_pct: document.getElementById("sp-fee-pct").value,
      fixed_order_fee: document.getElementById("sp-fixed-fee").value,
      tax_withhold_pct: document.getElementById("sp-tax-pct").value,
      voucher_shop: document.getElementById("sp-voucher").value,
      affiliate_pct: document.getElementById("sp-aff-pct").value,
      pack_cost: document.getElementById("sp-pack").value,
      ads_per_order: document.getElementById("sp-ads").value,
      return_rate_pct: document.getElementById("sp-ret-pct").value,
      reverse_ship_cost: document.getElementById("sp-rev-ship").value,
      damaged_return_pct: document.getElementById("sp-dmg-pct").value,
      monthly_orders: document.getElementById("sp-orders").value
    };
  }

  function renderShopee() {
    var inp = readShopeeInputs();
    var res = CALC.calcShopeeOrder(inp);
    lastShopeeRes = res;
    var lang = U.getLang();

    var expEl = document.getElementById("sp-out-profit");
    expEl.textContent = U.fmtVnd(res.expected_profit);
    expEl.className = "big-num tnum " + (res.expected_profit >= -1e-9 ? "val-pos" : "val-neg");
    var marginDisp = Math.abs(res.expected_margin_pct) < 1e-9 ? 0 : res.expected_margin_pct;
    document.getElementById("sp-out-margin").textContent = marginDisp.toFixed(2) + "%";
    document.getElementById("sp-out-roas").textContent = res.break_even_roas_display;
    document.getElementById("sp-out-cpa").textContent = U.fmtVnd(res.max_cpa_per_order);

    document.getElementById("sp-out-netrev").textContent = U.fmtVnd(res.net_rev);
    document.getElementById("sp-out-fees").textContent =
      U.fmtVnd(res.fees_and_tax) + " (" + res.total_variable_fee_pct.toFixed(1) + (lang === "en" ? "% + fixed)" : "% + cố định)");
    document.getElementById("sp-out-deliv").textContent = U.fmtVnd(res.profit_if_delivered);
    document.getElementById("sp-out-sunk").textContent = U.fmtVnd(-res.sunk_loss);
    document.getElementById("sp-out-tax-unit").textContent = U.fmtVnd(res.tax_withhold_amt);

    document.getElementById("sp-b-deliv").textContent = Math.round(res.batch.orders_delivered) + " / " + Math.round(res.batch.orders_returned);
    document.getElementById("sp-b-rev").textContent = U.fmtVnd(res.batch.monthly_net_rev);
    var bProf = document.getElementById("sp-b-profit");
    bProf.textContent = U.fmtVnd(res.batch.monthly_expected_profit);
    bProf.className = "tnum " + (res.batch.monthly_expected_profit >= 0 ? "val-pos" : "val-neg");
    document.getElementById("sp-b-tax").textContent = U.fmtVnd(res.batch.monthly_tax_withheld);
    document.getElementById("sp-b-retloss").textContent = U.fmtVnd(res.batch.monthly_return_loss);

    // Reverse pricing solver
    var solveMode = document.getElementById("sv-mode").value;
    var solveTarget = document.getElementById("sv-target").value;
    var sv = CALC.solveShopeePrice(Object.assign({}, inp, { mode: solveMode, target_value: solveTarget }));
    lastSolveRes = sv;
    document.getElementById("sv-be-price").textContent =
      sv.break_even_price !== null ? U.fmtVnd(Math.ceil(sv.break_even_price)) : "N/A";
    var reqEl = document.getElementById("sv-req-price");
    var applyBtn = document.getElementById("btn-apply-solved");
    if (sv.solvable && sv.required_price !== null) {
      reqEl.textContent = U.fmtVnd(Math.ceil(sv.required_price));
      applyBtn.disabled = false;
    } else {
      reqEl.textContent = lang === "en" ? "Unreachable at current fees/returns" : "Không khả thi với mức phí/hoàn hiện tại";
      applyBtn.disabled = true;
    }
  }

  function renderHkd() {
    var res = CALC.calcHkdTax2026({
      shopee: document.getElementById("hkd-shopee").value,
      tiktok: document.getElementById("hkd-tiktok").value,
      fb_zalo: document.getElementById("hkd-fb").value,
      offline: document.getElementById("hkd-offline").value,
      sector: document.getElementById("hkd-sector").value,
      use_profit_method: document.getElementById("hkd-profit-method").checked,
      platform_withhold_pct: document.getElementById("hkd-withhold-pct").value
    });
    lastHkdRes = res;
    var lang = U.getLang();

    document.getElementById("hkd-out-total").textContent = U.fmtVnd(res.total_revenue);
    document.getElementById("hkd-out-book").textContent = res.accounting_book.replace("S2b-S2e", "S2b–S2e");
    document.getElementById("hkd-out-vat").textContent = U.fmtVnd(res.vat_payable);
    document.getElementById("hkd-out-pit-gross").textContent = U.fmtVnd(res.pit_gross);
    document.getElementById("hkd-out-pit-cut").textContent = U.fmtVnd(-res.pit_reduction_amount);
    document.getElementById("hkd-out-pit-net").textContent = U.fmtVnd(res.pit_net_payable);
    document.getElementById("hkd-out-tax-total").textContent = U.fmtVnd(res.total_tax_payable);
    document.getElementById("hkd-out-withheld").textContent = U.fmtVnd(res.platform_tax_withheld);

    var badge = document.getElementById("hkd-status-badge");
    var balLbl = document.getElementById("hkd-balance-lbl");
    var balVal = document.getElementById("hkd-balance-val");
    if (res.is_exempt) {
      badge.className = "status-banner good";
      badge.textContent = lang === "en"
        ? "EXEMPT FROM VAT & PIT (Annual Revenue <= 1,000,000,000 VND) · Book: S1a-HKD"
        : "MIỄN THUẾ GTGT & TNCN (Doanh thu <= 1 tỷ VNĐ/năm) · Sổ bắt buộc: S1a-HKD";
      balLbl.textContent = lang === "en" ? "Estimated 1.5% Platform Tax Refund" : "Ước tính thuế sàn 1.5% được đề nghị hoàn";
      balVal.textContent = U.fmtVnd(res.estimated_refund);
      balVal.className = "big-num tnum val-pos";
    } else {
      badge.className = "status-banner warn";
      badge.textContent = lang === "en"
        ? "TAXABLE (> 1B VND) · Book: " + res.accounting_book + (res.pit_reduction_eligible ? " · 30% PIT Cut Applied" : " · >10B (No 30% PIT Cut)")
        : "THUỘC DIỆN NỘP THUẾ (> 1 tỷ) · Sổ: " + res.accounting_book + (res.pit_reduction_eligible ? " · Đủ điều kiện giảm 30% TNCN" : " · >10 tỷ (không giảm 30% TNCN)");
      if (res.estimated_refund > 0) {
        balLbl.textContent = lang === "en" ? "Estimated Over-Withheld Credit / Refund" : "Số thuế sàn khấu trừ dư (ước tính hoàn/bù trừ)";
        balVal.textContent = U.fmtVnd(res.estimated_refund);
        balVal.className = "big-num tnum val-pos";
      } else {
        balLbl.textContent = lang === "en" ? "Estimated Remaining Tax Due" : "Số thuế ước tính còn phải nộp thêm";
        balVal.textContent = U.fmtVnd(res.remaining_tax_due);
        balVal.className = "big-num tnum val-neg";
      }
    }

    // 1B Progress bar (0 to 1.5B visual scale, marker at 1B = 66.7%)
    var pct = Math.min(100, (res.total_revenue / 1500000000) * 100);
    var bar = document.getElementById("hkd-meter-fill");
    bar.style.width = pct.toFixed(1) + "%";
    bar.style.background = res.is_exempt ? "#059669" : "#d97706";
    document.getElementById("hkd-headroom").textContent = res.is_exempt
      ? (lang === "en" ? "Remaining headroom to 1B VND: " : "Còn cách ngưỡng 1 tỷ VNĐ: ") + U.fmtVnd(res.distance_to_1b)
      : (lang === "en" ? "Exceeded 1B VND threshold by: " : "Vượt ngưỡng 1 tỷ VNĐ: ") + U.fmtVnd(-res.distance_to_1b);
  }

  function renderPit() {
    var res = CALC.calcPit2026({
      gross_monthly: document.getElementById("pit-gross").value,
      insurance_monthly: document.getElementById("pit-ins").value,
      dependents: document.getElementById("pit-deps").value
    });
    lastPitRes = res;
    var lang = U.getLang();

    document.getElementById("pit-out-tax").textContent = U.fmtVnd(res.pit_monthly);
    document.getElementById("pit-out-net").textContent = U.fmtVnd(res.net_monthly);
    document.getElementById("pit-out-eff").textContent = res.effective_rate_pct.toFixed(2) + "%";
    document.getElementById("pit-out-deduct").textContent = U.fmtVnd(res.total_deductions);
    document.getElementById("pit-out-taxable").textContent = U.fmtVnd(res.taxable_income);
    document.getElementById("pit-out-annual").textContent = U.fmtVnd(res.pit_annual) + " / " + U.fmtVnd(res.net_annual);
    document.getElementById("pit-out-fl10").textContent = U.fmtVnd(res.freelance_withhold_10pct);

    var tbody = document.getElementById("pit-bracket-body");
    var ranges = [
      lang === "en" ? "Up to 10M" : "Đến 10 triệu",
      lang === "en" ? "10M – 30M" : "Trên 10 – 30 triệu",
      lang === "en" ? "30M – 60M" : "Trên 30 – 60 triệu",
      lang === "en" ? "60M – 100M" : "Trên 60 – 100 triệu",
      lang === "en" ? "Over 100M" : "Trên 100 triệu"
    ];
    var rows = "";
    for (var i = 0; i < res.breakdown.length; i++) {
      var b = res.breakdown[i];
      var cls = b.taxable_slice > 0 ? ' class="active-row"' : "";
      rows += "<tr" + cls + "><td>" + b.level + "</td><td>" + ranges[i] + "</td><td class='tnum'>" +
        b.rate_pct + "%</td><td class='tnum'>" + U.fmtVnd(b.taxable_slice) +
        "</td><td class='tnum'><strong>" + U.fmtVnd(b.tax) + "</strong></td></tr>";
    }
    tbody.innerHTML = rows;
  }

  function buildCopySummary() {
    var lang = U.getLang();
    var disc = lang === "en"
      ? "Disclaimer: Reference estimation tool only, not tax or legal advice — verify official filings on thuedientu.gdt.gov.vn / eTax Mobile."
      : "Lưu ý: Công cụ ước tính tham khảo, không thay thế tư vấn thuế/pháp lý — đối chiếu lại trên thuedientu.gdt.gov.vn / eTax Mobile";
    if (activeTab === "shopee" && lastShopeeRes) {
      var s = lastShopeeRes;
      var sunkTxt = U.fmtVnd(-s.sunk_loss);
      if (lang === "en") {
        return [
          "=== SHOPEE / TIKTOK 2026 PROFIT SUMMARY ===",
          "Net Revenue: " + U.fmtVnd(s.net_rev),
          "Fees + Tax: " + U.fmtVnd(s.fees_and_tax) + " (" + s.total_variable_fee_pct.toFixed(1) + "% + fixed)",
          "Delivered Profit: " + U.fmtVnd(s.profit_if_delivered) + " | Returned Sunk Loss: " + sunkTxt,
          "Expected Net Profit / Order: " + U.fmtVnd(s.expected_profit) + " (" + s.expected_margin_pct.toFixed(2) + "%)",
          "Break-even ROAS: " + s.break_even_roas_display + " | Max CPA: " + U.fmtVnd(s.max_cpa_per_order),
          "Monthly Projected Profit (" + s.batch.orders_placed + " orders): " + U.fmtVnd(s.batch.monthly_expected_profit),
          disc
        ].join("\n");
      }
      return [
        "=== TÓM TẮT LÃI RÒNG SHOPEE / TIKTOK 2026 ===",
        "Doanh thu thuần sau voucher: " + U.fmtVnd(s.net_rev),
        "Tổng phí sàn + Affiliate + Thuế: " + U.fmtVnd(s.fees_and_tax) + " (" + s.total_variable_fee_pct.toFixed(1) + "% + cố định)",
        "Lãi nếu giao thành công: " + U.fmtVnd(s.profit_if_delivered) + " | Lỗ chìm nếu hoàn hàng: " + sunkTxt,
        "Lãi ròng kỳ vọng / đơn đặt: " + U.fmtVnd(s.expected_profit) + " (" + s.expected_margin_pct.toFixed(2) + "%)",
        "ROAS hòa vốn: " + s.break_even_roas_display + " | CPA tối đa: " + U.fmtVnd(s.max_cpa_per_order),
        "Dự báo lợi nhuận tháng (" + s.batch.orders_placed + " đơn): " + U.fmtVnd(s.batch.monthly_expected_profit),
        disc
      ].join("\n");
    }
    if (activeTab === "hkd" && lastHkdRes) {
      var h = lastHkdRes;
      var cutTxt = U.fmtVnd(-h.pit_reduction_amount);
      if (lang === "en") {
        return [
          "=== VIETNAM 2026 HKD TAX SUMMARY ===",
          "Total Revenue: " + U.fmtVnd(h.total_revenue) + " | Platform: " + U.fmtVnd(h.platform_revenue),
          "Status: " + (h.is_exempt ? "EXEMPT (<= 1B)" : "TAXABLE (> 1B)") + " | Book: " + h.accounting_book,
          "VAT: " + U.fmtVnd(h.vat_payable) + " | PIT Gross: " + U.fmtVnd(h.pit_gross) + " | 30% Cut: " + cutTxt,
          "Total Tax Payable: " + U.fmtVnd(h.total_tax_payable) + " | Platform 1.5% Withheld: " + U.fmtVnd(h.platform_tax_withheld),
          "Est. Refund: " + U.fmtVnd(h.estimated_refund) + " | Remaining Due: " + U.fmtVnd(h.remaining_tax_due),
          disc
        ].join("\n");
      }
      return [
        "=== TÓM TẮT ƯỚC TÍNH THUẾ HKD 2026 ===",
        "Tổng doanh thu năm 2026: " + U.fmtVnd(h.total_revenue) + " | Doanh thu sàn: " + U.fmtVnd(h.platform_revenue),
        "Trạng thái: " + (h.is_exempt ? "MIỄN THUẾ (<= 1 tỷ)" : "CHỊU THUẾ (> 1 tỷ)") + " | Sổ kế toán: " + h.accounting_book,
        "Thuế GTGT: " + U.fmtVnd(h.vat_payable) + " | TNCN trước giảm: " + U.fmtVnd(h.pit_gross) + " | Giảm 30% TNCN: " + cutTxt,
        "Tổng thuế phải nộp: " + U.fmtVnd(h.total_tax_payable) + " | Thuế sàn 1.5% đã khấu trừ: " + U.fmtVnd(h.platform_tax_withheld),
        "Ước tính hoàn thuế: " + U.fmtVnd(h.estimated_refund) + " | Còn phải nộp thêm: " + U.fmtVnd(h.remaining_tax_due),
        disc
      ].join("\n");
    }
    if (lastPitRes) {
      var p = lastPitRes;
      if (lang === "en") {
        return [
          "=== VIETNAM 2026 5-BRACKET PIT SUMMARY ===",
          "Gross Monthly: " + U.fmtVnd(p.gross_monthly) + " | Deductions: " + U.fmtVnd(p.total_deductions),
          "Taxable Income: " + U.fmtVnd(p.taxable_income),
          "Monthly PIT: " + U.fmtVnd(p.pit_monthly) + " (" + p.effective_rate_pct.toFixed(2) + "%)",
          "Net Monthly: " + U.fmtVnd(p.net_monthly) + " | Annual PIT: " + U.fmtVnd(p.pit_annual),
          disc
        ].join("\n");
      }
      return [
        "=== TÓM TẮT THUẾ TNCN 5 BẬC 2026 ===",
        "Thu nhập Gross/tháng: " + U.fmtVnd(p.gross_monthly) + " | Tổng giảm trừ: " + U.fmtVnd(p.total_deductions),
        "Thu nhập tính thuế (T): " + U.fmtVnd(p.taxable_income),
        "Thuế TNCN/tháng: " + U.fmtVnd(p.pit_monthly) + " (" + p.effective_rate_pct.toFixed(2) + "%)",
        "Thực nhận Net/tháng: " + U.fmtVnd(p.net_monthly) + " | Thuế TNCN cả năm: " + U.fmtVnd(p.pit_annual),
        disc
      ].join("\n");
    }
    return "";
  }

  function resetDefaults() {
    document.getElementById("sp-price").value = 250000;
    document.getElementById("sp-cogs").value = 90000;
    document.getElementById("sp-fee-pct").value = 20;
    document.getElementById("sp-fixed-fee").value = 3000;
    document.getElementById("sp-tax-pct").value = 1.5;
    document.getElementById("sp-voucher").value = 10000;
    document.getElementById("sp-aff-pct").value = 5;
    document.getElementById("sp-pack").value = 6000;
    document.getElementById("sp-ads").value = 25000;
    document.getElementById("sp-ret-pct").value = 10;
    document.getElementById("sp-rev-ship").value = 20000;
    document.getElementById("sp-dmg-pct").value = 20;
    document.getElementById("sp-orders").value = 300;
    document.getElementById("sv-mode").value = "margin";
    document.getElementById("sv-target").value = 20;
    clearPresetPressed();

    document.getElementById("hkd-shopee").value = 600000000;
    document.getElementById("hkd-tiktok").value = 200000000;
    document.getElementById("hkd-fb").value = 150000000;
    document.getElementById("hkd-offline").value = 50000000;
    document.getElementById("hkd-sector").value = "goods";
    document.getElementById("hkd-profit-method").checked = false;
    document.getElementById("hkd-withhold-pct").value = 1.5;

    document.getElementById("pit-gross").value = 35000000;
    document.getElementById("pit-ins").value = 3675000;
    document.getElementById("pit-deps").value = 0;

    renderShopee();
    renderHkd();
    renderPit();
  }

  function init() {
    var tabBtns = document.querySelectorAll("[data-tool-tab]");
    for (var i = 0; i < tabBtns.length; i++) {
      tabBtns[i].addEventListener("click", function () {
        setTab(this.getAttribute("data-tool-tab"));
        U.trackEvent("tool_calc", { tool: "shopee-hkd-2026", tab: activeTab });
      });
    }
    var presetBtns = document.querySelectorAll("[data-preset]");
    for (var p = 0; p < presetBtns.length; p++) {
      presetBtns[p].addEventListener("click", function () {
        applyPreset(this.getAttribute("data-preset"));
      });
    }

    var feeInputIds = { "sp-fee-pct": true, "sp-fixed-fee": true, "sp-tax-pct": true, "sp-aff-pct": true };
    var spInputs = document.querySelectorAll("#shopee input, #shopee select");
    for (var s = 0; s < spInputs.length; s++) {
      spInputs[s].addEventListener("input", function () {
        if (Object.prototype.hasOwnProperty.call(feeInputIds, this.id)) clearPresetPressed();
        renderShopee();
      });
      spInputs[s].addEventListener("change", function () {
        if (Object.prototype.hasOwnProperty.call(feeInputIds, this.id)) clearPresetPressed();
        renderShopee();
      });
    }
    document.getElementById("btn-apply-solved").addEventListener("click", function () {
      if (lastSolveRes && lastSolveRes.solvable && lastSolveRes.required_price !== null) {
        document.getElementById("sp-price").value = Math.ceil(lastSolveRes.required_price);
        renderShopee();
        U.showToast(U.getLang() === "en" ? "Applied recommended selling price!" : "Đã áp dụng giá bán đề xuất!");
      }
    });

    var hkdInputs = document.querySelectorAll("#hkd input, #hkd select");
    for (var h = 0; h < hkdInputs.length; h++) {
      hkdInputs[h].addEventListener("input", renderHkd);
      hkdInputs[h].addEventListener("change", renderHkd);
    }

    var pitInputs = document.querySelectorAll("#pit input");
    for (var k = 0; k < pitInputs.length; k++) {
      pitInputs[k].addEventListener("input", renderPit);
      pitInputs[k].addEventListener("change", renderPit);
    }
    document.getElementById("btn-calc-bhxh").addEventListener("click", function () {
      var gross = Number(document.getElementById("pit-gross").value);
      if (!Number.isFinite(gross)) gross = 0;
      var capped = Math.max(0, Math.min(gross, 46800000));
      document.getElementById("pit-ins").value = Math.round(capped * 0.105);
      renderPit();
    });

    document.getElementById("btn-copy-summary").addEventListener("click", function () {
      U.copyTextSafe(buildCopySummary(), "Đã sao chép tóm tắt kết quả!", "Copied calculation summary!");
      U.trackEvent("tool_copy", { tool: "shopee-hkd-2026", tab: activeTab });
    });
    document.getElementById("btn-print-tool").addEventListener("click", function () {
      U.trackEvent("tool_print", { tool: "shopee-hkd-2026", tab: activeTab });
      window.print();
    });
    document.getElementById("btn-reset-tool").addEventListener("click", resetDefaults);

    var initialHash = (window.location.hash || "").replace("#", "");
    setTab(initialHash || "shopee");
    syncSelectLabels();
    renderShopee();
    renderHkd();
    renderPit();

    document.addEventListener("ais:langchange", function () {
      syncSelectLabels();
      renderShopee();
      renderHkd();
      renderPit();
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();"""

    css_shopee_extra = r"""
    .page-head { padding: 28px 0 18px; }
    .page-head h1 { margin: 0 0 8px; font-size: clamp(22px, 3vw, 32px); letter-spacing: -0.02em; }
    .page-head p { margin: 0; color: var(--muted); max-width: 72ch; }
    .toolbar-row { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; justify-content: space-between; margin: 18px 0; }
    .tab-bar { display: flex; gap: 8px; flex-wrap: wrap; }
    .tab-btn {
      min-height: 44px;
      padding: 10px 16px;
      border-radius: 10px;
      border: 1px solid var(--border-strong);
      background: var(--surface);
      color: var(--ink);
      font-weight: 700;
      font-size: 13.5px;
      cursor: pointer;
    }
    .tab-btn[aria-selected="true"] { background: var(--primary); border-color: var(--primary); color: #ffffff; }
    .tool-grid {
      display: grid;
      grid-template-columns: minmax(0, 1.08fr) minmax(0, 0.92fr);
      gap: 20px;
      align-items: start;
    }
    .tool-grid > * { min-width: 0; }
    @media (max-width: 920px) { .tool-grid { grid-template-columns: minmax(0, 1fr); } }
    .panel {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius-lg);
      padding: 20px;
      box-shadow: var(--shadow-sm);
    }
    .panel h2, .panel h3 { margin: 0 0 12px; font-size: 17px; }
    .preset-row { display: flex; gap: 6px; flex-wrap: wrap; margin-bottom: 14px; }
    .chip-btn {
      min-height: 40px;
      padding: 6px 11px;
      border-radius: 999px;
      border: 1px solid var(--border-strong);
      background: var(--surface-alt);
      color: var(--ink);
      font-size: 12px;
      font-weight: 700;
      cursor: pointer;
    }
    .chip-btn[aria-pressed="true"] { background: var(--primary-soft); border-color: var(--primary); color: var(--primary); }
    .form-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(min(100%, 190px), 1fr));
      gap: 12px;
    }
    .field label { display: block; font-size: 12.5px; font-weight: 700; color: var(--muted); margin-bottom: 4px; }
    .field input, .field select {
      width: 100%;
      padding: 9px 10px;
      border: 1px solid var(--border-strong);
      border-radius: 9px;
      background: #ffffff;
      color: var(--ink);
    }
    .kpi-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; margin-bottom: 14px; }
    .kpi-card { background: var(--surface-alt); border: 1px solid var(--border); border-radius: 12px; padding: 12px; }
    .kpi-card .lbl { font-size: 12px; color: var(--muted); font-weight: 700; }
    .big-num { font-size: 22px; font-weight: 900; margin-top: 3px; }
    .val-pos { color: var(--emerald); }
    .val-neg { color: var(--danger); }
    .kv-list { display: grid; gap: 7px; font-size: 13.5px; margin: 12px 0; }
    .kv-row { display: flex; justify-content: space-between; gap: 10px; padding-bottom: 6px; border-bottom: 1px dashed var(--border); }
    .status-banner { padding: 12px 14px; border-radius: 10px; font-weight: 800; font-size: 13.5px; margin-bottom: 14px; }
    .status-banner.good { background: var(--emerald-soft); color: var(--emerald); border: 1px solid #a7f3d0; }
    .status-banner.warn { background: var(--amber-soft); color: var(--amber); border: 1px solid #fde68a; }
    .meter-track {
      position: relative;
      height: 16px;
      background: var(--surface-alt);
      border-radius: 999px;
      border: 1px solid var(--border-strong);
      overflow: hidden;
      margin: 10px 0 6px;
    }
    .meter-fill { height: 100%; width: 0%; transition: width 0.2s ease; }
    .meter-mark {
      position: absolute;
      left: 66.7%;
      top: 0;
      bottom: 0;
      width: 2px;
      background: #dc2626;
    }
    table.data-table { width: 100%; border-collapse: collapse; font-size: 13px; margin-top: 10px; }
    table.data-table th, table.data-table td { padding: 8px 10px; border-bottom: 1px solid var(--border); text-align: left; }
    table.data-table thead th { background: var(--surface-alt); font-weight: 800; }
    table.data-table tr.active-row { background: var(--primary-soft); }
    .upgrade-card {
      margin: 26px 0 40px;
      background: linear-gradient(135deg, #eef2ff 0%, #ecfdf5 100%);
      border: 1px solid #c7d2fe;
      border-radius: var(--radius-lg);
      padding: 20px;
      display: flex;
      gap: 16px;
      align-items: center;
      justify-content: space-between;
      flex-wrap: wrap;
    }
    @page { size: A4 portrait; margin: 12mm; }
    @media print {
      * { -webkit-print-color-adjust: exact !important; print-color-adjust: exact !important; }
      .no-print { display: none !important; }
      body { background: #ffffff; }
      .panel { box-shadow: none; break-inside: avoid; }
      .table-scroll { overflow: visible; }
    }
"""

    return f"""<!DOCTYPE html>
<html lang="vi" data-lang="vi">
<head>
{head_seo}
  <style>
{CSS_SHARED_BASE}
{css_shopee_extra}
  </style>
</head>
<body>
{_render_tool_navbar("shopee-hkd-2026", "#offer-combo-tong-ket-2026")}

  <main class="container">
    <div class="page-head">
      <h1>
        <span class="lang-vi">Bộ Tính Lãi Shopee/TikTok 2026, Thuế HKD 1 Tỷ &amp; TNCN 5 Bậc</span>
        <span class="lang-en">2026 Shopee/TikTok Net Margin, Vietnam 1B HKD Tax &amp; 5-Bracket PIT Calculator</span>
      </h1>
      <p>
        <span class="lang-vi">Miễn phí 100%, không đăng nhập, tính toán hoàn toàn cục bộ trên trình duyệt theo mặt bằng phí sàn 2026 và khung chính sách thuế HKD / TNCN 2026.</span>
        <span class="lang-en">100% free, zero-login browser calculator implementing the exact 2026 Shopee/TikTok return-adjusted profit model, 1B VND HKD threshold, and 5-bracket PIT schedule.</span>
      </p>
    </div>

    <div class="disclaimer-box" style="margin-bottom:16px;">
      <span class="lang-vi">⚠️ {e(TAX_DISCLAIMER_VI)}</span>
      <span class="lang-en">⚠️ {e(TAX_DISCLAIMER_EN)}</span>
    </div>

    <div class="toolbar-row no-print">
      <div class="tab-bar" role="tablist">
        <button type="button" class="tab-btn" role="tab" data-tool-tab="shopee" aria-selected="true">
          <span class="lang-vi">1. Lãi Shopee/TikTok 2026</span><span class="lang-en">1. Shopee/TikTok Margin</span>
        </button>
        <button type="button" class="tab-btn" role="tab" data-tool-tab="hkd" aria-selected="false">
          <span class="lang-vi">2. Thuế HKD 1 Tỷ &amp; Hoàn 1.5%</span><span class="lang-en">2. HKD 1B Tax &amp; 1.5% Refund</span>
        </button>
        <button type="button" class="tab-btn" role="tab" data-tool-tab="pit" aria-selected="false">
          <span class="lang-vi">3. Thuế TNCN 5 Bậc 2026</span><span class="lang-en">3. 2026 5-Bracket PIT</span>
        </button>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        <button type="button" id="btn-copy-summary" class="btn btn-outline btn-sm">📋 <span class="lang-vi">Sao chép tóm tắt</span><span class="lang-en">Copy Summary</span></button>
        <button type="button" id="btn-print-tool" class="btn btn-outline btn-sm">🖨️ <span class="lang-vi">In / Lưu PDF</span><span class="lang-en">Print / PDF</span></button>
        <button type="button" id="btn-reset-tool" class="btn btn-outline btn-sm">↺ Reset</button>
      </div>
    </div>

    <!-- TAB 1: SHOPEE / TIKTOK 2026 -->
    <section id="shopee" class="tool-grid">
      <div class="panel">
        <h2><span class="lang-vi">Thông Số Đơn Hàng &amp; Hoàn Hủy 2026</span><span class="lang-en">2026 Order &amp; Return Parameters</span></h2>
        <div class="preset-row no-print">
          <button type="button" class="chip-btn" data-preset="shopee_standard" aria-pressed="false"><span class="lang-vi">Shopee Thường (~19.5%)</span><span class="lang-en">Shopee Standard (~19.5%)</span></button>
          <button type="button" class="chip-btn" data-preset="shopee_xtra" aria-pressed="false">Shopee Xtra (~24.5%)</button>
          <button type="button" class="chip-btn" data-preset="shopee_mall" aria-pressed="false">Shopee Mall + Aff (~28.5%)</button>
          <button type="button" class="chip-btn" data-preset="tiktok_standard" aria-pressed="false"><span class="lang-vi">TikTok Thường (~21.0%)</span><span class="lang-en">TikTok Standard (~21.0%)</span></button>
          <button type="button" class="chip-btn" data-preset="tiktok_affiliate" aria-pressed="false">TikTok + KOC (~29.0%)</button>
        </div>
        <div class="form-grid">
          <div class="field"><label for="sp-price"><span class="lang-vi">Giá bán niêm yết (VNĐ)</span><span class="lang-en">Selling Price (VND)</span></label><input id="sp-price" type="number" min="0" step="1000" value="250000" /></div>
          <div class="field"><label for="sp-cogs"><span class="lang-vi">Giá vốn COGS (VNĐ)</span><span class="lang-en">Unit COGS (VND)</span></label><input id="sp-cogs" type="number" min="0" step="1000" value="90000" /></div>
          <div class="field"><label for="sp-fee-pct"><span class="lang-vi">Tổng phí sàn (%)</span><span class="lang-en">Platform Fees (%)</span></label><input id="sp-fee-pct" type="number" min="0" max="100" step="0.5" value="20" /></div>
          <div class="field"><label for="sp-fixed-fee"><span class="lang-vi">Phí cố định/đơn (VNĐ)</span><span class="lang-en">Fixed Order Fee (VND)</span></label><input id="sp-fixed-fee" type="number" min="0" step="500" value="3000" /></div>
          <div class="field"><label for="sp-tax-pct"><span class="lang-vi">Thuế sàn khấu trừ (%)</span><span class="lang-en">Tax Withholding (%)</span></label><input id="sp-tax-pct" type="number" min="0" max="100" step="0.1" value="1.5" /></div>
          <div class="field"><label for="sp-voucher"><span class="lang-vi">Voucher shop tài trợ (VNĐ)</span><span class="lang-en">Shop Voucher (VND)</span></label><input id="sp-voucher" type="number" min="0" step="1000" value="10000" /></div>
          <div class="field"><label for="sp-aff-pct"><span class="lang-vi">Hoa hồng Affiliate/KOC (%)</span><span class="lang-en">Affiliate Commission (%)</span></label><input id="sp-aff-pct" type="number" min="0" max="100" step="0.5" value="5" /></div>
          <div class="field"><label for="sp-pack"><span class="lang-vi">Đóng gói &amp; nhân công (VNĐ)</span><span class="lang-en">Packaging Cost (VND)</span></label><input id="sp-pack" type="number" min="0" step="500" value="6000" /></div>
          <div class="field"><label for="sp-ads"><span class="lang-vi">Quảng cáo Ads/đơn (VNĐ)</span><span class="lang-en">Ads per Order (VND)</span></label><input id="sp-ads" type="number" min="0" step="1000" value="25000" /></div>
          <div class="field"><label for="sp-ret-pct"><span class="lang-vi">Tỷ lệ hoàn/bom hàng (%)</span><span class="lang-en">Return Rate (%)</span></label><input id="sp-ret-pct" type="number" min="0" max="100" step="1" value="10" /></div>
          <div class="field"><label for="sp-rev-ship"><span class="lang-vi">Phí ship hoàn/đơn hoàn (VNĐ)</span><span class="lang-en">Reverse Shipping (VND)</span></label><input id="sp-rev-ship" type="number" min="0" step="1000" value="20000" /></div>
          <div class="field"><label for="sp-dmg-pct"><span class="lang-vi">% Hàng hoàn bị hư/không bán lại</span><span class="lang-en">Damaged Return COGS (%)</span></label><input id="sp-dmg-pct" type="number" min="0" max="100" step="5" value="20" /></div>
          <div class="field"><label for="sp-orders"><span class="lang-vi">Sản lượng đặt/tháng (đơn)</span><span class="lang-en">Monthly Orders Placed</span></label><input id="sp-orders" type="number" min="0" step="10" value="300" /></div>
        </div>
      </div>

      <div style="display:grid;gap:16px;">
        <div class="panel">
          <h2><span class="lang-vi">Kết Quả Lãi Ròng Kỳ Vọng</span><span class="lang-en">Expected Net Profit Summary</span></h2>
          <div class="kpi-grid">
            <div class="kpi-card">
              <div class="lbl"><span class="lang-vi">Lãi ròng kỳ vọng / đơn đặt</span><span class="lang-en">Expected Net Profit / Order</span></div>
              <div id="sp-out-profit" class="big-num tnum">--</div>
            </div>
            <div class="kpi-card">
              <div class="lbl"><span class="lang-vi">Biên lãi ròng / doanh thu</span><span class="lang-en">Net Margin %</span></div>
              <div id="sp-out-margin" class="big-num tnum">--</div>
            </div>
            <div class="kpi-card">
              <div class="lbl">Break-even ROAS</div>
              <div id="sp-out-roas" class="big-num tnum">--</div>
            </div>
            <div class="kpi-card">
              <div class="lbl"><span class="lang-vi">CPA tối đa (Hòa vốn Ads)</span><span class="lang-en">Max Break-Even CPA</span></div>
              <div id="sp-out-cpa" class="big-num tnum">--</div>
            </div>
          </div>
          <div class="kv-list tnum">
            <div class="kv-row"><span><span class="lang-vi">Doanh thu thuần sau voucher</span><span class="lang-en">Net Revenue After Voucher</span></span><strong id="sp-out-netrev">--</strong></div>
            <div class="kv-row"><span><span class="lang-vi">Tổng phí sàn + Affiliate + Thuế</span><span class="lang-en">Total Platform Fees &amp; Tax</span></span><strong id="sp-out-fees">--</strong></div>
            <div class="kv-row"><span><span class="lang-vi">Lãi nếu giao thành công</span><span class="lang-en">Profit if Delivered</span></span><strong id="sp-out-deliv">--</strong></div>
            <div class="kv-row"><span><span class="lang-vi">Lỗ chìm nếu bị hoàn hàng</span><span class="lang-en">Sunk Loss if Returned</span></span><strong id="sp-out-sunk" class="val-neg">--</strong></div>
            <div class="kv-row"><span><span class="lang-vi">Thuế sàn khấu trừ/đơn giao</span><span class="lang-en">Withheld Tax / Delivered</span></span><strong id="sp-out-tax-unit">--</strong></div>
          </div>
          <h3><span class="lang-vi">Dự Báo Theo Lô Hàng Tháng</span><span class="lang-en">Monthly Batch Projection</span></h3>
          <div class="kv-list tnum">
            <div class="kv-row"><span><span class="lang-vi">Đơn giao thành công / Đơn hoàn</span><span class="lang-en">Delivered / Returned Orders</span></span><strong id="sp-b-deliv">--</strong></div>
            <div class="kv-row"><span><span class="lang-vi">Doanh thu thực thu tháng</span><span class="lang-en">Monthly Net Revenue</span></span><strong id="sp-b-rev">--</strong></div>
            <div class="kv-row"><span><span class="lang-vi">Lợi nhuận ròng kỳ vọng tháng</span><span class="lang-en">Expected Monthly Profit</span></span><strong id="sp-b-profit">--</strong></div>
            <div class="kv-row"><span><span class="lang-vi">Thuế sàn tạm khấu trừ 1.5%/tháng</span><span class="lang-en">Monthly Tax Withheld</span></span><strong id="sp-b-tax">--</strong></div>
            <div class="kv-row"><span><span class="lang-vi">Tổng thiệt hại do hoàn hàng/tháng</span><span class="lang-en">Monthly Return Sunk Loss</span></span><strong id="sp-b-retloss" class="val-neg">--</strong></div>
          </div>
        </div>

        <div class="panel">
          <h3>🎯 <span class="lang-vi">Giải Ngược Giá Bán Tối Ưu (Reverse Pricing)</span><span class="lang-en">Reverse Selling Price Solver</span></h3>
          <div class="form-grid" style="margin-bottom:12px;">
            <div class="field">
              <label for="sv-mode"><span class="lang-vi">Mục tiêu</span><span class="lang-en">Target Mode</span></label>
              <select id="sv-mode">
                <option value="margin">Biên lãi ròng mục tiêu (%)</option>
                <option value="profit">Lãi kỳ vọng mục tiêu / đơn (VNĐ)</option>
              </select>
            </div>
            <div class="field">
              <label for="sv-target"><span class="lang-vi">Giá trị mục tiêu (% hoặc VNĐ)</span><span class="lang-en">Target Value (% or VND)</span></label>
              <input id="sv-target" type="number" step="1" value="20" />
            </div>
          </div>
          <div class="kv-list tnum">
            <div class="kv-row"><span><span class="lang-vi">Giá bán hòa vốn (Lãi = 0)</span><span class="lang-en">Break-Even Price</span></span><strong id="sv-be-price">--</strong></div>
            <div class="kv-row"><span><span class="lang-vi">Giá bán tối thiểu đạt mục tiêu</span><span class="lang-en">Recommended Target Price</span></span><strong id="sv-req-price" class="val-pos">--</strong></div>
          </div>
          <button type="button" id="btn-apply-solved" class="btn btn-primary btn-sm no-print">
            <span class="lang-vi">Áp dụng giá bán này vào bảng tính ↑</span>
            <span class="lang-en">Apply Recommended Price ↑</span>
          </button>
        </div>
      </div>
    </section>

    <!-- TAB 2: HKD 2026 -->
    <section id="hkd" class="tool-grid" hidden>
      <div class="panel">
        <h2><span class="lang-vi">Doanh Thu Đa Kênh Năm 2026 (Hộ Kinh Doanh)</span><span class="lang-en">2026 Multi-Channel Annual Revenue (HKD)</span></h2>
        <div class="form-grid">
          <div class="field"><label for="hkd-shopee"><span class="lang-vi">Shopee (VNĐ/năm)</span><span class="lang-en">Shopee (VND/yr)</span></label><input id="hkd-shopee" type="number" min="0" step="10000000" value="600000000" /></div>
          <div class="field"><label for="hkd-tiktok"><span class="lang-vi">TikTok Shop (VNĐ/năm)</span><span class="lang-en">TikTok Shop (VND/yr)</span></label><input id="hkd-tiktok" type="number" min="0" step="10000000" value="200000000" /></div>
          <div class="field"><label for="hkd-fb"><span class="lang-vi">Facebook / Zalo (VNĐ/năm)</span><span class="lang-en">Facebook / Zalo (VND/yr)</span></label><input id="hkd-fb" type="number" min="0" step="10000000" value="150000000" /></div>
          <div class="field"><label for="hkd-offline"><span class="lang-vi">Bán tại cửa hàng / Offline (VNĐ/năm)</span><span class="lang-en">Offline / Direct Sales (VND/yr)</span></label><input id="hkd-offline" type="number" min="0" step="10000000" value="50000000" /></div>
          <div class="field" style="grid-column:1 / -1;">
            <label for="hkd-sector"><span class="lang-vi">Nhóm ngành nghề tính thuế (Thông tư 40 / TT 152/2025)</span><span class="lang-en">Business Sector Tax Rates</span></label>
            <select id="hkd-sector">
              <option value="goods">Phân phối, cung cấp hàng hóa (Shopee/TikTok/Bán lẻ — 1% GTGT + 0.5% TNCN)</option>
              <option value="services">Dịch vụ, tư vấn, thiết kế, xây dựng không bao thầu NVL (5% GTGT + 2% TNCN)</option>
              <option value="production">Sản xuất, vận tải, ăn uống F&amp;B, dịch vụ gắn hàng hóa (3% GTGT + 1.5% TNCN)</option>
              <option value="other">Hoạt động kinh doanh khác (2% GTGT + 1% TNCN)</option>
            </select>
          </div>
          <div class="field">
            <label for="hkd-withhold-pct"><span class="lang-vi">Thuế sàn đã tạm khấu trừ (%) — NĐ 117/2025</span><span class="lang-en">Platform Withholding Rate (%)</span></label>
            <input id="hkd-withhold-pct" type="number" min="0" max="100" step="0.1" value="1.5" />
          </div>
          <div class="field" style="display:flex;align-items:flex-end;">
            <label style="display:flex;align-items:center;gap:8px;cursor:pointer;margin:0;padding:10px 0;">
              <input id="hkd-profit-method" type="checkbox" style="width:auto;" />
              <span><span class="lang-vi">Áp dụng PP lợi nhuận (S2b–S2e-HKD)</span><span class="lang-en">Opt into Profit Method (S2b–S2e-HKD)</span></span>
            </label>
          </div>
        </div>
        <div style="margin-top:16px;">
          <div style="display:flex;justify-content:space-between;font-size:12px;font-weight:700;color:var(--muted);">
            <span>0</span><span style="color:#dc2626;"><span class="lang-vi">Ngưỡng 1 tỷ VNĐ (NĐ 68/141/2026)</span><span class="lang-en">1B VND Threshold (Decree 68/141/2026)</span></span><span><span class="lang-vi">1.5 tỷ+</span><span class="lang-en">1.5B+</span></span>
          </div>
          <div class="meter-track">
            <div id="hkd-meter-fill" class="meter-fill"></div>
            <div class="meter-mark" title="1 tỷ VND"></div>
          </div>
          <div id="hkd-headroom" class="tnum" style="font-size:13px;font-weight:700;color:var(--muted);">--</div>
        </div>
      </div>

      <div class="panel">
        <h2><span class="lang-vi">Kết Quả Rà Soát Thuế HKD 2026 &amp; Hoàn Thuế 1.5%</span><span class="lang-en">2026 HKD Tax &amp; Refund Summary</span></h2>
        <div id="hkd-status-badge" class="status-banner good">--</div>
        <div class="kpi-card" style="margin-bottom:14px;">
          <div id="hkd-balance-lbl" class="lbl">--</div>
          <div id="hkd-balance-val" class="big-num tnum">--</div>
        </div>
        <div class="kv-list tnum">
          <div class="kv-row"><span><span class="lang-vi">Tổng doanh thu đa kênh năm 2026</span><span class="lang-en">Total 2026 Multi-Channel Revenue</span></span><strong id="hkd-out-total">--</strong></div>
          <div class="kv-row"><span><span class="lang-vi">Sổ kế toán bắt buộc (TT 152/2025)</span><span class="lang-en">Mandatory Book (TT 152/2025)</span></span><strong id="hkd-out-book" class="mono">--</strong></div>
          <div class="kv-row"><span><span class="lang-vi">Thuế GTGT ước tính</span><span class="lang-en">Estimated VAT</span></span><strong id="hkd-out-vat">--</strong></div>
          <div class="kv-row"><span><span class="lang-vi">Thuế TNCN trước giảm</span><span class="lang-en">Gross PIT (Before Cut)</span></span><strong id="hkd-out-pit-gross">--</strong></div>
          <div class="kv-row"><span><span class="lang-vi">Giảm 30% TNCN (NQ 43/2026 &amp; NĐ 398/2026)</span><span class="lang-en">30% PIT Reduction (&lt;= 10B)</span></span><strong id="hkd-out-pit-cut" class="val-pos">--</strong></div>
          <div class="kv-row"><span><span class="lang-vi">Thuế TNCN sau giảm</span><span class="lang-en">Net PIT Payable</span></span><strong id="hkd-out-pit-net">--</strong></div>
          <div class="kv-row"><span><span class="lang-vi">Tổng thuế phải nộp (sau giảm)</span><span class="lang-en">Total Tax Payable (Net)</span></span><strong id="hkd-out-tax-total">--</strong></div>
          <div class="kv-row"><span><span class="lang-vi">Thuế sàn Shopee/TikTok đã khấu trừ</span><span class="lang-en">Platform Tax Already Withheld</span></span><strong id="hkd-out-withheld">--</strong></div>
        </div>
        <div style="font-size:12.5px;color:var(--muted);background:var(--surface-alt);padding:10px 12px;border-radius:10px;">
          <strong><span class="lang-vi">Checklist quyết toán 31/01/2027:</span><span class="lang-en">Jan 31, 2027 Reconciliation Checklist:</span></strong>
          <span class="lang-vi"> (1) Xuất sao kê doanh thu &amp; chứng từ khấu trừ 1.5% từ Shopee/TikTok; (2) Ghi đủ sổ S1a-HKD hoặc S2a-HKD; (3) Nộp tờ khai / đề nghị hoàn thuế qua eTax Mobile hoặc thuedientu.gdt.gov.vn.</span>
          <span class="lang-en"> (1) Export annual platform revenue &amp; 1.5% withholding statements; (2) Maintain S1a-HKD or S2a-HKD ledger; (3) Confirm official filings/refunds via eTax Mobile or thuedientu.gdt.gov.vn.</span>
        </div>
      </div>
    </section>

    <!-- TAB 3: 5-BRACKET PIT 2026 -->
    <section id="pit" class="tool-grid" hidden>
      <div class="panel">
        <h2><span class="lang-vi">Thu Nhập &amp; Giảm Trừ Gia Cảnh 2026 (Luật 109/2025/QH15)</span><span class="lang-en">2026 Monthly Income &amp; Deductions</span></h2>
        <div class="form-grid">
          <div class="field"><label for="pit-gross"><span class="lang-vi">Thu nhập Gross hàng tháng (VNĐ)</span><span class="lang-en">Monthly Gross Income (VND)</span></label><input id="pit-gross" type="number" min="0" step="1000000" value="35000000" /></div>
          <div class="field"><label for="pit-ins"><span class="lang-vi">Bảo hiểm bắt buộc BHXH/BHYT/BHTN (VNĐ)</span><span class="lang-en">Mandatory Insurance (VND)</span></label><input id="pit-ins" type="number" min="0" step="100000" value="3675000" /></div>
          <div class="field"><label for="pit-deps"><span class="lang-vi">Số người phụ thuộc (6.2tr/người)</span><span class="lang-en">Dependents (6.2M/person)</span></label><input id="pit-deps" type="number" min="0" max="20" step="1" value="0" /></div>
        </div>
        <div style="margin-top:12px;" class="no-print">
          <button type="button" id="btn-calc-bhxh" class="btn btn-outline btn-sm">
            <span class="lang-vi">Tự tính nhanh 10.5% BHXH/BHYT/BHTN</span><span class="lang-en">Auto-Estimate 10.5% Insurance</span>
          </button>
        </div>
        <div class="kv-list tnum" style="margin-top:16px;">
          <div class="kv-row"><span><span class="lang-vi">Giảm trừ bản thân (2026)</span><span class="lang-en">Self Deduction (2026)</span></span><strong>15.500.000 đ</strong></div>
          <div class="kv-row"><span><span class="lang-vi">Tổng các khoản giảm trừ</span><span class="lang-en">Total Deductions</span></span><strong id="pit-out-deduct">--</strong></div>
          <div class="kv-row"><span><span class="lang-vi">Thu nhập tính thuế (T)</span><span class="lang-en">Taxable Income (T)</span></span><strong id="pit-out-taxable">--</strong></div>
          <div class="kv-row"><span><span class="lang-vi">Tham chiếu khấu trừ 10% vãng lai Freelance</span><span class="lang-en">Ref: 10% Freelance Withholding</span></span><strong id="pit-out-fl10">--</strong></div>
        </div>
      </div>

      <div class="panel">
        <h2><span class="lang-vi">Bảng Tính Lũy Tiến 5 Bậc 2026</span><span class="lang-en">2026 5-Bracket Progressive PIT Breakdown</span></h2>
        <div class="kpi-grid">
          <div class="kpi-card">
            <div class="lbl"><span class="lang-vi">Thuế TNCN / tháng</span><span class="lang-en">Monthly PIT</span></div>
            <div id="pit-out-tax" class="big-num tnum val-neg">--</div>
          </div>
          <div class="kpi-card">
            <div class="lbl"><span class="lang-vi">Thực nhận Net / tháng</span><span class="lang-en">Net Take-Home / Month</span></div>
            <div id="pit-out-net" class="big-num tnum val-pos">--</div>
          </div>
          <div class="kpi-card">
            <div class="lbl"><span class="lang-vi">Thuế suất hiệu dụng</span><span class="lang-en">Effective Tax Rate</span></div>
            <div id="pit-out-eff" class="big-num tnum">--</div>
          </div>
          <div class="kpi-card">
            <div class="lbl"><span class="lang-vi">Cả năm (Thuế / Thực nhận)</span><span class="lang-en">Annual (PIT / Net)</span></div>
            <div id="pit-out-annual" class="tnum" style="font-size:13px;font-weight:800;margin-top:6px;">--</div>
          </div>
        </div>
        <div class="table-scroll">
          <table class="data-table">
            <thead>
              <tr>
                <th><span class="lang-vi">Bậc</span><span class="lang-en">Lvl</span></th>
                <th><span class="lang-vi">Thu nhập tính thuế/tháng</span><span class="lang-en">Taxable Slice</span></th>
                <th>%</th>
                <th><span class="lang-vi">Phần chịu thuế</span><span class="lang-en">Income in Bracket</span></th>
                <th><span class="lang-vi">Thuế</span><span class="lang-en">Tax</span></th>
              </tr>
            </thead>
            <tbody id="pit-bracket-body"></tbody>
          </table>
        </div>
      </div>
    </section>

    <aside class="upgrade-card no-print">
      <div>
        <h3 style="margin:0 0 6px;">
          <span class="lang-vi">Cần quản lý hàng trăm SKU, sổ Excel S1a/S2a-HKD &amp; Kế hoạch nhập hàng Tết 2027?</span>
          <span class="lang-en">Need Multi-SKU Offline Tracking + Formula-Driven S1a/S2a-HKD Excel &amp; Tet 2027 Sheets?</span>
        </h3>
        <p style="margin:0;color:var(--muted);font-size:14px;">
          <span class="lang-vi">Nâng cấp lên <strong>Combo Tổng Kết 2026 &amp; Tết 2027 (249.000đ)</strong> gồm cả 3 App Pro Offline + File .xlsx công thức sống + Apps Script tự động gửi hóa đơn.</span>
          <span class="lang-en">Upgrade to the <strong>249,000 VND Hero Bundle</strong> (all 3 Offline Pro Apps + Excel/Sheets workbooks + Apps Script) or grab <strong>ShopMargin Pro</strong> standalone for 99,000 VND.</span>
        </p>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        <a class="btn btn-primary" href="../index.html#offer-combo-tong-ket-2026" data-track="upgrade_cta_click" data-track-meta="tool_shopee_combo">
          <span class="lang-vi">Xem Combo 249k →</span><span class="lang-en">View 249k Combo →</span>
        </a>
        <a class="btn btn-outline" href="../index.html#offer-smallshop-profit-margin-calc" data-track="upgrade_cta_click" data-track-meta="tool_shopee_single">
          <span class="lang-vi">ShopMargin Pro (99k)</span><span class="lang-en">ShopMargin Pro (99k)</span>
        </a>
      </div>
    </aside>
  </main>

  <div id="ais-toast" class="toast" role="status" aria-live="polite"></div>

  <script id="ais-calc-engine">
{JS_CALC_ENGINE}
  </script>
  <script id="ais-shared-utils">
{JS_SHARED_BROWSER_UTILS}
  </script>
  <script id="ais-shopee-app">
{js_shopee_app}
  </script>
</body>
</html>
"""


# =============================================================================
# Section 5C: Free Tool 2 — docs/tools/billcraft-lite.html
# =============================================================================

JS_BILLCRAFT_ENGINE = r"""(function (root) {
  "use strict";

  var toNum = function (v, fallback) {
    if (fallback === undefined) fallback = 0;
    if (v === "" || v === null || v === undefined) return fallback;
    var n = Number(v);
    return Number.isFinite(n) ? n : fallback;
  };
  var nonNeg = function (v) { return Math.max(0, toNum(v, 0)); };
  var clampPct = function (v) { return Math.min(100, Math.max(0, toNum(v, 0))); };

  function calcInvoiceTotals(input) {
    var inp = input || {};
    var items = Array.isArray(inp.items) ? inp.items : [];
    var subtotal = 0;
    for (var i = 0; i < items.length; i++) {
      var it = items[i] || {};
      subtotal += nonNeg(it.qty) * nonNeg(it.price);
    }
    var discountPct = clampPct(inp.discountPct);
    var taxPct = clampPct(inp.taxPct);
    var discountAmount = (subtotal * discountPct) / 100;
    var taxableAmount = Math.max(0, subtotal - discountAmount);
    var taxAmount = (taxableAmount * taxPct) / 100;
    var grandTotal = taxableAmount + taxAmount;
    return {
      subtotal: subtotal,
      discountPct: discountPct,
      discountAmount: discountAmount,
      taxableAmount: taxableAmount,
      taxPct: taxPct,
      taxAmount: taxAmount,
      grandTotal: grandTotal
    };
  }

  function buildVietQrUrl(input) {
    var inp = input || {};
    var bank = String(inp.bankCode || "").trim();
    var acc = String(inp.accountNo || "").trim().replace(/\s+/g, "");
    if (!bank || !acc) return "";
    var amount = Math.max(0, Math.round(toNum(inp.amount, 0)));
    var addInfo = String(inp.addInfo || "").trim();
    var accountName = String(inp.accountName || "").trim();
    var parts = ["amount=" + amount];
    if (addInfo) parts.push("addInfo=" + encodeURIComponent(addInfo));
    if (accountName) parts.push("accountName=" + encodeURIComponent(accountName));
    return (
      "https://img.vietqr.io/image/" +
      encodeURIComponent(bank) +
      "-" +
      encodeURIComponent(acc) +
      "-compact2.png?" +
      parts.join("&")
    );
  }

  var AISBillCraftLite = {
    calcInvoiceTotals: calcInvoiceTotals,
    buildVietQrUrl: buildVietQrUrl
  };
  root.AISBillCraftLite = AISBillCraftLite;
  if (typeof module !== "undefined" && module.exports) {
    module.exports = AISBillCraftLite;
  }
})(typeof globalThis !== "undefined" ? globalThis : this);"""


def render_billcraft_lite_tool_html(cfg: StorefrontConfig) -> str:
    e = lambda s: html.escape(s, quote=True)
    json_ld = {
        "@context": "https://schema.org",
        "@type": "SoftwareApplication",
        "name": "BillCraft Lite — Free Bilingual A4 Invoice & VietQR Builder",
        "applicationCategory": "BusinessApplication",
        "operatingSystem": "Web",
        "isAccessibleForFree": True,
        "url": f"{cfg.site_base_url}tools/billcraft-lite.html",
        "image": f"{cfg.site_base_url}og-preview.png",
        "inLanguage": ["vi", "en"],
        "offers": {
            "@type": "Offer",
            "price": "0",
            "priceCurrency": "VND",
            "availability": "https://schema.org/InStock",
        },
    }
    head_seo = render_seo_head(
        cfg,
        title="BillCraft Lite — Tạo Hóa Đơn, Báo Giá A4 & VietQR Trực Tiếp Miễn Phí",
        description=(
            "Công cụ trình duyệt miễn phí tạo hóa đơn, báo giá, biên nhận song ngữ VI/EN khổ A4 "
            "kèm mã VietQR đúng tỉ lệ 540×640, tự tính chiết khấu/VAT và in xuất PDF sắc nét."
        ),
        rel_path="tools/billcraft-lite.html",
        favicon_href="../favicon.svg",
        json_ld=json_ld,
    )

    js_billcraft_app = r"""(function () {
  "use strict";
  if (typeof document === "undefined") return;

  var ENG = window.AISBillCraftLite;
  var U = window.AISUtils;

  var BANK_NAMES = {
    MB: "MB Bank", VCB: "Vietcombank", TCB: "Techcombank", ACB: "ACB",
    BIDV: "BIDV", ICB: "VietinBank", VPB: "VPBank", TPB: "TPBank",
    VIB: "VIB", MSB: "MSB", SHB: "SHB"
  };

  var items = [
    { desc: "Thiết kế giao diện Landing Page / UI Design", qty: 1, price: 3000000 },
    { desc: "Tối ưu tốc độ & cấu hình biểu mẫu liên hệ", qty: 1, price: 500000 }
  ];
  var userCustomizedDocNo = false;

  function todayIso(offsetDays) {
    var d = new Date();
    d.setDate(d.getDate() + (offsetDays || 0));
    var y = d.getFullYear();
    var m = String(d.getMonth() + 1).padStart(2, "0");
    var day = String(d.getDate()).padStart(2, "0");
    return y + "-" + m + "-" + day;
  }

  function nonNeg(v) {
    var n = Number(v);
    return Number.isFinite(n) && n > 0 ? n : 0;
  }

  function formatMoney(amount, currency) {
    var raw = Number(amount);
    var n = Number.isFinite(raw) ? raw : 0;
    var sign = n < 0 ? "-" : "";
    var absVal = Math.abs(n);
    if (currency === "VND") {
      var rVnd = Math.round(absVal);
      return (rVnd === 0 ? "" : sign) + U.fmtNumber(rVnd) + " VNĐ";
    }
    if (currency === "JPY") {
      var rJpy = Math.round(absVal);
      return (rJpy === 0 ? "" : sign) + "¥" + U.fmtNumber(rJpy);
    }
    var syms = { USD: "$", EUR: "€", GBP: "£" };
    var sym = Object.prototype.hasOwnProperty.call(syms, currency) ? syms[currency] : "";
    var rDec = Math.round(absVal * 100) / 100;
    return (rDec === 0 ? "" : sign) + sym + rDec.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }

  function syncBillCraftLabels() {
    var lang = U.getLang();
    var bankSel = document.getElementById("bc-bank");
    if (bankSel) {
      for (var i = 0; i < bankSel.options.length; i++) {
        if (bankSel.options[i].value === "") {
          bankSel.options[i].textContent = lang === "en" ? "-- Hide VietQR --" : "-- Không hiện VietQR --";
        }
      }
    }
    var accEl = document.getElementById("bc-bank-acc");
    if (accEl) accEl.placeholder = lang === "en" ? "Enter your bank account no for VietQR" : "Nhập STK của bạn để hiện VietQR";
    var ownerEl = document.getElementById("bc-bank-owner");
    if (ownerEl) ownerEl.placeholder = lang === "en" ? "Leave blank if optional on QR" : "Để trống nếu không cần gắn vào QR";
    var memoEl = document.getElementById("bc-qr-memo");
    if (memoEl) memoEl.placeholder = lang === "en" ? "e.g. PAY INV-2026-001" : "VD: TT INV-2026-001";
    var extraEl = document.getElementById("bc-pay-extra");
    if (extraEl) extraEl.placeholder = lang === "en" ? "Optional (PayPal / Wise / IBAN)" : "Tùy chọn / Optional";
  }

  function renderEditorRows() {
    var wrap = document.getElementById("bc-items-list");
    wrap.innerHTML = "";
    var lang = U.getLang();
    for (var i = 0; i < items.length; i++) {
      (function (idx) {
        var row = document.createElement("div");
        row.className = "item-edit-row";

        var desc = document.createElement("input");
        desc.type = "text";
        desc.value = items[idx].desc;
        desc.placeholder = lang === "en" ? "Item description" : "Mô tả hạng mục";
        desc.setAttribute("aria-label", (lang === "en" ? "Item description " : "Mô tả hạng mục ") + (idx + 1));
        desc.addEventListener("input", function () { items[idx].desc = this.value; renderPreview(); });

        var qty = document.createElement("input");
        qty.type = "number";
        qty.min = "0";
        qty.step = "1";
        qty.value = items[idx].qty;
        qty.placeholder = lang === "en" ? "Qty" : "SL";
        qty.setAttribute("aria-label", (lang === "en" ? "Quantity " : "Số lượng ") + (idx + 1));
        qty.addEventListener("input", function () { items[idx].qty = Number(this.value) || 0; renderPreview(); });

        var price = document.createElement("input");
        price.type = "number";
        price.min = "0";
        price.step = "1000";
        price.value = items[idx].price;
        price.placeholder = lang === "en" ? "Unit price" : "Đơn giá";
        price.setAttribute("aria-label", (lang === "en" ? "Unit price " : "Đơn giá ") + (idx + 1));
        price.addEventListener("input", function () { items[idx].price = Number(this.value) || 0; renderPreview(); });

        var del = document.createElement("button");
        del.type = "button";
        del.className = "btn btn-outline btn-sm";
        del.textContent = "×";
        del.setAttribute("aria-label", (lang === "en" ? "Remove item " : "Xóa hạng mục ") + (idx + 1));
        del.disabled = items.length <= 1;
        del.addEventListener("click", function () {
          if (items.length > 1) {
            items.splice(idx, 1);
            renderEditorRows();
            renderPreview();
          }
        });

        row.appendChild(desc);
        row.appendChild(qty);
        row.appendChild(price);
        row.appendChild(del);
        wrap.appendChild(row);
      })(i);
    }
  }

  function renderPreview() {
    var lang = U.getLang();
    var docType = document.getElementById("bc-type").value;
    var docNo = document.getElementById("bc-docno").value.trim() || "INV-" + new Date().getFullYear() + "-001";
    var currency = document.getElementById("bc-currency").value;
    var issueDate = document.getElementById("bc-issue").value;
    var dueDate = document.getElementById("bc-due").value;
    var status = document.getElementById("bc-status").value;
    var sender = document.getElementById("bc-sender").value;
    var senderInfo = document.getElementById("bc-sender-info").value;
    var client = document.getElementById("bc-client").value;
    var clientInfo = document.getElementById("bc-client-info").value;
    var discPct = Number(document.getElementById("bc-discount").value) || 0;
    var taxPct = Number(document.getElementById("bc-tax").value) || 0;
    var note = document.getElementById("bc-note").value;

    var titles = {
      INVOICE: lang === "en" ? "INVOICE" : "HÓA ĐƠN THANH TOÁN",
      QUOTATION: lang === "en" ? "QUOTATION" : "BẢNG BÁO GIÁ",
      RECEIPT: lang === "en" ? "PAYMENT RECEIPT" : "BIÊN NHẬN THANH TOÁN"
    };
    var statusMap = {
      unpaid: lang === "en" ? "UNPAID" : "CHƯA THANH TOÁN",
      paid: lang === "en" ? "PAID" : "ĐÃ THANH TOÁN",
      draft: lang === "en" ? "DRAFT" : "BẢN NHÁP"
    };

    document.getElementById("pv-title").textContent =
      Object.prototype.hasOwnProperty.call(titles, docType) ? titles[docType] : titles.INVOICE;
    document.getElementById("pv-docno").textContent = "#" + docNo;
    var stBadge = document.getElementById("pv-status");
    stBadge.textContent =
      Object.prototype.hasOwnProperty.call(statusMap, status) ? statusMap[status] : statusMap.unpaid;
    stBadge.className = "status-chip st-" + (Object.prototype.hasOwnProperty.call(statusMap, status) ? status : "unpaid");
    document.getElementById("pv-issue").textContent = issueDate || "-";
    document.getElementById("pv-due").textContent = dueDate || "-";
    document.getElementById("pv-sender").textContent = sender || (lang === "en" ? "Your Studio / Shop" : "Tên Shop / Freelancer");
    document.getElementById("pv-sender-info").textContent = senderInfo;
    document.getElementById("pv-client").textContent = client || (lang === "en" ? "Client Name" : "Tên Khách Hàng");
    document.getElementById("pv-client-info").textContent = clientInfo;

    var tbody = document.getElementById("pv-tbody");
    tbody.innerHTML = "";
    for (var i = 0; i < items.length; i++) {
      var q = nonNeg(items[i].qty);
      var p = nonNeg(items[i].price);
      var tr = document.createElement("tr");
      var td1 = document.createElement("td");
      td1.textContent = items[i].desc || "-";
      var td2 = document.createElement("td");
      td2.className = "tnum num-col";
      td2.textContent = String(q);
      var td3 = document.createElement("td");
      td3.className = "tnum num-col";
      td3.textContent = formatMoney(p, currency);
      var td4 = document.createElement("td");
      td4.className = "tnum num-col";
      td4.textContent = formatMoney(q * p, currency);
      tr.appendChild(td1);
      tr.appendChild(td2);
      tr.appendChild(td3);
      tr.appendChild(td4);
      tbody.appendChild(tr);
    }

    var totals = ENG.calcInvoiceTotals({ items: items, discountPct: discPct, taxPct: taxPct });
    document.getElementById("pv-subtotal").textContent = formatMoney(totals.subtotal, currency);
    document.getElementById("pv-discount").textContent =
      formatMoney(-totals.discountAmount, currency) + " (" + totals.discountPct + "%)";
    document.getElementById("pv-tax").textContent = formatMoney(totals.taxAmount, currency) + " (" + totals.taxPct + "%)";
    document.getElementById("pv-total").textContent = formatMoney(totals.grandTotal, currency);
    document.getElementById("pv-note").textContent = note;

    // VietQR Preview (Guardrail #1: defaults bankAccount="" & bankOwner=""; omits accountName if empty)
    var bankCode = document.getElementById("bc-bank").value;
    var bankAcc = document.getElementById("bc-bank-acc").value.trim();
    var bankOwner = document.getElementById("bc-bank-owner").value.trim();
    var qrMemo = document.getElementById("bc-qr-memo").value.trim() || docNo;
    var payExtra = document.getElementById("bc-pay-extra").value.trim();

    var qrBox = document.getElementById("pv-qr-active");
    var qrPlaceholder = document.getElementById("pv-qr-placeholder");
    var qrImg = document.getElementById("pvQrImg");
    var qrOffline = document.getElementById("pv-qr-offline");
    document.getElementById("pv-pay-extra").textContent = payExtra;

    if (bankCode && bankAcc && currency === "VND") {
      var qrUrl = ENG.buildVietQrUrl({
        bankCode: bankCode,
        accountNo: bankAcc,
        amount: totals.grandTotal,
        addInfo: qrMemo,
        accountName: bankOwner
      });
      qrBox.hidden = false;
      qrPlaceholder.hidden = true;
      qrOffline.hidden = true;
      qrImg.hidden = false;
      qrImg.src = qrUrl;
      var bankLabel = Object.prototype.hasOwnProperty.call(BANK_NAMES, bankCode) ? BANK_NAMES[bankCode] : bankCode;
      document.getElementById("pv-bank-line").textContent = bankLabel + " · STK: " + bankAcc;
      var ownerRow = document.getElementById("pv-bank-owner-row");
      if (bankOwner) {
        ownerRow.hidden = false;
        ownerRow.textContent = (lang === "en" ? "Account Holder: " : "Chủ TK: ") + bankOwner;
      } else {
        ownerRow.hidden = true;
        ownerRow.textContent = "";
      }
      document.getElementById("pv-qr-memo").textContent = qrMemo;
      document.getElementById("pv-qr-amt").textContent = formatMoney(totals.grandTotal, "VND");
    } else {
      qrBox.hidden = true;
      qrPlaceholder.hidden = false;
      qrOffline.hidden = true;
      qrImg.hidden = true;
      qrImg.removeAttribute("src");
    }
  }

  function init() {
    var year = new Date().getFullYear();
    document.getElementById("bc-docno").value = "INV-" + year + "-001";
    document.getElementById("bc-issue").value = todayIso(0);
    document.getElementById("bc-due").value = todayIso(7);

    document.getElementById("bc-docno").addEventListener("input", function () {
      userCustomizedDocNo = true;
      renderPreview();
    });
    document.getElementById("bc-type").addEventListener("change", function () {
      if (!userCustomizedDocNo) {
        var prefixes = { INVOICE: "INV", QUOTATION: "QUO", RECEIPT: "REC" };
        var prefix = Object.prototype.hasOwnProperty.call(prefixes, this.value) ? prefixes[this.value] : "INV";
        document.getElementById("bc-docno").value = prefix + "-" + new Date().getFullYear() + "-001";
      }
      renderPreview();
    });

    var controls = document.querySelectorAll("#bc-editor input, #bc-editor select, #bc-editor textarea");
    for (var i = 0; i < controls.length; i++) {
      controls[i].addEventListener("input", renderPreview);
      controls[i].addEventListener("change", renderPreview);
    }

    document.getElementById("btn-add-item").addEventListener("click", function () {
      items.push({ desc: "", qty: 1, price: 0 });
      renderEditorRows();
      renderPreview();
    });

    var qrImg = document.getElementById("pvQrImg");
    qrImg.addEventListener("error", function () {
      if (!qrImg.getAttribute("src")) return;
      qrImg.hidden = true;
      document.getElementById("pv-qr-offline").hidden = false;
    });
    qrImg.addEventListener("load", function () {
      if (!qrImg.getAttribute("src")) return;
      qrImg.hidden = false;
      document.getElementById("pv-qr-offline").hidden = true;
    });

    document.getElementById("btn-print-invoice").addEventListener("click", function () {
      U.trackEvent("tool_print", { tool: "billcraft-lite" });
      window.print();
    });

    syncBillCraftLabels();
    renderEditorRows();
    renderPreview();
    document.addEventListener("ais:langchange", function () {
      syncBillCraftLabels();
      renderEditorRows();
      renderPreview();
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();"""

    return f"""<!DOCTYPE html>
<html lang="vi" data-lang="vi">
<head>
{head_seo}
  <style>
{CSS_SHARED_BASE}
    .page-head {{ padding: 24px 0 14px; display:flex; justify-content:space-between; align-items:flex-end; gap:12px; flex-wrap:wrap; }}
    .page-head h1 {{ margin: 0 0 6px; font-size: clamp(22px, 3vw, 30px); }}
    .page-head p {{ margin: 0; color: var(--muted); }}
    .workspace {{
      display: grid;
      grid-template-columns: minmax(0, 1fr) minmax(360px, 520px);
      gap: 22px;
      align-items: start;
      margin-bottom: 32px;
    }}
    .workspace > * {{ min-width: 0; }}
    @media (max-width: 1020px) {{ .workspace {{ grid-template-columns: minmax(0, 1fr); }} }}
    .panel {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius-lg);
      padding: 20px;
      box-shadow: var(--shadow-sm);
    }}
    .panel h2 {{ margin: 0 0 12px; font-size: 16px; }}
    .form-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 175px), 1fr)); gap: 10px; margin-bottom: 14px; }}
    .field label {{ display: block; font-size: 12px; font-weight: 700; color: var(--muted); margin-bottom: 4px; }}
    .field input, .field select, .field textarea {{
      width: 100%;
      padding: 8px 10px;
      border: 1px solid var(--border-strong);
      border-radius: 9px;
      background: #ffffff;
      color: var(--ink);
    }}
    .item-edit-row {{
      display: grid;
      grid-template-columns: minmax(0, 2fr) 74px 124px 44px;
      gap: 8px;
      margin-bottom: 8px;
    }}
    @media (max-width: 560px) {{ .item-edit-row {{ grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); }} }}
    .item-edit-row input {{ padding: 8px; border: 1px solid var(--border-strong); border-radius: 8px; width: 100%; }}
    .paper {{
      background: #ffffff;
      border: 1px solid var(--border-strong);
      border-radius: 14px;
      overflow: hidden;
      box-shadow: var(--shadow);
      position: sticky;
      top: 76px;
    }}
    .paper-head {{
      background: linear-gradient(135deg, #312e81, #4338ca);
      color: #ffffff;
      padding: 20px 22px;
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 12px;
    }}
    .paper-head h2 {{ margin: 0; font-size: 20px; letter-spacing: 0.02em; }}
    .status-chip {{
      display: inline-block;
      padding: 4px 10px;
      border-radius: 999px;
      font-size: 11px;
      font-weight: 800;
      margin-top: 6px;
    }}
    .st-unpaid {{ background: #fef3c7; color: #92400e; }}
    .st-paid {{ background: #d1fae5; color: #065f46; }}
    .st-draft {{ background: #e2e8f0; color: #334155; }}
    .paper-body {{ padding: 20px 22px; font-size: 13.5px; }}
    .party-grid {{ display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 16px; margin-bottom: 16px; }}
    .pv-table {{ width: 100%; border-collapse: collapse; margin-bottom: 14px; }}
    .pv-table th, .pv-table td {{ padding: 8px 6px; border-bottom: 1px solid var(--border); text-align: left; }}
    .pv-table thead th {{ background: var(--surface-alt); font-size: 12px; text-transform: uppercase; color: var(--muted); }}
    .num-col {{ text-align: right !important; }}
    .totals-box {{ margin-left: auto; max-width: 280px; display: grid; gap: 6px; margin-bottom: 16px; }}
    .tot-row {{ display: flex; justify-content: space-between; gap: 10px; }}
    .tot-grand {{ font-size: 16px; font-weight: 900; color: var(--primary); border-top: 2px solid var(--border-strong); padding-top: 8px; }}
    .qr-section {{
      background: var(--surface-alt);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 14px;
      display: flex;
      gap: 14px;
      align-items: center;
      flex-wrap: wrap;
    }}
    .qr-row {{
      display: flex;
      gap: 14px;
      align-items: center;
      flex-wrap: wrap;
      width: 100%;
    }}
    .qr-img {{
      display: block;
      width: 220px;
      max-width: 100%;
      height: auto;
      aspect-ratio: 540 / 640;
      object-fit: contain;
      background: #ffffff;
      border-radius: 8px;
      border: 1px solid var(--border-strong);
      flex-shrink: 0;
    }}
    .qr-slot {{
      width: 220px;
      max-width: 100%;
      aspect-ratio: 540 / 640;
      border: 2px dashed var(--border-strong);
      border-radius: 10px;
      display: flex;
      align-items: center;
      justify-content: center;
      text-align: center;
      padding: 14px;
      color: var(--muted);
      font-size: 12.5px;
      background: #ffffff;
    }}
    .paper-footer {{
      border-top: 1px solid var(--border);
      padding: 10px 22px;
      font-size: 11.5px;
      color: var(--muted);
      display: flex;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 8px;
    }}
    .upgrade-card {{
      margin: 10px 0 40px;
      background: linear-gradient(135deg, #eef2ff 0%, #ecfdf5 100%);
      border: 1px solid #c7d2fe;
      border-radius: var(--radius-lg);
      padding: 20px;
      display: flex;
      gap: 16px;
      align-items: center;
      justify-content: space-between;
      flex-wrap: wrap;
    }}
    @page {{ size: A4 portrait; margin: 12mm; }}
    @media print {{
      * {{ -webkit-print-color-adjust: exact !important; print-color-adjust: exact !important; }}
      .no-print {{ display: none !important; }}
      body {{ background: #ffffff; }}
      .workspace {{ display: block; }}
      .paper {{ position: static; border: none; box-shadow: none; }}
      .table-scroll {{ overflow: visible; }}
      .qr-img {{ width: 46mm; height: auto; aspect-ratio: 540 / 640; object-fit: contain; }}
    }}
  </style>
</head>
<body>
{_render_tool_navbar("billcraft-lite", "#offer-billcraft-pro")}

  <main class="container">
    <div class="page-head no-print">
      <div>
        <h1><span class="lang-vi">BillCraft Lite — Tạo Hóa Đơn A4 &amp; VietQR Miễn Phí</span><span class="lang-en">BillCraft Lite — Free Bilingual A4 Invoice &amp; VietQR Builder</span></h1>
        <p><span class="lang-vi">Điền thông tin bên trái, xem bản in A4 bên phải theo thời gian thực và bấm In → Lưu thành PDF.</span><span class="lang-en">Edit on the left, preview live A4 paper on the right, and click Print → Save as PDF.</span></p>
      </div>
      <button type="button" id="btn-print-invoice" class="btn btn-primary">🖨️ <span class="lang-vi">In / Lưu PDF A4</span><span class="lang-en">Print / Save A4 PDF</span></button>
    </div>

    <div class="workspace">
      <section id="bc-editor" class="panel no-print">
        <h2><span class="lang-vi">1. Thông tin chứng từ</span><span class="lang-en">1. Document Details</span></h2>
        <div class="form-grid">
          <div class="field">
            <label for="bc-type"><span class="lang-vi">Loại chứng từ</span><span class="lang-en">Document Type</span></label>
            <select id="bc-type">
              <option value="INVOICE">Hóa đơn / Invoice</option>
              <option value="QUOTATION">Báo giá / Quotation</option>
              <option value="RECEIPT">Biên nhận / Receipt</option>
            </select>
          </div>
          <div class="field"><label for="bc-docno"><span class="lang-vi">Số chứng từ</span><span class="lang-en">Document No</span></label><input id="bc-docno" type="text" value="INV-2026-001" /></div>
          <div class="field">
            <label for="bc-currency"><span class="lang-vi">Tiền tệ</span><span class="lang-en">Currency</span></label>
            <select id="bc-currency">
              <option value="VND" selected>VND (VNĐ)</option>
              <option value="USD">USD ($)</option>
              <option value="EUR">EUR (€)</option>
              <option value="GBP">GBP (£)</option>
              <option value="JPY">JPY (¥)</option>
            </select>
          </div>
          <div class="field">
            <label for="bc-status"><span class="lang-vi">Trạng thái</span><span class="lang-en">Status</span></label>
            <select id="bc-status">
              <option value="unpaid" selected>Chưa thanh toán / Unpaid</option>
              <option value="paid">Đã thanh toán / Paid</option>
              <option value="draft">Bản nháp / Draft</option>
            </select>
          </div>
          <div class="field"><label for="bc-issue"><span class="lang-vi">Ngày phát hành</span><span class="lang-en">Issue Date</span></label><input id="bc-issue" type="date" /></div>
          <div class="field"><label for="bc-due"><span class="lang-vi">Hạn thanh toán</span><span class="lang-en">Due Date</span></label><input id="bc-due" type="date" /></div>
        </div>

        <h2><span class="lang-vi">2. Người bán &amp; Khách hàng</span><span class="lang-en">2. Sender &amp; Client</span></h2>
        <div class="form-grid">
          <div class="field"><label for="bc-sender"><span class="lang-vi">Tên shop / Freelancer</span><span class="lang-en">Your Name / Studio</span></label><input id="bc-sender" type="text" value="Minh Studio Design" /></div>
          <div class="field"><label for="bc-client"><span class="lang-vi">Tên khách hàng</span><span class="lang-en">Client Name</span></label><input id="bc-client" type="text" value="Công ty TNHH ABC" /></div>
          <div class="field"><label for="bc-sender-info"><span class="lang-vi">Liên hệ người bán</span><span class="lang-en">Sender Contact</span></label><input id="bc-sender-info" type="text" value="hello@example.com · TP.HCM" /></div>
          <div class="field"><label for="bc-client-info"><span class="lang-vi">Liên hệ khách hàng</span><span class="lang-en">Client Contact</span></label><input id="bc-client-info" type="text" value="client@example.com · Hà Nội" /></div>
        </div>

        <h2><span class="lang-vi">3. Hạng mục, Chiết khấu &amp; VAT</span><span class="lang-en">3. Line Items, Discount &amp; VAT</span></h2>
        <div id="bc-items-list"></div>
        <button type="button" id="btn-add-item" class="btn btn-outline btn-sm" style="margin-bottom:14px;">+ <span class="lang-vi">Thêm dòng sản phẩm</span><span class="lang-en">Add Line Item</span></button>
        <div class="form-grid">
          <div class="field"><label for="bc-discount"><span class="lang-vi">Chiết khấu (%)</span><span class="lang-en">Discount (%)</span></label><input id="bc-discount" type="number" min="0" max="100" step="1" value="0" /></div>
          <div class="field"><label for="bc-tax"><span class="lang-vi">Thuế VAT (%)</span><span class="lang-en">Tax / VAT (%)</span></label><input id="bc-tax" type="number" min="0" max="100" step="1" value="8" /></div>
        </div>

        <h2><span class="lang-vi">4. Thông tin VietQR của riêng bạn (Tùy chọn)</span><span class="lang-en">4. Your Own VietQR Bank Details (Optional)</span></h2>
        <div class="form-grid">
          <div class="field">
            <label for="bc-bank"><span class="lang-vi">Ngân hàng</span><span class="lang-en">Bank</span></label>
            <select id="bc-bank">
              <option value="MB">MB Bank</option>
              <option value="VCB">Vietcombank</option>
              <option value="TCB">Techcombank</option>
              <option value="ACB">ACB</option>
              <option value="BIDV">BIDV</option>
              <option value="ICB">VietinBank</option>
              <option value="VPB">VPBank</option>
              <option value="TPB">TPBank</option>
              <option value="VIB">VIB</option>
              <option value="MSB">MSB</option>
              <option value="SHB">SHB</option>
              <option value="">-- Không hiện VietQR --</option>
            </select>
          </div>
          <div class="field"><label for="bc-bank-acc"><span class="lang-vi">Số tài khoản của bạn</span><span class="lang-en">Your Bank Account No</span></label><input id="bc-bank-acc" type="text" value="" placeholder="Nhập STK của bạn để hiện VietQR" /></div>
          <div class="field"><label for="bc-bank-owner"><span class="lang-vi">Tên chủ tài khoản (tùy chọn)</span><span class="lang-en">Account Holder (optional)</span></label><input id="bc-bank-owner" type="text" value="" placeholder="Để trống nếu không cần gắn vào QR" /></div>
          <div class="field"><label for="bc-qr-memo"><span class="lang-vi">Nội dung CK (mặc định: Số HĐ)</span><span class="lang-en">Transfer Memo (default: Doc No)</span></label><input id="bc-qr-memo" type="text" value="" placeholder="VD: TT INV-2026-001" /></div>
          <div class="field" style="grid-column:1 / -1;"><label for="bc-pay-extra"><span class="lang-vi">Ghi chú thanh toán khác (PayPal/Wise)</span><span class="lang-en">Additional Payment Instructions</span></label><input id="bc-pay-extra" type="text" value="" placeholder="Tùy chọn / Optional" /></div>
          <div class="field" style="grid-column:1 / -1;"><label for="bc-note"><span class="lang-vi">Ghi chú chân trang hóa đơn</span><span class="lang-en">Invoice Footer Note</span></label><textarea id="bc-note" rows="2">Cảm ơn Quý khách đã tin tưởng hợp tác! / Thank you for your business!</textarea></div>
        </div>
      </section>

      <article class="paper" aria-label="Live A4 Invoice Preview">
        <div class="paper-head">
          <div>
            <h2 id="pv-title">HÓA ĐƠN THANH TOÁN</h2>
            <div id="pv-docno" class="mono" style="opacity:0.9;font-size:13px;margin-top:4px;">#INV-2026-001</div>
            <span id="pv-status" class="status-chip st-unpaid">CHƯA THANH TOÁN</span>
          </div>
          <div style="text-align:right;font-size:12.5px;">
            <div><span class="lang-vi">Ngày lập:</span><span class="lang-en">Issued:</span> <strong id="pv-issue">-</strong></div>
            <div><span class="lang-vi">Hạn TT:</span><span class="lang-en">Due:</span> <strong id="pv-due">-</strong></div>
          </div>
        </div>

        <div class="paper-body">
          <div class="party-grid">
            <div>
              <div style="font-size:11px;font-weight:800;color:var(--muted);text-transform:uppercase;"><span class="lang-vi">Từ / Người bán</span><span class="lang-en">From</span></div>
              <div id="pv-sender" style="font-weight:800;margin-top:3px;">--</div>
              <div id="pv-sender-info" style="color:var(--muted);font-size:12.5px;">--</div>
            </div>
            <div>
              <div style="font-size:11px;font-weight:800;color:var(--muted);text-transform:uppercase;"><span class="lang-vi">Khách hàng</span><span class="lang-en">Bill To</span></div>
              <div id="pv-client" style="font-weight:800;margin-top:3px;">--</div>
              <div id="pv-client-info" style="color:var(--muted);font-size:12.5px;">--</div>
            </div>
          </div>

          <div class="table-scroll">
            <table class="pv-table">
              <thead>
                <tr>
                  <th><span class="lang-vi">Hạng mục</span><span class="lang-en">Description</span></th>
                  <th class="num-col"><span class="lang-vi">SL</span><span class="lang-en">Qty</span></th>
                  <th class="num-col"><span class="lang-vi">Đơn giá</span><span class="lang-en">Unit Price</span></th>
                  <th class="num-col"><span class="lang-vi">Thành tiền</span><span class="lang-en">Amount</span></th>
                </tr>
              </thead>
              <tbody id="pv-tbody"></tbody>
            </table>
          </div>

          <div class="totals-box tnum">
            <div class="tot-row"><span><span class="lang-vi">Tạm tính</span><span class="lang-en">Subtotal</span></span><span id="pv-subtotal">--</span></div>
            <div class="tot-row"><span><span class="lang-vi">Chiết khấu</span><span class="lang-en">Discount</span></span><span id="pv-discount">--</span></div>
            <div class="tot-row"><span><span class="lang-vi">Thuế VAT</span><span class="lang-en">Tax / VAT</span></span><span id="pv-tax">--</span></div>
            <div class="tot-row tot-grand"><span><span class="lang-vi">Tổng cộng</span><span class="lang-en">Grand Total</span></span><span id="pv-total">--</span></div>
          </div>

          <div class="qr-section">
            <div id="pv-qr-active" class="qr-row" hidden>
              <img id="pvQrImg" class="qr-img" alt="VietQR Payment Code" width="220" height="261" />
              <div id="pv-qr-offline" hidden style="padding:12px;border:1px solid #fcd34d;background:#fffbeb;border-radius:8px;font-size:12px;color:#78350f;">
                <span class="lang-vi">Không tải được ảnh VietQR khi mất mạng. Vui lòng chuyển khoản thủ công theo thông tin bên cạnh hoặc dùng BillCraft Pro (có VietQR offline nội bộ).</span>
                <span class="lang-en">VietQR image unavailable offline. Transfer manually using the bank details or upgrade to BillCraft Pro for 100% offline EMVCo QR.</span>
              </div>
              <div style="flex:1;min-width:180px;font-size:12.5px;">
                <div id="pv-bank-line" style="font-weight:800;font-size:13.5px;">--</div>
                <div id="pv-bank-owner-row" hidden style="font-weight:700;margin-top:3px;"></div>
                <div style="margin-top:4px;"><span class="lang-vi">Số tiền:</span><span class="lang-en">Amount:</span> <strong id="pv-qr-amt" class="tnum">--</strong></div>
                <div style="margin-top:3px;"><span class="lang-vi">Nội dung CK:</span><span class="lang-en">Memo:</span> <code id="pv-qr-memo" class="mono">--</code></div>
                <p style="margin:8px 0 0;font-size:11.5px;color:#065f46;background:#ecfdf5;padding:6px 8px;border-radius:6px;">
                  <span class="lang-vi">{e(BANK_VERIFY_NOTE_VI)}</span>
                  <span class="lang-en">{e(BANK_VERIFY_NOTE_EN)}</span>
                </p>
              </div>
            </div>

            <div id="pv-qr-placeholder" class="qr-row no-print">
              <div class="qr-slot">
                <span class="lang-vi">Nhập Số Tài Khoản ngân hàng của bạn ở mục 4 để hiển thị mã VietQR đúng tỉ lệ 540×640</span>
                <span class="lang-en">Enter your own bank account number in Section 4 (with VND currency) to generate a live 540x640 VietQR</span>
              </div>
              <div style="flex:1;min-width:180px;font-size:12.5px;color:var(--muted);">
                <span class="lang-vi">BillCraft Lite không điền sẵn STK của bên thứ ba nhằm bảo vệ an toàn chuyển khoản cho bạn và khách hàng.</span>
                <span class="lang-en">BillCraft Lite leaves bank account &amp; holder fields empty by default to protect you and your clients from misdirected transfers.</span>
              </div>
            </div>
          </div>

          <div id="pv-pay-extra" style="margin-top:10px;font-size:12.5px;color:var(--muted);"></div>
          <p id="pv-note" style="margin:12px 0 0;font-size:12.5px;color:var(--muted);"></p>
        </div>

        <div class="paper-footer">
          <span class="lang-vi">Tạo miễn phí bằng BillCraft Lite · Agent Income Studio</span>
          <span class="lang-en">Created with BillCraft Lite · Agent Income Studio</span>
        </div>
      </article>
    </div>

    <aside class="upgrade-card no-print">
      <div>
        <h3 style="margin:0 0 6px;">
          <span class="lang-vi">Muốn bỏ dòng chân trang Lite, tải Logo shop &amp; chạy VietQR 100% không cần Internet?</span>
          <span class="lang-en">Want White-Label Branding, Custom Logo, Client Book &amp; 100% Offline EMVCo VietQR?</span>
        </h3>
        <p style="margin:0;color:var(--muted);font-size:14px;">
          <span class="lang-vi">Nâng cấp <strong>BillCraft Pro v2.0 (99.000đ)</strong> hoặc lấy trọn <strong>Combo Tổng Kết 2026 (249.000đ)</strong> kèm Apps Script tự xuất PDF gửi Gmail.</span>
          <span class="lang-en">Upgrade to <strong>BillCraft Pro v2.0 (99,000 VND)</strong> or get the <strong>249,000 VND Hero Bundle</strong> with Google Apps Script PDF→Drive→Gmail automation.</span>
        </p>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        <a class="btn btn-primary" href="../index.html#offer-billcraft-pro" data-track="upgrade_cta_click" data-track-meta="tool_billcraft_pro">
          <span class="lang-vi">BillCraft Pro (99k) →</span><span class="lang-en">BillCraft Pro (99k) →</span>
        </a>
        <a class="btn btn-outline" href="../index.html#offer-combo-tong-ket-2026" data-track="upgrade_cta_click" data-track-meta="tool_billcraft_combo">
          <span class="lang-vi">Combo 249k</span><span class="lang-en">249k Combo</span>
        </a>
      </div>
    </aside>
  </main>

  <div id="ais-toast" class="toast" role="status" aria-live="polite"></div>

  <script id="ais-billcraft-engine">
{JS_BILLCRAFT_ENGINE}
  </script>
  <script id="ais-shared-utils">
{JS_SHARED_BROWSER_UTILS}
  </script>
  <script id="ais-billcraft-app">
{js_billcraft_app}
  </script>
</body>
</html>
"""


# =============================================================================
# Section 5D: Free Tool 3 — docs/tools/scope-estimator.html
# =============================================================================

JS_SCOPE_ENGINE = r"""(function (root) {
  "use strict";

  var toNum = function (v, fallback) {
    if (fallback === undefined) fallback = 0;
    if (v === "" || v === null || v === undefined) return fallback;
    var n = Number(v);
    return Number.isFinite(n) ? n : fallback;
  };
  var nonNeg = function (v) { return Math.max(0, toNum(v, 0)); };
  var nonNegInt = function (v) { return Math.max(0, Math.floor(toNum(v, 0))); };
  var clampPct = function (v, max) {
    return Math.min(max === undefined ? 100 : max, Math.max(0, toNum(v, 0)));
  };

  var MILESTONE_PRESETS = {
    "50-50": [
      { label_vi: "Đợt 1: Đặt cọc khởi động", label_en: "Milestone 1: Kickoff Deposit", pct: 50 },
      { label_vi: "Đợt 2: Bàn giao hoàn tất", label_en: "Milestone 2: Final Delivery", pct: 50 }
    ],
    "40-30-30": [
      { label_vi: "Đợt 1: Đặt cọc khởi động", label_en: "Milestone 1: Kickoff Deposit", pct: 40 },
      { label_vi: "Đợt 2: Duyệt bản Beta/Demo", label_en: "Milestone 2: Beta Sign-off", pct: 30 },
      { label_vi: "Đợt 3: Nghiệm thu & Bàn giao", label_en: "Milestone 3: Final Handover", pct: 30 }
    ],
    "30-40-30": [
      { label_vi: "Đợt 1: Đặt cọc khởi động", label_en: "Milestone 1: Kickoff Deposit", pct: 30 },
      { label_vi: "Đợt 2: Hoàn thành hạng mục chính", label_en: "Milestone 2: Core Build Complete", pct: 40 },
      { label_vi: "Đợt 3: Nghiệm thu & Bàn giao", label_en: "Milestone 3: Final Handover", pct: 30 }
    ]
  };

  var MAX_SAFE_BUDGET = 1e13;
  var MAX_COUNT = 1e6;
  var MAX_MILESTONE_PCT = 10000;

  function normalizeMilestones(milestones) {
    var list = Array.isArray(milestones) ? milestones : [];
    var n = list.length;
    if (n === 0) return [];
    var rawWeights = [];
    var maxW = 0;
    for (var i = 0; i < n; i++) {
      var src = list[i] || {};
      var w = nonNeg(src.pct);
      rawWeights.push(w);
      if (w > maxW) maxW = w;
    }
    var out = [];
    if (maxW <= 0) {
      var base = Math.floor(100 / n);
      var remZero = 100 - base * n;
      for (var z = 0; z < n; z++) {
        var zItem = Object.assign({}, list[z] || {});
        zItem.pct = base + (z < remZero ? 1 : 0);
        out.push(zItem);
      }
      return out;
    }
    var scaled = [];
    var scaledSum = 0;
    for (var s = 0; s < n; s++) {
      var sw = rawWeights[s] / maxW;
      scaled.push(sw);
      scaledSum += sw;
    }
    var floors = [];
    var candidates = [];
    var floorSum = 0;
    for (var j = 0; j < n; j++) {
      var exact = (scaled[j] / scaledSum) * 100;
      var fl = Math.floor(exact);
      floors.push(fl);
      floorSum += fl;
      if (rawWeights[j] > 0) {
        candidates.push({ idx: j, frac: exact - fl });
      }
    }
    var rem = 100 - floorSum;
    candidates.sort(function (a, b) {
      if (Math.abs(b.frac - a.frac) > 1e-12) return b.frac - a.frac;
      return a.idx - b.idx;
    });
    for (var r = 0; r < rem && r < candidates.length; r++) {
      floors[candidates[r].idx] += 1;
    }
    for (var k = 0; k < n; k++) {
      var item = Object.assign({}, list[k] || {});
      item.pct = floors[k];
      out.push(item);
    }
    return out;
  }

  function calcScopeEstimate(input) {
    var inp = input || {};
    var baseBudgetRaw = Math.min(MAX_SAFE_BUDGET, nonNeg(inp.baseBudget));
    var rushFeePct = clampPct(inp.rushFeePct, 200);
    var killFeePct = clampPct(inp.killFeePct, 100);
    var extraRevisions = Math.min(MAX_COUNT, nonNegInt(inp.extraRevisions));
    var feePerRevision = Math.min(MAX_SAFE_BUDGET, nonNeg(inp.feePerRevision));
    var extraHours = Math.min(MAX_COUNT, nonNeg(inp.extraHours));
    var hourlyRate = Math.min(MAX_SAFE_BUDGET, nonNeg(inp.hourlyRate));
    var milestones = Array.isArray(inp.milestones) ? inp.milestones : [];

    var useCents =
      (typeof inp.currency === "string" && inp.currency.toUpperCase() === "USD") ||
      Math.abs(baseBudgetRaw - Math.round(baseBudgetRaw)) > 1e-9;
    var unit = useCents ? 100 : 1;

    var milestoneSumPct = 0;
    var pcts = [];
    var allIntPcts = true;
    for (var i = 0; i < milestones.length; i++) {
      var mSrc = milestones[i] || {};
      var p = Math.min(MAX_MILESTONE_PCT, nonNeg(mSrc.pct));
      pcts.push(p);
      milestoneSumPct += p;
      if (Math.abs(p - Math.round(p)) > 1e-12) allIntPcts = false;
    }
    var milestonesValid = milestones.length > 0 && Math.abs(milestoneSumPct - 100) < 1e-6;

    var baseUnits = Math.round(baseBudgetRaw * unit);
    var rushUnits = Math.round((baseUnits * rushFeePct) / 100);
    var totalUnits = baseUnits + rushUnits;
    var killUnits = Math.round((totalUnits * killFeePct) / 100);

    var rawChange = extraRevisions * feePerRevision + extraHours * hourlyRate;
    var clampedChange = Number.isFinite(rawChange)
      ? Math.min(MAX_SAFE_BUDGET * 3, Math.max(0, rawChange))
      : MAX_SAFE_BUDGET * 3;
    var changeUnits = Math.round(clampedChange * unit);

    var baseBudgetOut = baseUnits / unit;
    var rushFeeAmount = rushUnits / unit;
    var totalWithRush = totalUnits / unit;
    var killFeeAmount = killUnits / unit;
    var changeRequestCost = changeUnits / unit;
    var grandTotalWithChanges = (totalUnits + changeUnits) / unit;

    var allocUnits = [];
    if (milestonesValid) {
      var floorUnitSum = 0;
      var posItems = [];
      var useExactIntSplit = allIntPcts && Math.abs(milestoneSumPct - 100) < 1e-12;
      var q100 = useExactIntSplit ? Math.floor(totalUnits / 100) : 0;
      var rem100 = useExactIntSplit ? totalUnits - q100 * 100 : 0;
      for (var m = 0; m < milestones.length; m++) {
        if (pcts[m] <= 0) {
          allocUnits.push(0);
        } else if (useExactIntSplit) {
          var pInt = Math.round(pcts[m]);
          var prodRem = rem100 * pInt;
          var flExact = q100 * pInt + Math.floor(prodRem / 100);
          var fracExact = (prodRem % 100) / 100;
          allocUnits.push(flExact);
          floorUnitSum += flExact;
          posItems.push({ idx: m, frac: fracExact });
        } else {
          var exactU = totalUnits * (pcts[m] / milestoneSumPct);
          var flU = Math.floor(exactU);
          allocUnits.push(flU);
          floorUnitSum += flU;
          posItems.push({ idx: m, frac: exactU - flU });
        }
      }
      var unitRem = totalUnits - floorUnitSum;
      posItems.sort(function (a, b) {
        if (Math.abs(b.frac - a.frac) > 1e-12) return b.frac - a.frac;
        return a.idx - b.idx;
      });
      if (posItems.length > 0) {
        var rIdx = 0;
        while (unitRem > 0 && rIdx < posItems.length * 4) {
          allocUnits[posItems[rIdx % posItems.length].idx] += 1;
          unitRem -= 1;
          rIdx += 1;
        }
        var dIdx = posItems.length - 1;
        var guard = 0;
        while (unitRem < 0 && guard < posItems.length * 4) {
          var targetIdx = posItems[dIdx].idx;
          if (allocUnits[targetIdx] > 0) {
            allocUnits[targetIdx] -= 1;
            unitRem += 1;
          }
          dIdx = dIdx > 0 ? dIdx - 1 : posItems.length - 1;
          guard += 1;
        }
      }
    } else {
      for (var u = 0; u < milestones.length; u++) {
        if (pcts[u] <= 0) {
          allocUnits.push(0);
        } else {
          var rawUnnorm = (totalUnits * pcts[u]) / 100;
          allocUnits.push(Number.isFinite(rawUnnorm) ? Math.round(rawUnnorm) : 0);
        }
      }
    }

    var milestoneSchedule = [];
    for (var s = 0; s < milestones.length; s++) {
      var mObj = milestones[s] || {};
      milestoneSchedule.push({
        label: mObj.label || ("Milestone " + (s + 1)),
        pct: pcts[s],
        amount: allocUnits[s] / unit
      });
    }

    return {
      baseBudget: baseBudgetOut,
      rushFeePct: rushFeePct,
      rushFeeAmount: rushFeeAmount,
      totalWithRush: totalWithRush,
      killFeePct: killFeePct,
      killFeeAmount: killFeeAmount,
      extraRevisions: extraRevisions,
      feePerRevision: feePerRevision,
      extraHours: extraHours,
      hourlyRate: hourlyRate,
      changeRequestCost: changeRequestCost,
      grandTotalWithChanges: grandTotalWithChanges,
      milestoneSumPct: milestoneSumPct,
      milestonesValid: milestonesValid,
      milestoneSchedule: milestoneSchedule
    };
  }

  var AISScopeEstimator = {
    MILESTONE_PRESETS: MILESTONE_PRESETS,
    normalizeMilestones: normalizeMilestones,
    calcScopeEstimate: calcScopeEstimate
  };
  root.AISScopeEstimator = AISScopeEstimator;
  if (typeof module !== "undefined" && module.exports) {
    module.exports = AISScopeEstimator;
  }
})(typeof globalThis !== "undefined" ? globalThis : this);"""


def render_scope_estimator_tool_html(cfg: StorefrontConfig) -> str:
    json_ld = {
        "@context": "https://schema.org",
        "@type": "SoftwareApplication",
        "name": "Freelance Scope, Milestone Deposit & Change-Request Estimator",
        "applicationCategory": "BusinessApplication",
        "operatingSystem": "Web",
        "isAccessibleForFree": True,
        "url": f"{cfg.site_base_url}tools/scope-estimator.html",
        "image": f"{cfg.site_base_url}og-preview.png",
        "inLanguage": ["vi", "en"],
        "offers": {
            "@type": "Offer",
            "price": "0",
            "priceCurrency": "VND",
            "availability": "https://schema.org/InStock",
        },
    }
    head_seo = render_seo_head(
        cfg,
        title="Dự Toán Scope, Chia Mốc Đặt Cọc & Phí Phát Sinh Freelance — Miễn Phí",
        description=(
            "Công cụ trình duyệt miễn phí cho Freelancer: chia mốc đặt cọc tự kiểm tra tổng 100%, "
            "tính phí chỉnh sửa ngoài phạm vi, Rush Fee, Kill Fee và xuất bản tóm tắt song ngữ VI/EN."
        ),
        rel_path="tools/scope-estimator.html",
        favicon_href="../favicon.svg",
        json_ld=json_ld,
    )

    js_scope_app = r"""(function () {
  "use strict";
  if (typeof document === "undefined") return;

  var ENG = window.AISScopeEstimator;
  var U = window.AISUtils;

  var milestones = [
    { label: "Đợt 1: Đặt cọc khởi động / Kickoff Deposit", pct: 40 },
    { label: "Đợt 2: Duyệt bản Beta / Beta Review", pct: 30 },
    { label: "Đợt 3: Nghiệm thu & Bàn giao / Final Handover", pct: 30 }
  ];
  var summaryMode = "vi";

  function fmtMoney(amount, currency) {
    var raw = Number(amount);
    var n = Number.isFinite(raw) ? raw : 0;
    var sign = n < 0 ? "-" : "";
    var absVal = Math.abs(n);
    if (currency === "USD") {
      var rUsd = Math.round(absVal * 100) / 100;
      return (rUsd === 0 ? "" : sign) + "$" + rUsd.toLocaleString("en-US", { maximumFractionDigits: 2 });
    }
    var rVnd = Math.round(absVal);
    return (rVnd === 0 ? "" : sign) + U.fmtNumber(rVnd) + " VNĐ";
  }

  function renderMilestoneEditor() {
    var wrap = document.getElementById("sc-milestones-list");
    wrap.innerHTML = "";
    var lang = U.getLang();
    for (var i = 0; i < milestones.length; i++) {
      (function (idx) {
        var row = document.createElement("div");
        row.className = "ms-row";

        var lbl = document.createElement("input");
        lbl.type = "text";
        lbl.value = milestones[idx].label;
        lbl.placeholder = lang === "en" ? "Milestone label" : "Tên mốc thanh toán";
        lbl.setAttribute("aria-label", (lang === "en" ? "Milestone label " : "Tên mốc thanh toán ") + (idx + 1));
        lbl.addEventListener("input", function () { milestones[idx].label = this.value; renderOutput(); });

        var pct = document.createElement("input");
        pct.type = "number";
        pct.min = "0";
        pct.max = "100";
        pct.step = "5";
        pct.value = milestones[idx].pct;
        pct.placeholder = "%";
        pct.setAttribute("aria-label", (lang === "en" ? "Milestone percentage " : "Tỷ lệ % mốc ") + (idx + 1));
        pct.addEventListener("input", function () { milestones[idx].pct = Number(this.value) || 0; renderOutput(); });

        var del = document.createElement("button");
        del.type = "button";
        del.className = "btn btn-outline btn-sm";
        del.textContent = "×";
        del.setAttribute("aria-label", (lang === "en" ? "Remove milestone " : "Xóa mốc ") + (idx + 1));
        del.disabled = milestones.length <= 2;
        del.addEventListener("click", function () {
          if (milestones.length > 2) {
            milestones.splice(idx, 1);
            renderMilestoneEditor();
            renderOutput();
          }
        });

        row.appendChild(lbl);
        row.appendChild(pct);
        row.appendChild(del);
        wrap.appendChild(row);
      })(i);
    }
    document.getElementById("btn-add-ms").disabled = milestones.length >= 4;
  }

  function applyPreset(key) {
    if (!Object.prototype.hasOwnProperty.call(ENG.MILESTONE_PRESETS, key)) return;
    var preset = ENG.MILESTONE_PRESETS[key];
    var lang = U.getLang();
    milestones = preset.map(function (p) {
      return { label: lang === "en" ? p.label_en : p.label_vi, pct: p.pct };
    });
    renderMilestoneEditor();
    renderOutput();
  }

  function renderOutput() {
    var lang = U.getLang();
    var currency = document.getElementById("sc-currency").value;
    var project = document.getElementById("sc-project").value.trim() || "Website Redesign";
    var client = document.getElementById("sc-client").value.trim() || "Client";
    var freelancer = document.getElementById("sc-freelancer").value.trim() || "Freelancer / Studio";
    var rawFree = Number(document.getElementById("sc-free-revs").value);
    var freeRevs = Number.isFinite(rawFree) && rawFree > 0 ? Math.floor(rawFree) : 0;

    var res = ENG.calcScopeEstimate({
      currency: currency,
      baseBudget: document.getElementById("sc-budget").value,
      milestones: milestones,
      rushFeePct: document.getElementById("sc-rush-pct").value,
      killFeePct: document.getElementById("sc-kill-pct").value,
      extraRevisions: document.getElementById("sc-extra-revs").value,
      feePerRevision: document.getElementById("sc-fee-rev").value,
      extraHours: document.getElementById("sc-extra-hrs").value,
      hourlyRate: document.getElementById("sc-hr-rate").value
    });

    var valBox = document.getElementById("sc-ms-validation");
    var autoBtn = document.getElementById("btn-auto-balance");
    if (res.milestonesValid) {
      valBox.className = "valid-pill ok";
      valBox.textContent = lang === "en" ? "Total: 100% ✓ Valid" : "Tổng: 100% ✓ Hợp lệ";
      autoBtn.hidden = true;
    } else {
      valBox.className = "valid-pill bad";
      valBox.textContent = (lang === "en" ? "Total: " : "Tổng hiện tại: ") + res.milestoneSumPct + "% (≠ 100%)";
      autoBtn.hidden = false;
    }

    var depositAmt = res.milestoneSchedule.length ? res.milestoneSchedule[0].amount : 0;
    document.getElementById("sc-out-total").textContent = fmtMoney(res.totalWithRush, currency);
    document.getElementById("sc-out-deposit").textContent = fmtMoney(depositAmt, currency);
    document.getElementById("sc-out-change").textContent = fmtMoney(res.changeRequestCost, currency);
    document.getElementById("sc-out-kill").textContent = fmtMoney(res.killFeeAmount, currency);

    var tbody = document.getElementById("sc-schedule-body");
    tbody.innerHTML = "";
    for (var i = 0; i < res.milestoneSchedule.length; i++) {
      var m = res.milestoneSchedule[i];
      var tr = document.createElement("tr");
      var td1 = document.createElement("td"); td1.textContent = m.label;
      var td2 = document.createElement("td"); td2.className = "tnum"; td2.textContent = m.pct + "%";
      var td3 = document.createElement("td"); td3.className = "tnum"; td3.textContent = fmtMoney(m.amount, currency);
      tr.appendChild(td1); tr.appendChild(td2); tr.appendChild(td3);
      tbody.appendChild(tr);
    }

    var viLines = [
      "TÓM TẮT PHẠM VI & TIẾN ĐỘ THANH TOÁN (SCOPE SUMMARY)",
      "Dự án: " + project + " | Khách hàng: " + client + " | Thực hiện: " + freelancer,
      "- Ngân sách gốc: " + fmtMoney(res.baseBudget, currency),
      "- Phí làm gấp (Rush Fee " + res.rushFeePct + "%): " + fmtMoney(res.rushFeeAmount, currency),
      "- Tổng giá trị hợp đồng: " + fmtMoney(res.totalWithRush, currency),
      "- Lịch thanh toán (" + res.milestoneSumPct + "%):"
    ];
    for (var a = 0; a < res.milestoneSchedule.length; a++) {
      viLines.push("  + " + res.milestoneSchedule[a].label + " (" + res.milestoneSchedule[a].pct + "%): " + fmtMoney(res.milestoneSchedule[a].amount, currency));
    }
    viLines.push("- Giới hạn chỉnh sửa miễn phí: " + freeRevs + " vòng. Chỉnh sửa thêm: " + fmtMoney(res.feePerRevision, currency) + "/vòng | Giờ phát sinh ngoài scope: " + fmtMoney(res.hourlyRate, currency) + "/giờ.");
    if (res.changeRequestCost > 0) {
      viLines.push("- Dự toán phát sinh thêm (" + res.extraRevisions + " vòng + " + res.extraHours + " giờ): +" + fmtMoney(res.changeRequestCost, currency) + " => Tổng cộng: " + fmtMoney(res.grandTotalWithChanges, currency));
    }
    viLines.push("- Phí hủy dự án giữa chừng (Kill Fee " + res.killFeePct + "%): " + fmtMoney(res.killFeeAmount, currency) + ".");

    var enLines = [
      "PROJECT SCOPE & PAYMENT SCHEDULE SUMMARY",
      "Project: " + project + " | Client: " + client + " | Provider: " + freelancer,
      "- Base Budget: " + fmtMoney(res.baseBudget, currency),
      "- Rush Fee (" + res.rushFeePct + "%): " + fmtMoney(res.rushFeeAmount, currency),
      "- Total Agreement Value: " + fmtMoney(res.totalWithRush, currency),
      "- Milestone Schedule (" + res.milestoneSumPct + "%):"
    ];
    for (var b = 0; b < res.milestoneSchedule.length; b++) {
      enLines.push("  + " + res.milestoneSchedule[b].label + " (" + res.milestoneSchedule[b].pct + "%): " + fmtMoney(res.milestoneSchedule[b].amount, currency));
    }
    enLines.push("- Included Revisions: " + freeRevs + " rounds. Extra revision: " + fmtMoney(res.feePerRevision, currency) + "/round | Out-of-scope hourly rate: " + fmtMoney(res.hourlyRate, currency) + "/hr.");
    if (res.changeRequestCost > 0) {
      enLines.push("- Estimated Change-Request Add-on (" + res.extraRevisions + " rev + " + res.extraHours + " hrs): +" + fmtMoney(res.changeRequestCost, currency) + " => Grand Total: " + fmtMoney(res.grandTotalWithChanges, currency));
    }
    enLines.push("- Cancellation / Kill Fee (" + res.killFeePct + "%): " + fmtMoney(res.killFeeAmount, currency) + ".");

    var text;
    if (summaryMode === "en") text = enLines.join("\n");
    else if (summaryMode === "both") text = viLines.join("\n") + "\n\n---\n\n" + enLines.join("\n");
    else text = viLines.join("\n");

    document.getElementById("scopeSummary").textContent = text;
  }

  function init() {
    var controls = document.querySelectorAll("#sc-form input, #sc-form select");
    for (var i = 0; i < controls.length; i++) {
      controls[i].addEventListener("input", renderOutput);
      controls[i].addEventListener("change", renderOutput);
    }

    var presetBtns = document.querySelectorAll("[data-ms-preset]");
    for (var p = 0; p < presetBtns.length; p++) {
      presetBtns[p].addEventListener("click", function () {
        applyPreset(this.getAttribute("data-ms-preset"));
      });
    }

    document.getElementById("btn-add-ms").addEventListener("click", function () {
      if (milestones.length < 4) {
        var prefix = U.getLang() === "en" ? "Milestone " : "Đợt ";
        milestones.push({ label: prefix + (milestones.length + 1), pct: 0 });
        renderMilestoneEditor();
        renderOutput();
      }
    });
    document.getElementById("btn-auto-balance").addEventListener("click", function () {
      milestones = ENG.normalizeMilestones(milestones);
      renderMilestoneEditor();
      renderOutput();
      U.showToast(U.getLang() === "en" ? "Balanced milestones to 100%!" : "Đã cân bằng mốc thanh toán về 100%!");
    });

    var rushBtns = document.querySelectorAll("[data-rush-val]");
    for (var r = 0; r < rushBtns.length; r++) {
      rushBtns[r].addEventListener("click", function () {
        document.getElementById("sc-rush-pct").value = this.getAttribute("data-rush-val");
        renderOutput();
      });
    }
    var killBtns = document.querySelectorAll("[data-kill-val]");
    for (var k = 0; k < killBtns.length; k++) {
      killBtns[k].addEventListener("click", function () {
        document.getElementById("sc-kill-pct").value = this.getAttribute("data-kill-val");
        renderOutput();
      });
    }

    var modeBtns = document.querySelectorAll("[data-sum-mode]");
    for (var m = 0; m < modeBtns.length; m++) {
      modeBtns[m].addEventListener("click", function () {
        summaryMode = this.getAttribute("data-sum-mode");
        for (var j = 0; j < modeBtns.length; j++) {
          modeBtns[j].setAttribute("aria-pressed", modeBtns[j] === this ? "true" : "false");
        }
        renderOutput();
      });
    }

    document.getElementById("btn-copy-scope").addEventListener("click", function () {
      var text = document.getElementById("scopeSummary").textContent;
      U.copyTextSafe(text, "Đã sao chép bản tóm tắt Scope!", "Copied scope summary!");
      U.trackEvent("tool_copy", { tool: "scope-estimator", mode: summaryMode });
    });
    document.getElementById("btn-print-scope").addEventListener("click", function () {
      U.trackEvent("tool_print", { tool: "scope-estimator" });
      window.print();
    });

    renderMilestoneEditor();
    renderOutput();
    document.addEventListener("ais:langchange", function () {
      renderMilestoneEditor();
      renderOutput();
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();"""

    return f"""<!DOCTYPE html>
<html lang="vi" data-lang="vi">
<head>
{head_seo}
  <style>
{CSS_SHARED_BASE}
    .page-head {{ padding: 24px 0 14px; }}
    .page-head h1 {{ margin: 0 0 6px; font-size: clamp(22px, 3vw, 30px); }}
    .page-head p {{ margin: 0; color: var(--muted); }}
    .workspace {{
      display: grid;
      grid-template-columns: minmax(0, 1.05fr) minmax(0, 0.95fr);
      gap: 20px;
      align-items: start;
      margin-bottom: 32px;
    }}
    .workspace > * {{ min-width: 0; }}
    @media (max-width: 920px) {{ .workspace {{ grid-template-columns: minmax(0, 1fr); }} }}
    .panel {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius-lg);
      padding: 20px;
      box-shadow: var(--shadow-sm);
    }}
    .panel h2 {{ margin: 0 0 12px; font-size: 16.5px; }}
    .form-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 175px), 1fr)); gap: 10px; margin-bottom: 14px; }}
    .field label {{ display: block; font-size: 12px; font-weight: 700; color: var(--muted); margin-bottom: 4px; }}
    .field input, .field select {{ width: 100%; padding: 9px 10px; border: 1px solid var(--border-strong); border-radius: 9px; background: #ffffff; color: var(--ink); }}
    .ms-row {{ display: grid; grid-template-columns: minmax(0, 1fr) 86px 44px; gap: 8px; margin-bottom: 8px; }}
    .ms-row input {{ padding: 8px 10px; border: 1px solid var(--border-strong); border-radius: 8px; width: 100%; }}
    .chip-row {{ display: flex; gap: 6px; flex-wrap: wrap; margin-bottom: 10px; }}
    .chip-btn {{
      min-height: 40px;
      padding: 6px 11px;
      border-radius: 999px;
      border: 1px solid var(--border-strong);
      background: var(--surface-alt);
      color: var(--ink);
      font-size: 12px;
      font-weight: 700;
      cursor: pointer;
    }}
    .chip-btn[aria-pressed="true"] {{ background: var(--primary); border-color: var(--primary); color: #ffffff; }}
    .valid-pill {{ display: inline-flex; align-items: center; font-size: 12.5px; font-weight: 800; padding: 6px 10px; border-radius: 8px; }}
    .valid-pill.ok {{ background: var(--emerald-soft); color: var(--emerald); }}
    .valid-pill.bad {{ background: var(--danger-soft); color: var(--danger); }}
    .kpi-grid {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; margin-bottom: 14px; }}
    .kpi-card {{ background: var(--surface-alt); border: 1px solid var(--border); border-radius: 12px; padding: 12px; }}
    .kpi-card .lbl {{ font-size: 11.5px; font-weight: 700; color: var(--muted); }}
    .kpi-card .val {{ font-size: 19px; font-weight: 900; margin-top: 3px; color: var(--primary); }}
    table.sched {{ width: 100%; border-collapse: collapse; font-size: 13.5px; margin-bottom: 14px; }}
    table.sched th, table.sched td {{ padding: 8px 10px; border-bottom: 1px solid var(--border); text-align: left; }}
    table.sched thead th {{ background: var(--surface-alt); font-weight: 800; }}
    pre#scopeSummary {{
      background: #0f172a;
      color: #f8fafc;
      padding: 14px;
      border-radius: 12px;
      white-space: pre-wrap;
      word-break: break-word;
      font-size: 12.5px;
      line-height: 1.55;
      margin: 10px 0 14px;
    }}
    .upgrade-card {{
      margin: 10px 0 40px;
      background: linear-gradient(135deg, #eef2ff 0%, #ecfdf5 100%);
      border: 1px solid #c7d2fe;
      border-radius: var(--radius-lg);
      padding: 20px;
      display: flex;
      gap: 16px;
      align-items: center;
      justify-content: space-between;
      flex-wrap: wrap;
    }}
    @page {{ size: A4 portrait; margin: 12mm; }}
    @media print {{
      * {{ -webkit-print-color-adjust: exact !important; print-color-adjust: exact !important; }}
      .no-print {{ display: none !important; }}
      .workspace {{ display: block; }}
      .table-scroll {{ overflow: visible; }}
      pre#scopeSummary {{ background: #f8fafc; color: #0f172a; border: 1px solid #cbd5e1; }}
    }}
  </style>
</head>
<body>
{_render_tool_navbar("scope-estimator", "#offer-freelance-scope-shield-kit")}

  <main class="container">
    <div class="page-head">
      <h1><span class="lang-vi">Dự Toán Scope, Chia Cọc &amp; Phí Phát Sinh Freelance</span><span class="lang-en">Freelance Scope, Milestone Deposit &amp; Change-Request Estimator</span></h1>
      <p><span class="lang-vi">Thiết lập mốc đặt cọc minh bạch (tự kiểm tra tổng 100%), phí làm gấp, phí hủy ngang &amp; bảng giá sửa ngoài phạm vi để chốt khách nhanh.</span><span class="lang-en">Configure 100%-validated milestone splits, rush fees, kill fees, and out-of-scope change-request rates in seconds.</span></p>
    </div>

    <div class="workspace">
      <section id="sc-form" class="panel no-print">
        <h2><span class="lang-vi">1. Thông tin dự án &amp; Ngân sách</span><span class="lang-en">1. Project &amp; Base Budget</span></h2>
        <div class="form-grid">
          <div class="field"><label for="sc-project"><span class="lang-vi">Tên dự án</span><span class="lang-en">Project Name</span></label><input id="sc-project" type="text" value="Thiết kế Landing Page &amp; Bộ nhận diện" /></div>
          <div class="field"><label for="sc-client"><span class="lang-vi">Khách hàng</span><span class="lang-en">Client Name</span></label><input id="sc-client" type="text" value="Công ty TNHH Minh Khang" /></div>
          <div class="field"><label for="sc-freelancer"><span class="lang-vi">Freelancer / Studio</span><span class="lang-en">Freelancer / Studio</span></label><input id="sc-freelancer" type="text" value="Studio Freelance" /></div>
          <div class="field">
            <label for="sc-currency"><span class="lang-vi">Tiền tệ</span><span class="lang-en">Currency</span></label>
            <select id="sc-currency"><option value="VND" selected>VND (VNĐ)</option><option value="USD">USD ($)</option></select>
          </div>
          <div class="field"><label for="sc-budget"><span class="lang-vi">Ngân sách gốc</span><span class="lang-en">Base Project Budget</span></label><input id="sc-budget" type="number" min="0" step="500000" value="10000000" /></div>
          <div class="field"><label for="sc-free-revs"><span class="lang-vi">Số vòng sửa miễn phí</span><span class="lang-en">Included Revision Cap</span></label><input id="sc-free-revs" type="number" min="0" max="20" step="1" value="2" /></div>
        </div>

        <h2><span class="lang-vi">2. Chia mốc thanh toán (Tổng phải bằng 100%)</span><span class="lang-en">2. Milestone Payment Split (Must Total 100%)</span></h2>
        <div class="chip-row">
          <button type="button" class="chip-btn" data-ms-preset="50-50">50 / 50</button>
          <button type="button" class="chip-btn" data-ms-preset="40-30-30">40 / 30 / 30</button>
          <button type="button" class="chip-btn" data-ms-preset="30-40-30">30 / 40 / 30</button>
          <button type="button" id="btn-add-ms" class="chip-btn">+ <span class="lang-vi">Thêm mốc</span><span class="lang-en">Add</span></button>
        </div>
        <div id="sc-milestones-list"></div>
        <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin:8px 0 16px;">
          <span id="sc-ms-validation" class="valid-pill ok">Tổng: 100% ✓ Hợp lệ</span>
          <button type="button" id="btn-auto-balance" class="btn btn-primary btn-sm" hidden>
            <span class="lang-vi">Tự cân bằng 100%</span><span class="lang-en">Auto-balance 100%</span>
          </button>
        </div>

        <h2><span class="lang-vi">3. Phí làm gấp (Rush Fee) &amp; Phí hủy ngang (Kill Fee)</span><span class="lang-en">3. Rush Fee &amp; Kill Fee Protection</span></h2>
        <div class="form-grid">
          <div class="field">
            <label for="sc-rush-pct"><span class="lang-vi">Phí làm gấp Rush Fee (%)</span><span class="lang-en">Rush Fee (%)</span></label>
            <input id="sc-rush-pct" type="number" min="0" max="200" step="5" value="20" />
            <div class="chip-row" style="margin-top:6px;">
              <button type="button" class="chip-btn" data-rush-val="0">0%</button>
              <button type="button" class="chip-btn" data-rush-val="20">20%</button>
              <button type="button" class="chip-btn" data-rush-val="35">35%</button>
              <button type="button" class="chip-btn" data-rush-val="50">50%</button>
            </div>
          </div>
          <div class="field">
            <label for="sc-kill-pct"><span class="lang-vi">Phí hủy dự án Kill Fee (%)</span><span class="lang-en">Kill / Cancellation Fee (%)</span></label>
            <input id="sc-kill-pct" type="number" min="0" max="100" step="5" value="25" />
            <div class="chip-row" style="margin-top:6px;">
              <button type="button" class="chip-btn" data-kill-val="25">25%</button>
              <button type="button" class="chip-btn" data-kill-val="30">30%</button>
              <button type="button" class="chip-btn" data-kill-val="50">50%</button>
            </div>
          </div>
        </div>

        <h2><span class="lang-vi">4. Ước tính phí phát sinh ngoài Scope (Change Request)</span><span class="lang-en">4. Out-of-Scope Change-Request Estimator</span></h2>
        <div class="form-grid">
          <div class="field"><label for="sc-extra-revs"><span class="lang-vi">Số vòng sửa vượt mức</span><span class="lang-en">Extra Revision Rounds</span></label><input id="sc-extra-revs" type="number" min="0" step="1" value="0" /></div>
          <div class="field"><label for="sc-fee-rev"><span class="lang-vi">Phí mỗi vòng sửa thêm</span><span class="lang-en">Fee per Extra Revision</span></label><input id="sc-fee-rev" type="number" min="0" step="100000" value="500000" /></div>
          <div class="field"><label for="sc-extra-hrs"><span class="lang-vi">Giờ phát sinh thêm</span><span class="lang-en">Extra Out-of-Scope Hours</span></label><input id="sc-extra-hrs" type="number" min="0" step="1" value="0" /></div>
          <div class="field"><label for="sc-hr-rate"><span class="lang-vi">Đơn giá mỗi giờ phát sinh</span><span class="lang-en">Hourly Add-on Rate</span></label><input id="sc-hr-rate" type="number" min="0" step="50000" value="400000" /></div>
        </div>
      </section>

      <section class="panel">
        <h2><span class="lang-vi">Tổng Hợp Tiến Độ &amp; Bản Thỏa Thuận Gửi Khách</span><span class="lang-en">Live Schedule &amp; Client-Ready Scope Summary</span></h2>
        <div class="kpi-grid tnum">
          <div class="kpi-card"><div class="lbl"><span class="lang-vi">Tổng dự án (gồm Rush)</span><span class="lang-en">Total Fee (incl. Rush)</span></div><div id="sc-out-total" class="val">--</div></div>
          <div class="kpi-card"><div class="lbl"><span class="lang-vi">Tiền cọc Đợt 1</span><span class="lang-en">Deposit (Milestone 1)</span></div><div id="sc-out-deposit" class="val" style="color:var(--emerald);">--</div></div>
          <div class="kpi-card"><div class="lbl"><span class="lang-vi">Phụ phí Change Request</span><span class="lang-en">Change-Request Add-on</span></div><div id="sc-out-change" class="val" style="color:var(--amber);">--</div></div>
          <div class="kpi-card"><div class="lbl"><span class="lang-vi">Bảo vệ Kill Fee</span><span class="lang-en">Kill Fee Protection</span></div><div id="sc-out-kill" class="val" style="color:var(--ink);">--</div></div>
        </div>

        <div class="table-scroll">
          <table class="sched">
            <thead>
              <tr>
                <th><span class="lang-vi">Mốc thanh toán</span><span class="lang-en">Milestone</span></th>
                <th>%</th>
                <th><span class="lang-vi">Số tiền</span><span class="lang-en">Amount</span></th>
              </tr>
            </thead>
            <tbody id="sc-schedule-body"></tbody>
          </table>
        </div>

        <div class="chip-row no-print">
          <button type="button" class="chip-btn" data-sum-mode="vi" aria-pressed="true">Tiếng Việt</button>
          <button type="button" class="chip-btn" data-sum-mode="en" aria-pressed="false">English</button>
          <button type="button" class="chip-btn" data-sum-mode="both" aria-pressed="false"><span class="lang-vi">Song ngữ VI + EN</span><span class="lang-en">Bilingual VI + EN</span></button>
        </div>

        <pre id="scopeSummary" class="mono"></pre>

        <div style="display:flex;gap:8px;flex-wrap:wrap;" class="no-print">
          <button type="button" id="btn-copy-scope" class="btn btn-primary btn-sm">📋 <span class="lang-vi">Sao chép gửi Zalo/Email</span><span class="lang-en">Copy Scope Summary</span></button>
          <button type="button" id="btn-print-scope" class="btn btn-outline btn-sm">🖨️ <span class="lang-vi">In / Lưu PDF A4</span><span class="lang-en">Print / PDF</span></button>
        </div>
      </section>
    </div>

    <aside class="upgrade-card no-print">
      <div>
        <h3 style="margin:0 0 6px;">
          <span class="lang-vi">Cần hợp đồng SOW song ngữ đầy đủ điều khoản IP, bảo mật NDA, phí trễ hạn &amp; mẫu .md?</span>
          <span class="lang-en">Need Full Bilingual SOW Contracts (IP Transfer, NDA, Late Fees, Dual Signatures &amp; .md Templates)?</span>
        </h3>
        <p style="margin:0;color:var(--muted);font-size:14px;">
          <span class="lang-vi">Nâng cấp <strong>Freelance Scope Shield Pro (99.000đ)</strong> hoặc nhận trọn <strong>Combo Tổng Kết 2026 (249.000đ)</strong> kèm BillCraft Pro &amp; ShopMargin Pro.</span>
          <span class="lang-en">Upgrade to <strong>Freelance Scope Shield Pro (99,000 VND)</strong> or get the complete <strong>249,000 VND Hero Bundle</strong>.</span>
        </p>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        <a class="btn btn-primary" href="../index.html#offer-freelance-scope-shield-kit" data-track="upgrade_cta_click" data-track-meta="tool_scope_pro">
          <span class="lang-vi">Scope Shield Pro (99k) →</span><span class="lang-en">Scope Shield Pro (99k) →</span>
        </a>
        <a class="btn btn-outline" href="../index.html#offer-combo-tong-ket-2026" data-track="upgrade_cta_click" data-track-meta="tool_scope_combo">
          <span class="lang-vi">Combo 249k</span><span class="lang-en">249k Combo</span>
        </a>
      </div>
    </aside>
  </main>

  <div id="ais-toast" class="toast" role="status" aria-live="polite"></div>

  <script id="ais-scope-engine">
{JS_SCOPE_ENGINE}
  </script>
  <script id="ais-shared-utils">
{JS_SHARED_BROWSER_UTILS}
  </script>
  <script id="ais-scope-app">
{js_scope_app}
  </script>
</body>
</html>
"""


# =============================================================================
# Section 6: Public Build API & CLI Entrypoint
# =============================================================================


def _copy_seo_guides(
    out_dir: Path,
    source_dir: Path,
) -> tuple[tuple[GuideSpec, ...], tuple[str, ...]]:
    """Deterministically copy verbatim HTML SEO guides into ``<out_dir>/guides/``."""
    if not source_dir.is_dir():
        return (), ()

    copied_specs: list[GuideSpec] = []
    copied_rel_paths: list[str] = []
    canonical_names = {g.filename for g in CANONICAL_GUIDES}
    guides_out_dir = out_dir / "guides"

    for guide in CANONICAL_GUIDES:
        src = source_dir / guide.filename
        if not src.is_file():
            continue
        guides_out_dir.mkdir(parents=True, exist_ok=True)
        dst = guides_out_dir / guide.filename
        if src.resolve() != dst.resolve():
            dst.write_bytes(src.read_bytes())
        copied_specs.append(guide)
        copied_rel_paths.append(guide.rel_path)

    for extra_src in sorted(source_dir.glob("*.html")):
        if extra_src.name in canonical_names or not extra_src.is_file():
            continue
        guides_out_dir.mkdir(parents=True, exist_ok=True)
        dst = guides_out_dir / extra_src.name
        if extra_src.resolve() != dst.resolve():
            dst.write_bytes(extra_src.read_bytes())
        copied_rel_paths.append(f"guides/{extra_src.name}")

    return tuple(copied_specs), tuple(copied_rel_paths)


def build_storefront(
    output_dir: Path | str | None = None,
    env: dict[str, str] | None = None,
    guides_source_dir: Path | str | None = None,
) -> dict[str, Any]:
    """Build the complete static storefront, 3 live free tools, SEO guides, PNG preview, and SEO files."""
    cfg = load_config(env=env)
    out_dir = Path(output_dir) if output_dir is not None else DEFAULT_OUTPUT_DIR
    guides_src = (
        Path(guides_source_dir)
        if guides_source_dir is not None
        else DEFAULT_GUIDES_SOURCE_DIR
    )
    tools_dir = out_dir / "tools"
    tools_dir.mkdir(parents=True, exist_ok=True)

    copied_guide_specs, copied_guide_rel_paths = _copy_seo_guides(out_dir, guides_src)

    text_files: dict[str, str] = {
        ".nojekyll": "",
        "favicon.svg": render_favicon_svg(),
        "index.html": render_index_html(cfg, guides=copied_guide_specs),
        "robots.txt": render_robots_txt(cfg),
        "sitemap.xml": render_sitemap_xml(cfg, guide_rel_paths=copied_guide_rel_paths),
        "tools/billcraft-lite.html": render_billcraft_lite_tool_html(cfg),
        "tools/scope-estimator.html": render_scope_estimator_tool_html(cfg),
        "tools/shopee-hkd-2026.html": render_shopee_hkd_tool_html(cfg),
    }

    for rel_path, content in text_files.items():
        target = out_dir / rel_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")

    og_png_bytes = generate_og_preview_png(cfg)
    (out_dir / "og-preview.png").write_bytes(og_png_bytes)

    files_written = sorted([*text_files.keys(), *copied_guide_rel_paths, "og-preview.png"])
    return {
        "output_dir": str(out_dir.resolve()),
        "files_written": files_written,
        "offers_count": len(CANONICAL_OFFERS),
        "tools_count": len(CANONICAL_TOOLS),
        "guides_count": len(copied_guide_rel_paths),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build the Agent Income Studio static storefront, free tools, and SEO assets."
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Target directory to emit static GitHub Pages files (default: docs)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON result to stdout only",
    )
    args = parser.parse_args(argv)
    result = build_storefront(output_dir=args.output_dir)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(
            f"Built Agent Income Studio storefront -> {result['output_dir']} "
            f"({len(result['files_written'])} files, {result['offers_count']} offers, "
            f"{result['tools_count']} free tools, {result['guides_count']} SEO guides)"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
