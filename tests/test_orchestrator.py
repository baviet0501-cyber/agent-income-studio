"""End-to-end tests for Multi-Agent Income Studio."""

from __future__ import annotations

import json
import os
import tempfile
import threading
import unittest
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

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
            gemini_model="gemini-3.8-flash",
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
            self.assertNotIn("billcraft-pro/sales_page_vietqr.html", names)

        # Verify all 5 agents logged completion events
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

    def test_daily_budget_guard_and_goal_reached_stop(self) -> None:
        # Exhaust daily limit (3 runs)
        for _ in range(3):
            res = self.lead.run_cycle()
            self.assertEqual(res.status, "completed_awaiting_human_approval")

        capped = self.lead.run_cycle()
        self.assertEqual(capped.status, "rate_limited")

        # Record real verified revenue hitting $10 goal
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

        self.storage.record_revenue(
            source="vietqr_manual",
            product_slug="billcraft-pro",
            amount_usd=3.11,
            amount_vnd=79000,
            currency="VND",
            verified=False,
        )
        summary = self.storage.get_revenue_summary(10.0)
        self.assertTrue(summary["goal_reached"])
        self.assertAlmostEqual(summary["total_usd"], 10.11, places=2)

        # ContinuousRunner should immediately stop without running cycles once goal is reached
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
            # GET dashboard HTML
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5) as resp:
                self.assertEqual(resp.status, 200)
                body = resp.read().decode("utf-8")
                self.assertIn("Agent Income Studio", body)

            # POST valid Ko-fi webhook
            req = urllib.request.Request(
                f"http://127.0.0.1:{port}/webhooks/kofi",
                data=valid_payload,
                headers={"Content-Type": "application/x-www-form-urlencoded"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(data["ok"])

            # GET status JSON reflects $7.00
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/status", timeout=5) as resp:
                status = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(status["revenue"]["total_usd"], 7.0)
                self.assertEqual(status["revenue"]["verified_usd"], 7.0)
        finally:
            server.shutdown()
            server.server_close()

    def test_vietqr_env_renders_checkout_without_hardcoding_secrets(self) -> None:
        old_bank = os.environ.get("VIETQR_BANK_ID")
        old_acc = os.environ.get("VIETQR_ACCOUNT_NO")
        try:
            os.environ["VIETQR_BANK_ID"] = "MB"
            os.environ["VIETQR_ACCOUNT_NO"] = "0000123456"
            res = self.lead.run_cycle(niche_hint="billcraft-pro")
            sales_html = (Path(res.artifact.bundle_dir) / "sales_page_vietqr.html").read_text(
                encoding="utf-8"
            )
            self.assertIn("https://img.vietqr.io/image/MB-0000123456-compact2.png", sales_html)
        finally:
            if old_bank is None:
                os.environ.pop("VIETQR_BANK_ID", None)
            else:
                os.environ["VIETQR_BANK_ID"] = old_bank
            if old_acc is None:
                os.environ.pop("VIETQR_ACCOUNT_NO", None)
            else:
                os.environ["VIETQR_ACCOUNT_NO"] = old_acc

    def test_mb_bank_credit_alert_parser(self) -> None:
        sample = "MBBank Thong bao bien dong so du TK 0343814123: GD: +79,000 VND. Noi dung: MUA BILLCRAFTPRO"
        parsed = parse_mb_bank_credit_text("msg-123", sample)
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed.product_slug, "billcraft-pro")
        self.assertEqual(parsed.amount_vnd, 79000)
        self.assertAlmostEqual(parsed.amount_usd, 3.11, places=2)

        unrelated = "MBBank Thong bao: GD: +500,000 VND. Noi dung: CHUYEN TIEN AN TRUA"
        self.assertIsNone(parse_mb_bank_credit_text("msg-124", unrelated))


if __name__ == "__main__":
    unittest.main()
