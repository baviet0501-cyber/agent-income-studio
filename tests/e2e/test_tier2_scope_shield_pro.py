"""Tier 2 E2E (Boundary/Edge/Negative): Freelance Scope Shield Pro (F12)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from tests.e2e._browser import (
    OfflineBrowserSession,
    click_action,
    click_dialog_action,
    diff_rendered_lines,
    set_input_value,
)
from tests.e2e._helpers import REPO_ROOT, assert_file_exists

SCOPE_HTML = REPO_ROOT / "products" / "freelance-scope-shield-kit" / "index.html"


class TestTier2ScopeShieldPro(unittest.TestCase):
    """Tier 2 boundary, edge, and security tests for Freelance Scope Shield Pro (F12)."""

    def test_t2_ss_01_milestone_split_not_100_percent_validation(self) -> None:
        """[F12] Milestone percentages summing to 80% or 120% add an explicit !=100% mismatch warning vs valid 100% baseline."""
        assert_file_exists(SCOPE_HTML, "[F12]")
        ms_pct_pat = [r"(?:^|\s)%(?:\s|$)|tỷ lệ đợt|milestone.*%"]
        mismatch_keywords = (
            "cảnh báo",
            "warning",
            "chưa đủ",
            "thiếu",
            "vượt",
            "dư",
            "không bằng",
            "lệch",
            "must equal",
            "!= 100",
            "cần chỉnh",
            "cần bằng",
            "cần đủ",
        )
        with OfflineBrowserSession() as session:
            page = session.open_file(SCOPE_HTML)
            # 1. Valid 100% baseline (40 + 30 + 30)
            for idx, val in ((0, "40"), (1, "30"), (2, "30")):
                set_input_value(page, ms_pct_pat, val, index=idx, numeric_only=True, required=True, req_tag="[F12]")
            page.wait_for_timeout(120)
            body_100 = page.locator("body").inner_text()

            # 2. Under-allocated 80% (40+20+20) AND over-allocated 120% (50+40+30) MUST both add explicit warnings
            for expected_pct, split in (("80%", ("40", "20", "20")), ("120%", ("50", "40", "30"))):
                for idx, val in enumerate(split):
                    set_input_value(page, ms_pct_pat, val, index=idx, numeric_only=True, required=True, req_tag="[F12]")
                page.wait_for_timeout(150)
                body_cur = page.locator("body").inner_text()
                _, added = diff_rendered_lines(body_100, body_cur)
                add_l = added.lower()
                self.assertIn(
                    expected_pct,
                    add_l,
                    f"[F12] Expected {expected_pct} indicator in added lines vs 100% baseline; added={added!r}",
                )
                self.assertTrue(
                    any(k in add_l for k in mismatch_keywords),
                    f"[F12] Expected explicit != 100% mismatch warning in added lines when sum={expected_pct}; added={added!r}",
                )
            session.assert_no_page_errors("[F12] non-100% milestones")

    def test_t2_ss_02_file_protocol_copy_fallback_without_clipboard_api(self) -> None:
        """[F12] Under file:// with navigator.clipboard unavailable, Copy invokes execCommand fallback + visible toast feedback with zero pageerror."""
        assert_file_exists(SCOPE_HTML, "[F12]")
        disable_clipboard_and_spy = """
        Object.defineProperty(navigator, 'clipboard', {
            configurable: true,
            get: () => undefined
        });
        window.__aisExecCopyCalled = false;
        const _origExec = document.execCommand ? document.execCommand.bind(document) : null;
        document.execCommand = function(cmd, ...args) {
            if (String(cmd || '').toLowerCase() === 'copy') {
                window.__aisExecCopyCalled = true;
            }
            if (_origExec) {
                try { return _origExec(cmd, ...args); } catch (_) { return false; }
            }
            return false;
        };
        """
        with OfflineBrowserSession(init_script=disable_clipboard_and_spy) as session:
            page = session.open_file(SCOPE_HTML)
            before_copy = page.locator("body").inner_text()
            click_action(page, [r"sao chép|copy\s*contract|copy\s*text|copy\b"], required=True, req_tag="[F12]")
            page.wait_for_timeout(150)
            after_copy = page.locator("body").inner_text()
            _, added_copy = diff_rendered_lines(before_copy, after_copy)
            added_copy_l = added_copy.lower()
            exec_copy_called = bool(page.evaluate("() => Boolean(window.__aisExecCopyCalled)"))
            copy_failure_phrases = ("không thể", "cannot", "unable", "failed", "blocked")
            has_feedback = any(
                k in added_copy_l for k in ("sao chép", "đã chép", "copied", "copy", "clipboard", "khay nhớ")
            ) and not any(neg in added_copy_l for neg in copy_failure_phrases)
            self.assertTrue(
                exec_copy_called,
                "[F12] Copy button did not invoke document.execCommand('copy') fallback when navigator.clipboard is undefined",
            )
            self.assertTrue(
                has_feedback,
                f"[F12] Copy fallback emitted no positive visible confirmation/toast feedback (or showed failure toast); added={added_copy!r}",
            )
            session.assert_no_page_errors("[F12] file:// copy fallback")

    def test_t2_ss_03_zero_budget_zero_revisions_and_negative_cr_inputs(self) -> None:
        """[F12] Zero budget, zero revisions, and negative CR hours/rates yield zero NaN/Infinity."""
        assert_file_exists(SCOPE_HTML, "[F12]")
        with OfflineBrowserSession() as session:
            page = session.open_file(SCOPE_HTML)
            set_input_value(
                page, [r"ngân sách|tổng giá trị|budget|total\s*(?:fee|budget)"], "0",
                numeric_only=True, required=True, req_tag="[F12]",
            )
            set_input_value(
                page, [r"vòng chỉnh sửa|vòng sửa|revision"], "0",
                numeric_only=True, required=True, req_tag="[F12]",
            )
            click_action(page, [r"change\s*request|phát sinh|yêu cầu thay đổi|CR\b"])
            set_input_value(
                page, [r"giờ\s*/\s*số tiền|giờ phát sinh|extra\s*hours|số giờ|hours"], "-5",
                numeric_only=True, required=True, req_tag="[F12]",
            )
            set_input_value(
                page, [r"đơn giá phát sinh|đơn giá giờ|hourly\s*rate|giá/giờ|rate"], "-100000",
                numeric_only=True, required=True, req_tag="[F12]",
            )
            page.wait_for_timeout(150)

            body = page.locator("body").inner_text()
            self.assertNotIn("NaN", body, "[F12] NaN rendered on zero/negative inputs")
            self.assertNotIn("Infinity", body, "[F12] Infinity rendered on zero/negative inputs")
            session.assert_no_page_errors("[F12] zero/negative CR inputs")

    def test_t2_ss_04_corrupt_json_import_preserves_saved_history(self) -> None:
        """[F12] Uploading malformed/empty JSON preserves existing saved projects with zero pageerror."""
        assert_file_exists(SCOPE_HTML, "[F12]")
        with tempfile.TemporaryDirectory(prefix="ais_ss_badjson_") as tmp:
            with OfflineBrowserSession() as session:
                page = session.open_file(SCOPE_HTML)
                page.on("dialog", lambda d: d.accept())
                set_input_value(
                    page, [r"tên dự án|project\s*name"], "Safe Project Keep",
                    exclude_select=True, required=True, req_tag="[F12]",
                )
                click_action(page, [r"lưu dự án|save\s*project|\blưu\b|\bsave\b"], required=True, req_tag="[F12]")
                page.wait_for_timeout(120)

                file_inputs = page.locator('input[type="file"]')
                self.assertGreaterEqual(file_inputs.count(), 1, "[F12] Missing JSON import file input")
                bad_file = Path(tmp) / "corrupt.json"
                bad_file.write_text("{corrupt-json", encoding="utf-8")
                file_inputs.first.set_input_files(str(bad_file))
                page.wait_for_timeout(150)

                self.assertIn(
                    "Safe Project Keep",
                    page.locator("body").inner_text(),
                    "[F12] Corrupt JSON import wiped saved project history!",
                )
                session.assert_no_page_errors("[F12] corrupt JSON import")

    def test_t2_ss_05_xss_payload_in_scope_and_client_escaped(self) -> None:
        """[F12] XSS payload in client/project/scope fields is HTML-escaped (window.__xss stays undefined)."""
        assert_file_exists(SCOPE_HTML, "[F12]")
        xss = '<img src=x onerror="window.__xss=1">'
        with OfflineBrowserSession() as session:
            page = session.open_file(SCOPE_HTML)
            set_input_value(page, [r"tên dự án|project\s*name"], xss, exclude_select=True, required=True, req_tag="[F12]")
            set_input_value(page, [r"khách hàng\s*/\s*công ty|khách hàng|client"], xss, exclude_select=True, required=True, req_tag="[F12]")
            set_input_value(page, [r"ngoài phạm vi|hạng mục|phạm vi|deliverables|scope"], xss, exclude_select=True, required=True, req_tag="[F12]")
            click_action(page, [r"lưu dự án|save\s*project|\blưu\b|\bsave\b"], required=True, req_tag="[F12]")
            page.wait_for_timeout(150)

            self.assertIsNone(page.evaluate("() => window.__xss"), "[F12] XSS executed in preview!")
            self.assertIn("window.__xss=1", page.locator("body").inner_text(), "[F12] Escaped XSS string missing from DOM")
            page.reload(wait_until="load")
            page.wait_for_timeout(150)
            self.assertIsNone(page.evaluate("() => window.__xss"), "[F12] Stored XSS executed after reload!")
            self.assertIn("window.__xss=1", page.locator("body").inner_text(), "[F12] Escaped XSS string missing after reload")
            session.assert_no_page_errors("[F12] XSS escaping")

    def test_t2_ss_06_multi_project_history_isolation_and_delete(self) -> None:
        """[F12] Saving Project A & B, reloading, and deleting one strictly removes that entry while preserving the other."""
        assert_file_exists(SCOPE_HTML, "[F12]")
        with OfflineBrowserSession() as session:
            page = session.open_file(SCOPE_HTML)
            page.on("dialog", lambda d: d.accept())

            set_input_value(
                page, [r"tên dự án|project\s*name"], "Project Alpha Unique",
                exclude_select=True, required=True, req_tag="[F12]",
            )
            click_action(page, [r"lưu dự án|save\s*project|\blưu\b|\bsave\b"], required=True, req_tag="[F12]")
            page.wait_for_timeout(100)

            click_action(page, [r"dự án mới|tạo mới|new\s*project|\+\s*mới"], required=True, req_tag="[F12]")
            page.wait_for_timeout(100)
            set_input_value(
                page, [r"tên dự án|project\s*name"], "Project Beta Unique",
                exclude_select=True, required=True, req_tag="[F12]",
            )
            click_action(page, [r"lưu dự án|save\s*project|\blưu\b|\bsave\b"], required=True, req_tag="[F12]")
            page.wait_for_timeout(120)

            page.reload(wait_until="load")
            page.wait_for_timeout(150)
            text_both = page.locator("body").inner_text()
            self.assertIn("Project Alpha Unique", text_both)
            self.assertIn("Project Beta Unique", text_both)

            def _saved_list_json() -> list[tuple[str, int, str]]:
                return page.evaluate(
                    """() => {
                        const out = [];
                        for (let i = 0; i < localStorage.length; i++) {
                            const k = localStorage.key(i);
                            const v = localStorage.getItem(k) || "";
                            try {
                                const parsed = JSON.parse(v);
                                if (Array.isArray(parsed)) {
                                    out.push([k, parsed.length, JSON.stringify(parsed)]);
                                }
                            } catch (e) {}
                        }
                        return out;
                    }"""
                )

            lists_before = [
                (k, n, s)
                for k, n, s in _saved_list_json()
                if "Project Alpha Unique" in s and "Project Beta Unique" in s
            ]
            self.assertTrue(
                lists_before,
                "[F12] Could not find persisted project history array containing both Project Alpha & Beta in localStorage",
            )
            hist_key, count_before, _ = lists_before[0]

            # Delete one project from history (tight pattern so row '×' buttons are never hit)
            click_action(
                page, [r"^(?:xóa|delete|🗑)$|xóa dự án|delete project"], required=True, req_tag="[F12]"
            )
            page.wait_for_timeout(150)
            click_dialog_action(page, [r"xóa|delete|xác nhận|confirm|đồng ý|ok"])
            page.wait_for_timeout(150)

            # Reload and verify strictly ONE saved project was removed from the persisted history array (real deletion, no no-op!)
            page.reload(wait_until="load")
            page.wait_for_timeout(150)
            lists_after = {k: (n, s) for k, n, s in _saved_list_json()}
            self.assertIn(hist_key, lists_after, "[F12] Saved project history array vanished after reload")
            count_after, arr_after = lists_after[hist_key]
            self.assertEqual(
                count_after,
                count_before - 1,
                f"[F12] Deleting 1 project must decrement persisted history count ({count_before} -> {count_before - 1}, got {count_after})",
            )
            has_alpha_ls = "Project Alpha Unique" in arr_after
            has_beta_ls = "Project Beta Unique" in arr_after
            self.assertTrue(
                has_alpha_ls ^ has_beta_ls,
                f"[F12] Deleting one project must remove exactly 1 saved entry from persisted history "
                f"(alpha={has_alpha_ls}, beta={has_beta_ls})",
            )
            text_after = page.locator("body").inner_text()
            surviving = "Project Alpha Unique" if has_alpha_ls else "Project Beta Unique"
            self.assertIn(surviving, text_after, f"[F12] Surviving project {surviving!r} missing from UI")
            session.assert_no_page_errors("[F12] multi-project isolation")


if __name__ == "__main__":
    unittest.main()
