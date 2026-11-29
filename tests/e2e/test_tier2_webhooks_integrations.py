"""Tier 2 E2E (Boundary/Edge/Negative): Webhooks, MB Bank Parser, Sync Safety & VietQR Encoding (F6–F8, Guardrail #1)."""

from __future__ import annotations

import json
import unittest
import urllib.parse

from tests.e2e._helpers import (
    DEFAULT_VND_PER_USD,
    DashboardServerProcess,
    IsolatedStudioEnv,
    contains_forbidden_holder_name,
    extract_status_metrics,
    extract_vietqr_urls,
    http_request,
    import_contract_symbol,
    parse_json_stdout,
    payhip_signature,
)


class TestTier2WebhooksIntegrations(unittest.TestCase):
    """Tier 2 boundary and negative cases for F6–F8 and Guardrail #1."""

    def test_t2_01_mb_bank_parser_rejects_outgoing_debits_zero_and_unrelated(self) -> None:
        """[F7] parse_mb_bank_credit_text returns None on outgoing debits, zero amount, empty, and unrelated credits."""
        parse_fn = import_contract_symbol(
            "orchestrator.integrations", "parse_mb_bank_credit_text", "[F7]"
        )
        negative_cases = [
            ("debit-minus-gd", "MB Bank: TK 0000111222 GD: -249,000 VND luc 29/11. ND: AIS COMBO2026"),
            ("debit-chuyen-di", "Chuyen khoan di So tien: -99,000 VND ND: AIS BILLCRAFT"),
            ("debit-bi-tru", "Tai khoan bi tru 99,000 VND thanh toan AIS BILLCRAFT"),
            ("debit-ghi-no", "Thong bao ghi no So tien: 249,000 VND ND: AIS COMBO2026"),
            ("unrelated-memo", "MB Bank: TK 0000111222 GD: +500,000 VND ND: TIEN AN TRUA"),
            ("zero-vnd", "MB Bank: TK 0000111222 GD: +0 VND ND: AIS BILLCRAFT"),
            ("empty-body", ""),
        ]
        for label, text in negative_cases:
            with self.subTest(case=label):
                res = parse_fn(f"neg-{label}", text)
                self.assertIsNone(
                    res,
                    f"[F7] parse_mb_bank_credit_text MUST reject {label!r}, but returned {res!r}",
                )

    def test_t2_02_mb_bank_parser_handles_full_body_beyond_160_char_snippet(self) -> None:
        """[F7] Parses full email body (>450 chars) where credit amount & memo appear past char 300."""
        parse_fn = import_contract_symbol(
            "orchestrator.integrations", "parse_mb_bank_credit_text", "[F7]"
        )
        filler_header = (
            "Kinh gui Quy khach hang, Ngan hang TMCP Quan Doi (MB Bank) xin tran trong thong bao "
            "giao dich bien dong so du tai khoan thanh toan cua Quy khach duoc thuc hien thanh cong "
            "tren he thong ngan hang dien tu MBBank trong ngay 29/11/2026. Vui long xem chi tiet ben duoi:\n"
            + ("-" * 80)
            + "\n"
        )
        self.assertGreater(len(filler_header), 300)
        full_body = (
            filler_header
            + "So tai khoan: 0000111222\n"
            + "GD: +249,000 VND\n"
            + "Noi dung chuyen khoan: AIS COMBO2026 ORDER-LONG-99\n"
        )
        alert = parse_fn("msg-long-body", full_body)
        self.assertIsNotNone(alert, "[F7] Failed to parse credit appearing after char 300 in full body")
        self.assertEqual(alert.product_slug, "combo-tong-ket-2026")
        self.assertEqual(alert.amount_vnd, 249000)

    def test_t2_03_webhooks_malformed_json_and_garbage_bytes_return_400_no_crash(self) -> None:
        """[F8] Malformed JSON, empty body, and binary garbage return 400/401/403 (never 500) and keep server alive."""
        with IsolatedStudioEnv() as sandbox:
            env = sandbox.clean_env(
                {
                    "KOFI_VERIFICATION_TOKEN": "tok-k",
                    "PAYHIP_WEBHOOK_SECRET": "sec-p",
                    "SEPAY_WEBHOOK_TOKEN": "sec-s",
                    "SEPAY_API_KEY": "sec-s",
                    "SEPAY_WEBHOOK_SECRET": "sec-s",
                }
            )
            with DashboardServerProcess(env) as srv:
                for endpoint in ("/webhooks/kofi", "/webhooks/payhip", "/webhooks/sepay"):
                    for label, payload in (
                        ("broken-json", b"{broken"),
                        ("empty", b""),
                        ("binary-garbage", b"\xff\xfe\x00\x01garbage"),
                    ):
                        code, _, body = http_request(
                            f"{srv.base_url}{endpoint}",
                            method="POST",
                            body=payload,
                            headers={"Content-Type": "application/json"},
                        )
                        self.assertIn(
                            code,
                            (400, 401, 403),
                            f"[F8] {endpoint} with {label} returned unexpected HTTP {code} (must be 400/401/403, never 404/500): {body[:200]!r}",
                        )
                # Server must still respond 200 to /api/status
                st_code, _, _ = http_request(f"{srv.base_url}/api/status")
                self.assertEqual(st_code, 200, "[F8] Dashboard crashed after malformed webhook payloads")

    def test_t2_04_webhooks_reject_invalid_tokens_and_secrets(self) -> None:
        """[F8] Wrong verification token / signature / API key rejected with 401/403 and zero revenue credited."""
        with IsolatedStudioEnv() as sandbox:
            env = sandbox.clean_env(
                {
                    "KOFI_VERIFICATION_TOKEN": "real-kofi-tok",
                    "PAYHIP_WEBHOOK_SECRET": "real-payhip-sec",
                    "SEPAY_WEBHOOK_TOKEN": "real-sepay-key",
                    "SEPAY_API_KEY": "real-sepay-key",
                    "SEPAY_WEBHOOK_SECRET": "real-sepay-key",
                }
            )
            with DashboardServerProcess(env) as srv:
                # Wrong Ko-fi token
                c_kofi, _, _ = http_request(
                    f"{srv.base_url}/webhooks/kofi",
                    method="POST",
                    body=urllib.parse.urlencode(
                        {
                            "data": json.dumps(
                                {
                                    "verification_token": "WRONG",
                                    "message_id": "bad-k1",
                                    "amount": "50.00",
                                    "currency": "USD",
                                }
                            )
                        }
                    ).encode("utf-8"),
                    headers={"Content-Type": "application/x-www-form-urlencoded"},
                )
                self.assertIn(c_kofi, (401, 403), f"[F8] Bad Ko-fi token expected 401/403, got {c_kofi}")

                # Wrong Payhip signature
                c_payhip, _, _ = http_request(
                    f"{srv.base_url}/webhooks/payhip",
                    method="POST",
                    body=json.dumps(
                        {
                            "id": "bad-p1",
                            "signature": payhip_signature("WRONG-SECRET"),
                            "price": 1900,
                            "currency": "USD",
                        }
                    ),
                    headers={"Content-Type": "application/json"},
                )
                self.assertIn(c_payhip, (401, 403), f"[F8] Bad Payhip secret expected 401/403, got {c_payhip}")

                # Wrong SePay API key
                c_sepay, _, _ = http_request(
                    f"{srv.base_url}/webhooks/sepay",
                    method="POST",
                    body=json.dumps(
                        {
                            "id": 777,
                            "transferType": "in",
                            "transferAmount": 249000,
                            "content": "AIS COMBO2026",
                        }
                    ),
                    headers={
                        "Content-Type": "application/json",
                        "Authorization": "Apikey WRONG-KEY",
                    },
                )
                self.assertIn(c_sepay, (401, 403), f"[F8] Bad SePay key expected 401/403, got {c_sepay}")

                _, _, st_raw = http_request(f"{srv.base_url}/api/status")
                metrics = extract_status_metrics(json.loads(st_raw.decode("utf-8")))
                self.assertEqual(
                    metrics["verified_usd"],
                    0.0,
                    f"[F8] Unauthorized webhooks polluted verified_usd: {metrics}",
                )

    def test_t2_05_sepay_outgoing_transfer_rejected_and_webhook_retries_deduplicated(self) -> None:
        """[F8] SePay transferType='out' is ignored; duplicate SePay/Ko-fi/Payhip webhook deliveries count once."""
        with IsolatedStudioEnv() as sandbox:
            env = sandbox.clean_env(
                {
                    "KOFI_VERIFICATION_TOKEN": "tok-dedup",
                    "PAYHIP_WEBHOOK_SECRET": "sec-dedup",
                    "PAYHIP_API_KEY": "sec-dedup",
                    "SEPAY_WEBHOOK_TOKEN": "sep-dedup",
                    "SEPAY_API_KEY": "sep-dedup",
                    "SEPAY_WEBHOOK_SECRET": "sep-dedup",
                }
            )
            with DashboardServerProcess(env) as srv:
                # 1. Outgoing SePay transfer must be ignored
                out_payload = {
                    "id": 50001,
                    "gateway": "MBBank",
                    "transferType": "out",
                    "transferAmount": 500000,
                    "content": "AIS COMBO2026",
                    "referenceCode": "OUT-50001",
                }
                http_request(
                    f"{srv.base_url}/webhooks/sepay",
                    method="POST",
                    body=json.dumps(out_payload),
                    headers={"Content-Type": "application/json", "Authorization": "Apikey sep-dedup"},
                )
                _, _, st0 = http_request(f"{srv.base_url}/api/status")
                self.assertEqual(
                    extract_status_metrics(json.loads(st0.decode("utf-8")))["verified_usd"],
                    0.0,
                    "[F8] Outgoing SePay transfer (transferType='out') wrongly credited revenue!",
                )

                # 2. Duplicate incoming SePay (249,000 VND) x 2
                in_payload = {
                    "id": 50002,
                    "gateway": "MBBank",
                    "transferType": "in",
                    "transferAmount": 249000,
                    "content": "AIS COMBO2026",
                    "referenceCode": "IN-50002",
                }
                for _ in range(2):
                    c, _, _ = http_request(
                        f"{srv.base_url}/webhooks/sepay",
                        method="POST",
                        body=json.dumps(in_payload),
                        headers={"Content-Type": "application/json", "Authorization": "Apikey sep-dedup"},
                    )
                    self.assertEqual(c, 200)

                # 3. Duplicate Ko-fi ($9.00) x 2
                kofi_body = urllib.parse.urlencode(
                    {
                        "data": json.dumps(
                            {
                                "verification_token": "tok-dedup",
                                "message_id": "kofi-dup-99",
                                "type": "Shop Order",
                                "amount": "9.00",
                                "currency": "USD",
                                "shop_items": [{"direct_link_code": "billcraft-pro"}],
                            }
                        )
                    }
                ).encode("utf-8")
                for _ in range(2):
                    c, _, _ = http_request(
                        f"{srv.base_url}/webhooks/kofi",
                        method="POST",
                        body=kofi_body,
                        headers={"Content-Type": "application/x-www-form-urlencoded"},
                    )
                    self.assertEqual(c, 200)

                # 4. Duplicate Payhip ($10.00) x 2
                payhip_body = json.dumps(
                    {
                        "id": "payhip-dup-99",
                        "signature": payhip_signature("sec-dedup"),
                        "price": 1000,
                        "amount": "10.00",
                        "currency": "USD",
                        "items": [{"product_name": "Scope Shield", "product_key": "freelance-scope-shield-kit"}],
                    }
                )
                for _ in range(2):
                    c, _, _ = http_request(
                        f"{srv.base_url}/webhooks/payhip",
                        method="POST",
                        body=payhip_body,
                        headers={"Content-Type": "application/json"},
                    )
                    self.assertEqual(c, 200)

                _, _, st_final = http_request(f"{srv.base_url}/api/status")
                final_usd = extract_status_metrics(json.loads(st_final.decode("utf-8")))["verified_usd"]
                expected_usd = round(249000 / DEFAULT_VND_PER_USD, 2) + 9.0 + 10.0
                self.assertAlmostEqual(
                    final_usd or 0.0,
                    expected_usd,
                    delta=0.10,
                    msg=f"[F8] Duplicate webhook deliveries were double-counted! expected≈{expected_usd}, got={final_usd}",
                )

    def test_t2_06_sync_orders_never_sends_email_and_deduplicates_message_ids(self) -> None:
        """[F7, Guardrail] --sync-orders twice against identical message ID never sends email and deduplicates revenue."""
        fake_msg = {
            "id": "msg-dup-sync-1",
            "subject": "MB Bank Bien dong so du",
            "snippet": "GD: +249,000 VND ND: AIS COMBO2026",
            "body": "MB Bank: TK 0000111222 GD: +249,000 VND. ND: AIS COMBO2026 buyer@example.com",
        }
        with IsolatedStudioEnv() as sandbox:
            ov = {
                "FAKE_GMAIL_SEARCH_JSON": json.dumps([fake_msg]),
                "FAKE_GMAIL_GET_JSON": json.dumps(fake_msg),
            }
            p1 = sandbox.run_cli(["--sync-orders"], env_overrides=ov)
            self.assertEqual(p1.returncode, 0, f"[F7] 1st --sync-orders failed ({p1.returncode}): {p1.stderr[:300]}")
            p2 = sandbox.run_cli(["--sync-orders"], env_overrides=ov)
            self.assertEqual(p2.returncode, 0, f"[F7] 2nd --sync-orders failed ({p2.returncode}): {p2.stderr[:300]}")

            # Tripwire check: ZERO send commands ever issued
            calls = sandbox.read_cli_calls()
            send_calls = [
                c
                for c in calls
                if c["bin"] == "gmail"
                and any(t in c["argv"] for t in ("send", "send-draft", "send-with-attachment"))
            ]
            self.assertEqual(send_calls, [], f"[F7/Guardrail] --sync-orders MUST NEVER send emails automatically: {send_calls}")

            st = extract_status_metrics(
                parse_json_stdout(sandbox.run_cli(["--status", "--json"]), "[F7] status after 2x --sync-orders")
            )
            expected = round(249000 / DEFAULT_VND_PER_USD, 2)
            self.assertAlmostEqual(
                st["verified_usd"] or 0.0,
                expected,
                delta=0.05,
                msg=f"[F7] Duplicate Gmail message ID was double-counted or missed: expected≈{expected}, got {st}",
            )

    def test_t2_07_sync_drive_graceful_when_gdrive_missing_or_dist_empty(self) -> None:
        """[F7] --sync-drive --dry-run handles empty dist/ and missing gdrive binary cleanly without traceback."""
        with IsolatedStudioEnv() as sandbox:
            p_empty = sandbox.run_cli(["--sync-drive", "--folder-id", "TEST_ID", "--dry-run"])
            self.assertEqual(
                p_empty.returncode,
                0,
                f"[F7] --sync-drive --dry-run crashed on empty dist/: rc={p_empty.returncode}, err={p_empty.stderr[:300]}",
            )
            self.assertNotIn("Traceback", p_empty.stderr)

            p_no_bin = sandbox.run_cli(
                ["--sync-drive", "--folder-id", "TEST_ID", "--dry-run"],
                exclude_bins=("gdrive",),
            )
            self.assertNotIn("Traceback", p_no_bin.stderr)
            self.assertIn(
                p_no_bin.returncode,
                (0, 1),
                f"[F7] Unexpected crash when gdrive missing: rc={p_no_bin.returncode}",
            )

    def test_t2_08_vietqr_account_name_special_chars_and_empty_guardrail(self) -> None:
        """[F6, Guardrail #1] Special chars (&, +, spaces) in VIETQR_ACCOUNT_NAME percent-encode cleanly; empty omits unverified names."""
        build_sf = import_contract_symbol("scripts.build_storefront", "build_storefront", "[F6/Guardrail #1]")
        with IsolatedStudioEnv() as sandbox:
            # 1. Special chars
            d1 = sandbox.root / "sf_special"
            build_sf(
                output_dir=d1,
                env=sandbox.clean_env({"VIETQR_ACCOUNT_NAME": "NGUYEN VAN A & CO + TEST"}),
            )
            html1 = (d1 / "index.html").read_text(encoding="utf-8")
            urls1 = extract_vietqr_urls(html1)
            self.assertTrue(urls1, "[F6/F18] Missing VietQR URLs")
            decoded_names = []
            for u in urls1:
                qs = urllib.parse.parse_qs(urllib.parse.urlsplit(u).query)
                if "accountName" in qs:
                    decoded_names.extend(qs["accountName"])
            self.assertIn(
                "NGUYEN VAN A & CO + TEST",
                decoded_names,
                f"[F6/Guardrail #1] Special characters in accountName were not cleanly percent-encoded: urls={urls1[:3]}",
            )

            # 2. Empty VIETQR_ACCOUNT_NAME -> omits accountName & NEVER guesses unverified holder names
            d2 = sandbox.root / "sf_empty"
            build_sf(output_dir=d2, env=sandbox.clean_env({"VIETQR_ACCOUNT_NAME": ""}))
            html2 = (d2 / "index.html").read_text(encoding="utf-8")
            bad_hit = contains_forbidden_holder_name(html2)
            self.assertIsNone(
                bad_hit,
                f"[Guardrail #1] Unverified account holder name {bad_hit!r} leaked when VIETQR_ACCOUNT_NAME is empty",
            )
            for u in extract_vietqr_urls(html2):
                qs = urllib.parse.parse_qs(urllib.parse.urlsplit(u).query)
                self.assertNotIn(
                    "accountName",
                    qs,
                    f"[Guardrail #1] Empty VIETQR_ACCOUNT_NAME should omit accountName param: {u}",
                )


if __name__ == "__main__":
    unittest.main()
