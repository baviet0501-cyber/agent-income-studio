# Agent Income Studio — Bộ Công Cụ Số Cục Bộ 2026 & Multi-Agent Studio (VI / EN)

**Tiếng Việt:** Bộ công cụ web cục bộ (offline-first, không cần đăng nhập) dành cho chủ shop Shopee/TikTok, Hộ kinh doanh 2026 và freelancer Việt Nam — kết hợp hệ thống đa tác tử (multi-agent) viết 100% bằng Python 3.12 thư viện chuẩn, hướng tới mục tiêu doanh thu hợp pháp **$100 USD (~2,585,000 VND @ 25,850 VND/USD)** đến hết ngày **`2026-12-05`**.

**English Overview:** Local-first, zero-login bilingual (VI/EN) browser tools for Vietnam 2026 e-commerce sellers, household businesses (HKD), and freelancers — powered by a zero-dependency Python 3.12 stdlib multi-agent research, product packaging, quality-audit, and 48-hour KPI pivot engine running autonomously on GitHub Actions with `0` secrets through **`2026-12-05`**.

> **Transparent Sprint Baseline (`2026-11-29`):** Starting verified revenue is **`$0.00` (`0 VND`)** with `0` paid orders. Goal completion (`$100.00 USD` by `2026-12-05`) is strictly gated on **verified** bank/webhook receipts (`verified_usd >= 100.0`). Zero fake testimonials, zero fabricated revenue, zero unsolicited cold spam, and zero CAPTCHA bypasses.

---

## 1. Live Storefront, Free Zero-Login Tools & 2026 SEO Guides

**Live Storefront (GitHub Pages — VI & EN):** https://baviet0501-cyber.github.io/agent-income-studio/  
*(English view: https://baviet0501-cyber.github.io/agent-income-studio/?lang=en)*

| Category | Resource (VI / EN) | Direct Live URL |
|---|---|---|
| **Storefront Hub** | Cửa hàng & Công cụ tính nhanh / Bilingual Storefront & Quick Calc | https://baviet0501-cyber.github.io/agent-income-studio/ |
| **Free Tool #1** | Tính Lãi Shopee/TikTok 2026, Thuế HKD 1 Tỷ & TNCN 5 Bậc / 2026 Margin, HKD & PIT Calc | https://baviet0501-cyber.github.io/agent-income-studio/tools/shopee-hkd-2026.html |
| **Free Tool #2** | BillCraft Lite — Tạo Hóa Đơn A4 & VietQR / Live A4 Invoice & VietQR Builder | https://baviet0501-cyber.github.io/agent-income-studio/tools/billcraft-lite.html |
| **Free Tool #3** | Dự Toán Scope, Chia Cọc & Phí Phát Sinh / Freelance Scope & Milestone Estimator | https://baviet0501-cyber.github.io/agent-income-studio/tools/scope-estimator.html |
| **2026 SEO Guide #1** | Hướng Dẫn Thuế Hộ Kinh Doanh 2026 (Ngưỡng 1 Tỷ, Sổ S1a/S2a & Hoàn 1,5%) | https://baviet0501-cyber.github.io/agent-income-studio/guides/huong-dan-thue-ho-kinh-doanh-2026-s1a-s2a.html |
| **2026 SEO Guide #2** | Hướng Dẫn Tính Phí Sàn Shopee & TikTok Shop 2026 (18%–28%+) & Tết 2027 | https://baviet0501-cyber.github.io/agent-income-studio/guides/huong-dan-tinh-phi-san-shopee-tiktok-2026.html |
| **2026 SEO Guide #3** | Hướng Dẫn Báo Giá, Hợp Đồng Freelance Song Ngữ & Hóa Đơn VietQR A4 | https://baviet0501-cyber.github.io/agent-income-studio/guides/huong-dan-bao-gia-hop-dong-freelance-vietqr.html |

---

## 2. Transparent Open-Core vs. Pro & 24h Custom Setup Offer Matrix

**Tỷ giá quy đổi / Reference FX Rate:** `25,850 VND / USD` (`AIS_VND_PER_USD=25850.0`).  
**Thanh toán VN (0% phí) / VN Payment:** **`MB Bank · STK: 0343814123`** · Zalo: [https://zalo.me/0343814123](https://zalo.me/0343814123) · Email: `baviet0502@gmail.com`.  
*(Buyers should always verify the recipient account holder name shown directly inside their banking app when scanning VietQR before confirming transfer. `VIETQR_ACCOUNT_NAME` is optional and intentionally blank by default in `.env.example`.)*

| Offer Slug | Sản phẩm / Offer (VI & EN) | Giá VNĐ | Global USD | VietQR Memo (`addInfo`) | Nội dung chính / Key Features |
|---|---|---:|---:|---|---|
| `billcraft-pro` | **BillCraft Pro v2.0** | `99,000 VND` (`99k`) | `$9` (`~$3.80` VN) | `AIS BILLCRAFT` | White-label offline A4 invoice/quote HTML app, custom logo, client address book, embedded offline EMVCo VietQR ([source](products/billcraft-pro/)) |
| `freelance-scope-shield-kit` | **Freelance Scope Shield Pro** | `99,000 VND` (`99k`) | `$9` (`~$3.80` VN) | `AIS SCOPESHIELD` | Offline bilingual VI/EN SOW generator + **2 standalone bilingual Markdown contract templates (`contract-vi.md` & `contract-en.md`, each with Appendix A Change Order / Phụ lục A)** ([source](products/freelance-scope-shield-kit/)) |
| `smallshop-profit-margin-calc` | **ShopMargin & HKD Tax Pro 2026** | `99,000 VND` (`99k`) | `$9` (`~$3.80` VN) | `AIS SHOPMARGIN` | Multi-SKU Shopee/TikTok 2026 margin & reverse-pricing offline app (18%–29% presets, returns/damage, ROAS, CSV/JSON) + HKD 1B & 5-bracket PIT ([source](products/smallshop-profit-margin-calc/)) |
| `combo-tong-ket-2026` | **Combo Tổng Kết 2026 & Tết 2027** *(Hero Bundle)* | **`249,000 VND` (`249k`)** | **`$19`** (`~$9.60` VN) | `AIS COMBO2026` | All 3 Pro HTML apps + 2 pure-Python live-formula `.xlsx` workbooks (`S1a/S2a-HKD` & `Shopee/TikTok 2026 + Tết 2027`) + Google Apps Script PDF→Drive→Gmail ([source](products/combo-tong-ket-2026/)) |
| `setup-may-do-24h` | **Gói Setup May Đo 24h (Standard)** | **`590,000 VND` (`590k`)** *(cọc 50%: `295,000 VND`)* | **`$49`** (`~$22.80` VN) | `AIS SETUP590` | Includes full `249k` Combo + 24h custom branded setup (logo, VietQR, real SKU margin sheet & Google Sheets S1a/S2a ledger) |
| `setup-automation-24h` | **Gói Setup Full Automation 24h (Pro)** | **`890,000 VND` (`890k`)** *(cọc 50%: `445,000 VND`)* | **`$79`** (`~$34.40` VN) | `AIS SETUP890` | Everything in `590k` Standard + custom GitHub Pages VietQR storefront + live Google Apps Script PDF→Drive→Gmail pipeline + 14-day support |

- **Public Open-Core vs. Private Fulfillment:** This repository is open-core (public source + free browser tools + public GitHub Release `v2.0.0` with zero paid ZIP attachments). Packaged fulfillment ZIPs (`dist/*-release.zip`, gitignored) are stored strictly in owner-only private Google Drive and shared per verified buyer email.
- **International USD Checkout:** Supports optional env-configured `PAYHIP_STORE_URL` / `KOFI_PAGE_URL` (PayPal instant payout rails for Vietnam) and falls back cleanly to a pre-filled `mailto:baviet0502@gmail.com` USD invoice request when unset (zero broken UI).

---

## 3. Multi-Agent Architecture & Repository Map

`LeadOrchestratorAgent` coordinates 5 specialized Python stdlib sub-agents backed by SQLite (`data/studio.db`, gitignored) plus dedicated Sales/Marketing, Opportunity Hunter, and Distribution playbooks:

1. **`MarketResearchAgent`** — Live signal research (with offline fallback), multi-track scoring, and deterministic 48-hour KPI pivot evaluation across hypotheses `H1` (`vn_bundle`), `H2` (`vn_service_24h`), `H3` (`global_usd`), and `H4` (`oss_bounty`).
2. **`ProductBuilderAgent`** — Builds & verifies curated local-first products with SHA256-checksummed `manifest.json` metadata.
3. **`ListingCopyAgent`** — Generates bilingual VI/EN offer & storefront copy aligned to the canonical catalog.
4. **`QualityAuditAgent`** — Deep static/structural/math/deliverable HTML/JS/CSS quality auditing (zero stub pass-through).
5. **`DistributionDraftAgent`** — Product-accurate, non-spammy distribution & Gmail Draft generation (Human-in-the-Loop; never auto-sends cold mail).

```text
agent-income-studio/
├── main.py                       # Unified v2 CLI entrypoint (zero third-party runtime deps)
├── orchestrator/                 # Multi-agent engine, SQLite ledger, LLM client, webhooks, Gmail/Drive/Bounty integrations
├── products/                     # Curated offline Pro HTML apps, bilingual .md contracts, pure-Python .xlsx & Apps Script
│   ├── billcraft-pro/
│   ├── freelance-scope-shield-kit/
│   ├── smallshop-profit-margin-calc/
│   └── combo-tong-ket-2026/
├── scripts/
│   ├── build_releases.py         # Deterministic batch ZIP + manifest.json + SHA256 packager -> dist/ (gitignored)
│   └── build_storefront.py       # Zero-dep static storefront, 3 free tools, 3 SEO guides, OG PNG & 7-URL sitemap -> docs/
├── docs/                         # Live GitHub Pages site (index.html, tools/, guides/, og-preview.png, sitemap.xml)
├── marketing/                    # Channel launch copy, Sales Playbook, Gmail Drafts, pure-Python PNG/SVG promo cards, SEO sources
├── opportunities/                # Live Nov-Dec 2026 Opportunity Radar, Bounty dossier, 2 publish-grade articles & freelance pitches
├── distribution/                 # Integrated launch kits & 48h KPI/Pivot runbook
│   ├── VN_LAUNCH_KIT.md          # Vietnam Wave 1 Day 1-Day 6 execution kit
│   ├── VLANCE_PROPOSAL_KIT.md    # Compliant vLance.vn & Fastlance.vn prototype-led bidding kit
│   ├── GLOBAL_LAUNCH_KIT.md      # Global Wave 2 USD, Tue Dec 1 HN Double-Launch & paid writing kit
│   └── KPI_AND_PIVOT_PLAYBOOK.md # Nov 29 -> Dec 5 daily runbook & exact H1-H4 48h pivot matrix
├── deploy/                       # Synced GitHub Actions workflow, systemd unit & $0 24/7 guide
└── tests/                        # 9 unit test modules + independent 4-tier opaque-box E2E suite (tests/e2e/)
```

**Key Docs & Playbooks:** [PROJECT.md](PROJECT.md) · [distribution/VN_LAUNCH_KIT.md](distribution/VN_LAUNCH_KIT.md) · [distribution/VLANCE_PROPOSAL_KIT.md](distribution/VLANCE_PROPOSAL_KIT.md) · [distribution/GLOBAL_LAUNCH_KIT.md](distribution/GLOBAL_LAUNCH_KIT.md) · [distribution/KPI_AND_PIVOT_PLAYBOOK.md](distribution/KPI_AND_PIVOT_PLAYBOOK.md) · [marketing/CHANNEL_LAUNCH_COPY.md](marketing/CHANNEL_LAUNCH_COPY.md) · [marketing/SALES_PLAYBOOK.md](marketing/SALES_PLAYBOOK.md) · [marketing/GMAIL_SALES_DRAFTS.md](marketing/GMAIL_SALES_DRAFTS.md) · [opportunities/OPPORTUNITY_RADAR.md](opportunities/OPPORTUNITY_RADAR.md) · [opportunities/BOUNTY_CANDIDATES.md](opportunities/BOUNTY_CANDIDATES.md) · [opportunities/paid-writing/PITCH_EMAILS.md](opportunities/paid-writing/PITCH_EMAILS.md) · [opportunities/freelance-pitches/VLANCE_AND_VN_GIG_PITCHES.md](opportunities/freelance-pitches/VLANCE_AND_VN_GIG_PITCHES.md) · [opportunities/freelance-pitches/GLOBAL_MICROSERVICE_PITCHES.md](opportunities/freelance-pitches/GLOBAL_MICROSERVICE_PITCHES.md) · [opportunities/freelance-pitches/DESIGN_MICROSERVICE_PORTFOLIO.html](opportunities/freelance-pitches/DESIGN_MICROSERVICE_PORTFOLIO.html) · [TEST_INFRA.md](TEST_INFRA.md) · [TEST_READY.md](TEST_READY.md)

---

## 4. Quickstart & v2 CLI Reference (Python 3.12 Stdlib Only — `$0` Cost)

```bash
# Optional: copy .env.example -> .env (leave all secrets & VIETQR_ACCOUNT_NAME blank unless needed)
cp .env.example .env

# 1. Inspect honest sprint status, verified revenue ($0.00 baseline), days left to 2026-12-05 & H1-H4 hypotheses
python3 main.py --status --json

# 2. Run 1 deterministic multi-agent cycle (works offline with 0 secrets)
python3 main.py --once

# 3. Rebuild static GitHub Pages storefront, 3 free tools, 3 SEO guides & 7-URL sitemap into docs/
python3 main.py --build-storefront --output-dir docs

# 4. Build SHA256-verified release ZIPs into gitignored dist/
python3 main.py --package-all

# 5. Evaluate 48-hour / 36-hour / 24-hour KPI pivot triggers across H1-H4
python3 main.py --evaluate-pivots --json

# 6. Dry-run Gmail MB Bank order sync (creates Drafts only; never auto-sends)
python3 main.py --sync-orders --dry-run

# 7. Dry-run private Google Drive release sync
python3 main.py --sync-drive --dry-run

# 8. Daily read-only BountyHub scan (<12h, 0-PR, <3 comments, PayPal)
python3 main.py --scan-bounties --json

# 9. Record a verified real VietQR transfer into SQLite
python3 main.py --record-sale-vnd 249000 --product combo-tong-ket-2026 --buyer "buyer@example.com" --ref "MB-FT001" --verified

# 10. Start local KPI Dashboard & payment webhooks (/webhooks/sepay, /webhooks/payhip, /webhooks/kofi)
python3 main.py --dashboard --port 8765
```

### Verification & Testing
```bash
# Run all 9 unit test suites (Python 3.12 stdlib + Node.js syntax/math checks)
PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover -s tests -p "test_[!t]*.py" -v

# Run independent 4-tier opaque-box E2E test suite (see TEST_READY.md for full details)
PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover -s tests/e2e -p "test_tier*.py" -v
```

---

## 5. Autonomous 0-Secret GitHub Actions Operation (`→ 2026-12-05`)

- [`.github/workflows/scheduled-cycle.yml`](.github/workflows/scheduled-cycle.yml) (byte-for-byte synced with `deploy/github-actions-cycle.yml`) runs twice daily (`02:00` & `14:00 UTC`), on `push`/`pull_request` to `main`, and on manual `workflow_dispatch`.
- **Works with `0` GitHub Actions Secrets:** Restores `data/studio.db` via `actions/cache@v4`, executes the unit test suite, validates storefront & release builds in a temp directory without mutating the repo, runs `main.py --once` in deterministic offline fallback mode, evaluates `H1–H4` pivots, prints JSON status, and automatically stops once `verified_usd >= $100.0` or after `2026-12-05`.
- **Optional LLM Enhancement:** To enable live LLM drafting instead of the `$0` offline deterministic engine, optionally add `GEMINI_API_KEY` (Google AI Studio Free Tier) and configure `GEMINI_MODEL` (default `gemini-3-flash-preview`, or `gemini-2.5-flash-lite`) or `OPENAI_API_KEY`. Full deployment & VPS systemd instructions live in [deploy/DEPLOY_24_7_ZERO_COST.md](deploy/DEPLOY_24_7_ZERO_COST.md) and [`.env.example`](.env.example).

---

## 6. Legal Tax Estimation Disclaimer & Transparency Notice (VI + EN)

- **Tiếng Việt:** Mọi công cụ tính thuế Hộ kinh doanh Việt Nam 2026 (ngưỡng miễn thuế 1 tỷ đồng theo NĐ 68/141/2026, sổ S1a/S2a-HKD theo TT 152/2025, hoàn thuế sàn 1,5% theo NĐ 117/2025, giảm 30% thuế TNCN theo NQ 43/2026 & NĐ 398/2026) và biểu thuế TNCN 5 bậc (Luật 109/2025/QH15) trong kho mã nguồn và trang web này **chỉ mang tính ước tính tham khảo, không thay thế tư vấn thuế hoặc pháp lý chính thức**. Người nộp thuế vui lòng kiểm tra và kê khai chính thức trên **`https://thuedientu.gdt.gov.vn`**, **`eTax Mobile`**, hoặc tham vấn chuyên gia thuế có chứng chỉ hành nghề.
- **English:** All Vietnam 2026 Household Business (HKD) tax estimators (1B VND threshold, S1a/S2a-HKD books, 1.5% platform-tax refund, 30% PIT reduction) and 5-bracket Personal Income Tax calculators provided in this repository and storefront are **reference estimation tools only, not official tax or legal advice**. Always verify official filings on **`https://thuedientu.gdt.gov.vn`**, **`eTax Mobile`**, or with a licensed tax advisor.
