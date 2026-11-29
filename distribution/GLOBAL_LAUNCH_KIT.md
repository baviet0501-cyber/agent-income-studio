# Global Wave 2 USD Launch, HN Double-Launch & Paid Writing Kit (2026-11-29 → 2026-12-05)

> **Role in the `$100` Sprint (`2026-11-29 → 2026-12-05`):** Secondary international USD engine (**`H3` — 36-hour kill gate**) paired with high-leverage **Paid Technical Writing (`$150–$800` PayPal)** and **Tue Dec 1, 2026 Hacker News Double-Launch** micro-services.
>
> **Honest Verified Baseline (`2026-11-29`):** `$0.00` verified revenue; `0` active USD checkout accounts yet (Payhip/Ko-fi slots are env-configurable with a zero-broken-UI `mailto:baviet0502@gmail.com` fallback live today).
> **Live EN Storefront:** https://baviet0501-cyber.github.io/agent-income-studio/?lang=en

---

## 1. Vietnam-Accessible USD Payment Rail Strategy (Verified `2026-11-29`)

### 1.1 Recommended Instant Rails (Activate Only When Ready)
| Payment Rail | Fee Structure | Vietnam Payout Reality | Activation in Storefront |
|---|---|---|---|
| **Payhip Free** | `5%` + PayPal fee (`$0/mo` fixed) | Instant settlement to Vietnam PayPal (`$0` payout floor); handles Custom Digital Orders & EU/UK VAT automatically | Set `PAYHIP_STORE_URL` + `PAYHIP_WEBHOOK_SECRET` in `.env` and rebuild `docs/` |
| **Ko-fi Shop / Commissions** | `5%` + PayPal fee (`$0/mo` free tier) | Instant settlement directly to Vietnam PayPal; zero monthly fee | Set `KOFI_PAGE_URL` + `KOFI_VERIFICATION_TOKEN` in `.env` and rebuild `docs/` |
| **Direct PayPal Invoice / Wise** | Standard PayPal / Wise transfer fee | Straight to local Vietnam bank account; ideal for `$29–$99` custom micro-services (50% deposit upfront) | Already active via `DRAFT-06-INTL-USD-INVOICE-RESPONSE` in [../marketing/GMAIL_SALES_DRAFTS.md](../marketing/GMAIL_SALES_DRAFTS.md) |

### 1.2 Explicitly Rejected Rails (Avoid Wasting Sprint Hours)
- **Lemon Squeezy:** **Closed on Nov 16, 2026** (do not attempt onboarding).
- **Stripe Standard:** **Vietnam is not supported** for direct standard merchant payouts.
- **Gumroad:** **`$100` minimum payout floor** traps early `$9–$19` digital sales inside the sprint window.
- **Contra Free for `$29–$99` gigs:** Flat **`$15` minimum fee** on `$1–$499` projects destroys `15%–52%` of margin — use Contra **ONLY** if scoping `$300+` engagements.
- **Upwork / Fiverr:** Paid Connects + `5–14` day escrow clearing miss the Dec 5 deadline.

### 1.3 Zero-Broken-UI Fallback & Canonical Global USD vs. VN Domestic Pricing
When `PAYHIP_STORE_URL` and `KOFI_PAGE_URL` are unset, every offer card on https://baviet0501-cyber.github.io/agent-income-studio/?lang=en renders a clean, working **`Request $<N> USD Invoice via Email`** button (`mailto:baviet0502@gmail.com`) alongside domestic VietQR (`MB Bank · STK: 0343814123` — buyers verify recipient name directly in their banking app).

| Offer Slug | Global USD Price | Domestic VN Price (`25,850 VND/USD`) | Scope Highlights |
|---|---:|---:|---|
| `billcraft-pro` | **`$9`** | `99,000 VND` (`~$3.80`) | White-label offline A4 invoice/quote HTML app, custom logo, offline EMVCo QR |
| `freelance-scope-shield-kit` | **`$9`** | `99,000 VND` (`~$3.80`) | Offline bilingual SOW generator + **2 standalone `.md` contract templates (`contract-vi.md` & `contract-en.md`, each with Appendix A Change Order)** |
| `smallshop-profit-margin-calc` | **`$9`** | `99,000 VND` (`~$3.80`) | Multi-SKU e-commerce net-margin & reverse-pricing offline HTML app + 2026 HKD/PIT calculators |
| `combo-tong-ket-2026` | **`$19`** | `249,000 VND` (`~$9.60`) | All 3 Pro HTML apps + 2 pure-Python formula `.xlsx` workbooks + Google Apps Script PDF→Drive→Gmail |
| `setup-may-do-24h` | **`$49`** | `590,000 VND` (`~$22.80`) | Complete bundle + 24h custom branded setup (50% deposit upfront) |
| `setup-automation-24h` | **`$79`** | `890,000 VND` (`~$34.40`) | Full 24h setup + custom GitHub Pages storefront + Apps Script PDF→Drive→Gmail pipeline (50% deposit) |

---

## 2. Global Wave 2 Community Launch Matrix (Tied to `H3` 36-Hour Gate)

All verified, non-spammy English launch posts are ready in [../marketing/CHANNEL_LAUNCH_COPY.md](../marketing/CHANNEL_LAUNCH_COPY.md) (§3):

| Channel | Copy Reference | Visual Asset | Timing & Compliance Notes |
|---|---|---|---|
| **Show HN** | `§3.3` in [CHANNEL_LAUNCH_COPY.md](../marketing/CHANNEL_LAUNCH_COPY.md) (`75`-char title `<=80` + Maker Comment) | Live interactive tools URL | Launch **Mon Nov 30 or Tue Dec 1 (`14:00–16:00 UTC`)**; lead strictly with the free zero-login local-first tools & zero-dependency Python 3.12 architecture. |
| **X / Twitter** | `§3.1` in [CHANNEL_LAUNCH_COPY.md](../marketing/CHANNEL_LAUNCH_COPY.md) (5-tweet thread, all `<=280` chars) | [card_billcraft_scope.png](../marketing/assets/card_billcraft_scope.png), [card_combo_2026.png](../marketing/assets/card_combo_2026.png) | Share transparent build-in-public architecture + direct links to `tools/billcraft-lite.html` and `tools/scope-estimator.html`. |
| **Reddit (`r/SideProject`, `r/freelance`)** | `§3.2` in [CHANNEL_LAUNCH_COPY.md](../marketing/CHANNEL_LAUNCH_COPY.md) | Live free tool screenshots | Perform a mandatory **30-second human sidebar rule check** before posting; keep zero aggressive sales CTA. |
| **Product Hunt** | `§3.4` in [CHANNEL_LAUNCH_COPY.md](../marketing/CHANNEL_LAUNCH_COPY.md) (`58`-char tagline `<=60` + 3 Key Features + Maker Comment) | `docs/og-preview.png` + promo cards | Launch at `00:01 PT` only if Payhip/Ko-fi USD checkout is already live. |
| **Dev.to (Optional Technical Cross-Post)** | Technical summary of offline `@page` print CSS & stdlib OOXML `.xlsx` | Live demo link | Canonical URL pointing to GitHub repo / storefront; value-first developer tutorial. |

- **Strict `H3` 36-Hour Kill Gate (`orchestrator/agents.py`):** Once Wave 2 launches, `H3` must hit **`visits >= 200` AND `paid_orders >= 1` AND `verified_revenue_usd >= $15.00`** within **36 hours**. If `elapsed >= 36h` and `visits < 50` OR `paid_orders == 0` OR `verified_revenue_usd < $15.00`, **`H3` hard-STOPS** and 100% of remaining sprint hours return to the highest-converting Vietnam track (see [./KPI_AND_PIVOT_PLAYBOOK.md](./KPI_AND_PIVOT_PLAYBOOK.md)).

---

## 3. High-Velocity Micro-Services: Tue Dec 1, 2026 HN Double-Launch

Full ready-to-paste templates, 4 fixed-scope `$29–$99` offers, and the 5-line async qualification script live in [../opportunities/freelance-pitches/GLOBAL_MICROSERVICE_PITCHES.md](../opportunities/freelance-pitches/GLOBAL_MICROSERVICE_PITCHES.md) paired with the live interactive portfolio [../opportunities/freelance-pitches/DESIGN_MICROSERVICE_PORTFOLIO.html](../opportunities/freelance-pitches/DESIGN_MICROSERVICE_PORTFOLIO.html).

1. **Exact Launch Window:** **Tuesday, December 1, 2026 at `16:00–16:02 UTC` (`23:00–23:02 ICT`)** — post within the first 5 minutes on both official monthly `whoishiring` threads:
   - **`Ask HN: Freelancer? Seeking freelancer? (December 2026)`** *(only ~22 comments in Nov 2026 — exceptionally high visibility)*
   - **`Ask HN: Who wants to be hired? (December 2026)`**
2. **4 Fixed-Scope USD Offers (`$29–$99`, 24h Turnaround, 50% Upfront via PayPal/Wise/Payhip):**
   - `$29` — Single-File Offline HTML/CSS/JS Calculator or A4 Print Invoice App
   - `$49` — Static Payment/Checkout Landing Page (zero hosting cost on GitHub Pages)
   - `$59` — Google Sheets + Apps Script Automated PDF Invoice → Drive → Gmail Pipeline
   - `$99` — Complete Branded Offline Toolkit + Formula `.xlsx` Workbook + Automation Bundle
3. **Zero-Fee Reddit Hiring Boards:** `r/forhire`, `r/freelance_forhire`, `r/HireaWriter`, `r/slavelabour` (use Templates A & B in `GLOBAL_MICROSERVICE_PITCHES.md` **only after a 30-second manual sidebar & flair check**).
4. **CRITICAL Nov 16, 2026 Hacker News OPSEC Alert:**
   - **NEVER** clone or execute untrusted "recruiter technical test" repositories, `npm install` scripts, or binaries sent via cold HN replies (documented Nov 2026 RAT/infostealer campaign targeting `Who wants to be hired?` commenters).
   - Obfuscate email in public HN comments as `baviet0502 [at] gmail [dot] com` and require a verified 50% upfront payment before custom delivery.

---

## 4. High-ROI Paid Technical Writing Multiplier (`$150–$800` PayPal)

Two complete, publish-grade, original technical manuscripts and 7 tailored pitch drafts are already prepared under `opportunities/paid-writing/` (and verified in [../opportunities/OPPORTUNITY_RADAR.md](../opportunities/OPPORTUNITY_RADAR.md)):

| Priority | Target Outlet & Verified Payout Rail | Ready Manuscript / Scope | Pitch Draft Location & Gmail Status |
|---|---|---|---|
| **#1** | **CSS-Tricks** — **`$250 USD` (PayPal)** via `https://css-tricks.com/guest-writing/` | [article_01_print_css_offline_qr.md](../opportunities/paid-writing/article_01_print_css_offline_qr.md) (`3,637` words — A4 `@page` print CSS, `print-color-adjust` & single-path offline SVG QR) | Pitch 1 in [PITCH_EMAILS.md](../opportunities/paid-writing/PITCH_EMAILS.md) + saved in Gmail Drafts |
| **#2** | **Vultr Creator Program** — **`$400–$800 USD` (PayPal)** via `https://creators.vultrdevrel.com/signup` | [article_02_pure_python_ooxml_xlsx.md](../opportunities/paid-writing/article_02_pure_python_ooxml_xlsx.md) (`4,082` words — Pure-Python stdlib formula-driven OOXML `.xlsx` on Ubuntu 24.04) | Pitch 2 in [PITCH_EMAILS.md](../opportunities/paid-writing/PITCH_EMAILS.md) + saved in Gmail Drafts |
| **#3 (Backup Art #2)** | **Simple Talk (Redgate)** — **`~$350 USD`** | Exclusive backup ONLY if Article #2 is NOT pitched to or is declined by Vultr | Pitch 3 in [PITCH_EMAILS.md](../opportunities/paid-writing/PITCH_EMAILS.md) + saved in Gmail Drafts |
| **#4 (Backup Art #1)** | **Smashing Magazine** | Exclusive backup ONLY if Article #1 is declined by CSS-Tricks | Pitch 4 in [PITCH_EMAILS.md](../opportunities/paid-writing/PITCH_EMAILS.md) |
| **#5 (Fast PayPal)** | **Civo (`$200–$500`, `~7d` PayPal)** & **SigNoz (`$150+`, `3–7d` PayPal)** | Zero-secret deterministic Python CI/CD pipelines & lightweight observability | Pitches 5 & 6 in [PITCH_EMAILS.md](../opportunities/paid-writing/PITCH_EMAILS.md) (Civo saved in Gmail Drafts) |
| **#6 (Networks)** | **Draft.dev** & **IOD Talent Network** | Ongoing technical writing roster applications | Pitch 7 in [PITCH_EMAILS.md](../opportunities/paid-writing/PITCH_EMAILS.md) |

**Mandatory Paid-Writing Rules:**
- **Drafts-Only Policy:** Zero automated outbound emails; human operator reviews, personalizes author bio/voice, and submits manually behind login/CAPTCHA portals.
- **1-Outlet Exclusivity Rule:** Never pitch the same manuscript to two exclusive outlets simultaneously — wait `7–14` days or receive a decline before pitching the backup outlet.
- **Settlement Expectation:** Paid writing pays `$150–$800` via PayPal in `7–30` days — treat it as a high-ROI multiplier alongside fast VN VietQR & 24h setup cashflow for the Dec 5 sprint.

---

## 5. Opportunistic Track D — Strictly Filtered OSS Bounties (`<=15%` Effort Cap)

- **Honest Live Verdict (`2026-11-29`):** **`0` passing candidates** out of `25/25` BountyHub issues + Opire + Algora (`/bounties` 404) + HHS (US citizens 18+ only) + Railway (Stripe Connect excludes Vietnam) + Hanzo (AI credits) + 14 major OSS orgs. Full audit in [../opportunities/BOUNTY_CANDIDATES.md](../opportunities/BOUNTY_CANDIDATES.md).
- **Daily Read-Only Check (30 seconds):**
  ```bash
  python3 main.py --scan-bounties --json
  ```
- **`H4` 24-Hour Hard Stop:** If `elapsed >= 24h` with `bounty_matches == 0` or unresponsive maintainer, **`H4` hard-STOPS** so zero hours leak into low-yield bounty hunting.
- **Coordinator Pre-Approval Gate & Bot-Trap Defense:** **NEVER** fork an external repo, claim an issue, or open a PR without explicit Coordinator pre-approval, and avoid documented Nov 2026 AI bot-trap repos listed in `BOUNTY_CANDIDATES.md`.
