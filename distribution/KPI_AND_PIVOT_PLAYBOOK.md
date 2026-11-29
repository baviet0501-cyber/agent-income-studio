# KPI Tracking & 48-Hour Pivot Playbook (2026-11-29 → 2026-12-05)

> **North-Star Sprint Target:** **`$100.00 USD` (`~2,585,000 VND` @ `25,850 VND/USD`)** in **verified** net receipts by **2026-12-05** (`AIS_REVENUE_GOAL_USD=100.0`, `AIS_GOAL_DEADLINE=2026-12-05`).
>
> **Honest Starting Baseline (`2026-11-29`):** **`$0.00` verified revenue (`0 VND`)**, `0` paid orders, `1` active zero-fee payment rail (**MB Bank · STK: `0343814123`**). Completion is gated strictly on `verified_usd >= 100.0` (unverified pledges/intents never count toward goal completion).
>
> **Live Storefront:** https://baviet0501-cyber.github.io/agent-income-studio/

---

## 1. Realistic Unit-Economics Paths to `$100 USD` (`~2,585,000 VND`)

| Path | Exact Order Mix (Canonical Pricing) | Verified Total (VND) | Verified Total (USD @ `25,850`) | Notes |
|---|---|---:|---:|---|
| **Path A (Balanced — Primary)** | `2 × 590,000` (Setup Standard `AIS SETUP590`) + `6 × 249,000` (Hero Combo `AIS COMBO2026`) | `2,674,000 VND` | **`$103.44`** | Hits `$100` purely on instant 0%-fee MB Bank VietQR |
| **Path B (High-Ticket 24h Service)** | `3 × 890,000` (Setup Full Automation `AIS SETUP890`) | `2,670,000 VND` | **`$103.29`** | Highest margin per customer; `50%` deposit (`445k`) unlocks work immediately |
| **Path C (Hybrid Ladder)** | `1 × 890,000` + `1 × 590,000` + `4 × 249,000` + `2 × 99,000` (Single Pro `AIS BILLCRAFT`/`SCOPESHIELD`/`SHOPMARGIN`) | `2,674,000 VND` | **`$103.44`** | Natural upsell ladder (`Free → 99k → 249k → 590k/890k`) |
| **Path D (VN + Global USD Multiplier)** | `1 × 590,000` (`$22.82`) + `2 × 249,000` (`$19.26`) + `1 × $49`–`$79` HN Micro-Service (or `$250–$800` CSS-Tricks/Vultr article) | `1,088,000 VND + $59+` | **`$101.08+`** | Adds Global Wave 2 / Dec 1 HN Double-Launch & paid-writing upside |

---

## 2. Falsifiable Hypotheses (`H1–H4`) & Deterministic 48-Hour Pivot Matrix

Exact thresholds below mirror `orchestrator/storage.py` and `orchestrator/agents.py` (`evaluate_pivots()`):

| ID | Track & Offers | Decision Window | `SCALE` (→ `scaling`) | `KEEP` (→ `active`) | `PIVOT` / `STOP` Trigger | Exact Pivot / Stop Action |
|---|---|---|---|---|---|---|
| **`H1`** | **`vn_bundle`** — Hero Combo `249k` (`AIS COMBO2026`) + 3× Single Pro `99k` | **48h (48 giờ / 48 hours)** | `visits >= 150` AND (`paid_orders >= 2` OR `verified_revenue_vnd >= 498,000`) | `visits >= 150` AND (`checkout_intents >= 10` OR `paid_orders >= 1`) | **PIVOT** if:<br>1. `checkout_intents >= 15` & `paid_orders == 0` (`visits >= 150` or `elapsed >= 48h`); OR<br>2. `elapsed >= 24h` & `visits < 50` & `paid_orders == 0`; OR<br>3. `elapsed >= 48h` & `paid_orders == 0` & `verified_revenue_vnd < 498,000` | - **Hook fail (`<50` visits at 24h):** Pivot lead magnet to 2026 5-Bracket PIT / Tết 2027 Quotation Kit.<br>- **Checkout friction (`>=15` intents, `0` paid):** Enable SePay instant verification + add 60s product walkthrough + test `149,000 VND` intro Combo price. |
| **`H2`** | **`vn_service_24h`** — 24h Custom Branded Setup `590k` (`AIS SETUP590`, deposit `295k`) & `890k` (`AIS SETUP890`, deposit `445k`) | **48h (48 giờ / 48 hours)** | `inquiries >= 3` AND (`paid_orders >= 1` OR `verified_revenue_vnd >= 295,000`) | `inquiries >= 3` OR `paid_orders >= 1` OR `verified_revenue_vnd >= 295,000` | **PIVOT** if:<br>1. `inquiries == 0` AND (`outreach_sent >= 5` OR `elapsed >= 48h`); OR<br>2. `elapsed >= 48h` & `paid_orders == 0` & `verified_revenue_vnd < 295,000` & `inquiries < 3` | Pivot micro-service offer to sharper **`399,000 VND` 24h Excel/Google Sheets Fix** or **`690,000 VND` VietQR + SePay Static Landing Page Setup** across Zalo/FB/vLance/Fastlance. |
| **`H3`** | **`global_usd`** — Global EN Storefront (`$9`/`$19`/`$49`/`$79`) via Payhip Free / Ko-fi (PayPal) + HN Double-Launch | **36h** | `visits >= 200` AND `paid_orders >= 1` AND `verified_revenue_usd >= $15.00` | `verified_revenue_usd >= $15.00` OR (`visits >= 200` & `elapsed < 36h`) | **STOP** (`stopped`) if `elapsed >= 36h` AND (`visits < 50` OR `paid_orders == 0` OR `verified_revenue_usd < $15.00`) | Hard **STOP** Global USD product track for the `2026-12-05` sprint; reallocate 100% effort to the highest-converting Vietnam track (`H1` / `H2`). |
| **`H4`** | **`oss_bounty`** — Strictly filtered `<12h`, `0`-PR, `<3`-comment PayPal BountyHub issues | **24h** | *(No SCALE; capped `<=15%` effort)* | `bounty_matches >= 1` AND `maintainer_responsive == True` | **STOP** (`stopped`) if `elapsed >= 24h` AND (`bounty_matches == 0` OR `maintainer_responsive == False`) | Hard **STOP** OSS bounty hunting for the `2026-12-05` sprint *(live `2026-11-29` scan confirmed `0` passing candidates in [BOUNTY_CANDIDATES.md](../opportunities/BOUNTY_CANDIDATES.md))*. |

---

## 3. Exact Operator CLI & Dashboard KPI Command Reference

All commands run with Python 3.12 stdlib only (`$0` cost, zero third-party dependencies, `0` secrets required for offline execution):

```bash
# 1. Check live sprint status, honest verified revenue, days left to 2026-12-05 & active H1-H4 hypotheses
python3 main.py --status --json

# 2. Run one full 5-sub-agent orchestration cycle (respects $100 goal, 2026-12-05 deadline & daily cap)
python3 main.py --once
# Optional forced run for a specific offer slug:
python3 main.py --once --force --niche combo-tong-ket-2026

# 3. Evaluate deterministic 48h / 36h / 24h pivot rules across H1-H4
python3 main.py --evaluate-pivots --json

# 4. Scan Gmail (baviet0502@gmail.com) for incoming MB Bank credit alerts (ALWAYS dry-run first; Drafts-only!)
python3 main.py --sync-orders --dry-run
python3 main.py --sync-orders --max 20

# 5. Record a real verified VietQR bank transfer manually into SQLite
python3 main.py --record-sale-vnd 249000 \
  --product combo-tong-ket-2026 \
  --buyer "buyer@example.com" \
  --ref "MB-FT263330001" \
  --verified

# 6. Daily 30-second read-only BountyHub scan (strictly <12h, 0-PR, <3 comments, PayPal)
python3 main.py --scan-bounties --json

# 7. Rebuild deterministic SHA256 release ZIPs in gitignored dist/ & rebuild GitHub Pages docs/
python3 main.py --package-all
python3 main.py --build-storefront --output-dir docs

# 8. Dry-run private Google Drive release sync (folder ID 14SU6Vtf4jQWEG_U0kiFePG7_d6h9izmR)
python3 main.py --sync-drive --folder-id 14SU6Vtf4jQWEG_U0kiFePG7_d6h9izmR --dry-run

# 9. Start local KPI Dashboard & Verified Webhooks (/webhooks/sepay, /webhooks/payhip, /webhooks/kofi)
python3 main.py --dashboard --port 8765
```

### Logging Real Funnel KPIs into SQLite via Dashboard API
Export privacy-safe local funnel counts from `https://baviet0501-cyber.github.io/agent-income-studio/?stats=1` (`localStorage["ais_funnel_v1"]`, zero external trackers) and submit snapshots before evaluating 48-hour pivots:

```bash
# Record H1 funnel metrics into SQLite via local Dashboard API (set AIS_DASHBOARD_TOKEN if configured)
curl -sS -X POST http://127.0.0.1:8765/api/hypotheses/kpi \
  -H "Content-Type: application/json" \
  -d '{
    "hypothesis_id": "H1",
    "visits": 165,
    "tool_uses": 74,
    "checkout_intents": 14,
    "paid_orders": 1,
    "verified_revenue_vnd": 249000,
    "elapsed_hours": 48.0
  }'

# Trigger deterministic pivot evaluation over updated SQLite KPIs
curl -sS -X POST http://127.0.0.1:8765/api/pivots/evaluate
```

---

## 4. Daily Operating Runbook (`2026-11-29` → `2026-12-05`)

| Day & Date | Focus & Mandatory Decision Gates | Exact Checklist | Linked Playbook |
|---|---|---|---|
| **Day 1 — Sun 2026-11-29** | Baseline + Wave 1A Warm Launch | - Verify live Pages HTTP 200 on all 11 URLs (`/`, 3 `/tools/`, 3 `/guides/`, `og-preview.png`, `favicon.svg`, `robots.txt`, `sitemap.xml`)<br>- Post Zalo, LinkedIn, Threads A<br>- Publish 2 service packages on vLance `/goi-dich-vu/` & Fastlance<br>- Submit Pitch #1 (CSS-Tricks `$250`) & Pitch #2 (Vultr `$400–$800`) manually after reviewing Gmail Drafts | [VN_LAUNCH_KIT.md](./VN_LAUNCH_KIT.md), [VLANCE_PROPOSAL_KIT.md](./VLANCE_PROPOSAL_KIT.md), [GLOBAL_LAUNCH_KIT.md](./GLOBAL_LAUNCH_KIT.md) |
| **Day 2 — Mon 2026-11-30** | Wave 1B Peak VN Communities + **24h `H4` Gate** | - Morning peak posts: FB Shopee/TikTok, FB HKD/Tax 2026, Voz<br>- Send 3–5 prototype-led vLance/Fastlance bids<br>- Run `python3 main.py --scan-bounties --json` → if `0` matches at 24h, **`STOP H4`**<br>- Check H1 24h visits (`<50` visits triggers early hook adjustment) | [VN_LAUNCH_KIT.md](./VN_LAUNCH_KIT.md), [BOUNTY_CANDIDATES.md](../opportunities/BOUNTY_CANDIDATES.md) |
| **Day 3 — Tue 2026-12-01** | **48-Hour Pivot Gate #1 (`H1`/`H2`)** + **23:00 ICT HN Double-Launch** | - Post FB Freelancer VN, J2TEAM, TinhTe, Threads B<br>- Record 48h KPIs and run `python3 main.py --evaluate-pivots --json` (`48 hours` gate for `H1` & `H2`)<br>- **`23:00–23:02 ICT` (`16:00–16:02 UTC`):** Post both Hacker News monthly threads (`Ask HN: Freelancer?` & `Who wants to be hired?`) following Nov 16 OPSEC rules | [GLOBAL_LAUNCH_KIT.md](./GLOBAL_LAUNCH_KIT.md), [VN_LAUNCH_KIT.md](./VN_LAUNCH_KIT.md) |
| **Day 4 — Wed 2026-12-02** | **36h `H3` Global Gate** + Follow-Up & Delivery | - Publish Viblo.asia technical article<br>- Run 36h evaluation on `H3` (`STOP` global product push if `<$15` USD verified / `0` paid orders; keep answering active HN micro-service DMs)<br>- Reply 100% to Day 1–3 comments & send 48h buyer check-in (`DRAFT-05`) | [SALES_PLAYBOOK.md](../marketing/SALES_PLAYBOOK.md), [GMAIL_SALES_DRAFTS.md](../marketing/GMAIL_SALES_DRAFTS.md) |
| **Day 5 — Thu 2026-12-03** | **48-Hour Pivot Gate #2 (`H1`/`H2`)** + Scale Winner | - Run `python3 main.py --evaluate-pivots --json` at the second 48h gate<br>- Execute `SCALE` on winning offer/channel OR ship the exact H1 (`149k` intro test + 60s video) / H2 (`399k` Excel Fix / `690k` VietQR Landing Page) pivot<br>- Pitch 7-day credit upsell (`99k → 249k` pay `150k`; `249k → 590k/890k` full `249k` credit) | [SALES_PLAYBOOK.md](../marketing/SALES_PLAYBOOK.md), [OPPORTUNITY_RADAR.md](../opportunities/OPPORTUNITY_RADAR.md) |
| **Day 6 — Fri–Sat 2026-12-04 → 2026-12-05** | Final Delivery, Order Reconciliation & Sprint Close | - Complete & deliver all open 24h custom setups (`50%` balance collection)<br>- Run `python3 main.py --sync-orders --dry-run` & verify every MB Bank credit matches SQLite<br>- Run final `python3 main.py --status --json` for honest `$100` sprint closeout | [DEPLOY_24_7_ZERO_COST.md](../deploy/DEPLOY_24_7_ZERO_COST.md), [README.md](../README.md) |

---

## 5. Private Google Drive & Gmail Drafts Handoff SOP

1. **Private Google Drive Vault (`14SU6Vtf4jQWEG_U0kiFePG7_d6h9izmR`):**
   - Stores all 4 paid Pro release ZIPs (`billcraft-pro-release.zip`, `freelance-scope-shield-kit-release.zip`, `smallshop-profit-margin-calc-release.zip`, `combo-tong-ket-2026-release.zip`), both live-formula `.xlsx` workbooks, promo PNG cards, paid-writing manuscripts, portfolio HTML, and launch playbooks.
   - Audit privacy regularly with `gdrive readonly audit-permissions 14SU6Vtf4jQWEG_U0kiFePG7_d6h9izmR` (default baseline MUST remain `"No shared files found."`).
   - Grant per-buyer access **ONLY** after verified MB Bank receipt (`MB Bank · STK: 0343814123`; buyer confirms recipient name inside their banking app) using individual user permissions (`gdrive mutate share <FILE_ID> --email <buyer> --role reader --notify=false`). Never expose paid ZIPs in public GitHub Releases or public git history (`dist/` stays gitignored).
2. **Gmail Drafts-Only Operations (`baviet0502@gmail.com`):**
   - All 7 sales/delivery/support templates (`DRAFT-01`–`DRAFT-07` in [../marketing/GMAIL_SALES_DRAFTS.md](../marketing/GMAIL_SALES_DRAFTS.md)) and 4 top paid-writing pitch drafts (CSS-Tricks, Vultr, Simple Talk backup, Civo) are stored strictly as **Gmail Drafts** prefixed `[DRAFT — REVIEW BEFORE SENDING]`.
   - Zero unsolicited outbound emails are ever sent automatically. Every outbound email requires human review and manual send.
3. **Autonomous 0-Secret GitHub Actions Through `2026-12-05`:**
   - `.github/workflows/scheduled-cycle.yml` runs twice daily (`02:00` & `14:00 UTC`) + `workflow_dispatch` with `0` secrets configured, caches `data/studio.db`, validates unit tests + storefront/release builds, executes `--once`, `--evaluate-pivots --json`, and `--status --json`, and halts automatically once `verified_usd >= $100.0` or after `2026-12-05`. See [../deploy/DEPLOY_24_7_ZERO_COST.md](../deploy/DEPLOY_24_7_ZERO_COST.md).

---

## 6. Mandatory Vietnam 2026 Tax Estimation Disclaimer

> **Lưu ý quan trọng (Tax Estimation Disclaimer):** Tất cả số liệu tính thuế Hộ kinh doanh 2026 (ngưỡng 1 tỷ đồng NĐ 68/141/2026, sổ S1a/S2a-HKD TT 152/2025, hoàn thuế sàn 1,5% NĐ 117/2025, giảm 30% TNCN NQ 43/2026) và thuế TNCN 5 bậc (Luật 109/2025/QH15) trong hệ thống **chỉ mang tính ước tính tham khảo, không thay thế tư vấn thuế hay pháp lý** (*reference estimation only, not legal/tax advice*). Luôn kiểm tra và kê khai chính thức trên **`https://thuedientu.gdt.gov.vn`**, **`eTax Mobile`**, hoặc tham vấn chuyên gia thuế có chứng chỉ hành nghề.
