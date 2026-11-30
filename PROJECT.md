# Project: Agent Income Studio ($100 Sprint: 2026-11-29 → 2026-12-05)

## Mission & Ground Truth
- **Original Request**: `/home/antigravity/baviet0501-cyber/agent-income-studio/.agents/teamwork/ORIGINAL_REQUEST.md`
- **Target**: Build and operate a deep market-research & multi-agent income generation team maximizing legitimate revenue toward **$100 USD (~2,585,000 VND at 25,850 VND/USD)** through **2026-12-05**, researching all viable directions, pivoting rapidly on failure ("sai thì được phép làm lại"), and fully leveraging connected **GitHub** (`baviet0501-cyber/agent-income-studio`), **Google Drive** (`baviet0502@gmail.com`, folder `14SU6Vtf4jQWEG_U0kiFePG7_d6h9izmR`), and **Gmail** (`baviet0502@gmail.com`).
- **Verified Baseline (2026-11-29)**: `$0` revenue, `0` repo views/stars/releases/Actions runs, `1` active payment rail (MB Bank VietQR `0343814123`, 0% fee, instant VND; zero PayPal/Payhip/Ko-fi/SePay/bounty accounts found in `baviet0502@gmail.com`; GitHub notification email is separate `baviet0501@gmail.com`).
- **Strategic Positioning (from Deep Market Survey)**:
  - **Primary VN Engine (50%)**: Open-core Value-First Interactive Hub on GitHub Pages (`/docs`) offering **free zero-login browser tools** addressing the breaking **Nov 29, 2026 Vietnam Year-End Tax & E-Commerce Catalyst** (Year 1 abolishing *thuế khoán*, Jan 31, 2027 deadline, 1 tỷ VND exempt threshold + 1.5% platform-tax refund under NĐ 68/141/2026, 30% PIT cut under NQ 43/2026 & NĐ 398/2026, S1a/S2a-HKD books under TT 152/2025, 5-bracket PIT under Luật 109/2025/QH15, Shopee/TikTok 18%–28%+ fees, Tết Đinh Mùi Feb 6, 2027) → funneling to **Single Pro Apps (99k VND)**, **Hero Combo Tổng Kết 2026 & Tết 2027 (249k VND)**, and **24h Custom Branded Setup Micro-Service (590k / 890k VND)** via VietQR (MB Bank) + Drive/Gmail fulfillment.
  - **Global USD Track (35% conditional on PayPal/Payhip/Ko-fi)**: Bilingual EN/VI storefront & open-source local-first utility ready for Payhip Free / Ko-fi (PayPal) — avoiding closed Lemon Squeezy (Nov 16, 2026), unsupported VN Stripe, and Gumroad $100 payout floor.
  - **Opportunistic Track (15% capped)**: Prototype-led bids for `vLance.vn` Google Sheets/Excel/Apps Script/VietQR gigs + strict `<12h` unclaimed PayPal BountyHub filter only (avoiding US-only HHS, pivoted Algora, tiny Opire, crypto tokens).

---

## Architecture
- **Dual-Track Multi-Agent Software & Revenue Operations System** (zero external Python runtime dependencies; Python 3.12 stdlib + static client-side HTML/CSS/JS + pure-Python OOXML `.xlsx` + Google Apps Script + GitHub Pages/Actions + Drive/Gmail CLIs):
  1. **Core Orchestration & Market Intelligence Engine (`orchestrator/`, `main.py`, `.github/`)**: SQLite-backed hypothesis/experiment/KPI/pivot ledger, live signal research + multi-track scoring, product-accurate listing & distribution draft generation, real HTML/JS/math quality auditing, verified-only `$100` revenue goal tracking through `2026-12-05`, fixed Gemini 3.8 Flash / OpenAI LLM client, wired Gmail/Drive/BountyHub CLI integrations, and local dashboard + Ko-fi/Payhip/SePay webhooks.
  2. **Production Digital Products & Flagship Bundle (`products/`, `scripts/build_releases.py`)**: 3 full-featured offline single-file HTML/CSS/JS Pro apps (`billcraft-pro`, `freelance-scope-shield-kit`, `smallshop-profit-margin-calc`), real formula-driven `.xlsx` workbooks (`S1a/S2a-HKD` & `Shopee/TikTok 2026 + Tết 2027`), Google Apps Script PDF/Drive/Gmail automation, bilingual contract templates, and deterministic SHA256 batch release packager.
  3. **Value-First Interactive Storefront & Free Tools Hub (`docs/`, `scripts/build_storefront.py`)**: Static GitHub Pages site built directly to `docs/` with 3 free interactive browser tools (`docs/tools/*`), bilingual VI/EN toggle, 3-tier pricing ladder, crisp un-squished VietQR checkout with mobile 1-tap Copy/Download/Zalo/pre-filled Gmail Order ID UX, pure-Python PNG OG share preview, full SEO/JSON-LD/sitemap/robots, and privacy-safe funnel telemetry.
  4. **Distribution & Live External Operations (`distribution/`, `README.md`, GitHub/Drive/Gmail)**: Value-first, zero-spam VN + vLance + Global launch kits, 48h KPI pivot runbook, live GitHub Pages/Release/Actions deployment, private Google Drive release uploads, and ready-to-send Gmail delivery & owner launch drafts.
  5. **Independent 4-Tier Opaque-Box E2E Test Suite (`tests/e2e/`, `TEST_INFRA.md`, `TEST_READY.md`)**: Requirement-driven end-to-end verification across CLI, math, HTML/JS apps, OOXML `.xlsx`, storefront UX/SEO, webhooks, and integrity invariants.

---

## Feature Inventory
Every Survey feature assigned a milestone (none unassigned).

| # | Feature | Description | Milestone | Source |
|---|---|---|---|---|
| F1 | `$100` Goal, `2026-12-05` Deadline & Verified-Only Revenue Gate | Update `AIS_REVENUE_GOAL_USD=100.0`, `AIS_GOAL_DEADLINE=2026-12-05`, `AIS_VND_PER_USD=25850.0`; gate completion strictly on `verified_usd >= goal_usd` | M1 | survey_1, survey_2 |
| F2 | Live Market Research, Hypothesis & 48h Pivot Engine | Replace 3-seed static rotation with structured `MarketHypothesis`, `ExperimentKpi`, `PivotDecision` SQLite tables, multi-track catalog scoring, live signal fetching (with offline fallback), and `--evaluate-pivots` | M1 | survey_1, survey_2 |
| F3 | Fixed `LLMClient` (Gemini 3.8 Flash & Error Logging) | Replace silent `pass` with structured error logging, filter out `thought: true` parts from Gemini 3.8 Flash responses, increase `maxOutputTokens` cleanly | M1 | survey_1 |
| F4 | Product-Accurate `DistributionDraftAgent` | Fix hardcoded BillCraft Pro VI/EN copy (`agents.py:576-593`) to generate accurate product/bundle/service-specific copy for every offer | M1 | survey_1 |
| F5 | Rigorous `QualityAuditAgent` | Replace shallow 6-check stub-passer with deep HTML/JS/CSS/math/deliverable/anti-stub checks | M1 | survey_1 |
| F6 | Fixed `ProductBuilderAgent` Packaging | Fix `manifest.json` file list mismatch, add SHA256 checksums + version metadata, URL-encode `account_name`, load curated `products/<slug>/` for all products | M1 | survey_1 |
| F7 | Wired Gmail & Google Drive Integrations | Wire `GoogleDriveSync` & `GmailOperations` into `main.py` (`--sync-orders`, `--sync-drive`), verify live `gmail --json` schema, harden `parse_mb_bank_credit_text` (incoming credits only, full body, dynamic memo tags) | M1 | survey_1, survey_3 |
| F8 | Upgraded Dashboard & Payment Webhooks | Fix Ko-fi `shop_items` + currency conversion, add `/webhooks/payhip` & `/webhooks/sepay` (MB Bank Open Banking), handle malformed JSON, add optional auth token | M1 | survey_1, survey_2 |
| F9 | Strict Opportunistic BountyHub Scanner | Add `--scan-bounties` CLI filtering strictly `<12h`, 0 PRs, `<3` comments, Python/JS/TS, PayPal-backed BountyHub issues (explicitly excluding US-only HHS, dead Algora, crypto tokens) | M1 | survey_2 |
| F10 | Fixed CI/CD Workflow & Repo Hygiene | Upgrade `.github/workflows/scheduled-cycle.yml` (+ synced `deploy/github-actions-cycle.yml`) to run tests, validate build, avoid stateless infinite BillCraft duplication; add `.agents/` to `.gitignore`; anonymize bank account in `tests/test_orchestrator.py` | M1 | survey_1, survey_3 |
| F11 | BillCraft Pro v2.0 (`products/billcraft-pro/`) | Fix 100% EN i18n, collision-free dynamic-year `docNo` with prefixes, `@page`/`print-color-adjust` A4 PDF CSS, persisted lang/theme, logo upload, client address book, custom VietQR memo, signature block, embedded pure-JS offline EMVCo VietQR fallback, mobile `.stats-bar`, delete/import confirmations, safe CSV export, bilingual guide | M2 | survey_1, survey_3 |
| F12 | Production Freelance Scope Shield Pro (`products/freelance-scope-shield-kit/`) | Replace 53-line stub with full offline bilingual VI/EN scope & contract generator, multi-milestone payment splits, change-request fee calculator, IP/kill-fee/revision clauses, `localStorage` project history, A4 PDF print, Markdown/JSON export, `file://` copy fallback, mobile responsive, standalone `.md` contract templates | M2 | survey_1, survey_3 |
| F13 | Production ShopMargin & HKD Tax Pro 2026 (`products/smallshop-profit-margin-calc/`) | Replace 56-line stub with 2026 Shopee/TikTok 18%–28%+ fee presets, exact return-rate/reverse-shipping/damaged-goods/1.5%-tax math, break-even ROAS & reverse pricing solver, multi-SKU `localStorage` table, CSV/JSON/PDF export, plus 2026 HKD 1-tỷ exempt/1.5%-refund + 30% PIT cut + S1a/S2a-HKD selector + 5-bracket PIT calculator (with legal disclaimer) | M2 | survey_1, survey_2, survey_3 |
| F14 | Flagship Combo Tổng Kết 2026 & Tết 2027 Pack (`products/combo-tong-ket-2026/`) | Pure-Python OOXML `.xlsx` workbooks with live formulas (`So_S1a_S2a_HKD_TT152_2025.xlsx`, `Shopee_TikTok_2026_Va_Ke_Hoach_Tet_2027.xlsx`), Google Apps Script (`AutoInvoiceAndDriveDelivery.gs`) for PDF→Drive→Gmail, and 24h Custom Setup Intake Kit | M2 | survey_2 |
| F15 | Batch Release Packager (`scripts/build_releases.py`) | Deterministic packager generating verified `dist/*-release.zip` for all 3 Pro apps + Combo 2026 bundle with accurate `manifest.json` + SHA256 checksums | M2 | survey_1, survey_2 |
| F16 | Value-First Bilingual Storefront Builder (`scripts/build_storefront.py` → `docs/`) | Build directly into `docs/` (with `--output-dir` flag); VI/EN toggle, 3-tier pricing ladder (99k / 249k Hero Combo / 590k–890k 24h Setup) + optional Payhip/Ko-fi USD buttons, accurate `25,850` VND/USD FX, feature comparison, visual SVG previews, 7-day refund guarantee, FAQ, tax disclaimer, privacy-safe funnel telemetry | M3 | survey_1, survey_2, survey_3 |
| F17 | Live Free Interactive Browser Tools (`docs/tools/`) | Zero-login browser tools live on GitHub Pages: `shopee-hkd-2026.html`, `billcraft-lite.html`, `scope-estimator.html` + embedded quick-calculator on `docs/index.html` driving organic traffic & trust into paid tiers | M3 | survey_1, survey_2, survey_3 |
| F18 | Frictionless Mobile-First VietQR Checkout UX | Fix `540×640` VietQR aspect-ratio squish (`>=220px`, `object-fit: contain`), configurable URL-encoded `accountName`, crisp untruncated memos (`AIS COMBO2026`, `AIS SETUP590`, etc.), 1-tap Copy STK/Memo/Amount, Download QR, clickable `https://zalo.me/0343814123` + pre-filled `mailto:` order CTA with Order ID | M3 | survey_1, survey_3 |
| F19 | Complete SEO & Social Share Infrastructure (`docs/`) | Pure-Python generated `docs/og-preview.png` (1200×630 PNG for FB/Zalo/Twitter), OpenGraph/Twitter/JSON-LD meta tags, `docs/favicon.svg`, `docs/robots.txt`, `docs/sitemap.xml`, `docs/.nojekyll` | M3 | survey_1, survey_2, survey_3 |
| F20 | Ethical Launch Kits, Pivot Runbook & Upgraded `README.md` | `distribution/VN_LAUNCH_KIT.md`, `distribution/VLANCE_PROPOSAL_KIT.md`, `distribution/GLOBAL_LAUNCH_KIT.md`, `distribution/KPI_AND_PIVOT_PLAYBOOK.md`, plus bilingual `README.md` | M4 | survey_1, survey_2 |
| F21 | Live External Sync (GitHub Pages/Meta/Release/Actions + Private Drive + Gmail Drafts) | Push to `main`, update GitHub repo description/homepage/topics, create Release `v2.0.0`, verify live Pages `HTTP 200` & green Actions run, upload updated private Pro ZIPs + `.xlsx` + 1-click launch guide to Drive `14SU6Vtf4jQWEG_U0kiFePG7_d6h9izmR`, create ready Gmail buyer delivery & owner launch drafts in `baviet0502@gmail.com` | M4 | survey_1, survey_2, survey_3 |
| F22 | Independent 4-Tier Opaque-Box E2E Test Suite | `TEST_INFRA.md`, `tests/e2e/**` (Tiers 1–4 covering F1–F21 & F24–F27), and `TEST_READY.md` | E2E Track | Dual Track |
| F23 | Final Milestone: 100% E2E Pass (Tiers 1–4) + Tier 5 Adversarial Hardening + Whole-Project Audit | Sequential Tier 1→2→3→4 E2E pass, inverted Challenger-led Tier 5 adversarial hardening, whole-project Forensic Audit, and final verified live status + owner briefing email | M5 | Dual Track |
| F24 | Organic SEO Guide Pages (`marketing/seo_guides/` → `docs/guides/` in M4) | 3 high-intent bilingual/VN SEO guide HTML pages (VN 2026 HKD Tax & S1a/S2a-HKD Transition Guide, Shopee/TikTok 2026 Real Fee & Margin Guide, Freelancer Scope/Contract & VietQR Invoice Guide) with OpenGraph, JSON-LD `Article` + `FAQPage`, tax disclaimer, funneling directly into the 3 free tools & VietQR checkout | M6 (integrated to `docs/guides/` in M4) | Follow-up 2026-11-29T18:56Z |
| F25 | Dedicated Multi-Channel Sales & Marketing Kit + Visual Promo Cards (`marketing/`) | Ready-to-post value-first copy for VN FB groups (Shopee/TikTok sellers, HKD/accounting 2026, Freelancer VN, J2TEAM), Voz, TinhTe, Viblo, Threads, X/Twitter, Reddit `r/SideProject`, Show HN, Product Hunt; pure-Python generator + crisp PNG/SVG visual promo cards (`marketing/assets/`); complete `marketing/SALES_PLAYBOOK.md` (Zalo/Messenger scripts, objection handling, 1-min VietQR verification & Drive delivery SOP, upsell ladder) | M6 | Follow-up 2026-11-29T18:56Z |
| F26 | Live Online Job, Paid Writing, Design/Micro-Service & Strict Bounty Radar (`opportunities/OPPORTUNITY_RADAR.md`, `BOUNTY_CANDIDATES.md`) | Live verified Nov–Dec 2026 hunt across open paid tech/guide writing programs, VN & global freelance briefs, design/template micro-services, and strictly filtered unclaimed VN-payable OSS bounties (Coordinator pre-approval required BEFORE any external PR!) | M7 | Follow-up 2026-11-29T18:56Z |
| F27 | Ready-to-Submit Paid Writing Articles & Freelance/Micro-Service Pitch Packages (`opportunities/paid-writing/`, `opportunities/freelance-pitches/`) | ≥2 complete publish-grade technical articles/guides tailored to verified open paid writing programs + copy-paste pitch emails (Gmail Draft ready) + freelance/design micro-service pitch packages with working prototype sample deliverables ready for rapid human submission behind login/CAPTCHA gates | M7 | Follow-up 2026-11-29T18:56Z |

---

## Milestones
| # | Name | Scope | Dependencies | Status | Sub-Orchestrator Conv ID |
|---|---|---|---|---|---|
| M1 | Core Multi-Agent Engine, Market/Pivot System, Integrations & CI | F1–F10 (`orchestrator/**`, `main.py`, `.github/**`, `deploy/**`, `.gitignore`, `.env.example`, `tests/test_orchestrator.py`, `tests/test_core_*.py`) | none | DONE (Iter 5: 5/5 PASS, Auditor CLEAN, 60/60 tests, 495/495 probes) | `b262f0547e828bd7a1aaf849f740f72a` |
| M2 | Production Digital Products, `.xlsx`/Sheets HKD/Tết Pack & Batch Packager | F11–F15 (`products/**`, `scripts/build_releases.py`, `tests/test_products.py`) | none | DONE (Iter 4: 5/5 PASS, Auditor CLEAN, 41/41 tests, 391/391 OOXML formulas, Chrome CDP 0 errors) | `bbea3f6a7f765c37af7dc1c7457f1abc` |
| M3 | Value-First Interactive Storefront, Free Live Tools, Checkout UX & SEO | F16–F19 (`docs/**`, `scripts/build_storefront.py`, `tests/test_storefront.py`) | none (follows Interface Contracts) | DONE (Iter 3: 5/5 PASS, Auditor CLEAN, 31/31 tests, Chromium verified) | `7b5aeb12eb5ebd2cb54a0cb2557d6821` |
| M6 | Dedicated Sales & Marketing Agent Track (SEO Guides, Promo Cards, Sales Playbook) | F24–F25 (`marketing/**`, `tests/test_marketing.py`) | none (follows Interface Contracts; zero overlap with M3) | DONE (Iter 3: 5/5 PASS, Auditor CLEAN, 15/15 tests, Chromium 0 SVG/UX bugs) | `2ca464988943f420ce7c77ee1aadc8f2` |
| M7 | Dedicated Online Job / Bounty & Micro-Service Hunter Track | F26–F27 (`opportunities/**`, `tests/test_opportunities.py`) | none | DONE (Iter 2: 5/5 PASS, Auditor CLEAN, 11/11 tests, 0 external PRs) | `d3fa74f9cf1b5594643fead150370956` |
| E2E | E2E Testing Track (Opaque-Box Tiers 1–4) | F22 (`TEST_INFRA.md`, `tests/e2e/**`, `TEST_READY.md`) | none (requirement-driven) | DONE (Iter 4: 5/5 PASS, Auditor CLEAN, 195 tests, TEST_READY.md published) | `087f2a7dfb91ba7a6d1f37d1dc68905e` |
| M4 | Integration, Distribution Kits, README & Live GitHub/Drive/Gmail Sync | F20–F21 + publish `marketing/seo_guides/` → `docs/guides/` + Drive/Gmail/GitHub sync (`distribution/**`, `README.md`, `docs/guides/**`, live external ops) | M1, M2, M3, M6, M7 | DONE (Iter 2: 5/5 PASS, Auditor CLEAN, 161/161 unit, 11/11 live Pages 200, Actions green, Drive 23 private files, 11 Gmail drafts, 0 sent) | `2b679a7db22212e9dc806f7144df8f46` |
| M5 | Final Milestone: 100% E2E Pass (Tiers 1–4) + Final Live Sync & Whole-Project Audit | F23 (Tiers 1–3 DONE 180/180 + 176/176 unit; Final Closure active: 195/195 E2E + Drive/GitHub/Pages/CI sync + Owner Launch Email + Whole-Project Forensic Audit) | M4, E2E (`TEST_READY.md`) | IN_PROGRESS (Tiers 1–3 DONE; Final Closure: `ab47f617...`) | `ab47f617daa8088fdbcbb3697f268862` |

---

## Interface Contracts

### 1. Canonical Offer & Pricing Catalog (Shared by M1, M2, M3, M4, E2E)
- **FX Rate Constant**: Default `AIS_VND_PER_USD = 25850.0` (configurable via env). Goal: `AIS_REVENUE_GOAL_USD = 100.0`, `AIS_GOAL_DEADLINE = "2026-12-05"`.
- **Canonical Offer IDs, Prices, Memo Tags, and Release Filenames**:
  | Offer Slug | Display Name (VI / EN) | Price VND | Approx USD | Exact VietQR Memo (`addInfo`) | Release Artifact / Type |
  |---|---|---:|---:|---|---|
  | `billcraft-pro` | BillCraft Pro v2.0 | `99000` | `$3.80` (or `$9` global standalone) | `AIS BILLCRAFT` | `dist/billcraft-pro-release.zip` |
  | `freelance-scope-shield-kit` | Freelance Scope Shield Pro | `99000` | `$3.80` (or `$9` global standalone) | `AIS SCOPESHIELD` | `dist/freelance-scope-shield-kit-release.zip` |
  | `smallshop-profit-margin-calc` | ShopMargin & HKD Tax Pro 2026 | `99000` | `$3.80` (or `$9` global standalone) | `AIS SHOPMARGIN` | `dist/smallshop-profit-margin-calc-release.zip` |
  | `combo-tong-ket-2026` | **Combo Tổng Kết 2026 & Tết 2027** (Hero Bundle) | `249000` | `$9.60` (or `$19` global Pro Kit) | `AIS COMBO2026` | `dist/combo-tong-ket-2026-release.zip` |
  | `setup-may-do-24h` | **Gói Setup May Đo 24h (Standard)** | `590000` | `$22.80` (or `$49` global Setup) | `AIS SETUP590` | Productized 24h Service (50% deposit `295000`) |
  | `setup-automation-24h` | **Gói Setup Full Automation 24h (Pro)** | `890000` | `$34.40` (or `$79` global Setup) | `AIS SETUP890` | Productized 24h Service (50% deposit `445000`) |
- **Legacy Memo Compatibility**: `parse_mb_bank_credit_text` MUST recognize both the new crisp memos (`AIS BILLCRAFT`, `AIS SCOPESHIELD`, `AIS SHOPMARGIN`, `AIS COMBO2026`, `AIS SETUP590`, `AIS SETUP890`) AND legacy tags (`BILLCRAFT`, `SCOPESHIE`, `SCOPE`, `SHOPMARGIN`, `SMALLSHOP`).

### 2. `orchestrator` ↔ `scripts/build_releases.py` (M1 ↔ M2)
- `scripts/build_releases.py` MUST expose:
  - Python function: `build_all_releases(products_dir: Path, dist_dir: Path, env: dict[str, str] | None = None) -> list[dict]` returning list of `{"slug", "version", "zip_path", "sha256", "size_bytes", "files"}`.
  - CLI: `python3 scripts/build_releases.py [--products-dir products] [--dist-dir dist] [--json]` exiting `0` on success.
- Every generated `manifest.json` inside each ZIP MUST contain exact keys: `slug`, `version`, `built_at`, `files` (listing ONLY files actually inside the ZIP, with per-file `sha256` and `size_bytes`), and MUST NOT list excluded files like `sales_page_vietqr.html`.
- `main.py --package-all` invokes `scripts/build_releases.py` (or `build_all_releases`).

### 3. `orchestrator` ↔ `scripts/build_storefront.py` (M1 ↔ M3)
- `scripts/build_storefront.py` MUST expose:
  - Python function: `build_storefront(output_dir: Path | None = None, env: dict[str, str] | None = None) -> dict` returning `{"output_dir", "files_written", "offers_count", "tools_count"}`. Default `output_dir` = `<repo_root>/docs`.
  - CLI: `python3 scripts/build_storefront.py [--output-dir docs] [--json]` exiting `0` on success.
- Supported environment variables (loaded from `.env` if present, overridden by process env):
  - `VIETQR_BANK_ID` (default `"MB"`), `VIETQR_ACCOUNT_NO` (default `"0343814123"`), `VIETQR_ACCOUNT_NAME` (default `""`; when non-empty MUST be `urllib.parse.quote`-encoded into VietQR URL and displayed on card), `OWNER_ZALO` (default `"0343814123"`), `OWNER_EMAIL` (default `"baviet0502@gmail.com"`), `OWNER_CONTACT` (optional display override), `PAYHIP_STORE_URL` (optional), `KOFI_PAGE_URL` (optional), `SITE_BASE_URL` (default `"https://baviet0501-cyber.github.io/agent-income-studio/"`), `AIS_VND_PER_USD` (default `"25850"`).
- `main.py --build-storefront [--output-dir docs]` invokes `scripts/build_storefront.py`.

### 4. `main.py` CLI Contract (M1 ↔ M4 ↔ E2E)
- `python3 main.py --once [--force]` — runs 1 research → build/verify → listing → audit → distribution cycle (respects daily cap, verified `$100` goal, `2026-12-05` deadline).
- `python3 main.py --status [--json]` — prints verified/unverified revenue, `$100` progress, days remaining until `2026-12-05`, active hypotheses, pending approvals.
- `python3 main.py --record-sale-vnd <amount_vnd> --product <slug> --buyer <contact> --ref <ref> [--verified]` — records a real sale cleanly into SQLite.
- `python3 main.py --sync-orders [--dry-run]` — scans Gmail (via `GmailOperations`) for incoming MB Bank credit alerts, deduplicates by message ID/reference, records verified revenue, and drafts buyer delivery email (never sends automatically without explicit `--send` flag!).
- `python3 main.py --sync-drive [--folder-id <id>] [--dry-run]` — syncs packaged `dist/*-release.zip` & `.xlsx` files to Google Drive (via `GoogleDriveSync`).
- `python3 main.py --evaluate-pivots [--json]` — evaluates active `MarketHypothesis` KPIs against 48-hour pivot triggers and records `PivotDecision` recommendations.
- `python3 main.py --scan-bounties [--json]` — scans GitHub via `gh` for strictly `<12h`, 0-PR, `<3`-comment PayPal BountyHub issues (gracefully degrades if `gh` unavailable/offline).
- `python3 main.py --package-all [--dist-dir dist]` — runs batch release packager.
- `python3 main.py --build-storefront [--output-dir docs]` — rebuilds storefront + free tools + SEO assets.
- `python3 main.py --dashboard [--port 8765]` — starts local dashboard + `/webhooks/kofi`, `/webhooks/payhip`, `/webhooks/sepay`.

### 5. Vietnam 2026 Calculation Contract (Shared by M2, M3, E2E)
- **Shopee/TikTok Expected Net Profit Model (per order & batch)**:
  - Inputs: `price` (selling price), `cogs`, `platform_fee_pct` (commission + payment + service/voucher fees), `fixed_order_fee`, `tax_withhold_pct` (default `1.5%` under NĐ 117/2025), `voucher_shop`, `affiliate_pct`, `pack_cost`, `ads_per_order`, `return_rate_pct`, `reverse_ship_cost`, `damaged_return_pct`.
  - Delivered ratio `d = 1 - r` (`r = return_rate_pct / 100`), returned ratio `r`.
  - On a delivered order: net revenue after shop voucher = `max(0, price - voucher_shop)`; fees & withheld tax = `net_rev * (platform_fee_pct + affiliate_pct + tax_withhold_pct)/100 + fixed_order_fee`; profit_if_delivered = `net_rev - cogs - fees_and_tax - pack_cost - ads_per_order`.
  - On a returned order: revenue collected = `0`; sunk loss = `pack_cost + ads_per_order + reverse_ship_cost + cogs * (damaged_return_pct / 100)` (so `profit_if_returned = -sunk_loss`).
  - **Expected Net Profit per Placed Order** = `d * profit_if_delivered + r * profit_if_returned`.
  - **Break-even ROAS** = `net_rev / max(1, profit_before_ads_expected)` (when positive; displays `N/A` if unprofitable before ads).
- **2026 Vietnam HKD Tax & Refund Estimator**:
  - Annual multi-channel revenue `R = shopee + tiktok + fb_zalo + offline`.
  - Exempt threshold: `R <= 1_000_000_000 VND` (NĐ 68/141/2026) → **Exempt from VAT & PIT**; mandatory book = **`S1a-HKD`** (TT 152/2025); estimated refundable platform-withheld tax = `platform_revenue * 0.015` (if withheld under NĐ 117/2025).
  - Taxable (`R > 1_000_000_000 VND`): mandatory book = **`S2a-HKD`** (revenue-rate method) or **`S2b–S2e-HKD`** (profit method for >3 tỷ or opted-in); PIT eligible for **30% reduction** when `R <= 10_000_000_000 VND` (NQ 43/2026 & NĐ 398/2026).
- **2026 Vietnam 5-Bracket PIT (Luật 109/2025/QH15)**:
  - Monthly deductions: self `15,500,000 VND`, each dependent `6,200,000 VND`, mandatory insurance deduction.
  - Progressive taxable income brackets (monthly): `<=10M: 5%`, `10M–30M: 10%`, `30M–60M: 20%`, `60M–100M: 30%`, `>100M: 35%`.
- **Mandatory Legal Disclaimer**: Every tax UI and spreadsheet MUST visibly display that calculations are reference estimates only and final filings must be confirmed via `thuedientu.gdt.gov.vn` / eTax Mobile or a licensed tax advisor.

---

## Code Layout (Strict Exclusive Ownership per Milestone)
```
agent-income-studio/
├── PROJECT.md                              # [Project Orchestrator] Living single source of truth
├── TEST_INFRA.md                           # [E2E Track] E2E test architecture & feature matrix
├── TEST_READY.md                           # [E2E Track] Completion signal + runner command
├── README.md                               # [M4] Bilingual overview, live links, quickstart
├── .gitignore                              # [M1] Includes .agents/, data/, dist/, __pycache__/
├── .env.example                            # [M1] Updated $100 goal, 2026-12-05 deadline, VietQR/Payhip/Ko-fi/SePay vars
├── main.py                                 # [M1] Full CLI entry point
├── orchestrator/                           # [M1] Core multi-agent engine, SQLite, LLM, dashboard, integrations
├── .github/workflows/scheduled-cycle.yml   # [M1] Upgraded CI + scheduled cycle workflow
├── deploy/                                 # [M1] Synced workflow copy, systemd unit, deployment guide
├── products/                               # [M2] Curated production digital products & flagship bundle
│   ├── billcraft-pro/                      # [M2] BillCraft Pro v2.0 + bilingual USER_GUIDE.md
│   ├── freelance-scope-shield-kit/         # [M2] Freelance Scope Shield Pro + contract templates + guide
│   ├── smallshop-profit-margin-calc/       # [M2] ShopMargin & HKD Tax Pro 2026 + guide
│   └── combo-tong-ket-2026/                # [M2] OOXML .xlsx generator/workbooks + Apps Script + Setup Intake Kit
├── scripts/
│   ├── build_releases.py                   # [M2] Deterministic batch ZIP + manifest + SHA256 packager
│   └── build_storefront.py                 # [M3] Direct-to-docs bilingual storefront + tools + SEO builder
├── docs/                                   # [M3] Live GitHub Pages Value-First Interactive Hub
│   ├── .nojekyll                           # [M3]
│   ├── index.html                          # [M3] Main bilingual storefront + quick calculator + VietQR checkout
│   ├── tools/                              # [M3] Free interactive browser tools (shopee-hkd-2026, billcraft-lite, scope-estimator)
│   ├── guides/                             # [M4 from M6] Organic SEO guides (HKD 2026, Shopee/TikTok 2026, Freelancer VietQR)
│   ├── og-preview.png                      # [M3] Pure-Python 1200x630 PNG social share preview
│   ├── favicon.svg                         # [M3]
│   ├── robots.txt                          # [M3]
│   └── sitemap.xml                         # [M3]
├── marketing/                              # [M6] Dedicated Sales & Marketing Kit (channels, promo PNG/SVG cards, sales playbook, SEO guide sources)
│   ├── seo_guides/                         # [M6] Production SEO guide HTML pages with JSON-LD Article + FAQPage
│   ├── assets/                             # [M6] Pure-Python generated visual promo cards (PNG + SVG)
│   ├── generate_promo_cards.py             # [M6] Zero-dep pure-Python PNG/SVG visual promo card generator
│   ├── CHANNEL_LAUNCH_COPY.md              # [M6] Tailored posts: VN FB groups, J2TEAM, Voz, TinhTe, Viblo, X, Reddit, Show HN, Product Hunt
│   └── SALES_PLAYBOOK.md                   # [M6] Zalo/Messenger scripts, objection handling, 1-min VietQR SOP, upsell ladder
├── opportunities/                          # [M7] Online Job, Paid Writing, Design/Micro-Service & Strict Bounty Hunter Track
│   ├── OPPORTUNITY_RADAR.md                # [M7] Verified Nov–Dec 2026 live opportunities table (URLs, payouts, VN rail check)
│   ├── BOUNTY_CANDIDATES.md                # [M7] Strict VN-payable unclaimed bounty dossier (pre-approval required before any PR!)
│   ├── paid-writing/                       # [M7] Complete publish-grade articles + ready Gmail Draft pitches
│   └── freelance-pitches/                  # [M7] vLance/global micro-service & design pitch packs + working sample prototypes
├── distribution/                           # [M4] Integrated KPI & 48h Pivot Runbook + Drive/Gmail handoff pack
└── tests/
    ├── test_orchestrator.py                # [M1] Core unit tests (anonymized fixtures)
    ├── test_core_*.py                      # [M1] Additional core/LLM/integration/webhook/pivot unit tests
    ├── test_products.py                    # [M2] Product HTML/JS/math/OOXML/packager unit tests
    ├── test_storefront.py                  # [M3] Storefront build/SEO/UX/VietQR/free-tools unit tests
    ├── test_marketing.py                   # [M6] Sales/Marketing assets, promo PNG/SVG, SEO FAQPage & consistency unit tests
    ├── test_opportunities.py               # [M7] Opportunity deliverables, sample prototypes, pitch hygiene & schema tests
    └── e2e/                                # [E2E Track] Independent 4-tier opaque-box E2E test suite
```
