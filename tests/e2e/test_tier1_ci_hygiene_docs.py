"""Tier 1 E2E (Happy-Path): CI Workflow, Repo Hygiene, Distribution Kits & README (F10, F20, F21-local, Guardrail #4)."""

from __future__ import annotations

import subprocess
import unittest

from tests.e2e._helpers import (
    DEFAULT_ACCOUNT_NO,
    DEFAULT_SITE_BASE_URL,
    GOAL_DEADLINE,
    REPO_ROOT,
    assert_file_exists,
)


class TestTier1CiHygieneDocs(unittest.TestCase):
    """Tier 1 feature coverage for F10, F20, F21-local artifacts, and Guardrail #4."""

    def test_t1_ci_01_gitignore_ignores_agents_env_dist_data_pycache(self) -> None:
        """[F10, Guardrail #4] .gitignore explicitly ignores .agents/, .env, dist/, data/, __pycache__/."""
        gi_path = assert_file_exists(REPO_ROOT / ".gitignore", "[F10/Guardrail #4]")
        gi_text = gi_path.read_text(encoding="utf-8")
        for pattern in (".agents", ".env", "dist", "data"):
            self.assertIn(pattern, gi_text, f"[F10/Guardrail #4] .gitignore missing {pattern!r}")

        for sample_path in (
            ".agents/teamwork/sample.md",
            ".env",
            "dist/billcraft-pro-release.zip",
            "data/studio.db",
            "orchestrator/__pycache__/foo.pyc",
        ):
            proc = subprocess.run(
                ["git", "check-ignore", "-q", sample_path],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(
                proc.returncode,
                0,
                f"[F10/Guardrail #4] git check-ignore did NOT ignore {sample_path!r} (rc={proc.returncode})",
            )

    def test_t1_ci_02_ci_workflow_valid_synced_with_deploy_and_tests_builds(self) -> None:
        """[F10, Guardrail #3] .github/workflows/scheduled-cycle.yml & deploy/ copy match, run tests & builds cleanly."""
        wf_path = assert_file_exists(
            REPO_ROOT / ".github" / "workflows" / "scheduled-cycle.yml", "[F10]"
        )
        deploy_wf = assert_file_exists(
            REPO_ROOT / "deploy" / "github-actions-cycle.yml", "[F10]"
        )
        wf_text = wf_path.read_text(encoding="utf-8")
        dep_text = deploy_wf.read_text(encoding="utf-8")

        self.assertEqual(
            wf_text.strip(),
            dep_text.strip(),
            "[F10] .github/workflows/scheduled-cycle.yml and deploy/github-actions-cycle.yml are out of sync",
        )
        self.assertIn("workflow_dispatch:", wf_text, "[F10] Missing workflow_dispatch trigger")
        self.assertIn("schedule:", wf_text, "[F10] Missing schedule trigger")
        self.assertIn("3.12", wf_text, "[F10] Workflow should target Python 3.12")
        self.assertIn("unittest", wf_text, "[F10] Workflow must execute unit/validation tests")
        self.assertTrue(
            "build_storefront" in wf_text or "build_releases" in wf_text or "--package-all" in wf_text,
            "[F10] Workflow must run storefront/release build validation",
        )

    def test_t1_ci_03_test_orchestrator_anonymized_bank_fixtures(self) -> None:
        """[F10] Real MB Bank account number 0343814123 is anonymized out of tests/test_orchestrator.py."""
        test_orch = assert_file_exists(REPO_ROOT / "tests" / "test_orchestrator.py", "[F10]")
        content = test_orch.read_text(encoding="utf-8")
        self.assertNotIn(
            DEFAULT_ACCOUNT_NO,
            content,
            f"[F10] Real bank account {DEFAULT_ACCOUNT_NO} still hardcoded in tests/test_orchestrator.py",
        )

    def test_t1_ci_04_distribution_kits_and_pivot_playbook_complete(self) -> None:
        """[F20] All 4 distribution kits exist, are substantive (>=500B), link live storefront & current pricing."""
        required_kits = (
            "VN_LAUNCH_KIT.md",
            "VLANCE_PROPOSAL_KIT.md",
            "GLOBAL_LAUNCH_KIT.md",
            "KPI_AND_PIVOT_PLAYBOOK.md",
        )
        combined = []
        for fname in required_kits:
            p = assert_file_exists(REPO_ROOT / "distribution" / fname, "[F20]")
            txt = p.read_text(encoding="utf-8")
            self.assertGreaterEqual(len(txt.encode("utf-8")), 500, f"[F20] {fname} is too short (<500 bytes)")
            combined.append(txt)

        all_text = "\n".join(combined)
        self.assertIn(
            DEFAULT_SITE_BASE_URL.rstrip("/"),
            all_text,
            "[F20] Distribution kits must link live GitHub Pages storefront",
        )
        for price_hint in ("99", "249", "590", "890"):
            self.assertIn(price_hint, all_text, f"[F20] Distribution kits missing current pricing tier {price_hint}k")

        pivot_text = (REPO_ROOT / "distribution" / "KPI_AND_PIVOT_PLAYBOOK.md").read_text(encoding="utf-8").lower()
        self.assertTrue(
            "48" in pivot_text and ("pivot" in pivot_text or "chuyển hướng" in pivot_text),
            "[F20] KPI_AND_PIVOT_PLAYBOOK.md missing 48h pivot decision triggers",
        )

    def test_t1_ci_05_readme_bilingual_with_live_links_and_v2_cli(self) -> None:
        """[F20] README.md is bilingual VI/EN, links live Pages, states $100 / 2026-12-05 sprint, and v2 CLI flags."""
        readme = assert_file_exists(REPO_ROOT / "README.md", "[F20]").read_text(encoding="utf-8")
        lower = readme.lower()
        self.assertIn(DEFAULT_SITE_BASE_URL.rstrip("/"), readme, "[F20] README missing live GitHub Pages URL")
        self.assertIn("100", readme, "[F20] README missing $100 sprint target")
        self.assertIn(GOAL_DEADLINE, readme, f"[F20] README missing sprint deadline {GOAL_DEADLINE}")
        for flag in ("--once", "--status", "--package-all", "--build-storefront"):
            self.assertIn(flag, readme, f"[F20] README missing v2 CLI command {flag}")
        self.assertTrue(
            any(k in lower for k in ("tiếng việt", "hướng dẫn", "sản phẩm", "doanh thu"))
            and any(k in lower for k in ("quick start", "quickstart", "overview", "features", "offline")),
            "[F20] README.md must include bilingual VI + EN content",
        )

    def test_t1_ci_06_no_paid_zips_secrets_or_agents_tracked_in_git(self) -> None:
        """[Guardrail Public Repo] Zero tracked .agents/**, .env, dist/**, paid *.zip bundles, or data/*.db."""
        proc = subprocess.run(
            ["git", "ls-files"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=True,
        )
        tracked = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
        bad = [
            f
            for f in tracked
            if f.startswith(".agents/")
            or f == ".env"
            or f.startswith("dist/")
            or f.endswith("-release.zip")
            or (f.startswith("data/") and f.endswith(".db"))
        ]
        self.assertEqual(
            bad,
            [],
            f"[Guardrail Public Repo] Forbidden files tracked in public git repo: {bad}",
        )


if __name__ == "__main__":
    unittest.main()
