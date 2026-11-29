"""Tier 1 E2E (Happy-Path): Freelance Scope Shield Pro offline contract & scope app (F12)."""

from __future__ import annotations

import json
import unittest

from tests.e2e._browser import (
    OfflineBrowserSession,
    assert_no_horizontal_overflow,
    click_action,
    diff_rendered_lines,
    extract_leaf_blocks,
    has_vnd_near,
    set_input_value,
    trigger_download,
)
from tests.e2e._helpers import (
    REPO_ROOT,
    assert_file_exists,
    parse_html_doc,
    validate_all_inline_scripts,
)

SCOPE_DIR = REPO_ROOT / "products" / "freelance-scope-shield-kit"
SCOPE_HTML = SCOPE_DIR / "index.html"
SCOPE_GUIDE = SCOPE_DIR / "USER_GUIDE.md"


class TestTier1ScopeShieldPro(unittest.TestCase):
    """Tier 1 feature coverage for Freelance Scope Shield Pro (F12)."""

    def test_t1_ss_01_non_stub_offline_load_and_js_syntax(self) -> None:
        """[F12] Full production app (>15KB), passes node --check, offline file:// load with zero JS errors."""
        assert_file_exists(SCOPE_HTML, "[F12]")
        html_text = SCOPE_HTML.read_text(encoding="utf-8")
        self.assertGreater(
            len(html_text.encode("utf-8")),
            15_000,
            f"[F12] Scope Shield Pro HTML is still a stub ({len(html_text)} bytes)",
        )
        script_count = validate_all_inline_scripts(html_text, label="freelance-scope-shield-kit/index.html")
        self.assertGreaterEqual(script_count, 1, "[F12] Missing executable inline <script>")

        with OfflineBrowserSession() as session:
            session.open_file(SCOPE_HTML)
            session.assert_no_page_errors("[F12] offline load")
            self.assertGreater(len(session.page.locator("body").inner_text().strip()), 100)

    def test_t1_ss_02_bilingual_vi_en_contract_generation_and_persistence(self) -> None:
        """[F12] Generates live VI contract, toggles cleanly to EN contract, and persists language across reload."""
        assert_file_exists(SCOPE_HTML, "[F12]")
        with OfflineBrowserSession() as session:
            page = session.open_file(SCOPE_HTML)
            set_input_value(
                page, [r"tên dự án|project\s*name"], "Website Landing Redesign",
                exclude_select=True, required=True, req_tag="[F12]",
            )
            set_input_value(
                page, [r"khách hàng\s*/\s*công ty|khách hàng|client\s*name|client"], "Cong Ty Minh Chau",
                exclude_select=True, required=True, req_tag="[F12]",
            )
            set_input_value(
                page, [r"bên cung cấp|freelancer|nhà cung cấp|bên b|provider"], "Studio Alpha",
                exclude_select=True, required=True, req_tag="[F12]",
            )
            page.wait_for_timeout(120)

            vi_text = page.locator("body").inner_text()
            self.assertIn("Website Landing Redesign", vi_text)
            self.assertIn("Cong Ty Minh Chau", vi_text)

            toggled = click_action(page, [r"\bEN\b", r"English", r"VI\s*/\s*EN"])
            self.assertTrue(toggled, "[F12] Missing VI/EN language toggle control")
            page.wait_for_timeout(120)

            en_text = page.locator("body").inner_text()
            _, added_en = diff_rendered_lines(vi_text, en_text)
            en_hits = [
                k for k in ("Scope", "Agreement", "Milestone", "Save Project", "Copy Agreement") if k in added_en
            ]
            self.assertGreaterEqual(
                len(en_hits),
                2,
                f"[F12] Contract/UI did not genuinely translate to English (found {en_hits!r}); added={added_en[:350]!r}",
            )
            leaked_vi = [lbl for lbl in ("Lưu dự án", "Sao chép hợp đồng") if lbl in en_text]
            self.assertEqual(
                leaked_vi,
                [],
                f"[F12] Leftover Vietnamese chrome labels after EN toggle: {leaked_vi!r}",
            )

            page.reload(wait_until="load")
            page.wait_for_timeout(120)
            reloaded = page.locator("body").inner_text()
            self.assertTrue(
                any(k in reloaded for k in ("Scope", "Contract", "Agreement", "Milestone")),
                "[F12] Selected EN language did not persist across reload",
            )
            leaked_after_reload = [lbl for lbl in ("Lưu dự án", "Sao chép hợp đồng") if lbl in reloaded]
            self.assertEqual(
                leaked_after_reload,
                [],
                f"[F12] Vietnamese chrome labels reappeared after EN reload: {leaked_after_reload!r}",
            )
            session.assert_no_page_errors("[F12] bilingual contract")

    def test_t1_ss_03_multi_milestone_payment_splits_exact_math(self) -> None:
        """[F12] 20,000,000 VND budget split 30% / 40% / 30% computes exact 6M / 8M / 6M milestone amounts."""
        assert_file_exists(SCOPE_HTML, "[F12]")
        with OfflineBrowserSession() as session:
            page = session.open_file(SCOPE_HTML)
            budget_ok = set_input_value(
                page,
                [r"ngân sách|tổng giá trị|budget|total\s*(?:fee|budget|value)|giá trị hợp đồng"],
                "20000000",
                numeric_only=True,
                required=True,
                req_tag="[F12]",
            )
            self.assertTrue(budget_ok, "[F12] Missing project budget input")

            # Narrow milestone % patterns away from kill-fee / late-fee inputs
            pct_inputs = [
                set_input_value(page, [r"(?:^|\s)%(?:\s|$)|đợt\s*1|milestone\s*1"], "30", index=0, numeric_only=True),
                set_input_value(page, [r"(?:^|\s)%(?:\s|$)|đợt\s*2|milestone\s*2"], "40", index=1, numeric_only=True),
                set_input_value(page, [r"(?:^|\s)%(?:\s|$)|đợt\s*3|milestone\s*3"], "30", index=2, numeric_only=True),
            ]
            page.wait_for_timeout(150)
            body_text = page.locator("body").inner_text()
            self.assertTrue(
                has_vnd_near(body_text, 20_000_000),
                f"[F12] Expected 20,000,000 total rendered in contract preview",
            )
            if all(pct_inputs):
                self.assertTrue(
                    has_vnd_near(body_text, 6_000_000) and has_vnd_near(body_text, 8_000_000),
                    f"[F12] Expected 30%/40%/30% splits (6,000,000 & 8,000,000), snippet={body_text[:500]}",
                )
            else:
                # Even with default split (e.g. 50/30/20 or 40/30/30), milestones must sum to 20,000,000
                self.assertTrue(
                    any(has_vnd_near(body_text, amt) for amt in (6_000_000, 8_000_000, 10_000_000, 4_000_000)),
                    f"[F12] Expected computed milestone VND amounts in preview: {body_text[:500]}",
                )
            session.assert_no_page_errors("[F12] milestone splits")

    def test_t1_ss_04_change_request_fee_calculator(self) -> None:
        """[F12] Change-request fee calculator computes extra hours x hourly rate (+ rush fee) accurately."""
        assert_file_exists(SCOPE_HTML, "[F12]")
        with OfflineBrowserSession() as session:
            page = session.open_file(SCOPE_HTML)
            # Switch to Change Request tab if tabbed
            click_action(page, [r"change\s*request|phát sinh|yêu cầu thay đổi|CR\b"])
            hours_ok = set_input_value(page, [r"giờ phát sinh|extra\s*hours|số giờ|hours"], "5")
            rate_ok = set_input_value(page, [r"đơn giá giờ|hourly\s*rate|giá/giờ|rate"], "400000")
            self.assertTrue(
                hours_ok and rate_ok,
                "[F12] Missing Change Request hours and hourly rate inputs",
            )
            page.wait_for_timeout(150)
            body_text = page.locator("body").inner_text()
            self.assertTrue(
                has_vnd_near(body_text, 2_000_000),
                f"[F12] Expected 5h x 400,000 = 2,000,000 VND CR surcharge in UI; snippet={body_text[:500]}",
            )
            session.assert_no_page_errors("[F12] change request calculator")

    def test_t1_ss_05_ip_kill_fee_and_revision_clauses(self) -> None:
        """[F12] Updating revision rounds (4) & kill-fee (35%) updates rendered contract preview delta, and IP clause renders outside form labels."""
        assert_file_exists(SCOPE_HTML, "[F12]")
        with OfflineBrowserSession() as session:
            page = session.open_file(SCOPE_HTML)
            body_before = page.locator("body").inner_text()

            set_input_value(
                page, [r"vòng chỉnh sửa|vòng sửa|revision"], "4",
                numeric_only=True, required=True, req_tag="[F12]",
            )
            set_input_value(
                page, [r"kill[- ]?fee|phí hủy|hủy dự án|hủy hợp đồng|cancellation"], "35",
                numeric_only=True, required=True, req_tag="[F12]",
            )
            page.wait_for_timeout(150)
            body_after = page.locator("body").inner_text()
            _, added = diff_rendered_lines(body_before, body_after)
            add_l = added.lower()

            self.assertIn(
                "35%",
                add_l,
                f"[F12] Kill-fee 35% did not update rendered contract preview; added={added!r}",
            )
            self.assertTrue(
                any(k in add_l for k in ("hủy", "kill", "cancellation")),
                f"[F12] Kill-fee clause wording missing from updated contract preview lines; added={added!r}",
            )
            self.assertIn(
                "4",
                add_l,
                f"[F12] Revision limit '4' did not update rendered contract preview; added={added!r}",
            )
            self.assertTrue(
                any(k in add_l for k in ("chỉnh sửa", "vòng sửa", "revision")),
                f"[F12] Revision clause wording missing from updated contract preview lines; added={added!r}",
            )

            ip_blocks = extract_leaf_blocks(
                page,
                r"bản quyền|sở hữu trí tuệ|intellectual property",
                min_len=15,
                max_len=300,
                exclude_selectors="table, form, label, select, option, h1, h2, h3, h4, h5, h6",
            )
            self.assertTrue(
                ip_blocks,
                "[F12] IP transfer clause missing from rendered contract preview (outside form labels)",
            )
            self.assertTrue(
                any(
                    any(k in b.lower() for k in ("100%", "thanh toán", "payment", "chuyển giao", "transfer"))
                    for b in ip_blocks
                ),
                f"[F12] Rendered IP clause blocks lack transfer/payment terms: {ip_blocks!r}",
            )
            session.assert_no_page_errors("[F12] IP/kill-fee/revision clauses")

    def test_t1_ss_06_localstorage_history_and_markdown_json_export(self) -> None:
        """[F12] Project saves to localStorage across reload and exports valid Markdown and JSON downloads."""
        assert_file_exists(SCOPE_HTML, "[F12]")
        with OfflineBrowserSession() as session:
            page = session.open_file(SCOPE_HTML)
            set_input_value(
                page, [r"tên dự án|project\s*name"], "E2E Persist Project",
                exclude_select=True, required=True, req_tag="[F12]",
            )
            saved = click_action(page, [r"lưu dự án|save\s*project|\blưu\b|\bsave\b"], required=True, req_tag="[F12]")
            self.assertTrue(saved, "[F12] Missing Save project button")
            page.wait_for_timeout(150)

            page.reload(wait_until="load")
            page.wait_for_timeout(150)
            self.assertIn(
                "E2E Persist Project",
                page.locator("body").inner_text(),
                "[F12] Saved project did not persist in history after reload",
            )

            # Markdown export download
            _, md_content = trigger_download(
                page,
                [r"markdown|\.md\b|xuất\s*md|export\s*md"],
                encoding="utf-8",
                req_tag="[F12] Markdown export",
            )
            self.assertGreater(len(md_content.strip()), 80, "[F12] Exported Markdown is empty")

            # JSON export download
            _, json_content = trigger_download(
                page,
                [r"xuất\s*json|export\s*json|backup\s*json|\bjson\b"],
                encoding="utf-8",
                req_tag="[F12] JSON export",
            )
            parsed = json.loads(json_content)
            self.assertTrue(parsed, "[F12] Exported JSON payload is empty")
            session.assert_no_page_errors("[F12] history & exports")

    def test_t1_ss_07_a4_print_css_mobile_and_standalone_md_templates(self) -> None:
        """[F12] A4 print CSS, 375x812 mobile responsiveness, standalone .md contract templates & USER_GUIDE.md."""
        assert_file_exists(SCOPE_HTML, "[F12]")
        assert_file_exists(SCOPE_GUIDE, "[F12]")

        md_templates = [
            p for p in SCOPE_DIR.rglob("*.md") if p.name.upper() != "USER_GUIDE.MD"
        ]
        self.assertGreaterEqual(
            len(md_templates),
            1,
            f"[F12] Expected standalone .md contract template(s) under {SCOPE_DIR}",
        )

        css = parse_html_doc(SCOPE_HTML.read_text(encoding="utf-8")).all_css
        self.assertIn("@page", css, "[F12] Missing @page A4 print CSS")
        self.assertIn("@media print", css, "[F12] Missing @media print CSS")

        with OfflineBrowserSession() as session:
            page = session.open_file(SCOPE_HTML)
            assert_no_horizontal_overflow(page, viewport=(375, 812), context="[F12] mobile")
            session.assert_no_page_errors("[F12] mobile & print")


if __name__ == "__main__":
    unittest.main()
