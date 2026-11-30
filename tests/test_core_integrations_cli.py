"""Unit tests for F7 (Gmail/Drive integrations & MB Bank parser), F9 (strict BountyHub scanner), and main.py CLI."""

from __future__ import annotations

import base64
import io
import json
import os
import subprocess
import tempfile
import time
import unicodedata
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

import main as cli_main
from orchestrator.bounties import BountyScanner, evaluate_bounty_candidate, pr_references_issue
from orchestrator.integrations import (
    GmailOperations,
    GoogleDriveSync,
    extract_gmail_message_text,
    parse_mb_bank_credit_text,
)
from orchestrator.storage import StudioStorage


def _b64url(text: str) -> str:
    return base64.urlsafe_b64encode(text.encode("utf-8")).decode("ascii").rstrip("=")


class IntegrationsAndCliTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmp.name)
        self.storage = StudioStorage(self.tmp_path / "data" / "studio.db")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    # --- F7: Hardened MB Bank Credit Parser ---

    def test_mb_bank_parser_accepts_canonical_and_legacy_incoming_credits(self) -> None:
        cases = [
            (
                "TK 0000123456 | GD: +99,000 VND | SD: 500,000 VND | Noi dung: AIS BILLCRAFT",
                "billcraft-pro",
                99000,
                3.83,
            ),
            (
                "TK 0000123456 | GD: +99.000đ | Noi dung: AIS SCOPESHIELD",
                "freelance-scope-shield-kit",
                99000,
                3.83,
            ),
            (
                "TK 0000123456 | GD: +99000 VNĐ | Noi dung: AIS SHOPMARGIN",
                "smallshop-profit-margin-calc",
                99000,
                3.83,
            ),
            (
                "TK 0000123456 | GD: +249,000 VND | Noi dung: THANH TOAN AIS COMBO2026 buyer@example.com",
                "combo-tong-ket-2026",
                249000,
                9.63,
            ),
            (
                "TK 0000123456 | GD: +295,000 VND | Noi dung: AIS SETUP590",
                "setup-may-do-24h",
                295000,
                11.41,
            ),
            (
                "TK 0000123456 | GD: +445,000 VND | Noi dung: AIS SETUP890",
                "setup-automation-24h",
                445000,
                17.21,
            ),
            (
                "MB Bank: Tai khoan 0000123456 ghi co 99,000 VND. Noi dung: MUA SCOPESHIE",
                "freelance-scope-shield-kit",
                99000,
                3.83,
            ),
            (
                "TK 0000123456 | GD: +59,000 VND | Noi dung: MUA SMALLSHOP",
                "smallshop-profit-margin-calc",
                59000,
                2.28,
            ),
        ]
        for idx, (text, expected_slug, expected_vnd, expected_usd) in enumerate(cases):
            alert = parse_mb_bank_credit_text(f"m-{idx}", text)
            self.assertIsNotNone(alert, msg=f"Failed to parse valid credit: {text}")
            self.assertEqual(alert.product_slug, expected_slug)
            self.assertEqual(alert.amount_vnd, expected_vnd)
            self.assertAlmostEqual(alert.amount_usd, expected_usd, places=2)

        # Verify buyer email extraction on combo case
        combo_alert = parse_mb_bank_credit_text("m-buyer", cases[3][0])
        self.assertEqual(combo_alert.buyer_email, "buyer@example.com")

    def test_mb_bank_parser_rejects_debits_unsigned_and_false_positives(self) -> None:
        rejected = [
            "TK 0000123456 | GD: -99,000 VND | Noi dung: AIS BILLCRAFT",
            "TK 0000123456 | GD: -249,000 VND | SD: 1,000,000 VND | Noi dung: AIS COMBO2026",
            "MBBank: Giao dich chuyen di +99,000 VND. Noi dung: AIS BILLCRAFT",
            "MBBank: Tai khoan bi tru 99,000 VND. Noi dung: AIS BILLCRAFT",
            "MBBank: Ghi no 249,000 VND. Noi dung: AIS COMBO2026",
            "MBBank: Outgoing debit 99,000 VND. Memo: AIS BILLCRAFT",
            "MBBank: GD: 79,000 VND. Noi dung: AIS BILLCRAFT",  # Bare unsigned rejected
            "MBBank: So tien: 249,000 VND. Noi dung: AIS COMBO2026",  # Bare unsigned rejected
            "MBBank: GD: +79.5 VND. Noi dung: AIS BILLCRAFT",  # Malformed decimal rejected
            "MBBank: GD: +99,000 VND. Noi dung: HOROSCOPE READING",  # Word boundary protection
            "MBBank: GD: +500,000 VND. Noi dung: CHUYEN TIEN AN TRUA",
        ]
        for sample in rejected:
            self.assertIsNone(
                parse_mb_bank_credit_text("m-rej", sample),
                msg=f"Should have rejected: {sample}",
            )

    # --- F7: GmailOperations MIME Decoding, Dedup & Draft-Only Safety ---

    def test_extract_gmail_message_text_decodes_base64url_mime_parts(self) -> None:
        body_text = "TK 0000123456 | GD: +249,000 VND | Noi dung: AIS COMBO2026 khach@example.com"
        gmail_v1_msg = {
            "id": "msg-v1-001",
            "threadId": "th-001",
            "snippet": "short snippet",
            "payload": {
                "mimeType": "multipart/alternative",
                "headers": [
                    {"name": "From", "value": "MBBank <noreply@mbbank.com.vn>"},
                    {"name": "Subject", "value": "Thong bao bien dong so du"},
                ],
                "parts": [
                    {
                        "mimeType": "text/plain",
                        "body": {"data": _b64url(body_text)},
                    },
                    {
                        "mimeType": "text/html",
                        "body": {"data": _b64url("<p>HTML fallback</p>")},
                    },
                ],
            },
        }
        parsed = extract_gmail_message_text(gmail_v1_msg)
        self.assertEqual(parsed["id"], "msg-v1-001")
        self.assertEqual(parsed["subject"], "Thong bao bien dong so du")
        self.assertIn("AIS COMBO2026", parsed["full_text"])
        self.assertIn("+249,000 VND", parsed["body"])

    def test_gmail_sync_orders_fallback_hydration_dedup_and_never_autosends(self) -> None:
        ops = GmailOperations(gmail_bin="/fake/gmail")
        hydrated_msg = {
            "id": "msg-sync-1",
            "threadId": "th-1",
            "payload": {
                "mimeType": "text/plain",
                "headers": [
                    {"name": "From", "value": "noreply@mbbank.com.vn"},
                    {"name": "Subject", "value": "MBBank Bien dong so du"},
                ],
                "body": {
                    "data": _b64url(
                        "MBBank TK 0000123456 GD: +249,000 VND Noi dung: AIS COMBO2026"
                    )
                },
            },
        }
        calls: list[list[str]] = []

        def fake_run(cmd, **_kwargs):
            calls.append(cmd)
            if cmd[1:3] == ["readonly", "read"]:
                # Force fallback path to verify `search` + `get` hydration
                return subprocess.CompletedProcess(cmd, 1, "", "read unsupported")
            if cmd[1:3] == ["readonly", "search"]:
                return subprocess.CompletedProcess(
                    cmd, 0, json.dumps([{"id": "msg-sync-1", "threadId": "th-1"}]), ""
                )
            if cmd[1:3] == ["readonly", "get"]:
                return subprocess.CompletedProcess(cmd, 0, json.dumps(hydrated_msg), "")
            if cmd[1:3] == ["mutate", "create-draft"]:
                return subprocess.CompletedProcess(cmd, 0, "draft-id-1", "")
            raise AssertionError(f"Unexpected gmail command: {cmd}")

        # 1. Dry-run MUST NOT mutate DB or call gmail mutate
        with mock.patch("subprocess.run", side_effect=fake_run):
            dry = ops.sync_orders(
                self.storage,
                dry_run=True,
                send=False,
                owner_email="owner@example.com",
            )
        self.assertTrue(dry["ok"])
        self.assertEqual(len(dry["recorded"]), 1)
        self.assertTrue(dry["recorded"][0]["would_record"])
        self.assertFalse(self.storage.has_revenue_tx("gmail:msg-sync-1"))
        self.assertFalse(any("mutate" in c for c in calls))

        # 2. Normal sync (send=False) records verified sale and creates DRAFT only (NEVER sends!)
        calls.clear()
        with mock.patch("subprocess.run", side_effect=fake_run):
            res = ops.sync_orders(
                self.storage,
                dry_run=False,
                send=False,
                owner_email="owner@example.com",
            )
        self.assertEqual(len(res["recorded"]), 1)
        self.assertEqual(res["recorded"][0]["product_slug"], "combo-tong-ket-2026")
        self.assertEqual(res["deliveries"][0]["action"], "draft_created")
        self.assertTrue(self.storage.has_revenue_tx("gmail:msg-sync-1"))
        self.assertTrue(any(c[1:3] == ["mutate", "create-draft"] for c in calls))
        self.assertFalse(any(c[1:3] == ["mutate", "send"] for c in calls))

        # 3. Re-running sync skips duplicate cleanly
        calls.clear()
        with mock.patch("subprocess.run", side_effect=fake_run):
            res2 = ops.sync_orders(
                self.storage,
                dry_run=False,
                send=False,
                owner_email="owner@example.com",
            )
        self.assertEqual(len(res2["recorded"]), 0)
        self.assertEqual(res2["duplicates_skipped"], 1)
        self.assertFalse(any("mutate" in c for c in calls))

        # 4. Even with send=True, if NO buyer email exists (only bank noreply), MUST draft to owner — NEVER send to bank!
        bank_only_msg = {
            **hydrated_msg,
            "id": "msg-sync-bankonly",
        }

        def fake_run_bankonly(cmd, **_kwargs):
            calls.append(cmd)
            if cmd[1:3] == ["readonly", "read"]:
                return subprocess.CompletedProcess(cmd, 0, json.dumps([bank_only_msg]), "")
            if cmd[1:3] == ["mutate", "create-draft"]:
                return subprocess.CompletedProcess(cmd, 0, "draft-id-2", "")
            raise AssertionError(f"Must not call send without buyer email! cmd={cmd}")

        calls.clear()
        with mock.patch("subprocess.run", side_effect=fake_run_bankonly):
            res_bank = ops.sync_orders(
                self.storage,
                dry_run=False,
                send=True,
                owner_email="owner@example.com",
            )
        self.assertEqual(res_bank["deliveries"][0]["action"], "draft_created")
        self.assertEqual(res_bank["deliveries"][0]["to"], "owner@example.com")

    # --- F7: GoogleDriveSync Update-in-Place & Dry-Run ---

    def test_google_drive_sync_updates_existing_uploads_new_and_respects_dry_run(self) -> None:
        dist_dir = self.tmp_path / "dist"
        dist_dir.mkdir(parents=True, exist_ok=True)
        (dist_dir / "billcraft-pro-release.zip").write_bytes(b"zip-1")
        (dist_dir / "combo-tong-ket-2026-release.zip").write_bytes(b"zip-2")
        (dist_dir / "So_S1a_S2a_HKD.xlsx").write_bytes(b"xlsx-1")

        drive = GoogleDriveSync(gdrive_bin="/fake/gdrive")
        calls: list[list[str]] = []

        def fake_drive(cmd, **_kwargs):
            calls.append(cmd)
            if cmd[1:3] == ["readonly", "ls"]:
                return subprocess.CompletedProcess(
                    cmd,
                    0,
                    json.dumps([{"id": "fid-existing", "name": "billcraft-pro-release.zip"}]),
                    "",
                )
            if cmd[1:3] in (["mutate", "update"], ["mutate", "upload"]):
                return subprocess.CompletedProcess(cmd, 0, "ok", "")
            raise AssertionError(f"Unexpected gdrive cmd: {cmd}")

        # Dry run performs zero mutate commands
        with mock.patch("subprocess.run", side_effect=fake_drive):
            dry = drive.sync_artifacts(dist_dir, "folder-123", dry_run=True)
        self.assertTrue(dry["ok"])
        action_by_file = {a["file"]: a["action"] for a in dry["actions"]}
        self.assertEqual(action_by_file["billcraft-pro-release.zip"], "would_update")
        self.assertEqual(action_by_file["combo-tong-ket-2026-release.zip"], "would_upload")
        self.assertEqual(action_by_file["So_S1a_S2a_HKD.xlsx"], "would_upload")
        self.assertFalse(any("mutate" in c for c in calls))

        # Live sync updates existing by file ID and uploads new files
        calls.clear()
        with mock.patch("subprocess.run", side_effect=fake_drive):
            live = drive.sync_artifacts(dist_dir, "folder-123", dry_run=False)
        self.assertTrue(live["ok"])
        self.assertTrue(any(c[1:4] == ["mutate", "update", "fid-existing"] for c in calls))
        self.assertEqual(sum(1 for c in calls if c[1:3] == ["mutate", "upload"]), 2)

    # --- F9: Strict PayPal BountyHub Scanner ---

    def test_bounty_filter_strictly_enforces_f9_rules_and_exclusions(self) -> None:
        now = datetime(2026, 11, 29, 18, 0, tzinfo=timezone.utc)
        fresh_ts = (now - timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M:%SZ")
        old_ts = (now - timedelta(hours=13)).strftime("%Y-%m-%dT%H:%M:%SZ")

        base_issue = {
            "repository": {"nameWithOwner": "indie/fastapi-helper"},
            "number": 42,
            "title": "Fix async CSV streaming edge case",
            "url": "https://github.com/indie/fastapi-helper/issues/42",
            "body": "Reproducible bug in Python 3.12",
            "commentsCount": 1,
            "createdAt": fresh_ts,
            "labels": [{"name": "bug"}],
            "state": "open",
            "isLocked": False,
        }
        bot_comment = "A bounty of $35.00 has been created on BountyHub (https://www.bountyhub.dev/bounty/view/99)"

        # Valid candidate passes!
        ok, reasons, rec = evaluate_bounty_candidate(
            base_issue, repo_language="Python", open_pr_count=0, bounty_comment=bot_comment, now=now
        )
        self.assertTrue(ok, msg=f"Unexpected rejection: {reasons}")
        self.assertEqual(rec["reward_usd"], 35.0)

        # Exclusions: HHS / US-only
        hhs_issue = {**base_issue, "repository": {"nameWithOwner": "HHS/simpler-grants-gov"}}
        ok_hhs, r_hhs, _ = evaluate_bounty_candidate(
            hhs_issue, repo_language="Python", open_pr_count=0, bounty_comment=bot_comment, now=now
        )
        self.assertFalse(ok_hhs)
        self.assertIn("excluded_hhs_us_only", r_hhs)

        # Exclusions: Algora & Opire
        algora_issue = {**base_issue, "body": "Paid via algora.io bounty"}
        ok_alg, r_alg, _ = evaluate_bounty_candidate(
            algora_issue, repo_language="TypeScript", open_pr_count=0, bounty_comment=bot_comment, now=now
        )
        self.assertFalse(ok_alg)
        self.assertIn("excluded_algora_or_opire", r_alg)

        opire_issue = {**base_issue, "body": "Reward on opire.dev"}
        ok_opi, r_opi, _ = evaluate_bounty_candidate(
            opire_issue, repo_language="JavaScript", open_pr_count=0, bounty_comment=bot_comment, now=now
        )
        self.assertFalse(ok_opi)
        self.assertIn("excluded_algora_or_opire", r_opi)

        # Exclusions: Crypto / RTC / USDC / RustChain
        crypto_issue = {**base_issue, "body": "Earn 50 USDC or 100 RTC token bounty"}
        ok_cry, r_cry, _ = evaluate_bounty_candidate(
            crypto_issue, repo_language="Python", open_pr_count=0, bounty_comment=bot_comment, now=now
        )
        self.assertFalse(ok_cry)
        self.assertIn("excluded_crypto_or_non_paypal", r_cry)

        # Strict <12h age, <3 comments, 0 PRs, Python/JS/TS only
        ok_old, r_old, _ = evaluate_bounty_candidate(
            {**base_issue, "createdAt": old_ts}, repo_language="Python", open_pr_count=0, bounty_comment=bot_comment, now=now
        )
        self.assertFalse(ok_old)
        self.assertIn("older_than_12h", r_old)

        ok_cmt, r_cmt, _ = evaluate_bounty_candidate(
            {**base_issue, "commentsCount": 3}, repo_language="Python", open_pr_count=0, bounty_comment=bot_comment, now=now
        )
        self.assertFalse(ok_cmt)
        self.assertIn("too_many_comments", r_cmt)

        ok_pr, r_pr, _ = evaluate_bounty_candidate(
            base_issue, repo_language="Python", open_pr_count=1, bounty_comment=bot_comment, now=now
        )
        self.assertFalse(ok_pr)
        self.assertIn("has_open_prs", r_pr)

        ok_go, r_go, _ = evaluate_bounty_candidate(
            base_issue, repo_language="Go", open_pr_count=0, bounty_comment=bot_comment, now=now
        )
        self.assertFalse(ok_go)
        self.assertIn("unsupported_language", r_go)

        # Issue-reference PR matcher precision (#5 matches, #50 does not)
        self.assertTrue(pr_references_issue({"title": "Fix bug (#5)", "body": ""}, 5))
        self.assertTrue(pr_references_issue({"title": "PR", "body": "Closes #5"}, 5))
        self.assertFalse(pr_references_issue({"title": "Fix bug (#50)", "body": ""}, 5))

    def test_bounty_scanner_degrades_gracefully_when_offline_or_gh_missing(self) -> None:
        with mock.patch("shutil.which", return_value=None):
            scanner = BountyScanner(gh_bin="")
            report = scanner.scan()
        self.assertTrue(report["ok"])
        self.assertFalse(report["available"])
        self.assertTrue(report["degraded"])
        self.assertEqual(report["opportunities"], [])

        scanner_err = BountyScanner(gh_bin="/fake/gh")
        with mock.patch(
            "subprocess.run",
            return_value=subprocess.CompletedProcess(["gh"], 1, "", "network unreachable"),
        ):
            report2 = scanner_err.scan()
        self.assertTrue(report2["ok"])
        self.assertTrue(report2["degraded"])
        self.assertEqual(report2["opportunities"], [])

    # --- Full main.py CLI Contract ---

    def test_main_cli_commands_isolated_in_temp_dir(self) -> None:
        env = {
            **os.environ,
            "AIS_DATA_DIR": str(self.tmp_path / "cli_data"),
            "AIS_OUTPUT_DIR": str(self.tmp_path / "cli_dist"),
            "AIS_DB_PATH": str(self.tmp_path / "cli_data" / "studio.db"),
            "AIS_LLM_PROVIDER": "offline",
            "AIS_LIVE_SIGNALS": "0",
        }
        with mock.patch.dict(os.environ, env, clear=True):
            # 1. --status --json
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli_main.main(["--status", "--json"])
            self.assertEqual(rc, 0)
            status_data = json.loads(buf.getvalue())
            self.assertEqual(status_data["goal_deadline"], "2026-12-05")
            self.assertEqual(status_data["revenue"]["goal_usd"], 100.0)
            self.assertEqual(len(status_data["active_hypotheses"]), 4)

            # 2. --record-sale-vnd with --buyer --ref --verified
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli_main.main(
                    [
                        "--record-sale-vnd",
                        "249000",
                        "--product",
                        "combo-tong-ket-2026",
                        "--buyer",
                        "Zalo 0900111222",
                        "--ref",
                        "MB-TEST-001",
                        "--verified",
                    ]
                )
            self.assertEqual(rc, 0)
            sale_data = json.loads(buf.getvalue())
            self.assertTrue(sale_data["ok"])
            self.assertTrue(sale_data["verified"])
            self.assertAlmostEqual(sale_data["amount_usd"], 9.63, places=2)
            self.assertAlmostEqual(sale_data["revenue"]["verified_usd"], 9.63, places=2)

            # 3. --evaluate-pivots --json
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli_main.main(["--evaluate-pivots", "--json"])
            self.assertEqual(rc, 0)
            pivots = json.loads(buf.getvalue())
            self.assertEqual(pivots["evaluated_count"], 4)

            # 4. --scan-bounties --json (mocked missing gh -> graceful exit 0)
            buf = io.StringIO()
            with mock.patch("shutil.which", return_value=None), redirect_stdout(buf):
                rc = cli_main.main(["--scan-bounties", "--json"])
            self.assertEqual(rc, 0)
            bounty_data = json.loads(buf.getvalue())
            self.assertTrue(bounty_data["ok"])
            self.assertTrue(bounty_data["degraded"])

            # 5. --sync-orders --dry-run (mocked missing gmail -> graceful exit 0)
            buf = io.StringIO()
            with mock.patch("shutil.which", return_value=None), redirect_stdout(buf):
                rc = cli_main.main(["--sync-orders", "--dry-run"])
            self.assertEqual(rc, 0)
            self.assertTrue(json.loads(buf.getvalue())["dry_run"])

            # 6. --package-all --dist-dir <tmp>
            pkg_dist = self.tmp_path / "pkg_dist"
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli_main.main(["--package-all", "--dist-dir", str(pkg_dist)])
            self.assertEqual(rc, 0)
            pkg_data = json.loads(buf.getvalue())
            self.assertTrue(pkg_data["ok"])
            self.assertGreaterEqual(len(pkg_data["releases"]), 1)

            # 7. --build-storefront --output-dir <tmp>
            sf_out = self.tmp_path / "sf_docs"
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli_main.main(["--build-storefront", "--output-dir", str(sf_out)])
            self.assertEqual(rc, 0)
            self.assertTrue(json.loads(buf.getvalue())["ok"])

    def test_mb_bank_parser_hardening_against_spoofs_and_owner_email_exclusion(self) -> None:
        # Item 13: All MEMO_SPLIT_RE truncation, balance-line, memo-amount, and debit spoofs MUST return None
        spoof_vectors = [
            "MBBank TK 0000123456 | SD: 1,000,000 VND - Chuyen di +99,000 VND | Noi dung: AIS BILLCRAFT",
            "MBBank TK 0000123456 | GD: 1,000 VND | Noi dung: AIS COMBO2026 +249,000 VND",
            "MBBank TK 0000123456 | GD: 99,000 VND | Noi dung: +99,000 VND AIS BILLCRAFT",
            "TK 0000123456 - GD: -99,000 VND - Noi dung: +99,000 VND AIS BILLCRAFT",
            "MBBank Thong bao: Refund: -99,000 VND | Ghi co: +99,000 VND AIS BILLCRAFT",
            "TK 0000123456 SD: +1,500,000 VND - GD: -50,000 VND - AIS SHOPMARGIN",
            "Refund: -99,000 VND. So du: +1,500,000 VND. AIS BILLCRAFT",
            "Outbound: -99,000 VND. So du: +1,500,000 VND. AIS BILLCRAFT",
            "TK 0000123456 GD: 50,000 VND. Noi dung: AIS BILLCRAFT +99,000 VND",
            "TK 0000123456. Noi dung: AIS BILLCRAFT +99,000 VND. GD: -50,000 VND",
            "MB Bank thong bao: So du 500,000 VND. Noi dung: ghi co 249,000 VND AIS COMBO2026",
            "TK 0000123456 SD: +1,500,000 VND. Noi dung: AIS BILLCRAFT",
            "Chuyen tien di +249,000 VND Noi dung: AIS COMBO2026",
        ]
        for vec in spoof_vectors:
            self.assertIsNone(
                parse_mb_bank_credit_text("m-spoof", vec),
                msg=f"Spoof should have been rejected: {vec}",
            )

        # Item 12 + 13: Canonical memo overrides legacy 'scope' wording in transaction header
        scope_hdr = "Transaction scope notification. TK 0000123456 GD: +99,000 VND. Noi dung: AIS SHOPMARGIN"
        parsed = parse_mb_bank_credit_text("m-scope-hdr", scope_hdr)
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed.product_slug, "smallshop-profit-margin-calc")
        self.assertEqual(parsed.amount_vnd, 99000)

        # Item 13: owner_email in alert body/memo MUST NOT leak into buyer_email or trigger mutate send
        owner_body = "MBBank gui toi owner@studio.test | TK 0000123456 | GD: +99,000 VND AIS BILLCRAFT"
        alert_no_owner = parse_mb_bank_credit_text("m-own-1", owner_body, owner_email="owner@studio.test")
        self.assertIsNotNone(alert_no_owner)
        self.assertEqual(alert_no_owner.buyer_email, "")

        ops = GmailOperations(gmail_bin="/fake/gmail")
        msg_with_owner = {
            "id": "m-own-send-1",
            "payload": {
                "mimeType": "text/plain",
                "headers": [{"name": "From", "value": "noreply@mbbank.com.vn"}],
                "body": {"data": _b64url(owner_body)},
            },
        }
        calls: list[list[str]] = []

        def fake_gmail(cmd, **_kwargs):
            calls.append(cmd)
            if cmd[1:3] == ["readonly", "read"]:
                return subprocess.CompletedProcess(cmd, 0, json.dumps([msg_with_owner]), "")
            if cmd[1:3] == ["mutate", "create-draft"]:
                return subprocess.CompletedProcess(cmd, 0, "draft-owner-1", "")
            raise AssertionError(f"Must NOT auto-send to owner_email! cmd={cmd}")

        with mock.patch("subprocess.run", side_effect=fake_gmail):
            res = ops.sync_orders(
                self.storage,
                dry_run=False,
                send=True,
                owner_email="owner@studio.test",
            )
        self.assertEqual(len(res["deliveries"]), 1)
        self.assertEqual(res["deliveries"][0]["action"], "draft_created")
        self.assertEqual(res["deliveries"][0]["to"], "owner@studio.test")
        draft_cmd = [c for c in calls if c[1:3] == ["mutate", "create-draft"]][0]
        self.assertIn("[Chờ điền email khách]", " ".join(draft_cmd))
        self.assertFalse(any(c[1:3] == ["mutate", "send"] for c in calls))

    def test_gmail_snippet_only_hydration_and_explicit_empty_binary_overrides(self) -> None:
        # Item 14: Snippet-only search stub MUST trigger fetch_message (`gmail readonly get`)
        ops = GmailOperations(gmail_bin="/fake/gmail")
        full_msg = {
            "id": "snip-stub-005",
            "threadId": "th-5",
            "snippet": "TK 0000123456 GD: +99,000 VND...",
            "payload": {
                "mimeType": "text/plain",
                "headers": [{"name": "From", "value": "noreply@mbbank.com.vn"}],
                "body": {
                    "data": _b64url("TK 0000123456 GD: +99,000 VND. Noi dung: AIS BILLCRAFT buyer@example.com")
                },
            },
        }
        calls: list[list[str]] = []

        def fake_run(cmd, **_kwargs):
            calls.append(cmd)
            if cmd[1:3] == ["readonly", "read"]:
                return subprocess.CompletedProcess(cmd, 1, "", "fallback to search")
            if cmd[1:3] == ["readonly", "search"]:
                return subprocess.CompletedProcess(
                    cmd,
                    0,
                    json.dumps([{"id": "snip-stub-005", "threadId": "th-5", "snippet": "TK 0000123456 GD: +99,000 VND..."}]),
                    "",
                )
            if cmd[1:3] == ["readonly", "get"]:
                return subprocess.CompletedProcess(cmd, 0, json.dumps(full_msg), "")
            if cmd[1:3] == ["mutate", "create-draft"]:
                return subprocess.CompletedProcess(cmd, 0, "draft-snip-1", "")
            raise AssertionError(f"Unexpected cmd: {cmd}")

        with mock.patch("subprocess.run", side_effect=fake_run):
            res = ops.sync_orders(self.storage, dry_run=False, send=False, owner_email="owner@studio.test")
        self.assertEqual(res["matched"], 1)
        self.assertEqual(len(res["recorded"]), 1)
        self.assertTrue(any(c[1:4] == ["readonly", "get", "snip-stub-005"] for c in calls))

        # Item 14: Explicit "" binary override MUST disable CLI even when shutil.which finds a live binary
        with mock.patch("shutil.which", return_value="/usr/local/bin/mocked-live"):
            drive_disabled = GoogleDriveSync(gdrive_bin="")
            gmail_disabled = GmailOperations(gmail_bin="")
            bounty_disabled = BountyScanner(gh_bin="")
            self.assertFalse(drive_disabled.available)
            self.assertEqual(drive_disabled.gdrive_bin, "")
            self.assertFalse(gmail_disabled.available)
            self.assertEqual(gmail_disabled.gmail_bin, "")
            self.assertFalse(bounty_disabled.available)
            self.assertEqual(bounty_disabled.gh_bin, "")

    def test_bounty_us_citizenship_variants_and_bountyhub_bot_source_tagging(self) -> None:
        now = datetime(2026, 11, 29, 18, 0, tzinfo=timezone.utc)
        fresh_ts = (now - timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
        bot_comment = "A $50.00 reward has been created on BountyHub (https://www.bountyhub.dev/bounty/view/12)"
        base_issue = {
            "repository": {"nameWithOwner": "indie/py-utils"},
            "number": 77,
            "title": "Fix CLI parser edge case",
            "url": "https://github.com/indie/py-utils/issues/77",
            "body": "Clean Python fix.",
            "commentsCount": 1,
            "createdAt": fresh_ts,
            "labels": [{"name": "bounty"}],
            "state": "open",
            "isLocked": False,
        }

        # Item 16: Broadened US_ONLY_RE catches all US-citizenship / residency phrasings
        us_phrasings = [
            "Contributors must be a US citizen to receive payment.",
            "Applicants must be a U.S. citizen.",
            "Requires U.S. citizenship.",
            "Requires US citizenship for payout.",
            "Requires a US citizen to claim.",
            "Open to U.S. residents for tax compliance.",
            "Must be a US resident.",
        ]
        for body in us_phrasings:
            ok, reasons, _ = evaluate_bounty_candidate(
                {**base_issue, "body": body},
                repo_language="Python",
                open_pr_count=0,
                bounty_comment=bot_comment,
                now=now,
            )
            self.assertFalse(ok, msg=f"Should have rejected US restriction: {body}")
            self.assertIn("excluded_hhs_us_only", reasons)

        # Item 16: BountyScanner.scan() tags source='bountyhub' on a shallow copy so bountyhub-bot
        # comments without repeating literal 'bountyhub' are still accepted as eligible candidates
        scanner = BountyScanner(gh_bin="/fake/gh")
        issue_from_search = {**base_issue}

        def fake_gh(cmd, **_kwargs):
            if cmd[1:3] == ["search", "issues"]:
                return subprocess.CompletedProcess(cmd, 0, json.dumps([issue_from_search]), "")
            if cmd[1:3] == ["api", "repos/indie/py-utils"]:
                return subprocess.CompletedProcess(
                    cmd, 0, json.dumps({"language": "Python", "archived": False}), ""
                )
            if cmd[1:3] == ["search", "prs"]:
                return subprocess.CompletedProcess(cmd, 0, json.dumps([]), "")
            if cmd[1:3] == ["api", "repos/indie/py-utils/issues/77/comments"]:
                return subprocess.CompletedProcess(
                    cmd,
                    0,
                    json.dumps(
                        [
                            {
                                "user": {"login": "bountyhub-bot"},
                                "body": "A $50.00 reward has been posted for this issue!",
                            }
                        ]
                    ),
                    "",
                )
            raise AssertionError(f"Unexpected gh cmd: {cmd}")

        with mock.patch("subprocess.run", side_effect=fake_gh):
            report = scanner.scan(now=now)
        self.assertTrue(report["ok"])
        self.assertEqual(report["eligible_count"], 1)
        self.assertEqual(report["opportunities"][0]["reward_usd"], 50.0)
        # Ensure original issue dict was not mutated
        self.assertNotIn("source", issue_from_search)

    def test_r3_mb_bank_extended_labels_balance_overcount_overflow_subcent_and_cli_guards(self) -> None:
        # 1. Extended Vietnamese memo labels MUST block buyer memo amount spoofing
        memo_spoofs = [
            "TK 0000123456 GD: 50,000 VND. Noi dung CK: AIS BILLCRAFT +99,000 VND",
            "TK 0000123456 GD: 50,000 VND. Nội dung CK: AIS BILLCRAFT +99,000 VND",
            "TK 0000123456 GD: 50,000 VND. Noi dung GD: AIS BILLCRAFT +99,000 VND",
            "TK 0000123456. Noi dung chuyen khoan: AIS COMBO2026 +249,000 VND",
            "MB Bank thong bao: So du 500,000 VND. Noi dung giao dich: ghi co 249,000 VND AIS COMBO2026",
            "TK 0000123456 GD: 50,000 VND. ND giao dich: AIS BILLCRAFT +99,000 VND",
            "TK 0000123456 GD: 50,000 VND. Loi nhan: AIS BILLCRAFT +99,000 VND",
            "TK 0000123456 GD: 50,000 VND. Description: AIS BILLCRAFT +99,000 VND",
        ]
        for vec in memo_spoofs:
            self.assertIsNone(
                parse_mb_bank_credit_text("m-memo-spoof", vec),
                msg=f"Extended memo spoof should be rejected: {vec}",
            )

        # 2. Genuine credit preceded by extended balance label extracts exact 99,000 (NEVER 1,500,000!)
        genuine_bal = (
            "TK 0000123456 | So du hien tai: +1,500,000 VND | GD: +99,000 VND | Noi dung: AIS BILLCRAFT"
        )
        parsed = parse_mb_bank_credit_text("m-bal-ok", genuine_bal)
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed.amount_vnd, 99000)
        self.assertAlmostEqual(parsed.amount_usd, 3.83, places=2)
        self.assertEqual(parsed.product_slug, "billcraft-pro")

        # 3. Balance-only alerts across all extended balance qualifiers MUST return None
        balance_only = [
            "TK 0000123456 | So du hien tai: +1,500,000 VND | Noi dung: AIS BILLCRAFT",
            "TK 0000123456 | So du TK: +1,500,000 VND | Noi dung: AIS BILLCRAFT",
            "TK 0000123456 | So du kha dung: +1,500,000 VND | Noi dung: AIS BILLCRAFT",
            "TK 0000123456 | So du sau GD: +1,500,000 VND | Noi dung: AIS BILLCRAFT",
            "TK 0000123456 | So du cuoi: +1,500,000 VND | Noi dung: AIS BILLCRAFT",
            "TK 0000123456 | SD hien tai: +1,500,000 VND | Noi dung: AIS BILLCRAFT",
            "TK 0000123456 | Balance: +1,500,000 VND | Memo: AIS BILLCRAFT",
        ]
        for vec in balance_only:
            self.assertIsNone(
                parse_mb_bank_credit_text("m-bal-only", vec),
                msg=f"Balance-only alert should be rejected: {vec}",
            )

        # 4. >14-digit / 350-digit amount returns None cleanly (NO OverflowError!) & sub-cent +100 VND returns None
        huge_credit = f"TK 0000123456 GD: +{'9' * 350} VND. Noi dung: AIS BILLCRAFT"
        self.assertIsNone(parse_mb_bank_credit_text("m-huge", huge_credit))
        sub_cent = "TK 0000123456 GD: +100 VND. Noi dung: AIS BILLCRAFT"
        self.assertIsNone(parse_mb_bank_credit_text("m-subcent", sub_cent))

        # 5. CLI guards: overflow --record-sale-vnd, subnormal AIS_VND_PER_USD, and non-finite --max-age-hours
        env = {
            **os.environ,
            "AIS_DATA_DIR": str(self.tmp_path / "r3_cli_data"),
            "AIS_OUTPUT_DIR": str(self.tmp_path / "r3_cli_dist"),
            "AIS_DB_PATH": str(self.tmp_path / "r3_cli_data" / "studio.db"),
            "AIS_LLM_PROVIDER": "offline",
            "AIS_LIVE_SIGNALS": "0",
        }
        with mock.patch.dict(os.environ, env, clear=True):
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli_main.main(["--record-sale-vnd", "9999999999999999999999999"])
            self.assertEqual(rc, 1)
            err_payload = json.loads(buf.getvalue())
            self.assertFalse(err_payload["ok"])

            for bad_age in ("nan", "inf", "-5"):
                buf_age = io.StringIO()
                with redirect_stdout(buf_age):
                    rc_age = cli_main.main(["--scan-bounties", "--json", "--max-age-hours", bad_age])
                self.assertEqual(rc_age, 1)
                self.assertFalse(json.loads(buf_age.getvalue())["ok"])

        with mock.patch.dict(os.environ, {**env, "AIS_VND_PER_USD": "1e-320"}, clear=True):
            buf_fx = io.StringIO()
            with redirect_stdout(buf_fx):
                rc_fx = cli_main.main(["--record-sale-vnd", "99000", "--ref", "MB-SUBNORMAL-FX"])
            self.assertEqual(rc_fx, 0)
            fx_data = json.loads(buf_fx.getvalue())
            self.assertTrue(fx_data["ok"])
            self.assertAlmostEqual(fx_data["amount_usd"], 3.83, places=2)

    def test_r3_bounty_us_only_plain_english_malformed_number_and_age_validation(self) -> None:
        now = datetime(2026, 11, 29, 18, 0, tzinfo=timezone.utc)
        fresh_ts = (now - timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
        bot_comment = "A $50.00 reward has been created on BountyHub (https://www.bountyhub.dev/bounty/view/88)"
        base_issue = {
            "repository": {"nameWithOwner": "indie/ts-cli"},
            "number": 88,
            "title": "Fix JSON parser",
            "url": "https://github.com/indie/ts-cli/issues/88",
            "body": "Clean TypeScript issue.",
            "commentsCount": 1,
            "createdAt": fresh_ts,
            "labels": [{"name": "bounty"}],
            "state": "open",
            "isLocked": False,
        }

        # 1. Broadened US_ONLY_RE rejects all 5 plain-English US-only phrasings
        us_only_bodies = [
            "BountyHub $50. Open to United States residents only.",
            "BountyHub $50. Open to U.S.-based contributors only.",
            "BountyHub $50. Payout available USA only.",
            "BountyHub $50. Eligible for United States only.",
            "BountyHub $50. Contributors must reside in the United States.",
        ]
        for body in us_only_bodies:
            ok, reasons, _ = evaluate_bounty_candidate(
                {**base_issue, "body": body},
                repo_language="TypeScript",
                open_pr_count=0,
                bounty_comment=bot_comment,
                now=now,
            )
            self.assertFalse(ok, msg=f"Should have rejected US-only phrasing: {body}")
            self.assertIn("excluded_hhs_us_only", reasons)

        # Benign technical words (us-east-1, focus-based, status) must NOT false-positive
        ok_benign, reasons_benign, _ = evaluate_bounty_candidate(
            {**base_issue, "body": "Deploy worker in us-east-1 with focus-based status check."},
            repo_language="TypeScript",
            open_pr_count=0,
            bounty_comment=bot_comment,
            now=now,
        )
        self.assertTrue(ok_benign, msg=f"False-positive rejection: {reasons_benign}")

        # 2. Malformed non-integer issue number in gh JSON counted as invalid_issue cleanly (NO ValueError crash)
        malformed_issue = {**base_issue, "number": "not-int"}
        scanner = BountyScanner(gh_bin="/fake/gh")
        with mock.patch(
            "subprocess.run",
            return_value=subprocess.CompletedProcess(["gh"], 0, json.dumps([malformed_issue]), ""),
        ):
            report = scanner.scan(now=now)
        self.assertTrue(report["ok"])
        self.assertEqual(report["eligible_count"], 0)
        self.assertEqual(report["excluded_summary"].get("invalid_issue"), 1)

        # Direct evaluate_bounty_candidate with non-int number also never crashes
        _, _, rec_mal = evaluate_bounty_candidate(
            malformed_issue, repo_language="TypeScript", open_pr_count=0, bounty_comment=bot_comment, now=now
        )
        self.assertEqual(rec_mal["number"], 0)

        # 3. BountyScanner validates finite positive max_age_hours
        for bad_age in (float("nan"), float("inf"), float("-inf"), 0.0, -2.0, True):
            with self.assertRaises(ValueError):
                BountyScanner(gh_bin="", max_age_hours=bad_age)  # type: ignore[arg-type]

    def test_r4_bounty_bounded_reward_overflow_and_huge_gh_json_guards(self) -> None:
        now = datetime(2026, 11, 29, 18, 0, tzinfo=timezone.utc)
        fresh_ts = (now - timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
        huge_dollar = "$" + ("9" * 350)
        base_issue = {
            "repository": {"nameWithOwner": "indie/py-kit"},
            "number": 91,
            "title": f"Fix parser {huge_dollar}",
            "url": "https://github.com/indie/py-kit/issues/91",
            "body": "BountyHub Python issue.",
            "commentsCount": 0,
            "createdAt": fresh_ts,
            "labels": [{"name": "bounty"}],
            "state": "open",
            "isLocked": False,
        }

        # 1. Untrusted 350-digit "$999...999" must NOT produce float('inf') and must NOT crash --scan-bounties --json
        ok, reasons, rec = evaluate_bounty_candidate(
            base_issue,
            repo_language="Python",
            open_pr_count=0,
            bounty_comment=f"BountyHub reward {huge_dollar}",
            now=now,
        )
        self.assertTrue(ok, msg=f"Unexpected rejection: {reasons}")
        self.assertIsNone(rec["reward_usd"])

        # When a real bounded reward follows an absurd one, the real reward is extracted cleanly
        ok2, _, rec2 = evaluate_bounty_candidate(
            base_issue,
            repo_language="Python",
            open_pr_count=0,
            bounty_comment=f"BountyHub ignore {huge_dollar} actual reward $45.00",
            now=now,
        )
        self.assertTrue(ok2)
        self.assertEqual(rec2["reward_usd"], 45.0)

        # End-to-end CLI `main.py --scan-bounties --json` emits strict RFC 8259 JSON (exit 0)
        cli_fresh_ts = (datetime.now(timezone.utc) - timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
        cli_issue = {**base_issue, "createdAt": cli_fresh_ts}

        def fake_gh_huge_reward(cmd, **_kwargs):
            if cmd[1:3] == ["search", "issues"]:
                return subprocess.CompletedProcess(cmd, 0, json.dumps([cli_issue]), "")
            if cmd[1:3] == ["api", "repos/indie/py-kit"]:
                return subprocess.CompletedProcess(
                    cmd, 0, json.dumps({"language": "", "archived": False}), ""
                )
            if cmd[1:3] == ["api", "repos/indie/py-kit/languages"]:
                # Include 1e400 (inf) alongside finite language bytes -> must NOT raise OverflowError
                return subprocess.CompletedProcess(
                    cmd, 0, '{"Rust": 1e400, "Python": 4200}', ""
                )
            if cmd[1:3] == ["search", "prs"]:
                return subprocess.CompletedProcess(cmd, 0, "[]", "")
            if cmd[1:3] == ["api", "repos/indie/py-kit/issues/91/comments"]:
                return subprocess.CompletedProcess(
                    cmd,
                    0,
                    json.dumps([{"user": {"login": "bountyhub-bot"}, "body": f"BountyHub {huge_dollar}"}]),
                    "",
                )
            raise AssertionError(f"Unexpected gh cmd: {cmd}")

        env = {
            **os.environ,
            "AIS_DATA_DIR": str(self.tmp_path / "r4_bounty_data"),
            "AIS_OUTPUT_DIR": str(self.tmp_path / "r4_bounty_dist"),
            "AIS_DB_PATH": str(self.tmp_path / "r4_bounty_data" / "studio.db"),
            "AIS_LLM_PROVIDER": "offline",
            "AIS_LIVE_SIGNALS": "0",
        }
        buf = io.StringIO()
        with (
            mock.patch.dict(os.environ, env, clear=True),
            mock.patch("shutil.which", return_value="/fake/gh"),
            mock.patch("subprocess.run", side_effect=fake_gh_huge_reward),
            redirect_stdout(buf),
        ):
            rc = cli_main.main(["--scan-bounties", "--json"])
        self.assertEqual(rc, 0)
        cli_report = json.loads(buf.getvalue())
        self.assertTrue(cli_report["ok"])
        self.assertEqual(cli_report["eligible_count"], 1)
        self.assertIsNone(cli_report["opportunities"][0]["reward_usd"])

        # 2. Non-finite float (`1e400`) in number / commentsCount never raises OverflowError
        scanner = BountyScanner(gh_bin="/fake/gh")
        with mock.patch(
            "subprocess.run",
            return_value=subprocess.CompletedProcess(
                ["gh"],
                0,
                '[{"repository": {"nameWithOwner": "indie/py-kit"}, "number": 1e400, "commentsCount": 1e400}]',
                "",
            ),
        ):
            rep_inf = scanner.scan(now=now)
        self.assertTrue(rep_inf["ok"])
        self.assertEqual(rep_inf["excluded_summary"].get("invalid_issue"), 1)

        ok_inf_c, r_inf_c, rec_inf_c = evaluate_bounty_candidate(
            {**base_issue, "number": float("inf"), "commentsCount": {"totalCount": float("inf")}},
            repo_language="Python",
            open_pr_count=0,
            bounty_comment="BountyHub $50",
            now=now,
        )
        self.assertFalse(ok_inf_c)
        self.assertEqual(rec_inf_c["number"], 0)
        self.assertIn("too_many_comments", r_inf_c)

        # 3. >4300-digit integer JSON & 30,000-level nested JSON from gh degrade cleanly in _run_gh_json
        for bad_gh_json in ('{"x": ' + ("9" * 5000) + "}", ('{"a":' * 30000) + "1" + ("}" * 30000)):
            with mock.patch(
                "subprocess.run",
                return_value=subprocess.CompletedProcess(["gh"], 0, bad_gh_json, ""),
            ):
                rep_bad = scanner.scan(now=now)
            self.assertTrue(rep_bad["ok"])
            self.assertTrue(rep_bad["degraded"])
            self.assertIn("invalid JSON from gh", rep_bad["reason"])

    def test_r4_mb_bank_account_numbered_balance_vietnamese_memo_labels_json_guards_and_subcent_cli(self) -> None:
        # 1. Account-numbered balance segment is cleanly stripped so credit extracts 99,000 (NEVER 1,500,000!)
        acct_bal_credit = (
            "So du TK 0000123456: +1,500,000 VND | GD: +99,000 VND | Noi dung: AIS BILLCRAFT"
        )
        parsed = parse_mb_bank_credit_text("m-acct-bal", acct_bal_credit)
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed.amount_vnd, 99000)
        self.assertAlmostEqual(parsed.amount_usd, 3.83, places=2)
        self.assertEqual(parsed.product_slug, "billcraft-pro")

        acct_bal_masked = (
            "So du tai khoan ****1234: +1,500,000 VND | GD: +249,000 VND | Diễn giải: AIS COMBO2026"
        )
        parsed_masked = parse_mb_bank_credit_text("m-acct-masked", acct_bal_masked)
        self.assertIsNotNone(parsed_masked)
        self.assertEqual(parsed_masked.amount_vnd, 249000)
        self.assertEqual(parsed_masked.product_slug, "combo-tong-ket-2026")

        # 2. Account-numbered balance-only alerts MUST return None
        acct_bal_only = [
            "So du TK 0000123456: +1,500,000 VND | Noi dung: AIS BILLCRAFT",
            "So du tai khoan 0000123456: +1,500,000 VND | Noi dung: AIS COMBO2026",
            "SD TK 0000123456: +1,500,000 VND | Ghi chú: AIS SHOPMARGIN",
        ]
        for vec in acct_bal_only:
            self.assertIsNone(parse_mb_bank_credit_text("m-acct-only", vec), msg=f"Should reject: {vec}")

        # 3. Standard Vietnamese transfer memo labels MUST block buyer memo amount spoofing
        vn_memo_spoofs = [
            "TK 0000123456 GD: 50,000 VND. Noi dung chuyen tien: AIS BILLCRAFT +99,000 VND",
            "TK 0000123456 GD: 50,000 VND. Nội dung chuyển tiền: AIS BILLCRAFT +99,000 VND",
            "TK 0000123456 GD: 50,000 VND. Dien giai: AIS BILLCRAFT +99,000 VND",
            "TK 0000123456 GD: 50,000 VND. Diễn giải: AIS BILLCRAFT +99,000 VND",
            "TK 0000123456 GD: 50,000 VND. Ghi chu: AIS BILLCRAFT +99,000 VND",
            "TK 0000123456 GD: 50,000 VND. Ghi chú: AIS BILLCRAFT +99,000 VND",
        ]
        for vec in vn_memo_spoofs:
            self.assertIsNone(parse_mb_bank_credit_text("m-vn-spoof", vec), msg=f"Should reject spoof: {vec}")

        # 4. >4300-digit integer JSON from mocked gdrive & gmail CLIs degrades cleanly without ValueError
        huge_json = '{"x": ' + ("9" * 5000) + "}"
        drive = GoogleDriveSync(gdrive_bin="/fake/gdrive")
        with mock.patch(
            "subprocess.run",
            return_value=subprocess.CompletedProcess(["gdrive"], 0, huge_json, ""),
        ):
            ok_ls, items_ls, err_ls = drive.list_folder("folder-123")
        self.assertFalse(ok_ls)
        self.assertEqual(items_ls, [])
        self.assertIn("invalid JSON", err_ls)

        ops = GmailOperations(gmail_bin="/fake/gmail")
        with mock.patch(
            "subprocess.run",
            return_value=subprocess.CompletedProcess(["gmail"], 0, huge_json, ""),
        ):
            self.assertIsNone(ops.fetch_message("m-huge"))
            self.assertEqual(ops.search_messages("MBBank"), [])

        # 5. CLI --record-sale-vnd 100 --verified rejects sub-cent VND (rounds to $0.00 USD) cleanly with exit 1
        db_file = self.tmp_path / "r4_subcent_data" / "studio.db"
        env = {
            **os.environ,
            "AIS_DATA_DIR": str(self.tmp_path / "r4_subcent_data"),
            "AIS_OUTPUT_DIR": str(self.tmp_path / "r4_subcent_dist"),
            "AIS_DB_PATH": str(db_file),
            "AIS_LLM_PROVIDER": "offline",
            "AIS_LIVE_SIGNALS": "0",
        }
        buf = io.StringIO()
        with mock.patch.dict(os.environ, env, clear=True), redirect_stdout(buf):
            rc = cli_main.main(["--record-sale-vnd", "100", "--product", "billcraft-pro", "--verified"])
        self.assertEqual(rc, 1)
        err_obj = json.loads(buf.getvalue())
        self.assertFalse(err_obj["ok"])
        self.assertIn("error", err_obj)
        self.assertEqual(StudioStorage(db_file).get_revenue_summary(100.0)["tx_count"], 0)

    def test_r5_mb_bank_multiline_delta_compound_balance_and_redos_guards(self) -> None:
        # 1. Reviewer 2 regression vectors: multiline Subject+Body & single-line "biến động số dư" delta alerts
        delta_cases = [
            (
                "Thong bao bien dong so du\nTK 0000123456: +99,000 VND. Noi dung: AIS BILLCRAFT",
                "billcraft-pro",
                99000,
            ),
            (
                "MBBank Bien dong so du\nTK 0000123456 +249,000 VND. Noi dung: AIS COMBO2026",
                "combo-tong-ket-2026",
                249000,
            ),
            (
                "MBBank Thong bao bien dong so du TK 0000123456: +99,000 VND. Noi dung: AIS BILLCRAFT",
                "billcraft-pro",
                99000,
            ),
            (
                "Thong bao bien dong so du\r\nTK 0000123456: +99,000 VND. Noi dung: AIS BILLCRAFT",
                "billcraft-pro",
                99000,
            ),
            (
                "THÔNG BÁO BIẾN ĐỘNG SỐ DƯ TK 0000123456: +249,000 VNĐ. NỘI DUNG: AIS COMBO2026",
                "combo-tong-ket-2026",
                249000,
            ),
            (
                "Biến động số dư TK 0000123456: GD: +99,000 VND | Số dư hiện tại TK 0000123456: +1,500,000 VND | Nội dung: AIS BILLCRAFT",
                "billcraft-pro",
                99000,
            ),
            (
                "Biến động số dư TK 0000123456: +99,000 VND | Số dư hiện tại TK 0000123456: +1,500,000 VND | Nội dung: AIS BILLCRAFT",
                "billcraft-pro",
                99000,
            ),
            (
                "Số dư hiện tại TK 0000123456: +1,500,000 VND | Biến động số dư TK 0000123456: +99,000 VND | Nội dung: AIS BILLCRAFT",
                "billcraft-pro",
                99000,
            ),
        ]
        for text, expected_slug, expected_vnd in delta_cases:
            parsed = parse_mb_bank_credit_text("m-r5-delta", text)
            self.assertIsNotNone(parsed, msg=f"Legitimate delta alert failed: {text!r}")
            self.assertEqual(parsed.product_slug, expected_slug)
            self.assertEqual(parsed.amount_vnd, expected_vnd, msg=f"Wrong amount for: {text!r}")

        # 2. Challenger 2 compound balance + account headers (credit extraction & balance-only rejection)
        compound_credit_cases = [
            (
                "So du hien tai TK 0000123456: +1,500,000 VND | GD: +99,000 VND | Noi dung: AIS BILLCRAFT",
                "billcraft-pro",
                99000,
            ),
            (
                "Số dư khả dụng TK 0000123456: +1,500,000 VNĐ | GD: +99,000 VNĐ | Nội dung: AIS BILLCRAFT",
                "billcraft-pro",
                99000,
            ),
            (
                "So du TK 0000123456: +1,500,000 VND | GD: +99,000 VND | Noi dung: AIS BILLCRAFT",
                "billcraft-pro",
                99000,
            ),
            (
                "Current balance of account 0000123456: +1,500,000 VND | GD: +99,000 VND | Memo: AIS BILLCRAFT",
                "billcraft-pro",
                99000,
            ),
            (
                "So du TK 0000123456 hien tai: +1,500,000 VND | GD: +99,000 VND | Noi dung: AIS BILLCRAFT",
                "billcraft-pro",
                99000,
            ),
            (
                "Số dư khả dụng TK 0000123456 sau GD: +1,500,000 VNĐ | GD: +99,000 VNĐ | Nội dung: AIS BILLCRAFT",
                "billcraft-pro",
                99000,
            ),
            (
                "So du sau giao dich STK ****1234: +1,500,000 VND | GD: +99,000 VND | Noi dung: AIS BILLCRAFT",
                "billcraft-pro",
                99000,
            ),
            (
                "Số dư hiện tại (TK 0000123456): +1,500,000 VNĐ | GD: +249,000 VNĐ | Nội dung: AIS COMBO2026",
                "combo-tong-ket-2026",
                249000,
            ),
        ]
        for text, expected_slug, expected_vnd in compound_credit_cases:
            parsed = parse_mb_bank_credit_text("m-r5-compound", text)
            self.assertIsNotNone(parsed, msg=f"Compound balance credit failed: {text!r}")
            self.assertEqual(parsed.product_slug, expected_slug)
            self.assertEqual(parsed.amount_vnd, expected_vnd, msg=f"Overcount/mismatch for: {text!r}")

        compound_balance_only = [
            "So du kha dung TK 0000123456: +1,500,000 VND | Noi dung: AIS BILLCRAFT",
            "So du sau GD TK 0000123456: +1,500,000 VND | Noi dung: AIS BILLCRAFT",
            "So du cuoi cua TK 0000123456: +1,500,000 VND | Noi dung: AIS BILLCRAFT",
            "So du TK 0000123456 sau GD: +1,500,000 VND | Noi dung: AIS BILLCRAFT",
            "Số dư khả dụng TKTT 0000123456: +1,500,000 VNĐ | Nội dung: AIS BILLCRAFT",
            "So\u00a0du\u00a0hien\u00a0tai\u00a0TK\u00a00000123456:\u00a0+1,500,000\u00a0VND | Noi dung: AIS BILLCRAFT",
            unicodedata.normalize(
                "NFD",
                "Số dư khả dụng TK 0000123456: +1,500,000 VNĐ | Nội dung: AIS BILLCRAFT",
            ),
        ]
        for vec in compound_balance_only:
            self.assertIsNone(
                parse_mb_bank_credit_text("m-r5-bal-only", vec),
                msg=f"Balance-only alert should be rejected: {vec!r}",
            )

        # 3. End-to-end extract_gmail_message_text + parse_mb_bank_credit_text (multiline Subject+Body & HTML MIME)
        plain_gmail_msg = {
            "id": "m-r5-e2e-plain",
            "payload": {
                "mimeType": "text/plain",
                "headers": [
                    {"name": "Subject", "value": "Thong bao bien dong so du"},
                    {"name": "From", "value": "noreply@mbbank.com.vn"},
                ],
                "body": {
                    "data": _b64url(
                        "TK 0000123456: +99,000 VND\n"
                        "So du hien tai TK 0000123456: +1,500,000 VND\n"
                        "Noi dung: AIS BILLCRAFT"
                    )
                },
            },
        }
        plain_norm = extract_gmail_message_text(plain_gmail_msg)
        plain_alert = parse_mb_bank_credit_text("m-r5-e2e-plain", plain_norm["full_text"])
        self.assertIsNotNone(plain_alert)
        self.assertEqual(plain_alert.product_slug, "billcraft-pro")
        self.assertEqual(plain_alert.amount_vnd, 99000)

        html_gmail_msg = {
            "id": "m-r5-e2e-html",
            "payload": {
                "mimeType": "text/html",
                "headers": [
                    {"name": "Subject", "value": "Thong bao bien dong so du"},
                    {"name": "From", "value": "noreply@mbbank.com.vn"},
                ],
                "body": {
                    "data": _b64url(
                        "<div>Thông báo biến động số dư</div>"
                        "<div>TK 0000123456: +249,000 VND</div>"
                        "<div>Số dư hiện tại TK 0000123456: +1,500,000 VND</div>"
                        "<div>Nội dung: AIS COMBO2026</div>"
                    )
                },
            },
        }
        html_norm = extract_gmail_message_text(html_gmail_msg)
        html_alert = parse_mb_bank_credit_text("m-r5-e2e-html", html_norm["full_text"])
        self.assertIsNotNone(html_alert)
        self.assertEqual(html_alert.product_slug, "combo-tong-ket-2026")
        self.assertEqual(html_alert.amount_vnd, 249000)

        html_spoof_msg = {
            "id": "m-r5-e2e-html-spoof",
            "payload": {
                "mimeType": "text/html",
                "headers": [{"name": "Subject", "value": "Thong bao bien dong so du"}],
                "body": {
                    "data": _b64url(
                        "<div>Số dư khả dụng TK 0000123456: +1,500,000 VND</div>"
                        "<div>Nội dung: AIS BILLCRAFT</div>"
                    )
                },
            },
        }
        self.assertIsNone(
            parse_mb_bank_credit_text(
                "m-r5-e2e-html-spoof", extract_gmail_message_text(html_spoof_msg)["full_text"]
            )
        )

        # 4. Token-splicing spoof & hybrid delta+status spoof MUST be rejected
        anti_spoofs = [
            "ghi So du: 1,500,000 VND co 99,000 VND | Noi dung: AIS BILLCRAFT",
            "Biến động số dư hiện tại TK 0000123456: +1,500,000 VND | Nội dung: AIS BILLCRAFT",
            "Biến động số dư TK 0000123456 hiện tại: +1,500,000 VND | Nội dung: AIS BILLCRAFT",
            "Thông báo biến động số dư\nSo du hien tai TK 0000123456: +1,500,000 VND\nNoi dung: AIS BILLCRAFT",
        ]
        for vec in anti_spoofs:
            self.assertIsNone(
                parse_mb_bank_credit_text("m-r5-spoof", vec),
                msg=f"Spoof must be rejected: {vec!r}",
            )

        # 5. ReDoS guard: 10,000 spaces after "So du" parses cleanly in < 0.5s (strictly O(N))
        redos_payload = "So du" + (" " * 10000) + "X | GD: +99,000 VND | Noi dung: AIS BILLCRAFT"
        t0 = time.monotonic()
        redos_alert = parse_mb_bank_credit_text("m-r5-redos", redos_payload)
        elapsed = time.monotonic() - t0
        self.assertIsNotNone(redos_alert)
        self.assertEqual(redos_alert.amount_vnd, 99000)
        self.assertLess(elapsed, 0.5, msg=f"ReDoS regression: took {elapsed:.3f}s")

    def test_t3_r3_mb_bank_parser_handles_zero_width_unicode_and_blocks_zw_spoofs(self) -> None:
        # 1. Genuine incoming MB Bank credit alerts with zero-width chars parse cleanly
        positive_cases = [
            (
                "TK 9999000111 | GD: +249,000\u200b VND | Nội\u200c dung: AIS COMBO\u200b2026 buyer\u200b@example.com",
                "combo-tong-ket-2026",
                249000,
                "buyer@example.com",
            ),
            (
                "TK 9999000111 | GD: +99,000 VND | Noi dung: Scope header AIS\u200bSHOPMARGIN",
                "smallshop-profit-margin-calc",
                99000,
                "",
            ),
            (
                "\ufeffTK 9999000111 | Ghi\u200b có 249,000 VND | Noi dung: Combo\u200b Tổng\u200c Kết\u2060 2026",
                "combo-tong-ket-2026",
                249000,
                "",
            ),
        ]
        for text, expected_slug, expected_vnd, expected_email in positive_cases:
            alert = parse_mb_bank_credit_text("m-zw-pos", text, owner_email="seller@example.com")
            self.assertIsNotNone(alert, msg=f"Expected valid credit alert for {text!r}")
            self.assertEqual(alert.product_slug, expected_slug)
            self.assertEqual(alert.amount_vnd, expected_vnd)
            self.assertEqual(alert.buyer_email, expected_email)

        # 2. Outgoing debits, balance-only alerts, and memo spoofs hiding behind zero-width chars MUST be rejected
        spoof_cases = [
            "TK 9999000111 | Chuyển\u200b tiền đi +99,000 VND | Noi dung: AIS BILLCRAFT",
            "TK 9999000111 | Trừ\u200c tiền +99,000 VND | Noi dung: AIS BILLCRAFT",
            "TK 9999000111 | GD: -\u200b99,000 VND | Noi dung: AIS BILLCRAFT",
            "Số\u200b dư hiện tại TK 9999000111: +1,500,000 VND | Noi dung: AIS BILLCRAFT",
            "TK 9999000111 | GD: 50,000 VND | Nội\u200b dung: +99,000 VND AIS BILLCRAFT",
        ]
        for vec in spoof_cases:
            self.assertIsNone(
                parse_mb_bank_credit_text("m-zw-spoof", vec, owner_email="seller@example.com"),
                msg=f"Zero-width spoof must be rejected: {vec!r}",
            )


if __name__ == "__main__":
    unittest.main()


