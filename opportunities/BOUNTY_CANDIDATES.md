# Verified OSS GitHub Bounty Candidates Dossier — Track D (`2026-11-29`)

> **MANDATORY COORDINATOR PRE-APPROVAL GATE**
> **DO NOT fork, comment on, claim, or open a pull request (PR) on ANY external GitHub repository without explicit pre-approval from the Parent Orchestrator / Main Coordinator.**
> **NEVER** submit low-quality, unverified, or AI-slop pull requests to external open-source maintainers (live audit evidence below documents active maintainer bans on `inventree/InvenTree#12064` and bounty retractions on `microg/GmsCore#2851` caused by drive-by PR spam).

---

## 1. Executive Verdict (`2026-11-29` UTC)

| Metric | Live Verified Result (`2026-11-29`) |
|---|---|
| **Audit Date (UTC)** | `2026-11-29` (read-only `gh` API + live HTTP verification) |
| **External Actions Taken** | **`0` forks, `0` comments, `0` claims, `0` PRs opened** (strict read-only audit) |
| **Total Issues Screened** | `25/25` open GitHub `bountyhub-bot` issues (`21` external + `4` founder tests) + Opire + Algora + HHS + Hanzo + Railway + `14` major OSS orgs + Nov 2026 `label:bounty` sweep |
| **Passing Candidates Today** | **`0` passing candidates** |
| **Recommended Allocation** | **Do NOT attempt any external OSS bounty PR today.** Focus sprint execution (`2026-11-29` → `2026-12-05`) on **Tracks A, B, and C** in [`OPPORTUNITY_RADAR.md`](./OPPORTUNITY_RADAR.md), and re-run the 4 read-only `gh` watch commands in Section 6 once daily through `2026-12-05`. |

---

## 2. Strict 4-Filter Qualification Rubric

An external OSS bounty issue is ONLY eligible to be proposed to the Main Coordinator if it passes **all four filters simultaneously**:

1. **Truly Open & Unclaimed:** Open GitHub issue with **`0` competing open PRs** (verified via `gh search prs`), no maintainer assignee, no active award/retraction comment, and ideally `<24h` fresh.
2. **Verified Vietnam-Accessible Real Fiat Payout:** Explicit **PayPal** or **Wise** fiat payout path (rejecting US-citizen-only programs like `HHS/simpler-grants-gov`, Stripe Connect Express-only payouts like Railway/Algora that exclude Vietnam, unescrowed honor-system promises on abandoned repos, non-withdrawable AI platform credits like Hanzo, and all crypto/token schemes).
3. **Cleanly Solvable Within Hours on Standard Stack:** Python, JavaScript/TypeScript, HTML/CSS, Shell, CI/CD, or documentation — zero physical hardware dependencies (such as SDR transceivers, Galaxy Book4 laptops, or STM32 boards) and zero multi-month reverse-engineering epics.
4. **Healthy, Reputable Repository:** `>=25` stars, active recent maintainer commits/merges, no maintainer block on external contributions, and realistic merge-and-payout turnaround.

---

## 3. Live OSS Bounty Platform Landscape (`2026-11-29`)

| Platform | Verified Live URL (HTTP Status) | Quoted Live Evidence (`2026-11-29`) | Live Open Inventory | Vietnam Payout Rail Feasibility | Platform Verdict |
|---|---|---|---|---|---|
| **BountyHub** | `https://www.bountyhub.dev/en/pricing` (`200`), `https://www.bountyhub.dev/en/docs/claim-bounty` (`200`) | `"Bounty Hunters: 0% Platform Fee... Available in 121 countries via stripe — Paypal payout for unsupported countries"` + `"Your pull request needs to be merged before you can get paid"` | **`25` open issues** (`4` internal founder test issues in `omarsoufiane/test` + `21` external issues — 100% audited below) | **PASS (PayPal fallback)** — sole major GitHub bounty rail explicitly offering PayPal fallback for non-Stripe countries like Vietnam | **ONLY viable watch rail**, but **`0`** issues pass today |
| **Opire** | `https://app.opire.dev/home` (`200`), `https://docs.opire.dev/rewards/pricing` (`200`) | `"Rewards Paid 44 \| Available 6 \| Paid out $4,975.87 \| Open value $212.00"` + `"Creating or claiming a bounty does not create an automatic payment... payments are arranged directly by the people involved."` | **`6` funded bounties** platform-wide (`$212.00` total); `162` GitHub threads (`57` unfunded `MisakaNet` + clone/abandoned repos) | **HIGH RISK (No Escrow)** — honor-system direct settlement; top listed issues are closed, swarmed (`30+` PRs), or request illegal CAPTCHA bypass | **REJECT** |
| **Algora** | `https://algora.io` (`200`), `https://algora.io/bounties` (`404`) | Title: `"Algora - Hire your competitors' best engineers"`; `/bounties` returns **`HTTP 404 Not Found`** | `32` legacy open `algora-pbc` issues; only **`1`** created in 2026 (`Scottcjn/Rustchain#2239` — illiquid `RTC` token, not USD) | **BLOCKED / PIVOTED** — pivoted to recruiting; legacy payouts used Stripe Connect Express (unsupported in VN) | **REJECT** |
| **HHS `simpler-grants-gov`** | `https://api.github.com/repos/HHS/simpler-grants-gov/contents/CONTRIBUTING.md` (`200`) | Verbatim: `"Only US citizens 18 or over can collect bounties. You must not be a current or former employee of Nava PBC, HHS..."` | `2` open bounty issues (`#8011`, `#6832`) | **HARD DISQUALIFIED** — strictly US citizens 18+ | **REJECT** |
| **Polar** | `https://polar.sh` (`200`) | `"Polar — A billing platform for the intelligence era"` (pivoted to SaaS MoR billing; issue bounties discontinued) | `0` active OSS issue bounties | N/A | **REJECT (Pivoted)** |
| **IssueHunt** | `https://issuehunt.io` (`200`) | `"IssueHunt - #1 Bug Bounty Platform in Japan"` (security bug bounty, multi-week triage) | N/A for feature bounties | N/A for 6-day sprint | **REJECT (Pivoted)** |
| **Boss.dev** | `https://www.boss.dev` (`200`) | Dormant SPA; GitHub issues report blank verification page (`kistek/boss-issues#24`) & missing country support (`#25`) | `0` fresh verified 2026 fiat OSS bounties | **BROKEN / UNVERIFIED** | **REJECT** |
| **Railway Bounties** | `https://docs.railway.com/community/bounties` (`200`) | `"The standard bounty is $10 USD... withdraw them as cash via Stripe Connect."` | `0` GitHub issues (`org:railwayapp label:bounty` = `0`); forum Q&A only | **DISQUALIFIED FOR VN** — Stripe Connect Express excludes Vietnam | **REJECT** |
| **Hanzo AI Bounties** | `https://hanzo.ai/bounty` (`200`) | `"Earn AI credits & badges... Merged PRs & bug reports: +$20 – $500 AI credits"` | ~10+ Nov 27, 2026 issues | **NON-CASH** — pays platform AI credits only, not withdrawable USD/VND | **REJECT** |
| **14 Major OSS Orgs Sweep** | GitHub Search API (`antiwork`, `calcom`, `twentyhq`, `mediar-ai`, `tscircuit`, `coollabsio`, `triggerdotdev`, `CapSoftware`, `Expensify`, `zio`, `golemcloud`, `deskflow`, `continuedev`, `railwayapp`) | Live `org:<name> is:issue is:open label:bounty` sweep | **`0` open bounty issues** across all 14 organizations | N/A | **`0` inventory** |

---

## 4. Complete Forensic Issue-by-Issue Audit Log (`2026-11-29`)

### 4.1 All 21 External Open BountyHub Issues (`bountyhub-bot`)
*(Plus `4` internal founder test issues `omarsoufiane/test#1, #6, #7, #8` = `25/25` total open BountyHub issues accounted for.)*

| # | Repository & Issue | Verified GitHub URL | Stars / Lang | Created / Updated | Stated Payout | Open Competing PRs / Comments | Verdict & Exact Rejection Reason |
|---:|---|---|---|---|---|---|---|
| 1 | `sharmiaalono/go-github#5` | https://github.com/sharmiaalono/go-github/issues/5 | 0★ / None | 2026-09-18 / 2026-11-07 | $10 | PR `#41` / 21 comments | **REJECT** — 0-star stub clone repo, competing PR `#41`, stale since Sep 17 push, only $10 |
| 2 | `YieldAnchor/yield-general#8` | https://github.com/YieldAnchor/yield-general/issues/8 | 0★ / TS | 2026-09-16 / 2026-11-11 | $10 | PR `#41` / 11 comments | **REJECT** — 0-star crypto vault repo, competing PR `#41`, only $10 |
| 3 | `Emmanuel-Ugochukwu1/auditpulse-core#3` | https://github.com/Emmanuel-Ugochukwu1/auditpulse-core/issues/3 | 0★ / TS | 2026-09-14 / 2026-11-27 | $10 | Multiple / 23 comments | **REJECT** — 0-star Soroban crypto repo inactive since 2026-09-17, competing submissions |
| 4 | `Emmanuel-Ugochukwu1/auditpulse-core#2` | https://github.com/Emmanuel-Ugochukwu1/auditpulse-core/issues/2 | 0★ / TS | 2026-09-14 / 2026-11-13 | $10 | PR `#68` / 8 comments | **REJECT** — 0-star inactive Soroban repo, competing PR `#68`, only $10 |
| 5 | `Emmanuel-Ugochukwu1/auditpulse-core#1` | https://github.com/Emmanuel-Ugochukwu1/auditpulse-core/issues/1 | 0★ / TS | 2026-09-14 / 2026-11-13 | $10 | PR `#66` / 6 comments | **REJECT** — 0-star inactive Soroban repo, competing PR `#66`, only $10 |
| 6 | `react/react#37620` | https://github.com/react/react/issues/37620 | 252,937★ / JS | 2026-09-13 / 2026-11-10 | $100 | **>=10 open PRs** (`#38417`, `#37694`, `#38005`, etc.) / 17 comments | **REJECT** — heavily swarmed (>=10 competing open PRs) + multi-month React core merge cycle |
| 7 | `CornelParsch21/client-go#1` | https://github.com/CornelParsch21/client-go/issues/1 | 0★ / Go | 2026-08-11 / 2026-11-21 | $10 | Attempted / 12 comments | **REJECT** — 0-star clone repo, last push 2026-08-11, only $10 |
| 8 | `gitdalisar/mod-Faction-Free#27` | https://github.com/gitdalisar/mod-Faction-Free/issues/27 | 36★ / C++ | 2026-07-11 / 2026-07-30 | $20 | Assigned `gitdalisar` / 4 comments | **REJECT** — **ALREADY AWARDED** (`bountyhub-bot` 2026-07-30 awarded `mitchellecm7`), issue merely left open |
| 9 | `inventree/InvenTree#12064` | https://github.com/inventree/InvenTree/issues/12064 | 7,926★ / Python | 2026-06-01 / 2026-11-29 | $15 | Open PR `#12072`, assigned `adityakrmishra` / 21 comments | **REJECT** — assigned + open PR `#12072` + large ERP epic for $15; maintainer `@matmair` banning drive-by commenters |
| 10 | `gqrx-sdr/gqrx#1445` | https://github.com/gqrx-sdr/gqrx/issues/1445 | 3,725★ / C++ | 2026-01-11 / 2026-11-29 | $160 | **7 open PRs** / 17 comments | **REJECT** — 7 competing open PRs + physical SoapyRemote SDR hardware + C++/GNU Radio |
| 11 | `microg/GmsCore#2994` | https://github.com/microg/GmsCore/issues/2994 | 15,537★ / Java | 2025-08-01 / 2026-09-18 | $10,000–$14,999 | Epic / 703 comments | **REJECT** — multi-month Android RCS reverse-engineering epic |
| 12 | `microg/GmsCore#2851` | https://github.com/microg/GmsCore/issues/2851 | 15,537★ / Java | 2025-04-06 / 2026-11-20 | ~~$85~~ Retracted | Crowded / 61 comments | **REJECT** — **BOUNTY RETRACTED** (`D3SOX` 2026-11-20 retracted due to low-quality PR spam) |
| 13 | `microg/GmsCore#2843` | https://github.com/microg/GmsCore/issues/2843 | 15,537★ / Java | 2025-03-31 / 2026-11-28 | $2,340 | Epic / 200 comments | **REJECT** — multi-month WearOS Android epic |
| 14 | `mailcow/mailcow-dockerized#6249` | https://github.com/mailcow/mailcow-dockerized/issues/6249 | 13,890★ / PHP | 2025-01-22 / 2026-11-25 | $80 | Open PR `#7556` / 22 comments | **REJECT** — competing open claim PR `#7556`, PHP/Docker stack |
| 15 | `thesofproject/linux#5002` | https://github.com/thesofproject/linux/issues/5002 | 103★ / C | 2024-05-17 / 2026-02-15 | Awarded | Open PR `#5616` / 62 comments | **REJECT** — **ALREADY AWARDED** (`BreadJS`) + requires Galaxy Book4 Pro 14" hardware + kernel C driver |
| 16 | `gqrx-sdr/gqrx#1336` | https://github.com/gqrx-sdr/gqrx/issues/1336 | 3,725★ / C++ | 2024-02-12 / 2026-11-12 | $420 | **9 open PRs** / 14 comments | **REJECT** — 9 competing open PRs + physical SDR TX hardware + C++ |
| 17 | `webonyx/graphql-php#1493` | https://github.com/webonyx/graphql-php/issues/1493 | 4,704★ / PHP | 2023-12-07 / 2026-07-20 | $15 | **3 open PRs** / 25 comments | **REJECT** — 3 competing open PRs, PHP, only $15 |
| 18 | `pterodactyl/panel#4026` | https://github.com/pterodactyl/panel/issues/4026 | 9,559★ / PHP | 2022-03-28 / 2026-11-19 | $50 | **3 open PRs**, assigned `DaneEveritt` / 42 comments | **REJECT** — assigned + 3 competing open PRs |
| 19 | `microg/GmsCore#1272` | https://github.com/microg/GmsCore/issues/1272 | 15,537★ / Java | 2020-11-17 / 2026-11-28 | $300 | **7 open PRs** / 40 comments | **REJECT** — 7 competing open PRs + Android Nearby Share protocol epic |
| 20 | `mastodon/mastodon#10088` | https://github.com/mastodon/mastodon/issues/10088 | 50,591★ / Ruby | 2019-02-20 / 2026-08-14 | $10.64+ | 0 PRs / 33 comments | **REJECT** — Maintainer `@renchap` explicitly blocked external PRs (`"we will not accept contributions for this feature"`) |
| 21 | `microg/GmsCore#580` | https://github.com/microg/GmsCore/issues/580 | 15,537★ / Java | 2018-07-17 / 2026-11-19 | $300+ | **>=10 open PRs** / 78 comments | **REJECT** — >=10 competing open PRs, Google Cast Java epic |

### 4.2 Opire, Algora, HHS, General Nov 2026 & Bot-Trap Audit Log

| # | Platform / Source | Repository & Issue | Verified GitHub URL | Stars | Stated Payout & Rail | Open PRs / Comments | Verdict & Exact Rejection Reason |
|---:|---|---|---|---|---|---|---|
| 22 | **Opire** | `rodrigompy/bugb#1` | https://github.com/rodrigompy/bugb/issues/1 | 0★ | $100 (no escrow) | 0 PRs / 1 comment | **REJECT** — **ALREADY CLOSED** on GitHub, 0 stars, blank issue body |
| 23 | **Opire** | `radumarias/rencfs#3` | https://github.com/radumarias/rencfs/issues/3 | 4★ | $42 (no escrow) | **30+ open PRs** / 117 comments | **REJECT** — unmaintained since Dec 2024, 30+ competing open PRs, no escrow |
| 24 | **Opire** | `flowese/UdioWrapper#7` | https://github.com/flowese/UdioWrapper/issues/7 | 185★ | $20 (no escrow) | **30+ open PRs** / 97 comments | **REJECT** — **HARD POLICY VIOLATION** (requests hCaptcha auto-solve bypass!) + 30+ PRs + unmaintained |
| 25 | **Opire** | `probe-rs/probe-rs#4637` | https://github.com/probe-rs/probe-rs/issues/4637 | 3,030★ | **$0 (Unfunded)** | 0 / 2 comments | **REJECT** — `opirebot[bot]` confirmed no reward funded + STM32G4 physical hardware |
| 26 | **Opire** | `Ikalus1988/MisakaNet#5849` (+56 similar) | https://github.com/Ikalus1988/MisakaNet/issues/5849 | 567★ | **$0 (Unfunded)** | 0 / 2 comments | **REJECT** — `opirebot[bot]` confirmed no reward funded |
| 27 | **Opire Clones** | `maitebloger111/Apache-Arrow#1` (+`Traefik`, `kafka-go`, `chi`, `fx`) | https://github.com/maitebloger111/Apache-Arrow/issues/1 | 0–1★ | Unverified (no escrow) | 3–13 comments | **REJECT** — synthetic 0–1 star clone repos mimicking famous OSS libraries |
| 28 | **Algora** | `Scottcjn/Rustchain#2239` (sole 2026 `algora-pbc` issue) | https://github.com/Scottcjn/Rustchain/issues/2239 | N/A | `RTC` crypto token | 10 comments | **REJECT** — illiquid `RTC` token social-mining task, zero fiat USD |
| 29 | **Algora Legacy** | `Feel-ix-343/markdown-oxide#263` (`#269`, `#274`) | https://github.com/Feel-ix-343/markdown-oxide/issues/263 | Legacy | Legacy Stripe Connect | 17–26 comments | **REJECT** — 16+ months old, crowded, Rust, Stripe Connect Express excludes Vietnam |
| 30 | **HHS Gov** | `HHS/simpler-grants-gov#8011` (`#6832`) | https://github.com/HHS/simpler-grants-gov/issues/8011 | Active Gov | $200+ US Gov | 13 / 5 comments | **REJECT** — **HARD DISQUALIFIED**: `CONTRIBUTING.md` restricts bounties strictly to **US citizens 18+** |
| 31 | **General GitHub** | `bad-antics/lateralus-lang#1280` | https://github.com/bad-antics/lateralus-lang/issues/1280 | 13★ | $25–$500 honor-system | **557 open PRs** / 365 issues | **REJECT** — massively swarmed (`557` open PRs; `0` of last 15 closed PRs merged; unescrowed) |
| 32 | **General GitHub** | `hanzoai/docs#26` (`python-sdk#55`, `dev#106`, `app#140`) | https://github.com/hanzoai/docs/issues/26 | 0–12★ | `$20–$500` **AI credits** | 0–7 comments | **REJECT** — pays non-withdrawable AI credits (`hanzo.ai/bounty`), not fiat cash |
| 33 | **General GitHub** | `XHToken/Spark-X2.6#32` | https://github.com/XHToken/Spark-X2.6/issues/32 | 946★ | Contest prizes | 29 comments | **REJECT** — competitive hackathon requiring local 4B model + judging beyond Dec 5, no verified VN PayPal/Wise |
| 34 | **General GitHub** | `limitlessprojects/Go-Hybrid#4896` | https://github.com/limitlessprojects/Go-Hybrid/issues/4896 | 32★ | Unstated / wildcard | Competing PR `#4910` | **REJECT** — competing PR `#4910`, deep Rust compiler research, unverified fiat rail |
| 35 | **Bot-Trap** | `IES-BoilerRoom/ed25519-ct-limb-verifier#1` (+`wgsl`, `zk-plonk`, `grpc`) | https://github.com/IES-BoilerRoom/ed25519-ct-limb-verifier/issues/1 | **0★** | Fake `$75–$350` USDC | 4–13 bot comments | **REJECT (HONEYPOT)** — 0-star synthetic bot-trap mirror + crypto USDC |
| 36 | **Bot-Trap / Mirror** | `PhanKhoa95/oss-bot-trap-benchmark#69` (+`bounty-plaza`, `bounty-bot`) | https://github.com/PhanKhoa95/oss-bot-trap-benchmark/issues/69 | **0★** | Fake `$0.03–$1,400` | Bot spam | **REJECT (HONEYPOT / SCRAPER MIRROR)** — explicit bot-trap benchmark & duplicate mirror spam |
| 37 | **Crypto / Test** | `madin-ll/bounty-pipeline-e2e-verify#1` (+`solana-agent-bounties`, `mergit-demo`, `pacta`, `haiku-core`) | https://github.com/madin-ll/bounty-pipeline-e2e-verify/issues/1 | **0★** | Crypto / `$0` / E2E test | Bot spam | **REJECT** — crypto tokens (`SOL`/`ETH`/`USDC`), 0-star test repos, or literal E2E fixtures |

---

## 5. Late-November 2026 AI-Bot Trap & Honeypot Alert

> **WARNING — Actively Avoid These Repositories in All Automated & Manual Scans:**
> Live GitHub searches in late November 2026 are heavily polluted by synthetic honeypots and scraper mirrors targeting automated coding agents:
> - **`IES-BoilerRoom/*`**: 0-star synthetic repos spoofing `algora`/`polar`/`opire` badges with fake USDC bounties whose descriptions explicitly warn *"manual pull requests from human engineers are not reviewed on this mirror"*.
> - **`PhanKhoa95/oss-bot-trap-benchmark`**: Explicit academic/security benchmark measuring autonomous bot trap rates.
> - **`zhangjiayang6835-cyber/bounty-plaza`** & **`alfrexo95/bounty-bot`**: Automated bounty scraper mirrors duplicating external issues without maintainer funding.
> - **`bad-antics/lateralus-lang`**: 13-star unescrowed repo flooded with **`557` open PRs** and `0` merged out of the last 15 closed PRs.

---

## 6. Repeatable Daily Read-Only `gh` Watch Commands (`2026-11-30` → `2026-12-05`)

Run these **strictly read-only** commands once per day to detect whether any genuinely fresh (`<24h`), `0`-PR, `>=25`-star, PayPal-backed BountyHub issue appears during the sprint:

```bash
# 1. Watch brand-new BountyHub (PayPal-eligible for Vietnam) open issues sorted by newest:
gh search issues --state open --commenter bountyhub-bot --sort created --limit 15 \
  --json repository,number,title,url,createdAt,updatedAt,commentsCount,assignees

# 2. Verify ZERO competing open PRs BEFORE drafting a Coordinator proposal:
gh search prs --repo <owner>/<repo> --state open "<issue_number>" \
  --json number,title,url,createdAt

# 3. Verify repository health (stars >= 25, recent push, not a fork/stub):
gh repo view <owner>/<repo> --json stargazerCount,pushedAt,isFork,primaryLanguage,licenseInfo

# 4. Watch fresh general GitHub bounty issues while excluding known Nov 2026 traps/mirrors/credit repos:
gh search issues --state open --label bounty --created ">=$(date -u -d '24 hours ago' +%Y-%m-%d)" \
  --sort created --limit 20 --json repository,number,title,url,createdAt,commentsCount \
  -- -org:IES-BoilerRoom -org:hanzoai -repo:Ikalus1988/MisakaNet \
     -repo:zhangjiayang6835-cyber/bounty-plaza -repo:alfrexo95/bounty-bot \
     -repo:PhanKhoa95/oss-bot-trap-benchmark
```

---

## 7. Coordinator Pre-Approval Proposal Template (For Future Passing Issues Only)

If a future daily scan (`2026-11-30` → `2026-12-05`) finds an issue passing all 4 filters in Section 2, submit this filled proposal to the Parent Orchestrator / Main Coordinator and **wait for explicit approval BEFORE forking or commenting**:

```markdown
### Pre-Approval Request — Track D OSS Bounty Candidate
- **Repository:** <owner>/<repo> (Stars: <count>, Last Push: <YYYY-MM-DD>, License: <SPDX>)
- **Issue URL:** https://github.com/<owner>/<repo>/issues/<number>
- **Created (UTC):** <timestamp> (<24h verified)
- **Competing Open PRs:** 0 (verified via `gh search prs`) | **Assignees:** none
- **Stated Payout & VN Rail Proof:** $<amount> USD via BountyHub PayPal / Wise (link to verified comment)
- **Estimated Implementation & Verification Time:** <hours>h (standard Python/JS/TS/HTML stack)
- **Technical Patch & Local Test Plan:**
  1. Reproduce issue cleanly in local clone and add regression test.
  2. Implement minimal, idiomatic fix adhering to repo CONTRIBUTING guidelines.
  3. Run full repo test suite + linter locally before requesting PR approval.
- **Gate Status:** AWAITING EXPLICIT COORDINATOR PRE-APPROVAL (no fork, comment, or PR created).
```
