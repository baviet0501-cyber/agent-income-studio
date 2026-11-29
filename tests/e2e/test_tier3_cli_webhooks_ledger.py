"""Tier 3 E2E (Cross-Feature Combinations): CLI <-> SQLite <-> Pivots <-> Webhooks <-> $100 Goal Gate."""

from __future__ import annotations

import json
import unittest
import urllib.parse

from tests.e2e._helpers import (
    DEFAULT_VND_PER_USD,
    GOAL_DEADLINE,
    GOAL_USD,
    DashboardServerProcess,
    IsolatedStudioEnv,
    extract_status_metrics,
    http_request,
    parse_json_stdout,
    payhip_signature,
)


class TestTier3CliWebhooksLedger(unittest.TestCase):
    """Tier 3 cross-feature combination tests for CLI, SQLite ledger, pivots, and webhooks."""

    def test_t3_01_once_evaluate_pivots_and_status_sqlite_roundtrip(self) -> None:
        """[F1+F2] Sequential --once --force -> --evaluate-pivots --json -> --status --json share SQLite state cleanly."""
        with IsolatedStudioEnv() as sandbox:
            r_once = parse_json_stdout(sandbox.run_cli(["--once", "--force"]), "[T3] --once --force")
            self.assertNotEqual(r_once.get("status"), "failed")

            r_piv = parse_json_stdout(sandbox.run_cli(["--evaluate-pivots", "--json"]), "[T3] --evaluate-pivots")
            self.assertIsInstance(r_piv, (dict, list))

            st = extract_status_metrics(
                parse_json_stdout(sandbox.run_cli(["--status", "--json"]), "[T3] --status --json")
            )
            self.assertEqual(st["goal_usd"], GOAL_USD)
            self.assertEqual(st["deadline"], GOAL_DEADLINE)
            self.assertIsNotNone(st["hypotheses"])

    def test_t3_02_daily_cap_preserves_sales_and_force_persists_state_across_cli_and_dashboard(self) -> None:
        """[F1+F2+F8] AIS_MAX_RUNS_PER_DAY=1 blocks duplicate approvals on capped --once, never blocks verified sales, and --force persists new state visible in CLI, pivots & Dashboard /api/status."""
        with IsolatedStudioEnv() as sandbox:
            ov = {"AIS_MAX_RUNS_PER_DAY": "1"}
            r1 = parse_json_stdout(sandbox.run_cli(["--once"], env_overrides=ov), "[T3] run 1")
            self.assertNotEqual(r1.get("status"), "rate_limited")
            st1 = parse_json_stdout(sandbox.run_cli(["--status", "--json"], env_overrides=ov), "[T3] status 1")
            approvals_1 = (
                st1["pending_approvals"]
                if isinstance(st1["pending_approvals"], int)
                else len(st1["pending_approvals"])
            )
            self.assertGreater(approvals_1, 0, f"[T3] Expected run 1 to persist pending approvals, got {st1}")

            r2 = parse_json_stdout(sandbox.run_cli(["--once"], env_overrides=ov), "[T3] run 2 capped")
            self.assertEqual(r2.get("status"), "rate_limited")
            st2 = parse_json_stdout(sandbox.run_cli(["--status", "--json"], env_overrides=ov), "[T3] status 2")
            approvals_2 = (
                st2["pending_approvals"]
                if isinstance(st2["pending_approvals"], int)
                else len(st2["pending_approvals"])
            )
            self.assertEqual(
                approvals_2,
                approvals_1,
                f"[T3] Rate-limited --once must not create duplicate pending approvals ({approvals_1} -> {approvals_2})",
            )

            # Daily cycle cap MUST NOT block verified revenue recording
            parse_json_stdout(
                sandbox.run_cli(
                    [
                        "--record-sale-vnd",
                        "99000",
                        "--product",
                        "billcraft-pro",
                        "--buyer",
                        "cap@example.com",
                        "--ref",
                        "T3-CAP-SALE-1",
                        "--verified",
                    ],
                    env_overrides=ov,
                ),
                "[T3] verified sale while daily cap active",
            )

            # --force overrides daily cap and persists NEW approval items while preserving verified revenue
            r3 = parse_json_stdout(sandbox.run_cli(["--once", "--force"], env_overrides=ov), "[T3] run 3 forced")
            self.assertNotIn(r3.get("status"), ("rate_limited", "failed"))
            st3 = parse_json_stdout(sandbox.run_cli(["--status", "--json"], env_overrides=ov), "[T3] status 3")
            approvals_3 = (
                st3["pending_approvals"]
                if isinstance(st3["pending_approvals"], int)
                else len(st3["pending_approvals"])
            )
            self.assertGreater(
                approvals_3,
                approvals_2,
                f"[T3] --force must persist new approval items ({approvals_2} -> {approvals_3})",
            )
            expected_usd = round(99000 / DEFAULT_VND_PER_USD, 2)
            self.assertAlmostEqual(
                extract_status_metrics(st3)["verified_usd"] or 0.0,
                expected_usd,
                delta=0.05,
                msg=f"[T3] Verified revenue lost across forced cycle: {st3}",
            )

            # Pivot evaluation reads persisted verified revenue cleanly
            piv = parse_json_stdout(sandbox.run_cli(["--evaluate-pivots", "--json"], env_overrides=ov), "[T3] pivots")
            self.assertIn("99000", json.dumps(piv), f"[T3] --evaluate-pivots missed persisted 99,000 VND sale: {piv}")

            # Dashboard HTTP /api/status agrees with CLI SQLite state (approvals, verified USD, and run history)
            with DashboardServerProcess(sandbox.clean_env(ov)) as srv:
                code, _, raw = http_request(f"{srv.base_url}/api/status")
                self.assertEqual(code, 200)
                dash = json.loads(raw.decode("utf-8"))
                dash_approvals = (
                    dash["pending_approvals"]
                    if isinstance(dash["pending_approvals"], int)
                    else len(dash["pending_approvals"])
                )
                self.assertEqual(dash_approvals, approvals_3)
                self.assertAlmostEqual(extract_status_metrics(dash)["verified_usd"] or 0.0, expected_usd, delta=0.05)
                run_statuses = [r.get("status") for r in (dash.get("runs") or []) if isinstance(r, dict)]
                self.assertIn("rate_limited", run_statuses, f"[T3] Dashboard missing rate_limited audit entry: {run_statuses}")
                self.assertGreaterEqual(
                    len([s for s in run_statuses if s != "rate_limited"]),
                    2,
                    f"[T3] Dashboard missing both normal and --force runs: {run_statuses}",
                )

    def test_t3_03_unverified_revenue_never_triggers_100_goal_verified_does(self) -> None:
        """[F1] Unverified 2.6M VND keeps goal open; subsequent verified 2.585M VND reaches $100 goal gate."""
        with IsolatedStudioEnv() as sandbox:
            parse_json_stdout(
                sandbox.run_cli(
                    [
                        "--record-sale-vnd",
                        "2600000",
                        "--product",
                        "combo-tong-ket-2026",
                        "--buyer",
                        "u@example.com",
                        "--ref",
                        "T3-UNVER",
                    ]
                ),
                "[T3] unverified >$100",
            )
            st1 = extract_status_metrics(
                parse_json_stdout(sandbox.run_cli(["--status", "--json"]), "[T3] status after unverified")
            )
            self.assertEqual(st1["verified_usd"], 0.0)
            self.assertIs(st1["goal_reached"], False)

            parse_json_stdout(
                sandbox.run_cli(
                    [
                        "--record-sale-vnd",
                        "2585000",
                        "--product",
                        "combo-tong-ket-2026",
                        "--buyer",
                        "v@example.com",
                        "--ref",
                        "T3-VER",
                        "--verified",
                    ]
                ),
                "[T3] verified $100",
            )
            st2 = extract_status_metrics(
                parse_json_stdout(sandbox.run_cli(["--status", "--json"]), "[T3] status after verified")
            )
            self.assertGreaterEqual(st2["verified_usd"] or 0.0, 100.0)
            self.assertIs(st2["goal_reached"], True)

    def test_t3_04_sepay_webhook_updates_verified_goal_in_cli_status(self) -> None:
        """[F8<->F1] POST /webhooks/sepay persists to SQLite and immediately appears in CLI main.py --status --json."""
        with IsolatedStudioEnv() as sandbox:
            env = sandbox.clean_env(
                {
                    "SEPAY_WEBHOOK_TOKEN": "sep-t3",
                    "SEPAY_API_KEY": "sep-t3",
                    "SEPAY_WEBHOOK_SECRET": "sep-t3",
                }
            )
            with DashboardServerProcess(env) as srv:
                code, _, body = http_request(
                    f"{srv.base_url}/webhooks/sepay",
                    method="POST",
                    body=json.dumps(
                        {
                            "id": 30401,
                            "gateway": "MBBank",
                            "transferType": "in",
                            "transferAmount": 249000,
                            "content": "AIS COMBO2026 T3",
                            "referenceCode": "FT-T3-04",
                        }
                    ),
                    headers={"Content-Type": "application/json", "Authorization": "Apikey sep-t3"},
                )
                self.assertEqual(code, 200, f"[T3] SePay webhook failed ({code}): {body[:200]!r}")

            st = extract_status_metrics(
                parse_json_stdout(sandbox.run_cli(["--status", "--json"]), "[T3] CLI status after SePay")
            )
            self.assertAlmostEqual(
                st["verified_usd"] or 0.0,
                round(249000 / DEFAULT_VND_PER_USD, 2),
                delta=0.05,
            )

    def test_t3_05_sepay_kofi_and_payhip_webhooks_aggregate_toward_100_goal(self) -> None:
        """[F8<->F1] SePay (249k VND) + Ko-fi ($19 USD) + Payhip ($9 USD) aggregate cleanly to ~$37.63 in CLI status."""
        with IsolatedStudioEnv() as sandbox:
            env = sandbox.clean_env(
                {
                    "SEPAY_WEBHOOK_TOKEN": "sep-agg",
                    "SEPAY_API_KEY": "sep-agg",
                    "SEPAY_WEBHOOK_SECRET": "sep-agg",
                    "KOFI_VERIFICATION_TOKEN": "kofi-agg",
                    "PAYHIP_WEBHOOK_SECRET": "payhip-agg",
                    "PAYHIP_API_KEY": "payhip-agg",
                }
            )
            with DashboardServerProcess(env) as srv:
                c1, _, _ = http_request(
                    f"{srv.base_url}/webhooks/sepay",
                    method="POST",
                    body=json.dumps(
                        {
                            "id": 30501,
                            "gateway": "MBBank",
                            "transferType": "in",
                            "transferAmount": 249000,
                            "content": "AIS COMBO2026",
                            "referenceCode": "AGG-1",
                        }
                    ),
                    headers={"Content-Type": "application/json", "Authorization": "Apikey sep-agg"},
                )
                self.assertEqual(c1, 200)

                c2, _, _ = http_request(
                    f"{srv.base_url}/webhooks/kofi",
                    method="POST",
                    body=urllib.parse.urlencode(
                        {
                            "data": json.dumps(
                                {
                                    "verification_token": "kofi-agg",
                                    "message_id": "kofi-agg-1",
                                    "type": "Shop Order",
                                    "amount": "19.00",
                                    "currency": "USD",
                                    "shop_items": [{"direct_link_code": "combo-tong-ket-2026"}],
                                }
                            )
                        }
                    ).encode("utf-8"),
                    headers={"Content-Type": "application/x-www-form-urlencoded"},
                )
                self.assertEqual(c2, 200)

                c3, _, _ = http_request(
                    f"{srv.base_url}/webhooks/payhip",
                    method="POST",
                    body=json.dumps(
                        {
                            "id": "payhip-agg-1",
                            "signature": payhip_signature("payhip-agg"),
                            "price": 900,
                            "amount": "9.00",
                            "currency": "USD",
                            "items": [{"product_name": "BillCraft Pro", "product_key": "billcraft-pro"}],
                        }
                    ),
                    headers={"Content-Type": "application/json"},
                )
                self.assertEqual(c3, 200)

            st = extract_status_metrics(
                parse_json_stdout(sandbox.run_cli(["--status", "--json"]), "[T3] CLI status after 3 rails")
            )
            expected = round(249000 / DEFAULT_VND_PER_USD, 2) + 19.0 + 9.0
            self.assertAlmostEqual(
                st["verified_usd"] or 0.0,
                expected,
                delta=0.10,
                msg=f"[T3] Multi-rail verified sum mismatch: expected≈{expected}, got={st}",
            )

    def test_t3_06_webhook_deduplication_across_repeated_deliveries(self) -> None:
        """[F8<->F1] Replaying identical SePay, Ko-fi, and Payhip webhooks 2x credits each exactly once in CLI status."""
        with IsolatedStudioEnv() as sandbox:
            env = sandbox.clean_env(
                {
                    "SEPAY_WEBHOOK_TOKEN": "sep-r",
                    "SEPAY_API_KEY": "sep-r",
                    "SEPAY_WEBHOOK_SECRET": "sep-r",
                    "KOFI_VERIFICATION_TOKEN": "kofi-r",
                    "PAYHIP_WEBHOOK_SECRET": "pay-r",
                    "PAYHIP_API_KEY": "pay-r",
                }
            )
            with DashboardServerProcess(env) as srv:
                sep_body = json.dumps(
                    {
                        "id": 30601,
                        "gateway": "MBBank",
                        "transferType": "in",
                        "transferAmount": 99000,
                        "content": "AIS BILLCRAFT",
                        "referenceCode": "REP-1",
                    }
                )
                kofi_body = urllib.parse.urlencode(
                    {
                        "data": json.dumps(
                            {
                                "verification_token": "kofi-r",
                                "message_id": "kofi-rep-1",
                                "type": "Shop Order",
                                "amount": "9.00",
                                "currency": "USD",
                                "shop_items": [{"direct_link_code": "billcraft-pro"}],
                            }
                        )
                    }
                ).encode("utf-8")
                pay_body = json.dumps(
                    {
                        "id": "pay-rep-1",
                        "signature": payhip_signature("pay-r"),
                        "price": 900,
                        "amount": "9.00",
                        "currency": "USD",
                        "items": [{"product_name": "Scope Shield", "product_key": "freelance-scope-shield-kit"}],
                    }
                )
                for _ in range(2):
                    self.assertEqual(
                        http_request(
                            f"{srv.base_url}/webhooks/sepay",
                            method="POST",
                            body=sep_body,
                            headers={"Content-Type": "application/json", "Authorization": "Apikey sep-r"},
                        )[0],
                        200,
                    )
                    self.assertEqual(
                        http_request(
                            f"{srv.base_url}/webhooks/kofi",
                            method="POST",
                            body=kofi_body,
                            headers={"Content-Type": "application/x-www-form-urlencoded"},
                        )[0],
                        200,
                    )
                    self.assertEqual(
                        http_request(
                            f"{srv.base_url}/webhooks/payhip",
                            method="POST",
                            body=pay_body,
                            headers={"Content-Type": "application/json"},
                        )[0],
                        200,
                    )

            st = extract_status_metrics(
                parse_json_stdout(sandbox.run_cli(["--status", "--json"]), "[T3] CLI status after replays")
            )
            expected = round(99000 / DEFAULT_VND_PER_USD, 2) + 9.0 + 9.0
            self.assertAlmostEqual(st["verified_usd"] or 0.0, expected, delta=0.10)

    def test_t3_07_sepay_outgoing_transfer_ignored_incoming_credited(self) -> None:
        """[F8<->F1] Outgoing SePay transfer (249k) stays $0, followed by incoming 99k AIS BILLCRAFT crediting ~$3.83."""
        with IsolatedStudioEnv() as sandbox:
            env = sandbox.clean_env(
                {
                    "SEPAY_WEBHOOK_TOKEN": "sep-dir",
                    "SEPAY_API_KEY": "sep-dir",
                    "SEPAY_WEBHOOK_SECRET": "sep-dir",
                }
            )
            with DashboardServerProcess(env) as srv:
                http_request(
                    f"{srv.base_url}/webhooks/sepay",
                    method="POST",
                    body=json.dumps(
                        {
                            "id": 30701,
                            "gateway": "MBBank",
                            "transferType": "out",
                            "transferAmount": 249000,
                            "content": "AIS COMBO2026",
                            "referenceCode": "OUT-30701",
                        }
                    ),
                    headers={"Content-Type": "application/json", "Authorization": "Apikey sep-dir"},
                )
                st_mid = extract_status_metrics(
                    parse_json_stdout(sandbox.run_cli(["--status", "--json"]), "[T3] status after outgoing")
                )
                self.assertEqual(st_mid["verified_usd"], 0.0)

                c_in, _, _ = http_request(
                    f"{srv.base_url}/webhooks/sepay",
                    method="POST",
                    body=json.dumps(
                        {
                            "id": 30702,
                            "gateway": "MBBank",
                            "transferType": "in",
                            "transferAmount": 99000,
                            "content": "AIS BILLCRAFT",
                            "referenceCode": "IN-30702",
                        }
                    ),
                    headers={"Content-Type": "application/json", "Authorization": "Apikey sep-dir"},
                )
                self.assertEqual(c_in, 200)

            st_end = extract_status_metrics(
                parse_json_stdout(sandbox.run_cli(["--status", "--json"]), "[T3] status after incoming")
            )
            self.assertAlmostEqual(
                st_end["verified_usd"] or 0.0,
                round(99000 / DEFAULT_VND_PER_USD, 2),
                delta=0.05,
            )

    def test_t3_08_dashboard_auth_token_blocks_unauthorized_and_allows_authorized_webhooks(self) -> None:
        """[F8<->F1] Auth-gated dashboard rejects unauthorized mutating POST /api/* with 401/403, never leaks token in HTML, and updates SQLite only on authorized request."""
        with IsolatedStudioEnv() as sandbox:
            token = "dash-t3-secret"
            env = sandbox.clean_env(
                {
                    "AIS_DASHBOARD_TOKEN": token,
                    "DASHBOARD_TOKEN": token,
                    "SEPAY_WEBHOOK_TOKEN": "sep-t3-auth",
                    "SEPAY_API_KEY": "sep-t3-auth",
                    "SEPAY_WEBHOOK_SECRET": "sep-t3-auth",
                }
            )
            with DashboardServerProcess(env) as srv:
                # Token must never leak into rendered dashboard HTML
                c_home, _, home_raw = http_request(f"{srv.base_url}/")
                self.assertEqual(c_home, 200)
                self.assertNotIn(token, home_raw.decode("utf-8", errors="ignore"))

                # Unauthorized mutating POST /api/revenue rejected with 401/403
                c_unauth, _, _ = http_request(
                    f"{srv.base_url}/api/revenue",
                    method="POST",
                    body=json.dumps(
                        {
                            "source": "vietqr_manual",
                            "product_slug": "billcraft-pro",
                            "amount_usd": 3.83,
                            "amount_vnd": 99000,
                            "currency": "VND",
                        }
                    ),
                    headers={"Content-Type": "application/json"},
                )
                self.assertIn(c_unauth, (401, 403))

                # Authorized POST /api/pivots/evaluate succeeds with 200
                c_auth_piv, _, _ = http_request(
                    f"{srv.base_url}/api/pivots/evaluate",
                    method="POST",
                    body="{}",
                    headers={
                        "Content-Type": "application/json",
                        "Authorization": f"Bearer {token}",
                    },
                )
                self.assertEqual(c_auth_piv, 200)

                c_bad_wh, _, _ = http_request(
                    f"{srv.base_url}/webhooks/sepay",
                    method="POST",
                    body=json.dumps(
                        {
                            "id": 30801,
                            "transferType": "in",
                            "transferAmount": 99000,
                            "content": "AIS BILLCRAFT",
                        }
                    ),
                    headers={"Content-Type": "application/json", "Authorization": "Apikey WRONG"},
                )
                self.assertIn(c_bad_wh, (401, 403))

                st0 = extract_status_metrics(
                    parse_json_stdout(sandbox.run_cli(["--status", "--json"]), "[T3] status after unauth")
                )
                self.assertEqual(st0["verified_usd"], 0.0)
                self.assertEqual(st0["total_usd"], 0.0)

                c_ok, _, _ = http_request(
                    f"{srv.base_url}/webhooks/sepay",
                    method="POST",
                    body=json.dumps(
                        {
                            "id": 30802,
                            "transferType": "in",
                            "transferAmount": 99000,
                            "content": "AIS BILLCRAFT",
                            "referenceCode": "AUTH-30802",
                        }
                    ),
                    headers={"Content-Type": "application/json", "Authorization": "Apikey sep-t3-auth"},
                )
                self.assertEqual(c_ok, 200)

            st1 = extract_status_metrics(
                parse_json_stdout(sandbox.run_cli(["--status", "--json"]), "[T3] status after auth")
            )
            self.assertAlmostEqual(st1["verified_usd"] or 0.0, round(99000 / DEFAULT_VND_PER_USD, 2), delta=0.05)

    def test_t3_09_sync_orders_dry_run_and_dedup_safety(self) -> None:
        """[F7<->F1] --sync-orders --dry-run does zero writes/sends; real --sync-orders deduplicates message IDs safely."""
        msg = {
            "id": "gmail-t3-09",
            "subject": "MB Bank Bien dong so du",
            "snippet": "GD: +99,000 VND ND: AIS SHOPMARGIN",
            "body": "MB Bank TK 0000111222 GD: +99,000 VND. Noi dung: AIS SHOPMARGIN",
        }
        with IsolatedStudioEnv() as sandbox:
            ov = {
                "FAKE_GMAIL_SEARCH_JSON": json.dumps([msg]),
                "FAKE_GMAIL_GET_JSON": json.dumps(msg),
            }
            p_dry = sandbox.run_cli(["--sync-orders", "--dry-run"], env_overrides=ov)
            self.assertEqual(p_dry.returncode, 0, f"[T3] --sync-orders --dry-run failed: {p_dry.stderr[:300]}")
            st_dry = extract_status_metrics(
                parse_json_stdout(sandbox.run_cli(["--status", "--json"]), "[T3] status after dry-run")
            )
            self.assertEqual(st_dry["verified_usd"], 0.0, "[T3] --dry-run unexpectedly mutated SQLite revenue")

            # Live (fake-shimmed) --sync-orders twice -> credited once, zero send calls
            self.assertEqual(sandbox.run_cli(["--sync-orders"], env_overrides=ov).returncode, 0)
            self.assertEqual(sandbox.run_cli(["--sync-orders"], env_overrides=ov).returncode, 0)
            send_calls = [
                c for c in sandbox.read_cli_calls()
                if c["bin"] == "gmail" and any(x in c["argv"] for x in ("send", "send-draft"))
            ]
            self.assertEqual(send_calls, [])
            st_real = extract_status_metrics(
                parse_json_stdout(sandbox.run_cli(["--status", "--json"]), "[T3] status after sync-orders")
            )
            self.assertAlmostEqual(st_real["verified_usd"] or 0.0, round(99000 / DEFAULT_VND_PER_USD, 2), delta=0.05)

    def test_t3_10_zero_secret_offline_mode_all_cli_subcommands(self) -> None:
        """[Guardrail #3] All 6 major CLI subcommands exit 0 cleanly with ALL secret env vars stripped."""
        with IsolatedStudioEnv() as sandbox:
            cmds = [
                ["--status", "--json"],
                ["--once", "--force"],
                ["--evaluate-pivots", "--json"],
                ["--scan-bounties", "--json"],
                ["--package-all", "--dist-dir", str(sandbox.dist_dir)],
                ["--build-storefront", "--output-dir", str(sandbox.docs_dir)],
            ]
            for args in cmds:
                proc = sandbox.run_cli(args)
                self.assertEqual(
                    proc.returncode,
                    0,
                    f"[T3/Guardrail #3] 0-secret CLI {args} exited {proc.returncode}: "
                    f"stdout={proc.stdout[:250]} stderr={proc.stderr[:250]}",
                )
                self.assertNotIn("Traceback", proc.stderr)


if __name__ == "__main__":
    unittest.main()
