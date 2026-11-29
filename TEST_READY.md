# E2E Test Suite Ready Signal (`TEST_READY.md`)

- **Track**: E2E Testing Track (`sub_orch_e2e`) — **READY FOR FINAL MILESTONE (M5) SEQUENTIAL VERIFICATION**
- **Published At**: `2026-11-29T21:09Z` (published strictly AFTER unanimous 5/5 Verification Gate PASS: 2 Reviewers `APPROVE` + 2 Challengers `CONFIRMED` + Forensic Auditor `CLEAN`)
- **Architecture & Detailed Spec**: [`TEST_INFRA.md`](./TEST_INFRA.md)
- **Authoritative Requirements Basis**: `.agents/teamwork/ORIGINAL_REQUEST.md` (initial request + all 3 Coordinator follow-ups through `2026-11-29T18:56:39Z`) & `PROJECT.md` (**F1–F21**, **F24–F27**, Interface Contracts **§1–§5**).

---

## 1. Exact Test Runner Commands (Sequential Tier 1 → Tier 2 → Tier 3 → Tier 4 & Full Suite)

Run from repository root (`/home/antigravity/baviet0501-cyber/agent-income-studio`):

```bash
# Pre-flight syntax & zero-bytecode-pollution check (expected exit code: 0)
PYTHONDONTWRITEBYTECODE=1 python3 -B -m py_compile tests/e2e/*.py

# Tier 1 — Feature Coverage: Happy Paths (74 tests; M5 expected exit code: 0)
PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover -s tests/e2e -p "test_tier1*.py" -v

# Tier 2 — Boundary, Negative, Edge & Guardrail Cases (74 tests; M5 expected exit code: 0)
PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover -s tests/e2e -p "test_tier2*.py" -v

# Tier 3 — Cross-Feature Combinations (32 tests; M5 expected exit code: 0)
PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover -s tests/e2e -p "test_tier3*.py" -v

# Tier 4 — Real-World End-to-End Application Scenarios S01–S15 (15 scenarios; M5 expected exit code: 0)
PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover -s tests/e2e -p "test_tier4*.py" -v

# Full 4-Tier E2E Suite (195 tests; M5 expected exit code: 0)
PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover -s tests/e2e -p "test_tier*.py" -v
```

- **Expected Exit Code at Final Milestone (M5) Gate**: **`0`** on EVERY command above (`195/195 PASS`, `0 failures`, `0 errors`, `0 skipped`, `0` repository mutations).
- **Portability & Isolation**: Non-browser tests use 100% Python 3.12 stdlib + `node --check`; browser tests use singleton headless Chromium/Chrome (`_browser.py`) with 100% offline route blocking; every test isolates `data/`, `dist/`, `docs/`, `HOME`, and `PATH` (`safe_bin` + exit-`99` tripwire shims shadowing `gmail`/`gdrive`/`gh`) so zero live external mutations or repo mutations ever occur.

---

## 2. Verified Coverage Summary Table

All counts below were independently verified via `unittest.TestLoader().discover("tests/e2e", ...)` and AST audit across all 29 Python modules (`24` test modules + `5` shared harness modules) with **`LOAD_ERRORS: 0`**, **`errors=0`**, and **`skipped=0`**:

| Tier | Pattern | Modules | Verified Test Count | Pre-Merge Gate Baseline (`2026-11-29T21:06Z`) | M5 Final Target |
|---|---|---:|---:|---|---|
| **Tier 1** — Feature Coverage | `test_tier1*.py` | 9 | **74** | `66 PASS`, `8` genuine M1/M2/M4 `FAIL`, `0 ERROR`, `0 SKIP` | **74 / 74 PASS** (`rc=0`) |
| **Tier 2** — Boundary & Corner Cases | `test_tier2*.py` | 9 | **74** | `69 PASS`, `5` genuine M2/M4 `FAIL`, `0 ERROR`, `0 SKIP` | **74 / 74 PASS** (`rc=0`) |
| **Tier 3** — Cross-Feature Combinations | `test_tier3*.py` | 4 | **32** | `30 PASS`, `2` genuine M4 `FAIL`, `0 ERROR`, `0 SKIP` | **32 / 32 PASS** (`rc=0`) |
| **Tier 4** — Real-World E2E Scenarios (`S01–S15`) | `test_tier4*.py` | 2 | **15** | `12 PASS`, `3` genuine M1/M4 `FAIL`, `0 ERROR`, `0 SKIP` | **15 / 15 PASS** (`rc=0`) |
| **Shared Harness** (`__init__`, `_helpers`, `_ooxml`, `_math_oracle`, `_browser`) | `_*.py` | 5 | 0 | `29/29` compile OK, `0` AST duplicates across `18,915` pairs | Clean |
| **GRAND TOTAL** | `test_tier*.py` | **24** (+5 harness) | **195** (`>=150`) | **`177 PASS`, `18` genuine M1/M2/M4 `FAIL`, `0 ERROR`, `0 SKIP`** | **195 / 195 PASS** (`rc=0`) |

---

## 3. Complete Feature & Guardrail Checklist (`F1–F21` & `F24–F27` × Tiers 1–4)

| ID | Feature / Guardrail | Tier 1 | Tier 2 | Tier 3 | Tier 4 | Status |
|---|---|---|---|---|---|---|
| **F1** | `$100` Goal, `2026-12-05` Deadline & Verified-Only Revenue Gate | `test_tier1_cli_core.py` | `test_tier2_cli_core.py`, `test_tier2_ci_hygiene_docs.py` | `test_tier3_cli_webhooks_ledger.py` | `S05`, `S08` | Covered |
| **F2** | Live Market Research, Hypothesis & 48h Pivot Engine | `test_tier1_cli_core.py` | `test_tier2_cli_core.py` | `test_tier3_cli_webhooks_ledger.py` | `S08`, `S09` | Covered |
| **F3** | Fixed `LLMClient` (Supported Gemini Model, Thought Filtering & Error Logging) | `test_tier1_cli_core.py` | `test_tier2_cli_core.py` | `test_tier3_cli_webhooks_ledger.py` | `S08`, `S14` | Covered |
| **F4** | Product-Accurate `DistributionDraftAgent` | `test_tier1_cli_core.py` | `test_tier2_cli_core.py` | `test_tier3_catalog_storefront_parser.py` | `S08` | Covered |
| **F5** | Rigorous `QualityAuditAgent` (Anti-Stub & Anti-Hype) | `test_tier1_cli_core.py` | `test_tier2_cli_core.py` | `test_tier3_catalog_storefront_parser.py` | `S08` | Covered |
| **F6** | Fixed `ProductBuilderAgent` Packaging & Manifest SHA256 | `test_tier1_webhooks_integrations.py`, `test_tier1_cli_core.py` | `test_tier2_webhooks_integrations.py` | `test_tier3_catalog_storefront_parser.py` | `S10`, `S11` | Covered |
| **F7** | Wired Gmail/Drive Sync & `parse_mb_bank_credit_text` (6 New + 5 Legacy Memos) | `test_tier1_webhooks_integrations.py` | `test_tier2_webhooks_integrations.py` | `test_tier3_catalog_storefront_parser.py`, `test_tier3_cli_webhooks_ledger.py` | `S02`, `S06`, `S10` | Covered |
| **F8** | Upgraded Dashboard Auth & Ko-fi / Payhip / SePay Webhooks | `test_tier1_webhooks_integrations.py` | `test_tier2_webhooks_integrations.py` | `test_tier3_cli_webhooks_ledger.py` | `S01`, `S03`, `S04`, `S05`, `S06` | Covered |
| **F9** | Strict Opportunistic `<12h` PayPal BountyHub Scanner | `test_tier1_cli_core.py` | `test_tier2_cli_core.py` | `test_tier3_cli_webhooks_ledger.py` | `S12` | Covered |
| **F10** | Fixed CI/CD Workflow, `.gitignore` & Anonymized Fixtures | `test_tier1_ci_hygiene_docs.py` | `test_tier2_ci_hygiene_docs.py` | `test_tier3_cli_webhooks_ledger.py` | `S08`, `S10`, `S14` | Covered |
| **F11** | BillCraft Pro v2.0 (VI/EN, `docNo`, A4 Print, Offline EMVCo VietQR, Safe CSV) | `test_tier1_billcraft_pro.py` | `test_tier2_billcraft_pro.py` | `test_tier3_products_math_ux.py`, `test_tier3_catalog_storefront_parser.py` | `S02`, `S11` | Covered |
| **F12** | Freelance Scope Shield Pro (Milestones, CR Fee, IP/Kill-Fee, `file://` Copy) | `test_tier1_scope_shield_pro.py` | `test_tier2_scope_shield_pro.py` | `test_tier3_products_math_ux.py`, `test_tier3_catalog_storefront_parser.py` | `S02`, `S11` | Covered |
| **F13** | ShopMargin & HKD Tax Pro 2026 (18%–28%+ Fees, ROAS, 1B/3B/10B HKD, 5-Bracket PIT) | `test_tier1_shopmargin_hkd_pro.py` | `test_tier2_shopmargin_hkd_pro.py` | `test_tier3_products_math_ux.py`, `test_tier3_catalog_storefront_parser.py` | `S01`, `S11` | Covered |
| **F14** | Flagship Combo Tổng Kết 2026 & Tết 2027 (OOXML `.xlsx` Formulas, Apps Script, Intake) | `test_tier1_combo_and_packager.py` | `test_tier2_combo_and_packager.py` | `test_tier3_products_math_ux.py`, `test_tier3_catalog_storefront_parser.py` | `S01`, `S03`, `S11` | Covered |
| **F15** | Deterministic Batch Release Packager (`scripts/build_releases.py`) | `test_tier1_combo_and_packager.py`, `test_tier1_cli_core.py` | `test_tier2_combo_and_packager.py` | `test_tier3_catalog_storefront_parser.py`, `test_tier3_products_math_ux.py` | `S01`, `S02`, `S10`, `S11` | Covered |
| **F16** | Value-First Bilingual Storefront Builder (`scripts/build_storefront.py` → `docs/`) | `test_tier1_storefront_tools_vietqr_seo.py`, `test_tier1_cli_core.py` | `test_tier2_storefront_guardrails_seo.py` | `test_tier3_catalog_storefront_parser.py`, `test_tier3_cli_webhooks_ledger.py` | `S01`, `S04`, `S07`, `S08`, `S13` | Covered |
| **F17** | Live Free Interactive Browser Tools (`docs/tools/*`) | `test_tier1_storefront_tools_vietqr_seo.py` | `test_tier2_storefront_guardrails_seo.py` | `test_tier3_catalog_storefront_parser.py`, `test_tier3_products_math_ux.py` | `S01`, `S02`, `S07`, `S13`, `S15` | Covered |
| **F18** | Mobile-First VietQR Checkout UX (Aspect Ratio, URL-Encoded Name, Copy/Zalo/Mailto) | `test_tier1_storefront_tools_vietqr_seo.py` | `test_tier2_storefront_guardrails_seo.py`, `test_tier2_webhooks_integrations.py` | `test_tier3_catalog_storefront_parser.py` | `S01`, `S02`, `S03`, `S07`, `S13`, `S15` | Covered |
| **F19** | SEO, 1200×630 OG PNG, JSON-LD, Favicon, Sitemap & Robots | `test_tier1_storefront_tools_vietqr_seo.py` | `test_tier2_storefront_guardrails_seo.py` | `test_tier3_marketing_opportunities_alignment.py` | `S07`, `S13`, `S15` | Covered |
| **F20** | Ethical Launch Kits, 48h Pivot Runbook & Bilingual `README.md` | `test_tier1_ci_hygiene_docs.py` | `test_tier2_ci_hygiene_docs.py` | `test_tier3_catalog_storefront_parser.py` | `S09`, `S14` | Covered |
| **F21** | Live External Sync Offline-Testable Artifacts & Repo Hygiene | `test_tier1_ci_hygiene_docs.py` | `test_tier2_storefront_guardrails_seo.py` | `test_tier3_cli_webhooks_ledger.py` | `S08`, `S10`, `S13`, `S14` | Covered |
| **F24** | 3 Organic SEO Guides (`marketing/seo_guides/` → `docs/guides/` + `sitemap.xml`, `Article`+`FAQPage`) | `test_tier1_marketing_and_opportunities.py` | `test_tier2_marketing_and_opportunities.py` | `test_tier3_marketing_opportunities_alignment.py` | `S15` | Covered |
| **F25** | Multi-Channel Sales/Marketing Kit, Playbook & 4 `1200×630` PNG/SVG Promo Cards | `test_tier1_marketing_and_opportunities.py` | `test_tier2_marketing_and_opportunities.py` | `test_tier3_marketing_opportunities_alignment.py` | `S15` | Covered |
| **F26** | Live Opportunity Radar & Strict VN-Payable Bounty Candidates | `test_tier1_marketing_and_opportunities.py` | `test_tier2_marketing_and_opportunities.py` | `test_tier3_marketing_opportunities_alignment.py` | `S12`, `S15` | Covered |
| **F27** | Paid Writing (`>=1,400` words), Freelance Pitches & Design Micro-Service Portfolio | `test_tier1_marketing_and_opportunities.py` | `test_tier2_marketing_and_opportunities.py` | `test_tier3_marketing_opportunities_alignment.py` | `S15` | Covered |
| **G1–G5** | All 5 Coordinator Guardrails + Ethical/Anti-Spam Invariants | Tiers 1–4 | Tiers 1–4 | Tiers 1–4 | `S01`, `S03`, `S04`, `S07`, `S08`, `S10`, `S12–S15` | Covered |

---

## 4. Real Pre-Merge SUT Gaps Already Surfaced for M1/M2/M4/M5

At Gate PASS (`2026-11-29T21:06Z`), **177/195 tests already pass** against concurrent M1/M2/M3/M6/M7 progress. All **18 remaining failures** are verified genuine implementation/integration items (zero E2E test-side defects) ready for M4 integration and M5 closure:

1. **M1 Core Gaps (3 failures)**:
   - `test_t1_03` & `S14`: `[F3/Guardrail #5]` `orchestrator/config.py` / `.env.example` still default `GEMINI_MODEL` to `'gemini-3.8-flash'` instead of a verified supported Google AI Studio model ID (e.g., `gemini-2.5-flash`).
   - `test_t1_ci_02`: `[F10]` `.github/workflows/scheduled-cycle.yml` (and `deploy/github-actions-cycle.yml`) lacks storefront/release build validation.
2. **M2 Pro-App UX & Security Defects (5 failures)**:
   - `test_t1_bc_07` (`BillCraft Pro`, `scrollWidth=494 > 377`), `test_t1_ss_07` (`Scope Shield Pro`, `scrollWidth=574 > 377`), `test_t1_sm_08` (`ShopMargin Pro` HKD tab, `scrollWidth=459 > 377`): mobile horizontal overflow at `375×812`.
   - `test_t2_bc_04` (`BillCraft Pro`, `'=CMD|...'`) & `test_t2_sm_10` (`ShopMargin Pro`, `'=SUM(A1:A5)'`): CSV export does not neutralize formula-injection prefixes (`=`, `+`, `-`, `@`).
3. **M4 Integration Deliverables (10 failures — M4 not yet executed)**:
   - `distribution/*.md` launch kits & 48h pivot playbook (`test_t1_ci_04`, `test_t2_ci_01`, `test_t3_06`, `S09`).
   - Upgraded bilingual `README.md` (`test_t1_ci_05`).
   - Integration of `marketing/seo_guides/` into `docs/guides/` + `docs/sitemap.xml` (`test_t1_mo_01`, `test_t2_mo_04`, `test_t2_mo_05`, `test_t3_mo_02`, `S15`).
