"""Tier 2 E2E (Boundary/Edge/Security/Drift): CI Workflow, Distribution Kits, Credentials & .env.example (F10, F20)."""

from __future__ import annotations

import re
import subprocess
import unittest
from pathlib import Path

from tests.e2e._helpers import (
    REPO_ROOT,
    IsolatedStudioEnv,
    assert_file_exists,
    contains_forbidden_holder_name,
    parse_json_stdout,
)

NEGATION_PREFIX_RE = re.compile(
    r"(?:\b(?:never|not|no|zero|don't|do\s+not|forbid\w*|prohibit\w*|avoid|without)\b|"
    r"(?:không|khong|cấm|cam|tránh|tranh|tuyệt\s+đối\s+không))\s+(?:\S+\s+){0,4}$",
    re.IGNORECASE,
)

CREDENTIAL_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("Google/Gemini API Key", re.compile(r"\bAIza[0-9A-Za-z\-_]{35}\b")),
    ("OpenAI API Key", re.compile(r"\bsk-(?:proj-)?[0-9A-Za-z]{20,}\b")),
    ("GitHub PAT", re.compile(r"\bgh[pousr]_[0-9A-Za-z]{30,}\b")),
    ("Telegram Bot Token", re.compile(r"\b\d{8,10}:[A-Za-z0-9_-]{30,}\b")),
)


class TestTier2CiHygieneDocs(unittest.TestCase):
    """Tier 2 negative, security, and drift hygiene tests for F10 & F20."""

    def test_t2_ci_01_docs_and_kits_zero_spam_fake_revenue_or_unverified_account_name(self) -> None:
        """[Guardrail #1 & Ethical] distribution/*.md and README.md contain zero TODO/TBD, spam blasts, fake revenue, or guessed holder names."""
        dist_dir = assert_file_exists(REPO_ROOT / "distribution", "[F20]")
        md_files = sorted(dist_dir.glob("*.md")) + [assert_file_exists(REPO_ROOT / "README.md", "[F20]")]
        self.assertGreaterEqual(len(md_files), 5, f"[F20] Expected 4 distribution kits + README.md, found {len(md_files)}")

        forbidden_claims = (
            "100% guaranteed income",
            "cam kết làm giàu",
            "verified 1,000+ buyers",
            "đã có 1000 khách mua",
            "mass cold email blast",
            "scrape emails and blast",
        )
        for p in md_files:
            txt = p.read_text(encoding="utf-8")
            lower = txt.lower()
            self.assertNotIn("TODO", txt, f"[F20] Placeholder 'TODO' found in {p.name}")
            self.assertNotIn("TBD", txt, f"[F20] Placeholder 'TBD' found in {p.name}")
            bad_hit = contains_forbidden_holder_name(txt)
            self.assertIsNone(
                bad_hit,
                f"[Guardrail #1] Unverified MB Bank holder name {bad_hit!r} found in {p.name}",
            )
            for claim in forbidden_claims:
                for m in re.finditer(re.escape(claim), lower):
                    prefix = lower[max(0, m.start() - 60) : m.start()]
                    if not NEGATION_PREFIX_RE.search(prefix):
                        raise AssertionError(
                            f"[Ethical Guardrail] Forbidden claim {claim!r} found in {p.name}"
                        )

    def test_t2_ci_02_ci_workflow_no_secret_echo_or_infinite_daemon_loop(self) -> None:
        """[F10, Guardrail] scheduled-cycle.yml never echoes secrets, never runs --daemon/infinite loop, never commits .agents/."""
        wf_text = assert_file_exists(
            REPO_ROOT / ".github" / "workflows" / "scheduled-cycle.yml", "[F10]"
        ).read_text(encoding="utf-8")
        self.assertIsNone(
            re.search(r"echo\s+.*\$\{\{\s*secrets\.", wf_text),
            "[F10] CI workflow echoes a GitHub Actions secret!",
        )
        self.assertNotIn("--daemon", wf_text, "[F10/Guardrail] CI workflow must not run infinite --daemon loop")
        self.assertIsNone(
            re.search(r"while\s+true\b|while\s+:\s*;", wf_text),
            "[F10/Guardrail] CI workflow must not contain infinite keep-alive loop",
        )
        self.assertNotIn("git add .agents", wf_text, "[F10/Guardrail #4] CI workflow must never stage .agents/")
        self.assertNotIn("git add .env", wf_text, "[F10/Guardrail #4] CI workflow must never stage .env")

    def test_t2_ci_03_zero_secret_ci_two_consecutive_cycles_succeed(self) -> None:
        """[F10, Guardrail #3] Two consecutive 0-secret main.py --once runs succeed cleanly without crashing."""
        with IsolatedStudioEnv() as sandbox:
            r1 = parse_json_stdout(sandbox.run_cli(["--once"]), "[F10] 1st 0-secret --once")
            self.assertNotEqual(r1.get("status"), "failed")
            r2 = parse_json_stdout(sandbox.run_cli(["--once"]), "[F10] 2nd consecutive 0-secret --once")
            self.assertNotEqual(r2.get("status"), "failed")

    def test_t2_ci_04_no_hardcoded_credentials_in_git_tracked_files(self) -> None:
        """[Security Hygiene] Zero real API keys, GitHub PATs, or Telegram tokens across all git-tracked files."""
        proc = subprocess.run(
            ["git", "ls-files"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=True,
        )
        hits: list[str] = []
        for rel in proc.stdout.splitlines():
            rel = rel.strip()
            if not rel or rel.endswith((".png", ".xlsx", ".zip", ".ico", ".jpg")):
                continue
            p = REPO_ROOT / rel
            if not p.is_file():
                continue
            # Exclude our own pattern definitions inside tests/e2e/
            if rel.startswith("tests/e2e/"):
                continue
            txt = p.read_text(encoding="utf-8", errors="ignore")
            for label, pat in CREDENTIAL_PATTERNS:
                if pat.search(txt):
                    hits.append(f"{rel}: {label}")
        self.assertEqual(hits, [], f"[Security Hygiene] Potential hardcoded credentials in tracked files: {hits}")

    def test_t2_ci_05_env_example_empty_secrets_and_required_vars(self) -> None:
        """[F1, F8, Guardrail #1] .env.example leaves all secrets & VIETQR_ACCOUNT_NAME empty and declares all v2 contract vars."""
        env_path = assert_file_exists(REPO_ROOT / ".env.example", "[F1/F8]")
        kv: dict[str, str] = {}
        for line in env_path.read_text(encoding="utf-8").splitlines():
            s = line.strip()
            if not s or s.startswith("#") or "=" not in s:
                continue
            k, v = s.split("=", 1)
            kv[k.strip()] = v.strip().strip('"').strip("'")

        required_keys = (
            "AIS_REVENUE_GOAL_USD",
            "AIS_GOAL_DEADLINE",
            "AIS_VND_PER_USD",
            "VIETQR_BANK_ID",
            "VIETQR_ACCOUNT_NO",
            "VIETQR_ACCOUNT_NAME",
            "OWNER_EMAIL",
        )
        for req in required_keys:
            self.assertIn(req, kv, f"[F1/Guardrail #1] .env.example missing required variable {req!r}")

        secret_or_blank_keys = (
            "GEMINI_API_KEY",
            "OPENAI_API_KEY",
            "TELEGRAM_BOT_TOKEN",
            "TELEGRAM_CHAT_ID",
            "KOFI_VERIFICATION_TOKEN",
            "PAYHIP_WEBHOOK_SECRET",
            "SEPAY_API_KEY",
            "SEPAY_WEBHOOK_SECRET",
            "SEPAY_WEBHOOK_TOKEN",
            "AIS_DASHBOARD_TOKEN",
            "VIETQR_ACCOUNT_NAME",
        )
        for sk in secret_or_blank_keys:
            if sk in kv:
                self.assertEqual(
                    kv[sk],
                    "",
                    f"[Guardrail #1/Security] .env.example key {sk!r} MUST be blank, got {kv[sk]!r}",
                )

    def test_t2_ci_06_deploy_workflow_zero_drift_and_systemd_sanity(self) -> None:
        """[F10] Normalized diff between .github/workflows/scheduled-cycle.yml and deploy/github-actions-cycle.yml is empty; systemd clean."""
        wf = assert_file_exists(
            REPO_ROOT / ".github" / "workflows" / "scheduled-cycle.yml", "[F10]"
        ).read_text(encoding="utf-8")
        dep = assert_file_exists(
            REPO_ROOT / "deploy" / "github-actions-cycle.yml", "[F10]"
        ).read_text(encoding="utf-8")

        norm_wf = "\n".join(line.rstrip() for line in wf.strip().splitlines())
        norm_dep = "\n".join(line.rstrip() for line in dep.strip().splitlines())
        self.assertEqual(norm_wf, norm_dep, "[F10] Drift detected between .github/workflows and deploy/ workflow")

        unit = REPO_ROOT / "deploy" / "agent-income-studio.service"
        if unit.exists():
            unit_txt = unit.read_text(encoding="utf-8")
            for label, pat in CREDENTIAL_PATTERNS:
                self.assertIsNone(pat.search(unit_txt), f"[F10] Hardcoded {label} in {unit.name}")


if __name__ == "__main__":
    unittest.main()
