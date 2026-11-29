"""Tier 2 E2E (Boundary/Edge/Negative): BillCraft Pro v2.0 (F11)."""

from __future__ import annotations

import csv
import io
import json
import re
import tempfile
import unittest
from pathlib import Path

from tests.e2e._browser import (
    OfflineBrowserSession,
    click_action,
    click_dialog_action,
    find_input,
    set_input_value,
    trigger_download,
)
from tests.e2e._helpers import REPO_ROOT, assert_file_exists

BILLCRAFT_HTML = REPO_ROOT / "products" / "billcraft-pro" / "index.html"
CLIENT_NAME_PATTERNS = [r"tên khách hàng|client\s*name|khách hàng\s*/\s*công ty"]
HISTORY_DELETE_PATTERNS = [r"^(?:xóa|delete|🗑)$|xóa hóa đơn|delete invoice"]
IMPORT_CONFIRM_PATTERNS = [r"thay thế|replace|gộp|merge|xác nhận|confirm"]


def _find_json_file_input(page):
    file_inputs = page.locator('input[type="file"]')
    for i in range(file_inputs.count()):
        fi = file_inputs.nth(i)
        accept = (fi.get_attribute("accept") or "").lower()
        fid = (fi.get_attribute("id") or "").lower()
        if "json" in accept or "import" in fid or "json" in fid or "backup" in fid:
            return fi
    return None


class TestTier2BillCraftPro(unittest.TestCase):
    """Tier 2 boundary, edge, and security tests for BillCraft Pro v2.0 (F11)."""

    def test_t2_bc_01_docno_collision_free_after_deletion(self) -> None:
        """[F11] Create Doc #1 & #2 -> delete Doc #1 -> create Doc #3 -> doc3_no != doc2_no (no length+1 collision)."""
        assert_file_exists(BILLCRAFT_HTML, "[F11]")
        with OfflineBrowserSession() as session:
            page = session.open_file(BILLCRAFT_HTML)
            page.on("dialog", lambda d: d.accept())

            docno_loc = find_input(page, [r"doc\s*no|số hóa đơn|số chứng từ|mã số|invoice\s*#|docno"])
            self.assertIsNotNone(docno_loc, "[F11] Missing docNo input")

            # Save Doc #1
            set_input_value(page, CLIENT_NAME_PATTERNS, "Client One", exclude_select=True, required=True, req_tag="[F11]")
            doc1_no = docno_loc.input_value()
            click_action(page, [r"lưu vào lịch sử|lưu hóa đơn|save\s*invoice|\blưu\b|\bsave\b"], required=True, req_tag="[F11]")
            page.wait_for_timeout(120)

            # New -> Save Doc #2
            click_action(page, [r"tạo mới|new\s*invoice|\+\s*new"], required=True, req_tag="[F11]")
            page.wait_for_timeout(120)
            set_input_value(page, CLIENT_NAME_PATTERNS, "Client Two", exclude_select=True, required=True, req_tag="[F11]")
            doc2_no = docno_loc.input_value()
            self.assertNotEqual(doc1_no, doc2_no, f"[F11] Doc #1 and Doc #2 collided: {doc1_no}")
            click_action(page, [r"lưu vào lịch sử|lưu hóa đơn|save\s*invoice|\blưu\b|\bsave\b"], required=True, req_tag="[F11]")
            page.wait_for_timeout(120)

            # Delete first saved invoice in history (never hitting 'Xóa KH' or 'Xóa logo')
            click_action(page, HISTORY_DELETE_PATTERNS, required=True, req_tag="[F11]")
            page.wait_for_timeout(150)
            # Confirm custom [role='dialog'] modal if present (matches 'Xóa', 'Delete', 'Xác nhận', etc.)
            click_dialog_action(page, [r"xóa|delete|xác nhận|confirm|đồng ý|ok"])
            page.wait_for_timeout(150)

            # Create Doc #3 -> must NOT collide with Doc #2!
            click_action(page, [r"tạo mới|new\s*invoice|\+\s*new"], required=True, req_tag="[F11]")
            page.wait_for_timeout(120)
            doc3_no = docno_loc.input_value()
            self.assertNotEqual(
                doc3_no,
                doc2_no,
                f"[F11] docNo collision after deletion! doc2={doc2_no!r} == doc3={doc3_no!r}",
            )
            session.assert_no_page_errors("[F11] collision-free docNo")

    def test_t2_bc_02_delete_confirmation_cancel_preserves_data(self) -> None:
        """[F11] Dismissing/cancelling delete confirmation preserves the saved invoice intact."""
        assert_file_exists(BILLCRAFT_HTML, "[F11]")
        with OfflineBrowserSession() as session:
            page = session.open_file(BILLCRAFT_HTML)
            dialogs_seen: list[str] = []

            def _dismiss(d):
                dialogs_seen.append(d.message)
                d.dismiss()

            page.on("dialog", _dismiss)
            set_input_value(page, CLIENT_NAME_PATTERNS, "KeepMe Safe Corp", exclude_select=True, required=True, req_tag="[F11]")
            click_action(page, [r"lưu vào lịch sử|lưu hóa đơn|save\s*invoice|\blưu\b|\bsave\b"], required=True, req_tag="[F11]")
            page.wait_for_timeout(120)

            click_action(page, HISTORY_DELETE_PATTERNS, required=True, req_tag="[F11]")
            page.wait_for_timeout(150)
            # If custom modal instead of native confirm(), click Cancel inside [role='dialog']
            if not dialogs_seen:
                click_dialog_action(page, [r"hủy|cancel|đóng|close"])
                page.wait_for_timeout(100)

            self.assertIn(
                "KeepMe Safe Corp",
                page.locator("body").inner_text(),
                "[F11] Cancelling delete confirmation still deleted the saved invoice!",
            )
            session.assert_no_page_errors("[F11] cancel delete")

    def test_t2_bc_03_corrupt_and_empty_json_import_handling(self) -> None:
        """[F11] Importing empty, malformed, or wrong-shape JSON causes zero pageerror and preserves saved invoices."""
        assert_file_exists(BILLCRAFT_HTML, "[F11]")
        with tempfile.TemporaryDirectory(prefix="ais_bc_badjson_") as tmp:
            with OfflineBrowserSession() as session:
                page = session.open_file(BILLCRAFT_HTML)
                page.on("dialog", lambda d: d.accept())

                set_input_value(page, CLIENT_NAME_PATTERNS, "Intact Backup Client", exclude_select=True, required=True, req_tag="[F11]")
                click_action(page, [r"lưu vào lịch sử|lưu hóa đơn|save\s*invoice|\blưu\b|\bsave\b"], required=True, req_tag="[F11]")
                page.wait_for_timeout(100)

                imp = _find_json_file_input(page)
                self.assertIsNotNone(imp, "[F11] Missing JSON import file input")

                for name, raw in (("empty.json", ""), ("broken.json", "{not-json"), ("wrong.json", "{}")):
                    fpath = Path(tmp) / name
                    fpath.write_text(raw, encoding="utf-8")
                    imp.set_input_files(str(fpath))
                    page.wait_for_timeout(150)

                self.assertIn(
                    "Intact Backup Client",
                    page.locator("body").inner_text(),
                    "[F11] Corrupt JSON import wiped existing saved invoice!",
                )
                session.assert_no_page_errors("[F11] corrupt JSON import")

    def test_t2_bc_04_csv_export_formula_injection_safe(self) -> None:
        """[F11] CSV export neutralizes spreadsheet formula injection (=, +, -, @) and keeps valid CSV structure."""
        assert_file_exists(BILLCRAFT_HTML, "[F11]")
        with OfflineBrowserSession() as session:
            page = session.open_file(BILLCRAFT_HTML)
            set_input_value(
                page, CLIENT_NAME_PATTERNS, '=CMD|\'/C calc\'!A0, "Quoted"',
                exclude_select=True, required=True, req_tag="[F11]",
            )
            set_input_value(
                page, [r"mô tả|tên sản phẩm|item|description|hạng mục"], "@SUM(A1:A10)",
                exclude_select=True, required=True, req_tag="[F11]",
            )
            click_action(page, [r"lưu vào lịch sử|lưu hóa đơn|save\s*invoice|\blưu\b|\bsave\b"], required=True, req_tag="[F11]")
            page.wait_for_timeout(120)

            _, raw_csv = trigger_download(
                page, [r"xuất\s*csv|export\s*csv|\bcsv\b"], encoding="utf-8-sig", req_tag="[F11] CSV"
            )
            rows = list(csv.reader(io.StringIO(raw_csv)))
            self.assertGreaterEqual(len(rows), 2, "[F11] Exported CSV missing data row")
            # Confirm injected client payload actually reached the exported CSV (non-vacuous)
            csv_flat = "\n".join(",".join(r) for r in rows[1:])
            self.assertIn("CMD", csv_flat, "[F11] Injected client formula payload missing from exported CSV")
            for row in rows[1:]:
                for cell in row:
                    stripped = cell.lstrip()
                    if not stripped or stripped == "-":
                        continue
                    if stripped[0] in ("=", "@"):
                        raise AssertionError(
                            f"[F11] Unsafe unescaped CSV formula injection cell detected: {cell!r}"
                        )
                    if stripped[0] in ("+", "-"):
                        # Allow formatted signed numbers like "-50,000" or "-50,000 VND"
                        if not re.match(r"^[+-]\s*\d[\d.,]*(?:\s*(?:VND|VNĐ|USD|EUR|₫|đ|%))?$", stripped, re.I):
                            raise AssertionError(
                                f"[F11] Unsafe unescaped CSV formula injection cell detected: {cell!r}"
                            )
            session.assert_no_page_errors("[F11] CSV formula injection")

    def test_t2_bc_05_zero_and_negative_line_item_values(self) -> None:
        """[F11] Zero/negative qty, unit price, and discount > subtotal produce zero NaN/Infinity in DOM."""
        assert_file_exists(BILLCRAFT_HTML, "[F11]")
        with OfflineBrowserSession() as session:
            page = session.open_file(BILLCRAFT_HTML)
            set_input_value(page, [r"số lượng|qty|quantity|\bsl\b"], "0", numeric_only=True, required=True, req_tag="[F11]")
            set_input_value(page, [r"đơn giá|unit\s*price"], "-50000", numeric_only=True, required=True, req_tag="[F11]")
            set_input_value(page, [r"chiết khấu|giảm giá|discount"], "999999", numeric_only=True, required=True, req_tag="[F11]")
            page.wait_for_timeout(150)

            body = page.locator("body").inner_text()
            self.assertNotIn("NaN", body, "[F11] NaN leaked into invoice DOM on zero/negative inputs")
            self.assertNotIn("Infinity", body, "[F11] Infinity leaked into invoice DOM")
            session.assert_no_page_errors("[F11] zero/negative values")

    def test_t2_bc_06_large_vnd_amounts_formatting(self) -> None:
        """[F11] 1,000 x 50,000,000 = 50,000,000,000 VND renders cleanly without scientific notation or NaN."""
        assert_file_exists(BILLCRAFT_HTML, "[F11]")
        with OfflineBrowserSession() as session:
            page = session.open_file(BILLCRAFT_HTML)
            # Zero extra pre-populated sample rows so single-row 50B VND total is exact
            for extra_idx in range(1, 6):
                if find_input(page, [r"số lượng|qty|quantity|\bsl\b"], index=extra_idx, numeric_only=True) is None:
                    break
                set_input_value(page, [r"số lượng|qty|quantity|\bsl\b"], "0", index=extra_idx, numeric_only=True)
                set_input_value(page, [r"đơn giá|unit\s*price"], "0", index=extra_idx, numeric_only=True)

            set_input_value(page, [r"số lượng|qty|quantity|\bsl\b"], "1000", numeric_only=True, required=True, req_tag="[F11]")
            set_input_value(page, [r"đơn giá|unit\s*price"], "50000000", numeric_only=True, required=True, req_tag="[F11]")
            set_input_value(page, [r"vat|thuế|tax"], "0", numeric_only=True, required=True, req_tag="[F11]")
            set_input_value(page, [r"chiết khấu|giảm giá|discount"], "0", numeric_only=True, required=True, req_tag="[F11]")
            page.wait_for_timeout(150)

            body = page.locator("body").inner_text()
            self.assertNotIn("NaN", body)
            self.assertNotIn("e+", body.lower(), "[F11] Large 50B VND rendered in scientific notation")
            self.assertTrue(
                "50,000,000,000" in body or "50.000.000.000" in body or "50000000000" in body,
                "[F11] 50,000,000,000 VND not formatted properly in DOM",
            )
            session.assert_no_page_errors("[F11] large 50B VND")

    def test_t2_bc_07_xss_payload_escaped_in_preview_and_reload(self) -> None:
        """[F11] XSS <img src=x onerror='window.__xss=1'> in client/item/memo is escaped and never executes before or after reload."""
        assert_file_exists(BILLCRAFT_HTML, "[F11]")
        xss = '<img src=x onerror="window.__xss=1">'
        with OfflineBrowserSession() as session:
            page = session.open_file(BILLCRAFT_HTML)
            set_input_value(page, CLIENT_NAME_PATTERNS, xss, exclude_select=True, required=True, req_tag="[F11]")
            set_input_value(page, [r"mô tả|tên sản phẩm|item|description|hạng mục"], xss, exclude_select=True, required=True, req_tag="[F11]")
            set_input_value(page, [r"nội dung.*ck|vietqr.*memo|memo|ghi chú|notes"], xss, exclude_select=True, required=True, req_tag="[F11]")
            click_action(page, [r"lưu vào lịch sử|lưu hóa đơn|save\s*invoice|\blưu\b|\bsave\b"], required=True, req_tag="[F11]")
            page.wait_for_timeout(150)
            self.assertIsNone(
                page.evaluate("() => window.__xss"),
                "[F11] XSS payload executed in BillCraft Pro live preview!",
            )
            # Non-vacuous check: escaped payload text rendered safely as text in DOM
            self.assertIn(
                "window.__xss=1",
                page.locator("body").inner_text(),
                "[F11] Escaped XSS test string was not rendered in preview/history",
            )

            page.reload(wait_until="load")
            page.wait_for_timeout(150)
            self.assertIsNone(
                page.evaluate("() => window.__xss"),
                "[F11] Stored XSS payload executed after reload!",
            )
            self.assertIn(
                "window.__xss=1",
                page.locator("body").inner_text(),
                "[F11] Saved escaped XSS test string missing after reload",
            )
            session.assert_no_page_errors("[F11] XSS defense")

    def test_t2_bc_08_json_backup_roundtrip_restore(self) -> None:
        """[F11] Exporting JSON of 2 invoices, clearing storage, and re-importing restores both invoices cleanly."""
        assert_file_exists(BILLCRAFT_HTML, "[F11]")
        with OfflineBrowserSession() as session:
            page = session.open_file(BILLCRAFT_HTML)
            page.on("dialog", lambda d: d.accept())

            set_input_value(page, CLIENT_NAME_PATTERNS, "Roundtrip Alpha", exclude_select=True, required=True, req_tag="[F11]")
            click_action(page, [r"lưu vào lịch sử|lưu hóa đơn|save\s*invoice|\blưu\b|\bsave\b"], required=True, req_tag="[F11]")
            page.wait_for_timeout(100)

            click_action(page, [r"tạo mới|new\s*invoice|\+\s*new"], required=True, req_tag="[F11]")
            page.wait_for_timeout(100)
            set_input_value(page, CLIENT_NAME_PATTERNS, "Roundtrip Beta", exclude_select=True, required=True, req_tag="[F11]")
            click_action(page, [r"lưu vào lịch sử|lưu hóa đơn|save\s*invoice|\blưu\b|\bsave\b"], required=True, req_tag="[F11]")
            page.wait_for_timeout(100)

            backup_path, backup_text = trigger_download(
                page, [r"xuất\s*json|export\s*json|backup|sao lưu"], encoding="utf-8", req_tag="[F11] JSON backup"
            )
            json.loads(backup_text)

            # Clear localStorage & reload
            page.evaluate("() => localStorage.clear()")
            page.reload(wait_until="load")
            page.wait_for_timeout(120)

            imp = _find_json_file_input(page)
            self.assertIsNotNone(imp, "[F11] Missing JSON import input")
            imp.set_input_files(str(backup_path))
            page.wait_for_timeout(180)
            # Handle in-app JSON import confirmation modal (Merge / Replace / Confirm) if displayed
            click_dialog_action(page, IMPORT_CONFIRM_PATTERNS) or click_action(page, IMPORT_CONFIRM_PATTERNS)
            page.wait_for_timeout(180)

            restored = page.locator("body").inner_text()
            self.assertIn("Roundtrip Alpha", restored, "[F11] JSON restore lost Invoice #1")
            self.assertIn("Roundtrip Beta", restored, "[F11] JSON restore lost Invoice #2")
            session.assert_no_page_errors("[F11] JSON backup roundtrip")


if __name__ == "__main__":
    unittest.main()
