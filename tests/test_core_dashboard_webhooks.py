"""Unit tests for F8 (Dashboard, Auth, Ko-fi/Payhip/SePay Webhooks) and F10 (CI/CD & Repo Hygiene)."""

from __future__ import annotations

import hashlib
import hmac
import json
import tempfile
import threading
import unicodedata
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from orchestrator.config import Settings
from orchestrator.dashboard import (
    convert_currency_to_usd_vnd,
    create_dashboard_server,
)
from orchestrator.lead import LeadOrchestratorAgent
from orchestrator.models import ExperimentKpi, MarketHypothesis, PivotDecision
from orchestrator.storage import StudioStorage, sanitize_surrogates, sanitize_text

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class DashboardWebhooksAndHygieneTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _start_server(self, **overrides: object):
        params = dict(
            root_dir=PROJECT_ROOT,
            data_dir=self.tmp_path / "data",
            db_path=self.tmp_path / "data" / "studio.db",
            output_dir=self.tmp_path / "dist",
            llm_provider="offline",
            gemini_api_key="",
            gemini_model="gemini-3-flash-preview",
            openai_api_key="",
            openai_base_url="https://api.openai.com/v1",
            openai_model="gpt-4o-mini",
            revenue_goal_usd=100.0,
            primary_channel="kofi_vietqr",
            max_runs_per_day=1,
            max_llm_calls_per_run=5,
            cycle_interval_seconds=60,
            telegram_bot_token="",
            telegram_chat_id="",
            kofi_verification_token="kofi-secret-123",
            payhip_webhook_secret="payhip-api-key-456",
            dashboard_host="127.0.0.1",
            dashboard_port=0,
            goal_deadline="2026-12-05",
            vnd_per_usd=25850.0,
            sepay_webhook_token="sepay-token-789",
            dashboard_token="",
            live_signals_enabled=False,
        )
        params.update(overrides)
        settings = Settings(**params)  # type: ignore[arg-type]
        storage = StudioStorage(settings.db_path)
        lead = LeadOrchestratorAgent(settings, storage)
        server = create_dashboard_server(settings, storage, lead)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        return server, port, storage

    @staticmethod
    def _request(
        port: int,
        method: str,
        path: str,
        body: bytes | None = None,
        headers: dict[str, str] | None = None,
    ) -> tuple[int, dict | str]:
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}{path}",
            data=body,
            headers=headers or {},
            method=method,
        )
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                raw = resp.read().decode("utf-8")
                try:
                    return resp.status, json.loads(raw)
                except json.JSONDecodeError:
                    return resp.status, raw
        except urllib.error.HTTPError as exc:
            raw = exc.read().decode("utf-8")
            try:
                return exc.code, json.loads(raw)
            except json.JSONDecodeError:
                return exc.code, raw

    def test_currency_conversion_helper(self) -> None:
        usd, vnd, curr = convert_currency_to_usd_vnd(249000, "VND", 25850.0)
        self.assertEqual((usd, vnd, curr), (9.63, 249000, "VND"))

        usd_eur, vnd_eur, curr_eur = convert_currency_to_usd_vnd(10.0, "EUR", 25850.0)
        self.assertEqual(curr_eur, "EUR")
        self.assertAlmostEqual(usd_eur, 10.8, places=2)
        self.assertEqual(vnd_eur, int(round(10.8 * 25850.0)))

        with self.assertRaises(ValueError):
            convert_currency_to_usd_vnd(True, "USD")  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            convert_currency_to_usd_vnd(-5.0, "USD")

    def test_kofi_webhook_shop_items_fx_dedup_and_errors(self) -> None:
        server, port, storage = self._start_server()
        try:
            # 1. Shop items + EUR conversion
            kofi_form = urllib.parse.urlencode(
                {
                    "data": json.dumps(
                        {
                            "verification_token": "kofi-secret-123",
                            "kofi_transaction_id": "k-eur-1",
                            "type": "Shop Order",
                            "amount": "10.00",
                            "currency": "EUR",
                            "from_name": "Elena",
                            "shop_items": [
                                {
                                    "direct_link_code": "abc123",
                                    "variation_name": "AIS COMBO2026 Pack",
                                    "quantity": 1,
                                }
                            ],
                        }
                    )
                }
            ).encode("utf-8")
            code, data = self._request(port, "POST", "/webhooks/kofi", kofi_form)
            self.assertEqual(code, 200)
            self.assertEqual(data["product_slug"], "combo-tong-ket-2026")
            self.assertAlmostEqual(data["amount_usd"], 10.8, places=2)
            self.assertFalse(data["duplicate"])

            # Duplicate retry -> 200 duplicate=True without double counting
            code_dup, data_dup = self._request(port, "POST", "/webhooks/kofi", kofi_form)
            self.assertEqual(code_dup, 200)
            self.assertTrue(data_dup["duplicate"])

            # 2. VND currency preserves exact integer VND
            kofi_vnd = json.dumps(
                {
                    "verification_token": "kofi-secret-123",
                    "kofi_transaction_id": "k-vnd-1",
                    "amount": "249000",
                    "currency": "VND",
                    "message": "AIS SHOPMARGIN",
                }
            ).encode("utf-8")
            code_v, data_v = self._request(port, "POST", "/webhooks/kofi", kofi_vnd)
            self.assertEqual(code_v, 200)
            self.assertEqual(data_v["product_slug"], "smallshop-profit-margin-calc")
            self.assertEqual(data_v["amount_vnd"], 249000)
            self.assertAlmostEqual(data_v["amount_usd"], 9.63, places=2)

            # 3. Wrong token -> 401; malformed/array/bool -> 400
            bad_tok = json.dumps({"verification_token": "wrong", "amount": "5"}).encode("utf-8")
            self.assertEqual(self._request(port, "POST", "/webhooks/kofi", bad_tok)[0], 401)
            self.assertEqual(self._request(port, "POST", "/webhooks/kofi", b"{bad-json")[0], 400)
            self.assertEqual(self._request(port, "POST", "/webhooks/kofi", b"[1,2]")[0], 400)
            bool_amt = json.dumps({"verification_token": "kofi-secret-123", "amount": True}).encode("utf-8")
            self.assertEqual(self._request(port, "POST", "/webhooks/kofi", bool_amt)[0], 400)
        finally:
            server.shutdown()
            server.server_close()

        # Unconfigured Ko-fi -> 503
        s2, p2, _ = self._start_server(kofi_verification_token="")
        try:
            self.assertEqual(self._request(p2, "POST", "/webhooks/kofi", b"{}")[0], 503)
        finally:
            s2.shutdown()
            s2.server_close()

    def test_payhip_webhook_signatures_cents_refunds_and_dedup(self) -> None:
        server, port, storage = self._start_server()
        try:
            secret = "payhip-api-key-456"
            sha_sig = hashlib.sha256(secret.encode("utf-8")).hexdigest()

            # 1. Official Payhip sha256(api_key) + integer cents (1900 -> $19.00)
            paid_payload = json.dumps(
                {
                    "id": "ph-sale-1",
                    "type": "paid",
                    "currency": "USD",
                    "price": 1900,
                    "email": "global@example.com",
                    "items": [{"product_name": "Combo Tong Ket 2026", "product_key": "combo26", "quantity": 1}],
                    "signature": sha_sig,
                }
            ).encode("utf-8")
            code, data = self._request(port, "POST", "/webhooks/payhip", paid_payload)
            self.assertEqual(code, 200)
            self.assertEqual(data["product_slug"], "combo-tong-ket-2026")
            self.assertAlmostEqual(data["amount_usd"], 19.0, places=2)
            self.assertFalse(data["duplicate"])

            # Duplicate retry
            code_d, data_d = self._request(port, "POST", "/webhooks/payhip", paid_payload)
            self.assertEqual(code_d, 200)
            self.assertTrue(data_d["duplicate"])

            # 2. HMAC-SHA256 header + decimal string price "9.50"
            body2 = json.dumps(
                {
                    "id": "ph-sale-2",
                    "type": "paid",
                    "currency": "USD",
                    "price": "9.50",
                    "product_name": "BillCraft Pro",
                }
            ).encode("utf-8")
            mac_sig = hmac.new(secret.encode("utf-8"), body2, hashlib.sha256).hexdigest()
            code2, data2 = self._request(
                port,
                "POST",
                "/webhooks/payhip",
                body2,
                headers={"X-Payhip-Signature": f"sha256={mac_sig}"},
            )
            self.assertEqual(code2, 200)
            self.assertEqual(data2["product_slug"], "billcraft-pro")
            self.assertAlmostEqual(data2["amount_usd"], 9.5, places=2)

            # 3. Refunded event is acknowledged (200) but NEVER adds revenue
            refund_body = json.dumps(
                {"id": "ph-ref-1", "type": "refunded", "currency": "USD", "price": 1900, "signature": sha_sig}
            ).encode("utf-8")
            code_r, data_r = self._request(port, "POST", "/webhooks/payhip", refund_body)
            self.assertEqual(code_r, 200)
            self.assertTrue(data_r["ignored"])

            # 4. Invalid signature -> 403; malformed JSON -> 400
            bad_sig = json.dumps({"id": "x", "price": 900, "signature": "bad"}).encode("utf-8")
            self.assertEqual(self._request(port, "POST", "/webhooks/payhip", bad_sig)[0], 403)
            self.assertEqual(self._request(port, "POST", "/webhooks/payhip", b"{bad")[0], 400)

            summary = storage.get_revenue_summary(100.0)
            self.assertAlmostEqual(summary["verified_usd"], 28.5, places=2)
        finally:
            server.shutdown()
            server.server_close()

        # Unconfigured Payhip -> 503
        s2, p2, _ = self._start_server(payhip_webhook_secret="")
        try:
            self.assertEqual(self._request(p2, "POST", "/webhooks/payhip", b"{}")[0], 503)
        finally:
            s2.shutdown()
            s2.server_close()

    def test_sepay_webhook_incoming_only_memo_matching_dedup_and_auth(self) -> None:
        server, port, storage = self._start_server()
        try:
            auth_hdr = {"Authorization": "Apikey sepay-token-789"}

            # 1. Valid incoming MB Bank transfer
            in_body = json.dumps(
                {
                    "id": 92704,
                    "gateway": "MBBank",
                    "transferType": "in",
                    "transferAmount": 249000,
                    "content": "THANH TOAN AIS COMBO2026",
                    "referenceCode": "MBVCB.111222",
                }
            ).encode("utf-8")
            code, data = self._request(port, "POST", "/webhooks/sepay", in_body, headers=auth_hdr)
            self.assertEqual(code, 200)
            self.assertTrue(data["success"])
            self.assertEqual(data["product_slug"], "combo-tong-ket-2026")
            self.assertEqual(data["amount_vnd"], 249000)
            self.assertAlmostEqual(data["amount_usd"], 9.63, places=2)
            self.assertFalse(data["duplicate"])

            # Duplicate SePay webhook retry
            code_d, data_d = self._request(port, "POST", "/webhooks/sepay", in_body, headers=auth_hdr)
            self.assertEqual(code_d, 200)
            self.assertTrue(data_d["success"])
            self.assertTrue(data_d["duplicate"])

            # 2. X-Sepay-Token header + legacy memo
            in_legacy = json.dumps(
                {
                    "id": 92705,
                    "gateway": "MBBank",
                    "transferType": "in",
                    "transferAmount": 99000,
                    "content": "MUA SCOPESHIE",
                }
            ).encode("utf-8")
            code_l, data_l = self._request(
                port,
                "POST",
                "/webhooks/sepay",
                in_legacy,
                headers={"X-Sepay-Token": "sepay-token-789"},
            )
            self.assertEqual(code_l, 200)
            self.assertEqual(data_l["product_slug"], "freelance-scope-shield-kit")

            # 3. Outgoing transfer ("out") -> acknowledged 200 ignored, $0 added
            out_body = json.dumps(
                {
                    "id": 92706,
                    "transferType": "out",
                    "transferAmount": 249000,
                    "content": "AIS BILLCRAFT",
                }
            ).encode("utf-8")
            code_o, data_o = self._request(port, "POST", "/webhooks/sepay", out_body, headers=auth_hdr)
            self.assertEqual(code_o, 200)
            self.assertTrue(data_o["success"])
            self.assertTrue(data_o["ignored"])

            # 4. Personal unrelated incoming transfer -> ignored, $0 added
            personal_body = json.dumps(
                {
                    "id": 92707,
                    "transferType": "in",
                    "transferAmount": 500000,
                    "content": "CHUYEN TIEN AN TRUA",
                }
            ).encode("utf-8")
            code_p, data_p = self._request(port, "POST", "/webhooks/sepay", personal_body, headers=auth_hdr)
            self.assertEqual(code_p, 200)
            self.assertTrue(data_p["ignored"])

            # 5. Zero/negative/bool transferAmount -> 400; bad token -> 403
            self.assertEqual(
                self._request(
                    port,
                    "POST",
                    "/webhooks/sepay",
                    json.dumps({"id": 9, "transferType": "in", "transferAmount": 0, "content": "AIS BILLCRAFT"}).encode(),
                    headers=auth_hdr,
                )[0],
                400,
            )
            self.assertEqual(
                self._request(
                    port,
                    "POST",
                    "/webhooks/sepay",
                    json.dumps({"id": 9, "transferType": "in", "transferAmount": True, "content": "AIS BILLCRAFT"}).encode(),
                    headers=auth_hdr,
                )[0],
                400,
            )
            self.assertEqual(
                self._request(port, "POST", "/webhooks/sepay", in_body, headers={"Authorization": "Apikey wrong"})[0],
                403,
            )

            summary = storage.get_revenue_summary(100.0)
            self.assertEqual(summary["verified_vnd"], 249000 + 99000)
        finally:
            server.shutdown()
            server.server_close()

        # Unconfigured SePay -> 503
        s2, p2, _ = self._start_server(sepay_webhook_token="")
        try:
            self.assertEqual(self._request(p2, "POST", "/webhooks/sepay", b"{}")[0], 503)
        finally:
            s2.shutdown()
            s2.server_close()

    def test_dashboard_auth_malformed_json_kpi_aliases_and_api_run_default_force_false(self) -> None:
        secret_tok = "top-secret-dash-token"
        server, port, storage = self._start_server(dashboard_token=secret_tok, max_runs_per_day=1)
        try:
            # GET / works read-only and NEVER leaks dashboard_token
            code_html, html_body = self._request(port, "GET", "/")
            self.assertEqual(code_html, 200)
            self.assertNotIn(secret_tok, html_body)
            self.assertIn("2026-12-05", html_body)

            # GET /api/status works read-only and includes sprint deadline & hypotheses
            code_st, status_data = self._request(port, "GET", "/api/status")
            self.assertEqual(code_st, 200)
            self.assertEqual(status_data["goal_deadline"], "2026-12-05")
            self.assertEqual(len(status_data["hypotheses"]), 4)
            self.assertNotIn(secret_tok, json.dumps(status_data))

            # Unauthenticated POST /api/* -> 401
            self.assertEqual(self._request(port, "POST", "/api/run", b"{}")[0], 401)
            self.assertEqual(
                self._request(port, "POST", "/api/run", b"{}", headers={"Authorization": "Bearer wrong"})[0],
                401,
            )

            # Webhooks stay EXEMPT from AIS_DASHBOARD_TOKEN (use their own SePay token)
            sepay_in = json.dumps(
                {"id": 888, "transferType": "in", "transferAmount": 99000, "content": "AIS BILLCRAFT"}
            ).encode("utf-8")
            self.assertEqual(
                self._request(
                    port, "POST", "/webhooks/sepay", sepay_in, headers={"Authorization": "Apikey sepay-token-789"}
                )[0],
                200,
            )

            bearer = {"Authorization": f"Bearer {secret_tok}"}
            x_hdr = {"X-Dashboard-Token": secret_tok}

            # Malformed JSON & non-object JSON -> 400 on ALL protected POST routes
            for ep in ("/api/run", "/api/revenue", "/api/approvals/1", "/api/hypotheses/kpi"):
                self.assertEqual(self._request(port, "POST", ep, b"{bad-json", headers=bearer)[0], 400)
                self.assertEqual(self._request(port, "POST", ep, b"[1,2,3]", headers=bearer)[0], 400)

            # /api/run defaults force=False -> run 1 succeeds, run 2 hits max_runs_per_day=1 rate_limited!
            c1, r1 = self._request(
                port,
                "POST",
                "/api/run",
                json.dumps({"niche": "billcraft-pro"}).encode("utf-8"),
                headers=bearer,
            )
            self.assertEqual(c1, 200)
            self.assertEqual(r1["status"], "completed_awaiting_human_approval")

            c2, r2 = self._request(port, "POST", "/api/run", b"{}", headers=x_hdr)
            self.assertEqual(c2, 200)
            self.assertEqual(r2["status"], "rate_limited")

            # Explicit approval action endpoint /api/approvals/<id>/approve
            pending = storage.list_approvals(status="pending")
            self.assertGreater(len(pending), 0)
            c_app, d_app = self._request(
                port, "POST", f"/api/approvals/{pending[0]['id']}/approve", b"", headers=x_hdr
            )
            self.assertEqual(c_app, 200)
            self.assertTrue(d_app["ok"])
            self.assertEqual(d_app["status"], "approved")

            # /api/hypotheses/kpi accepts BOTH alias keys (hypothesis_code, checkout_clicks, revenue_usd)
            # AND canonical keys (hypothesis_id, checkout_intents, verified_revenue_usd)
            c_kpi, d_kpi = self._request(
                port,
                "POST",
                "/api/hypotheses/kpi",
                json.dumps(
                    {
                        "hypothesis_code": "H1",
                        "visits": 160,
                        "checkout_clicks": 17,
                        "paid_orders": 0,
                        "revenue_usd": 0.0,
                        "elapsed_hours": 40.0,
                    }
                ).encode("utf-8"),
                headers=bearer,
            )
            self.assertEqual(c_kpi, 200)
            self.assertTrue(d_kpi["ok"])

            c_kpi_h2, d_kpi_h2 = self._request(
                port,
                "POST",
                "/api/hypotheses/kpi",
                json.dumps(
                    {
                        "hypothesis_id": "H2",
                        "outreach_sent": 5,
                        "inquiries": 0,
                        "elapsed_hours": 48.0,
                    }
                ).encode("utf-8"),
                headers=x_hdr,
            )
            self.assertEqual(c_kpi_h2, 200)
            self.assertTrue(d_kpi_h2["ok"])

            # /api/pivots/evaluate merges the verified SePay billcraft-pro order into H1 (KEEP) and flags H2 (PIVOT)
            c_piv, d_piv = self._request(port, "POST", "/api/pivots/evaluate", b"", headers=bearer)
            self.assertEqual(c_piv, 200)
            self.assertEqual(len(d_piv["decisions"]), 4)
            by_id = {d["hypothesis_id"]: d for d in d_piv["decisions"]}
            self.assertEqual(by_id["H1"]["verdict"], "KEEP")
            self.assertEqual(by_id["H1"]["metrics_snapshot"]["paid_orders"], 1)
            self.assertEqual(by_id["H2"]["verdict"], "PIVOT")
        finally:
            server.shutdown()
            server.server_close()

    def test_f10_ci_parity_gitignore_env_example_and_anonymized_tests(self) -> None:
        # 1. CI workflow byte-for-byte parity
        gh_wf = (PROJECT_ROOT / ".github" / "workflows" / "scheduled-cycle.yml").read_bytes()
        deploy_wf = (PROJECT_ROOT / "deploy" / "github-actions-cycle.yml").read_bytes()
        self.assertEqual(gh_wf, deploy_wf)
        wf_text = gh_wf.decode("utf-8")
        self.assertIn("unittest discover -s tests", wf_text)
        self.assertIn("actions/cache@v4", wf_text)
        self.assertIn("--evaluate-pivots --json", wf_text)
        self.assertIn("if-no-files-found: ignore", wf_text)

        # 2. .gitignore hygiene
        gi_lines = {
            ln.strip() for ln in (PROJECT_ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
        }
        for required in (".agents/", ".env", "data/", "dist/", "__pycache__/", "*.pyc"):
            self.assertIn(required, gi_lines)

        # 3. .env.example completeness & empty VIETQR_ACCOUNT_NAME guardrail
        env_ex = (PROJECT_ROOT / ".env.example").read_text(encoding="utf-8")
        for expected_line in (
            "GEMINI_MODEL=gemini-3-flash-preview",
            "AIS_REVENUE_GOAL_USD=100.0",
            "AIS_GOAL_DEADLINE=2026-12-05",
            "AIS_VND_PER_USD=25850.0",
            "VIETQR_ACCOUNT_NAME=",
            "SEPAY_WEBHOOK_TOKEN=",
            "PAYHIP_STORE_URL=",
            "PAYHIP_WEBHOOK_SECRET=",
            "KOFI_PAGE_URL=",
            "KOFI_VERIFICATION_TOKEN=",
            "AIS_DASHBOARD_TOKEN=",
        ):
            self.assertIn(expected_line, env_ex)
        # Ensure VIETQR_ACCOUNT_NAME= is strictly empty (no hardcoded name after '=')
        for line in env_ex.splitlines():
            if line.startswith("VIETQR_ACCOUNT_NAME="):
                self.assertEqual(line.strip(), "VIETQR_ACCOUNT_NAME=")

        # 4. Anonymization: real personal account number must NOT appear in M1 core test files
        personal_acc = "".join(["0343", "814123"])
        m1_test_files = (
            "test_orchestrator.py",
            "test_core_market_pivot.py",
            "test_core_llm_agents.py",
            "test_core_integrations_cli.py",
            "test_core_dashboard_webhooks.py",
        )
        for fname in m1_test_files:
            test_file = PROJECT_ROOT / "tests" / fname
            content = test_file.read_text(encoding="utf-8", errors="replace")
            self.assertNotIn(
                personal_acc,
                content,
                msg=f"Real bank account number leaked in {test_file.name}",
            )

    def test_dashboard_regression_fx_jpy_krw_overflow_subunit_empty_run_and_bool_parsing(self) -> None:
        # 1. FX_TO_USD includes JPY & KRW; rejects unsupported currencies, overflow, and sub-unit amounts
        usd_jpy, vnd_jpy, curr_jpy = convert_currency_to_usd_vnd(1000, "JPY", 25850.0)
        self.assertEqual(curr_jpy, "JPY")
        self.assertAlmostEqual(usd_jpy, 6.5, places=2)
        self.assertEqual(vnd_jpy, int(round(6.5 * 25850.0)))

        usd_krw, vnd_krw, curr_krw = convert_currency_to_usd_vnd(10000, "KRW", 25850.0)
        self.assertEqual(curr_krw, "KRW")
        self.assertAlmostEqual(usd_krw, 7.2, places=2)
        self.assertEqual(vnd_krw, int(round(7.2 * 25850.0)))

        with self.assertRaises(ValueError) as ctx_unsup:
            convert_currency_to_usd_vnd(100, "XYZ", 25850.0)
        self.assertIn("unsupported_currency", str(ctx_unsup.exception))

        for bad_amt, bad_curr in ((1e305, "USD"), (1e305, "VND"), (0.1, "VND"), (0.001, "USD")):
            with self.assertRaises(ValueError):
                convert_currency_to_usd_vnd(bad_amt, bad_curr, 25850.0)

        # 2. Live HTTP tests: zero HTTP 500s, zero $0.00 inserts, strict /api/run empty body, string bools
        server, port, storage = self._start_server()
        try:
            payhip_sig = hashlib.sha256(b"payhip-api-key-456").hexdigest()
            sepay_hdr = {"Authorization": "Apikey sepay-token-789"}

            # POST /api/run with empty body b"" -> HTTP 400 (NOT HTTP 200!)
            code_empty_run, data_empty_run = self._request(port, "POST", "/api/run", b"")
            self.assertEqual(code_empty_run, 400)
            self.assertEqual(data_empty_run["error"], "empty_json_body")

            # POST /api/hypotheses/kpi with list / dict / 1e305 -> HTTP 400 (NEVER HTTP 500!)
            for bad_visits in ([1, 2], {"a": 1}, 1e305):
                code_kpi_bad, _ = self._request(
                    port,
                    "POST",
                    "/api/hypotheses/kpi",
                    json.dumps({"hypothesis_id": "H1", "visits": bad_visits}).encode("utf-8"),
                )
                self.assertEqual(code_kpi_bad, 400, msg=f"Expected 400 for visits={bad_visits!r}")

            # POST /api/hypotheses/kpi parses string "false" as False and "true" as True
            code_bf, _ = self._request(
                port,
                "POST",
                "/api/hypotheses/kpi",
                json.dumps(
                    {"hypothesis_id": "H4", "bounty_matches": 1, "maintainer_responsive": "false"}
                ).encode("utf-8"),
            )
            self.assertEqual(code_bf, 200)
            self.assertFalse(storage.get_latest_kpi("H4")["maintainer_responsive"])

            code_bt, _ = self._request(
                port,
                "POST",
                "/api/hypotheses/kpi",
                json.dumps(
                    {"hypothesis_id": "H4", "bounty_matches": 1, "maintainer_responsive": "true"}
                ).encode("utf-8"),
            )
            self.assertEqual(code_bt, 200)
            self.assertTrue(storage.get_latest_kpi("H4")["maintainer_responsive"])

            # Overflow (1e305), sub-unit (0.001 / 0.1), and unsupported currency (XYZ) -> HTTP 400 across ALL endpoints
            kofi_bad_payloads = [
                {"verification_token": "kofi-secret-123", "amount": 1e305, "currency": "USD"},
                {"verification_token": "kofi-secret-123", "amount": "0.001", "currency": "USD"},
                {"verification_token": "kofi-secret-123", "amount": "100", "currency": "XYZ"},
            ]
            for payload in kofi_bad_payloads:
                c, _ = self._request(port, "POST", "/webhooks/kofi", json.dumps(payload).encode("utf-8"))
                self.assertEqual(c, 400, msg=f"Ko-fi should return 400 for {payload}")

            payhip_bad_payloads = [
                {"id": "ph-ovf", "type": "paid", "price": 1e305, "currency": "USD", "signature": payhip_sig},
                {"id": "ph-unsup", "type": "paid", "price": 1000, "currency": "XYZ", "signature": payhip_sig},
                {"id": "ph-sub", "type": "paid", "price": "0.001", "currency": "USD", "signature": payhip_sig},
            ]
            for payload in payhip_bad_payloads:
                c, _ = self._request(port, "POST", "/webhooks/payhip", json.dumps(payload).encode("utf-8"))
                self.assertEqual(c, 400, msg=f"Payhip should return 400 for {payload}")

            for bad_sepay_amt in (1e305, 0.1):
                c, _ = self._request(
                    port,
                    "POST",
                    "/webhooks/sepay",
                    json.dumps(
                        {
                            "id": 99999,
                            "transferType": "in",
                            "transferAmount": bad_sepay_amt,
                            "content": "AIS BILLCRAFT",
                        }
                    ).encode("utf-8"),
                    headers=sepay_hdr,
                )
                self.assertEqual(c, 400, msg=f"SePay should return 400 for transferAmount={bad_sepay_amt}")

            for bad_manual in (
                {"amount_usd": 1e305, "product_slug": "billcraft-pro"},
                {"amount_vnd": 0.1, "product_slug": "billcraft-pro"},
                {"amount_usd": 0.001, "product_slug": "billcraft-pro"},
            ):
                c, _ = self._request(port, "POST", "/api/revenue", json.dumps(bad_manual).encode("utf-8"))
                self.assertEqual(c, 400, msg=f"/api/revenue should return 400 for {bad_manual}")

            # Zero rows inserted from any of the invalid / sub-unit / overflow probes
            self.assertEqual(storage.get_revenue_summary(100.0)["tx_count"], 0)

            # Valid JPY Payhip payment (1000 JPY) converts to $6.50 USD cleanly (NOT $1,000!)
            jpy_payhip = json.dumps(
                {
                    "id": "ph-jpy-1",
                    "type": "paid",
                    "currency": "JPY",
                    "price": 1000,
                    "product_name": "BillCraft Pro",
                    "signature": payhip_sig,
                }
            ).encode("utf-8")
            c_jpy, d_jpy = self._request(port, "POST", "/webhooks/payhip", jpy_payhip)
            self.assertEqual(c_jpy, 200)
            self.assertAlmostEqual(d_jpy["amount_usd"], 6.5, places=2)
            self.assertFalse(storage.get_revenue_summary(100.0)["goal_reached"])
        finally:
            server.shutdown()
            server.server_close()

    def test_r3_dashboard_zero_http_500_on_huge_json_ints_parse_bool_and_approval_id_overflow(self) -> None:
        server, port, storage = self._start_server()
        try:
            sepay_hdr = {"Authorization": "Apikey sepay-token-789"}
            huge_5000_json = ('{"x": ' + ("9" * 5000) + "}").encode("utf-8")
            huge_5000_kofi_form = urllib.parse.urlencode({"data": huge_5000_json.decode("utf-8")}).encode("utf-8")

            # 1. Python 3.12 int_max_str_digits 5000-digit JSON integer -> HTTP 400 (NEVER HTTP 500!) on ALL 7 vectors
            endpoints = [
                ("/webhooks/kofi", huge_5000_json, {}),
                ("/webhooks/kofi", huge_5000_kofi_form, {"Content-Type": "application/x-www-form-urlencoded"}),
                ("/webhooks/payhip", huge_5000_json, {}),
                ("/webhooks/sepay", huge_5000_json, sepay_hdr),
                ("/api/run", huge_5000_json, {}),
                ("/api/revenue", huge_5000_json, {}),
                ("/api/hypotheses/kpi", huge_5000_json, {}),
            ]
            for ep, payload_bytes, hdrs in endpoints:
                code, data = self._request(port, "POST", ep, payload_bytes, headers=hdrs)
                self.assertEqual(code, 400, msg=f"Expected HTTP 400 for 5000-digit int on {ep}, got {code}: {data}")

            # 2. _parse_bool handles huge Python int (10**400) directly without OverflowError HTTP 500
            kpi_401 = ('{"hypothesis_id": "H4", "maintainer_responsive": ' + ("1" + "0" * 400) + "}").encode("utf-8")
            c_kpi, d_kpi = self._request(port, "POST", "/api/hypotheses/kpi", kpi_401)
            self.assertEqual(c_kpi, 200, msg=f"Unexpected status for 10**400 bool on KPI: {c_kpi} {d_kpi}")
            self.assertTrue(storage.get_latest_kpi("H4")["maintainer_responsive"])

            run_401 = ('{"niche": "billcraft-pro", "force": ' + ("1" + "0" * 400) + "}").encode("utf-8")
            c_run, d_run = self._request(port, "POST", "/api/run", run_401)
            self.assertEqual(c_run, 200, msg=f"Unexpected status for 10**400 bool on /api/run: {c_run} {d_run}")

            # 3. Huge SQLite >64-bit approval IDs -> HTTP 400 invalid_approval_id (NEVER HTTP 500!)
            c_ap1, d_ap1 = self._request(
                port,
                "POST",
                "/api/approvals/99999999999999999999999999999",
                json.dumps({"status": "approved"}).encode("utf-8"),
            )
            self.assertEqual(c_ap1, 400)
            self.assertEqual(d_ap1["error"], "invalid_approval_id")

            c_ap2, d_ap2 = self._request(
                port, "POST", "/api/approvals/99999999999999999999999/approve", b"{}"
            )
            self.assertEqual(c_ap2, 400)
            self.assertEqual(d_ap2["error"], "invalid_approval_id")

            c_ap0, d_ap0 = self._request(port, "POST", "/api/approvals/0/approve", b"{}")
            self.assertEqual(c_ap0, 400)
            self.assertEqual(d_ap0["error"], "invalid_approval_id")
        finally:
            server.shutdown()
            server.server_close()

    def test_r4_dashboard_non_ascii_and_surrogate_auth_and_deep_json_never_500(self) -> None:
        server, port, storage = self._start_server(dashboard_token="top-secret-dash-token")
        try:
            # 1. Non-ASCII & lone-surrogate tokens/signatures on ALL 4 auth/webhook routes MUST return 401/403 (NEVER 500!)
            kofi_emoji = json.dumps(
                {"verification_token": "🔥bad_token", "amount": "10", "currency": "USD"}
            ).encode("utf-8")
            self.assertEqual(self._request(port, "POST", "/webhooks/kofi", kofi_emoji)[0], 401)

            kofi_form_vi = urllib.parse.urlencode(
                {"data": json.dumps({"verification_token": "tiếng_việt", "amount": "10", "currency": "USD"})}
            ).encode("utf-8")
            self.assertEqual(self._request(port, "POST", "/webhooks/kofi", kofi_form_vi)[0], 401)

            # Lone UTF-16 surrogate in JSON string must also return 401 (never UnicodeEncodeError 500)
            kofi_surrogate = b'{"verification_token": "\\ud800", "amount": "10", "currency": "USD"}'
            self.assertEqual(self._request(port, "POST", "/webhooks/kofi", kofi_surrogate)[0], 401)

            payhip_emoji = json.dumps(
                {"signature": "🔥bad_sig", "type": "paid", "price": 900, "currency": "USD"}
            ).encode("utf-8")
            self.assertEqual(self._request(port, "POST", "/webhooks/payhip", payhip_emoji)[0], 403)

            payhip_body = json.dumps({"type": "paid", "price": 900, "currency": "USD"}).encode("utf-8")
            self.assertEqual(
                self._request(
                    port,
                    "POST",
                    "/webhooks/payhip",
                    payhip_body,
                    headers={"X-Payhip-Signature": "bad\xe9sig"},
                )[0],
                403,
            )

            sepay_body = json.dumps(
                {"id": 123, "transferType": "in", "transferAmount": 99000, "content": "AIS BILLCRAFT"}
            ).encode("utf-8")
            self.assertEqual(
                self._request(
                    port,
                    "POST",
                    "/webhooks/sepay",
                    sepay_body,
                    headers={"Authorization": "Apikey bad\xe9tok"},
                )[0],
                403,
            )

            self.assertEqual(
                self._request(
                    port,
                    "POST",
                    "/api/run",
                    b"{}",
                    headers={"X-Dashboard-Token": "bad\xe9tok"},
                )[0],
                401,
            )
            self.assertEqual(
                self._request(
                    port,
                    "POST",
                    "/api/run",
                    b"{}",
                    headers={"Authorization": "Bearer bad\xe9tok"},
                )[0],
                401,
            )

            # 2. Deeply nested JSON (30,000 levels, ~180 KB < MAX_BODY_BYTES) -> HTTP 400 invalid_json (NEVER 500!)
            deep_json = (b'{"a":' * 30000) + b"1" + (b"}" * 30000)
            deep_kofi_form = urllib.parse.urlencode({"data": deep_json.decode("ascii")}).encode("utf-8")
            deep_cases = [
                ("/webhooks/sepay", deep_json, {"Authorization": "Apikey sepay-token-789"}),
                ("/webhooks/kofi", deep_json, {}),
                ("/webhooks/kofi", deep_kofi_form, {"Content-Type": "application/x-www-form-urlencoded"}),
                ("/webhooks/payhip", deep_json, {}),
                ("/api/run", deep_json, {"X-Dashboard-Token": "top-secret-dash-token"}),
            ]
            for ep, payload_bytes, hdrs in deep_cases:
                code, data = self._request(port, "POST", ep, payload_bytes, headers=hdrs)
                self.assertEqual(code, 400, msg=f"Expected 400 for deeply nested JSON on {ep}, got {code}: {data}")
                self.assertEqual(data["error"], "invalid_json")

            # Confirm zero spurious revenue rows recorded
            self.assertEqual(storage.get_revenue_summary(100.0)["tx_count"], 0)
        finally:
            server.shutdown()
            server.server_close()

    def test_r5_unified_lone_surrogate_handling_webhooks_dashboard_and_storage(self) -> None:
        dash_token = "top-secret-dash-token"
        dash_hdr = {"X-Dashboard-Token": dash_token}
        sepay_hdr = {"Authorization": "Apikey sepay-token-789"}
        payhip_sha256 = hashlib.sha256(b"payhip-api-key-456").hexdigest()

        server, port, storage = self._start_server(
            dashboard_token=dash_token,
            max_runs_per_day=3,
        )
        try:
            # 1. Unauthenticated gates still strictly return 401/403 on lone surrogates (NEVER 400/500)
            self.assertEqual(
                self._request(
                    port,
                    "POST",
                    "/webhooks/kofi",
                    b'{"verification_token": "\\ud800", "amount": "10", "currency": "USD"}',
                )[0],
                401,
            )
            self.assertEqual(
                self._request(
                    port,
                    "POST",
                    "/webhooks/kofi",
                    urllib.parse.urlencode(
                        {"data": '{"verification_token": "\\ud800", "amount": "10", "currency": "USD"}'}
                    ).encode("utf-8"),
                    headers={"Content-Type": "application/x-www-form-urlencoded"},
                )[0],
                401,
            )
            self.assertEqual(
                self._request(
                    port,
                    "POST",
                    "/webhooks/payhip",
                    b'{"signature": "\\ud800", "type": "paid", "price": 900, "currency": "USD"}',
                )[0],
                403,
            )
            self.assertEqual(
                self._request(
                    port,
                    "POST",
                    "/webhooks/payhip",
                    b'{"type": "paid", "price": 900, "currency": "USD"}',
                    headers={"X-Payhip-Signature": "bad\xe9sig"},
                )[0],
                403,
            )
            self.assertEqual(
                self._request(
                    port,
                    "POST",
                    "/webhooks/sepay",
                    b'{"id": 1, "transferType": "in", "transferAmount": 99000, "content": "AIS BILLCRAFT"}',
                    headers={"Authorization": "Apikey bad\xe9tok"},
                )[0],
                403,
            )
            self.assertEqual(
                self._request(port, "POST", "/api/hypotheses/kpi", b'{"hypothesis_id": "\\ud800"}')[0],
                401,
            )

            # 2. Verified paid webhooks with lone surrogates succeed (HTTP 200) & persist verified revenue
            # 2a. SePay with lone surrogate in content
            c_sp, d_sp = self._request(
                port,
                "POST",
                "/webhooks/sepay",
                (
                    b'{"id": 9001, "transferType": "in", "transferAmount": 99000, '
                    b'"gateway": "MBBank", "content": "AIS BILLCRAFT \\ud800"}'
                ),
                headers=sepay_hdr,
            )
            self.assertEqual(c_sp, 200, msg=f"SePay surrogate failed: {d_sp}")
            self.assertEqual(d_sp["product_slug"], "billcraft-pro")
            self.assertEqual(d_sp["amount_vnd"], 99000)

            # 2b. SePay with 2,000-level nested extra object + lone surrogate (proves iterative sanitizer!)
            deep_extra = (b'{"n":' * 2000) + b'"\\ud800"' + (b"}" * 2000)
            sepay_deep = (
                b'{"id": 9002, "transferType": "in", "transferAmount": 249000, '
                b'"gateway": "MBBank", "content": "AIS COMBO2026 \\ud83d", "extra": '
                + deep_extra
                + b"}"
            )
            c_spd, d_spd = self._request(port, "POST", "/webhooks/sepay", sepay_deep, headers=sepay_hdr)
            self.assertEqual(c_spd, 200, msg=f"SePay deep+surrogate failed: {d_spd}")
            self.assertEqual(d_spd["product_slug"], "combo-tong-ket-2026")
            self.assertEqual(d_spd["amount_vnd"], 249000)

            # 2c. Ko-fi JSON + form-encoded with lone surrogate AND valid 4-byte emoji pair (\ud83d\udd25 -> 🔥)
            kofi_json_raw = (
                b'{"verification_token": "kofi-secret-123", "kofi_transaction_id": "KF-R5-1", '
                b'"from_name": "Alice \\ud800 \\ud83d\\udd25", "amount": "9.00", "currency": "USD", '
                b'"shop_items": [{"variation_name": "BillCraft Pro", "quantity": 1}]}'
            )
            c_kj, d_kj = self._request(port, "POST", "/webhooks/kofi", kofi_json_raw)
            self.assertEqual(c_kj, 200, msg=f"Ko-fi JSON surrogate failed: {d_kj}")
            self.assertEqual(d_kj["amount_usd"], 9.0)

            kofi_form_inner = (
                '{"verification_token": "kofi-secret-123", "kofi_transaction_id": "KF-R5-2", '
                '"from_name": "Bob \\ud800", "amount": "9.00", "currency": "USD", '
                '"shop_items": [{"variation_name": "Scope Shield \\ud83d", "quantity": 1}]}'
            )
            c_kf, d_kf = self._request(
                port,
                "POST",
                "/webhooks/kofi",
                urllib.parse.urlencode({"data": kofi_form_inner}).encode("utf-8"),
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )
            self.assertEqual(c_kf, 200, msg=f"Ko-fi form surrogate failed: {d_kf}")

            # 2d. Payhip valid sha256 body signature + surrogate email
            payhip_sha_raw = (
                f'{{"signature": "{payhip_sha256}", "id": "PH-R5-1", "type": "paid", '
                f'"price": 900, "currency": "USD", "email": "a@b.com\\ud83d", '
                f'"product_name": "BillCraft Pro"}}'
            ).encode("utf-8")
            c_ps, d_ps = self._request(port, "POST", "/webhooks/payhip", payhip_sha_raw)
            self.assertEqual(c_ps, 200, msg=f"Payhip sha256 surrogate failed: {d_ps}")

            # 2e. Payhip valid X-Payhip-Signature HMAC over RAW bytes containing \\ud83d (auth MUST run before sanitize!)
            payhip_hmac_raw = (
                b'{"id": "PH-R5-2", "type": "paid", "price": 900, "currency": "USD", '
                b'"email": "hmac@b.com\\ud83d", "product_name": "BillCraft Pro"}'
            )
            raw_hmac = hmac.new(b"payhip-api-key-456", payhip_hmac_raw, hashlib.sha256).hexdigest()
            c_ph, d_ph = self._request(
                port,
                "POST",
                "/webhooks/payhip",
                payhip_hmac_raw,
                headers={"X-Payhip-Signature": f"sha256={raw_hmac}"},
            )
            self.assertEqual(c_ph, 200, msg=f"Payhip HMAC raw-bytes surrogate failed: {d_ph}")

            # Verify persisted notes contain U+FFFD replacement char AND preserved 🔥 emoji
            rev_summary = storage.get_revenue_summary(100.0)
            self.assertEqual(rev_summary["verified_tx_count"], 6)
            notes_by_tx = {
                tx["external_tx_id"]: tx["buyer_note"] for tx in rev_summary["recent_transactions"]
            }
            self.assertIn("AIS BILLCRAFT \ufffd", notes_by_tx["sepay:9001"])
            self.assertIn("\ufffd", notes_by_tx["kofi:KF-R5-1"])
            self.assertIn("🔥", notes_by_tx["kofi:KF-R5-1"])
            self.assertIn("hmac@b.com\ufffd", notes_by_tx["payhip:PH-R5-2"])

            # 3. Invalid control/enum/lookup fields with \ud800 return clean HTTP 400 (NEVER 500!)
            c_k400, d_k400 = self._request(
                port, "POST", "/api/hypotheses/kpi", b'{"hypothesis_id": "\\ud800"}', headers=dash_hdr
            )
            self.assertEqual(c_k400, 400)
            self.assertEqual(d_k400["error"], "unknown_hypothesis:\ufffd")

            c_kofi_curr, d_kofi_curr = self._request(
                port,
                "POST",
                "/webhooks/kofi",
                b'{"verification_token": "kofi-secret-123", "amount": "10", "currency": "\\ud800"}',
            )
            self.assertEqual(c_kofi_curr, 400)
            self.assertEqual(d_kofi_curr["error"], "unsupported_currency:\ufffd")

            c_ph_curr, d_ph_curr = self._request(
                port,
                "POST",
                "/webhooks/payhip",
                f'{{"signature": "{payhip_sha256}", "type": "paid", "price": 900, "currency": "\\ud800"}}'.encode(
                    "utf-8"
                ),
            )
            self.assertEqual(c_ph_curr, 400)
            self.assertEqual(d_ph_curr["error"], "unsupported_currency:\ufffd")

            c_run_bool, d_run_bool = self._request(
                port, "POST", "/api/run", b'{"force": "\\ud800"}', headers=dash_hdr
            )
            self.assertEqual(c_run_bool, 400)
            self.assertIn("invalid_boolean:\ufffd", d_run_bool["error"])

            c_ap_bad, d_ap_bad = self._request(
                port, "POST", "/api/approvals/1", b'{"status": "\\ud800"}', headers=dash_hdr
            )
            self.assertEqual(c_ap_bad, 400)
            self.assertIn("\ufffd", d_ap_bad["error"])

            # 4. Authenticated dashboard write routes with surrogate text succeed (HTTP 200) & render cleanly
            c_kpi_ok, d_kpi_ok = self._request(
                port,
                "POST",
                "/api/hypotheses/kpi",
                b'{"hypothesis_id": "H1", "visits": 10, "notes": "emoji\\ud83d"}',
                headers=dash_hdr,
            )
            self.assertEqual(c_kpi_ok, 200, msg=f"KPI surrogate failed: {d_kpi_ok}")
            latest_kpi = storage.get_latest_kpi("H1")
            self.assertIsNotNone(latest_kpi)
            self.assertEqual(latest_kpi["notes"], "emoji\ufffd")

            c_rev_ok, d_rev_ok = self._request(
                port,
                "POST",
                "/api/revenue",
                b'{"amount_vnd": 99000, "product_slug": "billcraft-pro", "buyer_note": "emoji\\ud83d"}',
                headers=dash_hdr,
            )
            self.assertEqual(c_rev_ok, 200, msg=f"Manual revenue surrogate failed: {d_rev_ok}")
            self.assertTrue(d_rev_ok["ok"])

            c_run_ok, d_run_ok = self._request(
                port,
                "POST",
                "/api/run",
                b'{"niche": "billcraft-pro \\ud800"}',
                headers=dash_hdr,
            )
            self.assertEqual(c_run_ok, 200, msg=f"Run surrogate niche failed: {d_run_ok}")
            self.assertEqual(d_run_ok["status"], "completed_awaiting_human_approval")

            approvals = storage.list_approvals(status="pending")
            self.assertGreaterEqual(len(approvals), 1)
            ap_id = approvals[0]["id"]
            c_ap_ok, d_ap_ok = self._request(
                port,
                "POST",
                f"/api/approvals/{ap_id}/approve",
                b'{"note": "ok \\ud83d"}',
                headers=dash_hdr,
            )
            self.assertEqual(c_ap_ok, 200, msg=f"Approval surrogate note failed: {d_ap_ok}")
            self.assertTrue(d_ap_ok["ok"])

            # GET / and GET /api/status render cleanly as valid UTF-8 after all surrogate inserts
            c_html, body_html = self._request(port, "GET", "/")
            self.assertEqual(c_html, 200)
            self.assertIn("Agent Income Studio", str(body_html))
            c_st, body_st = self._request(port, "GET", "/api/status")
            self.assertEqual(c_st, 200)
            self.assertIsInstance(body_st, dict)
        finally:
            server.shutdown()
            server.server_close()

        # 5. Direct StudioStorage calls & iterative sanitizer edge cases (colliding keys + NULL external_tx_id)
        self.assertEqual(sanitize_text("ok \ud800 🔥"), "ok \ufffd 🔥")
        self.assertEqual(
            sanitize_surrogates({"a\ud800": (1, 2), "a\ud801": "override"}),
            {"a\ufffd": "override"},
        )
        self.assertEqual(sanitize_surrogates((("x\ud800",), 42)), (("x\ufffd",), 42))

        direct_db = StudioStorage(self.tmp_path / "direct_surrogate.db")
        rid = direct_db.create_run("offline-\ud800")
        direct_db.log_agent_event(rid, "Agent\ud800", "step\ud83d", "ok", "detail \ud800 🔥")
        aid = direct_db.enqueue_approval(rid, "listing\ud800", "web", "Title \ud83d", {"k\ud800": "v\ud83d🔥"})
        self.assertTrue(direct_db.update_approval_status(aid, "approved", "note \ud800"))
        with self.assertRaises(ValueError) as ctx_ap:
            direct_db.update_approval_status(aid, "bad\ud800")
        self.assertIn("\ufffd", str(ctx_ap.exception))
        direct_db.finish_run(rid, "completed", product_slug="slug-\ud800", summary={"m": "\ud83d"}, error_message="\ud800")

        # Nullable external_tx_id stays None (multiple NULL rows allowed by SQLite UNIQUE)
        r1 = direct_db.record_revenue("manual", "billcraft-pro", 3.83, 99000, "VND", external_tx_id=None, buyer_note="a\ud800")
        r2 = direct_db.record_revenue("manual", "billcraft-pro", 3.83, 99000, "VND", external_tx_id=None, buyer_note="b\ud83d")
        self.assertIsNotNone(r1)
        self.assertIsNotNone(r2)
        self.assertNotEqual(r1, r2)

        # Surrogate external_tx_id dedups consistently with has_revenue_tx
        r3 = direct_db.record_revenue("sepay_webhook", "billcraft-pro", 3.83, 99000, "VND", external_tx_id="tx-\ud800", verified=True)
        self.assertIsNotNone(r3)
        self.assertTrue(direct_db.has_revenue_tx("tx-\ud800"))
        self.assertIsNone(
            direct_db.record_revenue("sepay_webhook", "billcraft-pro", 3.83, 99000, "VND", external_tx_id="tx-\ud800", verified=True)
        )

        direct_db.upsert_hypothesis(
            MarketHypothesis(
                hypothesis_id="H-SURR-\ud800",
                track="vn_bundle",
                title="Hyp \ud83d 🔥",
                statement="Stmt \ud800",
                target_offers=["billcraft-pro"],
                channels=["web\ud800"],
                status="active",
            )
        )
        self.assertIsNotNone(direct_db.get_hypothesis("H-SURR-\ud800"))
        kid = direct_db.record_experiment_kpi(
            ExperimentKpi(hypothesis_id="H-SURR-\ud800", visits=5, notes="kpi \ud83d 🔥")
        )
        self.assertGreater(kid, 0)
        pid = direct_db.record_pivot_decision(
            PivotDecision(
                hypothesis_id="H-SURR-\ud800",
                verdict="KEEP",
                reason="reason \ud800",
                recommended_action="act \ud83d",
                metrics_snapshot={"note": "snap \ud800 🔥"},
            )
        )
        self.assertGreater(pid, 0)

    def test_t3_webhooks_resolve_unicode_nfd_vietnamese_titles_and_memos(self) -> None:
        server, port, storage = self._start_server()
        try:
            sepay_hdr = {"Authorization": "Apikey sepay-token-789"}
            payhip_sig = hashlib.sha256(b"payhip-api-key-456").hexdigest()

            nfd_combo_memo = unicodedata.normalize(
                "NFD", "Chuyển khoản mua gói Combo Tổng Kết 2026 nhanh"
            )
            nfd_combo_title = unicodedata.normalize("NFD", "Combo Tổng Kết 2026")
            nfd_setup_title = unicodedata.normalize("NFD", "Gói Setup May Đo 24h")

            # 1. /webhooks/sepay with NFD Vietnamese memo -> recorded as combo-tong-ket-2026 (NOT ignored)
            sepay_combo = json.dumps(
                {
                    "id": 991001,
                    "gateway": "MBBank",
                    "transferType": "in",
                    "transferAmount": 249000,
                    "content": nfd_combo_memo,
                    "referenceCode": "MB.NFD.001",
                }
            ).encode("utf-8")
            c1, d1 = self._request(port, "POST", "/webhooks/sepay", sepay_combo, headers=sepay_hdr)
            self.assertEqual(c1, 200)
            self.assertFalse(d1.get("ignored", False), msg=f"SePay NFD memo unexpectedly ignored: {d1}")
            self.assertEqual(d1["product_slug"], "combo-tong-ket-2026")
            self.assertEqual(d1["amount_vnd"], 249000)

            # 2. /webhooks/sepay with NFD Vietnamese 24h setup title -> setup-may-do-24h
            sepay_setup = json.dumps(
                {
                    "id": 991002,
                    "gateway": "MBBank",
                    "transferType": "in",
                    "transferAmount": 295000,
                    "content": unicodedata.normalize("NFD", "Đặt cọc Gói Setup May Đo 24h"),
                    "referenceCode": "MB.NFD.002",
                }
            ).encode("utf-8")
            c2, d2 = self._request(port, "POST", "/webhooks/sepay", sepay_setup, headers=sepay_hdr)
            self.assertEqual(c2, 200)
            self.assertFalse(d2.get("ignored", False))
            self.assertEqual(d2["product_slug"], "setup-may-do-24h")

            # 3. /webhooks/kofi with NFD variation_name -> combo-tong-ket-2026 (NOT combo-to-ng-ke-t-2026)
            kofi_nfd = urllib.parse.urlencode(
                {
                    "data": json.dumps(
                        {
                            "verification_token": "kofi-secret-123",
                            "kofi_transaction_id": "k-nfd-1",
                            "type": "Shop Order",
                            "amount": "19.00",
                            "currency": "USD",
                            "from_name": "Mai",
                            "shop_items": [
                                {
                                    "direct_link_code": "combo26",
                                    "variation_name": nfd_combo_title,
                                    "quantity": 1,
                                }
                            ],
                        }
                    )
                }
            ).encode("utf-8")
            c3, d3 = self._request(port, "POST", "/webhooks/kofi", kofi_nfd)
            self.assertEqual(c3, 200)
            self.assertEqual(d3["product_slug"], "combo-tong-ket-2026")
            self.assertAlmostEqual(d3["amount_usd"], 19.0, places=2)

            # 4. /webhooks/payhip with NFD item product_name & top-level product_name
            payhip_nfd_item = json.dumps(
                {
                    "id": "ph-nfd-1",
                    "type": "paid",
                    "currency": "USD",
                    "price": 1900,
                    "email": "buyer@example.com",
                    "items": [{"product_name": nfd_combo_title, "product_key": "k1", "quantity": 1}],
                    "signature": payhip_sig,
                }
            ).encode("utf-8")
            c4, d4 = self._request(port, "POST", "/webhooks/payhip", payhip_nfd_item)
            self.assertEqual(c4, 200)
            self.assertEqual(d4["product_slug"], "combo-tong-ket-2026")

            payhip_nfd_top = json.dumps(
                {
                    "id": "ph-nfd-2",
                    "type": "paid",
                    "currency": "USD",
                    "price": 4900,
                    "product_name": nfd_setup_title,
                    "signature": payhip_sig,
                }
            ).encode("utf-8")
            c5, d5 = self._request(port, "POST", "/webhooks/payhip", payhip_nfd_top)
            self.assertEqual(c5, 200)
            self.assertEqual(d5["product_slug"], "setup-may-do-24h")

            # Verify all 5 NFD orders recorded cleanly as verified revenue
            summary = storage.get_revenue_summary(100.0)
            self.assertEqual(summary["tx_count"], 5)
        finally:
            server.shutdown()
            server.server_close()

    def test_t3_r3_webhooks_resolve_zero_width_unicode_without_drop_corruption_or_hijack(self) -> None:
        server, port, storage = self._start_server()
        try:
            sepay_hdr = {"Authorization": "Apikey sepay-token-789"}
            payhip_sig = hashlib.sha256(b"payhip-api-key-456").hexdigest()

            # 1. /webhooks/sepay zero-width Vietnamese titles, crisp memos & Pass-1 precedence hijack probe
            sepay_cases = [
                (992001, 249000, "Combo\u200b Tổng\u200b Kết\u200b 2026", "combo-tong-ket-2026"),
                (992002, 295000, "Gói\u200c Setup\u200c May\u200c Đo\u200c 24h", "setup-may-do-24h"),
                (992003, 249000, "AIS COMBO\u200b2026", "combo-tong-ket-2026"),
                (992004, 590000, "AIS SETUP\u200b590", "setup-may-do-24h"),
                (992005, 890000, "AIS SETUP\u200b890", "setup-automation-24h"),
                (992006, 99000, "AIS BILL\u200bCRAFT", "billcraft-pro"),
                (992007, 99000, "Scope header AIS\u200bSHOPMARGIN", "smallshop-profit-margin-calc"),
            ]
            for tx_id, amount_vnd, memo, expected_slug in sepay_cases:
                body = json.dumps(
                    {
                        "id": tx_id,
                        "gateway": "MBBank",
                        "transferType": "in",
                        "transferAmount": amount_vnd,
                        "content": memo,
                        "referenceCode": f"MB.ZW.{tx_id}",
                    }
                ).encode("utf-8")
                code, data = self._request(port, "POST", "/webhooks/sepay", body, headers=sepay_hdr)
                self.assertEqual(code, 200, msg=f"SePay failed for {memo!r}: {data}")
                self.assertFalse(data.get("ignored", False), msg=f"SePay ignored {memo!r}: {data}")
                self.assertEqual(data["product_slug"], expected_slug, msg=f"Wrong slug for {memo!r}: {data}")
                self.assertEqual(data["amount_vnd"], amount_vnd)

            # 2. /webhooks/kofi zero-width Vietnamese product names -> exact canonical slugs
            kofi_cases = [
                ("k-zw-1", "19.00", "Combo\u200b Tổng\u200b Kết\u200b 2026", "combo-tong-ket-2026"),
                ("k-zw-2", "79.00", "Gói\u200c Setup\u200c Full\u200c Automation\u200c 24h (Pro)", "setup-automation-24h"),
            ]
            for tx_id, amt, title, expected_slug in kofi_cases:
                form_body = urllib.parse.urlencode(
                    {
                        "data": json.dumps(
                            {
                                "verification_token": "kofi-secret-123",
                                "kofi_transaction_id": tx_id,
                                "type": "Shop Order",
                                "amount": amt,
                                "currency": "USD",
                                "from_name": "Buyer",
                                "shop_items": [{"variation_name": title, "quantity": 1}],
                            }
                        )
                    }
                ).encode("utf-8")
                code, data = self._request(port, "POST", "/webhooks/kofi", form_body)
                self.assertEqual(code, 200, msg=f"Ko-fi failed for {title!r}: {data}")
                self.assertEqual(data["product_slug"], expected_slug, msg=f"Corrupted Ko-fi slug for {title!r}: {data}")

            # 3. /webhooks/payhip zero-width Vietnamese product names (items + top-level)
            payhip_item = json.dumps(
                {
                    "id": "ph-zw-1",
                    "type": "paid",
                    "currency": "USD",
                    "price": 4900,
                    "email": "buyer@example.com",
                    "items": [{"product_name": "Gói\u200c Setup\u200c May\u200c Đo\u200c 24h", "quantity": 1}],
                    "signature": payhip_sig,
                }
            ).encode("utf-8")
            c_ph1, d_ph1 = self._request(port, "POST", "/webhooks/payhip", payhip_item)
            self.assertEqual(c_ph1, 200)
            self.assertEqual(d_ph1["product_slug"], "setup-may-do-24h")

            payhip_top = json.dumps(
                {
                    "id": "ph-zw-2",
                    "type": "paid",
                    "currency": "USD",
                    "price": 1900,
                    "email": "buyer@example.com",
                    "product_name": "Combo\u200b Tổng\u200b Kết\u200b 2026",
                    "signature": payhip_sig,
                }
            ).encode("utf-8")
            c_ph2, d_ph2 = self._request(port, "POST", "/webhooks/payhip", payhip_top)
            self.assertEqual(c_ph2, 200)
            self.assertEqual(d_ph2["product_slug"], "combo-tong-ket-2026")

            summary = storage.get_revenue_summary(100.0)
            self.assertEqual(summary["verified_tx_count"], 11)
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()


