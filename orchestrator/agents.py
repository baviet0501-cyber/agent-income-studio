"""Specialized worker agents, canonical offer catalog, 48h pivot engine, and QA auditor."""

from __future__ import annotations

import hashlib
import html
import json
import lzma
import math
import os
import re
import shutil
import stat
import struct
import subprocess
import tempfile
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
import zlib
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Callable

from .config import (
    DEFAULT_SITE_BASE_URL,
    DEFAULT_VND_PER_USD,
    Settings,
    normalize_vietqr_account_name,
    sanitize_base_url,
    sanitize_email,
    sanitize_http_url,
)
from .llm import LLMClient
from .models import (
    DistributionDraft,
    ListingPackage,
    MarketBrief,
    PivotDecision,
    ProductArtifact,
    QualityReport,
    utc_now_iso,
)
from .storage import StudioStorage, build_default_hypotheses

DEFAULT_HYPOTHESES = build_default_hypotheses()

_ZIP_ARCHIVE_EXCEPTIONS = (
    zipfile.BadZipFile,
    zipfile.LargeZipFile,
    zlib.error,
    lzma.LZMAError,
    struct.error,
    RuntimeError,
    NotImplementedError,
    EOFError,
    OSError,
    ValueError,
    OverflowError,
    KeyError,
    RecursionError,
)

CATALOG_SEEDS: list[dict[str, Any]] = [
    {
        "slug": "billcraft-pro",
        "title": "BillCraft Pro v2.0 — Offline Invoice, Quotation & VietQR Studio",
        "target_audience": "Freelancers, solo designers/developers, and small online shops in Vietnam & worldwide",
        "pain_point": "SaaS invoicing tools cost $10-$20/month and rarely support instant VietQR + bilingual VI/EN A4 PDF invoices offline",
        "pain_point_vi": "Nhiều phần mềm tạo hóa đơn thu phí 250k–500k/tháng và ít hỗ trợ tạo mã VietQR kèm xuất PDF A4 song ngữ Việt – Anh ngay trên trình duyệt",
        "product_format": "Single-file offline HTML5 web app + Bilingual User Guide + Sales Copy Bundle",
        "suggested_price_usd": 9.0,
        "suggested_price_vnd": 99000,
        "approx_usd_from_vnd": round(99000 / DEFAULT_VND_PER_USD, 2),
        "vietqr_memo": "AIS BILLCRAFT",
        "offer_type": "digital_product",
        "track": "vn_single",
        "hypothesis_id": "H1",
        "deposit_vnd": 0,
        "version": "2.0.0",
        "demand_query": "vietqr invoice offline",
        "features_vi": [
            "Tạo hóa đơn & báo giá song ngữ Việt – Anh, xuất PDF khổ A4 chuẩn in ngay trên trình duyệt",
            "Nhúng mã VietQR tự động kèm số tiền & nội dung chuyển khoản (có chế độ dự phòng offline EMVCo)",
            "Lưu lịch sử hóa đơn, sổ khách hàng & công nợ cục bộ bằng localStorage, sao lưu JSON và xuất CSV an toàn",
        ],
        "features_en": [
            "Bilingual EN/VI invoice & quotation generator with clean print-ready A4 PDF layout",
            "Instant VietQR / payment memo embedding with client address book and custom logo support",
            "100% offline localStorage invoice history with JSON backup and spreadsheet-safe CSV export",
        ],
        "recommended_channels": [
            "GitHub Pages Free Tools Hub -> Direct VietQR (0% fee, instant VND)",
            "Payhip / Ko-fi via PayPal ($0 payout floor)",
        ],
        "keywords": [
            "offline invoice generator",
            "vietqr invoice template",
            "freelancer quotation tool",
            "báo giá hóa đơn freelancer",
            "quản lý công nợ không phí tháng",
        ],
        "rationale": (
            "Solves an immediate daily pain point (getting paid faster with clean A4 PDF invoices + VietQR). "
            "One-time 99,000 VND (or $9 USD global) replaces recurring SaaS invoicing fees."
        ),
    },
    {
        "slug": "freelance-scope-shield-kit",
        "title": "Freelance Scope Shield Pro — Bilingual Contract, Brief & Milestone Tracker Kit",
        "target_audience": "Vietnamese & SEA freelancers working with domestic and overseas clients",
        "pain_point": "Scope creep and late payments happen because freelancers start projects without clear milestones, change-request fees, or deposit clauses",
        "pain_point_vi": "Freelancer hay bị khách yêu cầu sửa vô hạn hoặc chậm thanh toán vì thiếu bảng phạm vi công việc, phí phát sinh và điều khoản đặt cọc rõ ràng ngay từ đầu",
        "product_format": "Offline Bilingual Scope & Contract Generator + Milestone Payment Split + Standalone Markdown Templates",
        "suggested_price_usd": 9.0,
        "suggested_price_vnd": 99000,
        "approx_usd_from_vnd": round(99000 / DEFAULT_VND_PER_USD, 2),
        "vietqr_memo": "AIS SCOPESHIELD",
        "offer_type": "digital_product",
        "track": "vn_single",
        "hypothesis_id": "H1",
        "deposit_vnd": 0,
        "version": "2.0.0",
        "demand_query": "freelance contract scope creep",
        "features_vi": [
            "Tạo thỏa thuận phạm vi công việc (SOW) & hợp đồng dịch vụ song ngữ Việt – Anh trực tiếp offline",
            "Chia mốc thanh toán đa đợt (đặt cọc / nghiệm thu / bàn giao), tính phí change-request, điều khoản IP & kill-fee",
            "Lưu lịch sử dự án trên localStorage, xuất PDF khổ A4, Markdown & JSON kèm bộ mẫu hợp đồng .md dùng ngay",
        ],
        "features_en": [
            "Offline bilingual EN/VI project scope & service agreement generator with IP, revision, and kill-fee clauses",
            "Multi-milestone deposit split calculator and out-of-scope change-request fee estimator",
            "Local project history (localStorage), print-ready A4 PDF output, and Markdown/JSON export + standalone .md templates",
        ],
        "recommended_channels": [
            "GitHub Pages Free Scope Estimator -> Direct VietQR (0% fee)",
            "vLance.vn / Freelancer VN communities (human-approved value post)",
            "Payhip / Ko-fi via PayPal",
        ],
        "keywords": [
            "freelance contract template vietnam",
            "scope creep checklist",
            "mẫu hợp đồng freelancer song ngữ",
            "milestone payment tracker",
            "change request calculator",
        ],
        "rationale": (
            "Protects multi-million VND freelance projects from unpaid revisions and late client payments "
            "at a frictionless 99,000 VND / $9 one-time price."
        ),
    },
    {
        "slug": "smallshop-profit-margin-calc",
        "title": "ShopMargin & HKD Tax Pro 2026 — Shopee/TikTok Net Profit & Vietnam 2026 Tax Studio",
        "target_audience": "Small Vietnamese e-commerce sellers on Shopee, TikTok Shop, Facebook & Hộ Kinh Doanh (HKD)",
        "pain_point": "Sellers lose margin to 18%-28%+ Shopee/TikTok fees, return rates, and 1.5% withheld tax while struggling with 2026 Vietnam HKD tax rules",
        "pain_point_vi": "Chủ shop Shopee/TikTok dễ bán bị lỗ vì phí sàn 18%–28%+, hoàn hàng và khấu trừ thuế 1,5% trong khi cần nắm rõ ngưỡng miễn thuế 1 tỷ & sổ S1a/S2a-HKD 2026",
        "product_format": "Single-file offline HTML5 Multi-SKU Profit + Break-even ROAS + 2026 HKD Tax & 5-Bracket PIT Studio",
        "suggested_price_usd": 9.0,
        "suggested_price_vnd": 99000,
        "approx_usd_from_vnd": round(99000 / DEFAULT_VND_PER_USD, 2),
        "vietqr_memo": "AIS SHOPMARGIN",
        "offer_type": "digital_product",
        "track": "vn_single",
        "hypothesis_id": "H1",
        "deposit_vnd": 0,
        "version": "2.0.0",
        "demand_query": "shopee profit margin calculator",
        "features_vi": [
            "Preset phí sàn Shopee & TikTok Shop 2026 (18%–28%+), tính chính xác tỷ lệ hoàn hàng, phí hoàn ngược, hàng hư hỏng & thuế 1,5%",
            "Tính Break-even ROAS, tìm giá bán ngược theo biên lợi nhuận mục tiêu, quản lý bảng đa SKU cục bộ & xuất CSV/JSON/PDF",
            "Tích hợp ước tính thuế HKD 2026 (ngưỡng 1 tỷ, hoàn thuế 1,5%, chọn sổ S1a/S2a-HKD, giảm 30% TNCN) & biểu 5 bậc TNCN 2026 (tham khảo)",
        ],
        "features_en": [
            "2026 Shopee & TikTok Shop fee presets with delivered-vs-returned expected profit, reverse shipping, damage, and 1.5% tax math",
            "Break-even ROAS & reverse target-margin pricing solver, multi-SKU localStorage ledger, and CSV/JSON/A4 PDF export",
            "Built-in Vietnam 2026 HKD tax reference estimator (1B VND threshold, S1a/S2a-HKD selector, 5-bracket PIT reference tool)",
        ],
        "recommended_channels": [
            "GitHub Pages Free 2026 Shopee/HKD Calculator -> Direct VietQR (0% fee)",
            "Facebook/Threads Vietnamese e-commerce & HKD seller communities (value-first demo)",
            "Payhip / Ko-fi via PayPal",
        ],
        "keywords": [
            "tính lợi nhuận shopee tiktok shop 2026",
            "thuế hộ kinh doanh 2026 s1a s2a",
            "công cụ tính giá bán online",
            "ecommerce margin calculator offline",
            "break even roas calculator",
        ],
        "rationale": (
            "Captures peak Nov–Dec 2026 urgency around Year-1 abolition of lump-sum HKD tax, Jan 31, 2027 filing, "
            "and 18%-28%+ Shopee/TikTok fee compression."
        ),
    },
    {
        "slug": "combo-tong-ket-2026",
        "title": "Combo Tổng Kết 2026 & Tết 2027 — Full 3 Pro Apps + Excel S1a/S2a-HKD + Apps Script Pack",
        "target_audience": "Vietnamese online shop owners, Hộ Kinh Doanh (HKD), and freelancers preparing 2026 tax close & Tết 2027 sales",
        "pain_point": "Buying fragmented spreadsheets and monthly SaaS tools wastes hours during the 2026 HKD transition and Tết 2027 peak season",
        "pain_point_vi": "Chủ shop & Hộ Kinh Doanh cần trọn bộ công cụ sổ S1a/S2a-HKD (TT 152/2025), bảng giá Shopee/TikTok 2026 – Tết 2027, hóa đơn VietQR và tự động gửi PDF qua Drive/Gmail trong 1 gói duy nhất",
        "product_format": "Hero Bundle: 3 Offline Pro HTML5 Apps + 2 Formula-Driven .xlsx Workbooks + Google Apps Script Automation + 24h Setup Intake Kit",
        "suggested_price_usd": 19.0,
        "suggested_price_vnd": 249000,
        "approx_usd_from_vnd": round(249000 / DEFAULT_VND_PER_USD, 2),
        "vietqr_memo": "AIS COMBO2026",
        "offer_type": "hero_bundle",
        "track": "vn_hero_bundle",
        "hypothesis_id": "H1",
        "deposit_vnd": 0,
        "version": "2.0.0",
        "demand_query": "excel invoice template automation",
        "features_vi": [
            "Trọn bộ 3 phần mềm Offline Pro: BillCraft Pro v2.0 + Freelance Scope Shield Pro + ShopMargin & HKD Tax Pro 2026",
            "2 file Excel/Google Sheets có công thức sống (.xlsx): Sổ S1a/S2a-HKD (TT 152/2025) & Lợi nhuận Shopee/TikTok 2026 + Kế hoạch Tết 2027",
            "Mã nguồn Google Apps Script tự động xuất PDF hóa đơn -> lưu Google Drive -> tạo/gửi email khách hàng + Bộ Intake Setup 24h",
        ],
        "features_en": [
            "All 3 Offline Pro HTML5 Apps: BillCraft Pro v2.0, Freelance Scope Shield Pro, and ShopMargin & HKD Tax Pro 2026",
            "2 formula-driven .xlsx workbooks (Vietnam S1a/S2a-HKD Ledger + Shopee/TikTok 2026 & Tet 2027 Profit Planner)",
            "Google Apps Script (AutoInvoiceAndDriveDelivery.gs) for PDF -> Google Drive -> Gmail workflow plus setup guide",
        ],
        "recommended_channels": [
            "GitHub Pages Value-First Free Tools Hub -> Hero Bundle VietQR (249k VND, 0% fee)",
            "Threads / Facebook VN HKD & E-Commerce communities (value-first guide)",
            "Payhip / Ko-fi via PayPal ($19 USD Global Pro Kit)",
        ],
        "keywords": [
            "combo tổng kết 2026 hộ kinh doanh",
            "file excel sổ s1a s2a hkd tt 152",
            "kế hoạch lợi nhuận tết 2027 shopee tiktok",
            "google apps script xuất pdf hóa đơn",
        ],
        "rationale": (
            "Hero bundle priced at 249,000 VND (~$9.63) gives buyers 3 Pro apps + real .xlsx workbooks + Apps Script "
            "while needing only ~10 sales to hit the $100 sprint target."
        ),
    },
    {
        "slug": "setup-may-do-24h",
        "title": "Gói Setup May Đo 24h (Standard) — Custom Branded Invoice, VietQR & HKD Sheet Setup",
        "target_audience": "Busy Vietnamese shop owners, agencies, and freelancers who want ready-to-use branded tools installed on their own Drive/browser in 24 hours",
        "pain_point": "Many solo owners prefer paying once for a custom-branded setup (logo, bank VietQR, SKU catalog, S1a/S2a-HKD template) rather than configuring tools themselves",
        "pain_point_vi": "Nhiều chủ shop & freelancer bận rộn muốn có sẵn bộ hóa đơn VietQR gắn logo riêng, bảng giá SKU & sổ S1a/S2a-HKD cấu hình sẵn trên Drive/máy của mình trong 24 giờ",
        "product_format": "Productized 24h Setup Service (50% deposit 295,000 VND) + Interactive Scope & Intake Kit + Full Combo 2026 Included",
        "suggested_price_usd": 49.0,
        "suggested_price_vnd": 590000,
        "approx_usd_from_vnd": round(590000 / DEFAULT_VND_PER_USD, 2),
        "vietqr_memo": "AIS SETUP590",
        "offer_type": "productized_service",
        "track": "vn_service_24h",
        "hypothesis_id": "H2",
        "deposit_vnd": 295000,
        "version": "2.0.0",
        "demand_query": "google sheets automation setup",
        "features_vi": [
            "Cấu hình trọn bộ hóa đơn/báo giá gắn logo, thông tin thương hiệu & mã VietQR riêng của shop/freelancer trong 24 giờ",
            "Nạp sẵn danh mục tối đa 30 SKU hoặc hạng mục dịch vụ vào bảng tính lợi nhuận & sổ S1a/S2a-HKD trên Google Drive của khách",
            "Tặng kèm toàn bộ Combo Tổng Kết 2026 (249k) + đặt cọc trước 50% (295.000đ), nghiệm thu bản chạy thật trước khi thanh toán phần còn lại",
        ],
        "features_en": [
            "24-hour custom branded setup of offline invoice/quotation app with your logo, payment rails, and business info",
            "Pre-configured Google Sheets / Excel profit tracker (up to 30 SKUs or service items) delivered directly to your Google Drive",
            "Includes full Combo 2026 toolkit; 50% upfront deposit (295,000 VND / $24.50) with working preview before final handover",
        ],
        "recommended_channels": [
            "vLance.vn prototype-led proposals",
            "Direct Zalo / Facebook Group value demos -> 50% VietQR deposit",
            "GitHub Pages Storefront Tier 3 CTA",
        ],
        "keywords": [
            "dịch vụ setup google sheets 24h",
            "thiết kế bảng tính lợi nhuận shopee riêng",
            "setup hóa đơn vietqr thương hiệu riêng",
            "vlance google sheets excel",
        ],
        "rationale": (
            "High-AOV productized service (590,000 VND / ~$22.82): just 4–5 completed setups reach the $100 goal "
            "within the 6-day sprint with 50% upfront deposit risk protection."
        ),
    },
    {
        "slug": "setup-automation-24h",
        "title": "Gói Setup Full Automation 24h (Pro) — Branded Suite + Apps Script PDF/Drive/Gmail + SePay Ready",
        "target_audience": "Growing Vietnamese shops, studios, and small teams wanting end-to-end automated invoicing, Drive archiving, and payment tracking in 24h",
        "pain_point": "Manually generating PDFs, uploading to Drive, emailing clients, and reconciling bank transfers takes hours every week",
        "pain_point_vi": "Xuất PDF hóa đơn thủ công, lưu Drive, gửi Gmail khách và đối soát biến động số dư mất hàng giờ mỗi tuần — cần hệ thống tự động hóa 1 chạm chạy ngay trên tài khoản Google của bạn",
        "product_format": "Productized 24h Full Automation Setup (50% deposit 445,000 VND) + Apps Script Deployment + Interactive Intake Kit",
        "suggested_price_usd": 79.0,
        "suggested_price_vnd": 890000,
        "approx_usd_from_vnd": round(890000 / DEFAULT_VND_PER_USD, 2),
        "vietqr_memo": "AIS SETUP890",
        "offer_type": "productized_service",
        "track": "vn_service_24h",
        "hypothesis_id": "H2",
        "deposit_vnd": 445000,
        "version": "2.0.0",
        "demand_query": "apps script pdf invoice gmail",
        "features_vi": [
            "Bao gồm toàn bộ Gói Setup May Đo 24h + triển khai Google Apps Script tự động xuất PDF hóa đơn -> lưu Google Drive -> tạo/gửi Gmail",
            "Cấu hình bảng tổng hợp công nợ, mẫu đối soát chuyển khoản VietQR / SePay webhook và nạp tối đa 100 SKU",
            "Bàn giao trong 24 giờ kèm tài liệu & video/hướng dẫn vận hành 1-1; đặt cọc 50% (445.000đ), xem demo chạy thật trước khi thanh toán đủ",
        ],
        "features_en": [
            "Everything in 24h Standard Setup plus custom Google Apps Script PDF -> Drive -> Gmail automation on your own Google account",
            "Reconciliation dashboard template (VietQR / SePay webhook ready) and up to 100 pre-loaded SKUs or service lines",
            "24-hour delivery with handover guide; 50% upfront deposit (445,000 VND / $39.50) and live working demo before final payment",
        ],
        "recommended_channels": [
            "vLance.vn Apps Script / Excel / VietQR automation bids",
            "Direct Zalo / Email consultative outreach to inbound tool users",
            "GitHub Pages Storefront Tier 3 Pro CTA",
        ],
        "keywords": [
            "setup google apps script tự động gửi hóa đơn",
            "tự động hóa google sheets drive gmail",
            "tích hợp vietqr sepay cho shop nhỏ",
            "dịch vụ automation 24h",
        ],
        "rationale": (
            "Highest-leverage sprint offer (890,000 VND / ~$34.43): only 3 completed projects hit the full $100 goal "
            "before 2026-12-05."
        ),
    },
]

CANONICAL_OFFERS: dict[str, dict[str, Any]] = {item["slug"]: item for item in CATALOG_SEEDS}

CANONICAL_MEMO_MAP: dict[str, str] = {
    # Canonical crisp memos (PROJECT.md § Interface Contracts #1)
    "AIS BILLCRAFT": "billcraft-pro",
    "AIS SCOPESHIELD": "freelance-scope-shield-kit",
    "AIS SHOPMARGIN": "smallshop-profit-margin-calc",
    "AIS COMBO2026": "combo-tong-ket-2026",
    "AIS SETUP590": "setup-may-do-24h",
    "AIS SETUP890": "setup-automation-24h",
    # Legacy memo tags (backward compatibility)
    "BILLCRAFT": "billcraft-pro",
    "BILLCRAFTPRO": "billcraft-pro",
    "SCOPESHIELD": "freelance-scope-shield-kit",
    "SCOPESHIE": "freelance-scope-shield-kit",
    "SCOPE": "freelance-scope-shield-kit",
    "SHOPMARGIN": "smallshop-profit-margin-calc",
    "SMALLSHOP": "smallshop-profit-margin-calc",
    "COMBO2026": "combo-tong-ket-2026",
    "SETUP590": "setup-may-do-24h",
    "SETUP890": "setup-automation-24h",
}

# Pass 1: Canonical AIS memos & full offer names (checked across ALL offers BEFORE legacy fallbacks)
_CANONICAL_PRODUCT_MATCH_RULES: tuple[tuple[str, tuple[re.Pattern[str], ...]], ...] = (
    (
        "combo-tong-ket-2026",
        (
            re.compile(r"\bAIS\s*COMBO\s*2026\b", re.IGNORECASE),
            re.compile(r"COMBO\s*TONG\s*KET", re.IGNORECASE),
            re.compile(r"COMBO\s*TỔNG\s*KẾT", re.IGNORECASE),
        ),
    ),
    (
        "setup-automation-24h",
        (
            re.compile(r"\bAIS\s*SETUP\s*890\b", re.IGNORECASE),
            re.compile(r"SETUP\s*(?:FULL\s*)?AUTOMATION", re.IGNORECASE),
        ),
    ),
    (
        "setup-may-do-24h",
        (
            re.compile(r"\bAIS\s*SETUP\s*590\b", re.IGNORECASE),
            re.compile(r"SETUP\s*MAY\s*DO", re.IGNORECASE),
            re.compile(r"SETUP\s*MAY\s*ĐO", re.IGNORECASE),
        ),
    ),
    (
        "billcraft-pro",
        (
            re.compile(r"\bAIS\s*BILLCRAFT\b", re.IGNORECASE),
        ),
    ),
    (
        "freelance-scope-shield-kit",
        (
            re.compile(r"\bAIS\s*SCOPE\s*SHIELD\b", re.IGNORECASE),
        ),
    ),
    (
        "smallshop-profit-margin-calc",
        (
            re.compile(r"\bAIS\s*SHOP\s*MARGIN\b", re.IGNORECASE),
        ),
    ),
)

# Pass 2: Legacy/shorthand tags (only evaluated if Pass 1 found no canonical match)
_LEGACY_PRODUCT_MATCH_RULES: tuple[tuple[str, tuple[re.Pattern[str], ...]], ...] = (
    (
        "combo-tong-ket-2026",
        (
            re.compile(r"\bCOMBO\s*2026\b", re.IGNORECASE),
        ),
    ),
    (
        "setup-automation-24h",
        (
            re.compile(r"\bSETUP\s*890\b", re.IGNORECASE),
        ),
    ),
    (
        "setup-may-do-24h",
        (
            re.compile(r"\bSETUP\s*590\b", re.IGNORECASE),
        ),
    ),
    (
        "billcraft-pro",
        (
            re.compile(r"BILLCRAFTPRO", re.IGNORECASE),
            re.compile(r"\bBILLCRAFT\b", re.IGNORECASE),
        ),
    ),
    (
        "freelance-scope-shield-kit",
        (
            re.compile(r"SCOPESHIELD", re.IGNORECASE),
            re.compile(r"SCOPESHIE", re.IGNORECASE),
            re.compile(r"FREELANCE\s*SCOPE", re.IGNORECASE),
            re.compile(r"\bSCOPE\b", re.IGNORECASE),
        ),
    ),
    (
        "smallshop-profit-margin-calc",
        (
            re.compile(r"SHOPMARGIN", re.IGNORECASE),
            re.compile(r"SMALLSHOP", re.IGNORECASE),
            re.compile(r"SHOP\s*MARGIN", re.IGNORECASE),
            re.compile(r"PROFIT\s*MARGIN\s*CALC", re.IGNORECASE),
        ),
    ),
)

# Backward-compatible combined view (canonical rules strictly ahead of legacy rules)
_PRODUCT_MATCH_RULES = _CANONICAL_PRODUCT_MATCH_RULES + _LEGACY_PRODUCT_MATCH_RULES


def _resolve_brief_memo(brief: MarketBrief) -> str:
    """Resolve VietQR memo preferring explicit brief value, then canonical offer catalog, then slug fallback."""
    return (
        brief.vietqr_memo
        or str(CANONICAL_OFFERS.get(brief.slug, {}).get("vietqr_memo") or f"AIS {brief.slug.upper()[:12]}")
    )


def _resolve_env_or_setting(keys: tuple[str, ...], setting_value: str) -> str:
    """Resolve from process env (honoring explicit blank override across aliases) else Settings fallback."""
    saw_key = False
    for key in keys:
        if key in os.environ:
            saw_key = True
            val = os.environ[key].strip()
            if val:
                return val
    if saw_key:
        return ""
    return setting_value


_ZERO_WIDTH_RE = re.compile(r"[\u200b-\u200f\u2060\ufeff\u00ad]+")


def normalize_match_text(text: str) -> str:
    """Strip invisible zero-width/format characters and normalize to Unicode NFC."""
    if not text or not isinstance(text, str):
        return ""
    return unicodedata.normalize("NFC", _ZERO_WIDTH_RE.sub("", text))


def resolve_product_slug_from_text(text: str) -> str | None:
    """Resolve a canonical offer slug from a VietQR memo, webhook payload, or hint text.

    Two-pass resolution:
    - Pass 1 checks exact canonical slugs and ALL 6 canonical `AIS ...` tags / full offer names first.
    - Pass 2 checks legacy tags (`BILLCRAFT`, `SCOPESHIELD`, `SCOPESHIE`, `SCOPE`, `SHOPMARGIN`,
      `SMALLSHOP`) only if Pass 1 found no match, preventing generic words like "scope" in a header
      from hijacking a canonical tag like `AIS SHOPMARGIN`.
    """
    if not text or not isinstance(text, str):
        return None
    raw = normalize_match_text(text).strip()
    if not raw:
        return None

    lower_raw = raw.lower()
    for slug in CANONICAL_OFFERS:
        if slug in lower_raw:
            return slug

    normalized = re.sub(r"[\s_\-]+", " ", raw.upper()).strip()
    for slug, patterns in _CANONICAL_PRODUCT_MATCH_RULES:
        for pat in patterns:
            if pat.search(normalized):
                return slug

    for slug, patterns in _LEGACY_PRODUCT_MATCH_RULES:
        for pat in patterns:
            if pat.search(normalized):
                return slug
    return None


def _parse_iso_utc(ts: str) -> datetime | None:
    raw = (ts or "").strip()
    if not raw:
        return None
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def evaluate_pivots(
    storage: StudioStorage,
    now_utc: datetime | None = None,
) -> list[PivotDecision]:
    """Evaluate active market hypotheses (H1-H4) against deterministic 48h falsifiable pivot rules.

    Persists each `PivotDecision` into SQLite and updates hypothesis status accordingly.
    """
    storage.ensure_default_hypotheses()
    ref_now = now_utc or datetime.now(timezone.utc)
    if ref_now.tzinfo is None:
        ref_now = ref_now.replace(tzinfo=timezone.utc)

    hypotheses = storage.list_hypotheses()
    decisions: list[PivotDecision] = []

    for hyp in hypotheses:
        hyp_id = hyp["hypothesis_id"]
        track = hyp["track"]
        kpi = hyp.get("latest_kpi") or {}
        ledger_rev = storage.get_verified_revenue_for_offers(
            hyp.get("target_offers") or [],
            track=str(hyp.get("track") or "") or None,
        )

        visits = int(kpi.get("visits") or 0)
        tool_uses = int(kpi.get("tool_uses") or 0)
        checkout_intents = int(kpi.get("checkout_intents") or 0)
        inquiries = int(kpi.get("inquiries") or 0)
        outreach_sent = int(kpi.get("outreach_sent") or 0)
        paid_orders = max(int(kpi.get("paid_orders") or 0), int(ledger_rev["paid_orders"]))
        verified_revenue_vnd = max(
            int(kpi.get("verified_revenue_vnd") or 0), int(ledger_rev["verified_revenue_vnd"])
        )
        verified_revenue_usd = round(
            max(
                float(kpi.get("verified_revenue_usd") or 0.0),
                float(ledger_rev["verified_revenue_usd"]),
            ),
            2,
        )
        bounty_matches = int(kpi.get("bounty_matches") or 0)
        maintainer_responsive = bool(kpi.get("maintainer_responsive", False))

        explicit_elapsed = float(kpi.get("elapsed_hours") or 0.0)
        if explicit_elapsed > 0:
            elapsed_hours = round(explicit_elapsed, 2)
        else:
            started_dt = _parse_iso_utc(hyp.get("started_at", ""))
            elapsed_hours = (
                round(max(0.0, (ref_now - started_dt).total_seconds() / 3600.0), 2)
                if started_dt
                else 0.0
            )

        metrics = {
            "visits": visits,
            "tool_uses": tool_uses,
            "checkout_intents": checkout_intents,
            "inquiries": inquiries,
            "outreach_sent": outreach_sent,
            "paid_orders": paid_orders,
            "verified_revenue_vnd": verified_revenue_vnd,
            "verified_revenue_usd": verified_revenue_usd,
            "bounty_matches": bounty_matches,
            "maintainer_responsive": maintainer_responsive,
            "elapsed_hours": elapsed_hours,
        }

        if hyp_id == "H1" or track == "vn_bundle":
            if visits >= 150 and (paid_orders >= 2 or verified_revenue_vnd >= 498000):
                verdict = "SCALE"
                reason = (
                    f"H1 validated: {visits} visits, {paid_orders} verified paid order(s), "
                    f"{verified_revenue_vnd:,} VND verified revenue."
                )
                action = (
                    "Double down on winning VN tool-to-combo channel; upsell 249k buyers to 590k/890k 24h Setup."
                )
            elif checkout_intents >= 15 and paid_orders == 0 and (visits >= 150 or elapsed_hours >= 48.0):
                verdict = "PIVOT"
                reason = (
                    f"H1 checkout friction: {visits} visits and {checkout_intents} checkout intents "
                    f"at {elapsed_hours:.1f}h with 0 verified paid orders."
                )
                action = (
                    "Reduce payment/trust friction: enable SePay instant verification, embed 60s walkthrough, "
                    "and test a 149,000 VND intro bundle tier."
                )
            elif visits >= 150 and (checkout_intents >= 10 or paid_orders >= 1):
                verdict = "KEEP"
                reason = (
                    f"H1 showing traction: {visits} visits, {checkout_intents} checkout intents, "
                    f"{paid_orders} verified paid order(s)."
                )
                action = "Keep running current VN funnel and follow up with buyers/leads for combo upsell."
            elif elapsed_hours >= 24.0 and visits < 50 and paid_orders == 0:
                verdict = "PIVOT"
                reason = (
                    f"H1 distribution hook failure: only {visits} visits after {elapsed_hours:.1f}h "
                    "with 0 paid orders."
                )
                action = (
                    "Pivot distribution hook immediately: lead with 2026 5-Bracket PIT Calculator "
                    "or Tet 2027 Quotation Kit in high-intent VN communities."
                )
            elif elapsed_hours >= 48.0 and paid_orders == 0 and verified_revenue_vnd < 498000:
                verdict = "PIVOT"
                reason = (
                    f"H1 48h window elapsed ({elapsed_hours:.1f}h) without validation "
                    f"(visits={visits}, checkout_intents={checkout_intents}, paid_orders=0, "
                    f"verified_revenue_vnd={verified_revenue_vnd:,})."
                )
                action = (
                    "Pivot offer positioning & lead magnet; shift execution bandwidth toward highest-traction track."
                )
            else:
                verdict = "MONITOR"
                reason = (
                    f"H1 within evaluation window ({elapsed_hours:.1f}h / {hyp['test_window_hours']}h): "
                    f"visits={visits}, checkout_intents={checkout_intents}, paid_orders={paid_orders}."
                )
                action = "Continue collecting live visits, tool uses, and checkout intents before 24h/48h gate."

        elif hyp_id == "H2" or track == "vn_service_24h":
            if inquiries >= 3 and (paid_orders >= 1 or verified_revenue_vnd >= 295000):
                verdict = "SCALE"
                reason = (
                    f"H2 validated: {inquiries} qualified inquiries and {paid_orders} verified deposit/order(s) "
                    f"({verified_revenue_vnd:,} VND)."
                )
                action = (
                    "Prioritize 24h Custom Setup delivery slots (590k/890k) and send prototype-led bids on vLance/Zalo."
                )
            elif inquiries >= 3 or paid_orders >= 1 or verified_revenue_vnd >= 295000:
                verdict = "KEEP"
                reason = (
                    f"H2 positive demand signal: {inquiries} inquiries, {paid_orders} verified order(s), "
                    f"{verified_revenue_vnd:,} VND."
                )
                action = "Send tailored 15-minute working prototypes to open inquiries to close 50% deposits."
            elif inquiries == 0 and (outreach_sent >= 5 or elapsed_hours >= 48.0):
                verdict = "PIVOT"
                reason = (
                    f"H2 zero inquiries after {outreach_sent} outreach attempt(s) and {elapsed_hours:.1f}h."
                )
                action = (
                    "Pivot micro-service offer to a sharper 399,000 VND 24h Excel/Google Sheets Fix "
                    "or 690,000 VND VietQR + SePay Landing Page setup."
                )
            elif elapsed_hours >= 48.0 and paid_orders == 0 and verified_revenue_vnd < 295000 and inquiries < 3:
                verdict = "PIVOT"
                reason = (
                    f"H2 48h window elapsed ({elapsed_hours:.1f}h) without validation "
                    f"(inquiries={inquiries}, outreach_sent={outreach_sent}, paid_orders=0, "
                    f"verified_revenue_vnd={verified_revenue_vnd:,})."
                )
                action = (
                    "Pivot micro-service offer to a sharper 399,000 VND 24h Excel/Google Sheets Fix "
                    "or 690,000 VND VietQR + SePay Landing Page setup."
                )
            else:
                verdict = "MONITOR"
                reason = (
                    f"H2 within window ({elapsed_hours:.1f}h): outreach_sent={outreach_sent}, inquiries={inquiries}."
                )
                action = "Complete 5 targeted prototype-led outreach proposals before evaluating pivot."

        elif hyp_id == "H3" or track == "global_usd":
            if visits >= 200 and paid_orders >= 1 and verified_revenue_usd >= 15.0:
                verdict = "SCALE"
                reason = (
                    f"H3 validated: {visits} global visits, {paid_orders} paid order(s), "
                    f"${verified_revenue_usd:.2f} verified USD."
                )
                action = "Scale Show HN / IndieHackers / Reddit distribution pointing to Payhip / Ko-fi USD checkout."
            elif verified_revenue_usd >= 15.0 or (visits >= 200 and elapsed_hours < 36.0):
                verdict = "KEEP"
                reason = (
                    f"H3 active traction: {visits} visits, ${verified_revenue_usd:.2f} verified USD "
                    f"at {elapsed_hours:.1f}h."
                )
                action = "Maintain global USD listing and monitor Payhip/Ko-fi conversion through 36h gate."
            elif elapsed_hours >= 36.0 and (
                visits < 50 or paid_orders == 0 or verified_revenue_usd < 15.0
            ):
                verdict = "STOP"
                reason = (
                    f"H3 failed 36h gate ({elapsed_hours:.1f}h): visits={visits}, "
                    f"paid_orders={paid_orders}, verified_usd=${verified_revenue_usd:.2f}."
                )
                action = (
                    "STOP global USD track for the 2026-12-05 sprint and reallocate 100% capacity to winning VN track."
                )
            else:
                verdict = "MONITOR"
                reason = (
                    f"H3 within 36h window ({elapsed_hours:.1f}h): visits={visits}, "
                    f"verified_usd=${verified_revenue_usd:.2f}."
                )
                action = "Continue monitoring global traffic and Payhip/Ko-fi conversion until 36h checkpoint."

        elif hyp_id == "H4" or track == "oss_bounty":
            if bounty_matches >= 1 and maintainer_responsive:
                verdict = "KEEP"
                reason = (
                    f"H4 matched {bounty_matches} fresh <12h 0-PR PayPal BountyHub issue(s) "
                    "with responsive maintainer."
                )
                action = "Ship clean PR for matched PayPal BountyHub issue within 15% opportunistic time cap."
            elif elapsed_hours >= 24.0 and (bounty_matches == 0 or not maintainer_responsive):
                verdict = "STOP"
                reason = (
                    f"H4 failed 24h gate ({elapsed_hours:.1f}h): bounty_matches={bounty_matches}, "
                    f"maintainer_responsive={maintainer_responsive}."
                )
                action = (
                    "Hard STOP OSS bounty track for the 2026-12-05 sprint; archive leads for post-sprint."
                )
            else:
                verdict = "MONITOR"
                reason = (
                    f"H4 within 24h window ({elapsed_hours:.1f}h): bounty_matches={bounty_matches}, "
                    f"maintainer_responsive={maintainer_responsive}."
                )
                action = "Run `python3 main.py --scan-bounties --json` within strict <12h/0-PR PayPal filter."

        else:
            verdict = "MONITOR"
            reason = f"Custom hypothesis {hyp_id} monitored at {elapsed_hours:.1f}h."
            action = hyp.get("pivot_action") or "Collect additional KPI evidence."

        status_map = {
            "SCALE": "scaling",
            "PIVOT": "pivoted",
            "STOP": "stopped",
            "KEEP": "active",
            "MONITOR": "active",
        }
        decision = PivotDecision(
            hypothesis_id=hyp_id,
            verdict=verdict,
            reason=reason,
            recommended_action=action,
            metrics_snapshot=metrics,
            decided_at=ref_now.isoformat(timespec="seconds"),
        )
        storage.record_pivot_decision(decision)
        storage.update_hypothesis_status(hyp_id, status_map[verdict])
        decisions.append(decision)

    return decisions


def _strict_non_neg_int(val: Any) -> int:
    """Parse a non-negative integer signal from JSON, rejecting booleans and non-finite/negative values."""
    if val is None:
        return 0
    if isinstance(val, bool):
        raise TypeError("boolean is not a valid integer signal")
    if isinstance(val, int):
        if val < 0:
            raise ValueError("negative integer signal")
        return val
    if isinstance(val, float):
        if not math.isfinite(val):
            raise ValueError("non-finite float signal")
        if val < 0:
            raise ValueError("negative float signal")
        return int(val)
    if isinstance(val, str):
        parsed = int(val.strip())
        if parsed < 0:
            raise ValueError("negative integer signal")
        return parsed
    raise TypeError(f"expected integer signal, got {type(val).__name__}")


class MarketResearchAgent:
    """Agent 1: Multi-track market researcher with live public signal fetching & opportunity scoring."""

    name = "MarketResearchAgent"

    _BASE_CATALYST_SCORES: dict[str, float] = {
        "combo-tong-ket-2026": 35.0,
        "setup-may-do-24h": 34.0,
        "setup-automation-24h": 32.0,
        "smallshop-profit-margin-calc": 28.0,
        "billcraft-pro": 26.0,
        "freelance-scope-shield-kit": 24.0,
    }

    def __init__(
        self,
        llm: LLMClient,
        storage: StudioStorage | None = None,
        settings: Settings | None = None,
        signal_fetcher: Callable[[dict[str, Any]], list[dict[str, Any]]] | None = None,
    ) -> None:
        self.llm = llm
        self.storage = storage
        self.settings = settings
        self.signal_fetcher = signal_fetcher

    def _http_json(self, url: str, timeout: int = 4) -> dict[str, Any]:
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "AgentIncomeStudio/2.0",
                "Accept": "application/json",
            },
            method="GET",
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            try:
                parsed = json.loads(resp.read().decode("utf-8"))
            except RecursionError as exc:
                raise ValueError("JSON nesting too deep") from exc
        if not isinstance(parsed, dict):
            raise ValueError(f"Expected JSON object, got {type(parsed).__name__}")
        return parsed

    def _http_head_status(self, url: str, timeout: int = 4) -> int:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "AgentIncomeStudio/2.0"},
            method="HEAD",
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return int(resp.status)

    def fetch_live_signals(self, offer: dict[str, Any]) -> list[dict[str, Any]]:
        """Fetch real read-only public signals with strict zero-fabrication offline fallback."""
        if self.signal_fetcher is not None:
            try:
                custom = self.signal_fetcher(offer)
                return list(custom) if isinstance(custom, list) else []
            except Exception as exc:
                return [
                    {
                        "source": "custom_signal_fetcher",
                        "status": "unavailable",
                        "detail": f"{type(exc).__name__}: {exc}",
                    }
                ]

        if not (self.settings and self.settings.live_signals_enabled):
            return [
                {
                    "source": "live_signals",
                    "status": "disabled",
                    "detail": "Live signal fetching disabled (deterministic offline mode)",
                }
            ]

        signals: list[dict[str, Any]] = []
        repo = self.settings.github_repo.strip()
        site_url = sanitize_http_url(self.settings.site_base_url)
        query = urllib.parse.quote(str(offer.get("demand_query") or offer["slug"]))

        if repo:
            try:
                data = self._http_json(f"https://api.github.com/repos/{repo}", timeout=4)
                signals.append(
                    {
                        "source": "github_repo",
                        "status": "ok",
                        "stars": _strict_non_neg_int(data.get("stargazers_count")),
                        "forks": _strict_non_neg_int(data.get("forks_count")),
                        "open_issues": _strict_non_neg_int(data.get("open_issues_count")),
                        "has_pages": bool(data.get("has_pages", False)),
                    }
                )
            except (
                urllib.error.URLError,
                TimeoutError,
                OSError,
                json.JSONDecodeError,
                ValueError,
                TypeError,
                OverflowError,
            ) as exc:
                signals.append(
                    {"source": "github_repo", "status": "unavailable", "detail": f"{type(exc).__name__}: {exc}"}
                )

        if site_url:
            try:
                code = self._http_head_status(site_url, timeout=4)
                signals.append(
                    {
                        "source": "storefront_pages",
                        "status": "ok",
                        "http_status": code,
                        "live": 200 <= code < 400,
                    }
                )
            except (urllib.error.URLError, TimeoutError, OSError, ValueError, TypeError) as exc:
                signals.append(
                    {
                        "source": "storefront_pages",
                        "status": "unavailable",
                        "detail": f"{type(exc).__name__}: {exc}",
                    }
                )

        try:
            gh_search = self._http_json(
                f"https://api.github.com/search/repositories?q={query}&per_page=1",
                timeout=4,
            )
            signals.append(
                {
                    "source": "github_demand_proxy",
                    "status": "ok",
                    "query": offer.get("demand_query") or offer["slug"],
                    "demand_count": _strict_non_neg_int(gh_search.get("total_count")),
                }
            )
        except (
            urllib.error.URLError,
            TimeoutError,
            OSError,
            json.JSONDecodeError,
            ValueError,
            TypeError,
            OverflowError,
        ) as exc:
            signals.append(
                {
                    "source": "github_demand_proxy",
                    "status": "unavailable",
                    "detail": f"{type(exc).__name__}: {exc}",
                }
            )

        try:
            hn_search = self._http_json(
                f"https://hn.algolia.com/api/v1/search?query={query}&tags=story&hitsPerPage=1",
                timeout=4,
            )
            signals.append(
                {
                    "source": "hn_algolia_demand",
                    "status": "ok",
                    "query": offer.get("demand_query") or offer["slug"],
                    "demand_count": _strict_non_neg_int(hn_search.get("nbHits")),
                }
            )
        except (
            urllib.error.URLError,
            TimeoutError,
            OSError,
            json.JSONDecodeError,
            ValueError,
            TypeError,
            OverflowError,
        ) as exc:
            signals.append(
                {
                    "source": "hn_algolia_demand",
                    "status": "unavailable",
                    "detail": f"{type(exc).__name__}: {exc}",
                }
            )

        return signals

    def score_offer(
        self,
        offer: dict[str, Any],
        hyp_statuses: dict[str, str],
        signals: list[dict[str, Any]] | None = None,
    ) -> float:
        """Compute deterministic multi-track composite opportunity score (0..100)."""
        vnd_per_usd = (
            self.settings.vnd_per_usd
            if (self.settings and math.isfinite(self.settings.vnd_per_usd) and self.settings.vnd_per_usd >= 1.0)
            else DEFAULT_VND_PER_USD
        )
        goal_vnd = max(1.0, 100.0 * vnd_per_usd)
        price_vnd = float(offer["suggested_price_vnd"])

        aov_score = min(35.0, (price_vnd / goal_vnd) * 100.0 * 1.15)
        catalyst_score = self._BASE_CATALYST_SCORES.get(offer["slug"], 22.0)

        rail_score = 15.0  # VietQR 0% fee active
        if self.settings and (
            sanitize_http_url(self.settings.payhip_store_url)
            or sanitize_http_url(self.settings.kofi_page_url)
        ):
            rail_score += 5.0

        hyp_id = str(offer.get("hypothesis_id") or "H1")
        hyp_status = hyp_statuses.get(hyp_id, "active")
        hyp_bonus = {
            "scaling": 15.0,
            "validated": 12.0,
            "active": 0.0,
            "pivoted": 5.0,
            "stopped": -30.0,
        }.get(hyp_status, 0.0)

        signal_boost = 0.0
        for sig in signals or []:
            if not isinstance(sig, dict) or sig.get("status") != "ok":
                continue
            raw_demand = sig.get("demand_count")
            if isinstance(raw_demand, bool) or raw_demand is None:
                continue
            try:
                if isinstance(raw_demand, float) and not math.isfinite(raw_demand):
                    continue
                demand = int(raw_demand)
                if demand > 0:
                    signal_boost = min(10.0, signal_boost + min(5.0, min(demand, 100) / 20.0))
            except (TypeError, ValueError, OverflowError):
                continue

        total = max(0.0, min(100.0, aov_score + catalyst_score + rail_score + hyp_bonus + signal_boost))
        return round(total, 2)

    def _match_hint(self, niche_hint: str) -> dict[str, Any] | None:
        hint = normalize_match_text(niche_hint or "").strip()
        if not hint:
            return None
        resolved = resolve_product_slug_from_text(hint)
        if resolved and resolved in CANONICAL_OFFERS:
            return CANONICAL_OFFERS[resolved]
        low = re.sub(r"\s+", " ", hint.lower())
        for item in CATALOG_SEEDS:
            if (
                low in item["slug"].lower()
                or low in item["title"].lower()
                or low == str(item.get("track", "")).lower()
                or low == str(item.get("offer_type", "")).lower()
                or any(low in kw.lower() for kw in item.get("keywords", []))
            ):
                return item
        return None

    def run(self, niche_hint: str = "", cycle_index: int = 0) -> MarketBrief:
        hyp_statuses: dict[str, str] = {}
        if self.storage is not None:
            self.storage.ensure_default_hypotheses()
            for hyp in self.storage.list_hypotheses():
                hyp_statuses[hyp["hypothesis_id"]] = hyp["status"]

        matched = self._match_hint(niche_hint)
        if matched is not None:
            seed = matched
        else:
            ranked = sorted(
                CATALOG_SEEDS,
                key=lambda item: (
                    -self.score_offer(item, hyp_statuses),
                    item["slug"],
                ),
            )
            active_ranked = [
                item
                for item in ranked
                if hyp_statuses.get(str(item.get("hypothesis_id") or "H1"), "active") != "stopped"
            ]
            pool = active_ranked or ranked
            seed = pool[cycle_index % len(pool)]

        live_signals = self.fetch_live_signals(seed)
        score = self.score_offer(seed, hyp_statuses, signals=live_signals)
        fallback_rationale = seed["rationale"]
        resp = self.llm.generate(
            system_prompt=(
                "You are a pragmatic digital-product and productized-service market researcher focused on Vietnam "
                "and global micro-tools targeting $100 verified revenue through 2026-12-05. "
                "Give a concise 2-sentence positioning rationale without hype."
            ),
            user_prompt=(
                f"Offer: {seed['title']}\nType: {seed.get('offer_type', 'digital_product')}\n"
                f"Price: {seed['suggested_price_vnd']:,} VND / ${seed['suggested_price_usd']:.0f} USD\n"
                f"Audience: {seed['target_audience']}\nPain point: {seed['pain_point']}\n"
                f"Opportunity score: {score}/100\nNiche hint: {niche_hint or 'auto'}"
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
            suggested_price_usd=float(seed["suggested_price_usd"]),
            suggested_price_vnd=int(seed["suggested_price_vnd"]),
            recommended_channels=list(seed["recommended_channels"]),
            keywords=list(seed["keywords"]),
            rationale=resp.text.strip() or fallback_rationale,
            vietqr_memo=str(seed.get("vietqr_memo") or f"AIS {seed['slug'].upper()[:12]}"),
            offer_type=str(seed.get("offer_type") or "digital_product"),
            track=str(seed.get("track") or "vn_single"),
            hypothesis_id=str(seed.get("hypothesis_id") or "H1"),
            deposit_vnd=int(seed.get("deposit_vnd") or 0),
            features_vi=list(seed.get("features_vi") or []),
            features_en=list(seed.get("features_en") or []),
            live_signals=live_signals,
            score=score,
        )


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


class ProductBuilderAgent:
    """Agent 2: Builds and packages sellable, zero-dependency digital product bundles."""

    name = "ProductBuilderAgent"

    _SKIP_NAMES = frozenset(
        {
            ".DS_Store",
            "Thumbs.db",
            ".env",
            ".gitkeep",
            "generate_workbooks.py",
            "sales_page_vietqr.html",
            "manifest.json",
        }
    )

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def run(self, brief: MarketBrief) -> ProductArtifact:
        bundle_dir = self.settings.output_dir / brief.slug
        if bundle_dir.exists():
            shutil.rmtree(bundle_dir)
        bundle_dir.mkdir(parents=True, exist_ok=True)
        self.settings.output_dir.mkdir(parents=True, exist_ok=True)

        buyer_rel_paths: list[str] = []
        curated_source = self.settings.root_dir / "products" / brief.slug

        if curated_source.exists() and self._has_deliverables(curated_source):
            buyer_rel_paths.extend(self._copy_curated_tree(curated_source, bundle_dir))
            if brief.slug == "combo-tong-ket-2026":
                products_root = self.settings.root_dir / "products"
                for sub_slug in (
                    "billcraft-pro",
                    "freelance-scope-shield-kit",
                    "smallshop-profit-margin-calc",
                ):
                    sub_dir = products_root / sub_slug
                    if sub_dir.exists() and self._has_deliverables(sub_dir):
                        for rel in self._copy_curated_tree(sub_dir, bundle_dir / "apps" / sub_slug):
                            buyer_rel_paths.append(f"apps/{sub_slug}/{rel}")
        elif brief.offer_type == "productized_service":
            buyer_rel_paths.extend(self._generate_service_intake_kit(brief, bundle_dir))
        elif brief.slug == "combo-tong-ket-2026":
            buyer_rel_paths.extend(self._generate_combo_fallback_bundle(brief, bundle_dir))
        else:
            buyer_rel_paths.extend(self._generate_micro_tool_bundle(brief, bundle_dir))

        buyer_files = sorted(
            {
                rel
                for rel in buyer_rel_paths
                if rel and rel != "sales_page_vietqr.html" and rel != "manifest.json"
            }
        )

        manifest_entries: list[dict[str, Any]] = []
        for rel in buyer_files:
            file_path = bundle_dir / rel
            manifest_entries.append(
                {
                    "path": rel,
                    "sha256": _sha256_file(file_path),
                    "size_bytes": file_path.stat().st_size,
                }
            )

        version = str(CANONICAL_OFFERS.get(brief.slug, {}).get("version") or "2.0.0")
        manifest_payload = {
            "slug": brief.slug,
            "title": brief.title,
            "version": version,
            "built_at": utc_now_iso(),
            "offer_type": brief.offer_type,
            "price_usd": brief.suggested_price_usd,
            "price_vnd": brief.suggested_price_vnd,
            "vietqr_memo": _resolve_brief_memo(brief),
            "files": manifest_entries,
        }
        metadata_file = bundle_dir / "manifest.json"
        metadata_file.write_text(
            json.dumps(manifest_payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        zip_path = self.settings.output_dir / f"{brief.slug}-release.zip"
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for rel in buyer_files:
                zf.write(bundle_dir / rel, arcname=f"{brief.slug}/{rel}")
            zf.write(metadata_file, arcname=f"{brief.slug}/manifest.json")

        # Public preview checkout page sits beside bundle_dir, NEVER inside buyer ZIP or manifest.json
        checkout_file = bundle_dir / "sales_page_vietqr.html"
        checkout_file.write_text(self._build_vietqr_sales_page(brief), encoding="utf-8")

        all_files_created = buyer_files + ["manifest.json", "sales_page_vietqr.html"]
        return ProductArtifact(
            slug=brief.slug,
            bundle_dir=str(bundle_dir),
            zip_path=str(zip_path),
            files_created=all_files_created,
            summary=(
                f"Packaged {len(buyer_files)} buyer files + manifest.json into {zip_path.name}"
            ),
        )

    def _has_deliverables(self, source_dir: Path) -> bool:
        for item in source_dir.rglob("*"):
            if not item.is_file():
                continue
            if "__pycache__" in item.parts or item.suffix in {".pyc", ".pyo"}:
                continue
            if item.name in self._SKIP_NAMES:
                continue
            return True
        return False

    def _copy_curated_tree(self, source_dir: Path, dest_dir: Path) -> list[str]:
        copied: list[str] = []
        for src in sorted(source_dir.rglob("*")):
            if not src.is_file():
                continue
            if "__pycache__" in src.parts or src.suffix in {".pyc", ".pyo"}:
                continue
            if src.name in self._SKIP_NAMES:
                continue
            rel = src.relative_to(source_dir).as_posix()
            dest = dest_dir / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest)
            copied.append(rel)
        return copied

    def _generate_combo_fallback_bundle(self, brief: MarketBrief, bundle_dir: Path) -> list[str]:
        """Fallback packager when curated products/combo-tong-ket-2026/ is not yet present."""
        created: list[str] = []
        products_root = self.settings.root_dir / "products"
        for sub_slug in (
            "billcraft-pro",
            "freelance-scope-shield-kit",
            "smallshop-profit-margin-calc",
        ):
            sub_dir = products_root / sub_slug
            if sub_dir.exists() and self._has_deliverables(sub_dir):
                for rel in self._copy_curated_tree(sub_dir, bundle_dir / sub_slug):
                    created.append(f"{sub_slug}/{rel}")

        overview_path = bundle_dir / "BUNDLE_OVERVIEW.md"
        features_vi = "\n".join(f"- {f}" for f in (brief.features_vi or [brief.pain_point_vi]))
        features_en = "\n".join(f"- {f}" for f in (brief.features_en or [brief.pain_point]))
        overview_path.write_text(
            f"# {brief.title}\n\n"
            f"## Bao gồm / Included Deliverables\n{features_vi}\n\n"
            f"## English Summary\n{features_en}\n\n"
            f"## Thanh toán & Nội dung chuyển khoản\n"
            f"- Giá trọn bộ: **{brief.suggested_price_vnd:,} VNĐ**\n"
            f"- Mã chuyển khoản VietQR: `{_resolve_brief_memo(brief)}`\n",
            encoding="utf-8",
        )
        created.append(overview_path.name)

        guide_path = bundle_dir / "USER_GUIDE.md"
        guide_path.write_text(
            f"# {brief.title} — Hướng dẫn sử dụng / User Guide\n\n"
            f"## 1. Giải nén và mở công cụ (Tiếng Việt)\n"
            f"1. Giải nén file `{brief.slug}-release.zip` vào một thư mục trên máy tính.\n"
            f"2. Mở các file `index.html` trong từng thư mục sản phẩm bằng Chrome, Edge hoặc Safari (chạy 100% offline).\n"
            f"3. Nếu có file `.xlsx` hoặc `.gs`, tải lên Google Drive / Google Sheets để sử dụng ngay.\n\n"
            f"## 2. Quick Start (English)\n"
            f"1. Unzip `{brief.slug}-release.zip` locally.\n"
            f"2. Open each product's `index.html` in any modern browser — no accounts or subscriptions required.\n"
            f"3. Keep backups regularly via JSON/CSV export inside each tool.\n\n"
            f"## 3. Lưu ý thuế tham khảo / Tax Reference Notice\n"
            f"Các phép tính thuế HKD 2026 mang tính tham khảo; vui lòng đối chiếu với Cổng Thuế điện tử "
            f"`thuedientu.gdt.gov.vn` / eTax Mobile hoặc kế toán thuế trước khi nộp tờ khai chính thức.\n",
            encoding="utf-8",
        )
        created.append(guide_path.name)
        return created

    def _generate_service_intake_kit(self, brief: MarketBrief, bundle_dir: Path) -> list[str]:
        """Generate a production-grade interactive 24h Custom Setup Intake Kit & Scope Estimator."""
        title_esc = html.escape(brief.title)
        resolved_memo = _resolve_brief_memo(brief)
        memo_esc = html.escape(resolved_memo)
        base_price = int(brief.suggested_price_vnd)
        deposit = int(brief.deposit_vnd or (base_price // 2))
        is_pro = brief.slug == "setup-automation-24h"
        sku_limit = 100 if is_pro else 30

        index_html = f"""<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{title_esc}</title>
  <style>
    :root {{ --bg: #f8fafc; --card: #ffffff; --ink: #0f172a; --muted: #475569; --accent: #0f766e; --line: #cbd5e1; }}
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: var(--bg); color: var(--ink); line-height: 1.55; padding: 20px; }}
    .wrap {{ max-width: 920px; margin: 0 auto; background: var(--card); border: 1px solid #e2e8f0; border-radius: 16px; padding: 26px; box-shadow: 0 12px 30px rgba(15, 23, 42, .06); }}
    .topbar {{ display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; border-bottom: 1px solid #e2e8f0; padding-bottom: 14px; margin-bottom: 18px; }}
    h1 {{ margin: 0; font-size: 22px; color: var(--accent); }}
    .sub {{ margin: 4px 0 0; color: var(--muted); font-size: 13.5px; }}
    .grid {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; }}
    label {{ display: block; font-size: 13px; font-weight: 600; color: #334155; margin-bottom: 4px; }}
    input, select, textarea {{ width: 100%; padding: 9px 11px; border: 1px solid var(--line); border-radius: 8px; font: inherit; background: #fff; color: var(--ink); }}
    textarea {{ min-height: 82px; resize: vertical; }}
    .summary {{ margin-top: 18px; padding: 16px; border-radius: 12px; background: #f0fdfa; border: 1px solid #99f6e4; display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; }}
    .kpi small {{ display: block; color: var(--muted); font-size: 12px; }}
    .kpi strong {{ font-size: 20px; color: var(--accent); }}
    .actions {{ display: flex; flex-wrap: wrap; gap: 10px; margin-top: 16px; }}
    button {{ padding: 9px 14px; border-radius: 8px; border: 1px solid var(--line); background: #fff; color: var(--ink); font-weight: 600; cursor: pointer; }}
    button.primary {{ background: var(--accent); border-color: var(--accent); color: #fff; }}
    pre {{ margin-top: 16px; padding: 16px; border-radius: 10px; background: #f1f5f9; border: 1px solid #e2e8f0; white-space: pre-wrap; font-size: 13px; overflow-x: auto; }}
    .history {{ margin-top: 18px; border-top: 1px solid #e2e8f0; padding-top: 14px; }}
    .history-item {{ display: flex; justify-content: space-between; align-items: center; gap: 8px; padding: 8px 10px; border: 1px solid #e2e8f0; border-radius: 8px; margin-top: 8px; font-size: 13px; }}
    .status {{ margin-top: 10px; font-size: 13px; color: var(--accent); font-weight: 600; }}
    @media (max-width: 700px) {{
      body {{ padding: 10px; }}
      .wrap {{ padding: 16px; }}
      .grid, .summary {{ grid-template-columns: 1fr; }}
    }}
    @media print {{
      body {{ background: #fff; padding: 0; }}
      .wrap {{ box-shadow: none; border: none; padding: 0; }}
      .no-print {{ display: none !important; }}
    }}
  </style>
</head>
<body>
  <main class="wrap">
    <header class="topbar">
      <div>
        <h1 id="appTitle">{title_esc}</h1>
        <p class="sub" id="appSub">Phiếu tiếp nhận yêu cầu &amp; ước tính đặt cọc 50% triển khai trong 24 giờ (100% Offline)</p>
      </div>
      <div class="no-print">
        <button id="langBtn" type="button">EN / VI</button>
      </div>
    </header>

    <section class="grid">
      <div>
        <label for="bizName" data-i18n="biz">Tên shop / thương hiệu</label>
        <input id="bizName" type="text" value="Cửa hàng Minh Anh" />
      </div>
      <div>
        <label for="ownerContact" data-i18n="contact">Email / Zalo nhận bàn giao</label>
        <input id="ownerContact" type="text" value="owner@example.com" />
      </div>
      <div>
        <label for="tierSelect" data-i18n="tier">Gói triển khai 24h</label>
        <select id="tierSelect">
          <option value="590000" {"" if is_pro else "selected"}>Standard 24h — 590.000 VNĐ (tối đa 30 SKU)</option>
          <option value="890000" {"selected" if is_pro else ""}>Full Automation 24h — 890.000 VNĐ (Apps Script + 100 SKU)</option>
        </select>
      </div>
      <div>
        <label for="skuCount" data-i18n="skus">Số lượng SKU / hạng mục cần nạp</label>
        <input id="skuCount" type="number" min="1" max="500" value="{sku_limit}" />
      </div>
      <div>
        <label for="bankInfo" data-i18n="bank">Ngân hàng &amp; STK nhúng VietQR</label>
        <input id="bankInfo" type="text" value="MB Bank - STK của khách" />
      </div>
      <div>
        <label for="channels" data-i18n="channels">Kênh bán chính</label>
        <select id="channels">
          <option value="Shopee + TikTok Shop + HKD">Shopee + TikTok Shop + HKD</option>
          <option value="Freelance / Agency (Báo giá + Hóa đơn)">Freelance / Agency (Báo giá + Hóa đơn)</option>
          <option value="Bán lẻ Facebook / Zalo + Cửa hàng">Bán lẻ Facebook / Zalo + Cửa hàng</option>
        </select>
      </div>
      <div style="grid-column: 1 / -1;">
        <label for="notes" data-i18n="notes">Yêu cầu bổ sung (logo, biểu mẫu thuế S1a/S2a-HKD, Apps Script)</label>
        <textarea id="notes">Gắn logo thương hiệu, cấu hình mã VietQR mặc định và kiểm thử xuất PDF khổ A4 trên Google Drive.</textarea>
      </div>
    </section>

    <section class="summary">
      <div class="kpi"><small id="lblTotal">Tổng chi phí trọn gói</small><strong id="totalVnd">{base_price:,} ₫</strong></div>
      <div class="kpi"><small id="lblDeposit">Đặt cọc 50% khởi tạo</small><strong id="depositVnd">{deposit:,} ₫</strong></div>
      <div class="kpi"><small id="lblBalance">Thanh toán 50% sau nghiệm thu</small><strong id="balanceVnd">{base_price - deposit:,} ₫</strong></div>
    </section>

    <div class="actions no-print">
      <button class="primary" id="saveBtn" type="button">Lưu phiếu vào máy</button>
      <button id="copyBtn" type="button">Sao chép phiếu Markdown</button>
      <button id="exportJsonBtn" type="button">Xuất JSON</button>
      <button id="exportCsvBtn" type="button">Xuất CSV</button>
      <button id="printBtn" type="button">In / Lưu PDF A4</button>
    </div>
    <div id="statusMsg" class="status" role="status"></div>

    <pre id="briefOutput"></pre>

    <section class="history no-print">
      <h2 style="margin:0; font-size:16px;" id="histTitle">Lịch sử phiếu đã lưu cục bộ</h2>
      <div id="historyList"></div>
    </section>
  </main>

  <script>
    const STORAGE_KEY = "ais_service_intake_v2";
    const MEMO_CODE = "{memo_esc}";
    let lang = "vi";

    function fmtVnd(amount) {{
      return Math.round(Number(amount) || 0).toLocaleString("vi-VN") + " ₫";
    }}

    function readState() {{
      const base = Number(document.getElementById("tierSelect").value) || {base_price};
      const skus = Math.max(1, Number(document.getElementById("skuCount").value) || 1);
      const extraSkus = Math.max(0, skus - (base >= 890000 ? 100 : 30));
      const extraFee = Math.ceil(extraSkus / 20) * 50000;
      const total = base + extraFee;
      const deposit = Math.round(total * 0.5);
      const balance = total - deposit;
      return {{
        bizName: document.getElementById("bizName").value.trim(),
        ownerContact: document.getElementById("ownerContact").value.trim(),
        basePrice: base,
        skuCount: skus,
        extraFee: extraFee,
        totalVnd: total,
        depositVnd: deposit,
        balanceVnd: balance,
        bankInfo: document.getElementById("bankInfo").value.trim(),
        channels: document.getElementById("channels").value,
        notes: document.getElementById("notes").value.trim(),
        memo: base >= 890000 ? "AIS SETUP890" : (MEMO_CODE || "AIS SETUP590"),
        updatedAt: new Date().toISOString()
      }};
    }}

    function buildMarkdown(s) {{
      if (lang === "en") {{
        return [
          "# 24H CUSTOM SETUP INTAKE BRIEF",
          "Business / Brand: " + s.bizName,
          "Delivery Contact: " + s.ownerContact,
          "Sales Channel: " + s.channels,
          "SKU / Line Items: " + s.skuCount,
          "VietQR Bank Details: " + s.bankInfo,
          "Total Fee: " + fmtVnd(s.totalVnd),
          "50% Upfront Deposit: " + fmtVnd(s.depositVnd) + " (Memo: " + s.memo + ")",
          "50% Balance on Acceptance: " + fmtVnd(s.balanceVnd),
          "Notes: " + s.notes
        ].join("\\n");
      }}
      return [
        "# PHIẾU YÊU CẦU TRIỂN KHAI SETUP 24H",
        "Thương hiệu / Shop: " + s.bizName,
        "Email / Zalo bàn giao: " + s.ownerContact,
        "Kênh kinh doanh: " + s.channels,
        "Số SKU / hạng mục cần nạp: " + s.skuCount,
        "Thông tin VietQR tích hợp: " + s.bankInfo,
        "Tổng chi phí trọn gói: " + fmtVnd(s.totalVnd),
        "Đặt cọc 50% khởi tạo: " + fmtVnd(s.depositVnd) + " (Nội dung CK: " + s.memo + ")",
        "Thanh toán 50% sau nghiệm thu: " + fmtVnd(s.balanceVnd),
        "Ghi chú triển khai: " + s.notes
      ].join("\\n");
    }}

    function renderBrief() {{
      const s = readState();
      document.getElementById("totalVnd").textContent = fmtVnd(s.totalVnd);
      document.getElementById("depositVnd").textContent = fmtVnd(s.depositVnd);
      document.getElementById("balanceVnd").textContent = fmtVnd(s.balanceVnd);
      document.getElementById("briefOutput").textContent = buildMarkdown(s);
    }}

    function loadHistory() {{
      try {{
        const raw = localStorage.getItem(STORAGE_KEY);
        const parsed = raw ? JSON.parse(raw) : [];
        return Array.isArray(parsed) ? parsed : [];
      }} catch (_err) {{
        return [];
      }}
    }}

    function renderHistory() {{
      const container = document.getElementById("historyList");
      const items = loadHistory();
      container.innerHTML = "";
      if (!items.length) {{
        container.textContent = lang === "en" ? "No saved briefs yet." : "Chưa có phiếu nào được lưu cục bộ.";
        return;
      }}
      items.slice(0, 10).forEach(function (item) {{
        const row = document.createElement("div");
        row.className = "history-item";
        const info = document.createElement("span");
        info.textContent = item.bizName + " · " + fmtVnd(item.totalVnd) + " · " + item.memo;
        row.appendChild(info);
        container.appendChild(row);
      }});
    }}

    function saveCurrentBrief() {{
      const s = readState();
      const items = loadHistory();
      items.unshift(s);
      localStorage.setItem(STORAGE_KEY, JSON.stringify(items.slice(0, 20)));
      renderHistory();
      document.getElementById("statusMsg").textContent =
        lang === "en" ? "Saved intake brief to localStorage." : "Đã lưu phiếu vào localStorage trên máy.";
    }}

    function downloadText(filename, content, mimeType) {{
      const blob = new Blob([content], {{ type: mimeType }});
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(function () {{ URL.revokeObjectURL(url); }}, 500);
    }}

    function exportJson() {{
      const s = readState();
      downloadText("setup-24h-intake.json", JSON.stringify(s, null, 2), "application/json;charset=utf-8");
    }}

    const CSV_FORMULA_TRIGGER_RE = /^[\\s\\u0000-\\u001f\\uFEFF]*[=+\\-@\\t\\r]/;

    function escapeCsvCell(v) {{
      if (typeof v === "number") {{
        if (!Number.isFinite(v)) return "";
        return v === 0 ? "0" : String(v);
      }}
      let str = typeof v === "string" ? v : (typeof v === "boolean" ? String(v) : "");
      if (CSV_FORMULA_TRIGGER_RE.test(str)) {{
        str = "'" + str;
      }}
      if (/[",\\r\\n\\t]/.test(str)) {{
        return '"' + str.replace(/"/g, '""') + '"';
      }}
      return str;
    }}

    function exportCsv() {{
      const s = readState();
      const rows = [
        ["bizName", "ownerContact", "channels", "skuCount", "totalVnd", "depositVnd", "memo"].map(escapeCsvCell).join(","),
        [s.bizName, s.ownerContact, s.channels, s.skuCount, s.totalVnd, s.depositVnd, s.memo].map(escapeCsvCell).join(",")
      ];
      downloadText("setup-24h-intake.csv", "\\uFEFF" + rows.join("\\r\\n"), "text/csv;charset=utf-8;");
    }}

    function copyBrief() {{
      const text = document.getElementById("briefOutput").textContent;
      if (navigator.clipboard && navigator.clipboard.writeText) {{
        navigator.clipboard.writeText(text).catch(function () {{}});
      }}
      document.getElementById("statusMsg").textContent =
        lang === "en" ? "Copied Markdown brief." : "Đã sao chép phiếu yêu cầu dạng Markdown.";
    }}

    function toggleLang() {{
      lang = lang === "vi" ? "en" : "vi";
      document.getElementById("lblTotal").textContent = lang === "en" ? "Total Package Fee" : "Tổng chi phí trọn gói";
      document.getElementById("lblDeposit").textContent = lang === "en" ? "50% Upfront Deposit" : "Đặt cọc 50% khởi tạo";
      document.getElementById("lblBalance").textContent = lang === "en" ? "50% Upon Acceptance" : "Thanh toán 50% sau nghiệm thu";
      renderBrief();
      renderHistory();
    }}

    ["bizName", "ownerContact", "tierSelect", "skuCount", "bankInfo", "channels", "notes"].forEach(function (id) {{
      document.getElementById(id).addEventListener("input", renderBrief);
      document.getElementById(id).addEventListener("change", renderBrief);
    }});
    document.getElementById("saveBtn").addEventListener("click", saveCurrentBrief);
    document.getElementById("copyBtn").addEventListener("click", copyBrief);
    document.getElementById("exportJsonBtn").addEventListener("click", exportJson);
    document.getElementById("exportCsvBtn").addEventListener("click", exportCsv);
    document.getElementById("printBtn").addEventListener("click", function () {{ window.print(); }});
    document.getElementById("langBtn").addEventListener("click", toggleLang);

    renderBrief();
    renderHistory();
  </script>
</body>
</html>
"""
        index_path = bundle_dir / "index.html"
        index_path.write_text(index_html, encoding="utf-8")

        checklist_path = bundle_dir / "INTAKE_CHECKLIST.md"
        checklist_path.write_text(
            f"# {brief.title} — Intake Checklist & 24h SLA\n\n"
            f"## 1. Thông tin cần chuẩn bị (5 phút)\n"
            f"- Logo thương hiệu (PNG/SVG) và tên đơn vị / hộ kinh doanh.\n"
            f"- Thông tin tài khoản ngân hàng nhúng VietQR (Ngân hàng, STK, tên hiển thị nếu muốn).\n"
            f"- Danh sách tối đa {sku_limit} SKU hoặc hạng mục báo giá (CSV/Excel/Google Sheets).\n"
            f"- Địa chỉ Gmail để chuyển giao quyền sở hữu Google Drive / Apps Script.\n\n"
            f"## 2. Điều khoản thanh toán & bàn giao 24h\n"
            f"- Tổng phí trọn gói: **{base_price:,} VNĐ** (đặt cọc 50%: **{deposit:,} VNĐ**, nội dung CK: `{resolved_memo}`).\n"
            f"- Trong vòng 24 giờ sau khi nhận thông tin & cọc 50%, đội ngũ bàn giao bản chạy thật trên Drive/trình duyệt.\n"
            f"- Khách hàng kiểm thử xuất PDF A4, quét thử VietQR và nghiệm thu trước khi thanh toán 50% còn lại.\n",
            encoding="utf-8",
        )

        guide_path = bundle_dir / "USER_GUIDE.md"
        guide_path.write_text(
            f"# {brief.title} — Hướng dẫn sử dụng / User Guide\n\n"
            f"## 1. Cách sử dụng bộ Intake Kit (Tiếng Việt)\n"
            f"1. Mở `index.html` trên Chrome, Edge hoặc Safari (chạy 100% offline).\n"
            f"2. Điền tên thương hiệu, số SKU cần nạp, thông tin VietQR và ghi chú đặc thù.\n"
            f"3. Nhấn **Lưu phiếu vào máy** (lưu localStorage), **Xuất JSON / CSV**, hoặc **In / Lưu PDF A4** gửi kèm biên lai đặt cọc 50% (`{resolved_memo}`).\n\n"
            f"## 2. Quick Start (English)\n"
            f"1. Open `index.html` directly in your browser — zero accounts required.\n"
            f"2. Complete your setup scope, verify the 50% deposit calculation, and export as Markdown, JSON, CSV, or A4 PDF.\n"
            f"3. Review `INTAKE_CHECKLIST.md` to ensure smooth 24-hour Google Drive / Gmail handover.\n",
            encoding="utf-8",
        )
        return [index_path.name, checklist_path.name, guide_path.name]

    def _generate_micro_tool_bundle(self, brief: MarketBrief, bundle_dir: Path) -> list[str]:
        """Fallback generator for uncurated digital micro-tool slugs."""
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

    def _build_vietqr_sales_page(self, brief: MarketBrief) -> str:
        """Build a clean bilingual checkout preview page with URL-encoded VietQR and zero dead UI."""
        bank_id = os.getenv("VIETQR_BANK_ID", "").strip() or self.settings.vietqr_bank_id
        account_no = os.getenv("VIETQR_ACCOUNT_NO", "").strip() or self.settings.vietqr_account_no
        # Guardrail: strictly empty/optional default — honor explicit empty env override
        # and normalize internal control whitespace identically to scripts/build_storefront.py
        account_name = normalize_vietqr_account_name(
            _resolve_env_or_setting(("VIETQR_ACCOUNT_NAME",), self.settings.vietqr_account_name)
        )
        owner_zalo = _resolve_env_or_setting(("OWNER_ZALO",), self.settings.owner_zalo)
        owner_email = sanitize_email(
            _resolve_env_or_setting(("OWNER_EMAIL",), self.settings.owner_email),
            default="",
        )
        raw_owner_contact = _resolve_env_or_setting(("OWNER_CONTACT",), self.settings.owner_contact)
        owner_contact = re.sub(r"[\r\n\t]+", " ", raw_owner_contact).strip()
        contact_info = (
            owner_contact
            or " · ".join(
                p
                for p in (
                    f"Zalo {owner_zalo}" if owner_zalo else "",
                    owner_email,
                )
                if p
            )
            or "Liên hệ trực tiếp với người bán"
        )
        payhip_url = sanitize_http_url(
            _resolve_env_or_setting(
                ("PAYHIP_STORE_URL", "PAYHIP_URL"),
                self.settings.payhip_store_url,
            )
        )
        kofi_url = sanitize_http_url(
            _resolve_env_or_setting(
                ("KOFI_PAGE_URL", "KOFI_URL", "KOFI_PRODUCT_URL"),
                self.settings.kofi_page_url,
            )
        )
        fallback_fx = (
            self.settings.vnd_per_usd
            if (self.settings.vnd_per_usd and math.isfinite(self.settings.vnd_per_usd) and self.settings.vnd_per_usd >= 1.0)
            else DEFAULT_VND_PER_USD
        )
        vnd_per_usd = fallback_fx
        raw_fx = os.getenv("AIS_VND_PER_USD", "").strip()
        if raw_fx:
            try:
                parsed_fx = float(raw_fx)
                if math.isfinite(parsed_fx) and parsed_fx >= 1.0:
                    vnd_per_usd = parsed_fx
            except ValueError:
                vnd_per_usd = fallback_fx

        title_esc = html.escape(brief.title)
        pain_esc = html.escape(brief.pain_point_vi)
        audience_esc = html.escape(brief.target_audience)
        contact_esc = html.escape(contact_info)
        memo = _resolve_brief_memo(brief)
        memo_esc = html.escape(memo)

        is_service = brief.offer_type == "productized_service" and brief.deposit_vnd > 0
        qr_amount_vnd = brief.deposit_vnd if is_service else brief.suggested_price_vnd
        price_vnd_fmt = f"{brief.suggested_price_vnd:,}".replace(",", ".")
        qr_amount_fmt = f"{qr_amount_vnd:,}".replace(",", ".")
        approx_usd = round(brief.suggested_price_vnd / vnd_per_usd, 2)

        features_vi = brief.features_vi or CANONICAL_OFFERS.get(brief.slug, {}).get("features_vi", [])
        if features_vi:
            feature_items = "".join(f"<li>{html.escape(f)}</li>" for f in features_vi)
        else:
            feature_items = (
                f"<li><strong>Định dạng:</strong> {html.escape(brief.product_format)}</li>"
                "<li><strong>Kèm hướng dẫn song ngữ Việt – Anh</strong> đầy đủ.</li>"
            )

        if bank_id and account_no:
            qs_params: dict[str, Any] = {
                "amount": qr_amount_vnd,
                "addInfo": memo,
            }
            if account_name:
                qs_params["accountName"] = account_name
            qs = urllib.parse.urlencode(qs_params, quote_via=urllib.parse.quote)
            qr_url = (
                f"https://img.vietqr.io/image/"
                f"{urllib.parse.quote(bank_id, safe='')}-{urllib.parse.quote(account_no, safe='')}"
                f"-compact2.png?{qs}"
            )
            holder_line = (
                f"<p>Chủ tài khoản: <b>{html.escape(account_name)}</b></p>"
                if account_name
                else '<p class="muted">Lưu ý: Kiểm tra đúng tên người nhận hiển thị trên ứng dụng ngân hàng khi quét VietQR.</p>'
            )
            amount_label = (
                f"Đặt cọc 50% khởi tạo: <b>{qr_amount_fmt} VNĐ</b> (trên tổng {price_vnd_fmt} VNĐ)"
                if is_service
                else f"Số tiền: <b>{qr_amount_fmt} VNĐ</b>"
            )
            vietqr_block = f"""
            <div class="qr-card">
              <img src="{html.escape(qr_url)}" alt="VietQR Payment {title_esc}" class="qr" />
              <div>
                <strong>Chuyển khoản nhanh qua VietQR (0% phí nền tảng)</strong>
                <p>Ngân hàng: <b>{html.escape(bank_id)}</b> · STK: <b>{html.escape(account_no)}</b></p>
                {holder_line}
                <p>{amount_label} · Nội dung: <code>{memo_esc}</code></p>
                <p class="muted">Sau khi chuyển khoản, gửi biên lai tới: <b>{contact_esc}</b> để nhận bàn giao ngay.</p>
              </div>
            </div>
            """
        else:
            vietqr_block = f"""
            <div class="qr-card">
              <div>
                <strong>Thanh toán chuyển khoản trực tiếp (0% phí nền tảng)</strong>
                <p>Nội dung chuyển khoản chuẩn: <code>{memo_esc}</code> · Số tiền: <b>{qr_amount_fmt} VNĐ</b>.</p>
                <p class="muted">Liên hệ trực tiếp để nhận mã VietQR mới nhất: <b>{contact_esc}</b>.</p>
              </div>
            </div>
            """

        intl_buttons: list[str] = []
        if payhip_url:
            intl_buttons.append(
                f'<a class="btn-secondary" href="{html.escape(payhip_url)}" target="_blank" rel="noopener">'
                f'Buy via Payhip (${brief.suggested_price_usd:.0f} USD · PayPal)</a>'
            )
        if kofi_url:
            intl_buttons.append(
                f'<a class="btn-secondary" href="{html.escape(kofi_url)}" target="_blank" rel="noopener">'
                f'Buy via Ko-fi (${brief.suggested_price_usd:.0f} USD · PayPal)</a>'
            )
        if not intl_buttons:
            if owner_email:
                subject = urllib.parse.quote(f"Order Request: {brief.slug} ({memo})")
                body = urllib.parse.quote(
                    f"Hi, I would like to order {brief.title} (${brief.suggested_price_usd:.0f} USD / {price_vnd_fmt} VND). "
                    f"Reference: {memo}."
                )
                intl_buttons.append(
                    f'<a class="btn-secondary" href="mailto:{html.escape(owner_email)}?subject={subject}&amp;body={body}">'
                    f'Request International Invoice (${brief.suggested_price_usd:.0f} USD via Email)</a>'
                )
            else:
                intl_buttons.append(
                    f'<span class="muted">International buyers (${brief.suggested_price_usd:.0f} USD): '
                    f'contact <b>{contact_esc}</b> with reference <code>{memo_esc}</code>.</span>'
                )

        badge_text = (
            "Setup May Đo 24h · Đặt cọc 50% · Nghiệm thu trước khi thanh toán đủ"
            if is_service
            else "Mua 1 lần · Dùng trọn đời · Chạy 100% Offline"
        )

        return f"""<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{title_esc}</title>
  <style>
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: #f8fafc; color: #0f172a; line-height: 1.6; overflow-wrap: anywhere; }}
    .hero {{ max-width: min(840px, 100%); margin: 32px auto; background: #fff; border: 1px solid #e2e8f0; border-radius: 16px; padding: 32px; box-shadow: 0 12px 32px rgba(15,23,42,.06); overflow-wrap: anywhere; }}
    .tag {{ display: inline-block; max-width: 100%; background: #eef2ff; color: #3730a3; padding: 4px 12px; border-radius: 999px; font-size: 12px; font-weight: 700; }}
    h1 {{ font-size: 28px; margin: 12px 0 8px; line-height: 1.25; }}
    .price-row {{ display: flex; gap: 14px; align-items: baseline; flex-wrap: wrap; margin: 18px 0; }}
    .price-row > * {{ min-width: 0; max-width: 100%; overflow-wrap: anywhere; }}
    .price-vnd {{ font-size: 32px; font-weight: 800; color: #4f46e5; }}
    .price-usd {{ font-size: 14px; color: #64748b; }}
    ul {{ padding-left: 20px; }}
    code {{ overflow-wrap: anywhere; word-break: break-word; }}
    .qr-card {{ margin-top: 22px; padding: 18px; border: 1px solid #cbd5e1; border-radius: 12px; background: #f8fafc; display: flex; gap: 20px; align-items: center; flex-wrap: wrap; max-width: 100%; }}
    .qr-card > div {{ min-width: 0; max-width: 100%; flex: 1 1 220px; overflow-wrap: anywhere; }}
    img.qr {{ width: 220px; max-width: 100%; height: auto; aspect-ratio: 540 / 640; object-fit: contain; border-radius: 10px; border: 1px solid #e2e8f0; background: #fff; }}
    .intl-row {{ margin-top: 16px; display: flex; gap: 10px; flex-wrap: wrap; align-items: center; max-width: 100%; }}
    .intl-row > * {{ min-width: 0; max-width: 100%; overflow-wrap: anywhere; }}
    .btn-secondary {{ display: inline-block; max-width: 100%; padding: 10px 18px; border-radius: 8px; background: #0f172a; color: #fff; text-decoration: none; font-weight: 600; overflow-wrap: anywhere; }}
    .muted {{ color: #64748b; font-size: 13px; }}
    @media (max-width: 640px) {{ .hero {{ margin: 12px; padding: 20px; max-width: calc(100% - 24px); }} img.qr {{ width: 100%; max-width: 240px; }} }}
  </style>
</head>
<body>
  <main class="hero">
    <span class="tag">{badge_text}</span>
    <h1>{title_esc}</h1>
    <p>{pain_esc}</p>
    <div class="price-row">
      <span class="price-vnd">{price_vnd_fmt} VNĐ</span>
      <span class="price-usd">(~${approx_usd:.2f} USD @ {int(vnd_per_usd):,} VND/USD · Global standalone: ${brief.suggested_price_usd:.0f} USD)</span>
    </div>
    <ul>
      <li><strong>Dành cho:</strong> {audience_esc}</li>
      {feature_items}
    </ul>
    {vietqr_block}
    <div class="intl-row">{''.join(intl_buttons)}</div>
  </main>
</body>
</html>
"""


class ListingCopyAgent:
    """Agent 3: Writes honest, product-accurate bilingual storefront copy."""

    name = "ListingCopyAgent"

    def __init__(self, llm: LLMClient, settings: Settings | None = None) -> None:
        self.llm = llm
        self.settings = settings

    def run(self, brief: MarketBrief, artifact: ProductArtifact) -> ListingPackage:
        vnd_per_usd = (
            self.settings.vnd_per_usd
            if (self.settings and math.isfinite(self.settings.vnd_per_usd) and self.settings.vnd_per_usd >= 1.0)
            else DEFAULT_VND_PER_USD
        )
        price_vnd_fmt = f"{brief.suggested_price_vnd:,}".replace(",", ".")
        approx_usd = round(brief.suggested_price_vnd / vnd_per_usd, 2)
        memo = _resolve_brief_memo(brief)

        catalog_meta = CANONICAL_OFFERS.get(brief.slug, {})
        features_vi = brief.features_vi or list(catalog_meta.get("features_vi") or [])
        features_en = brief.features_en or list(catalog_meta.get("features_en") or [])

        bullets_en = " ".join(features_en[:3]) if features_en else brief.product_format
        bullets_vi = " ".join(features_vi[:3]) if features_vi else brief.product_format

        if brief.offer_type == "productized_service":
            dep_fmt = f"{(brief.deposit_vnd or brief.suggested_price_vnd // 2):,}".replace(",", ".")
            default_en = (
                f"**{brief.title}** is a 24-hour custom branded setup service built for {brief.target_audience}. "
                f"Deliverables: {bullets_en}. Pay a 50% deposit ({dep_fmt} VND / ${brief.suggested_price_usd / 2:.2f} USD) "
                f"and verify a live working setup on your own Drive before final payment."
            )
            default_vi = (
                f"**{brief.title}** giúp {brief.target_audience} có hệ thống cấu hình sẵn thương hiệu riêng trong 24 giờ. "
                f"Bao gồm: {bullets_vi}. Tổng phí {price_vnd_fmt} VNĐ (~${approx_usd:.2f} USD), đặt cọc trước 50% ({dep_fmt} VNĐ, "
                f"nội dung CK `{memo}`) và nghiệm thu bản chạy thật trước khi thanh toán phần còn lại."
            )
            faq = (
                "## FAQ\n\n"
                f"- **Thanh toán như thế nào?** Đặt cọc 50% ({dep_fmt} VNĐ, mã `{memo}`) để khởi tạo; thanh toán 50% còn lại sau khi nghiệm thu bản chạy thật.\n"
                "- **Thời gian bàn giao bao lâu?** Trong vòng 24 giờ kể từ khi nhận đủ thông tin thương hiệu & danh mục SKU.\n"
                "- **Dữ liệu có thuộc quyền sở hữu của tôi không?** Có, toàn bộ file được cài trực tiếp trên Google Drive / máy tính của bạn.\n"
                "- **Refund Policy:** Full deposit refund if we miss the 24-hour delivery SLA or cannot deliver the agreed scope.\n"
            )
            tagline_en = "24h custom branded setup. 50% deposit. Verified live handover."
            tagline_vi = f"Setup may đo 24h · Trọn gói {price_vnd_fmt}đ · Đặt cọc 50% ({dep_fmt}đ)"
        elif brief.offer_type == "hero_bundle":
            default_en = (
                f"**{brief.title}** bundles our complete 2026 toolkit for {brief.target_audience}. "
                f"Includes: {bullets_en}. One-time purchase ({price_vnd_fmt} VND / ~${approx_usd:.2f} USD via VietQR, "
                f"or ${brief.suggested_price_usd:.0f} USD global)."
            )
            default_vi = (
                f"**{brief.title}** là bộ giải pháp trọn gói dành cho {brief.target_audience}. "
                f"Bao gồm: {bullets_vi}. Giá trọn bộ chỉ {price_vnd_fmt} VNĐ (~${approx_usd:.2f} USD, mã CK `{memo}`), "
                f"mua 1 lần dùng trọn đời, không phí thuê bao hàng tháng."
            )
            faq = (
                "## FAQ\n\n"
                "- **Combo gồm những file nào?** Gồm 3 ứng dụng HTML5 chạy offline + 2 file Excel `.xlsx` công thức sống + mã nguồn Google Apps Script + hướng dẫn song ngữ.\n"
                "- **Có phí gia hạn hàng tháng không?** Không, mua 1 lần dùng vĩnh viễn.\n"
                "- **File thuế HKD 2026 có thay thế tư vấn thuế không?** Công cụ mang tính tham khảo; luôn đối chiếu lại với `thuedientu.gdt.gov.vn` / eTax Mobile hoặc kế toán thuế.\n"
                "- **Refund Policy:** Full refund within 7 days if any included file does not work as described.\n"
            )
            tagline_en = "Complete 2026 apps + Excel workbooks + Apps Script pack. One-time purchase."
            tagline_vi = f"Trọn bộ 3 App Pro + Excel S1a/S2a-HKD + Apps Script · Chỉ {price_vnd_fmt}đ"
        else:
            default_en = (
                f"Stop paying monthly subscriptions for simple business tools. **{brief.title}** is built for "
                f"{brief.target_audience}. Key capabilities: {bullets_en}. One-time purchase (${brief.suggested_price_usd:.0f} USD global "
                f"or {price_vnd_fmt} VND / ~${approx_usd:.2f} USD via VietQR)."
            )
            default_vi = (
                f"Không còn tốn phí thuê bao hàng tháng. **{brief.title}** dành cho {brief.target_audience}. "
                f"Tính năng nổi bật: {bullets_vi}. Giá chỉ {price_vnd_fmt} VNĐ (~${approx_usd:.2f} USD, mã CK `{memo}`) "
                f"mua 1 lần dùng trọn đời, chạy 100% offline trên trình duyệt."
            )
            faq = (
                "## FAQ\n\n"
                "- **Có cần trả phí hàng tháng không?** Không, mua 1 lần dùng vĩnh viễn.\n"
                "- **Dữ liệu của tôi có bị gửi lên server không?** Không, toàn bộ dữ liệu lưu cục bộ trên trình duyệt của bạn.\n"
                "- **Dùng được trên Windows, macOS và điện thoại không?** Có, chỉ cần trình duyệt hiện đại (Chrome, Edge, Safari).\n"
                "- **Refund Policy:** Full refund within 7 days if the file does not work as described.\n"
            )
            tagline_en = "One-time purchase. 100% offline privacy. Instant download."
            tagline_vi = f"Mua 1 lần {price_vnd_fmt}đ · Dùng trọn đời · Chạy 100% Offline"

        en_resp = self.llm.generate(
            system_prompt=(
                "Write concise, honest, zero-hype product copy (3-4 sentences, English). "
                "Mention ONLY the exact features provided in the prompt."
            ),
            user_prompt=(
                f"Title: {brief.title}\nOffer Type: {brief.offer_type}\n"
                f"Pain: {brief.pain_point}\nFeatures: {bullets_en}\n"
                f"Price: ${brief.suggested_price_usd:.0f} USD (VN: {price_vnd_fmt} VND)"
            ),
            fallback_text=default_en,
        )
        vi_resp = self.llm.generate(
            system_prompt=(
                "Viết mô tả sản phẩm/dịch vụ trung thực, rõ ràng, không phóng đại (3-4 câu, tiếng Việt). "
                "Chỉ nêu đúng các tính năng có trong thông tin được cung cấp."
            ),
            user_prompt=(
                f"Sản phẩm: {brief.title}\nLoại: {brief.offer_type}\n"
                f"Vấn đề: {brief.pain_point_vi}\nTính năng: {bullets_vi}\n"
                f"Giá: {price_vnd_fmt} VNĐ (~${approx_usd:.2f} USD)\nMã VietQR: {memo}"
            ),
            fallback_text=default_vi,
        )

        listing_path = Path(artifact.bundle_dir) / "LISTING_COPY.md"
        listing_path.write_text(
            f"# Storefront Listing Copy — {brief.title}\n\n"
            f"## Pricing\n"
            f"- Vietnam Direct (VietQR `{memo}`): **{price_vnd_fmt} VNĐ** (~${approx_usd:.2f} USD @ {int(vnd_per_usd):,}/USD)\n"
            f"- Global (Payhip / Ko-fi via PayPal): **${brief.suggested_price_usd:.0f} USD**\n\n"
            f"## Tiếng Việt\n{vi_resp.text.strip()}\n\n"
            f"## English\n{en_resp.text.strip()}\n\n"
            f"{faq}",
            encoding="utf-8",
        )

        return ListingPackage(
            slug=brief.slug,
            title_en=brief.title,
            title_vi=f"{brief.title} (Bản Song Ngữ)",
            tagline_en=tagline_en,
            tagline_vi=tagline_vi,
            description_en=en_resp.text.strip(),
            description_vi=vi_resp.text.strip(),
            price_usd=brief.suggested_price_usd,
            price_vnd=brief.suggested_price_vnd,
            faq_markdown=faq,
            listing_file=str(listing_path),
        )


_HTML_VOID_TAGS = frozenset(
    {
        "area",
        "base",
        "br",
        "col",
        "embed",
        "hr",
        "img",
        "input",
        "link",
        "meta",
        "param",
        "source",
        "track",
        "wbr",
    }
)


class _HTMLTagValidator(HTMLParser):
    """Strict HTML tag balance checker supporting HTML5 void tags and SVG self-closing tags."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[str] = []
        self.errors: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        low = tag.lower()
        if low in _HTML_VOID_TAGS:
            return
        self.stack.append(low)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        return  # Self-closing HTML5/SVG elements (<path .../>, <input .../>)

    def handle_endtag(self, tag: str) -> None:
        low = tag.lower()
        if low in _HTML_VOID_TAGS:
            return
        if not self.stack:
            self.errors.append(f"Unexpected closing tag </{low}>")
            return
        if self.stack[-1] == low:
            self.stack.pop()
            return
        if low in self.stack:
            while self.stack and self.stack[-1] != low:
                unclosed = self.stack.pop()
                self.errors.append(f"Unclosed tag <{unclosed}> before </{low}>")
            if self.stack and self.stack[-1] == low:
                self.stack.pop()
        else:
            self.errors.append(f"Mismatched closing tag </{low}> (expected </{self.stack[-1]}>)")

    def finish(self) -> list[str]:
        self.close()
        for unclosed in reversed(self.stack):
            self.errors.append(f"Unclosed tag <{unclosed}> at EOF")
        return self.errors


def _validate_html_tags(html_text: str) -> list[str]:
    parser = _HTMLTagValidator()
    parser.feed(html_text)
    return parser.finish()


def _check_js_balance_pure_python(js_code: str) -> tuple[bool, str]:
    """Pure-Python lexical balance validator for JS braces/brackets/parens & string literals."""
    stack: list[str] = []
    pairs = {")": "(", "]": "[", "}": "{"}
    i = 0
    n = len(js_code)
    prev_sig = ""  # Last significant non-whitespace char to distinguish regex vs division
    regex_after = set("([{:;,=!?&|+-*%^~<>")

    while i < n:
        ch = js_code[i]
        nxt = js_code[i + 1] if i + 1 < n else ""

        # Line comment
        if ch == "/" and nxt == "/":
            i += 2
            while i < n and js_code[i] != "\n":
                i += 1
            continue

        # Block comment
        if ch == "/" and nxt == "*":
            end = js_code.find("*/", i + 2)
            if end == -1:
                return False, "Unterminated JS block comment"
            i = end + 2
            continue

        # Regex literal heuristic (when '/' follows operator/delimiter or start)
        if ch == "/" and (not prev_sig or prev_sig in regex_after):
            j = i + 1
            in_class = False
            closed = False
            while j < n and js_code[j] != "\n":
                rc = js_code[j]
                if rc == "\\":
                    j += 2
                    continue
                if rc == "[":
                    in_class = True
                elif rc == "]":
                    in_class = False
                elif rc == "/" and not in_class:
                    closed = True
                    j += 1
                    while j < n and js_code[j].isalpha():
                        j += 1
                    break
                j += 1
            if closed:
                i = j
                prev_sig = "R"
                continue

        # Single / double quoted strings
        if ch in ("'", '"'):
            quote = ch
            i += 1
            closed = False
            while i < n:
                sc = js_code[i]
                if sc == "\\":
                    i += 2
                    continue
                if sc == "\n":
                    break
                if sc == quote:
                    closed = True
                    i += 1
                    break
                i += 1
            if not closed:
                return False, f"Unterminated JS string literal ({quote})"
            prev_sig = "S"
            continue

        # Template literals with nested ${ ... } expressions
        if ch == "`":
            i += 1
            closed = False
            expr_depth = 0
            while i < n:
                tc = js_code[i]
                if tc == "\\":
                    i += 2
                    continue
                if expr_depth == 0:
                    if tc == "`":
                        closed = True
                        i += 1
                        break
                    if tc == "$" and i + 1 < n and js_code[i + 1] == "{":
                        expr_depth = 1
                        i += 2
                        continue
                else:
                    if tc in ("'", '"'):
                        q = tc
                        i += 1
                        while i < n:
                            if js_code[i] == "\\":
                                i += 2
                                continue
                            if js_code[i] == q:
                                i += 1
                                break
                            i += 1
                        continue
                    if tc == "{":
                        expr_depth += 1
                    elif tc == "}":
                        expr_depth -= 1
                i += 1
            if not closed:
                return False, "Unterminated JS template literal"
            prev_sig = "S"
            continue

        if ch in "([{":
            stack.append(ch)
            prev_sig = ch
        elif ch in ")]}":
            if not stack or stack[-1] != pairs[ch]:
                return False, f"Mismatched JS delimiter '{ch}'"
            stack.pop()
            prev_sig = ch
        elif not ch.isspace():
            prev_sig = ch
        i += 1

    if stack:
        return False, f"Unclosed JS delimiter(s): {''.join(stack)}"
    return True, "ok"


def _validate_js_syntax(js_code: str) -> tuple[bool, str]:
    """Validate JS syntax via `node --check` when available and pure-Python balance check."""
    if not js_code.strip():
        return False, "Empty JavaScript block"

    node_bin = shutil.which("node")
    if node_bin:
        tmp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", suffix=".js", encoding="utf-8", delete=False
            ) as tf:
                tf.write(js_code)
                tmp_path = Path(tf.name)
            proc = subprocess.run(
                [node_bin, "--check", str(tmp_path)],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            if proc.returncode != 0:
                err = (proc.stderr or proc.stdout or "node --check failed").strip()
                return False, err[:240]
            return True, "node --check passed"
        except (OSError, subprocess.TimeoutExpired):
            pass
        finally:
            if tmp_path and tmp_path.exists():
                try:
                    tmp_path.unlink()
                except OSError:
                    pass

    return _check_js_balance_pure_python(js_code)


class QualityAuditAgent:
    """Agent 4: Runs deep deterministic structural, code, math, manifest, and policy-safety audits."""

    name = "QualityAuditAgent"

    BANNED_HYPE_PHRASES = (
        "guaranteed millionaire",
        "get rich overnight",
        "100% passive riches",
        "cam kết giàu nhanh",
        "kiếm tiền thụ động 100%",
        "làm giàu không khó",
        "cam kết lãi 100%",
        "guaranteed income",
        "zero effort riches",
    )

    PLACEHOLDER_MARKERS = (
        "todo:",
        "fixme",
        "lorem ipsum",
        "[insert ",
    )

    _FLAWED_RETURN_MATH_RE = re.compile(
        r"(?:"
        r"\(\s*(?:[a-zA-Z0-9_.]*pack[a-zA-Z0-9_]*\s*\+\s*[a-zA-Z0-9_.]*ads[a-zA-Z0-9_]*|"
        r"[a-zA-Z0-9_.]*ads[a-zA-Z0-9_]*\s*\+\s*[a-zA-Z0-9_.]*pack[a-zA-Z0-9_]*)\s*\)"
        r"\s*\*\s*\(*\s*(?:\+?\s*document\.getelementbyid\([^)]+\)\.value(?:\s*\|\|\s*0)?|"
        r"[a-zA-Z0-9_.]*ret[a-zA-Z0-9_]*|\br\b)\s*(?:/\s*100\b)?\)*"
        r"|"
        r"(?:\(*\s*[a-zA-Z0-9_.]*ret[a-zA-Z0-9_]*(?:\s*/\s*100\b)?\s*\)*|\br\b)\s*\*\s*"
        r"\(\s*(?:[a-zA-Z0-9_.]*pack[a-zA-Z0-9_]*\s*\+\s*[a-zA-Z0-9_.]*ads[a-zA-Z0-9_]*|"
        r"[a-zA-Z0-9_.]*ads[a-zA-Z0-9_]*\s*\+\s*[a-zA-Z0-9_.]*pack[a-zA-Z0-9_]*)\s*\)"
        r")",
        re.IGNORECASE,
    )

    _JS_COMMENT_OR_STRING_RE = re.compile(
        r"""
        '(?:\\.|[^'\\\n])*'
        | "(?:\\.|[^"\\\n])*"
        | `(?:\\.|[^`\\])*`
        | //[^\n]*
        | /\*[\s\S]*?\*/
        """,
        re.VERBOSE,
    )

    _TEXT_SUFFIXES = frozenset({".html", ".md", ".txt", ".js", ".css", ".gs"})

    @classmethod
    def _strip_js_comments(cls, js_code: str) -> str:
        def _repl(match: re.Match[str]) -> str:
            tok = match.group(0)
            if tok.startswith("//") or tok.startswith("/*"):
                return "\n" * tok.count("\n")
            return tok

        return cls._JS_COMMENT_OR_STRING_RE.sub(_repl, js_code)

    @staticmethod
    def _is_safe_rel_path(rel: str, root_dir: Path) -> bool:
        if (
            not rel
            or "\x00" in rel
            or rel.startswith("/")
            or rel.endswith("/")
            or "\\" in rel
            or "//" in rel
        ):
            return False
        parts = rel.split("/")
        if any(p in {"", ".", ".."} for p in parts):
            return False
        try:
            resolved_root = root_dir.resolve()
            resolved_target = (root_dir / rel).resolve()
            return resolved_target.is_relative_to(resolved_root) and resolved_target != resolved_root
        except (OSError, ValueError):
            return False

    @staticmethod
    def _validate_zip_member_name(info: zipfile.ZipInfo) -> str:
        """Return an error reason if a ZipInfo has a symlink, raw NUL/backslash, truncation, or unsafe 0x7075 extra."""
        name = info.filename
        orig_name = getattr(info, "orig_filename", name)
        if stat.S_ISLNK(info.external_attr >> 16):
            return f"symlink ZIP member not allowed: {name!r}"
        if not name or not isinstance(orig_name, str) or not orig_name:
            return f"empty ZIP member name: {name!r}"
        if (
            "\x00" in name
            or "\x00" in orig_name
            or "\\" in name
            or "\\" in orig_name
            or orig_name != name
        ):
            return f"unsafe raw/truncated ZIP member name: {orig_name!r} (parsed as {name!r})"
        extra = getattr(info, "extra", b"") or b""
        pos = 0
        while pos + 4 <= len(extra):
            tp, ln = struct.unpack_from("<HH", extra, pos)
            end = pos + 4 + ln
            if end > len(extra):
                return f"corrupt ZIP extra field 0x{tp:04x} in {name!r}"
            if tp == 0x7075:
                if ln < 5:
                    return f"truncated 0x7075 extra field in {name!r}"
                data = extra[pos + 4 : end]
                if data[0] != 1:
                    return f"unsupported 0x7075 extra field version {data[0]} in {name!r}"
                try:
                    up_name = data[5:].decode("utf-8")
                except UnicodeDecodeError:
                    return f"invalid UTF-8 in 0x7075 extra field for {name!r}"
                if "\x00" in up_name or "\\" in up_name or up_name != name:
                    return f"unsafe 0x7075 Unicode path extra field: {up_name!r} != {name!r}"
            pos = end
        return ""

    @staticmethod
    def _check_html_substance(hpath: Path) -> tuple[bool, str]:
        htext = hpath.read_text(encoding="utf-8", errors="replace")
        h_scripts = re.findall(
            r"<script\b[^>]*>(.*?)</script>", htext, flags=re.IGNORECASE | re.DOTALL
        )
        h_js = "\n".join(h_scripts)
        total_lines = len(htext.splitlines())
        byte_size = len(htext.encode("utf-8"))
        js_lines = len([ln for ln in h_js.splitlines() if ln.strip()])
        js_fns = len(
            re.findall(
                r"\bfunction\s+[A-Za-z_$][\w$]*\s*\(|\bfunction\s*\(|=>\s*\{",
                h_js,
            )
        )
        listeners = len(
            re.findall(r"addEventListener\s*\(|\bon(?:click|input|change|submit)\s*=", htext)
        )
        controls = len(re.findall(r"<(?:input|select|textarea)\b", htext, flags=re.IGNORECASE))
        buttons = len(re.findall(r"<button\b", htext, flags=re.IGNORECASE))
        ok = (
            total_lines >= 150
            and byte_size >= 6000
            and js_lines >= 40
            and js_fns >= 3
            and listeners >= 3
            and controls >= 5
            and buttons >= 2
        )
        detail = (
            f"lines={total_lines}, bytes={byte_size}, js_lines={js_lines}, "
            f"fns={js_fns}, listeners={listeners}, controls={controls}, buttons={buttons}"
        )
        return ok, detail

    def run(
        self,
        artifact: ProductArtifact,
        listing: ListingPackage,
        brief: MarketBrief | None = None,
    ) -> QualityReport:
        checks: list[dict[str, Any]] = []
        warnings: list[str] = []
        recommendations: list[str] = []

        bundle_dir = Path(artifact.bundle_dir)
        zip_path = Path(artifact.zip_path)
        guide_md = bundle_dir / "USER_GUIDE.md"
        listing_md = Path(listing.listing_file)
        manifest_path = bundle_dir / "manifest.json"
        sales_page_path = bundle_dir / "sales_page_vietqr.html"

        # Collect deliverable HTML files (excluding public sales_page_vietqr.html)
        deliverable_html_files = sorted(
            p
            for p in bundle_dir.rglob("*.html")
            if p.is_file() and p.name != "sales_page_vietqr.html"
        )
        primary_html_path = (
            bundle_dir / "index.html"
            if (bundle_dir / "index.html").exists()
            else (deliverable_html_files[0] if deliverable_html_files else None)
        )
        primary_html_text = (
            primary_html_path.read_text(encoding="utf-8", errors="replace")
            if primary_html_path and primary_html_path.exists()
            else ""
        )

        # 1. release_zip_integrity (CRITICAL)
        zip_ok = False
        zip_detail = "missing"
        zip_member_rels: set[str] = set()
        if zip_path.exists():
            try:
                zip_size = zip_path.stat().st_size
                if zip_size < 1500:
                    zip_detail = f"ZIP too small ({zip_size}B)"
                elif not zipfile.is_zipfile(zip_path):
                    zip_detail = "not a valid ZIP archive"
                else:
                    with zipfile.ZipFile(zip_path, "r") as zf:
                        infos = zf.infolist()
                        names = [info.filename for info in infos]
                        prefix = f"{artifact.slug}/"
                        has_sales_page = any(
                            n.replace("\\", "/").endswith("sales_page_vietqr.html") for n in names
                        )
                        has_duplicates = len(names) != len(set(names))
                        unsafe_member = ""
                        for info in infos:
                            meta_err = self._validate_zip_member_name(info)
                            if meta_err:
                                unsafe_member = meta_err
                                break
                            name = info.filename
                            if name.startswith("/") or "//" in name or not name.startswith(prefix):
                                unsafe_member = f"unsafe or unprefixed ZIP member: {name!r}"
                                break
                            rel_part = name[len(prefix) :]
                            if any(part in {".", ".."} for part in rel_part.split("/") if part):
                                unsafe_member = f"path traversal in ZIP member: {name!r}"
                                break
                        if has_duplicates:
                            dupes = sorted({n for n in names if names.count(n) > 1})
                            zip_detail = f"duplicate ZIP member(s): {dupes[:5]}"
                        elif unsafe_member:
                            zip_detail = unsafe_member
                        elif has_sales_page:
                            zip_detail = "buyer ZIP must not contain sales_page_vietqr.html"
                        else:
                            bad = zf.testzip()
                            if bad is not None:
                                zip_detail = f"corrupt member: {bad}"
                            else:
                                for name in names:
                                    if name.endswith("/"):
                                        continue
                                    rel = name[len(prefix) :]
                                    if not rel:
                                        continue
                                    zip_member_rels.add(rel)
                                zip_ok = len(zip_member_rels) > 0
                                zip_detail = (
                                    f"{len(zip_member_rels)} files, {zip_size} bytes"
                                    if zip_ok
                                    else "ZIP contains no deliverable files"
                                )
            except _ZIP_ARCHIVE_EXCEPTIONS as exc:
                zip_detail = f"BadZipFile: {type(exc).__name__}: {exc}"
        checks.append(
            {
                "name": "release_zip_integrity",
                "ok": zip_ok,
                "critical": True,
                "detail": zip_detail,
            }
        )

        # 2. manifest_integrity (CRITICAL) — verifies BOTH disk AND ZIP-internal manifest + member bytes
        manifest_ok = False
        manifest_detail = "manifest.json missing" if zip_ok else "skipped: release_zip_integrity failed"
        if zip_ok and manifest_path.exists() and "manifest.json" in zip_member_rels:
            try:
                prefix = f"{artifact.slug}/"
                manifest_arcname = f"{prefix}manifest.json"
                disk_manifest_bytes = manifest_path.read_bytes()
                with zipfile.ZipFile(zip_path, "r") as zf:
                    zip_infos = zf.infolist()
                    zip_names_list = [zi.filename for zi in zip_infos]
                    zip_name_set = set(zip_names_list)
                    unsafe_zip_member = next(
                        (err for zi in zip_infos if (err := self._validate_zip_member_name(zi))),
                        "",
                    )
                    if unsafe_zip_member:
                        manifest_detail = unsafe_zip_member
                    elif len(zip_names_list) != len(zip_name_set):
                        manifest_detail = "ZIP contains duplicate member names"
                    elif manifest_arcname not in zip_name_set:
                        manifest_detail = f"ZIP missing {manifest_arcname}"
                    else:
                        zip_manifest_bytes = zf.read(manifest_arcname)
                        if zip_manifest_bytes != disk_manifest_bytes:
                            manifest_detail = "ZIP-internal manifest.json does not match disk manifest.json"
                        else:
                            mdata = json.loads(zip_manifest_bytes.decode("utf-8"))
                            files_list = mdata.get("files") if isinstance(mdata, dict) else None
                            req_keys_ok = (
                                isinstance(mdata, dict)
                                and mdata.get("slug") == artifact.slug
                                and bool(str(mdata.get("version") or "").strip())
                                and bool(str(mdata.get("built_at") or "").strip())
                                and isinstance(files_list, list)
                                and len(files_list) > 0
                            )
                            if not req_keys_ok:
                                manifest_detail = "missing required manifest keys (slug/version/built_at/files)"
                            else:
                                manifest_paths: set[str] = set()
                                bad_entry = ""
                                for entry in files_list:
                                    if not isinstance(entry, dict):
                                        bad_entry = "manifest file entry must be object with path/sha256/size_bytes"
                                        break
                                    rel = str(entry.get("path") or "")
                                    digest = str(entry.get("sha256") or "")
                                    sz = entry.get("size_bytes")
                                    if not rel or rel == "sales_page_vietqr.html":
                                        bad_entry = f"forbidden or empty manifest path: {rel!r}"
                                        break
                                    if not self._is_safe_rel_path(rel, bundle_dir):
                                        bad_entry = f"unsafe manifest path traversal: {rel!r}"
                                        break
                                    if rel in manifest_paths:
                                        bad_entry = f"duplicate manifest path: {rel}"
                                        break
                                    if not re.fullmatch(r"[0-9a-f]{64}", digest):
                                        bad_entry = f"invalid sha256 for {rel}"
                                        break
                                    if not isinstance(sz, int) or isinstance(sz, bool) or sz <= 0:
                                        bad_entry = f"invalid size_bytes for {rel}"
                                        break
                                    disk_file = bundle_dir / rel
                                    if not disk_file.exists():
                                        bad_entry = f"manifest file missing on disk: {rel}"
                                        break
                                    if disk_file.stat().st_size != sz or _sha256_file(disk_file) != digest:
                                        bad_entry = f"disk checksum/size mismatch for {rel}"
                                        break
                                    member_arcname = f"{prefix}{rel}"
                                    if member_arcname not in zip_name_set:
                                        bad_entry = f"ZIP missing manifest member: {member_arcname}"
                                        break
                                    zip_bytes = zf.read(member_arcname)
                                    if (
                                        len(zip_bytes) != sz
                                        or hashlib.sha256(zip_bytes).hexdigest() != digest
                                    ):
                                        bad_entry = f"ZIP member checksum/size mismatch for {rel}"
                                        break
                                    manifest_paths.add(rel)

                                expected_zip_files = {r for r in zip_member_rels if r != "manifest.json"}
                                if bad_entry:
                                    manifest_detail = bad_entry
                                elif manifest_paths != expected_zip_files:
                                    manifest_detail = (
                                        f"manifest paths {sorted(manifest_paths)} != ZIP files {sorted(expected_zip_files)}"
                                    )
                                else:
                                    manifest_ok = True
                                    manifest_detail = f"{len(manifest_paths)} verified disk+ZIP SHA256 entries"
            except (
                json.JSONDecodeError,
                UnicodeDecodeError,
                *_ZIP_ARCHIVE_EXCEPTIONS,
            ) as exc:
                manifest_detail = f"manifest verification error: {type(exc).__name__}: {exc}"
        checks.append(
            {
                "name": "manifest_integrity",
                "ok": manifest_ok,
                "critical": True,
                "detail": manifest_detail,
            }
        )

        # 3. user_guide_quality (non-critical)
        guide_text = guide_md.read_text(encoding="utf-8", errors="replace") if guide_md.exists() else ""
        guide_headings = re.findall(r"^#{1,3}\s+\S", guide_text, flags=re.MULTILINE)
        guide_ok = guide_md.exists() and guide_md.stat().st_size >= 500 and len(guide_headings) >= 2
        checks.append(
            {
                "name": "user_guide_quality",
                "ok": guide_ok,
                "critical": False,
                "detail": (
                    f"{len(guide_text.encode('utf-8'))}B, {len(guide_headings)} headings"
                    if guide_md.exists()
                    else "USER_GUIDE.md missing"
                ),
            }
        )

        # 4. listing_copy_exists (CRITICAL)
        listing_ok = listing_md.exists() and listing_md.stat().st_size >= 300
        checks.append(
            {
                "name": "listing_copy_exists",
                "ok": listing_ok,
                "critical": True,
                "detail": (
                    f"{listing_md.stat().st_size}B" if listing_md.exists() else "LISTING_COPY.md missing"
                ),
            }
        )

        # 5. valid_html_structure (CRITICAL)
        html_ok = True
        html_detail = "ok"
        if deliverable_html_files:
            for hpath in deliverable_html_files:
                htext = hpath.read_text(encoding="utf-8", errors="replace")
                hlow = htext.lower()
                missing_shells = [
                    tok
                    for tok in ("<!doctype html>", "<html", "</html>", "<head", "</head>", "<body", "</body>")
                    if tok not in hlow
                ]
                if missing_shells:
                    html_ok = False
                    html_detail = f"{hpath.name} missing {missing_shells}"
                    break
                tag_errors = _validate_html_tags(htext)
                if tag_errors:
                    html_ok = False
                    html_detail = f"{hpath.name}: {tag_errors[0]}"
                    break
            if html_ok:
                html_detail = f"{len(deliverable_html_files)} deliverable HTML file(s) validated"
        else:
            # Non-HTML bundle (e.g., pure Excel/Apps Script pack)
            non_manifest_files = [
                bundle_dir / rel for rel in zip_member_rels if rel != "manifest.json" and (bundle_dir / rel).exists()
            ]
            html_ok = len(non_manifest_files) > 0 and all(f.stat().st_size > 100 for f in non_manifest_files)
            html_detail = f"{len(non_manifest_files)} non-HTML deliverable(s)"
        checks.append(
            {
                "name": "valid_html_structure",
                "ok": html_ok,
                "critical": True,
                "detail": html_detail,
            }
        )

        # Extract script & style blocks from primary HTML
        script_blocks = re.findall(
            r"<script\b[^>]*>(.*?)</script>", primary_html_text, flags=re.IGNORECASE | re.DOTALL
        )
        style_blocks = re.findall(
            r"<style\b[^>]*>(.*?)</style>", primary_html_text, flags=re.IGNORECASE | re.DOTALL
        )
        combined_js = "\n".join(script_blocks)
        combined_css = "\n".join(style_blocks)

        # 6. anti_stub_substance (CRITICAL) — validates ALL bundled .xlsx XML & ALL deliverable HTML apps
        offer_type = brief.offer_type if brief else str(
            CANONICAL_OFFERS.get(artifact.slug, {}).get("offer_type") or "digital_product"
        )
        non_manifest_bundle = [
            bundle_dir / rel
            for rel in sorted(zip_member_rels)
            if rel != "manifest.json" and (bundle_dir / rel).exists()
        ]
        xlsx_files = [f for f in non_manifest_bundle if f.suffix.lower() == ".xlsx"]
        xlsx_ok = True
        xlsx_error = ""
        for xf in xlsx_files:
            try:
                if not zipfile.is_zipfile(xf):
                    xlsx_ok = False
                    xlsx_error = f"{xf.name} is not a valid OOXML zip"
                    break
                with zipfile.ZipFile(xf, "r") as xzf:
                    xinfos = xzf.infolist()
                    x_meta_err = ""
                    for xi in xinfos:
                        err = self._validate_zip_member_name(xi)
                        if err:
                            x_meta_err = err
                            break
                        xname = xi.filename
                        if (
                            xname.startswith("/")
                            or "//" in xname
                            or any(part in {".", ".."} for part in xname.split("/") if part)
                        ):
                            x_meta_err = f"unsafe OOXML member path: {xname!r}"
                            break
                    if x_meta_err:
                        xlsx_ok = False
                        xlsx_error = f"{xf.name}: {x_meta_err}"
                        break
                    xnames_list = [xi.filename for xi in xinfos]
                    xnames = set(xnames_list)
                    if len(xnames_list) != len(xnames):
                        xlsx_ok = False
                        xlsx_error = f"{xf.name} has duplicate OOXML members"
                        break
                    if xzf.testzip() is not None:
                        xlsx_ok = False
                        xlsx_error = f"{xf.name} has corrupt OOXML member"
                        break
                    sheet_names = sorted(
                        n
                        for n in xnames
                        if n.startswith("xl/worksheets/sheet") and n.endswith(".xml")
                    )
                    if (
                        "[Content_Types].xml" not in xnames
                        or "xl/workbook.xml" not in xnames
                        or not sheet_names
                    ):
                        xlsx_ok = False
                        xlsx_error = (
                            f"{xf.name} missing [Content_Types].xml, xl/workbook.xml, or worksheet xml"
                        )
                        break
                    for xml_member in ("[Content_Types].xml", "xl/workbook.xml", *sheet_names):
                        xml_bytes = xzf.read(xml_member)
                        if not xml_bytes or not xml_bytes.strip():
                            xlsx_ok = False
                            xlsx_error = f"{xf.name} has empty {xml_member}"
                            break
                        try:
                            ET.fromstring(xml_bytes)
                        except ET.ParseError as exc:
                            xlsx_ok = False
                            xlsx_error = f"{xf.name} invalid XML in {xml_member}: {exc}"
                            break
                    if not xlsx_ok:
                        break
            except _ZIP_ARCHIVE_EXCEPTIONS as exc:
                xlsx_ok = False
                xlsx_error = f"{xf.name}: {type(exc).__name__}: {exc}"
                break

        substance_ok = False
        substance_detail = ""
        if deliverable_html_files:
            all_html_ok = True
            failed_html_detail = ""
            primary_summary = ""
            for idx, hpath in enumerate(deliverable_html_files):
                h_ok, h_detail = self._check_html_substance(hpath)
                rel_label = hpath.relative_to(bundle_dir).as_posix()
                if idx == 0 or hpath == primary_html_path:
                    primary_summary = h_detail
                if not h_ok and not failed_html_detail:
                    all_html_ok = False
                    failed_html_detail = f"{rel_label} failed substance check ({h_detail})"
            is_hero_bundle = offer_type == "hero_bundle" or artifact.slug == "combo-tong-ket-2026"
            if is_hero_bundle:
                total_uncompressed = sum(f.stat().st_size for f in non_manifest_bundle)
                substance_ok = (
                    all_html_ok
                    and len(non_manifest_bundle) >= 3
                    and total_uncompressed >= 10000
                    and xlsx_ok
                )
                substance_detail = (
                    f"html_apps={len(deliverable_html_files)}, bundle_files={len(non_manifest_bundle)}, "
                    f"bytes={total_uncompressed}, xlsx_count={len(xlsx_files)}, xlsx_ok={xlsx_ok}"
                )
            else:
                substance_ok = all_html_ok and xlsx_ok
                substance_detail = primary_summary
                if len(deliverable_html_files) > 1:
                    substance_detail += f", html_apps={len(deliverable_html_files)}"
                if xlsx_files:
                    substance_detail += f", xlsx_count={len(xlsx_files)}, xlsx_ok={xlsx_ok}"
            if failed_html_detail:
                substance_detail += f" ({failed_html_detail})"
            if xlsx_error:
                substance_detail += f" ({xlsx_error})"
        elif offer_type == "hero_bundle" or artifact.slug == "combo-tong-ket-2026":
            total_uncompressed = sum(f.stat().st_size for f in non_manifest_bundle)
            substance_ok = len(non_manifest_bundle) >= 3 and total_uncompressed >= 10000 and xlsx_ok
            substance_detail = (
                f"bundle_files={len(non_manifest_bundle)}, bytes={total_uncompressed}, xlsx_ok={xlsx_ok}"
            )
            if xlsx_error:
                substance_detail += f" ({xlsx_error})"
        elif offer_type == "productized_service":
            total_bytes = sum(f.stat().st_size for f in non_manifest_bundle)
            substance_ok = len(non_manifest_bundle) >= 2 and total_bytes >= 2500 and xlsx_ok
            substance_detail = f"service_files={len(non_manifest_bundle)}, bytes={total_bytes}"
            if xlsx_files:
                substance_detail += f", xlsx_ok={xlsx_ok}"
            if xlsx_error:
                substance_detail += f" ({xlsx_error})"
        checks.append(
            {
                "name": "anti_stub_substance",
                "ok": substance_ok,
                "critical": True,
                "detail": substance_detail,
            }
        )

        # 7. js_syntax_valid (CRITICAL)
        if deliverable_html_files:
            js_ok = True
            js_detail = "ok"
            for hpath in deliverable_html_files:
                htext = hpath.read_text(encoding="utf-8", errors="replace")
                blocks = re.findall(
                    r"<script\b[^>]*>(.*?)</script>", htext, flags=re.IGNORECASE | re.DOTALL
                )
                merged = "\n".join(blocks).strip()
                if not merged:
                    js_ok = False
                    js_detail = f"{hpath.name} missing inline JS"
                    break
                ok_js, msg_js = _validate_js_syntax(merged)
                if not ok_js:
                    js_ok = False
                    js_detail = f"{hpath.name}: {msg_js}"
                    break
                js_detail = msg_js
        else:
            js_ok = True
            js_detail = "no HTML deliverable"
        checks.append(
            {
                "name": "js_syntax_valid",
                "ok": js_ok,
                "critical": True,
                "detail": js_detail,
            }
        )

        # 8. css_responsive_and_print (non-critical)
        if primary_html_text:
            has_responsive = bool(
                re.search(r"@media\s*\([^)]*(?:max-width|min-width)", combined_css, flags=re.IGNORECASE)
            )
            has_print = bool(re.search(r"@media\s+print", combined_css, flags=re.IGNORECASE))
            css_ok = has_responsive and has_print
            css_detail = f"responsive={has_responsive}, print={has_print}"
        else:
            css_ok = True
            css_detail = "no standalone HTML"
        checks.append(
            {
                "name": "css_responsive_and_print",
                "ok": css_ok,
                "critical": False,
                "detail": css_detail,
            }
        )

        # 9. feature_vs_copy_integrity (CRITICAL)
        copy_blob = f"{listing.description_en}\n{listing.description_vi}\n{guide_text}".lower()
        code_low = primary_html_text.lower()
        js_low = combined_js.lower()
        css_low = combined_css.lower()
        feature_gaps: list[str] = []

        if primary_html_text:
            if any(k in copy_blob for k in ("pdf", "window.print", "in / lưu pdf", "print-ready")):
                if "window.print" not in js_low or "@media print" not in css_low:
                    feature_gaps.append("copy promises PDF/print but missing window.print or @media print")
            if any(k in copy_blob for k in ("localstorage", "lịch sử", "lưu cục bộ", "history")):
                if "localstorage" not in js_low:
                    feature_gaps.append("copy promises local history/persistence but missing localStorage")
            if any(k in copy_blob for k in ("csv", "json", "sao lưu", "backup", "export")):
                if not any(tok in js_low for tok in ("new blob", "download", "json.stringify")):
                    feature_gaps.append("copy promises CSV/JSON export but missing Blob/download/JSON.stringify")

            if artifact.slug == "billcraft-pro":
                for req_tok in ("vietqr", "localstorage", "window.print", "json.stringify", "csv"):
                    if req_tok not in code_low:
                        feature_gaps.append(f"billcraft-pro missing {req_tok}")
            elif artifact.slug == "smallshop-profit-margin-calc":
                stripped_js = self._strip_js_comments(combined_js)
                stripped_js_low = stripped_js.lower()
                has_flawed_formula = bool(self._FLAWED_RETURN_MATH_RE.search(stripped_js))
                has_delivered_complement = bool(
                    re.search(r"\b(?:1|100)\s*-\s*[a-z_$][\w$.]*", stripped_js_low)
                )
                has_split_outcomes = "delivered" in stripped_js_low and "returned" in stripped_js_low
                has_reverse_or_damage = any(
                    tok in stripped_js_low
                    for tok in (
                        "reverseship",
                        "reverse_ship",
                        "damagedreturn",
                        "damaged_return",
                        "sunkloss",
                        "sunk_loss",
                        "reverse",
                    )
                )
                has_tax_or_hkd = any(tok in code_low for tok in ("1.5", "hkd", "s1a", "tax"))
                has_roas_or_sku = any(tok in code_low for tok in ("roas", "break", "sku"))
                if has_flawed_formula:
                    feature_gaps.append(
                        "smallshop-profit-margin-calc uses flawed naive (pack + ads) * returnRate stub formula"
                    )
                if not (
                    has_delivered_complement
                    and has_split_outcomes
                    and has_reverse_or_damage
                    and has_tax_or_hkd
                    and has_roas_or_sku
                ):
                    feature_gaps.append(
                        "smallshop-profit-margin-calc missing genuine delivered/returned weighting, reverse/damage loss, 1.5%/HKD tax, or ROAS/SKU logic"
                    )
            elif artifact.slug == "freelance-scope-shield-kit":
                has_milestone = any(tok in code_low for tok in ("milestone", "đợt", "deposit", "cọc"))
                has_clause = any(tok in code_low for tok in ("kill", "change", "revision", "phát sinh", "ip"))
                if not (has_milestone and has_clause and "localstorage" in js_low and "window.print" in js_low):
                    feature_gaps.append(
                        "freelance-scope-shield-kit missing milestones, clauses, localStorage, or print"
                    )

        feature_ok = len(feature_gaps) == 0
        checks.append(
            {
                "name": "feature_vs_copy_integrity",
                "ok": feature_ok,
                "critical": True,
                "detail": "ok" if feature_ok else "; ".join(feature_gaps),
            }
        )

        # Read all bundle text files + LISTING_COPY.md once for Checks 10 & 12
        listing_md_text = (
            listing_md.read_text(encoding="utf-8", errors="replace") if listing_md.exists() else ""
        )
        bundle_text_entries: list[tuple[str, str]] = []
        for rel in sorted(zip_member_rels):
            if rel == "manifest.json":
                continue
            fpath = bundle_dir / rel
            if not fpath.exists() or fpath.suffix.lower() not in self._TEXT_SUFFIXES:
                continue
            bundle_text_entries.append((rel, fpath.read_text(encoding="utf-8", errors="replace")))

        # 10. honest_no_hype_claims (CRITICAL) — scans ALL ListingPackage fields, LISTING_COPY.md & ALL bundle text files
        claim_parts = [
            listing.title_en,
            listing.title_vi,
            listing.tagline_en,
            listing.tagline_vi,
            listing.description_en,
            listing.description_vi,
            listing.faq_markdown,
            listing_md_text,
            guide_text,
            primary_html_text,
            *(ftext for _, ftext in bundle_text_entries),
        ]
        combined_claims = "\n".join(p for p in claim_parts if p).lower()
        found_hype = [p for p in self.BANNED_HYPE_PHRASES if p in combined_claims]
        checks.append(
            {
                "name": "honest_no_hype_claims",
                "ok": len(found_hype) == 0,
                "critical": True,
                "detail": "clean" if not found_hype else f"banned hype found: {found_hype}",
            }
        )

        # 11. sales_page_clean (non-critical)
        sales_ok = True
        sales_detail = "not generated"
        if sales_page_path.exists():
            stext = sales_page_path.read_text(encoding="utf-8", errors="replace")
            stext_low = stext.lower()
            sales_issues: list[str] = []
            for url_match in re.findall(r'https://img\.vietqr\.io/[^"\'\s<>]*[^\'"<>]*', stext):
                if " " in url_match:
                    sales_issues.append("unencoded space in VietQR URL")
                    break
            if 'href="#"' in stext or "href='#'" in stext:
                sales_issues.append("dead href='#' link")
            if any(m in stext_low for m in ("todo:", "fixme", ".env")):
                sales_issues.append("developer placeholder or .env jargon leaked to buyer page")
            sales_ok = len(sales_issues) == 0
            sales_detail = "clean" if sales_ok else "; ".join(sales_issues)
        checks.append(
            {
                "name": "sales_page_clean",
                "ok": sales_ok,
                "critical": False,
                "detail": sales_detail,
            }
        )

        # 12. no_placeholder_stubs (CRITICAL) — case-insensitive scan across ALL bundle text files, LISTING_COPY.md & listing fields
        placeholder_hits: list[str] = []
        scan_targets = list(bundle_text_entries)
        if listing_md.exists():
            scan_targets.append(("LISTING_COPY.md", listing_md_text))
        listing_mem_text = "\n".join(
            p
            for p in (
                listing.title_en,
                listing.title_vi,
                listing.tagline_en,
                listing.tagline_vi,
                listing.description_en,
                listing.description_vi,
                listing.faq_markdown,
            )
            if p
        )
        if listing_mem_text:
            scan_targets.append(("ListingPackage", listing_mem_text))
        for rel, ftext in scan_targets:
            ftext_low = ftext.lower()
            for marker in self.PLACEHOLDER_MARKERS:
                if marker in ftext_low:
                    placeholder_hits.append(f"{rel}:{marker}")
        checks.append(
            {
                "name": "no_placeholder_stubs",
                "ok": len(placeholder_hits) == 0,
                "critical": True,
                "detail": "clean" if not placeholder_hits else ", ".join(placeholder_hits),
            }
        )

        if not os.getenv("VIETQR_ACCOUNT_NO"):
            warnings.append(
                "VIETQR_ACCOUNT_NO chưa được thiết lập trong .env nên sales_page_vietqr.html hiển thị hướng dẫn chuyển khoản tổng quát."
            )
            recommendations.append(
                "Điền VIETQR_BANK_ID, VIETQR_ACCOUNT_NO và OWNER_CONTACT vào .env cục bộ rồi chạy lại để nhúng ảnh VietQR."
            )

        effective_payhip = sanitize_http_url(
            _resolve_env_or_setting(("PAYHIP_STORE_URL", "PAYHIP_URL"), "")
        )
        effective_kofi = sanitize_http_url(
            _resolve_env_or_setting(("KOFI_PAGE_URL", "KOFI_URL", "KOFI_PRODUCT_URL"), "")
        )
        if not (effective_payhip or effective_kofi):
            recommendations.append(
                "Cấu hình PAYHIP_STORE_URL hoặc KOFI_PAGE_URL (kết nối PayPal, $0 payout floor) để bật thanh toán USD quốc tế."
            )

        for chk in checks:
            if not chk["ok"]:
                warnings.append(f"QA failed [{chk['name']}]: {chk['detail']}")

        passed_count = sum(1 for c in checks if c["ok"])
        score = int(round((passed_count / max(1, len(checks))) * 100))
        critical_ok = all(c["ok"] for c in checks if c.get("critical", True))
        passed = critical_ok and score >= 85

        return QualityReport(
            passed=passed,
            score=score,
            checks=checks,
            warnings=warnings,
            recommendations=recommendations,
        )


class DistributionDraftAgent:
    """Agent 5: Prepares product-accurate, value-first, human-approved launch posts (never auto-spams)."""

    name = "DistributionDraftAgent"

    def __init__(self, llm: LLMClient, settings: Settings | None = None) -> None:
        self.llm = llm
        self.settings = settings

    def run(self, brief: MarketBrief, listing: ListingPackage) -> list[DistributionDraft]:
        price_vnd_fmt = f"{brief.suggested_price_vnd:,}".replace(",", ".")
        memo = _resolve_brief_memo(brief)
        catalog_meta = CANONICAL_OFFERS.get(brief.slug, {})
        features_vi = brief.features_vi or list(catalog_meta.get("features_vi") or [brief.product_format])
        features_en = brief.features_en or list(catalog_meta.get("features_en") or [brief.product_format])

        bullets_vi = "\n".join(f"- {item}" for item in features_vi)
        bullets_en = "\n".join(f"- {item}" for item in features_en)

        site_url = (
            sanitize_base_url(self.settings.site_base_url, DEFAULT_SITE_BASE_URL)
            if self.settings and self.settings.site_base_url
            else DEFAULT_SITE_BASE_URL
        )
        payhip_url = sanitize_http_url(self.settings.payhip_store_url) if self.settings else ""
        kofi_url = sanitize_http_url(self.settings.kofi_page_url) if self.settings else ""
        owner_email = sanitize_email(
            _resolve_env_or_setting(
                ("OWNER_EMAIL",),
                self.settings.owner_email if self.settings else "",
            ),
            default="",
        )

        if brief.offer_type == "productized_service":
            dep_vnd = brief.deposit_vnd or (brief.suggested_price_vnd // 2)
            dep_fmt = f"{dep_vnd:,}".replace(",", ".")
            vi_default = (
                f"Mình nhận hỗ trợ triển khai **{brief.title}** hoàn thiện trong 24 giờ cho {brief.target_audience}.\n\n"
                f"Vấn đề giải quyết: {brief.pain_point_vi}.\n\n"
                f"Hạng mục bàn giao:\n{bullets_vi}\n\n"
                f"Chi phí trọn gói {price_vnd_fmt}đ (đặt cọc 50% = {dep_fmt}đ, mã `{memo}`), xem bản chạy thật trên Drive/máy của bạn "
                f"trước khi nghiệm thu phần còn lại. Bình luận hoặc nhắn tin nếu bạn muốn xem bản demo mẫu!"
            )
            en_default = (
                f"Offering a 24-hour productized setup service: **{brief.title}** for {brief.target_audience}.\n\n"
                f"Problem solved: {brief.pain_point}.\n\n"
                f"What you get:\n{bullets_en}\n\n"
                f"Flat fee ${brief.suggested_price_usd:.0f} USD (50% deposit upfront, live preview on your own Google Drive before final handover)."
            )
        elif brief.offer_type == "hero_bundle":
            vi_default = (
                f"Mình vừa hoàn thiện trọn bộ **{brief.title}** giúp {brief.target_audience} chốt sổ cuối năm 2026 & chuẩn bị mùa bán Tết 2027 gọn nhẹ hơn.\n\n"
                f"Trọn bộ gồm:\n{bullets_vi}\n\n"
                f"Bạn có thể dùng thử miễn phí các công cụ tính nhanh trên trình duyệt tại {site_url} (không cần đăng nhập). "
                f"Nếu cần full bộ Pro + file Excel công thức + Apps Script thì giá trọn gói chỉ {price_vnd_fmt}đ (mua 1 lần, mã `{memo}`)."
            )
            en_default = (
                f"I packaged **{brief.title}** — a zero-subscription bundle for {brief.target_audience}.\n\n"
                f"Included in the pack:\n{bullets_en}\n\n"
                f"Try the free zero-login web tools first at {site_url}. Full bundle is a one-time ${brief.suggested_price_usd:.0f} USD purchase."
            )
        else:
            vi_default = (
                f"Mình vừa đóng gói công cụ **{brief.title}** chạy 100% offline trên trình duyệt cho {brief.target_audience} "
                f"(không cần tài khoản, không phí hàng tháng).\n\n"
                f"Giải quyết đúng nỗi đau: {brief.pain_point_vi}.\n\n"
                f"Tính năng chính:\n{bullets_vi}\n\n"
                f"Bạn có thể trải nghiệm bản miễn phí tại {site_url} hoặc nâng cấp bản Pro trọn đời chỉ {price_vnd_fmt}đ (mã CK `{memo}`)."
            )
            en_default = (
                f"I built a single-file local-first tool: **{brief.title}** for {brief.target_audience} — "
                f"zero subscriptions and zero cloud lock-in.\n\n"
                f"Highlights:\n{bullets_en}\n\n"
                f"Try the free browser preview at {site_url}, or grab the full offline Pro edition for a one-time ${brief.suggested_price_usd:.0f} USD."
            )

        vi_resp = self.llm.generate(
            system_prompt=(
                "Viết 1 bài chia sẻ ngắn, tự nhiên, mang lại giá trị thật cho cộng đồng Việt Nam trên Threads/Facebook. "
                "Không spam, không phóng đại. Chỉ mô tả đúng sản phẩm và tính năng được cung cấp."
            ),
            user_prompt=(
                f"Sản phẩm/Dịch vụ: {brief.title}\nLoại: {brief.offer_type}\n"
                f"Đối tượng: {brief.target_audience}\nVấn đề: {brief.pain_point_vi}\n"
                f"Tính năng:\n{bullets_vi}\nGiá: {price_vnd_fmt}đ\nMã VietQR: {memo}\nLink demo: {site_url}"
            ),
            fallback_text=vi_default,
        )

        en_resp = self.llm.generate(
            system_prompt=(
                "Write a concise, honest Show HN / IndieHackers / Reddit launch post. Zero hype, value-first, "
                "describing ONLY the exact product features provided."
            ),
            user_prompt=(
                f"Offer: {brief.title}\nType: {brief.offer_type}\n"
                f"Audience: {brief.target_audience}\nPain: {brief.pain_point}\n"
                f"Features:\n{bullets_en}\nPrice: ${brief.suggested_price_usd:.0f} USD\nPreview URL: {site_url}"
            ),
            fallback_text=en_default,
        )

        vi_cta = f"Dùng thử miễn phí tại {site_url} · Đặt mua nhanh qua VietQR với nội dung `{memo}`"
        if payhip_url:
            en_cta = f"Preview at {site_url} · Instant PayPal checkout: {payhip_url}"
        elif kofi_url:
            en_cta = f"Preview at {site_url} · Instant PayPal checkout: {kofi_url}"
        elif owner_email:
            en_cta = f"Preview at {site_url} · Order / invoice inquiry: {owner_email}"
        else:
            en_cta = f"Preview free browser tools & full offer details at {site_url}"

        return [
            DistributionDraft(
                channel="threads_facebook_vn",
                language="vi",
                title=f"[Duyệt trước khi đăng] {brief.slug} ({price_vnd_fmt}đ · {memo})",
                body=vi_resp.text.strip() or vi_default,
                call_to_action=vi_cta,
                requires_human_approval=True,
            ),
            DistributionDraft(
                channel="reddit_x_indiehacker",
                language="en",
                title=f"[Human Approval Required] Launch post for {brief.slug} (${brief.suggested_price_usd:.0f})",
                body=en_resp.text.strip() or en_default,
                call_to_action=en_cta,
                requires_human_approval=True,
            ),
        ]
