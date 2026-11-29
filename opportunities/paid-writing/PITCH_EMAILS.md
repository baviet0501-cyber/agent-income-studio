# Paid Technical Writing Pitch Packages & Gmail Drafts (`2026-11-29`)

> **GMAIL DRAFT ONLY — NEVER AUTO-SEND:** Every email pitch below is prepared strictly for saving as a **Gmail Draft** (`baviet0502@gmail.com`) or pasting manually into the publication's verified web form by the human owner. **NEVER** send unsolicited automated outreach emails via CLI.
>
> **EXCLUSIVITY RULE (CRITICAL):** Pitch **ONE** publication per exclusive manuscript at a time. Wait **7–14 days** for an editor's response before pitching the same exclusive outline to its backup target (for example, pitch Article #1 to **CSS-Tricks** first; only pitch **Smashing Magazine** if CSS-Tricks passes or does not respond after 14 days).
>
> **HUMAN AUTHOR REVIEW & EDITORIAL AI POLICY COMPLIANCE:** Publications including CSS-Tricks, Vultr, Simple Talk, Smashing Magazine, and Civo prohibit submitting AI-generated prose verbatim. Before submitting any outline or manuscript, personally run and verify every snippet, personalize the outline and draft in your own voice, and replace `<Author Full Name>` with your legal/byline name.
>
> **PRE-SEND LIVE URL CHECK:** Before sending any pitch that links to `/tools/*.html`, verify that Milestone 4's push of `docs/` to `main` is live on GitHub Pages (`https://baviet0501-cyber.github.io/agent-income-studio/`).

---

## Standard Author Bio & Verified Portfolio Links

- **Email / PayPal Contact:** `baviet0502@gmail.com`
- **GitHub Repository:** `https://github.com/baviet0501-cyber/agent-income-studio`
- **Live Interactive Web Tools Showcase:** `https://baviet0501-cyber.github.io/agent-income-studio/`
- **Short Bio (Editable):** Independent full-stack web developer and Python automation engineer building zero-dependency browser utilities, print-ready A4 financial web tools, and deterministic standard-library Python pipelines. Source code and interactive browser demos are published at `https://github.com/baviet0501-cyber/agent-income-studio` and `https://baviet0501-cyber.github.io/agent-income-studio/`.

---

## Pitch 1 — CSS-Tricks (Target #1: `$250 USD` via PayPal, Verified OPEN `2026-11-29`)

- **Submission Channel:** Web form at `https://css-tricks.com/guest-writing/` *(requires PDF outline `<= 20 MB`)*; secondary editor email `geoff@css-tricks.com`
- **Paired Blueprint:** [`article_01_print_css_offline_qr.md`](./article_01_print_css_offline_qr.md)
- **Category Selection on Form:** *"It's a new way to tackle a common problem"*
- **Payout Rail:** `$250 USD` flat via **PayPal** (Vietnam supported)

**Subject:** Pitch: Print-Ready A4 Invoices in Pure CSS & JS (`@page`, `print-color-adjust`, and Single-Path SVG QR Codes)

Hi Geoff and the CSS-Tricks team,

I'd love to contribute a practical, code-focused guide showing front-end developers how to build reliable A4 print/PDF invoices directly in the browser—without spinning up a headless Puppeteer container or shipping billing data to a third-party PDF API.

**Proposed 3-Part Outline (~1,800–2,000 words, self-contained HTML/CSS/JS demos):**
1. **Taming `@page`, `print-color-adjust: exact`, and multi-page table fragmentation:** Flattening sticky/grid app shells into clean block flow inside `@media print`, repeating `<thead>` headers via `table-header-group`, and fixing the Chromium flex/grid `break-inside: avoid` pagination trap.
2. **Why remote raster QR images fail in print—and building EMVCo TLV + CRC-16/CCITT-FALSE in 45 lines of vanilla JS:** Eliminating offline broken-image icons, print race conditions, and `540x640` aspect-ratio squishing while handling Unicode diacritic normalization cleanly.
3. **Single-`<path>` run-length merged SVG QR rendering + progressive enhancement:** Compressing ~700 individual `<rect>` nodes down to one `shape-rendering="crispEdges"` `<path>` with zero PDF hairline seams, plus a DevTools print-emulation verification checklist.

**Why me:** I build local-first single-file HTML/CSS/JS invoicing and estimation tools (`https://baviet0501-cyber.github.io/agent-income-studio/` and `https://github.com/baviet0501-cyber/agent-income-studio`) and debugged every one of these cross-browser print and vector QR pitfalls firsthand. The article stays 100% focused on universal front-end craft with zero product promotion, and all final prose and runnable snippets will be hand-written and verified by me.

Happy to export the full outline as a PDF or adjust the scope to fit your upcoming editorial calendar.

Best regards,
`<Author Full Name>`
Email / PayPal: `baviet0502@gmail.com`
GitHub: `https://github.com/baviet0501-cyber/agent-income-studio`
Live Demos: `https://baviet0501-cyber.github.io/agent-income-studio/`

---

## Pitch 2 — Vultr Creator Program (Target #2: `$400–$800 USD` via PayPal, Verified OPEN `2026-11-29`)

- **Submission Channel:** Creator signup portal `https://creators.vultrdevrel.com/signup` (Program docs: `https://docs.vultr.com/platform/vultr-creator-program`)
- **Paired Blueprint:** [`article_02_pure_python_ooxml_xlsx.md`](./article_02_pure_python_ooxml_xlsx.md)
- **Article Classification:** Cloud-agnostic Linux / Python Technical Article (`1,500+` words = 100% tier; `$400` Basic / `$600` Intermediate / `$800` Advanced via **PayPal**)

**Subject:** Vultr Creator Pitch: How to Generate Formula-Driven Excel Workbooks Using Only the Python Standard Library on Ubuntu 24.04

Hello Vultr Developer Relations Team,

I am applying to contribute a cloud-agnostic Ubuntu 24.04 Python engineering article formatted strictly to the Vultr Creators Handbook (second-person active voice, Title Case headings, runnable `console` verification commands, and 1,900+ words).

**Proposed 3-Part Technical Outline:**
1. **Minimal ECMA-376 OOXML `.xlsx` package anatomy on Ubuntu 24.04:** Mapping the exact 7 required XML parts (`[Content_Types].xml`, `_rels/.rels`, `workbook.xml`, `workbook.xml.rels`, `styles.xml`, `sharedStrings.xml`, and `sheet1.xml`) using only Python 3.12 stdlib modules.
2. **Preventing silent Excel corruption in `styles.xml` and `<sheetData>`:** Implementing deduplicated `SharedStrings` with `xml:space="preserve"`, enforcing strict ECMA-376 child order plus mandatory reserved Fill 0 (`none`) and Fill 1 (`gray125`), and pairing live `<f>` formulas with `decimal.Decimal` (`ROUND_HALF_UP`) cached `<v>` values.
3. **Deterministic CI packaging and integrity verification:** Using fixed `zipfile.ZipInfo` timestamps, sorted archive entries, `<calcPr fullCalcOnLoad="1"/>`, `xml.etree.ElementTree` schema checks, and `sha256sum` reproducibility proofs across back-to-back builds.

**Author Background:** I maintain zero-dependency Python 3.12 standard-library `.xlsx` workbook generators and automated CI pipelines on GitHub (`https://github.com/baviet0501-cyber/agent-income-studio`) alongside live browser utilities (`https://baviet0501-cyber.github.io/agent-income-studio/`). Every command and workbook output will be personally run and verified on Ubuntu 24.04 and authored cleanly in my own voice.

Best regards,
`<Author Full Name>`
Email / PayPal: `baviet0502@gmail.com`
GitHub: `https://github.com/baviet0501-cyber/agent-income-studio`

---

## Pitch 3 — Simple Talk / Redgate (Direct Email Backup for Article #2, Verified OPEN `2026-11-29`)

- **Submission Channel:** Direct email to `editor@simple-talk.com` (Guidelines: `https://www.red-gate.com/simple-talk/write-for-us/`)
- **Exclusivity Note:** Send ONLY if not simultaneously pitched to Vultr Creator Program, OR pitch a distinct Python + SQLite ledger data-engineering angle.
- **Payout Rail:** Agreed upfront upon outline approval (`~$350` est.; confirm international contractor payout rail at acceptance).

**Subject:** Article Pitch (Python / Data Engineering): Building Deterministic, Formula-Driven Excel Exports With Zero External Python Dependencies

Hello Simple Talk Editorial Team,

I am pitching an original hands-on Python data-engineering guide tailored for developers and DBAs who generate automated `.xlsx` financial/operational reports from Linux or SQLite pipelines and want zero third-party dependency sprawl.

**Proposed 3-Bullet Outline (~1,800–2,000 words):**
- **ECMA-376 under the hood:** How the 7 core XML parts inside an `.xlsx` ZIP archive fit together—and why skipping reserved Fill 0 (`none`) / Fill 1 (`gray125`) or misordering `<mergeCells>` triggers Microsoft Excel's repair dialog.
- **Live formulas with exact Excel rounding:** Pairing `<f>` expressions with pre-evaluated `<v>` cached values using `decimal.Decimal` (`ROUND_HALF_UP`) so mobile viewers, Google Drive previews, and automated readers match desktop Excel identically.
- **Reproducible release artifacts in CI:** Stamping deterministic `zipfile.ZipInfo` metadata, enabling `<calcPr fullCalcOnLoad="1"/>`, and verifying every XML part and SHA-256 digest automatically in Python 3.12.

**Relevant Code & Samples:** You can review my production Python 3.12 standard-library OOXML generator and web utilities at `https://github.com/baviet0501-cyber/agent-income-studio` and live demos at `https://baviet0501-cyber.github.io/agent-income-studio/`. All final prose is original and hand-authored.

Please let me know if this fits your 2026 Python/data engineering editorial calendar and confirm your preferred payment method for international authors in Vietnam.

Best regards,
`<Author Full Name>`
Email: `baviet0502@gmail.com`
GitHub: `https://github.com/baviet0501-cyber/agent-income-studio`

---

## Pitch 4 — Smashing Magazine (Exclusive Backup for Article #1, Verified OPEN `2026-11-29`)

- **Submission Channel:** Web form `https://www.smashingmagazine.com/contact/` (select **"Become an author"**; Guidelines: `https://www.smashingmagazine.com/write-for-us/`)
- **Exclusivity Note:** Send ONLY if CSS-Tricks declines or does not respond after 14 days.
- **Payout Rail:** Honorarium paid promptly on publication (confirm PayPal/Wise at acceptance).

**Subject:** Author Pitch: Local-First Printable A4 Invoices — CSS `@page`, Pagination Pitfalls, and Crisp Offline Vector QR Codes

Hello Smashing Magazine Editorial Team,

**Target Audience:** Intermediate-to-senior front-end engineers and UI developers building invoicing, reporting, or receipt workflows in web applications.

**Proposed 220-Word Outline:**
1. **Rethinking Browser-Native Print:** Why client-side `window.print()` outperforms heavyweight headless browser PDF pipelines on privacy, latency, and cost when paired with disciplined CSS Paged Media.
2. **CSS `@page` and Fragmentation Reliability:** Structuring `@media print` to reset sticky/grid app shells into clean block flow, preserving semantic color tokens with `print-color-adjust: exact` + `-webkit-print-color-adjust: exact`, repeating multi-page table headers with `display: table-header-group`, and avoiding Chromium flex/grid `break-inside: avoid` clipping.
3. **Offline EMVCo TLV Payloads & Single-`<path>` Vector QR Codes:** Why remote PNG QR endpoints break offline and blur at 600 DPI; writing a 45-line EMVCo TLV + CRC-16/CCITT-FALSE serializer in vanilla JS; and run-length merging QR modules into a single `shape-rendering="crispEdges"` SVG `<path>` with zero PDF hairline seams.
4. **Cross-Browser QA Checklist:** Testing with DevTools print media emulation, handling Safari `@page` margin defaults, dark-mode print resets, and accessible SVG semantics.

**Why Me & Samples:** I build offline single-file web utilities and print-ready invoice tools (`https://baviet0501-cyber.github.io/agent-income-studio/` | `https://github.com/baviet0501-cyber/agent-income-studio`). Happy to tailor depth and interactive demos to Smashing's editorial standards.

Best regards,
`<Author Full Name>`
Email: `baviet0502@gmail.com`

---

## Pitch 5 — Civo Write for Us (Bonus DevOps / CI-CD Pitch, PayPal `~7d`, Verified OPEN `2026-11-29`)

- **Submission Channel:** HubSpot form `https://2dlshk.share-eu1.hsforms.com/2hhh-pMz9TpG9o5a8-oDRuQ` + email `write@civo.com` (Guidelines: `https://www.civo.com/write-for-us`)
- **Payout Rail:** **PayPal** (typically within **7 days** of publication)

**Subject:** Civo Community Tutorial Pitch: Deterministic Zero-Secret Python Release Pipelines and Artifact Verification in GitHub Actions

Hi Civo Community Editorial Team,

I would like to pitch a practical DevOps / CI-CD tutorial demonstrating how small engineering teams can build deterministic, offline-safe release pipelines in GitHub Actions with zero third-party build dependencies and reproducible SHA-256 manifests.

**Proposed 3-Bullet Outline (~1,600 words):**
- **Eliminating flaky build drift:** Designing CI workflows that degrade cleanly to deterministic offline verification when optional cloud/API secrets are absent.
- **Reproducible ZIP & manifest packaging in Python 3.12:** Normalizing `ZipInfo` timestamps, permissions, and file ordering to emit identical SHA-256 checksums across Linux runners and containers.
- **Automated opaque-box artifact verification:** Validating packaged HTML/JS assets (`node --check`), OOXML/JSON manifests, and release checksums before publishing static builds or container artifacts.

**Portfolio & Code:** `https://github.com/baviet0501-cyber/agent-income-studio` and live static deployment at `https://baviet0501-cyber.github.io/agent-income-studio/`.

Best regards,
`<Author Full Name>`
Email / PayPal: `baviet0502@gmail.com`

---

## Pitch 6 — SigNoz Technical Writer Program (Fast PayPal `3–7 Working Days`, Verified OPEN `2026-11-29`)

- **Submission Channel:** Google Form `https://forms.gle/2zxwVgajMWU5L1fHA` (Program page: `https://signoz.io/technical-writer-program/`)
- **Payout Rail:** **PayPal** (explicitly documented for international writers; **3–7 working days** after receipt)

**Subject:** SigNoz Technical Writer Application & Pitch: Tracing and Monitoring Python Payment Webhook Pipelines End-to-End

Hi SigNoz Editorial Team,

I am applying to the SigNoz Technical Writer Program with a backend observability tutorial focused on instrumenting Python HTTP webhook ingestion services (malformed payload handling, idempotency deduplication, and SQLite/ledger commit latency tracking).

**Proposed 3-Bullet Outline:**
- **Instrumenting a lightweight Python webhook server with OpenTelemetry:** Capturing structured spans across HTTP validation, payload parsing, deduplication checks, and database writes.
- **Correlating failure states in SigNoz:** Alerting cleanly on malformed webhook signatures, duplicate event replays, and upstream fulfillment timeouts without noisy false positives.
- **End-to-end local verification:** Replaying realistic payment webhook fixtures locally and inspecting latency traces and error logs inside SigNoz.

**Code & Live Demos:** `https://github.com/baviet0501-cyber/agent-income-studio` | `https://baviet0501-cyber.github.io/agent-income-studio/`

Best regards,
`<Author Full Name>`
Email / PayPal: `baviet0502@gmail.com`

---

## Pitch 7 — Draft.dev & IOD Talent Network (Ongoing Paid Technical Writer Benches, Verified OPEN `2026-11-29`)

- **Draft.dev Portal:** `https://draft.dev/write` (embedded Airtable application; support `support@draft.dev`)
- **IOD Talent Network Portal:** `https://iamondemand.com/iod-talent-network/` *(FAQ updated Oct 2026; explicitly supports an **AI-Native Workflow** for engineering practitioners working remotely worldwide)*
- **Recommended Workflow:** Publish 1–2 standalone technical walkthroughs (for example, on personal GitHub Pages or DEV.to) as live URL samples if applying before CSS-Tricks/Vultr publish, then paste this bio into both onboarding forms:

**Subject:** Technical Writer Application — Full-Stack Web, Python Standard-Library Automation & CI/CD

Hello Editorial & Talent Team,

I am an independent software engineer based in Vietnam (UTC+7) specializing in Python 3.12 backend automation, zero-dependency browser engineering (HTML5/CSS/JS), SQLite/webhook services, and GitHub Actions CI/CD verification.

**Focus Topics & Verified Work:**
- **Python & Data Engineering:** Pure-stdlib OOXML `.xlsx` generation, deterministic release packaging, SQLite ledgers, and webhook processors (`https://github.com/baviet0501-cyber/agent-income-studio`).
- **Front-End Craft & Local-First Web Apps:** Print-ready `@page` CSS invoicing, client-side EMVCo QR vector rendering, and interactive zero-login calculators (`https://baviet0501-cyber.github.io/agent-income-studio/`).
- **Testing & CI Hygiene:** Automated Python `unittest`, Node.js syntax validation, and deterministic multi-tier E2E test suites.

Available for 8–12 hours/week of remote technical writing assignments with reliable async communication and fast revision turnaround.

Best regards,
`<Author Full Name>`
Email: `baviet0502@gmail.com`
GitHub: `https://github.com/baviet0501-cyber/agent-income-studio`
Live Portfolio: `https://baviet0501-cyber.github.io/agent-income-studio/`

---

See [`../OPPORTUNITY_RADAR.md`](../OPPORTUNITY_RADAR.md) for the full live-verified (`2026-11-29`) status matrix of open vs paused/closed programs.
