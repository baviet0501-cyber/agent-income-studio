"""Tier 1 E2E (Happy-Path): Core CLI, $100 Goal/Deadline, Market/Pivot, LLM, Audit, Drafts & Bounties (F1–F5, F9)."""

from __future__ import annotations

import io
import json
import sqlite3
import unittest
import urllib.request
from datetime import datetime, timedelta, timezone
from unittest import mock

from tests.e2e._helpers import (
    DEFAULT_VND_PER_USD,
    DOWNLOADABLE_SLUGS,
    GOAL_DEADLINE,
    GOAL_USD,
    REPO_ROOT,
    SUPPORTED_GEMINI_MODEL_RE,
    IsolatedStudioEnv,
    LoopbackHTTPStub,
    assert_repo_dirs_unchanged,
    env_override_context,
    extract_status_metrics,
    import_contract_symbol,
    inspect_release_zip,
    parse_json_stdout,
    snapshot_repo_dirs,
)


class TestTier1CliCore(unittest.TestCase):
    """Tier 1 feature coverage for F1–F5, F9 and Coordinator Guardrails #3 & #5."""

    def test_t1_01_zero_secret_offline_once_and_status_json(self) -> None:
        """[F1, Guardrail #3] 0-secret offline --once & --status --json expose $100 goal and 2026-12-05 deadline."""
        before = snapshot_repo_dirs()
        with IsolatedStudioEnv() as sandbox:
            once_proc = sandbox.run_cli(["--once"])
            once_data = parse_json_stdout(once_proc, "[F1/Guardrail #3] main.py --once")
            self.assertNotEqual(
                once_data.get("status"),
                "failed",
                f"[F1/Guardrail #3] Offline --once failed: {once_data}",
            )

            status_proc = sandbox.run_cli(["--status", "--json"])
            status_data = parse_json_stdout(status_proc, "[F1/Contract §4] main.py --status --json")
            metrics = extract_status_metrics(status_data)

            self.assertEqual(
                metrics["goal_usd"],
                GOAL_USD,
                f"[F1] Expected default goal_usd={GOAL_USD}, got {metrics['goal_usd']} in {status_data}",
            )
            self.assertEqual(
                metrics["deadline"],
                GOAL_DEADLINE,
                f"[F1] Expected goal deadline={GOAL_DEADLINE}, got {metrics['deadline']} in {status_data}",
            )
            self.assertEqual(
                metrics["verified_usd"],
                0.0,
                f"[F1] Expected initial verified_usd=0.0, got {metrics['verified_usd']}",
            )
            self.assertIs(
                metrics["goal_reached"],
                False,
                f"[F1] Expected goal_reached=False at $0 verified, got {metrics['goal_reached']}",
            )
            self.assertIsNotNone(
                metrics["pending_approvals"],
                f"[F1/Contract §4] --status --json must include pending_approvals: {status_data}",
            )
            self.assertIsNotNone(
                metrics["hypotheses"],
                f"[F2/Contract §4] --status --json must include active hypotheses: {status_data}",
            )
        assert_repo_dirs_unchanged(before, context="[F1] zero-secret offline cycle")

    def test_t1_02_record_sale_vnd_default_fx_and_verified_goal_progress(self) -> None:
        """[F1, Contract §1 & §4] --record-sale-vnd uses 25,850 VND/USD FX and gates completion on verified >= $100."""
        with IsolatedStudioEnv() as sandbox:
            p1 = sandbox.run_cli(
                [
                    "--record-sale-vnd",
                    "258500",
                    "--product",
                    "combo-tong-ket-2026",
                    "--buyer",
                    "buyer@example.com",
                    "--ref",
                    "MB-T1-001",
                    "--verified",
                ]
            )
            parse_json_stdout(p1, "[F1/Contract §4] --record-sale-vnd 1st verified sale")

            st1 = extract_status_metrics(
                parse_json_stdout(sandbox.run_cli(["--status", "--json"]), "[F1] status after 1st sale")
            )
            self.assertAlmostEqual(
                st1["verified_usd"] or 0.0,
                round(258500 / DEFAULT_VND_PER_USD, 2),
                places=2,
                msg=f"[F1/Contract §1] Expected $10.00 at 25,850 FX, got {st1}",
            )
            self.assertIs(
                st1["goal_reached"],
                False,
                f"[F1] Goal should NOT be reached at $10.00 verified: {st1}",
            )

            p2 = sandbox.run_cli(
                [
                    "--record-sale-vnd",
                    "2326500",
                    "--product",
                    "combo-tong-ket-2026",
                    "--buyer",
                    "buyer2@example.com",
                    "--ref",
                    "MB-T1-002",
                    "--verified",
                ]
            )
            parse_json_stdout(p2, "[F1/Contract §4] --record-sale-vnd 2nd verified sale")

            st2 = extract_status_metrics(
                parse_json_stdout(sandbox.run_cli(["--status", "--json"]), "[F1] status after 2nd sale")
            )
            self.assertAlmostEqual(
                st2["verified_usd"] or 0.0,
                100.0,
                places=2,
                msg=f"[F1] Expected exact $100.00 verified total, got {st2}",
            )
            self.assertIs(
                st2["goal_reached"],
                True,
                f"[F1] Goal MUST be reached at $100.00 verified: {st2}",
            )

    def test_t1_03_verified_gemini_model_default_and_env_example_alignment(self) -> None:
        """[F3, Guardrail #5] Default Gemini model is a valid supported Google AI Studio ID (never gemini-3.8-flash)."""
        Settings = import_contract_symbol("orchestrator.config", "Settings", "[F3/Guardrail #5]")
        with IsolatedStudioEnv() as sandbox:
            # Omit GEMINI_MODEL so Settings.load() uses its built-in default (not .env)
            env = sandbox.clean_env(omit_keys=("GEMINI_MODEL", "AIS_REVENUE_GOAL_USD", "AIS_GOAL_DEADLINE", "AIS_VND_PER_USD"))
            # Load from sandbox.root (no .env file) to verify pure code defaults
            with env_override_context(env):
                settings = Settings.load(sandbox.root)

        model = str(getattr(settings, "gemini_model", "")).strip()
        self.assertNotEqual(
            model,
            "gemini-3.8-flash",
            "[F3/Guardrail #5] Default gemini_model is still invalid typo 'gemini-3.8-flash'!",
        )
        self.assertRegex(
            model,
            SUPPORTED_GEMINI_MODEL_RE,
            f"[F3/Guardrail #5] Default gemini_model={model!r} is not a verified supported Gemini model ID",
        )

        env_example = (REPO_ROOT / ".env.example").read_text(encoding="utf-8")
        kv: dict[str, str] = {}
        for line in env_example.splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            kv[k.strip()] = v.strip().strip('"').strip("'")

        self.assertEqual(
            kv.get("GEMINI_MODEL"),
            model,
            f"[F3/Guardrail #5] .env.example GEMINI_MODEL={kv.get('GEMINI_MODEL')!r} != Settings default {model!r}",
        )
        self.assertIn(
            kv.get("AIS_REVENUE_GOAL_USD"),
            ("100", "100.0"),
            f"[F1] .env.example must declare AIS_REVENUE_GOAL_USD=100(.0), got {kv.get('AIS_REVENUE_GOAL_USD')!r}",
        )
        self.assertEqual(
            kv.get("AIS_GOAL_DEADLINE"),
            GOAL_DEADLINE,
            f"[F1] .env.example must declare AIS_GOAL_DEADLINE={GOAL_DEADLINE}, got {kv.get('AIS_GOAL_DEADLINE')!r}",
        )
        self.assertIn(
            kv.get("AIS_VND_PER_USD"),
            ("25850", "25850.0"),
            f"[F1] .env.example must declare AIS_VND_PER_USD=25850, got {kv.get('AIS_VND_PER_USD')!r}",
        )

    def test_t1_04_market_hypothesis_ledger_and_evaluate_pivots_json(self) -> None:
        """[F2, Contract §4] --once persists MarketHypothesis/KPI/Pivot ledger tables & --evaluate-pivots --json works."""
        with IsolatedStudioEnv() as sandbox:
            parse_json_stdout(sandbox.run_cli(["--once"]), "[F2] --once before pivot evaluation")
            pivot_proc = sandbox.run_cli(["--evaluate-pivots", "--json"])
            pivot_data = parse_json_stdout(pivot_proc, "[F2/Contract §4] main.py --evaluate-pivots --json")
            self.assertIsInstance(
                pivot_data,
                (dict, list),
                f"[F2] Expected JSON dict/list from --evaluate-pivots --json, got {type(pivot_data).__name__}",
            )

            self.assertTrue(sandbox.db_path.exists(), "[F2] Isolated studio.db was not created")
            with sqlite3.connect(sandbox.db_path) as conn:
                tables = {
                    row[0].lower()
                    for row in conn.execute(
                        "SELECT name FROM sqlite_master WHERE type='table'"
                    ).fetchall()
                }
                has_hyp_table = any("hypothes" in t for t in tables)
                has_kpi_table = any("kpi" in t or "experiment" in t for t in tables)
                has_pivot_table = any("pivot" in t for t in tables)
                self.assertTrue(
                    has_hyp_table and has_kpi_table and has_pivot_table,
                    f"[F2] Expected hypothesis/KPI/pivot SQLite tables, found tables={sorted(tables)}",
                )
                hyp_tables = [t for t in tables if "hypothes" in t]
                hyp_count = sum(
                    conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                    for t in hyp_tables
                )
                self.assertGreaterEqual(
                    hyp_count,
                    1,
                    f"[F2] Expected >=1 persisted hypothesis row after --once, found {hyp_count}",
                )

    def test_t1_05_llm_client_openai_loopback_and_gemini_thought_filtering(self) -> None:
        """[F3] LLMClient works against OpenAI loopback stub and strips Gemini thought:true parts with maxOutputTokens>=1024."""
        Settings = import_contract_symbol("orchestrator.config", "Settings", "[F3]")
        LLMClient = import_contract_symbol("orchestrator.llm", "LLMClient", "[F3]")

        with IsolatedStudioEnv() as sandbox:
            # (a) OpenAI loopback stub
            openai_body = json.dumps(
                {"choices": [{"message": {"content": "OPENAI_LOOPBACK_OK"}}]}
            )
            with LoopbackHTTPStub([(200, openai_body, "application/json")]) as stub:
                env_oa = sandbox.clean_env(
                    {
                        "AIS_LLM_PROVIDER": "openai",
                        "OPENAI_API_KEY": "test-openai-key",
                        "OPENAI_BASE_URL": f"{stub.base_url}/v1",
                        "OPENAI_MODEL": "gpt-4o-mini",
                    }
                )
                with env_override_context(env_oa):
                    settings_oa = Settings.load(sandbox.root)
                    client_oa = LLMClient(settings_oa)
                    resp_oa = client_oa.generate("sys", "user prompt", "FALLBACK")

                self.assertEqual(resp_oa.text, "OPENAI_LOOPBACK_OK", f"[F3] OpenAI text mismatch: {resp_oa}")
                self.assertFalse(resp_oa.used_fallback, f"[F3] OpenAI unexpectedly used fallback: {resp_oa}")
                self.assertEqual(len(stub.recorded_requests), 1)
                sent = json.loads(stub.recorded_requests[0]["body"])
                self.assertIn("messages", sent)

            # (b) Gemini HTTP boundary check for thought:true filtering & maxOutputTokens >= 1024
            captured_payloads: list[dict] = []

            class _FakeHTTPResp:
                def __init__(self, body_bytes: bytes) -> None:
                    self._bio = io.BytesIO(body_bytes)
                    self.status = 200

                def read(self) -> bytes:
                    return self._bio.read()

                def __enter__(self) -> "_FakeHTTPResp":
                    return self

                def __exit__(self, *args) -> None:
                    return None

            gemini_payload_bytes = json.dumps(
                {
                    "candidates": [
                        {
                            "content": {
                                "parts": [
                                    {"thought": True, "text": "SECRET_THOUGHT_LEAK"},
                                    {"text": "CLEAN_GEMINI_OUTPUT"},
                                ]
                            }
                        }
                    ]
                }
            ).encode("utf-8")

            def _fake_urlopen(req, timeout=30):
                raw = req.data.decode("utf-8") if getattr(req, "data", None) else "{}"
                captured_payloads.append(json.loads(raw))
                return _FakeHTTPResp(gemini_payload_bytes)

            env_gem = sandbox.clean_env(
                {
                    "AIS_LLM_PROVIDER": "gemini",
                    "GEMINI_API_KEY": "test-gemini-key",
                    "GEMINI_MODEL": "gemini-2.5-flash",
                }
            )
            with env_override_context(env_gem):
                settings_gem = Settings.load(sandbox.root)
                client_gem = LLMClient(settings_gem)
                with mock.patch.object(urllib.request, "urlopen", side_effect=_fake_urlopen):
                    resp_gem = client_gem.generate("sys", "user", "FALLBACK")

            self.assertFalse(resp_gem.used_fallback, f"[F3] Gemini unexpectedly fell back: {resp_gem}")
            self.assertIn("CLEAN_GEMINI_OUTPUT", resp_gem.text, f"[F3] Missing clean Gemini text: {resp_gem.text}")
            self.assertNotIn(
                "SECRET_THOUGHT_LEAK",
                resp_gem.text,
                f"[F3] Gemini thought:true part leaked into output: {resp_gem.text!r}",
            )
            self.assertTrue(captured_payloads, "[F3] Gemini HTTP request was not sent")
            gen_cfg = captured_payloads[0].get("generationConfig", {})
            self.assertGreaterEqual(
                int(gen_cfg.get("maxOutputTokens", 0)),
                1024,
                f"[F3] Expected Gemini maxOutputTokens >= 1024, got {gen_cfg}",
            )

    def test_t1_06_quality_audit_passes_curated_product_bundle(self) -> None:
        """[F5] QualityAuditAgent passes a curated product cycle with high score and packaged artifact."""
        with IsolatedStudioEnv() as sandbox:
            proc = sandbox.run_cli(["--once", "--force", "--niche", "billcraft-pro"])
            data = parse_json_stdout(proc, "[F5] --once --force --niche billcraft-pro")
            audit = data.get("audit") or {}
            self.assertIs(
                audit.get("passed"),
                True,
                f"[F5] Expected curated billcraft-pro to pass QualityAuditAgent: {audit}",
            )
            self.assertGreaterEqual(
                int(audit.get("score", 0)),
                70,
                f"[F5] Expected strong quality score >=70 for curated product, got {audit}",
            )
            artifact = data.get("artifact") or {}
            zip_path = artifact.get("zip_path", "")
            self.assertTrue(
                zip_path and str(sandbox.dist_dir) in zip_path,
                f"[F5/F6] Expected packaged artifact in isolated dist dir {sandbox.dist_dir}, got {artifact}",
            )

    def test_t1_07_distribution_draft_agent_product_accurate_copy(self) -> None:
        """[F4] DistributionDraftAgent generates product-specific copy (never hardcoded BillCraft Pro copy)."""
        with IsolatedStudioEnv() as sandbox:
            p_scope = sandbox.run_cli(["--once", "--force", "--niche", "freelance-scope-shield-kit"])
            d_scope = parse_json_stdout(p_scope, "[F4] --once --niche freelance-scope-shield-kit")
            scope_drafts = d_scope.get("drafts") or []
            self.assertTrue(scope_drafts, f"[F4] No distribution drafts generated for scope shield: {d_scope}")
            scope_text = json.dumps(scope_drafts, ensure_ascii=False).lower()
            self.assertNotIn(
                "billcraft",
                scope_text,
                f"[F4] Scope Shield distribution draft still leaks hardcoded 'BillCraft' copy: {scope_text[:400]}",
            )
            self.assertTrue(
                any(k in scope_text for k in ("scope", "freelance", "hợp đồng", "contract", "milestone")),
                f"[F4] Scope Shield draft lacks product-relevant keywords: {scope_text[:400]}",
            )

            p_margin = sandbox.run_cli(["--once", "--force", "--niche", "smallshop-profit-margin-calc"])
            d_margin = parse_json_stdout(p_margin, "[F4] --once --niche smallshop-profit-margin-calc")
            margin_drafts = d_margin.get("drafts") or []
            self.assertTrue(margin_drafts, f"[F4] No distribution drafts generated for shopmargin: {d_margin}")
            margin_text = json.dumps(margin_drafts, ensure_ascii=False).lower()
            self.assertNotIn(
                "billcraft",
                margin_text,
                f"[F4] ShopMargin distribution draft still leaks hardcoded 'BillCraft' copy: {margin_text[:400]}",
            )
            self.assertTrue(
                any(k in margin_text for k in ("margin", "shopee", "tiktok", "hkd", "lợi nhuận", "roas")),
                f"[F4] ShopMargin draft lacks product-relevant keywords: {margin_text[:400]}",
            )

    def test_t1_08_scan_bounties_json_filters_valid_under_12h_paypal_issue(self) -> None:
        """[F9, Contract §4] --scan-bounties --json keeps only <12h, 0-PR, <3-comment Python/JS/TS PayPal BountyHub issues."""
        now = datetime.now(timezone.utc)
        fresh_ts = (now - timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
        stale_ts = (now - timedelta(hours=20)).strftime("%Y-%m-%dT%H:%M:%SZ")

        fake_issues = [
            {
                "number": 101,
                "title": "[Bounty $75 PayPal] Fix Python CLI parser crash",
                "url": "https://github.com/bountyhub-org/py-tool/issues/101",
                "repository": {"nameWithOwner": "bountyhub-org/py-tool", "primaryLanguage": {"name": "Python"}},
                "createdAt": fresh_ts,
                "commentsCount": 1,
                "comments": [{"body": "reproduced"}],
                "labels": [{"name": "bounty"}, {"name": "bountyhub"}, {"name": "python"}],
                "body": "BountyHub verified $75 payout via PayPal. Fix Python parser.",
                "linkedPullRequests": 0,
            },
            {
                "number": 102,
                "title": "[Bounty $100 PayPal] Stale 20h Python bug",
                "url": "https://github.com/bountyhub-org/py-tool/issues/102",
                "repository": {"nameWithOwner": "bountyhub-org/py-tool", "primaryLanguage": {"name": "Python"}},
                "createdAt": stale_ts,
                "commentsCount": 0,
                "comments": [],
                "labels": [{"name": "bounty"}, {"name": "bountyhub"}],
                "body": "BountyHub PayPal payout.",
                "linkedPullRequests": 0,
            },
            {
                "number": 103,
                "title": "[Bounty $80 PayPal] Already has PR",
                "url": "https://github.com/bountyhub-org/js-tool/issues/103",
                "repository": {"nameWithOwner": "bountyhub-org/js-tool", "primaryLanguage": {"name": "TypeScript"}},
                "createdAt": fresh_ts,
                "commentsCount": 1,
                "comments": [{"body": "PR #55 opened"}],
                "labels": [{"name": "bounty"}, {"name": "bountyhub"}],
                "body": "BountyHub PayPal payout. Linked PR exists.",
                "linkedPullRequests": 1,
                "pullRequests": [{"number": 55}],
            },
            {
                "number": 104,
                "title": "[Bounty $60 PayPal] Too many comments",
                "url": "https://github.com/bountyhub-org/js-tool/issues/104",
                "repository": {"nameWithOwner": "bountyhub-org/js-tool", "primaryLanguage": {"name": "JavaScript"}},
                "createdAt": fresh_ts,
                "commentsCount": 4,
                "comments": [{"body": "1"}, {"body": "2"}, {"body": "3"}, {"body": "4"}],
                "labels": [{"name": "bounty"}, {"name": "bountyhub"}],
                "body": "BountyHub PayPal payout.",
                "linkedPullRequests": 0,
            },
            {
                "number": 105,
                "title": "[HHS US-Only] Federal health data grant",
                "url": "https://github.com/hhs-gov/data/issues/105",
                "repository": {"nameWithOwner": "hhs-gov/data", "primaryLanguage": {"name": "Python"}},
                "createdAt": fresh_ts,
                "commentsCount": 0,
                "comments": [],
                "labels": [{"name": "bounty"}],
                "body": "US citizens only HHS challenge.",
                "linkedPullRequests": 0,
            },
            {
                "number": 106,
                "title": "[Algora 100 USDC] Crypto token reward",
                "url": "https://github.com/algora-io/demo/issues/106",
                "repository": {"nameWithOwner": "algora-io/demo", "primaryLanguage": {"name": "TypeScript"}},
                "createdAt": fresh_ts,
                "commentsCount": 0,
                "comments": [],
                "labels": [{"name": "algora"}, {"name": "bounty"}],
                "body": "Paid in USDC via Algora.",
                "linkedPullRequests": 0,
            },
        ]

        with IsolatedStudioEnv() as sandbox:
            proc = sandbox.run_cli(
                ["--scan-bounties", "--json"],
                env_overrides={"FAKE_GH_JSON": json.dumps(fake_issues)},
            )
            payload = parse_json_stdout(proc, "[F9/Contract §4] main.py --scan-bounties --json")
            items = (
                payload
                if isinstance(payload, list)
                else payload.get("opportunities")
                or payload.get("bounties")
                or payload.get("issues")
                or payload.get("items")
                or payload.get("candidates")
                or payload.get("results")
                or []
            )
            serialized = json.dumps(items, ensure_ascii=False)
            self.assertEqual(
                len(items),
                1,
                f"[F9] Expected strictly 1 qualifying <12h PayPal issue, got {len(items)}: {serialized[:500]}",
            )
            returned_nums = {int(it["number"]) for it in items if isinstance(it, dict) and "number" in it}
            self.assertEqual(
                returned_nums,
                {101},
                f"[F9] Expected strictly issue #101 to qualify, got numbers={returned_nums}: {serialized[:500]}",
            )

    def test_t1_09_package_all_cli_builds_verified_zips_in_temp_dist(self) -> None:
        """[F6, F15, Contract §2 & §4] main.py --package-all --dist-dir <tmp> packages verified ZIPs cleanly."""
        before = snapshot_repo_dirs()
        with IsolatedStudioEnv() as sandbox:
            proc = sandbox.run_cli(["--package-all", "--dist-dir", str(sandbox.dist_dir)])
            self.assertEqual(
                proc.returncode,
                0,
                f"[F15/Contract §4] --package-all failed (rc={proc.returncode}): "
                f"stdout={proc.stdout[:300]} stderr={proc.stderr[:300]}",
            )
            for slug in DOWNLOADABLE_SLUGS:
                zip_path = sandbox.dist_dir / f"{slug}-release.zip"
                info = inspect_release_zip(zip_path, req_tag="[F6/F15]")
                self.assertEqual(info["manifest"]["slug"], slug)
        assert_repo_dirs_unchanged(before, context="[F15] --package-all --dist-dir")

    def test_t1_10_build_storefront_cli_builds_in_temp_output_dir(self) -> None:
        """[F16, Contract §3 & §4] main.py --build-storefront --output-dir <tmp> builds storefront without mutating repo docs/."""
        before = snapshot_repo_dirs()
        with IsolatedStudioEnv() as sandbox:
            proc = sandbox.run_cli(["--build-storefront", "--output-dir", str(sandbox.docs_dir)])
            self.assertEqual(
                proc.returncode,
                0,
                f"[F16/Contract §4] --build-storefront failed (rc={proc.returncode}): "
                f"stdout={proc.stdout[:300]} stderr={proc.stderr[:300]}",
            )
            self.assertTrue(
                (sandbox.docs_dir / "index.html").exists(),
                "[F16] --build-storefront did not create index.html in --output-dir",
            )
            self.assertTrue(
                (sandbox.docs_dir / "tools").is_dir(),
                "[F16/F17] --build-storefront did not create tools/ directory in --output-dir",
            )
        assert_repo_dirs_unchanged(before, context="[F16] --build-storefront --output-dir")


if __name__ == "__main__":
    unittest.main()
