"""Tier 1 E2E (Happy-Path): Webhooks (Ko-fi, Payhip, SePay), Dashboard Auth, Gmail/Drive & Packaging (F6–F8)."""

from __future__ import annotations

import json
import unittest
import urllib.parse

from tests.e2e._helpers import (
    CANONICAL_OFFERS,
    DEFAULT_VND_PER_USD,
    LEGACY_MEMO_MAP,
    DashboardServerProcess,
    IsolatedStudioEnv,
    extract_status_metrics,
    extract_vietqr_urls,
    http_request,
    import_contract_symbol,
    inspect_release_zip,
    payhip_signature,
)


class TestTier1WebhooksIntegrations(unittest.TestCase):
    """Tier 1 feature coverage for F6, F7, F8."""

    def test_t1_01_kofi_webhook_shop_items_and_currency_conversion(self) -> None:
        """[F8] /webhooks/kofi handles shop_items and converts non-USD currency accurately."""
        with IsolatedStudioEnv() as sandbox:
            env = sandbox.clean_env({"KOFI_VERIFICATION_TOKEN": "tok-kofi-t1"})
            with DashboardServerProcess(env) as srv:
                # 1. USD Shop Order with shop_items
                usd_payload = {
                    "verification_token": "tok-kofi-t1",
                    "message_id": "kofi-msg-usd-1",
                    "type": "Shop Order",
                    "amount": "9.00",
                    "currency": "USD",
                    "from_name": "Alice Global",
                    "shop_items": [{"direct_link_code": "billcraft-pro", "quantity": 1}],
                }
                body1 = urllib.parse.urlencode({"data": json.dumps(usd_payload)}).encode("utf-8")
                code1, _, raw1 = http_request(
                    f"{srv.base_url}/webhooks/kofi",
                    method="POST",
                    body=body1,
                    headers={"Content-Type": "application/x-www-form-urlencoded"},
                )
                self.assertEqual(
                    code1,
                    200,
                    f"[F8] Ko-fi USD shop_items webhook failed ({code1}): {raw1[:300]!r}",
                )

                # 2. Non-USD currency (VND or EUR) conversion
                vnd_payload = {
                    "verification_token": "tok-kofi-t1",
                    "message_id": "kofi-msg-eur-2",
                    "type": "Shop Order",
                    "amount": "10.00",
                    "currency": "EUR",
                    "from_name": "Hans EU",
                    "shop_items": [{"direct_link_code": "combo-tong-ket-2026", "quantity": 1}],
                }
                body2 = urllib.parse.urlencode({"data": json.dumps(vnd_payload)}).encode("utf-8")
                code2, _, raw2 = http_request(
                    f"{srv.base_url}/webhooks/kofi",
                    method="POST",
                    body=body2,
                    headers={"Content-Type": "application/x-www-form-urlencoded"},
                )
                self.assertEqual(
                    code2,
                    200,
                    f"[F8] Ko-fi EUR shop_items webhook failed ({code2}): {raw2[:300]!r}",
                )

                st_code, _, st_raw = http_request(f"{srv.base_url}/api/status")
                self.assertEqual(st_code, 200)
                metrics = extract_status_metrics(json.loads(st_raw.decode("utf-8")))
                # $9.00 USD + 10 EUR (converted to USD > $10.00, typically ~$10.5-$11.5) => > $19.00
                self.assertGreater(
                    metrics["verified_usd"] or 0.0,
                    19.0,
                    f"[F8] Expected USD+converted EUR verified_usd > 19.0, got {metrics}",
                )

    def test_t1_02_payhip_webhook_valid_secret_records_verified_sale(self) -> None:
        """[F8] /webhooks/payhip verifies Payhip SHA256 signature and records verified sale."""
        secret = "sec-payhip-t1"
        with IsolatedStudioEnv() as sandbox:
            env = sandbox.clean_env(
                {"PAYHIP_WEBHOOK_SECRET": secret, "PAYHIP_API_KEY": secret}
            )
            with DashboardServerProcess(env) as srv:
                payload = {
                    "id": "payhip-tx-001",
                    "type": "paid",
                    "signature": payhip_signature(secret),
                    "price": 1900,  # Payhip sends price in cents (1900 = $19.00) or float 19.00
                    "amount": "19.00",
                    "currency": "USD",
                    "email": "globalbuyer@example.com",
                    "items": [{"product_name": "Combo Tong Ket 2026", "product_key": "combo-tong-ket-2026"}],
                }
                code, _, raw = http_request(
                    f"{srv.base_url}/webhooks/payhip",
                    method="POST",
                    body=json.dumps(payload),
                    headers={"Content-Type": "application/json"},
                )
                self.assertEqual(
                    code,
                    200,
                    f"[F8] Valid /webhooks/payhip returned {code}: {raw[:300]!r}",
                )

                st_code, _, st_raw = http_request(f"{srv.base_url}/api/status")
                self.assertEqual(st_code, 200)
                metrics = extract_status_metrics(json.loads(st_raw.decode("utf-8")))
                self.assertAlmostEqual(
                    metrics["verified_usd"] or 0.0,
                    19.0,
                    delta=0.05,
                    msg=f"[F8] Expected Payhip $19.00 sale to credit verified_usd≈19.0, got {metrics}",
                )

    def test_t1_03_sepay_webhook_mb_bank_credit_records_verified_vnd(self) -> None:
        """[F8, Contract §1] /webhooks/sepay records incoming MB Bank VND credit using 25,850 FX."""
        sepay_key = "sepay-secret-t1"
        with IsolatedStudioEnv() as sandbox:
            env = sandbox.clean_env(
                {
                    "SEPAY_WEBHOOK_TOKEN": sepay_key,
                    "SEPAY_API_KEY": sepay_key,
                    "SEPAY_WEBHOOK_SECRET": sepay_key,
                }
            )
            with DashboardServerProcess(env) as srv:
                payload = {
                    "id": 99001,
                    "gateway": "MBBank",
                    "transactionDate": "2026-11-29 19:00:00",
                    "accountNumber": "0000111222",
                    "code": "AIS COMBO2026",
                    "content": "AIS COMBO2026 ORD01",
                    "transferType": "in",
                    "transferAmount": 249000,
                    "referenceCode": "FT26333001",
                }
                code, _, raw = http_request(
                    f"{srv.base_url}/webhooks/sepay",
                    method="POST",
                    body=json.dumps(payload),
                    headers={
                        "Content-Type": "application/json",
                        "Authorization": f"Apikey {sepay_key}",
                    },
                )
                self.assertEqual(
                    code,
                    200,
                    f"[F8] Valid /webhooks/sepay returned {code}: {raw[:300]!r}",
                )

                st_code, _, st_raw = http_request(f"{srv.base_url}/api/status")
                self.assertEqual(st_code, 200)
                metrics = extract_status_metrics(json.loads(st_raw.decode("utf-8")))
                expected_usd = round(249000 / DEFAULT_VND_PER_USD, 2)
                self.assertAlmostEqual(
                    metrics["verified_usd"] or 0.0,
                    expected_usd,
                    delta=0.05,
                    msg=f"[F8/Contract §1] Expected verified_usd≈{expected_usd} for 249,000 VND, got {metrics}",
                )

    def test_t1_04_dashboard_auth_token_enforced_and_allows_valid_token(self) -> None:
        """[F8] Optional dashboard auth token blocks unauthorized mutating POST /api/*, never leaks into HTML, and allows Bearer/X-Dashboard-Token."""
        token = "dash-tok-secret-123"
        with IsolatedStudioEnv() as sandbox:
            env = sandbox.clean_env(
                {"AIS_DASHBOARD_TOKEN": token, "DASHBOARD_TOKEN": token}
            )
            with DashboardServerProcess(env) as srv:
                # 1. Rendered GET / HTML must NEVER leak the secret auth token
                home_code, _, home_body = http_request(f"{srv.base_url}/")
                self.assertEqual(home_code, 200, f"[F8] GET / returned {home_code}")
                self.assertNotIn(
                    token,
                    home_body.decode("utf-8", errors="ignore"),
                    "[F8/Security] Dashboard auth token leaked into rendered GET / HTML!",
                )

                # 2. Unauthorized mutating POST /api/revenue rejected with 401/403 and zero DB mutation
                rev_payload = json.dumps(
                    {
                        "source": "vietqr_manual",
                        "product_slug": "combo-tong-ket-2026",
                        "amount_usd": 50.0,
                        "amount_vnd": 1292500,
                        "currency": "VND",
                    }
                )
                unauth_rev, _, unauth_rev_body = http_request(
                    f"{srv.base_url}/api/revenue",
                    method="POST",
                    body=rev_payload,
                    headers={"Content-Type": "application/json"},
                )
                self.assertIn(
                    unauth_rev,
                    (401, 403),
                    f"[F8] Expected 401/403 on unauthorized POST /api/revenue, got {unauth_rev}: {unauth_rev_body[:200]!r}",
                )

                # Unauthorized POST /api/pivots/evaluate also rejected
                unauth_piv, _, unauth_piv_body = http_request(
                    f"{srv.base_url}/api/pivots/evaluate",
                    method="POST",
                    body="{}",
                    headers={"Content-Type": "application/json"},
                )
                self.assertIn(
                    unauth_piv,
                    (401, 403),
                    f"[F8] Expected 401/403 on unauthorized POST /api/pivots/evaluate, got {unauth_piv}: {unauth_piv_body[:200]!r}",
                )

                # Confirm zero DB state change after unauthorized POST /api/revenue
                st_code, _, st_body = http_request(
                    f"{srv.base_url}/api/status",
                    headers={"Authorization": f"Bearer {token}", "X-Dashboard-Token": token},
                )
                self.assertEqual(st_code, 200)
                st_metrics = extract_status_metrics(json.loads(st_body.decode("utf-8")))
                self.assertEqual(
                    st_metrics["verified_usd"],
                    0.0,
                    f"[F8] Unauthorized POST /api/revenue mutated verified_usd: {st_metrics}",
                )
                self.assertEqual(
                    st_metrics["total_usd"],
                    0.0,
                    f"[F8] Unauthorized POST /api/revenue mutated total_usd: {st_metrics}",
                )

                # 3. Valid Authorization: Bearer <token> accepted with 200
                auth_bearer, _, bearer_body = http_request(
                    f"{srv.base_url}/api/pivots/evaluate",
                    method="POST",
                    body="{}",
                    headers={
                        "Content-Type": "application/json",
                        "Authorization": f"Bearer {token}",
                    },
                )
                self.assertEqual(
                    auth_bearer,
                    200,
                    f"[F8] Expected 200 with Authorization: Bearer token, got {auth_bearer}: {bearer_body[:200]!r}",
                )
                json.loads(bearer_body.decode("utf-8"))

                # 4. Valid X-Dashboard-Token header also accepted with 200
                auth_hdr, _, hdr_body = http_request(
                    f"{srv.base_url}/api/pivots/evaluate",
                    method="POST",
                    body="{}",
                    headers={
                        "Content-Type": "application/json",
                        "X-Dashboard-Token": token,
                    },
                )
                self.assertEqual(
                    auth_hdr,
                    200,
                    f"[F8] Expected 200 with X-Dashboard-Token header, got {auth_hdr}: {hdr_body[:200]!r}",
                )
                json.loads(hdr_body.decode("utf-8"))

    def test_t1_05_mb_bank_parser_all_6_new_memos_and_5_legacy_memos(self) -> None:
        """[F7, Contract §1] parse_mb_bank_credit_text parses all 6 canonical memos and 5 legacy memos at 25,850 FX."""
        parse_fn = import_contract_symbol(
            "orchestrator.integrations", "parse_mb_bank_credit_text", "[F7]"
        )

        # All 6 canonical offers
        for slug, offer in CANONICAL_OFFERS.items():
            vnd = offer["price_vnd"]
            memo = offer["memo"]
            text = (
                f"MB Bank thong bao bien dong so du: TK 0000111222 "
                f"GD: +{vnd:,} VND luc 29/11/2026. ND: {memo} ORD99"
            )
            alert = parse_fn(f"msg-{slug}", text)
            self.assertIsNotNone(
                alert,
                f"[F7/Contract §1] Failed to parse canonical memo {memo!r} for {slug}",
            )
            self.assertEqual(alert.product_slug, slug, f"[F7] Wrong slug for memo {memo!r}")
            self.assertEqual(alert.amount_vnd, vnd, f"[F7] Wrong amount_vnd for {slug}")
            self.assertAlmostEqual(
                alert.amount_usd,
                round(vnd / DEFAULT_VND_PER_USD, 2),
                places=2,
                msg=f"[F7/Contract §1] Expected default 25,850 VND/USD FX for {slug}, got {alert.amount_usd}",
            )

        # All 5 legacy memo tags
        for legacy_tag, expected_slug in LEGACY_MEMO_MAP.items():
            text = f"MB Bank: TK 0000111222 GD: +99,000 VND. Noi dung: {legacy_tag} BUYER1"
            alert = parse_fn(f"msg-legacy-{legacy_tag}", text)
            self.assertIsNotNone(
                alert, f"[F7/Contract §1] Failed to parse legacy memo tag {legacy_tag!r}"
            )
            self.assertEqual(
                alert.product_slug,
                expected_slug,
                f"[F7] Legacy tag {legacy_tag!r} resolved to {alert.product_slug!r} != {expected_slug!r}",
            )

    def test_t1_06_sync_orders_dry_run_reads_fake_gmail_without_mutating(self) -> None:
        """[F7, Contract §4] main.py --sync-orders --dry-run uses readonly fake gmail with zero mutations."""
        fake_messages = [
            {
                "id": "gmail-t1-001",
                "subject": "Bien dong so du MB Bank",
                "snippet": "TK 0000111222 GD: +249,000 VND ND: AIS COMBO2026",
                "body": "MB Bank thong bao: TK 0000111222 GD: +249,000 VND. Noi dung: AIS COMBO2026 ORD1",
            }
        ]
        with IsolatedStudioEnv() as sandbox:
            proc = sandbox.run_cli(
                ["--sync-orders", "--dry-run"],
                env_overrides={
                    "FAKE_GMAIL_SEARCH_JSON": json.dumps(fake_messages),
                    "FAKE_GMAIL_GET_JSON": json.dumps(fake_messages[0]),
                },
            )
            self.assertEqual(
                proc.returncode,
                0,
                f"[F7/Contract §4] --sync-orders --dry-run exited {proc.returncode}: "
                f"stdout={proc.stdout[:300]} stderr={proc.stderr[:300]}",
            )
            calls = sandbox.read_cli_calls()
            mutate_calls = [c for c in calls if c["bin"] == "gmail" and "mutate" in c["argv"]]
            self.assertEqual(
                mutate_calls,
                [],
                f"[F7] --sync-orders --dry-run MUST NOT invoke gmail mutate: {mutate_calls}",
            )
            combined_out = (proc.stdout + proc.stderr).lower()
            self.assertTrue(
                "combo" in combined_out or "249" in combined_out,
                f"[F7] Expected --sync-orders --dry-run output to report detected combo/249k order: {combined_out[:400]}",
            )

    def test_t1_07_sync_drive_dry_run_plans_uploads_without_mutating(self) -> None:
        """[F7, Contract §4] main.py --sync-drive --dry-run plans uploads without calling gdrive mutate."""
        with IsolatedStudioEnv() as sandbox:
            (sandbox.dist_dir / "billcraft-pro-release.zip").write_bytes(b"PK\x05\x06" + b"\x00" * 18)
            (sandbox.dist_dir / "combo-tong-ket-2026-release.zip").write_bytes(b"PK\x05\x06" + b"\x00" * 18)

            proc = sandbox.run_cli(
                ["--sync-drive", "--folder-id", "TEST_FOLDER_ID", "--dry-run"]
            )
            self.assertEqual(
                proc.returncode,
                0,
                f"[F7/Contract §4] --sync-drive --dry-run exited {proc.returncode}: "
                f"stdout={proc.stdout[:300]} stderr={proc.stderr[:300]}",
            )
            calls = sandbox.read_cli_calls()
            upload_calls = [
                c
                for c in calls
                if c["bin"] == "gdrive" and "mutate" in c["argv"] and "upload" in c["argv"]
            ]
            self.assertEqual(
                upload_calls,
                [],
                f"[F7] --sync-drive --dry-run MUST NOT call gdrive mutate upload: {upload_calls}",
            )
            self.assertTrue(
                "billcraft-pro-release.zip" in proc.stdout
                or "combo-tong-ket-2026-release.zip" in proc.stdout,
                f"[F7] Expected planned files in --sync-drive --dry-run stdout: {proc.stdout[:400]}",
            )

    def test_t1_08_product_builder_manifest_sha256_and_url_encoded_account_name(self) -> None:
        """[F6, Contract §2] Packaged release manifest matches exact ZIP contents, SHA256s, and URL-encoded accountName."""
        with IsolatedStudioEnv() as sandbox:
            env_overrides = {
                "VIETQR_BANK_ID": "MB",
                "VIETQR_ACCOUNT_NO": "0000999888",
                "VIETQR_ACCOUNT_NAME": "NGUYEN VAN TEST",
            }
            proc = sandbox.run_cli(
                ["--once", "--force", "--niche", "billcraft-pro"],
                env_overrides=env_overrides,
            )
            self.assertEqual(
                proc.returncode,
                0,
                f"[F6] --once --force --niche billcraft-pro failed: {proc.stderr[:300]}",
            )
            zips = list(sandbox.dist_dir.rglob("*.zip"))
            self.assertTrue(zips, f"[F6] No release ZIP produced in {sandbox.dist_dir}")
            inspect_release_zip(zips[0], req_tag="[F6]", strict_manifest_keys=False)

            # Verify generated sales_page_vietqr.html in sandbox.dist_dir URL-encodes accountName
            sales_pages = list(sandbox.dist_dir.rglob("*vietqr*.html"))
            self.assertTrue(
                sales_pages,
                f"[F6] ProductBuilderAgent did not generate *vietqr*.html in {sandbox.dist_dir}",
            )
            html_text = sales_pages[0].read_text(encoding="utf-8")
            urls = extract_vietqr_urls(html_text)
            self.assertTrue(urls, f"[F6] No VietQR URL found in {sales_pages[0]}")
            self.assertTrue(
                any("NGUYEN%20VAN%20TEST" in u or "NGUYEN+VAN+TEST" in u for u in urls),
                f"[F6] accountName was not URL-encoded in VietQR URL(s): {urls}",
            )


if __name__ == "__main__":
    unittest.main()
