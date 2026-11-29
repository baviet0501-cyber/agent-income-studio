# Agent Income Studio — Independent 4-Tier Opaque-Box E2E Test Infrastructure (`TEST_INFRA.md`)

## 1. Purpose & Opaque-Box Design Contract

This document defines the independent, requirement-driven, 4-tier end-to-end (E2E) test infrastructure under `tests/e2e/` for **Agent Income Studio** ($100 Sprint: `2026-11-29` → `2026-12-05`).

- **Authoritative Requirements Basis**:
  - `.agents/teamwork/ORIGINAL_REQUEST.md` (Initial Request `2026-11-29T18:18:59Z`, Standing Directives `2026-11-29T18:35:03Z`, Main Coordinator Guardrail Decisions `2026-11-29T18:36:20Z`, and Parallel Sales/Marketing & Opportunity Hunter Expansion Directives `2026-11-29T18:56:39Z`).
  - `PROJECT.md` (Feature Inventory **F1–F21** & **F24–F27**, Interface Contracts **§1–§5**, and Code Layout).
- **Strict Opaque-Box Invariant**:
  - Tests interact **exclusively** through public contracts: `main.py` CLI flags & JSON stdout, `scripts/build_releases.py` & `scripts/build_storefront.py` CLI/Python APIs, local dashboard HTTP endpoints (`/api/status`, `/api/revenue`, `/api/pivots/evaluate`, `/webhooks/kofi`, `/webhooks/payhip`, `/webhooks/sepay`), `parse_mb_bank_credit_text`, `LLMClient` HTTP boundary, live offline Chromium rendering (`file://` & loopback `http://127.0.0.1`) via semantic bilingual VI/EN accessible labels/roles, pure-stdlib OOXML `.xlsx` XML/ZIP parsing, binary PNG header/CRC32 validation, ZIP `manifest.json` SHA256 verification, and static HTTP crawls.
  - Zero coupling to private helper names, internal DOM IDs, internal CSS classes, or pre-upgrade legacy stubs.
- **Zero-Pollution & Live-Safety Invariants**:
  - Every test executes inside a per-test `tempfile.TemporaryDirectory(prefix="ais_e2e_")` (`IsolatedStudioEnv`) and uses ephemeral loopback ports (`127.0.0.1:0` / free socket).
  - Repository directories (`data/`, `dist/`, `docs/`, `marketing/`, `opportunities/`) are **NEVER mutated** during test execution.
  - Live authenticated plugin binaries (`/opt/antigravity/bin/{gmail,gdrive,gh}`) and host `/usr/bin/gh` are excluded from `PATH` via a sanitized per-test `safe_bin/` (plus isolated `HOME` & cleared `GH_CONFIG_DIR`) and shadowed by safety-tripwired Python shims (`fake_bin/`) that exit `99` on any forbidden live send/mutation command.
  - Browser tests run 100% offline (all non-loopback `http://**/*` & `https://**/*` requests aborted at the Playwright route layer; loopback `127.0.0.1`/`localhost` permitted only when `allow_loopback=True` for local `StaticSiteServer`).
  - Non-browser tests depend strictly on **Python 3.12 stdlib** + `node --check` (zero `openpyxl`, `bs4`, `requests`, or `yaml` dependencies).

---

## 2. Test Runner Commands

Run from repository root (`/home/antigravity/baviet0501-cyber/agent-income-studio`):

```bash
# Syntax pre-flight check (all E2E modules)
python3 -m py_compile tests/e2e/*.py

# Tier 1 — Feature Coverage (Happy Path, 74 tests)
python3 -m unittest discover -s tests/e2e -p "test_tier1*.py" -v

# Tier 2 — Boundary, Negative, Edge & Guardrail Cases (74 tests)
python3 -m unittest discover -s tests/e2e -p "test_tier2*.py" -v

# Tier 3 — Cross-Feature Combinations (32 tests)
python3 -m unittest discover -s tests/e2e -p "test_tier3*.py" -v

# Tier 4 — Real-World End-to-End Scenarios S01–S15 (15 scenarios)
python3 -m unittest discover -s tests/e2e -p "test_tier4*.py" -v

# Full 4-Tier E2E Suite (195 tests)
python3 -m unittest discover -s tests/e2e -p "test_tier*.py" -v
```

---

## 3. Suite Layout & Exact Verified Test Count Budget

All test modules follow `test_tier<N>_*.py` naming; helper modules are prefixed with `_` so `unittest discover` loads only executable test suites cleanly.

| File Path | Tier | Scope / Features Covered | Exact Test Count |
|---|---|---|---:|
| `tests/e2e/__init__.py` | Harness | Package marker | 0 |
| `tests/e2e/_helpers.py` | Harness | Constants, `IsolatedStudioEnv` (`safe_bin` + `HOME`), tripwire shims, CLI runner, servers, HTML/JS/PNG/ZIP/Guardrail validators | 0 |
| `tests/e2e/_ooxml.py` | Harness | Pure-stdlib OOXML `.xlsx` ZIP/XML/relationship/sharedStrings/formula & formula-error verifier | 0 |
| `tests/e2e/_math_oracle.py` | Harness | Independent `Decimal` Vietnam 2026 Math Oracle (`PROJECT.md §5`) + Golden Vectors | 0 |
| `tests/e2e/_browser.py` | Harness | Singleton headless Chromium/Chrome Playwright manager, hostname-checked offline guard, semantic bilingual & dialog locators, `diff_rendered_lines` & `extract_leaf_blocks` | 0 |
| `tests/e2e/test_tier1_cli_core.py` | Tier 1 | F1–F5, F9 + Guardrails #3, #5 | 10 |
| `tests/e2e/test_tier1_webhooks_integrations.py` | Tier 1 | F6–F8 (Ko-fi, Payhip, SePay, Dashboard Auth, MB Bank parser, Gmail/Drive sync, Builder) | 8 |
| `tests/e2e/test_tier1_billcraft_pro.py` | Tier 1 | F11 (BillCraft Pro v2.0) | 8 |
| `tests/e2e/test_tier1_scope_shield_pro.py` | Tier 1 | F12 (Freelance Scope Shield Pro) | 7 |
| `tests/e2e/test_tier1_shopmargin_hkd_pro.py` | Tier 1 | F13 (ShopMargin & HKD Tax Pro 2026) | 8 |
| `tests/e2e/test_tier1_combo_and_packager.py` | Tier 1 | F14–F15 (Combo 2026 `.xlsx`/GAS/Intake + Batch Packager) | 7 |
| `tests/e2e/test_tier1_storefront_tools_vietqr_seo.py` | Tier 1 | F16–F19 (Storefront `/docs`, Free Tools, VietQR UX, SEO/OG PNG, Live Chromium Storefront & Free Tool UX/Math) | 12 |
| `tests/e2e/test_tier1_ci_hygiene_docs.py` | Tier 1 | F10, F20, F21-local + Guardrail #4 | 6 |
| `tests/e2e/test_tier1_marketing_and_opportunities.py` | Tier 1 | F24–F27 (SEO Guides, Sales/Marketing Kit, Promo PNG/SVG, Opportunities/Paid Writing/Portfolio) | 8 |
| **Tier 1 Subtotal** | **Tier 1** | **All F1–F21 & F24–F27 Happy Paths (9 files)** | **74** |
| `tests/e2e/test_tier2_cli_core.py` | Tier 2 | F1–F5, F9 boundaries & negative cases (incl. fresh <12h hold vs >48h pivot, Rust/Go exclusion) | 10 |
| `tests/e2e/test_tier2_webhooks_integrations.py` | Tier 2 | F6–F8 malformed/unauth/dedup/outgoing & Guardrail #1 | 8 |
| `tests/e2e/test_tier2_billcraft_pro.py` | Tier 2 | F11 collision-free `docNo`, cancel delete, corrupt JSON, CSV injection, 50B VND, XSS, backup roundtrip | 8 |
| `tests/e2e/test_tier2_scope_shield_pro.py` | Tier 2 | F12 80%/120% vs 100% delta-checked milestone warnings, `file://` `execCommand` copy fallback + toast feedback, zero/neg CR, corrupt JSON, XSS, history XOR delete | 6 |
| `tests/e2e/test_tier2_shopmargin_hkd_pro.py` | Tier 2 | F13 0%/100% return, zero/neg price, voucher>price, 0/50/100% dmg, 0/1B/1B+1, 3B/3B+1, 10B/10B+1, 5-bracket PIT kinks, CSV/JSON | 11 |
| `tests/e2e/test_tier2_combo_and_packager.py` | Tier 2 | F14–F15 exclusions, determinism, empty/missing/nested dirs, OOXML rels/parens/sharedStrings, extracted ZIP integrity | 7 |
| `tests/e2e/test_tier2_storefront_guardrails_seo.py` | Tier 2 | F16–F19 + Guardrails #1–#2 edges, XSS accountName, PAYHIP_URL/KOFI_URL aliases, OWNER_CONTACT, FX edges, trailing slash, committed `docs/` | 12 |
| `tests/e2e/test_tier2_ci_hygiene_docs.py` | Tier 2 | F10, F20, security/secret scan, `.env.example`, zero-secret consecutive CI, workflow drift | 6 |
| `tests/e2e/test_tier2_marketing_and_opportunities.py` | Tier 2 | F24–F27 zero placeholders/fake revenue/spam/CAPTCHA-bypass (negation-aware), JSON-LD strict schema, links/JS, ≥1,400-word + code/examples | 6 |
| **Tier 2 Subtotal** | **Tier 2** | **Boundaries, Corner Cases & Guardrails (9 files)** | **74** |
| `tests/e2e/test_tier3_catalog_storefront_parser.py` | Tier 3 | M1↔M2↔M3↔M4 catalog, 6 new + 5 legacy memos, 50% deposits, disclaimers, drafts/audit | 10 |
| `tests/e2e/test_tier3_cli_webhooks_ledger.py` | Tier 3 | CLI↔SQLite↔Pivots↔Dashboard (incl. daily-cap/`--force` state persistence)↔SePay/Ko-fi/Payhip webhooks↔`$100` verified gate↔0-secret CLI matrix | 10 |
| `tests/e2e/test_tier3_products_math_ux.py` | Tier 3 | Pro Apps↔Free Tools↔`.xlsx` (2026 live-formula rules & source↔ZIP SHA256 parity)↔Apps Script/Setup Brief cross-feature alignment + repo-wide HTML/JS audit | 8 |
| `tests/e2e/test_tier3_marketing_opportunities_alignment.py` | Tier 3 | M3↔M4↔M6↔M7 catalog/memo parity, `docs/guides/`↔`sitemap.xml`↔`docs/tools/` content sync & link graph, promo generator, opportunities governance | 4 |
| **Tier 3 Subtotal** | **Tier 3** | **Cross-Feature Combinations (4 files)** | **32** |
| `tests/e2e/test_tier4_buyer_and_revenue_journeys.py` | Tier 4 | Real-World End-User Scenarios S01–S07 | 7 |
| `tests/e2e/test_tier4_operator_and_governance_workflows.py` | Tier 4 | Real-World Operator, CI, Discovery & Governance Scenarios S08–S15 | 8 |
| **Tier 4 Subtotal** | **Tier 4** | **Real-World E2E Workflows (2 files)** | **15** |
| **GRAND TOTAL** | **Tiers 1–4** | **24 Test Files + 5 Shared Harness Modules (F1–F21 & F24–F27)** | **195** |

---

## 4. Shared Opaque-Box Harness Architecture

1. **`tests/e2e/_helpers.py`**:
   - **Canonical Constants**: `DEFAULT_VND_PER_USD = 25850.0`, `GOAL_USD = 100.0`, `GOAL_DEADLINE = "2026-12-05"`, all 6 `CANONICAL_OFFERS`, `DOWNLOADABLE_SLUGS`, `LEGACY_MEMO_MAP`, `FORBIDDEN_UNVERIFIED_HOLDER_NAMES`, `DEAD_HREFS` + `is_dead_href()` (rejecting all `javascript:*` schemes), `SUPPORTED_GEMINI_MODEL_RE`, plus diacritic-folding Guardrail #1 helper `contains_forbidden_holder_name()`.
   - **`IsolatedStudioEnv`**: Per-test temp dir (`data/`, `dist/`, `docs/`, `home/`, `safe_bin/`, `fake_bin/`, `calls.jsonl`).
     - **`.env` & Network Leak Prevention**: `clean_env()` explicitly sets all **43** secret/optional env keys (`SECRET_AND_OPTIONAL_ENV_KEYS`, including `SEPAY_WEBHOOK_TOKEN`, `KOFI_PRODUCT_URL`, `AIS_GITHUB_REPO`, `AIS_LIVE_SIGNALS`) to `""`, sets `AIS_LIVE_SIGNALS="0"`, isolates `HOME` to `sandbox/home` and clears `GH_CONFIG_DIR=""` so host credentials/configs can never leak.
     - **Sanitized `PATH` & Hardened Live-CLI Safety Tripwire**: Builds a per-test `safe_bin/` directory symlinking only safe non-plugin host utilities (never exposing `/usr/bin/gh` or `/opt/antigravity/bin/*`), and overlays executable Python shims shadowing `gmail`, `gdrive`, and `gh`. `fake_bin/gmail` exits `99` on any `send`/`send-draft`/`send-with-attachment`/`reply`/`reply-all`/`forward`/`delete`/`delete-draft`/`delete-label`/`delete-reaction`/`trash` verb (mutate or bare); `fake_bin/gdrive` exits `99` on any mutating subcommand unless `FAKE_GDRIVE_ALLOW_MUTATE=1`; `fake_bin/gh` exits `99` on any mutating verb, mutating command pair (`secret set/remove`, `variable set/remove`, `workflow run/enable/disable`, `ssh-key`/`gpg-key add`, `repo archive/unarchive/rename`, `run cancel/rerun`, `config set`, `auth login/logout`), or `gh api` mutating flag (`-XPOST`, `-X=POST`, `--method=POST`, `-f`/`-F` incl. attached `-ftitle=...`/`-Fbody=...`, `--field`, `--raw-field`, `--input`) regardless of leading flags; all invocations log to `calls.jsonl`.
   - **Ephemeral Servers**: `LoopbackHTTPStub` (`127.0.0.1:0`), `StaticSiteServer` (`127.0.0.1:0`), `DashboardServerProcess` (ephemeral free TCP port, 50ms readiness poll up to 5s, guaranteed termination).
   - **Opaque-Box Validators**: `HTMLDocParser`, `validate_all_inline_scripts` & `check_js_syntax` (`node --check`), `find_broken_relative_links`, `parse_png_header` (PNG magic + IHDR first + length=13 + CRC32 + width/height + mandatory IDAT & IEND), `extract_vietqr_urls`, `inspect_release_zip` (root or `<slug>/manifest.json`, exact top-level keys `{"slug", "version", "built_at", "files"}` for Contract §2, duplicate-entry rejection, SHA256 & `size_bytes`, excludes `sales_page_vietqr.html`), word-boundary `has_tax_disclaimer` (requiring official authority `thuedientu.gdt.gov.vn`/`\betax\b` AND an explicit reference/non-advice phrase such as `tham khảo`/`không thay thế`/`reference only`/`not legal`/`ước tính`, rejecting pure ad phrases like `"Dịch vụ đại lý thuế eTax Mobile"`), and `snapshot_repo_dirs` / `assert_repo_dirs_unchanged`.
2. **`tests/e2e/_ooxml.py`**:
   - Pure-stdlib (`zipfile` + `xml.etree.ElementTree`) OOXML `.xlsx` verifier validating ZIP integrity, mandatory OOXML entries, strict XML parsing across all `.xml`/`.rels` members, relationship target resolution, `sharedStrings.xml` index bounds, live `<f>` formulas + balanced parentheses, and zero Excel error literals (`#REF!`, `#NAME?`, `#DIV/0!`, `#VALUE!`, `#N/A`, `#NUM!`) across both cell values and `<f>` formula text.
3. **`tests/e2e/_math_oracle.py`**:
   - Exact `decimal.Decimal` reference implementation of `PROJECT.md §5`: Shopee/TikTok expected net profit & break-even ROAS + reverse pricing solver, 2026 Vietnam HKD 1B/3B/10B tax/refund/S1a-S2a-S2b rules, and 5-bracket PIT (`Luật 109/2025/QH15`) with all verified Golden Vectors.
4. **`tests/e2e/_browser.py`**:
   - Singleton Playwright headless Chromium launcher (auto-fallback to `/usr/bin/google-chrome` / system `chromium`) with `atexit` cleanup, isolated per-test `browser.new_context()`, strict hostname-parsed 100% offline route guard, automatic `pageerror` collection, semantic bilingual VI/EN & `[role="dialog"]` locators (`exclude_select`, `required`, `click_dialog_action`), multiset line-diff (`diff_rendered_lines`) and innermost DOM leaf-KPI extractor (`extract_leaf_blocks`), Unicode-minus-safe locale-aware VND/ROAS parsers, offline EMVCo QR verifier (`<canvas>` / multi-shape or compound-path `<svg>` / `data:image/` with full SHA256 fingerprints), and mobile `375×812` overflow checker.

---

## 5. Coordinator Guardrail Verification Matrix

| Guardrail | Requirement Summary (`ORIGINAL_REQUEST.md`) | Verified By (Tiers 1–4) |
|---|---|---|
| **#1 MB Bank Account Name** | Never hardcode unverified holder names (`Nguyen Duy`, `Viet Pham`) when `VIETQR_ACCOUNT_NAME` unset; show `MB Bank · 0343814123` + buyer verify-in-app note; URL-encode & HTML-escape when set. | `test_tier2_storefront_guardrails_seo.py` (`t2_sf_01..03`, `t2_sf_12`), `test_tier2_webhooks_integrations.py` (`t2_08`), `test_tier2_ci_hygiene_docs.py` (`t2_ci_01`, `t2_ci_05`), `test_tier2_marketing_and_opportunities.py` (`t2_mo_02`), `test_tier3_catalog_storefront_parser.py` (`t3_05`), S01, S03, S07, S13, S14 |
| **#2 Zero-Broken-UI USD Fallback** | When `PAYHIP_STORE_URL` / `KOFI_PAGE_URL` unset, render zero dead `#`/empty/`None`/`javascript:*`/`TODO` links (enforced via `is_dead_href()`) and provide working `mailto:baviet0502@gmail.com` + VietQR fallback. | `test_tier2_storefront_guardrails_seo.py` (`t2_sf_04..06`, `t2_sf_12`), S04, S13 |
| **#3 0-Secret Offline CI** | All CLI commands & GitHub Actions workflows exit `0` cleanly with `0` API/Telegram/GitHub secrets configured. | `test_tier1_cli_core.py` (`t1_01`), `test_tier1_ci_hygiene_docs.py` (`t1_ci_02`), `test_tier2_ci_hygiene_docs.py` (`t2_ci_02..03`), `test_tier3_cli_webhooks_ledger.py` (`t3_10`), S08 |
| **#4 Clean Git & Public-Repo Hygiene** | `.gitignore` ignores `.agents/`, `.env`, `dist/`, `data/`; zero paid ZIPs, secrets, or `.agents/` tracked in public repo; anonymized test bank fixtures. | `test_tier1_ci_hygiene_docs.py` (`t1_ci_01`, `t1_ci_03`, `t1_ci_06`), `test_tier2_ci_hygiene_docs.py` (`t2_ci_04..05`), S10, S14 |
| **#5 Tax Disclaimer & Verified Gemini Model** | Every Vietnam 2026 tax UI/guide/`.xlsx` visibly includes reference-only disclaimer (`thuedientu.gdt.gov.vn` / `eTax Mobile`); default Gemini model is a real supported `gemini-*` ID (not `gemini-3.8-flash`). | `test_tier1_cli_core.py` (`t1_03`), `test_tier1_shopmargin_hkd_pro.py` (`t1_sm_01`), `test_tier1_combo_and_packager.py` (`t1_cp_01..02`), `test_tier1_storefront_tools_vietqr_seo.py` (`t1_sf_03`, `t1_sf_06`), `test_tier1_marketing_and_opportunities.py` (`t1_mo_02`), `test_tier3_catalog_storefront_parser.py` (`t3_09`), S01, S14, S15 |
| **Ethical & Anti-Spam Guardrails** | Zero cold email blasts (Gmail drafts only; tripwired in `fake_bin/gmail`), zero CAPTCHA bypasses, zero fake revenue/testimonials, Coordinator pre-approval before external bounty PRs. | `test_tier1_webhooks_integrations.py` (`t1_06`), `test_tier2_webhooks_integrations.py` (`t2_06`), `test_tier2_ci_hygiene_docs.py` (`t2_ci_01`), `test_tier1_marketing_and_opportunities.py` (`t1_mo_06`), `test_tier2_marketing_and_opportunities.py` (`t2_mo_01..03`), `test_tier3_marketing_opportunities_alignment.py` (`t3_mo_04`), S14, S15 |

---

## 6. Complete Feature Coverage Matrix (`F1–F21 & F24–F27 × Tiers 1–4`)

| Feature | Tier 1 (Happy Path) | Tier 2 (Boundary / Edge) | Tier 3 (Cross-Feature) | Tier 4 (Scenarios) |
|---|---|---|---|---|
| **F1** `$100` Goal, `2026-12-05` Deadline & Verified Gate | `test_tier1_cli_core.py` | `test_tier2_cli_core.py`, `test_tier2_ci_hygiene_docs.py` | `test_tier3_cli_webhooks_ledger.py` | S05, S08 |
| **F2** Market Research, Hypothesis & 48h Pivot Engine | `test_tier1_cli_core.py` | `test_tier2_cli_core.py` | `test_tier3_cli_webhooks_ledger.py` | S08, S09 |
| **F3** Fixed `LLMClient` (Gemini & Error Logging) | `test_tier1_cli_core.py` | `test_tier2_cli_core.py` | `test_tier3_cli_webhooks_ledger.py` | S08, S14 |
| **F4** Product-Accurate `DistributionDraftAgent` | `test_tier1_cli_core.py` | `test_tier2_cli_core.py` | `test_tier3_catalog_storefront_parser.py` | S08 |
| **F5** Rigorous `QualityAuditAgent` | `test_tier1_cli_core.py` | `test_tier2_cli_core.py` | `test_tier3_catalog_storefront_parser.py` | S08 |
| **F6** Fixed `ProductBuilderAgent` Packaging | `test_tier1_webhooks_integrations.py`, `test_tier1_cli_core.py` | `test_tier2_webhooks_integrations.py` | `test_tier3_catalog_storefront_parser.py` | S10, S11 |
| **F7** Wired Gmail/Drive & `parse_mb_bank_credit_text` | `test_tier1_webhooks_integrations.py` | `test_tier2_webhooks_integrations.py` | `test_tier3_catalog_storefront_parser.py`, `test_tier3_cli_webhooks_ledger.py` | S02, S06, S10 |
| **F8** Upgraded Dashboard & Ko-fi/Payhip/SePay Webhooks | `test_tier1_webhooks_integrations.py` | `test_tier2_webhooks_integrations.py` | `test_tier3_cli_webhooks_ledger.py` | S01, S03, S04, S05, S06 |
| **F9** Strict Opportunistic BountyHub Scanner | `test_tier1_cli_core.py` | `test_tier2_cli_core.py` | `test_tier3_cli_webhooks_ledger.py` | S12 |
| **F10** Fixed CI/CD Workflow & Repo Hygiene | `test_tier1_ci_hygiene_docs.py` | `test_tier2_ci_hygiene_docs.py` | `test_tier3_cli_webhooks_ledger.py` | S08, S10, S14 |
| **F11** BillCraft Pro v2.0 | `test_tier1_billcraft_pro.py` | `test_tier2_billcraft_pro.py` | `test_tier3_products_math_ux.py`, `test_tier3_catalog_storefront_parser.py` | S02, S11 |
| **F12** Freelance Scope Shield Pro | `test_tier1_scope_shield_pro.py` | `test_tier2_scope_shield_pro.py` | `test_tier3_products_math_ux.py`, `test_tier3_catalog_storefront_parser.py` | S02, S11 |
| **F13** ShopMargin & HKD Tax Pro 2026 | `test_tier1_shopmargin_hkd_pro.py` | `test_tier2_shopmargin_hkd_pro.py` | `test_tier3_products_math_ux.py`, `test_tier3_catalog_storefront_parser.py` | S01, S11 |
| **F14** Flagship Combo 2026 & Tết 2027 (`.xlsx`/GAS/Intake) | `test_tier1_combo_and_packager.py` | `test_tier2_combo_and_packager.py` | `test_tier3_products_math_ux.py`, `test_tier3_catalog_storefront_parser.py` | S01, S03, S11 |
| **F15** Batch Release Packager (`scripts/build_releases.py`) | `test_tier1_combo_and_packager.py`, `test_tier1_cli_core.py` | `test_tier2_combo_and_packager.py` | `test_tier3_catalog_storefront_parser.py`, `test_tier3_products_math_ux.py` | S01, S02, S10, S11 |
| **F16** Value-First Bilingual Storefront (`docs/`) | `test_tier1_storefront_tools_vietqr_seo.py`, `test_tier1_cli_core.py` | `test_tier2_storefront_guardrails_seo.py` | `test_tier3_catalog_storefront_parser.py`, `test_tier3_cli_webhooks_ledger.py` | S01, S04, S07, S08, S13 |
| **F17** Live Free Interactive Browser Tools (`docs/tools/`) | `test_tier1_storefront_tools_vietqr_seo.py` | `test_tier2_storefront_guardrails_seo.py` | `test_tier3_catalog_storefront_parser.py`, `test_tier3_products_math_ux.py` | S01, S02, S07, S13, S15 |
| **F18** Mobile-First VietQR Checkout UX | `test_tier1_storefront_tools_vietqr_seo.py` | `test_tier2_storefront_guardrails_seo.py`, `test_tier2_webhooks_integrations.py` | `test_tier3_catalog_storefront_parser.py` | S01, S02, S03, S07, S13, S15 |
| **F19** SEO, OG PNG (`1200×630`), Sitemap & Robots | `test_tier1_storefront_tools_vietqr_seo.py` | `test_tier2_storefront_guardrails_seo.py` | `test_tier3_marketing_opportunities_alignment.py` | S07, S13, S15 |
| **F20** Ethical Launch Kits, Pivot Runbook & `README.md` | `test_tier1_ci_hygiene_docs.py` | `test_tier2_ci_hygiene_docs.py` | `test_tier3_catalog_storefront_parser.py` | S09, S14 |
| **F21** Live External Sync (Offline-Testable Artifacts) | `test_tier1_ci_hygiene_docs.py` | `test_tier2_storefront_guardrails_seo.py` | `test_tier3_cli_webhooks_ledger.py` | S08, S10, S13, S14 |
| **F24** Organic SEO Guide Pages (`marketing/seo_guides/` → `docs/guides/`) | `test_tier1_marketing_and_opportunities.py` | `test_tier2_marketing_and_opportunities.py` | `test_tier3_marketing_opportunities_alignment.py` | S15 |
| **F25** Multi-Channel Sales/Marketing Kit, Playbook & Promo PNG/SVG Cards | `test_tier1_marketing_and_opportunities.py` | `test_tier2_marketing_and_opportunities.py` | `test_tier3_marketing_opportunities_alignment.py` | S15 |
| **F26** Live Opportunity Radar & Strict Bounty Candidates | `test_tier1_marketing_and_opportunities.py` | `test_tier2_marketing_and_opportunities.py` | `test_tier3_marketing_opportunities_alignment.py` | S15 |
| **F27** Paid Writing Articles (`>=1,400` words) & Freelance/Design Portfolio | `test_tier1_marketing_and_opportunities.py` | `test_tier2_marketing_and_opportunities.py` | `test_tier3_marketing_opportunities_alignment.py` | S15 |

---

## 7. Tier 4 Real-World End-to-End Application Scenarios (S01–S15)

| ID | File & Test Method | End-to-End Persona & Workflow |
|---|---|---|
| **S01** | `test_tier4_buyer_and_revenue_journeys.py::test_scenario_01_vn_shopee_seller_free_tool_to_combo_vietqr_to_verified_sale` | VN Shopee/TikTok Seller (850M/yr): local HTTP storefront → `/tools/shopee-hkd-2026.html` → Hero Combo VietQR (`249k`, `AIS COMBO2026`, Guardrail #1) → SePay incoming webhook → CLI verified ledger (`~$9.63`) → SHA256-verified `combo-tong-ket-2026-release.zip` + both `.xlsx` formula workbooks. |
| **S02** | `test_tier4_buyer_and_revenue_journeys.py::test_scenario_02_vn_freelancer_scope_estimator_to_pro_apps_via_mb_email` | VN Freelancer: free Scope Estimator & BillCraft Lite → VietQR memos (`AIS SCOPESHIELD`, `AIS BILLCRAFT`) → MB Bank incoming email parse → verified CLI recording (`198k ≈ $7.66`) → both Pro ZIPs & bilingual guides verified. |
| **S03** | `test_tier4_buyer_and_revenue_journeys.py::test_scenario_03_smb_owner_24h_custom_setup_deposit_and_final_payment` | SMB Owner 24h Custom Setup Pro (`890k`): encoded `VIETQR_ACCOUNT_NAME` → `AIS SETUP890` → 50% deposit (`445k`) + 50% balance (`445k`) SePay webhooks → verified `~$34.43` → Intake Kit & Apps Script verified. |
| **S04** | `test_tier4_buyer_and_revenue_journeys.py::test_scenario_04_global_usd_buyer_fallback_then_payhip_kofi_activation` | Global EN Buyer (Phase 1 → Phase 2): unset Payhip/Ko-fi Guardrail #2 fallback (`mailto:` + zero dead links) → activated Payhip & Ko-fi URLs → `$19` Payhip + `$9` Ko-fi webhooks → verified `$28.00`. |
| **S05** | `test_tier4_buyer_and_revenue_journeys.py::test_scenario_05_multi_channel_sprint_reaching_100_usd_verified_goal_gate` | Full `$100` Sprint Gate: unverified `$120` leaves gate OPEN (`verified_usd == 0`) → verified SePay + Ko-fi + Payhip + CLI sales cross `$100.00` → `goal_reached: true` and `main.py --once` respects completion gate. |
| **S06** | `test_tier4_buyer_and_revenue_journeys.py::test_scenario_06_duplicate_outgoing_malformed_and_unauth_webhook_resilience` | Adversarial Payment Stream: `GET /` token non-leakage + unauth `POST /api/revenue` (`401`/`403`) + malformed JSON (`400`) + outgoing SePay (`out`) + 3× identical incoming SePay replay + outgoing MB debit email → ledger counts EXACTLY 1 verified sale. |
| **S07** | `test_tier4_buyer_and_revenue_journeys.py::test_scenario_07_custom_fx_and_white_label_domain_deployment` | White-Label Custom Domain & FX (`26,000`): serve static site → HTTP `200` on all 8 routes (`/`, SEO files, PNG, 3 tools), slash normalization, updated FX, encoded holder name, valid `1200×630` PNG. |
| **S08** | `test_tier4_operator_and_governance_workflows.py::test_scenario_08_zero_secret_autonomous_github_actions_cycle` | 0-Secret GitHub Actions Runner (Guardrail #3): `--once` → `--evaluate-pivots` → `--status` → `--package-all` → `--build-storefront` all exit `0` + workflow parity with `deploy/`. |
| **S09** | `test_tier4_operator_and_governance_workflows.py::test_scenario_09_48h_hypothesis_research_to_pivot_decision_lifecycle` | 48h Research & Pivot Agent Team: `--once --force` → active hypothesis in `--status --json` → `--evaluate-pivots --json` without corrupting ledger, aligned with `KPI_AND_PIVOT_PLAYBOOK.md`. |
| **S10** | `test_tier4_operator_and_governance_workflows.py::test_scenario_10_batch_release_packaging_and_drive_sync_dry_run` | Private Drive Fulfillment Pipeline: `scripts/build_releases.py --json` → 4 verified ZIPs → `main.py --sync-drive --dry-run` (zero live uploads) → `.gitignore` blocks `dist/`. |
| **S11** | `test_tier4_operator_and_governance_workflows.py::test_scenario_11_offline_pro_suite_buyer_unpacking_and_file_protocol_audit` | Offline Buyer Unpacking All 4 Release ZIPs: byte-for-byte SHA256 verification, `node --check`, A4 print CSS, `localStorage`, guides, `.xlsx` OOXML & `.gs` Apps Script syntax. |
| **S12** | `test_tier4_operator_and_governance_workflows.py::test_scenario_12_opportunistic_bounty_scanner_offline_read_only_and_governance_workflow` | Opportunistic Bounty Operator & Governance Workflow (**F9+F26**): seed verified sale → offline `exclude_bins=("gh",)` (`0` CLI calls, exit `0`, valid JSON) → shimmed online scan keeps strictly `<12h` PayPal BountyHub `#501` (`0` mutating `gh` verbs) → uncorrupted `--status`/`--evaluate-pivots` → `BOUNTY_CANDIDATES.md` Coordinator pre-approval & VN platform policy → zero repo mutation. |
| **S13** | `test_tier4_operator_and_governance_workflows.py::test_scenario_13_committed_docs_full_static_http_crawl_and_seo_audit` | Search & Social Crawler on Committed `docs/`: HTTP `robots.txt` → `sitemap.xml` → crawl every `<loc>` (HTTP 200, valid JS, zero unverified holder names, zero dead links) + `1200×630` `og-preview.png` & `favicon.svg`. |
| **S14** | `test_tier4_operator_and_governance_workflows.py::test_scenario_14_repo_wide_security_privacy_and_git_hygiene_audit` | Release Governance Guardian: `.gitignore`, `.env.example`, anonymized `tests/test_orchestrator.py`, verified Gemini model default, ethical `distribution/*.md` & `README.md`. |
| **S15** | `test_tier4_operator_and_governance_workflows.py::test_scenario_15_organic_seo_discovery_sales_funnel_and_opportunity_governance` | Organic Discovery, Sales Funnel & Opportunities Governance (**F24–F27**): local HTTP serve `docs/guides/*.html` → follow CTAs to all 3 free tools → VietQR checkout → Sales Playbook 1-min VietQR SOP + ≥4 `1200×630` PNG/SVG promo cards + Opportunity Radar / Bounty pre-approval / ≥1,400-word Paid Writing / Design Portfolio audit. |

---

## 8. Pass/Fail Semantics & Gate Criteria for `TEST_READY.md`

- **Pass/Fail Semantics**:
  - **Mid-Flight (while M1–M4, M6, M7 are building concurrently)**: Tests targeting not-yet-merged features MUST fail with crisp, requirement-tagged `AssertionError` diagnostics (`[F1]`, `[F14]`, `[Guardrail #1]`, `[F24]`, etc.) — **NEVER** `ERROR` (import/syntax/harness crashes) and **NEVER** `skipped`.
  - **Final M5 Verification Gate**: **100% PASS** sequentially across Tier 1 (74/74) → Tier 2 (74/74) → Tier 3 (32/32) → Tier 4 (15/15) = **195/195 PASS, 0 failures, 0 errors, 0 skipped**.
- **`TEST_READY.md` Publication Criteria**:
  1. `python3 -m py_compile tests/e2e/*.py` exits `0`.
  2. `unittest` discovers all **195** tests across all 4 tiers with `0` load/import errors and `0` skipped tests.
  3. Zero test-harness crashes (`errors=0` across all 4 tiers during pre-merge dry run).
  4. Zero repository mutations (`git status --short` clean outside `tests/e2e/` and `TEST_INFRA.md`).
  5. Independent Challenger & Verification Gate PASS before publishing `TEST_READY.md`.
