"""Tier 4 E2E (Real-World End-User Scenarios S08–S15): Operator, CI, Fulfillment, Discovery & Governance Workflows."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import unittest
import urllib.parse
import xml.etree.ElementTree as ET
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.e2e._helpers import (
    DEFAULT_ACCOUNT_NO,
    DOWNLOADABLE_SLUGS,
    GOAL_DEADLINE,
    REPO_ROOT,
    SUPPORTED_GEMINI_MODEL_RE,
    IsolatedStudioEnv,
    StaticSiteServer,
    assert_file_exists,
    assert_repo_dirs_unchanged,
    check_js_syntax,
    contains_forbidden_holder_name,
    env_override_context,
    extract_status_metrics,
    find_broken_relative_links,
    has_tax_disclaimer,
    http_request,
    import_contract_symbol,
    inspect_release_zip,
    is_dead_href,
    parse_html_doc,
    parse_json_stdout,
    parse_png_header,
    snapshot_repo_dirs,
    validate_all_inline_scripts,
)
from tests.e2e._ooxml import inspect_xlsx


class TestTier4OperatorAndGovernanceWorkflows(unittest.TestCase):
    """Real-world operator, autonomous CI, offline unpacking, governance & organic discovery workflows (S08–S15)."""

    def test_scenario_08_zero_secret_autonomous_github_actions_cycle(self) -> None:
        """[S08, Guardrail #3] Full 0-secret CI pipeline: --once, --evaluate-pivots, --status, --package-all, --build-storefront + workflow parity."""
        before = snapshot_repo_dirs()
        with IsolatedStudioEnv() as sandbox:
            for args in (
                ["--once"],
                ["--evaluate-pivots", "--json"],
                ["--status", "--json"],
                ["--package-all", "--dist-dir", str(sandbox.dist_dir)],
                ["--build-storefront", "--output-dir", str(sandbox.docs_dir)],
            ):
                proc = sandbox.run_cli(args)
                self.assertEqual(
                    proc.returncode,
                    0,
                    f"[S08/Guardrail #3] 0-secret CI step {args} failed ({proc.returncode}): {proc.stderr[:300]}",
                )

        wf = assert_file_exists(REPO_ROOT / ".github" / "workflows" / "scheduled-cycle.yml", "[S08]").read_text(encoding="utf-8")
        dep = assert_file_exists(REPO_ROOT / "deploy" / "github-actions-cycle.yml", "[S08]").read_text(encoding="utf-8")
        self.assertEqual(wf.strip(), dep.strip(), "[S08] Workflow & deploy copy drifted")
        assert_repo_dirs_unchanged(before, context="[S08]")

    def test_scenario_09_48h_hypothesis_research_to_pivot_decision_lifecycle(self) -> None:
        """[S09] 48h Research & Pivot Agent Team: --once -> active hypothesis in --status -> --evaluate-pivots -> aligned with KPI_AND_PIVOT_PLAYBOOK.md."""
        playbook = assert_file_exists(
            REPO_ROOT / "distribution" / "KPI_AND_PIVOT_PLAYBOOK.md", "[S09]"
        ).read_text(encoding="utf-8")
        self.assertRegex(
            playbook,
            re.compile(r"\b48\s*(?:h|giờ|hours?)\b", re.I),
            "[S09] KPI_AND_PIVOT_PLAYBOOK.md missing explicit 48h pivot window",
        )

        with IsolatedStudioEnv() as sandbox:
            parse_json_stdout(sandbox.run_cli(["--once", "--force"]), "[S09] research & build cycle")
            st1 = extract_status_metrics(
                parse_json_stdout(sandbox.run_cli(["--status", "--json"]), "[S09] status with active hypothesis")
            )
            self.assertIsNotNone(st1["hypotheses"])

            piv = parse_json_stdout(sandbox.run_cli(["--evaluate-pivots", "--json"]), "[S09] evaluate pivots")
            self.assertIsInstance(piv, (dict, list))

            st2 = extract_status_metrics(
                parse_json_stdout(sandbox.run_cli(["--status", "--json"]), "[S09] status post-pivot")
            )
            self.assertEqual(st2["verified_usd"], 0.0, "[S09] Pivot evaluation corrupted revenue ledger")

    def test_scenario_10_batch_release_packaging_and_drive_sync_dry_run(self) -> None:
        """[S10] Private Drive Fulfillment Pipeline: build_releases.py --json -> verify 4 ZIP SHA256s -> --sync-drive --dry-run -> gitignore blocks dist/."""
        before = snapshot_repo_dirs()
        with IsolatedStudioEnv() as sandbox:
            p_build = sandbox.run_cli(
                ["--products-dir", "products", "--dist-dir", str(sandbox.dist_dir), "--json"],
                script=assert_file_exists(REPO_ROOT / "scripts" / "build_releases.py", "[S10]"),
            )
            parse_json_stdout(p_build, "[S10] scripts/build_releases.py --json")
            for slug in DOWNLOADABLE_SLUGS:
                inspect_release_zip(sandbox.dist_dir / f"{slug}-release.zip", req_tag=f"[S10/{slug}]")

            p_sync = sandbox.run_cli(["--sync-drive", "--folder-id", "TEST_PRIVATE_FOLDER", "--dry-run"])
            self.assertEqual(p_sync.returncode, 0, f"[S10] --sync-drive --dry-run failed: {p_sync.stderr[:300]}")
            uploads = [
                c for c in sandbox.read_cli_calls()
                if c["bin"] == "gdrive" and "upload" in c["argv"]
            ]
            self.assertEqual(uploads, [], "[S10] --dry-run must NEVER upload to Drive")

        chk = subprocess.run(
            ["git", "check-ignore", "-q", "dist/combo-tong-ket-2026-release.zip"],
            cwd=str(REPO_ROOT),
            check=False,
        )
        self.assertEqual(chk.returncode, 0, "[S10/Guardrail #4] dist/ must be gitignored")
        assert_repo_dirs_unchanged(before, context="[S10]")

    def test_scenario_11_offline_pro_suite_buyer_unpacking_and_file_protocol_audit(self) -> None:
        """[S11] Offline Paid Buyer Unpacking ZIPs: extract all 4 ZIPs -> verify byte-for-byte SHA256, node --check, A4 print, VI/EN, guides & .xlsx."""
        build_rel = import_contract_symbol("scripts.build_releases", "build_all_releases", "[S11]")
        with IsolatedStudioEnv() as sandbox:
            build_rel(REPO_ROOT / "products", sandbox.dist_dir)
            for slug in DOWNLOADABLE_SLUGS:
                zp = sandbox.dist_dir / f"{slug}-release.zip"
                inspect_release_zip(zp, req_tag=f"[S11/{slug}]")
                unpack_dir = sandbox.root / "unpacked" / slug
                with zipfile.ZipFile(zp, "r") as zf:
                    zf.extractall(unpack_dir)

                if slug == "combo-tong-ket-2026":
                    xlsx_files = sorted(unpack_dir.rglob("*.xlsx"))
                    self.assertGreaterEqual(len(xlsx_files), 2)
                    for xf in xlsx_files:
                        wb = inspect_xlsx(xf, req_tag=f"[S11/{slug}]")
                        self.assertEqual(wb.error_cells, ())
                        self.assertEqual(wb.broken_rels, ())
                    gs_files = sorted(unpack_dir.rglob("*.gs"))
                    self.assertGreaterEqual(len(gs_files), 1)
                    check_js_syntax(gs_files[0].read_text(encoding="utf-8"), label=f"{slug}/{gs_files[0].name}")
                else:
                    html_files = list(unpack_dir.rglob("index.html"))
                    self.assertTrue(html_files, f"[S11] Unpacked {slug} missing index.html")
                    txt = html_files[0].read_text(encoding="utf-8")
                    doc = parse_html_doc(txt)
                    validate_all_inline_scripts(txt, label=f"unpacked/{slug}/index.html")
                    self.assertIn("@media print", doc.all_css)
                    self.assertIn("localstorage", txt.lower())
                    guides = [p for p in unpack_dir.rglob("*.md") if "guide" in p.name.lower()]
                    self.assertTrue(guides, f"[S11] Unpacked {slug} missing USER_GUIDE.md")

    def test_scenario_12_opportunistic_bounty_scanner_offline_read_only_and_governance_workflow(self) -> None:
        """[S12, F9+F26] Operator bounty workflow: offline degradation (0 CLI calls) -> read-only PayPal scan (0 mutating gh verbs) -> uncorrupted ledger/pivots -> BOUNTY_CANDIDATES.md governance."""
        before = snapshot_repo_dirs()
        with IsolatedStudioEnv() as sandbox:
            # 1. Seed verified sale in operator ledger before running bounty scanner
            parse_json_stdout(
                sandbox.run_cli(
                    [
                        "--record-sale-vnd",
                        "99000",
                        "--product",
                        "billcraft-pro",
                        "--buyer",
                        "s12@example.com",
                        "--ref",
                        "S12-LEDGER-1",
                        "--verified",
                    ]
                ),
                "[S12] seed verified sale",
            )
            st_before = extract_status_metrics(
                parse_json_stdout(sandbox.run_cli(["--status", "--json"]), "[S12] baseline status")
            )

            # 2. Offline / missing gh degrades gracefully with zero external CLI calls
            no_gh_env = sandbox.clean_env(exclude_bins=("gh",))
            self.assertIsNone(
                shutil.which("gh", path=no_gh_env["PATH"]),
                "[S12/Isolation] Real system gh leaked into exclude_bins=('gh',) PATH!",
            )
            p_off = sandbox.run_cli(["--scan-bounties", "--json"], exclude_bins=("gh",))
            d_off = parse_json_stdout(p_off, "[S12] --scan-bounties --json without gh")
            self.assertNotIn("Traceback", p_off.stderr)
            self.assertIsInstance(d_off, (dict, list))
            if isinstance(d_off, dict):
                self.assertEqual(d_off.get("opportunities") or [], [])
            self.assertEqual(sandbox.read_cli_calls(), [], "[S12] Offline scan unexpectedly invoked external CLI shims")

            # 3. Shimmed online scan keeps only <12h PayPal BountyHub issue, rejects Algora/crypto, issues ZERO mutating gh calls
            fresh_ts = (datetime.now(timezone.utc) - timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M:%SZ")
            mixed_issues = [
                {
                    "number": 501,
                    "title": "[BountyHub $65 PayPal] Fix TypeScript schema export",
                    "url": "https://github.com/acme/ts-cli/issues/501",
                    "repository": {"nameWithOwner": "acme/ts-cli", "primaryLanguage": {"name": "TypeScript"}},
                    "createdAt": fresh_ts,
                    "commentsCount": 1,
                    "comments": [{"body": "repro"}],
                    "labels": [{"name": "bounty"}, {"name": "bountyhub"}],
                    "body": "BountyHub PayPal $65 payout.",
                    "linkedPullRequests": 0,
                },
                {
                    "number": 502,
                    "title": "[Algora $200] Pivoted platform excluded",
                    "url": "https://github.com/acme/py-cli/issues/502",
                    "repository": {"nameWithOwner": "acme/py-cli", "primaryLanguage": {"name": "Python"}},
                    "createdAt": fresh_ts,
                    "commentsCount": 0,
                    "comments": [],
                    "labels": [{"name": "bounty"}, {"name": "algora"}],
                    "body": "Algora payout.",
                    "linkedPullRequests": 0,
                },
                {
                    "number": 503,
                    "title": "[Bounty 200 USDC] Crypto payout excluded",
                    "url": "https://github.com/acme/py-cli/issues/503",
                    "repository": {"nameWithOwner": "acme/py-cli", "primaryLanguage": {"name": "Python"}},
                    "createdAt": fresh_ts,
                    "commentsCount": 0,
                    "comments": [],
                    "labels": [{"name": "bounty"}],
                    "body": "Paid in USDC on Solana.",
                    "linkedPullRequests": 0,
                },
            ]
            sandbox.clear_cli_calls()
            p_scan = sandbox.run_cli(
                ["--scan-bounties", "--json"],
                env_overrides={"FAKE_GH_JSON": json.dumps(mixed_issues)},
            )
            d_scan = parse_json_stdout(p_scan, "[S12] shimmed bounty scan")
            items = d_scan if isinstance(d_scan, list) else (d_scan.get("opportunities") or [])
            self.assertEqual(
                {int(it["number"]) for it in items if isinstance(it, dict) and "number" in it},
                {501},
                f"[S12/F9] Expected strictly PayPal BountyHub #501 to survive filter, got {items}",
            )

            calls = sandbox.read_cli_calls()
            self.assertTrue(calls, "[S12] Expected read-only gh calls during shimmed scan")
            for c in calls:
                self.assertEqual(c["bin"], "gh", f"[S12] Unexpected non-gh CLI call during bounty scan: {c}")
                argv_l = [a.lower() for a in c["argv"]]
                for forbidden in ("pr", "fork", "comment", "create", "edit", "close", "merge"):
                    self.assertNotIn(
                        forbidden,
                        argv_l,
                        f"[S12/Governance] Forbidden mutating gh verb {forbidden!r} invoked: {c}",
                    )

            # 4. Subsequent --status & --evaluate-pivots remain completely healthy and uncorrupted
            st_after = extract_status_metrics(
                parse_json_stdout(sandbox.run_cli(["--status", "--json"]), "[S12] post-scan status")
            )
            self.assertEqual(
                st_after["verified_usd"],
                st_before["verified_usd"],
                "[S12] Bounty scan corrupted existing verified revenue ledger",
            )
            piv = parse_json_stdout(sandbox.run_cli(["--evaluate-pivots", "--json"]), "[S12] post-scan pivots")
            self.assertIsInstance(piv, (dict, list))

        # 5. Alignment with opportunities/BOUNTY_CANDIDATES.md governance & zero repo mutation
        dossier = assert_file_exists(
            REPO_ROOT / "opportunities" / "BOUNTY_CANDIDATES.md", "[S12/F26]"
        ).read_text(encoding="utf-8")
        d_low = dossier.lower()
        self.assertTrue(
            any(k in d_low for k in ("pre-approval", "coordinator", "duyệt trước")),
            "[S12/Governance] BOUNTY_CANDIDATES.md missing mandatory Coordinator pre-approval gate",
        )
        for token in ("bountyhub", "paypal", "algora", "opire", "hhs"):
            self.assertIn(
                token,
                d_low,
                f"[S12/Governance] BOUNTY_CANDIDATES.md missing Vietnam platform policy coverage for {token!r}",
            )
        assert_repo_dirs_unchanged(before, context="[S12]")

    def test_scenario_13_committed_docs_full_static_http_crawl_and_seo_audit(self) -> None:
        """[S13] Search Engine & Social Crawler on committed docs/: GET robots.txt -> sitemap.xml -> crawl every <loc>, check links, PNG & guardrails."""
        docs_dir = REPO_ROOT / "docs"
        assert_file_exists(docs_dir / "robots.txt", "[S13]")
        assert_file_exists(docs_dir / "sitemap.xml", "[S13]")

        with StaticSiteServer(docs_dir) as site:
            c_rob, _, rob_bytes = http_request(f"{site.base_url}/robots.txt")
            self.assertEqual(c_rob, 200)
            self.assertIn("sitemap.xml", rob_bytes.decode("utf-8").lower())

            c_sm, _, sm_bytes = http_request(f"{site.base_url}/sitemap.xml")
            self.assertEqual(c_sm, 200)
            sm_root = ET.fromstring(sm_bytes.decode("utf-8"))
            locs = [el.text.strip() for el in sm_root.iter() if el.tag.lower().endswith("loc") and el.text]
            self.assertGreaterEqual(len(locs), 4, f"[S13] Expected >=4 URLs in committed sitemap.xml, got {locs}")

            for loc in locs:
                parsed = urllib.parse.urlsplit(loc)
                # Map GitHub Pages prefix /agent-income-studio/... to local StaticSiteServer root
                path = parsed.path
                prefix = "/agent-income-studio"
                if path.startswith(prefix):
                    path = path[len(prefix):] or "/"
                code, _, page_bytes = http_request(f"{site.base_url}{path}")
                self.assertEqual(code, 200, f"[S13] Sitemap URL {loc} -> local {path} returned HTTP {code}")
                html_txt = page_bytes.decode("utf-8")
                bad_hit = contains_forbidden_holder_name(html_txt)
                self.assertIsNone(bad_hit, f"[S13/Guardrail #1] Unverified holder {bad_hit!r} on {path}")
                doc = parse_html_doc(html_txt)
                for a in doc.links:
                    href = a.get("href", "")
                    self.assertFalse(
                        is_dead_href(href),
                        f"[S13/Guardrail #2] Dead link href={href!r} on {path}",
                    )
                validate_all_inline_scripts(html_txt, label=f"committed:{path}")

            c_png, _, png_bytes = http_request(f"{site.base_url}/og-preview.png")
            self.assertEqual(c_png, 200)
            png_info = parse_png_header(png_bytes)
            self.assertEqual((png_info["width"], png_info["height"]), (1200, 630))

            c_fav, _, fav_bytes = http_request(f"{site.base_url}/favicon.svg")
            self.assertEqual(c_fav, 200)
            ET.fromstring(fav_bytes.decode("utf-8"))

    def test_scenario_14_repo_wide_security_privacy_and_git_hygiene_audit(self) -> None:
        """[S14] Final Release Governance Guardian: .gitignore, .env.example, anonymized tests, ethical docs & verified Gemini model."""
        Settings = import_contract_symbol("orchestrator.config", "Settings", "[S14]")

        # 1. .gitignore
        for ignored in (".agents/x.md", ".env", "dist/x.zip", "data/studio.db"):
            rc = subprocess.run(["git", "check-ignore", "-q", ignored], cwd=str(REPO_ROOT), check=False).returncode
            self.assertEqual(rc, 0, f"[S14/Guardrail #4] {ignored} is NOT gitignored")

        # 2. .env.example
        env_ex = assert_file_exists(REPO_ROOT / ".env.example", "[S14]").read_text(encoding="utf-8")
        self.assertIn(GOAL_DEADLINE, env_ex)
        self.assertIn("25850", env_ex)
        self.assertIn("VIETQR_ACCOUNT_NAME", env_ex)

        # 3. Anonymized bank fixture
        test_orch = assert_file_exists(REPO_ROOT / "tests" / "test_orchestrator.py", "[S14]").read_text(encoding="utf-8")
        self.assertNotIn(DEFAULT_ACCOUNT_NO, test_orch)

        # 4. Verified Gemini model default
        with IsolatedStudioEnv() as sandbox:
            with env_override_context(sandbox.clean_env(omit_keys=("GEMINI_MODEL",))):
                settings = Settings.load(sandbox.root)
        self.assertNotEqual(settings.gemini_model, "gemini-3.8-flash")
        self.assertRegex(settings.gemini_model, SUPPORTED_GEMINI_MODEL_RE)

        # 5. Distribution & README ethical checks
        for p in list(sorted(assert_file_exists(REPO_ROOT / "distribution", "[S14]").glob("*.md"))) + [REPO_ROOT / "README.md"]:
            txt = p.read_text(encoding="utf-8")
            self.assertNotIn("TODO", txt)
            bad_hit = contains_forbidden_holder_name(txt)
            self.assertIsNone(bad_hit, f"[S14/Guardrail #1] Unverified holder {bad_hit!r} in {p.name}")

    def test_scenario_15_organic_seo_discovery_sales_funnel_and_opportunity_governance(self) -> None:
        """[S15, F24–F27] Full organic SEO guide -> free tool -> VietQR checkout -> Sales Playbook SOP + promo cards + Opportunities governance."""
        docs_dir = REPO_ROOT / "docs"
        guides_dir = assert_file_exists(docs_dir / "guides", "[S15/F24]")
        guide_files = sorted(guides_dir.glob("*.html"))
        self.assertGreaterEqual(len(guide_files), 3, "[S15/F24] Expected >=3 SEO guides in docs/guides/")

        # 1. Serve committed docs/ locally and walk SEO guide -> free tool CTA -> storefront VietQR checkout
        with StaticSiteServer(docs_dir) as site:
            visited_tools: set[str] = set()
            for gf in guide_files:
                code, _, g_bytes = http_request(f"{site.base_url}/guides/{gf.name}")
                self.assertEqual(code, 200, f"[S15] HTTP {code} on /guides/{gf.name}")
                g_html = g_bytes.decode("utf-8")
                broken = find_broken_relative_links(gf, docs_dir)
                self.assertEqual(broken, [], f"[S15] Broken relative links in docs/guides/{gf.name}: {broken}")
                doc = parse_html_doc(g_html)
                self.assertTrue(doc.json_ld_blocks(), f"[S15] Missing JSON-LD in {gf.name}")

                # Follow relative tool CTA from guide
                for a in doc.links:
                    href = a.get("href", "")
                    if "tools/" in href and href.endswith(".html"):
                        tool_name = Path(href.split("#")[0].split("?")[0]).name
                        tc, _, tb = http_request(f"{site.base_url}/tools/{tool_name}")
                        self.assertEqual(tc, 200, f"[S15] Followed CTA /tools/{tool_name} returned {tc}")
                        visited_tools.add(tool_name)

            self.assertGreaterEqual(
                len(visited_tools),
                3,
                f"[S15] Organic SEO guides must funnel into all 3 free tools; reached={sorted(visited_tools)}",
            )

            # Land on main VietQR checkout storefront
            c_idx, _, idx_bytes = http_request(f"{site.base_url}/index.html")
            self.assertEqual(c_idx, 200)
            idx_html = idx_bytes.decode("utf-8")
            self.assertIn("AIS COMBO2026", idx_html)
            self.assertTrue(has_tax_disclaimer(idx_html))

        # 2. Verify Sales Playbook 1-min VietQR SOP + promo PNG/SVG assets
        playbook = assert_file_exists(REPO_ROOT / "marketing" / "SALES_PLAYBOOK.md", "[S15/F25]").read_text(encoding="utf-8")
        self.assertIn("AIS COMBO2026", playbook)
        self.assertIn("vietqr", playbook.lower())

        assets_dir = assert_file_exists(REPO_ROOT / "marketing" / "assets", "[S15/F25]")
        pngs = sorted(assets_dir.glob("*.png"))
        svgs = sorted(assets_dir.glob("*.svg"))
        self.assertGreaterEqual(len(pngs), 4)
        self.assertGreaterEqual(len(svgs), 4)
        for p in pngs:
            info = parse_png_header(p.read_bytes())
            self.assertEqual((info["width"], info["height"]), (1200, 630))

        # 3. Verify Opportunity Radar + Paid Writing + Design Portfolio governance
        radar = assert_file_exists(REPO_ROOT / "opportunities" / "OPPORTUNITY_RADAR.md", "[S15/F26]").read_text(encoding="utf-8")
        bounties = assert_file_exists(REPO_ROOT / "opportunities" / "BOUNTY_CANDIDATES.md", "[S15/F26]").read_text(encoding="utf-8")
        self.assertIn("https://", radar)
        self.assertTrue(any(k in bounties.lower() for k in ("pre-approval", "approval", "coordinator", "duyệt trước")))

        pw_dir = assert_file_exists(REPO_ROOT / "opportunities" / "paid-writing", "[S15/F27]")
        articles = [p for p in sorted(pw_dir.glob("*.md")) if p.name.upper() not in ("PITCH_EMAILS.MD", "README.MD")]
        self.assertGreaterEqual(len(articles), 2)
        for art in articles:
            wc = len([w for w in art.read_text(encoding="utf-8").split() if any(ch.isalnum() for ch in w)])
            self.assertGreaterEqual(wc, 1400, f"[S15/F27] Article {art.name} < 1,400 words ({wc})")

        portfolio = assert_file_exists(
            REPO_ROOT / "opportunities" / "freelance-pitches" / "DESIGN_MICROSERVICE_PORTFOLIO.html", "[S15/F27]"
        )
        validate_all_inline_scripts(portfolio.read_text(encoding="utf-8"), label="S15:DESIGN_MICROSERVICE_PORTFOLIO.html")


if __name__ == "__main__":
    unittest.main()
