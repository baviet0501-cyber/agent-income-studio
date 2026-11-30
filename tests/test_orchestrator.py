"""Core end-to-end tests for Multi-Agent Income Studio."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
import threading
import unittest
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path
from unittest import mock

from orchestrator.config import Settings
from orchestrator.dashboard import create_dashboard_server, parse_kofi_webhook
from orchestrator.integrations import parse_mb_bank_credit_text
from orchestrator.lead import LeadOrchestratorAgent
from orchestrator.runner import ContinuousRunner
from orchestrator.storage import StudioStorage

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class OrchestratorTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        tmp_path = Path(self.tmp.name)
        self.settings = Settings(
            root_dir=PROJECT_ROOT,
            data_dir=tmp_path / "data",
            db_path=tmp_path / "data" / "studio.db",
            output_dir=tmp_path / "dist",
            llm_provider="offline",
            gemini_api_key="",
            gemini_model="gemini-3-flash-preview",
            openai_api_key="",
            openai_base_url="https://api.openai.com/v1",
            openai_model="gpt-4o-mini",
            revenue_goal_usd=10.0,
            primary_channel="kofi_vietqr",
            max_runs_per_day=3,
            max_llm_calls_per_run=5,
            cycle_interval_seconds=60,
            telegram_bot_token="",
            telegram_chat_id="",
            kofi_verification_token="secret-kofi-token",
            payhip_webhook_secret="",
            dashboard_host="127.0.0.1",
            dashboard_port=0,
        )
        self.storage = StudioStorage(self.settings.db_path)
        self.lead = LeadOrchestratorAgent(self.settings, self.storage)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_settings_load_defaults_for_sprint_and_guardrails(self) -> None:
        with tempfile.TemporaryDirectory() as empty_root:
            clean_env = {
                k: v
                for k, v in os.environ.items()
                if not k.startswith(
                    (
                        "AIS_",
                        "GEMINI_",
                        "OPENAI_",
                        "VIETQR_",
                        "PAYHIP_",
                        "KOFI_",
                        "SEPAY_",
                        "OWNER_",
                        "GDRIVE_",
                    )
                )
            }
            with mock.patch.dict(os.environ, clean_env, clear=True):
                loaded = Settings.load(Path(empty_root))
                self.assertEqual(loaded.revenue_goal_usd, 100.0)
                self.assertEqual(loaded.goal_deadline, "2026-12-05")
                self.assertEqual(loaded.vnd_per_usd, 25850.0)
                self.assertEqual(loaded.gemini_model, "gemini-3-flash-preview")
                self.assertEqual(loaded.vietqr_account_name, "")
                self.assertEqual(loaded.llm_provider, "offline")

            alias_env = {
                **clean_env,
                "PAYHIP_URL": "https://payhip.com/example-store",
                "KOFI_URL": "https://ko-fi.com/example-page",
            }
            with mock.patch.dict(os.environ, alias_env, clear=True):
                loaded_alias = Settings.load(Path(empty_root))
                self.assertEqual(loaded_alias.payhip_store_url, "https://payhip.com/example-store")
                self.assertEqual(loaded_alias.kofi_page_url, "https://ko-fi.com/example-page")

    def test_full_lead_cycle_packages_billcraft_pro_and_queues_approvals(self) -> None:
        result = self.lead.run_cycle(niche_hint="billcraft-pro")

        self.assertEqual(result.status, "completed_awaiting_human_approval")
        self.assertIsNotNone(result.brief)
        self.assertEqual(result.brief.slug, "billcraft-pro")
        self.assertIsNotNone(result.audit)
        self.assertTrue(result.audit.passed)
        self.assertEqual(result.audit.score, 100)

        zip_path = Path(result.artifact.zip_path)
        self.assertTrue(zip_path.exists())
        with zipfile.ZipFile(zip_path) as zf:
            names = zf.namelist()
            self.assertIn("billcraft-pro/index.html", names)
            self.assertIn("billcraft-pro/USER_GUIDE.md", names)
            self.assertIn("billcraft-pro/manifest.json", names)
            self.assertNotIn("billcraft-pro/sales_page_vietqr.html", names)

            manifest = json.loads(zf.read("billcraft-pro/manifest.json").decode("utf-8"))
            self.assertEqual(manifest["slug"], "billcraft-pro")
            self.assertTrue(manifest["version"])
            self.assertTrue(manifest["built_at"])
            listed_paths = {f["path"] for f in manifest["files"]}
            self.assertNotIn("sales_page_vietqr.html", listed_paths)
            self.assertIn("index.html", listed_paths)
            self.assertIn("USER_GUIDE.md", listed_paths)
            for entry in manifest["files"]:
                raw_member = zf.read(f"billcraft-pro/{entry['path']}")
                self.assertEqual(entry["size_bytes"], len(raw_member))
                self.assertEqual(entry["sha256"], hashlib.sha256(raw_member).hexdigest())

        # Verify all 5 worker agents logged completion events (no extra Lead event on normal run)
        events = self.storage.list_events_for_run(result.run_id)
        agents_seen = {e["agent_name"] for e in events}
        self.assertEqual(
            agents_seen,
            {
                "MarketResearchAgent",
                "ProductBuilderAgent",
                "ListingCopyAgent",
                "QualityAuditAgent",
                "DistributionDraftAgent",
            },
        )

        # Verify product release + 2 distribution drafts are pending human approval
        approvals = self.storage.list_approvals(status="pending")
        self.assertEqual(len(approvals), 3)
        self.assertTrue(self.storage.update_approval_status(approvals[0]["id"], "approved", "OK"))
        self.assertEqual(len(self.storage.list_approvals(status="pending")), 2)

    def test_daily_budget_guard_and_verified_only_goal_reached_stop(self) -> None:
        # Exhaust daily limit (3 runs)
        for _ in range(3):
            res = self.lead.run_cycle()
            self.assertEqual(res.status, "completed_awaiting_human_approval")

        capped = self.lead.run_cycle()
        self.assertEqual(capped.status, "rate_limited")

        # Record $7.00 verified revenue
        self.storage.record_revenue(
            source="kofi_webhook",
            product_slug="billcraft-pro",
            amount_usd=7.0,
            external_tx_id="tx-1",
            verified=True,
        )
        # Duplicate webhook transaction ID must not double-count
        dup = self.storage.record_revenue(
            source="kofi_webhook",
            product_slug="billcraft-pro",
            amount_usd=7.0,
            external_tx_id="tx-1",
            verified=True,
        )
        self.assertIsNone(dup)

        # Unverified $3.11 pushes total_usd to $10.11, but verified_usd stays $7.00 -> goal NOT reached!
        self.storage.record_revenue(
            source="vietqr_manual",
            product_slug="billcraft-pro",
            amount_usd=3.11,
            amount_vnd=79000,
            currency="VND",
            verified=False,
        )
        unverified_summary = self.storage.get_revenue_summary(10.0)
        self.assertAlmostEqual(unverified_summary["total_usd"], 10.11, places=2)
        self.assertAlmostEqual(unverified_summary["verified_usd"], 7.0, places=2)
        self.assertAlmostEqual(unverified_summary["unverified_usd"], 3.11, places=2)
        self.assertEqual(unverified_summary["progress_pct"], 70.0)
        self.assertFalse(unverified_summary["goal_reached"])

        # Add verified $3.50 -> verified_usd=$10.50 >= $10.00 -> goal REACHED!
        self.storage.record_revenue(
            source="sepay_webhook",
            product_slug="billcraft-pro",
            amount_usd=3.50,
            amount_vnd=90475,
            currency="VND",
            external_tx_id="sepay:tx-2",
            verified=True,
        )
        verified_summary = self.storage.get_revenue_summary(10.0)
        self.assertTrue(verified_summary["goal_reached"])
        self.assertAlmostEqual(verified_summary["verified_usd"], 10.50, places=2)
        self.assertEqual(verified_summary["progress_pct"], 100.0)

        # ContinuousRunner must immediately stop without running cycles once VERIFIED goal is reached
        runner = ContinuousRunner(self.settings, self.storage, self.lead, sleep_fn=lambda _: None)
        ran = runner.run_forever(interval_seconds=60, max_cycles=5)
        self.assertEqual(ran, 0)

    def test_kofi_webhook_verification_and_dashboard_endpoints(self) -> None:
        valid_payload = urllib.parse.urlencode(
            {
                "data": json.dumps(
                    {
                        "verification_token": "secret-kofi-token",
                        "kofi_transaction_id": "kofi-999",
                        "amount": "7.00",
                        "currency": "USD",
                        "tier_name": "billcraft-pro",
                        "from_name": "Alice",
                    }
                )
            }
        ).encode("utf-8")

        self.assertIsNotNone(parse_kofi_webhook(valid_payload, "secret-kofi-token"))
        self.assertIsNone(parse_kofi_webhook(valid_payload, "wrong-token"))

        server = create_dashboard_server(self.settings, self.storage, self.lead)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5) as resp:
                self.assertEqual(resp.status, 200)
                body = resp.read().decode("utf-8")
                self.assertIn("Agent Income Studio", body)

            req = urllib.request.Request(
                f"http://127.0.0.1:{port}/webhooks/kofi",
                data=valid_payload,
                headers={"Content-Type": "application/x-www-form-urlencoded"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(data["ok"])

            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/status", timeout=5) as resp:
                status = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(status["revenue"]["total_usd"], 7.0)
                self.assertEqual(status["revenue"]["verified_usd"], 7.0)
        finally:
            server.shutdown()
            server.server_close()

    def test_vietqr_env_renders_checkout_without_hardcoding_secrets(self) -> None:
        with mock.patch.dict(
            os.environ,
            {
                "VIETQR_BANK_ID": "MB",
                "VIETQR_ACCOUNT_NO": "0000123456",
                "VIETQR_ACCOUNT_NAME": "NGUYEN VAN A",
            },
            clear=False,
        ):
            res = self.lead.run_cycle(niche_hint="billcraft-pro")
            sales_html = (Path(res.artifact.bundle_dir) / "sales_page_vietqr.html").read_text(
                encoding="utf-8"
            )
            self.assertIn("https://img.vietqr.io/image/MB-0000123456-compact2.png", sales_html)
            self.assertIn("accountName=NGUYEN%20VAN%20A", sales_html)
            self.assertIn("addInfo=AIS%20BILLCRAFT", sales_html)

    def test_mb_bank_credit_alert_parser(self) -> None:
        # Canonical new memo & price (anonymized synthetic account 0000123456)
        canonical = "MBBank Thong bao bien dong so du TK 0000123456: GD: +99,000 VND. Noi dung: AIS BILLCRAFT"
        parsed = parse_mb_bank_credit_text("msg-123", canonical)
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed.product_slug, "billcraft-pro")
        self.assertEqual(parsed.amount_vnd, 99000)
        self.assertAlmostEqual(parsed.amount_usd, 3.83, places=2)

        # Legacy memo compatibility at 25,850 VND/USD FX
        legacy = "MBBank Thong bao bien dong so du TK 0000123456: GD: +79,000 VND. Noi dung: MUA BILLCRAFTPRO"
        parsed_legacy = parse_mb_bank_credit_text("msg-123b", legacy)
        self.assertIsNotNone(parsed_legacy)
        self.assertEqual(parsed_legacy.product_slug, "billcraft-pro")
        self.assertEqual(parsed_legacy.amount_vnd, 79000)
        self.assertAlmostEqual(parsed_legacy.amount_usd, 3.06, places=2)

        unrelated = "MBBank Thong bao: GD: +500,000 VND. Noi dung: CHUYEN TIEN AN TRUA"
        self.assertIsNone(parse_mb_bank_credit_text("msg-124", unrelated))

    def test_nonfinite_float_guards_progress_pct_cap_and_empty_account_name_override(self) -> None:
        # 1. Non-finite float env vars must degrade to finite defaults (Item 1)
        with tempfile.TemporaryDirectory() as empty_root:
            for bad_val in ("nan", "NaN", "inf", "Infinity", "-inf"):
                with mock.patch.dict(
                    os.environ,
                    {"AIS_VND_PER_USD": bad_val, "AIS_REVENUE_GOAL_USD": bad_val},
                    clear=True,
                ):
                    loaded = Settings.load(Path(empty_root))
                    self.assertEqual(loaded.vnd_per_usd, 25850.0)
                    self.assertEqual(loaded.revenue_goal_usd, 100.0)

        # 2. record_revenue rejects nan, inf, -inf, booleans, and negative amounts (Item 1)
        for bad_usd in (float("nan"), float("inf"), float("-inf"), -1.0, True):
            with self.assertRaises(ValueError):
                self.storage.record_revenue(
                    source="test",
                    product_slug="billcraft-pro",
                    amount_usd=bad_usd,  # type: ignore[arg-type]
                    verified=True,
                )
        for bad_vnd in (True, -100, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                self.storage.record_revenue(
                    source="test",
                    product_slug="billcraft-pro",
                    amount_usd=1.0,
                    amount_vnd=bad_vnd,  # type: ignore[arg-type]
                    verified=True,
                )

        # 3. progress_pct never displays contradictory 100.0% at $99.99 / $100.00 (Item 2)
        self.storage.record_revenue(
            source="sepay_webhook",
            product_slug="combo-tong-ket-2026",
            amount_usd=99.99,
            amount_vnd=2584742,
            currency="VND",
            external_tx_id="sepay:almost-100",
            verified=True,
        )
        almost = self.storage.get_revenue_summary(100.0)
        self.assertFalse(almost["goal_reached"])
        self.assertEqual(almost["progress_pct"], 99.9)
        self.assertLess(almost["progress_pct"], 100.0)

        self.storage.record_revenue(
            source="sepay_webhook",
            product_slug="combo-tong-ket-2026",
            amount_usd=0.01,
            amount_vnd=258,
            currency="VND",
            external_tx_id="sepay:hit-100",
            verified=True,
        )
        reached = self.storage.get_revenue_summary(100.0)
        self.assertTrue(reached["goal_reached"])
        self.assertEqual(reached["progress_pct"], 100.0)

        # 4. Non-finite AIS_VND_PER_USD env + explicit empty VIETQR_ACCOUNT_NAME="" override (Items 1 & 7)
        settings_with_name = Settings(
            root_dir=PROJECT_ROOT,
            data_dir=self.settings.data_dir,
            db_path=self.settings.db_path,
            output_dir=self.settings.output_dir,
            llm_provider="offline",
            gemini_api_key="",
            gemini_model="gemini-3-flash-preview",
            openai_api_key="",
            openai_base_url="https://api.openai.com/v1",
            openai_model="gpt-4o-mini",
            revenue_goal_usd=100.0,
            primary_channel="kofi_vietqr",
            max_runs_per_day=5,
            max_llm_calls_per_run=5,
            cycle_interval_seconds=60,
            telegram_bot_token="",
            telegram_chat_id="",
            kofi_verification_token="",
            payhip_webhook_secret="",
            dashboard_host="127.0.0.1",
            dashboard_port=0,
            vietqr_bank_id="MB",
            vietqr_account_no="0000123456",
            vietqr_account_name="STALE SETTINGS NAME",
        )
        lead_with_name = LeadOrchestratorAgent(settings_with_name, self.storage)
        with mock.patch.dict(
            os.environ,
            {
                "VIETQR_BANK_ID": "MB",
                "VIETQR_ACCOUNT_NO": "0000123456",
                "VIETQR_ACCOUNT_NAME": "",
                "AIS_VND_PER_USD": "inf",
            },
            clear=False,
        ):
            res = lead_with_name.run_cycle(niche_hint="billcraft-pro", force=True)
            sales_html = (Path(res.artifact.bundle_dir) / "sales_page_vietqr.html").read_text(
                encoding="utf-8"
            )
            self.assertNotIn("STALE SETTINGS NAME", sales_html)
            self.assertNotIn("accountName=", sales_html)
            self.assertIn("25,850 VND/USD", sales_html)

    def test_r3_storage_kpi_bounds_nonfinite_goal_and_subnormal_fx_guards(self) -> None:
        # 1. Subnormal AIS_VND_PER_USD / AIS_REVENUE_GOAL_USD degrade cleanly to defaults
        with tempfile.TemporaryDirectory() as empty_root:
            with mock.patch.dict(
                os.environ,
                {"AIS_VND_PER_USD": "1e-320", "AIS_REVENUE_GOAL_USD": "1e-320"},
                clear=True,
            ):
                loaded = Settings.load(Path(empty_root))
                self.assertEqual(loaded.vnd_per_usd, 25850.0)
                self.assertEqual(loaded.revenue_goal_usd, 100.0)

        # 2. record_revenue rejects SQLite >64-bit integer overflow cleanly with ValueError
        for huge_vnd in (1 << 63, 10**400):
            with self.assertRaises(ValueError):
                self.storage.record_revenue(
                    source="test",
                    product_slug="billcraft-pro",
                    amount_usd=10.0,
                    amount_vnd=huge_vnd,
                    verified=True,
                )

        # 3. get_revenue_summary sanitizes nan/inf/-inf/negative/bool/overflow goal_usd to finite default
        for bad_goal in (float("nan"), float("inf"), float("-inf"), -50.0, True, 10**400):
            summary = self.storage.get_revenue_summary(goal_usd=bad_goal)  # type: ignore[arg-type]
            self.assertEqual(summary["goal_usd"], 100.0)
            self.assertEqual(summary["remaining_usd"], 100.0)
            # Must serialize strictly as RFC 8259 JSON (no NaN/Infinity)
            dumped = json.dumps(summary, allow_nan=False)
            self.assertIn('"goal_usd": 100.0', dumped)

        # 4. update_approval_status rejects invalid / out-of-range 64-bit IDs with ValueError
        for bad_id in (0, -5, 1 << 63, 10**400, True):
            with self.assertRaises(ValueError):
                self.storage.update_approval_status(bad_id, "approved")  # type: ignore[arg-type]


if __name__ == "__main__":
    unittest.main()
