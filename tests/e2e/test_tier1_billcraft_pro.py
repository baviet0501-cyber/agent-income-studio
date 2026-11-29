"""Tier 1 E2E (Happy-Path): BillCraft Pro v2.0 offline HTML/CSS/JS app (F11)."""

from __future__ import annotations

import re
import tempfile
import unittest
from pathlib import Path

from tests.e2e._browser import (
    OfflineBrowserSession,
    assert_no_horizontal_overflow,
    check_offline_qr_rendered,
    click_action,
    diff_rendered_lines,
    find_input,
    has_vnd_near,
    make_tiny_png_file,
    set_input_value,
)
from tests.e2e._helpers import (
    REPO_ROOT,
    assert_file_exists,
    parse_html_doc,
    validate_all_inline_scripts,
)

BILLCRAFT_DIR = REPO_ROOT / "products" / "billcraft-pro"
BILLCRAFT_HTML = BILLCRAFT_DIR / "index.html"
BILLCRAFT_GUIDE = BILLCRAFT_DIR / "USER_GUIDE.md"


class TestTier1BillCraftPro(unittest.TestCase):
    """Tier 1 feature coverage for BillCraft Pro v2.0 (F11)."""

    def test_t1_bc_01_offline_load_syntax_and_non_stub(self) -> None:
        """[F11] Non-stub (>15KB), valid inline JS via node --check, 100% offline file:// load with zero errors."""
        assert_file_exists(BILLCRAFT_HTML, "[F11]")
        html_text = BILLCRAFT_HTML.read_text(encoding="utf-8")
        self.assertGreater(
            len(html_text.encode("utf-8")),
            15_000,
            f"[F11] BillCraft Pro HTML looks like a stub ({len(html_text)} bytes)",
        )
        script_count = validate_all_inline_scripts(html_text, label="billcraft-pro/index.html")
        self.assertGreaterEqual(script_count, 1, "[F11] Missing executable inline <script>")

        with OfflineBrowserSession() as session:
            session.open_file(BILLCRAFT_HTML)
            session.assert_no_page_errors("[F11] offline load")
            body_text = session.page.locator("body").inner_text()
            self.assertGreater(len(body_text.strip()), 100, "[F11] Rendered body text is empty")

    def test_t1_bc_02_bilingual_vi_en_completeness_and_persistence(self) -> None:
        """[F11] VI -> EN toggle translates UI chrome completely (verified via line diff) and persists across reload via localStorage."""
        assert_file_exists(BILLCRAFT_HTML, "[F11]")
        with OfflineBrowserSession() as session:
            page = session.open_file(BILLCRAFT_HTML)
            vi_text = page.locator("body").inner_text()
            toggled = click_action(page, [r"\bEN\b", r"English", r"VI\s*/\s*EN", r"Ngôn ngữ"])
            self.assertTrue(toggled, "[F11] Could not locate visible VI/EN language toggle button")
            page.wait_for_timeout(120)

            en_text = page.locator("body").inner_text()
            _, added_en = diff_rendered_lines(vi_text, en_text)
            en_chrome_hits = [
                w for w in ("Invoice", "Export CSV", "Save to History", "Document Type") if w in added_en
            ]
            self.assertGreaterEqual(
                len(en_chrome_hits),
                2,
                f"[F11] English chrome labels did not appear in diff after EN toggle (found {en_chrome_hits!r}); added={added_en[:350]!r}",
            )
            vi_chrome_labels = ("Tạo mới", "Xuất CSV", "Lưu hóa đơn", "Lưu vào lịch sử", "Thêm dòng", "Khách hàng")
            leaked_vi = [lbl for lbl in vi_chrome_labels if lbl in en_text]
            self.assertEqual(
                leaked_vi,
                [],
                f"[F11] Incomplete EN i18n — leftover Vietnamese chrome labels: {leaked_vi}",
            )

            page.reload(wait_until="load")
            page.wait_for_timeout(150)
            en_after_reload = page.locator("body").inner_text()
            self.assertTrue(
                any(w in en_after_reload for w in ("Invoice", "Subtotal", "Total")),
                "[F11] EN language preference did not persist across reload via localStorage",
            )
            leaked_after_reload = [lbl for lbl in vi_chrome_labels if lbl in en_after_reload]
            self.assertEqual(
                leaked_after_reload,
                [],
                f"[F11] Vietnamese chrome labels reappeared after EN reload: {leaked_after_reload}",
            )
            session.assert_no_page_errors("[F11] bilingual toggle & persistence")

    def test_t1_bc_03_theme_toggle_persists_across_reload(self) -> None:
        """[F11] Theme toggle switches visual theme and persists across reload."""
        assert_file_exists(BILLCRAFT_HTML, "[F11]")
        with OfflineBrowserSession() as session:
            page = session.open_file(BILLCRAFT_HTML)
            before_state = page.evaluate(
                """() => ({
                    themeAttr: document.documentElement.getAttribute('data-theme') || document.body.getAttribute('data-theme') || '',
                    cls: document.documentElement.className + ' ' + document.body.className,
                    bg: window.getComputedStyle(document.body).backgroundColor
                })"""
            )
            clicked = click_action(page, [r"dark|light|theme|giao diện|chế độ|🌙|☀"])
            self.assertTrue(clicked, "[F11] Could not locate theme toggle control")
            page.wait_for_timeout(120)

            after_state = page.evaluate(
                """() => ({
                    themeAttr: document.documentElement.getAttribute('data-theme') || document.body.getAttribute('data-theme') || '',
                    cls: document.documentElement.className + ' ' + document.body.className,
                    bg: window.getComputedStyle(document.body).backgroundColor
                })"""
            )
            self.assertNotEqual(
                before_state,
                after_state,
                f"[F11] Theme toggle produced no DOM/style change: {before_state}",
            )

            page.reload(wait_until="load")
            page.wait_for_timeout(150)
            reloaded_state = page.evaluate(
                """() => ({
                    themeAttr: document.documentElement.getAttribute('data-theme') || document.body.getAttribute('data-theme') || '',
                    cls: document.documentElement.className + ' ' + document.body.className,
                    bg: window.getComputedStyle(document.body).backgroundColor
                })"""
            )
            self.assertEqual(
                reloaded_state,
                after_state,
                f"[F11] Theme did not persist across reload: before={after_state}, after={reloaded_state}",
            )
            session.assert_no_page_errors("[F11] theme persistence")

    def test_t1_bc_04_invoice_math_and_dynamic_year_docno_prefixes(self) -> None:
        """[F11] Dynamic current-year docNo with doc-type prefixes and accurate line-item/VAT math."""
        assert_file_exists(BILLCRAFT_HTML, "[F11]")
        with OfflineBrowserSession() as session:
            page = session.open_file(BILLCRAFT_HTML)
            # Check dynamic year (2026) appears in docNo input or preview
            docno_loc = find_input(page, [r"doc\s*no|số hóa đơn|số chứng từ|mã số|invoice\s*#|docno"])
            body_initial = page.locator("body").inner_text()
            docno_val = docno_loc.input_value() if docno_loc is not None else ""
            self.assertTrue(
                "2026" in docno_val or "2026" in body_initial,
                f"[F11] Expected dynamic year 2026 in docNo; docno_val={docno_val!r}",
            )

            # Switch document type if selector exists and confirm prefix adapts
            dtype_loc = find_input(page, [r"loại|type|chứng từ|document"])
            if dtype_loc is not None:
                tag = dtype_loc.evaluate("e => e.tagName.toLowerCase()")
                if tag == "select":
                    opts = dtype_loc.evaluate(
                        "e => Array.from(e.options).map(o => o.value)"
                    )
                    if len(opts) >= 2 and docno_loc is not None:
                        first_no = docno_loc.input_value()
                        dtype_loc.select_option(opts[1])
                        page.wait_for_timeout(100)
                        second_no = docno_loc.input_value()
                        self.assertNotEqual(
                            first_no[:3],
                            second_no[:3],
                            f"[F11] Doc type switch did not change prefix: {first_no!r} vs {second_no!r}",
                        )

            # Clear/zero any pre-populated extra sample rows beyond row 0 so row 0 math is isolated
            for extra_idx in range(1, 6):
                extra_qty = find_input(
                    page, [r"số lượng|qty|quantity|\bsl\b"], index=extra_idx, numeric_only=True
                )
                extra_price = find_input(
                    page, [r"đơn giá|unit\s*price"], index=extra_idx, numeric_only=True
                )
                if extra_qty is None and extra_price is None:
                    break
                if extra_qty is not None:
                    set_input_value(
                        page, [r"số lượng|qty|quantity|\bsl\b"], "0", index=extra_idx, numeric_only=True
                    )
                if extra_price is not None:
                    set_input_value(
                        page, [r"đơn giá|unit\s*price"], "0", index=extra_idx, numeric_only=True
                    )

            # Set quantity=2, unit price=500000, VAT=10, discount=0 -> subtotal 1,000,000, total 1,100,000
            set_input_value(
                page, [r"số lượng|qty|quantity|\bsl\b"], "2", numeric_only=True, required=True, req_tag="[F11]"
            )
            set_input_value(
                page, [r"đơn giá|unit\s*price"], "500000", numeric_only=True, required=True, req_tag="[F11]"
            )
            set_input_value(
                page, [r"vat|thuế|tax"], "10", numeric_only=True, required=True, req_tag="[F11]"
            )
            set_input_value(
                page, [r"chiết khấu|giảm giá|discount"], "0", numeric_only=True, required=True, req_tag="[F11]"
            )
            page.wait_for_timeout(150)

            rendered = page.locator("body").inner_text()
            self.assertTrue(
                has_vnd_near(rendered, 1_000_000) and has_vnd_near(rendered, 1_100_000),
                f"[F11] Expected subtotal 1,000,000 and VAT-inclusive total 1,100,000 in preview; snippet={rendered[:500]}",
            )
            session.assert_no_page_errors("[F11] invoice math & docNo")

    def test_t1_bc_05_logo_upload_client_address_book_and_signature_block(self) -> None:
        """[F11] Logo upload renders in preview, client address book & signature block are available."""
        assert_file_exists(BILLCRAFT_HTML, "[F11]")
        with tempfile.TemporaryDirectory(prefix="ais_bc_logo_") as tmp_dir:
            logo_path = make_tiny_png_file(Path(tmp_dir) / "logo.png")
            with OfflineBrowserSession() as session:
                page = session.open_file(BILLCRAFT_HTML)
                # Logo upload via file input accepting image
                file_inputs = page.locator('input[type="file"]')
                logo_uploaded = False
                for i in range(file_inputs.count()):
                    fi = file_inputs.nth(i)
                    accept = (fi.get_attribute("accept") or "").lower()
                    fid = (fi.get_attribute("id") or "").lower()
                    if "image" in accept or "png" in accept or "logo" in fid:
                        fi.set_input_files(str(logo_path))
                        logo_uploaded = True
                        break
                self.assertTrue(logo_uploaded, "[F11] Missing image file input for logo upload")
                page.wait_for_timeout(150)

                has_data_img = page.evaluate(
                    "() => Array.from(document.querySelectorAll('img')).some(i => (i.src || '').startsWith('data:image/'))"
                )
                self.assertTrue(has_data_img, "[F11] Uploaded logo did not render as preview <img>")

                rendered_lower = page.locator("body").inner_text().lower()
                self.assertTrue(
                    any(k in rendered_lower for k in ("address book", "danh bạ", "saved clients", "khách hàng đã lưu")),
                    "[F11] Missing visible client address book UI in BillCraft Pro",
                )
                self.assertTrue(
                    any(k in rendered_lower for k in ("signature", "chữ ký", "người lập", "đại diện", "authorized")),
                    "[F11] Missing visible signature block in BillCraft Pro printable invoice",
                )
                session.assert_no_page_errors("[F11] logo/address-book/signature")

    def test_t1_bc_06_custom_vietqr_memo_and_offline_emvco_qr_fallback(self) -> None:
        """[F11] Pure-JS offline EMVCo VietQR renders (>=100x100) when img.vietqr.io is blocked and updates on memo/amount change."""
        assert_file_exists(BILLCRAFT_HTML, "[F11]")
        with OfflineBrowserSession() as session:
            page = session.open_file(BILLCRAFT_HTML)
            # Select bank (MB) if a bank <select> exists so VietQR generation is enabled
            if find_input(page, [r"ngân hàng|bank\s*(?:code|id|name)|vietqr\s*bank"]) is not None:
                set_input_value(
                    page,
                    [r"ngân hàng|bank\s*(?:code|id|name)|vietqr\s*bank"],
                    "MB",
                    required=True,
                    req_tag="[F11]",
                )
            set_input_value(
                page,
                [r"số tài khoản|account\s*no|stk|bank\s*account"],
                "0000123456",
                exclude_select=True,
                required=True,
                req_tag="[F11]",
            )
            set_input_value(
                page, [r"đơn giá|unit\s*price"], "250000", numeric_only=True, required=True, req_tag="[F11]"
            )
            set_input_value(
                page, [r"số lượng|qty|quantity|\bsl\b"], "1", numeric_only=True, required=True, req_tag="[F11]"
            )
            set_input_value(
                page,
                [r"nội dung.*ck|nội dung.*chuyển|vietqr.*memo|memo|transfer.*note|addinfo"],
                "THANH TOAN HD01",
                exclude_select=True,
                required=True,
                req_tag="[F11]",
            )
            page.wait_for_timeout(250)

            qr1 = check_offline_qr_rendered(page)
            self.assertIsNotNone(
                qr1,
                "[F11] Offline pure-JS EMVCo VietQR fallback did not render visible >=100x100 canvas/svg/data-img when external internet was blocked",
            )

            # Mutate memo & amount -> QR must update dynamically
            set_input_value(
                page, [r"đơn giá|unit\s*price"], "790000", numeric_only=True, required=True, req_tag="[F11]"
            )
            set_input_value(
                page,
                [r"nội dung.*ck|nội dung.*chuyển|vietqr.*memo|memo|transfer.*note|addinfo"],
                "THANH TOAN HD99",
                exclude_select=True,
                required=True,
                req_tag="[F11]",
            )
            page.wait_for_timeout(250)

            qr2 = check_offline_qr_rendered(page)
            self.assertIsNotNone(qr2, "[F11] Offline QR disappeared after amount/memo update")
            self.assertNotEqual(
                qr1["fingerprint"],
                qr2["fingerprint"],
                "[F11] Offline EMVCo VietQR image did not change when amount & custom memo changed",
            )
            session.assert_no_page_errors("[F11] offline EMVCo VietQR")

    def test_t1_bc_07_a4_print_css_and_mobile_stats_bar(self) -> None:
        """[F11] A4 @page + print-color-adjust CSS, print media layout, and mobile 375x812 zero overflow."""
        assert_file_exists(BILLCRAFT_HTML, "[F11]")
        css = parse_html_doc(BILLCRAFT_HTML.read_text(encoding="utf-8")).all_css
        self.assertIn("@page", css, "[F11] Missing @page A4 print CSS rule")
        self.assertTrue(
            "print-color-adjust" in css or "-webkit-print-color-adjust" in css,
            "[F11] Missing print-color-adjust / -webkit-print-color-adjust CSS",
        )
        self.assertIn("@media print", css, "[F11] Missing @media print CSS")

        with OfflineBrowserSession() as session:
            page = session.open_file(BILLCRAFT_HTML)
            assert_no_horizontal_overflow(page, viewport=(375, 812), context="[F11] mobile")
            stats_vis = page.evaluate(
                """() => {
                    const el = document.querySelector('.stats-bar, [class*="stats"]');
                    if (!el) return true;
                    const s = window.getComputedStyle(el);
                    return s.display !== 'none' && el.getBoundingClientRect().height > 0;
                }"""
            )
            self.assertTrue(stats_vis, "[F11] .stats-bar should remain visible on mobile viewport")

            page.set_viewport_size({"width": 1280, "height": 900})
            page.emulate_media(media="print")
            page.wait_for_timeout(100)
            printable_len = len(page.locator("body").inner_text().strip())
            self.assertGreater(printable_len, 40, "[F11] Printable invoice body vanished under @media print")
            session.assert_no_page_errors("[F11] print & mobile")

    def test_t1_bc_08_bilingual_user_guide(self) -> None:
        """[F11] products/billcraft-pro/USER_GUIDE.md exists and documents both VI and EN workflows."""
        assert_file_exists(BILLCRAFT_GUIDE, "[F11]")
        text = BILLCRAFT_GUIDE.read_text(encoding="utf-8")
        self.assertGreater(len(text), 400, "[F11] BillCraft USER_GUIDE.md is too short")
        lower = text.lower()
        self.assertTrue(
            any(k in lower for k in ("hướng dẫn", "hóa đơn", "ngoại tuyến", "vietqr")),
            "[F11] BillCraft USER_GUIDE.md missing Vietnamese guidance",
        )
        self.assertTrue(
            any(k in lower for k in ("quick start", "english", "invoice", "offline", "print", "pdf")),
            "[F11] BillCraft USER_GUIDE.md missing English guidance",
        )


if __name__ == "__main__":
    unittest.main()
