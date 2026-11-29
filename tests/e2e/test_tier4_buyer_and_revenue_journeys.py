"""Tier 4 E2E (Real-World End-User Scenarios S01–S07): Complete Buyer & Multi-Channel Revenue Journeys."""

from __future__ import annotations

import json
import re
import unittest
import urllib.parse
import zipfile

from tests.e2e._helpers import (
    DEFAULT_ACCOUNT_NO,
    DEFAULT_EMAIL,
    DEFAULT_VND_PER_USD,
    REPO_ROOT,
    DashboardServerProcess,
    IsolatedStudioEnv,
    StaticSiteServer,
    assert_repo_dirs_unchanged,
    contains_forbidden_holder_name,
    extract_status_metrics,
    extract_vietqr_urls,
    has_tax_disclaimer,
    http_request,
    import_contract_symbol,
    inspect_release_zip,
    is_dead_href,
    parse_html_doc,
    parse_json_stdout,
    parse_png_header,
    payhip_signature,
    snapshot_repo_dirs,
)
from tests.e2e._ooxml import inspect_xlsx


class TestTier4BuyerAndRevenueJourneys(unittest.TestCase):
    """Real-world end-to-end buyer and multi-rail revenue journeys (Scenarios S01–S07)."""

    def test_scenario_01_vn_shopee_seller_free_tool_to_combo_vietqr_to_verified_sale(self) -> None:
        """[S01] VN Shopee/TikTok Seller (850M/yr): Storefront -> Free Tool -> Combo VietQR -> SePay Webhook -> Verified Ledger -> Combo ZIP + .xlsx."""
        before = snapshot_repo_dirs()
        build_sf = import_contract_symbol("scripts.build_storefront", "build_storefront", "[S01]")
        build_rel = import_contract_symbol("scripts.build_releases", "build_all_releases", "[S01]")

        with IsolatedStudioEnv() as sandbox:
            # 1. Build & serve storefront over ephemeral local HTTP server
            build_sf(output_dir=sandbox.docs_dir, env=sandbox.clean_env({"VIETQR_ACCOUNT_NAME": ""}))
            with StaticSiteServer(sandbox.docs_dir) as site:
                c_home, _, home_bytes = http_request(f"{site.base_url}/")
                self.assertEqual(c_home, 200)
                home_html = home_bytes.decode("utf-8")

                # Verify Hero Combo checkout & Guardrail #1 verify-name note
                self.assertIn("AIS COMBO2026", home_html)
                self.assertIn(DEFAULT_ACCOUNT_NO, home_html)
                self.assertIsNone(contains_forbidden_holder_name(home_html))

                c_tool, _, tool_bytes = http_request(f"{site.base_url}/tools/shopee-hkd-2026.html")
                self.assertEqual(c_tool, 200)
                tool_html = tool_bytes.decode("utf-8")
                self.assertIn("S1a-HKD", tool_html)
                self.assertTrue(has_tax_disclaimer(tool_html), "[S01] Free tool missing mandatory tax disclaimer")

            # 2. Buyer scans VietQR & transfers 249,000 VND -> SePay delivers webhook
            env = sandbox.clean_env(
                {
                    "SEPAY_WEBHOOK_TOKEN": "sep-s01",
                    "SEPAY_API_KEY": "sep-s01",
                    "SEPAY_WEBHOOK_SECRET": "sep-s01",
                }
            )
            with DashboardServerProcess(env) as srv:
                wh_code, _, wh_body = http_request(
                    f"{srv.base_url}/webhooks/sepay",
                    method="POST",
                    body=json.dumps(
                        {
                            "id": 40101,
                            "gateway": "MBBank",
                            "transferType": "in",
                            "transferAmount": 249000,
                            "content": "AIS COMBO2026 SELLER850M",
                            "referenceCode": "FT-S01-249K",
                        }
                    ),
                    headers={"Content-Type": "application/json", "Authorization": "Apikey sep-s01"},
                )
                self.assertEqual(wh_code, 200, f"[S01] SePay webhook failed: {wh_body[:200]!r}")

            # 3. Verify CLI status reflects ~$9.63 verified revenue
            st = extract_status_metrics(
                parse_json_stdout(sandbox.run_cli(["--status", "--json"]), "[S01] status after SePay")
            )
            self.assertAlmostEqual(st["verified_usd"] or 0.0, round(249000 / DEFAULT_VND_PER_USD, 2), delta=0.05)

            # 4. Build & verify fulfillment combo-tong-ket-2026-release.zip + both .xlsx workbooks
            build_rel(REPO_ROOT / "products", sandbox.dist_dir)
            combo_zip = sandbox.dist_dir / "combo-tong-ket-2026-release.zip"
            inspect_release_zip(combo_zip, req_tag="[S01]")
            unpack = sandbox.root / "unpack_s01"
            with zipfile.ZipFile(combo_zip, "r") as zf:
                zf.extractall(unpack)
            xlsx_files = sorted(unpack.rglob("*.xlsx"))
            self.assertGreaterEqual(len(xlsx_files), 2)
            for xf in xlsx_files:
                wb = inspect_xlsx(xf, req_tag="[S01]")
                self.assertEqual(wb.error_cells, ())
                self.assertGreaterEqual(len(wb.formulas), 3)
        assert_repo_dirs_unchanged(before, context="[S01]")

    def test_scenario_02_vn_freelancer_scope_estimator_to_pro_apps_via_mb_email(self) -> None:
        """[S02] VN Freelancer: Free Tools -> VietQR Memos -> MB Bank Email Parse -> CLI Record Verified (198k ≈ $7.66) -> Both Pro ZIPs."""
        build_sf = import_contract_symbol("scripts.build_storefront", "build_storefront", "[S02]")
        build_rel = import_contract_symbol("scripts.build_releases", "build_all_releases", "[S02]")
        parse_mb = import_contract_symbol("orchestrator.integrations", "parse_mb_bank_credit_text", "[S02]")

        with IsolatedStudioEnv() as sandbox:
            build_sf(output_dir=sandbox.docs_dir, env=sandbox.clean_env())
            self.assertTrue((sandbox.docs_dir / "tools" / "scope-estimator.html").exists())
            self.assertTrue((sandbox.docs_dir / "tools" / "billcraft-lite.html").exists())
            sf_html = (sandbox.docs_dir / "index.html").read_text(encoding="utf-8")
            self.assertIn("AIS SCOPESHIELD", sf_html)
            self.assertIn("AIS BILLCRAFT", sf_html)

            # Parse 2 realistic Vietnamese MB Bank incoming credit emails
            emails = [
                ("mb-s02-1", "MB Bank thong bao: TK 0000111222 GD: +99,000 VND. Noi dung: AIS SCOPESHIELD FL01"),
                ("mb-s02-2", "MB Bank thong bao: TK 0000111222 GD: +99,000 VND. Noi dung: AIS BILLCRAFT FL01"),
            ]
            for msg_id, body in emails:
                alert = parse_mb(msg_id, body)
                self.assertIsNotNone(alert, f"[S02] Failed to parse MB alert {msg_id}")
                parse_json_stdout(
                    sandbox.run_cli(
                        [
                            "--record-sale-vnd",
                            str(alert.amount_vnd),
                            "--product",
                            alert.product_slug,
                            "--buyer",
                            "freelancer@example.vn",
                            "--ref",
                            msg_id,
                            "--verified",
                        ]
                    ),
                    f"[S02] record verified {msg_id}",
                )

            st = extract_status_metrics(
                parse_json_stdout(sandbox.run_cli(["--status", "--json"]), "[S02] status after 2 Pro sales")
            )
            self.assertAlmostEqual(st["verified_usd"] or 0.0, round(198000 / DEFAULT_VND_PER_USD, 2), delta=0.05)

            # Build & verify both Pro release ZIPs + USER_GUIDE.md
            build_rel(REPO_ROOT / "products", sandbox.dist_dir)
            for slug in ("billcraft-pro", "freelance-scope-shield-kit"):
                info = inspect_release_zip(sandbox.dist_dir / f"{slug}-release.zip", req_tag=f"[S02/{slug}]")
                self.assertTrue(any("user_guide" in m.lower() for m in info["members"]))

    def test_scenario_03_smb_owner_24h_custom_setup_deposit_and_final_payment(self) -> None:
        """[S03] SMB Owner 24h Custom Setup Pro (890k): Encoded Account Name -> 50% Deposit + 50% Balance SePay -> ~$34.43 -> Intake Kit & GAS."""
        build_sf = import_contract_symbol("scripts.build_storefront", "build_storefront", "[S03]")
        build_rel = import_contract_symbol("scripts.build_releases", "build_all_releases", "[S03]")

        with IsolatedStudioEnv() as sandbox:
            build_sf(
                output_dir=sandbox.docs_dir,
                env=sandbox.clean_env({"VIETQR_ACCOUNT_NAME": "CONG TY TNHH STUDIO"}),
            )
            sf_html = (sandbox.docs_dir / "index.html").read_text(encoding="utf-8")
            self.assertIn("AIS SETUP890", sf_html)
            urls = extract_vietqr_urls(sf_html)
            self.assertTrue(any("CONG%20TY%20TNHH%20STUDIO" in u for u in urls), f"[S03] Encoded accountName missing: {urls[:2]}")

            env = sandbox.clean_env(
                {
                    "SEPAY_WEBHOOK_TOKEN": "sep-s03",
                    "SEPAY_API_KEY": "sep-s03",
                    "SEPAY_WEBHOOK_SECRET": "sep-s03",
                }
            )
            with DashboardServerProcess(env) as srv:
                for idx, ref in ((1, "S03-DEPOSIT"), (2, "S03-BALANCE")):
                    code, _, _ = http_request(
                        f"{srv.base_url}/webhooks/sepay",
                        method="POST",
                        body=json.dumps(
                            {
                                "id": 40300 + idx,
                                "gateway": "MBBank",
                                "transferType": "in",
                                "transferAmount": 445000,
                                "content": f"AIS SETUP890 {ref}",
                                "referenceCode": ref,
                            }
                        ),
                        headers={"Content-Type": "application/json", "Authorization": "Apikey sep-s03"},
                    )
                    self.assertEqual(code, 200)

            st = extract_status_metrics(
                parse_json_stdout(sandbox.run_cli(["--status", "--json"]), "[S03] status after 890k setup")
            )
            self.assertAlmostEqual(st["verified_usd"] or 0.0, round(890000 / DEFAULT_VND_PER_USD, 2), delta=0.08)

            build_rel(REPO_ROOT / "products", sandbox.dist_dir)
            combo_info = inspect_release_zip(sandbox.dist_dir / "combo-tong-ket-2026-release.zip", req_tag="[S03]")
            members_l = [m.lower() for m in combo_info["members"]]
            self.assertTrue(any(m.endswith(".gs") for m in members_l), "[S03] Missing Apps Script in deliverables")
            self.assertTrue(any(any(k in m for k in ("setup", "intake", "24h")) for m in members_l))

    def test_scenario_04_global_usd_buyer_fallback_then_payhip_kofi_activation(self) -> None:
        """[S04] Global USD Buyer Phase 1 (Zero-Broken-UI fallback) -> Phase 2 (Payhip+Ko-fi live links & $28 verified webhooks)."""
        build_sf = import_contract_symbol("scripts.build_storefront", "build_storefront", "[S04]")

        with IsolatedStudioEnv() as sandbox:
            # Phase 1: Unset Payhip & Ko-fi -> Guardrail #2 fallback
            d1 = sandbox.root / "phase1"
            build_sf(output_dir=d1, env=sandbox.clean_env({"PAYHIP_STORE_URL": "", "KOFI_PAGE_URL": ""}))
            doc1 = parse_html_doc((d1 / "index.html").read_text(encoding="utf-8"))
            for a in doc1.links:
                href = a.get("href", "")
                self.assertFalse(
                    is_dead_href(href),
                    f"[S04/Guardrail #2] Dead link href={href!r} rendered when Payhip/Ko-fi unset",
                )
            self.assertTrue(any(f"mailto:{DEFAULT_EMAIL}" in a.get("href", "").lower() for a in doc1.links))

            # Phase 2: Activate Payhip & Ko-fi URLs + receive $19 + $9 webhooks
            d2 = sandbox.root / "phase2"
            build_sf(
                output_dir=d2,
                env=sandbox.clean_env(
                    {
                        "PAYHIP_STORE_URL": "https://payhip.com/agentincomestudio",
                        "KOFI_PAGE_URL": "https://ko-fi.com/agentincomestudio",
                    }
                ),
            )
            doc2 = parse_html_doc((d2 / "index.html").read_text(encoding="utf-8"))
            hrefs2 = [a.get("href", "") for a in doc2.links]
            self.assertTrue(any("https://payhip.com/agentincomestudio" in h for h in hrefs2))
            self.assertTrue(any("https://ko-fi.com/agentincomestudio" in h for h in hrefs2))

            env = sandbox.clean_env(
                {
                    "PAYHIP_WEBHOOK_SECRET": "pay-s04",
                    "PAYHIP_API_KEY": "pay-s04",
                    "KOFI_VERIFICATION_TOKEN": "kofi-s04",
                }
            )
            with DashboardServerProcess(env) as srv:
                c1, _, _ = http_request(
                    f"{srv.base_url}/webhooks/payhip",
                    method="POST",
                    body=json.dumps(
                        {
                            "id": "s04-payhip-1",
                            "signature": payhip_signature("pay-s04"),
                            "price": 1900,
                            "amount": "19.00",
                            "currency": "USD",
                            "items": [{"product_name": "Combo 2026", "product_key": "combo-tong-ket-2026"}],
                        }
                    ),
                    headers={"Content-Type": "application/json"},
                )
                self.assertEqual(c1, 200)

                c2, _, _ = http_request(
                    f"{srv.base_url}/webhooks/kofi",
                    method="POST",
                    body=urllib.parse.urlencode(
                        {
                            "data": json.dumps(
                                {
                                    "verification_token": "kofi-s04",
                                    "message_id": "s04-kofi-1",
                                    "type": "Shop Order",
                                    "amount": "9.00",
                                    "currency": "USD",
                                    "shop_items": [{"direct_link_code": "billcraft-pro"}],
                                }
                            )
                        }
                    ).encode("utf-8"),
                    headers={"Content-Type": "application/x-www-form-urlencoded"},
                )
                self.assertEqual(c2, 200)

            st = extract_status_metrics(
                parse_json_stdout(sandbox.run_cli(["--status", "--json"]), "[S04] status after $28 USD")
            )
            self.assertAlmostEqual(st["verified_usd"] or 0.0, 28.0, delta=0.05)

    def test_scenario_05_multi_channel_sprint_reaching_100_usd_verified_goal_gate(self) -> None:
        """[S05] Full $100 Sprint: Unverified $120 stays open -> Verified SePay + CLI + Ko-fi + Payhip cross $100 -> Goal gate closes."""
        with IsolatedStudioEnv() as sandbox:
            # 1. Unverified 3.1M VND (~$120) must NOT close goal
            parse_json_stdout(
                sandbox.run_cli(
                    [
                        "--record-sale-vnd",
                        "3100000",
                        "--product",
                        "setup-automation-24h",
                        "--buyer",
                        "unverified@example.com",
                        "--ref",
                        "S05-UNVER",
                    ]
                ),
                "[S05] unverified $120",
            )
            st0 = extract_status_metrics(
                parse_json_stdout(sandbox.run_cli(["--status", "--json"]), "[S05] check open gate")
            )
            self.assertEqual(st0["verified_usd"], 0.0)
            self.assertIs(st0["goal_reached"], False)

            # 2. Stream verified multi-channel sales totaling > $100
            env = sandbox.clean_env(
                {
                    "SEPAY_WEBHOOK_TOKEN": "sep-s05",
                    "SEPAY_API_KEY": "sep-s05",
                    "SEPAY_WEBHOOK_SECRET": "sep-s05",
                    "KOFI_VERIFICATION_TOKEN": "kofi-s05",
                    "PAYHIP_WEBHOOK_SECRET": "pay-s05",
                    "PAYHIP_API_KEY": "pay-s05",
                }
            )
            with DashboardServerProcess(env) as srv:
                # SePay: 890,000 VND (~$34.43)
                self.assertEqual(
                    http_request(
                        f"{srv.base_url}/webhooks/sepay",
                        method="POST",
                        body=json.dumps(
                            {
                                "id": 40501,
                                "gateway": "MBBank",
                                "transferType": "in",
                                "transferAmount": 890000,
                                "content": "AIS SETUP890 S05",
                                "referenceCode": "S05-SEP1",
                            }
                        ),
                        headers={"Content-Type": "application/json", "Authorization": "Apikey sep-s05"},
                    )[0],
                    200,
                )
                # Ko-fi: $19.00
                self.assertEqual(
                    http_request(
                        f"{srv.base_url}/webhooks/kofi",
                        method="POST",
                        body=urllib.parse.urlencode(
                            {
                                "data": json.dumps(
                                    {
                                        "verification_token": "kofi-s05",
                                        "message_id": "s05-kofi",
                                        "type": "Shop Order",
                                        "amount": "19.00",
                                        "currency": "USD",
                                        "shop_items": [{"direct_link_code": "combo-tong-ket-2026"}],
                                    }
                                )
                            }
                        ).encode("utf-8"),
                        headers={"Content-Type": "application/x-www-form-urlencoded"},
                    )[0],
                    200,
                )
                # Payhip: $19.00
                self.assertEqual(
                    http_request(
                        f"{srv.base_url}/webhooks/payhip",
                        method="POST",
                        body=json.dumps(
                            {
                                "id": "s05-payhip",
                                "signature": payhip_signature("pay-s05"),
                                "price": 1900,
                                "amount": "19.00",
                                "currency": "USD",
                                "items": [{"product_name": "Combo 2026", "product_key": "combo-tong-ket-2026"}],
                            }
                        ),
                        headers={"Content-Type": "application/json"},
                    )[0],
                    200,
                )

            # CLI verified sale: 750,000 VND (~$29.01) -> Cumulative ~$101.44 >= $100.00!
            parse_json_stdout(
                sandbox.run_cli(
                    [
                        "--record-sale-vnd",
                        "750000",
                        "--product",
                        "setup-may-do-24h",
                        "--buyer",
                        "cli@example.vn",
                        "--ref",
                        "S05-CLI1",
                        "--verified",
                    ]
                ),
                "[S05] CLI verified push over $100",
            )
            st_done = extract_status_metrics(
                parse_json_stdout(sandbox.run_cli(["--status", "--json"]), "[S05] check closed gate")
            )
            self.assertGreaterEqual(st_done["verified_usd"] or 0.0, 100.0)
            self.assertIs(st_done["goal_reached"], True)

            # main.py --once (without --force) respects completion gate
            once_res = parse_json_stdout(sandbox.run_cli(["--once"]), "[S05] --once after goal reached")
            self.assertTrue(
                any(k in str(once_res.get("status", "")).lower() for k in ("goal", "reached", "complete", "skip")),
                f"[S05] --once did not respect reached $100 goal gate: {once_res}",
            )

    def test_scenario_06_duplicate_outgoing_malformed_and_unauth_webhook_resilience(self) -> None:
        """[S06] Adversarial Payment Stream: unauth + malformed + outgoing SePay + 3x valid replay + debit email -> EXACTLY 1 verified sale."""
        parse_mb = import_contract_symbol("orchestrator.integrations", "parse_mb_bank_credit_text", "[S06]")
        with IsolatedStudioEnv() as sandbox:
            env = sandbox.clean_env(
                {
                    "AIS_DASHBOARD_TOKEN": "s06-dash",
                    "DASHBOARD_TOKEN": "s06-dash",
                    "SEPAY_WEBHOOK_TOKEN": "s06-sep",
                    "SEPAY_API_KEY": "s06-sep",
                    "SEPAY_WEBHOOK_SECRET": "s06-sep",
                }
            )
            with DashboardServerProcess(env) as srv:
                # 1. Unauthorized mutating POST /api/revenue blocked & token never leaked in GET /
                c_home, _, home_raw = http_request(f"{srv.base_url}/")
                self.assertEqual(c_home, 200)
                self.assertNotIn("s06-dash", home_raw.decode("utf-8", errors="ignore"))
                self.assertIn(
                    http_request(
                        f"{srv.base_url}/api/revenue",
                        method="POST",
                        body=json.dumps(
                            {
                                "source": "vietqr_manual",
                                "product_slug": "combo-tong-ket-2026",
                                "amount_usd": 99.0,
                                "amount_vnd": 2559150,
                                "currency": "VND",
                            }
                        ),
                        headers={"Content-Type": "application/json"},
                    )[0],
                    (401, 403),
                )
                # 2. Malformed JSON
                self.assertIn(
                    http_request(
                        f"{srv.base_url}/webhooks/sepay",
                        method="POST",
                        body=b"{not-json",
                        headers={"Content-Type": "application/json", "Authorization": "Apikey s06-sep"},
                    )[0],
                    (400, 401, 403),
                )
                # 3. Outgoing transfer
                http_request(
                    f"{srv.base_url}/webhooks/sepay",
                    method="POST",
                    body=json.dumps(
                        {
                            "id": 40601,
                            "gateway": "MBBank",
                            "transferType": "out",
                            "transferAmount": 500000,
                            "content": "AIS COMBO2026",
                            "referenceCode": "S06-OUT",
                        }
                    ),
                    headers={"Content-Type": "application/json", "Authorization": "Apikey s06-sep"},
                )
                # 4. Valid incoming credit replayed 3 times
                valid_body = json.dumps(
                    {
                        "id": 40602,
                        "gateway": "MBBank",
                        "transferType": "in",
                        "transferAmount": 249000,
                        "content": "AIS COMBO2026 S06",
                        "referenceCode": "S06-VALID",
                    }
                )
                for _ in range(3):
                    self.assertEqual(
                        http_request(
                            f"{srv.base_url}/webhooks/sepay",
                            method="POST",
                            body=valid_body,
                            headers={"Content-Type": "application/json", "Authorization": "Apikey s06-sep"},
                        )[0],
                        200,
                    )

            # 5. Outgoing MB Bank debit email rejected
            self.assertIsNone(parse_mb("s06-debit", "MB Bank GD: -249,000 VND ND: AIS COMBO2026"))

            # 6. Final ledger counts EXACTLY 1 verified sale (~$9.63)
            st = extract_status_metrics(
                parse_json_stdout(sandbox.run_cli(["--status", "--json"]), "[S06] final verified ledger")
            )
            self.assertAlmostEqual(st["verified_usd"] or 0.0, round(249000 / DEFAULT_VND_PER_USD, 2), delta=0.05)

    def test_scenario_07_custom_fx_and_white_label_domain_deployment(self) -> None:
        """[S07] Custom Domain & FX Deployment: serve over StaticSiteServer, GET all routes (200), normalized URLs, 26k FX, encoded name, valid PNG."""
        build_sf = import_contract_symbol("scripts.build_storefront", "build_storefront", "[S07]")
        with IsolatedStudioEnv() as sandbox:
            build_sf(
                output_dir=sandbox.docs_dir,
                env=sandbox.clean_env(
                    {
                        "SITE_BASE_URL": "https://tools.example.vn/studio",
                        "AIS_VND_PER_USD": "26000",
                        "VIETQR_ACCOUNT_NAME": "EXAMPLE STUDIO CO",
                        "OWNER_ZALO": "0901234567",
                        "OWNER_EMAIL": "hello@example.vn",
                    }
                ),
            )
            with StaticSiteServer(sandbox.docs_dir) as site:
                routes = [
                    "/",
                    "/robots.txt",
                    "/sitemap.xml",
                    "/favicon.svg",
                    "/og-preview.png",
                    "/tools/shopee-hkd-2026.html",
                    "/tools/billcraft-lite.html",
                    "/tools/scope-estimator.html",
                ]
                bodies: dict[str, bytes] = {}
                for r in routes:
                    code, _, data = http_request(f"{site.base_url}{r}")
                    self.assertEqual(code, 200, f"[S07] Static route {r} returned HTTP {code}")
                    bodies[r] = data

                home = bodies["/"].decode("utf-8")
                robots = bodies["/robots.txt"].decode("utf-8")
                sitemap = bodies["/sitemap.xml"].decode("utf-8")
                self.assertNotIn("tools.example.vn/studio//", home)
                self.assertNotIn("tools.example.vn/studio//", robots)
                self.assertNotIn("tools.example.vn/studio//", sitemap)
                self.assertIn("https://tools.example.vn/studio/sitemap.xml", robots)
                self.assertTrue("26,000" in home or "26.000" in home or "26000" in home)
                self.assertTrue(any("EXAMPLE%20STUDIO%20CO" in u for u in extract_vietqr_urls(home)))
                png_info = parse_png_header(bodies["/og-preview.png"])
                self.assertEqual((png_info["width"], png_info["height"]), (1200, 630))


if __name__ == "__main__":
    unittest.main()
