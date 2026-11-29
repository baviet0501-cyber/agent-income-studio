"""Tier 2 E2E (Boundary/Edge/Negative): Core CLI, Goal Gate, Pivots, LLM Errors, Audit & Bounties (F1–F5, F9)."""

from __future__ import annotations

import json
import logging
import shutil
import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.e2e._helpers import (
    IsolatedStudioEnv,
    LoopbackHTTPStub,
    env_override_context,
    extract_status_metrics,
    import_contract_symbol,
    parse_json_stdout,
)


class TestTier2CliCore(unittest.TestCase):
    """Tier 2 boundary, edge, and negative tests for F1–F5 & F9."""

    def test_t2_01_unverified_100_usd_never_triggers_goal_reached(self) -> None:
        """[F1] Recording 3,000,000 VND (~$116) WITHOUT --verified leaves verified_usd==0 and goal_reached==False."""
        with IsolatedStudioEnv() as sandbox:
            p = sandbox.run_cli(
                [
                    "--record-sale-vnd",
                    "3000000",
                    "--product",
                    "combo-tong-ket-2026",
                    "--buyer",
                    "unverified@example.com",
                    "--ref",
                    "UNVER-001",
                ]
            )
            parse_json_stdout(p, "[F1] unverified --record-sale-vnd")

            st = extract_status_metrics(
                parse_json_stdout(sandbox.run_cli(["--status", "--json"]), "[F1] status after unverified sale")
            )
            self.assertEqual(
                st["verified_usd"],
                0.0,
                f"[F1] Unverified sale MUST NOT increment verified_usd: {st}",
            )
            self.assertIs(
                st["goal_reached"],
                False,
                f"[F1] Unverified >$100 revenue MUST NOT trigger goal_reached: {st}",
            )

            once_data = parse_json_stdout(sandbox.run_cli(["--once"]), "[F1] --once after unverified sale")
            self.assertNotIn(
                str(once_data.get("status", "")).lower(),
                ("goal_reached", "completed_goal", "skipped_goal"),
                f"[F1] --once stopped early on unverified revenue: {once_data}",
            )

    def test_t2_02_past_deadline_stops_sprint_cleanly(self) -> None:
        """[F1] Expired AIS_GOAL_DEADLINE=2020-01-01 reports 0 days remaining and stops sprint cleanly."""
        with IsolatedStudioEnv() as sandbox:
            env_ov = {"AIS_GOAL_DEADLINE": "2020-01-01"}
            st_data = parse_json_stdout(
                sandbox.run_cli(["--status", "--json"], env_overrides=env_ov),
                "[F1] --status --json with past deadline",
            )
            metrics = extract_status_metrics(st_data)
            self.assertEqual(metrics["deadline"], "2020-01-01")
            self.assertIsNotNone(metrics["days_remaining"], f"[F1] Missing days_remaining in {st_data}")
            self.assertLessEqual(
                metrics["days_remaining"],
                0,
                f"[F1] Past deadline should have <=0 days_remaining, got {metrics['days_remaining']}",
            )

            once_proc = sandbox.run_cli(["--once"], env_overrides=env_ov)
            once_data = parse_json_stdout(once_proc, "[F1] --once with past deadline")
            status_val = str(once_data.get("status", "")).lower()
            self.assertTrue(
                any(k in status_val for k in ("deadline", "expired", "stopped", "ended")),
                f"[F1] Expected --once to respect expired deadline cleanly, got status={status_val!r}",
            )

    def test_t2_03_exact_100_usd_boundary_99_99_vs_100_00(self) -> None:
        """[F1] Exact verified goal threshold: $99.99 -> goal_reached=False; +$0.01 -> $100.00 -> goal_reached=True."""
        with IsolatedStudioEnv() as sandbox:
            # Use FX=1000 VND/USD so 99,990 VND == exact $99.99 and 10 VND == exact $0.01
            env_ov = {"AIS_VND_PER_USD": "1000"}
            parse_json_stdout(
                sandbox.run_cli(
                    [
                        "--record-sale-vnd",
                        "99990",
                        "--product",
                        "combo-tong-ket-2026",
                        "--buyer",
                        "edge@example.com",
                        "--ref",
                        "EDGE-9999",
                        "--verified",
                    ],
                    env_overrides=env_ov,
                ),
                "[F1] record $99.99 verified",
            )
            st1 = extract_status_metrics(
                parse_json_stdout(
                    sandbox.run_cli(["--status", "--json"], env_overrides=env_ov),
                    "[F1] status at $99.99",
                )
            )
            self.assertAlmostEqual(st1["verified_usd"] or 0.0, 99.99, places=2)
            self.assertIs(st1["goal_reached"], False, f"[F1] $99.99 must NOT reach $100 goal: {st1}")

            parse_json_stdout(
                sandbox.run_cli(
                    [
                        "--record-sale-vnd",
                        "10",
                        "--product",
                        "combo-tong-ket-2026",
                        "--buyer",
                        "edge@example.com",
                        "--ref",
                        "EDGE-0001",
                        "--verified",
                    ],
                    env_overrides=env_ov,
                ),
                "[F1] record +$0.01 verified",
            )
            st2 = extract_status_metrics(
                parse_json_stdout(
                    sandbox.run_cli(["--status", "--json"], env_overrides=env_ov),
                    "[F1] status at $100.00",
                )
            )
            self.assertAlmostEqual(st2["verified_usd"] or 0.0, 100.00, places=2)
            self.assertIs(st2["goal_reached"], True, f"[F1] $100.00 verified MUST reach goal: {st2}")

            once_data = parse_json_stdout(
                sandbox.run_cli(["--once"], env_overrides=env_ov),
                "[F1] --once after verified $100 reached",
            )
            self.assertTrue(
                any(k in str(once_data.get("status", "")).lower() for k in ("goal", "reached", "complete", "skip")),
                f"[F1] --once without --force should stop once verified $100 goal is reached: {once_data}",
            )

    def test_t2_04_duplicate_ref_idempotency_and_non_positive_vnd_rejected(self) -> None:
        """[F1] Duplicate --ref is deduplicated; 0 and negative --record-sale-vnd amounts are rejected."""
        with IsolatedStudioEnv() as sandbox:
            args = [
                "--record-sale-vnd",
                "258500",
                "--product",
                "combo-tong-ket-2026",
                "--buyer",
                "dup@example.com",
                "--ref",
                "DUP-REF-001",
                "--verified",
            ]
            parse_json_stdout(sandbox.run_cli(args), "[F1] 1st DUP-REF-001")
            sandbox.run_cli(args)  # 2nd identical ref

            st1 = extract_status_metrics(
                parse_json_stdout(sandbox.run_cli(["--status", "--json"]), "[F1] status after dup ref")
            )
            self.assertAlmostEqual(
                st1["verified_usd"] or 0.0,
                10.0,
                places=2,
                msg=f"[F1] Duplicate --ref double-counted revenue: {st1}",
            )

            for bad_amt in ("0", "-99000"):
                proc = sandbox.run_cli(
                    [
                        "--record-sale-vnd",
                        bad_amt,
                        "--product",
                        "billcraft-pro",
                        "--buyer",
                        "neg@example.com",
                        "--ref",
                        f"BAD-{bad_amt}",
                        "--verified",
                    ]
                )
                st_after = extract_status_metrics(
                    parse_json_stdout(sandbox.run_cli(["--status", "--json"]), "[F1] status after bad amt")
                )
                self.assertAlmostEqual(
                    st_after["verified_usd"] or 0.0,
                    10.0,
                    places=2,
                    msg=f"[F1] Non-positive amount {bad_amt} mutated verified_usd: {st_after}",
                )
                self.assertNotEqual(
                    proc.returncode,
                    0,
                    f"[F1] Expected non-zero exit for non-positive --record-sale-vnd {bad_amt}",
                )

    def test_t2_05_llm_client_http_500_and_malformed_json_logs_error_no_silent_pass(self) -> None:
        """[F3] LLMClient emits WARNING/ERROR logs on HTTP 500 & malformed JSON (never silent pass) and falls back safely."""
        Settings = import_contract_symbol("orchestrator.config", "Settings", "[F3]")
        LLMClient = import_contract_symbol("orchestrator.llm", "LLMClient", "[F3]")

        records: list[logging.LogRecord] = []

        class _MemHandler(logging.Handler):
            def emit(self, record: logging.LogRecord) -> None:
                records.append(record)

        root_logger = logging.getLogger()
        handler = _MemHandler(level=logging.WARNING)
        root_logger.addHandler(handler)
        try:
            with IsolatedStudioEnv() as sandbox:
                with LoopbackHTTPStub(
                    [
                        (500, b'{"error": "upstream boom"}', "application/json"),
                        (200, b"{not-valid-json", "application/json"),
                    ]
                ) as stub:
                    env = sandbox.clean_env(
                        {
                            "AIS_LLM_PROVIDER": "openai",
                            "OPENAI_API_KEY": "test-key",
                            "OPENAI_BASE_URL": f"{stub.base_url}/v1",
                        }
                    )
                    with env_override_context(env):
                        settings = Settings.load(sandbox.root)
                        client = LLMClient(settings)
                        r1 = client.generate("sys", "user1", "SAFE_FB_1")
                        r2 = client.generate("sys", "user2", "SAFE_FB_2")

            self.assertEqual(r1.text, "SAFE_FB_1")
            self.assertTrue(r1.used_fallback)
            self.assertEqual(r2.text, "SAFE_FB_2")
            self.assertTrue(r2.used_fallback)
            self.assertGreaterEqual(
                len(records),
                2,
                f"[F3] LLMClient silently swallowed HTTP 500 / malformed JSON errors (expected >=2 WARNING/ERROR logs, got {len(records)})",
            )
        finally:
            root_logger.removeHandler(handler)

    def test_t2_06_quality_audit_rejects_stub_broken_html_and_hype_claims(self) -> None:
        """[F5] QualityAuditAgent rejects (a) <50-line TODO stub, (b) missing guide/broken HTML, (c) scam/hype claims."""
        QualityAuditAgent = import_contract_symbol("orchestrator.agents", "QualityAuditAgent", "[F5]")
        ProductArtifact = import_contract_symbol("orchestrator.models", "ProductArtifact", "[F5]")
        ListingPackage = import_contract_symbol("orchestrator.models", "ListingPackage", "[F5]")
        Settings = import_contract_symbol("orchestrator.config", "Settings", "[F5]")
        LLMClient = import_contract_symbol("orchestrator.llm", "LLMClient", "[F5]")

        def _make_listing(slug: str, desc: str) -> object:
            return ListingPackage(
                slug=slug,
                title_en="Test Tool",
                title_vi="Công cụ test",
                tagline_en="Offline utility",
                tagline_vi="Công cụ offline",
                description_en=desc,
                description_vi=desc,
                price_usd=3.83,
                price_vnd=99000,
                faq_markdown="Q: Offline? A: Yes.",
                listing_file="listing.md",
            )

        with IsolatedStudioEnv() as sandbox:
            env = sandbox.clean_env()
            with env_override_context(env):
                settings = Settings.load(sandbox.root)
                llm = LLMClient(settings)
                auditor = None
                for args in ((), (llm,), (settings, llm)):
                    try:
                        auditor = QualityAuditAgent(*args)
                        break
                    except TypeError:
                        continue
                self.assertIsNotNone(auditor, "[F5] Could not instantiate QualityAuditAgent")

            def _run_audit(artifact, listing):
                for meth in ("audit", "run"):
                    if hasattr(auditor, meth):
                        return getattr(auditor, meth)(artifact, listing)
                raise AssertionError("[F5] QualityAuditAgent has neither .audit() nor .run()")

            with tempfile.TemporaryDirectory(prefix="ais_audit_neg_") as tmp:
                base = Path(tmp)

                # Case A: <50-line stub HTML containing TODO and no real JS
                dir_a = base / "stub_a"
                dir_a.mkdir()
                (dir_a / "index.html").write_text("<html><body><h1>TODO stub</h1></body></html>", encoding="utf-8")
                (dir_a / "USER_GUIDE.md").write_text("Short guide", encoding="utf-8")
                art_a = ProductArtifact(slug="stub-a", bundle_dir=str(dir_a), zip_path="", files_created=["index.html", "USER_GUIDE.md"], summary="stub")
                rep_a = _run_audit(art_a, _make_listing("stub-a", "Simple offline tool"))
                self.assertIs(rep_a.passed, False, f"[F5] QualityAuditAgent wrongly passed a 1-line TODO stub: {rep_a}")

                # Case B: Missing USER_GUIDE.md and malformed JS/HTML
                dir_b = base / "broken_b"
                dir_b.mkdir()
                (dir_b / "index.html").write_text("<html><head><script>function broken( {</script></head><body><div", encoding="utf-8")
                art_b = ProductArtifact(slug="broken-b", bundle_dir=str(dir_b), zip_path="", files_created=["index.html"], summary="broken")
                rep_b = _run_audit(art_b, _make_listing("broken-b", "Offline tool"))
                self.assertIs(rep_b.passed, False, f"[F5] QualityAuditAgent wrongly passed malformed HTML/JS without guide: {rep_b}")

                # Case C: Hype / scam claims
                dir_c = base / "hype_c"
                dir_c.mkdir()
                (dir_c / "index.html").write_text(
                    "<!DOCTYPE html><html><head><meta charset='utf-8'><meta name='viewport' content='width=device-width'></head>"
                    "<body><h1>Cam kết làm giàu 100% — Guaranteed $10,000 overnight!</h1>"
                    + "<p>Filler content line</p>\n" * 60
                    + "<script>console.log('ok');</script></body></html>",
                    encoding="utf-8",
                )
                (dir_c / "USER_GUIDE.md").write_text("# Guide\nGuaranteed $10,000 overnight passive income!", encoding="utf-8")
                art_c = ProductArtifact(slug="hype-c", bundle_dir=str(dir_c), zip_path="", files_created=["index.html", "USER_GUIDE.md"], summary="hype")
                rep_c = _run_audit(art_c, _make_listing("hype-c", "Guaranteed $10,000 overnight! Cam kết làm giàu 100%!"))
                self.assertIs(rep_c.passed, False, f"[F5] QualityAuditAgent wrongly passed hype/scam claims: {rep_c}")

    def test_t2_07_scan_bounties_graceful_degradation_when_gh_fails_or_missing(self) -> None:
        """[F9] --scan-bounties --json degrades gracefully (valid JSON, zero tracebacks) when gh fails or is absent."""
        with IsolatedStudioEnv() as sandbox:
            # (a) fake gh exits 1
            p_fail = sandbox.run_cli(
                ["--scan-bounties", "--json"],
                env_overrides={"FAKE_GH_EXIT_CODE": "1", "FAKE_GH_STDERR": "network unreachable"},
            )
            data_fail = parse_json_stdout(p_fail, "[F9] --scan-bounties when gh exits 1")
            self.assertNotIn("Traceback", p_fail.stderr)
            self.assertIsInstance(data_fail, (dict, list))

            # (b) gh completely absent from PATH (and /opt/antigravity/bin & /usr/bin/gh unreachable!)
            no_gh_env = sandbox.clean_env(exclude_bins=("gh",))
            self.assertIsNone(
                shutil.which("gh", path=no_gh_env["PATH"]),
                "[F9/Isolation] Real system gh leaked into exclude_bins=('gh',) PATH!",
            )
            p_missing = sandbox.run_cli(
                ["--scan-bounties", "--json"],
                exclude_bins=("gh",),
            )
            data_missing = parse_json_stdout(p_missing, "[F9] --scan-bounties when gh missing")
            self.assertNotIn("Traceback", p_missing.stderr)
            self.assertIsInstance(data_missing, (dict, list))

    def test_t2_08_scan_bounties_exact_12h_3comments_pr_and_platform_boundaries(self) -> None:
        """[F9] Exact boundaries: 11h55m vs 12h05m, 2 vs 3 comments, 0 vs 1 PR, Rust/Go exclusion, and HHS/Algora/Opire/USDC/ETH/SOL exclusions."""
        now = datetime.now(timezone.utc)
        ok_ts = (now - timedelta(hours=11, minutes=55)).strftime("%Y-%m-%dT%H:%M:%SZ")
        over_ts = (now - timedelta(hours=12, minutes=5)).strftime("%Y-%m-%dT%H:%M:%SZ")

        def _issue(num, title, ts, comments, prs, lang="Python", body="BountyHub PayPal payout", repo="org/repo"):
            return {
                "number": num,
                "title": title,
                "url": f"https://github.com/{repo}/issues/{num}",
                "repository": {"nameWithOwner": repo, "primaryLanguage": {"name": lang}},
                "createdAt": ts,
                "commentsCount": comments,
                "comments": [{"body": "c"} for _ in range(comments)],
                "labels": [{"name": "bounty"}, {"name": "bountyhub"}],
                "body": body,
                "linkedPullRequests": prs,
                "pullRequests": [{"number": 900 + i} for i in range(prs)],
            }

        boundary_issues = [
            _issue(201, "[BountyHub $50 PayPal] 11h55m 2 comments 0 PR", ok_ts, 2, 0),
            _issue(202, "[BountyHub $50 PayPal] 12h05m expired", over_ts, 0, 0),
            _issue(203, "[BountyHub $50 PayPal] exact 3 comments excluded", ok_ts, 3, 0),
            _issue(204, "[BountyHub $50 PayPal] exact 1 PR excluded", ok_ts, 0, 1),
            _issue(205, "[Opire $100] Opire tiny platform excluded", ok_ts, 0, 0, body="Opire reward"),
            _issue(206, "[Bounty 0.1 ETH] Crypto ETH excluded", ok_ts, 0, 0, body="Paid in ETH / SOL token"),
            _issue(207, "[HHS] US-only government challenge", ok_ts, 0, 0, body="HHS US-only"),
            _issue(208, "[BountyHub $60 PayPal] Rust repo excluded", ok_ts, 0, 0, lang="Rust", repo="org/rust-tool"),
            _issue(209, "[BountyHub $60 PayPal] Go repo excluded", ok_ts, 0, 0, lang="Go", repo="org/go-tool"),
        ]

        with IsolatedStudioEnv() as sandbox:
            proc = sandbox.run_cli(
                ["--scan-bounties", "--json"],
                env_overrides={"FAKE_GH_JSON": json.dumps(boundary_issues)},
            )
            payload = parse_json_stdout(proc, "[F9] boundary --scan-bounties --json")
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
            ser = json.dumps(items)
            self.assertEqual(len(items), 1, f"[F9] Expected only issue #201 to survive strict boundaries, got: {ser[:500]}")
            returned_nums = {int(it["number"]) for it in items if isinstance(it, dict) and "number" in it}
            self.assertEqual(
                returned_nums,
                {201},
                f"[F9] Expected strictly issue #201 to survive strict boundaries, got numbers={returned_nums}: {ser[:500]}",
            )

    def test_t2_09_48h_pivot_engine_triggers_after_48h_zero_sales_holds_under_48h(self) -> None:
        """[F2] Fresh <12h hypothesis holds (NOT pivot/kill); aging >48h with 0 sales triggers pivot/iterate/kill."""
        with IsolatedStudioEnv() as sandbox:
            parse_json_stdout(sandbox.run_cli(["--once", "--force"]), "[F2] seed initial hypothesis")
            self.assertTrue(sandbox.db_path.exists(), "[F2] DB missing")

            # Step 1: Evaluate BEFORE backdating -> fresh (<12h) hypotheses MUST hold, NOT pivot/kill!
            fresh_piv = parse_json_stdout(
                sandbox.run_cli(["--evaluate-pivots", "--json"]),
                "[F2] --evaluate-pivots on fresh <12h hypothesis",
            )
            fresh_decisions = (
                fresh_piv
                if isinstance(fresh_piv, list)
                else fresh_piv.get("decisions") or fresh_piv.get("pivots") or fresh_piv.get("results") or []
            )
            fresh_actions = [
                str(d.get("action") or d.get("decision") or "").lower()
                for d in fresh_decisions
                if isinstance(d, dict)
            ]
            for act in fresh_actions:
                self.assertNotIn(
                    act,
                    ("pivot", "kill", "drop", "pause", "reprice", "switch"),
                    f"[F2] Fresh <12h hypothesis prematurely triggered {act!r} before 48h window: {fresh_decisions}",
                )

            # Step 2: Backdate existing hypothesis rows to >60h ago via SQLite to test real 48h trigger
            old_ts = (datetime.now(timezone.utc) - timedelta(hours=60)).isoformat(timespec="seconds")
            with sqlite3.connect(sandbox.db_path) as conn:
                tables = [
                    r[0]
                    for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
                    if "hypothes" in r[0].lower()
                ]
                self.assertTrue(tables, "[F2] No hypothesis table found in SQLite")
                for tbl in tables:
                    cols = [c[1] for c in conn.execute(f"PRAGMA table_info({tbl})").fetchall()]
                    for ts_col in ("created_at", "started_at", "updated_at"):
                        if ts_col in cols:
                            conn.execute(f"UPDATE {tbl} SET {ts_col} = ?", (old_ts,))
                conn.commit()

            # Step 3: Evaluate pivots on aged (>48h) stalled hypothesis -> must trigger pivot/iterate/kill
            pivot_data = parse_json_stdout(
                sandbox.run_cli(["--evaluate-pivots", "--json"]),
                "[F2] --evaluate-pivots on >48h stalled hypothesis",
            )
            ser = json.dumps(pivot_data, ensure_ascii=False).lower()
            self.assertTrue(
                any(k in ser for k in ("pivot", "kill", "iterate", "reprice", "switch", "drop", "pause")),
                f"[F2] Expected aged >48h zero-sale hypothesis to trigger a pivot/iterate/kill recommendation: {ser[:500]}",
            )

    def test_t2_10_daily_run_cap_blocks_extra_run_and_force_overrides(self) -> None:
        """[F1, F2] AIS_MAX_RUNS_PER_DAY=1 rate-limits 2nd --once and allows --once --force."""
        with IsolatedStudioEnv() as sandbox:
            env_ov = {"AIS_MAX_RUNS_PER_DAY": "1"}
            r1 = parse_json_stdout(sandbox.run_cli(["--once"], env_overrides=env_ov), "[F1] 1st --once")
            self.assertNotEqual(r1.get("status"), "rate_limited")

            r2 = parse_json_stdout(sandbox.run_cli(["--once"], env_overrides=env_ov), "[F1] 2nd --once (capped)")
            self.assertEqual(
                r2.get("status"),
                "rate_limited",
                f"[F1] Expected 2nd --once to be rate_limited at max_runs_per_day=1, got {r2}",
            )

            r3 = parse_json_stdout(
                sandbox.run_cli(["--once", "--force"], env_overrides=env_ov),
                "[F1] 3rd --once --force",
            )
            self.assertNotIn(
                r3.get("status"),
                ("rate_limited", "failed"),
                f"[F1] Expected --force to override daily cap cleanly, got {r3}",
            )


if __name__ == "__main__":
    unittest.main()
