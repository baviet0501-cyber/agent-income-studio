"""Unit tests for F1 ($100 goal, 2026-12-05 deadline, verified-only gate) and F2 (market research & 48h pivots)."""

from __future__ import annotations

import tempfile
import unittest
import urllib.error
from datetime import date, datetime, timezone
from pathlib import Path
from unittest import mock

from orchestrator.agents import (
    CANONICAL_MEMO_MAP,
    CANONICAL_OFFERS,
    CATALOG_SEEDS,
    MarketResearchAgent,
    evaluate_pivots,
    resolve_product_slug_from_text,
)
from orchestrator.config import Settings, compute_deadline_status
from orchestrator.lead import LeadOrchestratorAgent
from orchestrator.llm import LLMClient
from orchestrator.models import ExperimentKpi, MarketHypothesis
from orchestrator.runner import ContinuousRunner
from orchestrator.storage import StudioStorage

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class MarketPivotTestCase(unittest.TestCase):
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
            revenue_goal_usd=100.0,
            primary_channel="kofi_vietqr",
            max_runs_per_day=4,
            max_llm_calls_per_run=8,
            cycle_interval_seconds=60,
            telegram_bot_token="",
            telegram_chat_id="",
            kofi_verification_token="",
            payhip_webhook_secret="",
            dashboard_host="127.0.0.1",
            dashboard_port=0,
            goal_deadline="2026-12-05",
            vnd_per_usd=25850.0,
            live_signals_enabled=False,
        )
        self.storage = StudioStorage(self.settings.db_path)
        self.lead = LeadOrchestratorAgent(self.settings, self.storage)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_deadline_countdown_semantics_inclusive_dec_5(self) -> None:
        nov_29 = compute_deadline_status("2026-12-05", today=date(2026, 11, 29))
        self.assertEqual(nov_29["days_remaining"], 6)
        self.assertFalse(nov_29["deadline_passed"])

        # Final active day: 2026-12-05 -> days_remaining=0, deadline_passed=False
        dec_5 = compute_deadline_status("2026-12-05", today=date(2026, 12, 5))
        self.assertEqual(dec_5["days_remaining"], 0)
        self.assertFalse(dec_5["deadline_passed"])

        # Expired day: 2026-12-06 -> days_remaining=0, deadline_passed=True
        dec_6 = compute_deadline_status("2026-12-05", today=date(2026, 12, 6))
        self.assertEqual(dec_6["days_remaining"], 0)
        self.assertTrue(dec_6["deadline_passed"])

        empty = compute_deadline_status("")
        self.assertIsNone(empty["days_remaining"])
        self.assertFalse(empty["deadline_passed"])

    def test_verified_only_revenue_gate_and_deadline_enforcement(self) -> None:
        # $150 unverified manual revenue must NOT satisfy the $100 goal
        self.storage.record_revenue(
            source="manual_unverified",
            product_slug="combo-tong-ket-2026",
            amount_usd=150.0,
            amount_vnd=3877500,
            currency="VND",
            verified=False,
        )
        summary = self.storage.get_revenue_summary(100.0, goal_deadline="2026-12-05", as_of_date=date(2026, 12, 1))
        self.assertFalse(summary["goal_reached"])
        self.assertEqual(summary["verified_usd"], 0.0)
        self.assertEqual(summary["unverified_usd"], 150.0)
        self.assertEqual(summary["progress_pct"], 0.0)
        self.assertEqual(summary["remaining_usd"], 100.0)

        # Cycle still runs when only unverified revenue exists and before deadline
        res_active = self.lead.run_cycle(niche_hint="billcraft-pro", as_of_date=date(2026, 12, 5))
        self.assertEqual(res_active.status, "completed_awaiting_human_approval")

        # After 2026-12-05 deadline -> skipped without force, executes with force=True
        res_expired = self.lead.run_cycle(niche_hint="billcraft-pro", as_of_date=date(2026, 12, 6))
        self.assertEqual(res_expired.status, "deadline_passed")

        runner = ContinuousRunner(self.settings, self.storage, self.lead, sleep_fn=lambda _: None)
        self.assertEqual(runner.run_forever(max_cycles=3, as_of_date=date(2026, 12, 6)), 0)

        res_forced = self.lead.run_cycle(
            niche_hint="billcraft-pro", force=True, as_of_date=date(2026, 12, 6)
        )
        self.assertEqual(res_forced.status, "completed_awaiting_human_approval")

        # Now record $100 verified revenue -> goal_already_reached without force
        self.storage.record_revenue(
            source="sepay_webhook",
            product_slug="setup-automation-24h",
            amount_usd=100.0,
            amount_vnd=2585000,
            currency="VND",
            external_tx_id="sepay:goal-hit",
            verified=True,
        )
        res_goal = self.lead.run_cycle(niche_hint="billcraft-pro", as_of_date=date(2026, 12, 2))
        self.assertEqual(res_goal.status, "goal_already_reached")

        res_goal_forced = self.lead.run_cycle(
            niche_hint="billcraft-pro", force=True, as_of_date=date(2026, 12, 2)
        )
        self.assertEqual(res_goal_forced.status, "completed_awaiting_human_approval")

    def test_canonical_six_offer_catalog_and_memo_resolver(self) -> None:
        self.assertEqual(len(CATALOG_SEEDS), 6)
        expected_slugs = {
            "billcraft-pro",
            "freelance-scope-shield-kit",
            "smallshop-profit-margin-calc",
            "combo-tong-ket-2026",
            "setup-may-do-24h",
            "setup-automation-24h",
        }
        self.assertEqual(set(CANONICAL_OFFERS.keys()), expected_slugs)

        # Ensure scripts/build_storefront.py required keys exist on every seed
        for item in CATALOG_SEEDS:
            for key in ("slug", "title", "pain_point_vi", "suggested_price_vnd", "suggested_price_usd"):
                self.assertIn(key, item)

        # Verify all canonical and legacy memo mappings
        for memo, expected_slug in CANONICAL_MEMO_MAP.items():
            self.assertEqual(resolve_product_slug_from_text(f"CK {memo}"), expected_slug)

        # Spaceless variants & anti-false-positive word boundary check
        self.assertEqual(resolve_product_slug_from_text("AISCOMBO2026"), "combo-tong-ket-2026")
        self.assertEqual(resolve_product_slug_from_text("AISSETUP890"), "setup-automation-24h")
        self.assertIsNone(resolve_product_slug_from_text("MUA HOROSCOPE APP"))
        self.assertIsNone(resolve_product_slug_from_text("CHUYEN TIEN AN TRUA"))

    def test_hypothesis_kpi_pivot_crud_and_idempotent_seeding(self) -> None:
        inserted_first = self.storage.ensure_default_hypotheses()
        self.assertEqual(inserted_first, 4)
        inserted_second = self.storage.ensure_default_hypotheses()
        self.assertEqual(inserted_second, 0)

        hyps = self.storage.list_hypotheses()
        self.assertEqual([h["hypothesis_id"] for h in hyps], ["H1", "H2", "H3", "H4"])

        kpi_id = self.storage.record_experiment_kpi(
            ExperimentKpi(
                hypothesis_id="H1",
                visits=180,
                tool_uses=95,
                checkout_intents=16,
                paid_orders=2,
                verified_revenue_vnd=498000,
                verified_revenue_usd=19.26,
                elapsed_hours=30.0,
            )
        )
        self.assertGreater(kpi_id, 0)
        latest = self.storage.get_latest_kpi("H1")
        self.assertIsNotNone(latest)
        self.assertEqual(latest["visits"], 180)
        self.assertEqual(latest["checkout_intents"], 16)

    def test_evaluate_pivots_all_h1_h4_rules(self) -> None:
        self.storage.ensure_default_hypotheses()
        now = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)

        # Scenario 1: H1 traffic hook failure (>=24h, <50 visits, 0 orders -> PIVOT)
        # H2 outreach failure (5 outreach, 0 inquiries -> PIVOT)
        # H3 36h failure (<$15 -> STOP)
        # H4 24h failure (0 matches -> STOP)
        self.storage.record_experiment_kpi(
            ExperimentKpi(hypothesis_id="H1", visits=30, elapsed_hours=26.0)
        )
        self.storage.record_experiment_kpi(
            ExperimentKpi(hypothesis_id="H2", outreach_sent=5, inquiries=0, elapsed_hours=20.0)
        )
        self.storage.record_experiment_kpi(
            ExperimentKpi(hypothesis_id="H3", visits=40, paid_orders=0, elapsed_hours=37.0)
        )
        self.storage.record_experiment_kpi(
            ExperimentKpi(hypothesis_id="H4", bounty_matches=0, maintainer_responsive=False, elapsed_hours=25.0)
        )

        decisions = {d.hypothesis_id: d for d in evaluate_pivots(self.storage, now_utc=now)}
        self.assertEqual(decisions["H1"].verdict, "PIVOT")
        self.assertIn("PIT", decisions["H1"].recommended_action)
        self.assertEqual(decisions["H2"].verdict, "PIVOT")
        self.assertEqual(decisions["H3"].verdict, "STOP")
        self.assertEqual(decisions["H4"].verdict, "STOP")

        # Verify statuses persisted in SQLite
        self.assertEqual(self.storage.get_hypothesis("H1")["status"], "pivoted")
        self.assertEqual(self.storage.get_hypothesis("H3")["status"], "stopped")
        self.assertEqual(self.storage.get_hypothesis("H4")["status"], "stopped")

        # Scenario 2: H1 checkout friction (>=150 visits, >=15 intents, 0 orders -> PIVOT SePay/149k)
        self.storage.record_experiment_kpi(
            ExperimentKpi(hypothesis_id="H1", visits=175, checkout_intents=18, paid_orders=0, elapsed_hours=40.0)
        )
        d2 = {d.hypothesis_id: d for d in evaluate_pivots(self.storage, now_utc=now)}
        self.assertEqual(d2["H1"].verdict, "PIVOT")
        self.assertIn("SePay", d2["H1"].recommended_action)

        # Scenario 3: H1 SCALE via verified ledger revenue + H2 SCALE + H3 SCALE + H4 KEEP
        self.storage.record_revenue(
            source="sepay_webhook",
            product_slug="combo-tong-ket-2026",
            amount_usd=9.63,
            amount_vnd=249000,
            currency="VND",
            external_tx_id="sepay:c1",
            verified=True,
        )
        self.storage.record_revenue(
            source="sepay_webhook",
            product_slug="combo-tong-ket-2026",
            amount_usd=9.63,
            amount_vnd=249000,
            currency="VND",
            external_tx_id="sepay:c2",
            verified=True,
        )
        self.storage.record_experiment_kpi(
            ExperimentKpi(hypothesis_id="H1", visits=210, checkout_intents=20, paid_orders=0, elapsed_hours=44.0)
        )
        self.storage.record_experiment_kpi(
            ExperimentKpi(
                hypothesis_id="H2",
                inquiries=4,
                paid_orders=1,
                verified_revenue_vnd=295000,
                elapsed_hours=30.0,
            )
        )
        self.storage.record_experiment_kpi(
            ExperimentKpi(
                hypothesis_id="H3",
                visits=240,
                paid_orders=1,
                verified_revenue_usd=19.0,
                elapsed_hours=28.0,
            )
        )
        self.storage.record_experiment_kpi(
            ExperimentKpi(
                hypothesis_id="H4",
                bounty_matches=1,
                maintainer_responsive=True,
                elapsed_hours=10.0,
            )
        )
        d3 = {d.hypothesis_id: d for d in evaluate_pivots(self.storage, now_utc=now)}
        self.assertEqual(d3["H1"].verdict, "SCALE")
        self.assertEqual(d3["H2"].verdict, "SCALE")
        self.assertEqual(d3["H3"].verdict, "SCALE")
        self.assertEqual(d3["H4"].verdict, "KEEP")
        self.assertEqual(self.storage.get_hypothesis("H1")["status"], "scaling")

    def test_market_research_live_signals_and_zero_fabrication_offline_fallback(self) -> None:
        llm = LLMClient(self.settings)

        # Injected real signal fetcher boosts score
        mock_signals = [{"source": "github_demand_proxy", "status": "ok", "demand_count": 80}]
        researcher = MarketResearchAgent(
            llm,
            storage=self.storage,
            settings=self.settings,
            signal_fetcher=lambda _offer: mock_signals,
        )
        brief = researcher.run(niche_hint="combo-tong-ket-2026")
        self.assertEqual(brief.slug, "combo-tong-ket-2026")
        self.assertEqual(brief.vietqr_memo, "AIS COMBO2026")
        self.assertEqual(brief.live_signals, mock_signals)
        self.assertGreater(brief.score, 60.0)

        # When live_signals_enabled=True and network fails -> zero fabricated numbers!
        online_settings = Settings(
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
            max_runs_per_day=4,
            max_llm_calls_per_run=8,
            cycle_interval_seconds=60,
            telegram_bot_token="",
            telegram_chat_id="",
            kofi_verification_token="",
            payhip_webhook_secret="",
            dashboard_host="127.0.0.1",
            dashboard_port=0,
            live_signals_enabled=True,
        )
        failing_researcher = MarketResearchAgent(llm, storage=self.storage, settings=online_settings)
        with mock.patch("urllib.request.urlopen", side_effect=urllib.error.URLError("offline")):
            signals = failing_researcher.fetch_live_signals(CANONICAL_OFFERS["billcraft-pro"])
        self.assertTrue(len(signals) >= 2)
        for sig in signals:
            self.assertEqual(sig["status"], "unavailable")
            self.assertNotIn("demand_count", sig)
            self.assertNotIn("stars", sig)

        # Stopped H2 hypothesis causes auto-selection to prefer active H1 offers
        self.storage.ensure_default_hypotheses()
        self.storage.update_hypothesis_status("H2", "stopped")
        selected = researcher.run(niche_hint="", cycle_index=0)
        self.assertEqual(selected.hypothesis_id, "H1")

    def test_cross_track_revenue_isolation_h1_vs_h3(self) -> None:
        now = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
        self.storage.ensure_default_hypotheses()

        # Direction 1: VN SePay/VietQR VND sales MUST NOT contaminate Global USD hypothesis H3
        self.storage.record_revenue(
            source="sepay_webhook",
            product_slug="combo-tong-ket-2026",
            amount_usd=9.63,
            amount_vnd=249000,
            currency="VND",
            external_tx_id="sepay:vn-only-1",
            verified=True,
        )
        self.storage.record_revenue(
            source="vietqr_cli",
            product_slug="combo-tong-ket-2026",
            amount_usd=9.63,
            amount_vnd=249000,
            currency="VND",
            external_tx_id="vietqr:vn-only-2",
            verified=True,
        )
        self.storage.record_experiment_kpi(
            ExperimentKpi(hypothesis_id="H3", visits=0, paid_orders=0, verified_revenue_usd=0.0, elapsed_hours=36.0)
        )
        decisions = {d.hypothesis_id: d for d in evaluate_pivots(self.storage, now_utc=now)}
        self.assertEqual(decisions["H3"].verdict, "STOP")
        self.assertEqual(decisions["H3"].metrics_snapshot["paid_orders"], 0)
        self.assertEqual(decisions["H3"].metrics_snapshot["verified_revenue_usd"], 0.0)
        self.assertEqual(self.storage.get_hypothesis("H3")["status"], "stopped")
        self.assertEqual(decisions["H1"].metrics_snapshot["paid_orders"], 2)
        self.assertEqual(decisions["H1"].metrics_snapshot["verified_revenue_vnd"], 498000)

        # Direction 2: Global Payhip USD order MUST NOT contaminate VN hypothesis H1
        with tempfile.TemporaryDirectory() as td2:
            st2 = StudioStorage(Path(td2) / "s2.db")
            st2.ensure_default_hypotheses()
            st2.record_revenue(
                source="payhip_webhook",
                product_slug="combo-tong-ket-2026",
                amount_usd=19.0,
                amount_vnd=491150,
                currency="USD",
                external_tx_id="payhip:global-1",
                verified=True,
            )
            st2.record_experiment_kpi(
                ExperimentKpi(hypothesis_id="H1", visits=180, checkout_intents=20, paid_orders=0, elapsed_hours=40.0)
            )
            st2.record_experiment_kpi(
                ExperimentKpi(hypothesis_id="H3", visits=50, paid_orders=0, elapsed_hours=20.0)
            )
            d2 = {d.hypothesis_id: d for d in evaluate_pivots(st2, now_utc=now)}
            self.assertEqual(d2["H1"].verdict, "PIVOT")
            self.assertEqual(d2["H1"].metrics_snapshot["paid_orders"], 0)
            self.assertEqual(d2["H3"].verdict, "KEEP")
            self.assertEqual(d2["H3"].metrics_snapshot["paid_orders"], 1)
            self.assertAlmostEqual(d2["H3"].metrics_snapshot["verified_revenue_usd"], 19.0, places=2)

            # Backward-compatible track=None aggregates all verified rows
            all_rev = st2.get_verified_revenue_for_offers(["combo-tong-ket-2026"])
            self.assertEqual(all_rev["paid_orders"], 1)

    def test_pivot_48h_dead_zones_closed_for_h1_and_h2(self) -> None:
        now = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
        self.storage.ensure_default_hypotheses()

        # H1 at 48h with 100 visits (<150), 15 checkout intents, 0 paid -> PIVOT (checkout friction, never MONITOR)
        self.storage.record_experiment_kpi(
            ExperimentKpi(hypothesis_id="H1", visits=100, checkout_intents=15, paid_orders=0, elapsed_hours=48.0)
        )
        # H2 at 72h with 1 inquiry (<3), 10 outreach, 0 paid -> PIVOT (never stuck in MONITOR)
        self.storage.record_experiment_kpi(
            ExperimentKpi(hypothesis_id="H2", inquiries=1, outreach_sent=10, paid_orders=0, elapsed_hours=72.0)
        )
        d1 = {d.hypothesis_id: d for d in evaluate_pivots(self.storage, now_utc=now)}
        self.assertEqual(d1["H1"].verdict, "PIVOT")
        self.assertIn("SePay", d1["H1"].recommended_action)
        self.assertEqual(d1["H2"].verdict, "PIVOT")

        # H1 at 48h with 100 visits, 12 checkout intents, 0 paid -> PIVOT (48h window expired without validation)
        self.storage.record_experiment_kpi(
            ExperimentKpi(hypothesis_id="H1", visits=100, checkout_intents=12, paid_orders=0, elapsed_hours=48.0)
        )
        # H2 at 48h with 2 inquiries (<3), 0 paid -> PIVOT
        self.storage.record_experiment_kpi(
            ExperimentKpi(hypothesis_id="H2", inquiries=2, outreach_sent=6, paid_orders=0, elapsed_hours=48.0)
        )
        d2 = {d.hypothesis_id: d for d in evaluate_pivots(self.storage, now_utc=now)}
        self.assertEqual(d2["H1"].verdict, "PIVOT")
        self.assertEqual(d2["H2"].verdict, "PIVOT")

    def test_live_signals_nondict_json_degrades_gracefully_and_two_pass_slug_priority(self) -> None:
        # 1. Non-dict valid JSON (`[]` and `null`) degrades to status='unavailable' without AttributeError (Item 5)
        class _RawResp:
            def __init__(self, body: bytes) -> None:
                self._body = body
                self.status = 200

            def read(self) -> bytes:
                return self._body

            def __enter__(self) -> "_RawResp":
                return self

            def __exit__(self, *args: object) -> None:
                return None

        online_settings = Settings(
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
            max_runs_per_day=4,
            max_llm_calls_per_run=8,
            cycle_interval_seconds=60,
            telegram_bot_token="",
            telegram_chat_id="",
            kofi_verification_token="",
            payhip_webhook_secret="",
            dashboard_host="127.0.0.1",
            dashboard_port=0,
            live_signals_enabled=True,
        )
        researcher = MarketResearchAgent(LLMClient(online_settings), storage=self.storage, settings=online_settings)
        for raw_json in (b"[1, 2, 3]", b"null"):
            with mock.patch("urllib.request.urlopen", return_value=_RawResp(raw_json)):
                signals = researcher.fetch_live_signals(CANONICAL_OFFERS["billcraft-pro"])
            json_sources = [s for s in signals if s["source"] != "storefront_pages"]
            self.assertEqual(len(json_sources), 3)
            for sig in json_sources:
                self.assertEqual(sig["status"], "unavailable")
                self.assertIn("Expected JSON object", sig["detail"])

        # 2. Two-pass canonical-before-legacy slug resolution prevents legacy \bSCOPE\b hijacking (Item 12)
        self.assertEqual(
            resolve_product_slug_from_text(
                "Transaction scope notification. TK 0000123456 GD: +99,000 VND. Noi dung: AIS SHOPMARGIN"
            ),
            "smallshop-profit-margin-calc",
        )
        self.assertEqual(
            resolve_product_slug_from_text("Scope summary for AIS BILLCRAFT order"),
            "billcraft-pro",
        )
        self.assertEqual(
            resolve_product_slug_from_text("Scope review for AIS COMBO2026"),
            "combo-tong-ket-2026",
        )
        self.assertEqual(
            resolve_product_slug_from_text("CK SCOPE"),
            "freelance-scope-shield-kit",
        )

    def test_r3_kpi_numeric_validation_and_live_signals_type_error_degradation(self) -> None:
        now = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
        self.storage.ensure_default_hypotheses()

        # 1. record_experiment_kpi rejects inf, -inf, nan, negative, bool, and >64-bit ints with ValueError
        bad_kpis = [
            ExperimentKpi(hypothesis_id="H3", elapsed_hours=36.0, verified_revenue_usd=float("inf")),
            ExperimentKpi(hypothesis_id="H3", elapsed_hours=36.0, verified_revenue_usd=float("-inf")),
            ExperimentKpi(hypothesis_id="H3", elapsed_hours=36.0, verified_revenue_usd=float("nan")),
            ExperimentKpi(hypothesis_id="H3", elapsed_hours=float("nan")),
            ExperimentKpi(hypothesis_id="H3", elapsed_hours=float("inf")),
            ExperimentKpi(hypothesis_id="H3", elapsed_hours=-1.0),
            ExperimentKpi(hypothesis_id="H1", visits=-5),
            ExperimentKpi(hypothesis_id="H1", visits=True),  # type: ignore[arg-type]
            ExperimentKpi(hypothesis_id="H1", visits=1 << 63),
            ExperimentKpi(hypothesis_id="H1", verified_revenue_vnd=10**400),
        ]
        for bad_kpi in bad_kpis:
            with self.assertRaises(ValueError, msg=f"Should have rejected KPI: {bad_kpi}"):
                self.storage.record_experiment_kpi(bad_kpi)

        # Ensure failing H3 stays STOP at 36h (never falsely rescued by rejected inf KPI)
        self.storage.record_experiment_kpi(
            ExperimentKpi(hypothesis_id="H3", visits=0, paid_orders=0, verified_revenue_usd=0.0, elapsed_hours=36.0)
        )
        decisions = {d.hypothesis_id: d for d in evaluate_pivots(self.storage, now_utc=now)}
        self.assertEqual(decisions["H3"].verdict, "STOP")

        # 2. fetch_live_signals catches TypeError on list/dict numeric JSON fields cleanly
        class _RawResp:
            def __init__(self, body: bytes) -> None:
                self._body = body
                self.status = 200

            def read(self) -> bytes:
                return self._body

            def __enter__(self) -> "_RawResp":
                return self

            def __exit__(self, *args: object) -> None:
                return None

        online_settings = Settings(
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
            max_runs_per_day=4,
            max_llm_calls_per_run=8,
            cycle_interval_seconds=60,
            telegram_bot_token="",
            telegram_chat_id="",
            kofi_verification_token="",
            payhip_webhook_secret="",
            dashboard_host="127.0.0.1",
            dashboard_port=0,
            live_signals_enabled=True,
        )
        researcher = MarketResearchAgent(
            LLMClient(online_settings), storage=self.storage, settings=online_settings
        )
        malformed_dict_json = b'{"stargazers_count": [1, 2], "total_count": {"a": 1}, "nbHits": [9]}'
        with mock.patch("urllib.request.urlopen", return_value=_RawResp(malformed_dict_json)):
            signals = researcher.fetch_live_signals(CANONICAL_OFFERS["billcraft-pro"])
        json_sources = [s for s in signals if s["source"] != "storefront_pages"]
        self.assertEqual(len(json_sources), 3)
        for sig in json_sources:
            self.assertEqual(sig["status"], "unavailable")
            self.assertIn("TypeError", sig["detail"])

    def test_r4_market_research_score_offer_bounds_400_digit_int_and_non_finite_signals(self) -> None:
        class _RawResp:
            def __init__(self, body: bytes) -> None:
                self._body = body
                self.status = 200

            def read(self) -> bytes:
                return self._body

            def __enter__(self) -> "_RawResp":
                return self

            def __exit__(self, *args: object) -> None:
                return None

        online_settings = Settings(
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
            max_runs_per_day=4,
            max_llm_calls_per_run=8,
            cycle_interval_seconds=60,
            telegram_bot_token="",
            telegram_chat_id="",
            kofi_verification_token="",
            payhip_webhook_secret="",
            dashboard_host="127.0.0.1",
            dashboard_port=0,
            live_signals_enabled=True,
        )
        researcher = MarketResearchAgent(
            LLMClient(online_settings), storage=self.storage, settings=online_settings
        )

        # 1. Valid RFC 8259 JSON with 400-digit integers must NEVER raise OverflowError in score_offer() / run()
        huge_400_json = (
            '{"stargazers_count": 5, "total_count": '
            + ("9" * 400)
            + ', "nbHits": '
            + ("9" * 400)
            + "}"
        ).encode("utf-8")
        with mock.patch("urllib.request.urlopen", return_value=_RawResp(huge_400_json)):
            brief = researcher.run(niche_hint="billcraft-pro")
        self.assertEqual(brief.slug, "billcraft-pro")
        self.assertGreaterEqual(brief.score, 0.0)
        self.assertLessEqual(brief.score, 100.0)

        # Compare against demand_count=100 (capped at +5.0 per signal, +10.0 total)
        capped_score = researcher.score_offer(
            CANONICAL_OFFERS["billcraft-pro"],
            {},
            signals=[
                {"source": "github_demand_proxy", "status": "ok", "demand_count": 100},
                {"source": "hn_algolia_demand", "status": "ok", "demand_count": 100},
            ],
        )
        self.assertEqual(brief.score, capped_score)

        # 2. Direct score_offer() safely ignores bool, NaN, Inf, bad strings, and non-dict entries
        baseline_score = researcher.score_offer(CANONICAL_OFFERS["billcraft-pro"], {}, signals=[])
        weird_score = researcher.score_offer(
            CANONICAL_OFFERS["billcraft-pro"],
            {},
            signals=[
                {"status": "ok", "demand_count": float("inf")},
                {"status": "ok", "demand_count": float("nan")},
                {"status": "ok", "demand_count": True},
                {"status": "ok", "demand_count": "not-a-number"},
                "not-a-dict",  # type: ignore[list-item]
            ],
        )
        self.assertEqual(weird_score, baseline_score)

        # 3. Deeply nested JSON (30,000 levels -> C _json RecursionError) degrades cleanly without crashing
        nested = (b'{"a":' * 30000) + b"1" + (b"}" * 30000)
        with mock.patch("urllib.request.urlopen", return_value=_RawResp(nested)):
            sigs = researcher.fetch_live_signals(CANONICAL_OFFERS["billcraft-pro"])
        json_sources = [s for s in sigs if s["source"] != "storefront_pages"]
        self.assertEqual(len(json_sources), 3)
        for sig in json_sources:
            self.assertEqual(sig["status"], "unavailable")
            self.assertIn("JSON nesting too deep", sig["detail"])

    def test_r5_live_signals_rejects_bool_negative_and_non_finite_integers(self) -> None:
        class _RawResp:
            def __init__(self, body: bytes) -> None:
                self._body = body
                self.status = 200

            def read(self) -> bytes:
                return self._body

            def __enter__(self) -> "_RawResp":
                return self

            def __exit__(self, *args: object) -> None:
                return None

        online_settings = Settings(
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
            max_runs_per_day=4,
            max_llm_calls_per_run=8,
            cycle_interval_seconds=60,
            telegram_bot_token="",
            telegram_chat_id="",
            kofi_verification_token="",
            payhip_webhook_secret="",
            dashboard_host="127.0.0.1",
            dashboard_port=0,
            live_signals_enabled=True,
        )
        researcher = MarketResearchAgent(
            LLMClient(online_settings), storage=self.storage, settings=online_settings
        )

        # 1. Booleans in integer fields MUST fail with TypeError (never coerced to 1/0) and yield zero boost
        bool_json = (
            b'{"stargazers_count": true, "forks_count": false, "open_issues_count": 0, '
            b'"total_count": true, "nbHits": true}'
        )
        with mock.patch("urllib.request.urlopen", return_value=_RawResp(bool_json)):
            bool_sigs = researcher.fetch_live_signals(CANONICAL_OFFERS["billcraft-pro"])
        json_bool = [s for s in bool_sigs if s["source"] != "storefront_pages"]
        self.assertEqual(len(json_bool), 3)
        for sig in json_bool:
            self.assertEqual(sig["status"], "unavailable")
            self.assertIn("TypeError", sig["detail"])
        baseline_score = researcher.score_offer(CANONICAL_OFFERS["billcraft-pro"], {}, signals=[])
        self.assertEqual(
            researcher.score_offer(CANONICAL_OFFERS["billcraft-pro"], {}, signals=bool_sigs),
            baseline_score,
        )

        # 2. Negative integers and non-finite floats (1e400 -> inf) MUST fail with ValueError
        for bad_json in (
            b'{"stargazers_count": -1, "total_count": -5, "nbHits": -1}',
            b'{"stargazers_count": 1e400, "total_count": 1e400, "nbHits": 1e400}',
        ):
            with mock.patch("urllib.request.urlopen", return_value=_RawResp(bad_json)):
                bad_sigs = researcher.fetch_live_signals(CANONICAL_OFFERS["billcraft-pro"])
            json_bad = [s for s in bad_sigs if s["source"] != "storefront_pages"]
            self.assertEqual(len(json_bad), 3)
            for sig in json_bad:
                self.assertEqual(sig["status"], "unavailable")
                self.assertIn("ValueError", sig["detail"])

        # 3. Valid integers + has_pages=true still parse cleanly
        valid_json = (
            b'{"stargazers_count": 12, "forks_count": 3, "open_issues_count": 0, '
            b'"has_pages": true, "total_count": 20, "nbHits": 15}'
        )
        with mock.patch("urllib.request.urlopen", return_value=_RawResp(valid_json)):
            ok_sigs = researcher.fetch_live_signals(CANONICAL_OFFERS["billcraft-pro"])
        gh_repo = next(s for s in ok_sigs if s["source"] == "github_repo")
        self.assertEqual(gh_repo["status"], "ok")
        self.assertEqual(gh_repo["stars"], 12)
        self.assertIs(gh_repo["has_pages"], True)


if __name__ == "__main__":
    unittest.main()

