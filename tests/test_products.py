"""Comprehensive unit, JS-core, OOXML, and release packager tests for Milestone 2 (F11–F15).

Runs strictly with Python 3.12 stdlib + Node (v22+) and NEVER writes artifacts
to the repository `dist/` directory (all output tests use tempfile.TemporaryDirectory).
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile


REPO_ROOT = Path(__file__).resolve().parent.parent
PRODUCTS_DIR = REPO_ROOT / "products"
SCRIPTS_DIR = REPO_ROOT / "scripts"

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import build_releases  # noqa: E402


NS_MAIN = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
NS_REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"

BANNED_HOLDER_NAMES = ("Nguyen Duy", "NGUYEN DUY", "Viet Pham", "VIET PHAM")
BANNED_HYPE = ("guaranteed millionaire", "get rich overnight", "100% passive riches", "cam kết giàu nhanh")


def extract_scripts(html_path: Path) -> list[tuple[str, str]]:
    """Return list of (id_or_empty, js_body) for every inline <script> tag."""
    text = html_path.read_text(encoding="utf-8")
    out: list[tuple[str, str]] = []
    for m in re.finditer(r"<script([^>]*)>(.*?)</script>", text, re.S | re.I):
        attrs, body = m.group(1), m.group(2)
        id_m = re.search(r'id\s*=\s*["\']([^"\']+)["\']', attrs)
        out.append((id_m.group(1) if id_m else "", body))
    return out


def extract_script_by_id(html_path: Path, script_id: str) -> str:
    for sid, body in extract_scripts(html_path):
        if sid == script_id:
            return body
    raise AssertionError(f"<script id='{script_id}'> not found in {html_path}")


def assert_node_check_scripts(test_case: unittest.TestCase, html_path: Path) -> None:
    scripts = extract_scripts(html_path)
    test_case.assertGreaterEqual(len(scripts), 1, f"No <script> tags in {html_path}")
    for idx, (sid, code) in enumerate(scripts):
        res = subprocess.run(
            ["node", "--check"],
            input=code,
            capture_output=True,
            text=True,
            check=False,
        )
        test_case.assertEqual(
            res.returncode,
            0,
            f"node --check failed for {html_path.name} script #{idx} ({sid}):\n{res.stderr}",
        )


def run_node_script(js_code: str) -> str:
    res = subprocess.run(
        ["node", "-e", js_code],
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode != 0:
        raise AssertionError(f"Node execution failed (rc={res.returncode}):\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}")
    return res.stdout.strip()


def col_to_index(ref: str) -> int:
    letters = "".join(ch for ch in ref if ch.isalpha())
    idx = 0
    for ch in letters:
        idx = idx * 26 + (ord(ch.upper()) - 64)
    return idx


def read_xlsx_sheet_cells(xlsx_path: Path, sheet_name: str) -> dict[str, dict]:
    """Read all cells of `sheet_name` from an OOXML .xlsx file into {ref: {t, f, v, val}}."""
    with zipfile.ZipFile(xlsx_path, "r") as zf:
        sst: list[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            sst_root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in sst_root.findall(f"{NS_MAIN}si"):
                sst.append("".join(t.text or "" for t in si.iter(f"{NS_MAIN}t")))

        wb_root = ET.fromstring(zf.read("xl/workbook.xml"))
        rels_root = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
        rel_map = {el.attrib["Id"]: el.attrib["Target"] for el in rels_root}

        target = None
        for sh in wb_root.findall(f".//{NS_MAIN}sheet"):
            if sh.attrib.get("name") == sheet_name:
                rid = sh.attrib[f"{NS_REL}id"]
                target = "xl/" + rel_map[rid].lstrip("/")
                break
        if not target:
            raise KeyError(f"Sheet '{sheet_name}' not found in {xlsx_path}")

        sh_root = ET.fromstring(zf.read(target))
        cells: dict[str, dict] = {}
        for c in sh_root.findall(f".//{NS_MAIN}c"):
            ref = c.attrib["r"]
            t_attr = c.attrib.get("t", "")
            f_el = c.find(f"{NS_MAIN}f")
            v_el = c.find(f"{NS_MAIN}v")
            f_text = f_el.text if f_el is not None else None
            v_text = v_el.text if v_el is not None else None
            resolved = v_text
            if t_attr == "s" and v_text is not None:
                resolved = sst[int(v_text)]
            elif t_attr == "" and v_text is not None:
                try:
                    resolved = int(v_text) if re.fullmatch(r"-?\d+", v_text) else float(v_text)
                except ValueError:
                    resolved = v_text
            cells[ref] = {"t": t_attr, "f": f_text, "v": v_text, "val": resolved}
        return cells


# =============================================================================
# F11: BillCraft Pro v2.0
# =============================================================================

class TestBillCraftProF11(unittest.TestCase):
    HTML = PRODUCTS_DIR / "billcraft-pro" / "index.html"
    GUIDE = PRODUCTS_DIR / "billcraft-pro" / "USER_GUIDE.md"

    def test_files_shell_print_and_responsive_css(self) -> None:
        self.assertTrue(self.HTML.is_file())
        self.assertTrue(self.GUIDE.is_file())
        html = self.HTML.read_text(encoding="utf-8")
        guide = self.GUIDE.read_text(encoding="utf-8")

        self.assertGreater(len(html), 15000)
        self.assertTrue(html.startswith("<!DOCTYPE html>"))
        self.assertIn("</html>", html)
        self.assertIn("Tiếng Việt", guide)
        self.assertIn("English", guide)

        # Print & A4 CSS
        self.assertIn("@page", html)
        self.assertIn("size: A4", html)
        self.assertIn("margin: 12mm", html)
        self.assertIn("@media print", html)
        self.assertIn("print-color-adjust: exact", html)
        self.assertIn("-webkit-print-color-adjust: exact", html)
        self.assertIn("break-inside: avoid", html)

        # Mobile responsive .stats-bar
        self.assertRegex(html, r"@media\s*\(max-width:\s*640px\)[\s\S]*?\.stats-bar")

        # Key v2.0 features present
        for token in (
            "logoUploadInput",
            "clientBookSelect",
            "vietqrMemo",
            "qrMode",
            "sigEnabled",
            "confirmModal",
            "URL.revokeObjectURL",
            "billcraft_pro_v2_prefs",
            "billcraft_pro_v2_counters",
        ):
            self.assertIn(token, html)

        # Nested <input type="file"> inside <label> must use sibling <span data-i18n>
        self.assertRegex(html, r'<span data-i18n="btnRestore">[^<]+</span>\s*<input type="file" id="importJsonInput"')
        self.assertRegex(html, r'<span data-i18n="btnUploadLogo">[^<]+</span>\s*<input type="file" id="logoUploadInput"')

        # Zero external CDN script/CSS links & zero hardcoded personal account
        self.assertNotRegex(html, r"<(?:script|link)[^>]+https?://")
        self.assertNotIn("0343814123", html)
        self.assertNotIn("0343814123", guide)

    def test_js_syntax_node_check(self) -> None:
        assert_node_check_scripts(self, self.HTML)

    def test_en_i18n_complete_zero_vn_leaks(self) -> None:
        html = self.HTML.read_text(encoding="utf-8")
        for btn_id in ("btnNew", "btnSave", "btnExportCsv", "btnBackup", "btnPrint", "btnAddItem"):
            self.assertRegex(html, rf'id="{btn_id}"[^>]*data-i18n=|data-i18n=[^>]*id="{btn_id}"')

        core_js = extract_script_by_id(self.HTML, "billcraft-core")
        out = run_node_script(
            core_js
            + r"""
            const assert = require("assert");
            const viKeys = Object.keys(BillCraftCore.I18N.vi).sort();
            const enKeys = Object.keys(BillCraftCore.I18N.en).sort();
            assert.deepStrictEqual(viKeys, enKeys);
            const vnRe = /[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđÀÁẠẢÃÂẦẤẬẨẪĂẰẮẶẲẴÈÉẸẺẼÊỀẾỆỂỄÌÍỊỈĨÒÓỌỎÕÔỒỐỘỔỖƠỜỚỢỞỠÙÚỤỦŨƯỪỨỰỬỮỲÝỴỶỸĐ]/;
            const enDump = JSON.stringify(BillCraftCore.I18N.en);
            assert.strictEqual(vnRe.test(enDump), false, "VN diacritic leaked into I18N.en");
            for (const banned of ["Tạo mới", "Lưu vào lịch sử", "Xuất CSV", "Sao lưu JSON", "In / Lưu PDF", "Thêm dòng", "Khôi phục JSON", "STK:", "không hợp lệ"]) {
              assert.strictEqual(enDump.includes(banned), false, "Leaked VN phrase: " + banned);
            }
            console.log("OK");
            """
        )
        self.assertEqual(out, "OK")

    def test_docno_dynamic_year_prefixes_monotonic_and_currency_stats(self) -> None:
        core_js = extract_script_by_id(self.HTML, "billcraft-core")
        out = run_node_script(
            core_js
            + r"""
            const assert = require("assert");
            const C = BillCraftCore;

            // Prefix & dynamic year tests
            assert.strictEqual(C.generateNextDocNo("INVOICE", [], {}, 2026).docNo, "INV-2026-001");
            assert.strictEqual(C.generateNextDocNo("QUOTATION", [], {}, 2027).docNo, "QUO-2027-001");
            assert.strictEqual(C.generateNextDocNo("RECEIPT", [], {}, 2027).docNo, "REC-2027-001");

            // Non-collision across delete of first, middle, or highest record
            let records = [{docNo: "INV-2026-001"}, {docNo: "INV-2026-002"}, {docNo: "INV-2026-003"}];
            let counters = C.syncCountersWithRecords(records, {});
            assert.strictEqual(counters["INV-2026"], 3);

            // Delete INV-2026-001 and INV-2026-003
            records = [{docNo: "INV-2026-002"}];
            const next = C.generateNextDocNo("INVOICE", records, counters, 2026);
            assert.strictEqual(next.docNo, "INV-2026-004");
            assert.strictEqual(next.nextSeq, 4);

            // Currency-consistent stats summary
            const statsVnd = C.computeCurrencyStats([
              {currency: "VND", docStatus: "paid", grandTotal: 2000000},
              {currency: "VND", docStatus: "unpaid", grandTotal: 500000},
              {currency: "USD", docStatus: "paid", grandTotal: 150}
            ], "VND");
            assert.strictEqual(statsVnd.paidSum, 2000000);
            assert.strictEqual(statsVnd.pendingSum, 500000);
            assert.strictEqual(statsVnd.currencyCount, 2);
            assert.strictEqual(statsVnd.totalCount, 3);
            console.log("OK");
            """
        )
        self.assertEqual(out, "OK")

    def test_emvco_vietqr_tlv_crc16_and_banks(self) -> None:
        html = self.HTML.read_text(encoding="utf-8")
        select_m = re.search(r'<select id="bankCode">([\s\S]*?)</select>', html)
        self.assertIsNotNone(select_m)
        bank_codes = [v for v in re.findall(r'<option value="([^"]*)"', select_m.group(1)) if v]
        self.assertGreaterEqual(len(bank_codes), 20)

        core_js = extract_script_by_id(self.HTML, "billcraft-core")
        out = run_node_script(
            core_js
            + f"""
            const assert = require("assert");
            const C = BillCraftCore;
            for (const code of {json.dumps(bank_codes)}) {{
              assert(C.NAPAS_BANKS[code], "Missing NAPAS_BANKS entry: " + code);
              assert(/^\\d{{6}}$/.test(C.NAPAS_BANKS[code].bin), "Invalid BIN for " + code);
            }}
            assert.strictEqual(C.crc16CcittFalse("123456789"), "29B1");

            const v1 = C.buildVietQrPayload({{bankCode:"MB", accountNo:"0000123456", amount:2000000, memo:"INV-2026-001"}});
            assert.strictEqual(v1, "00020101021238540010A00000072701240006970422011000001234560208QRIBFTTA5303704540720000005802VN62160812INV-2026-0016304C1D2");

            const v2 = C.buildVietQrPayload({{bankCode:"VCB", accountNo:"1234567890", amount:0, memo:""}});
            assert.strictEqual(v2, "00020101021138540010A00000072701240006970436011012345678900208QRIBFTTA53037045802VN6304BE57");

            const v3 = C.buildVietQrPayload({{bankCode:"TCB", accountNo:"19036123456789", amount:1500000, memo:"Thanh toán HĐ Đợt 1!"}});
            assert.strictEqual(v3, "00020101021238580010A000000727012800069704070114190361234567890208QRIBFTTA5303704540715000005802VN62230819Thanh toan HD Dot 16304B5A5");
            console.log("OK");
            """
        )
        self.assertEqual(out, "OK")

    def test_pure_js_qr_matrix_iso18004_and_roundtrip_decode(self) -> None:
        core_js = extract_script_by_id(self.HTML, "billcraft-core")
        out = run_node_script(
            core_js
            + r"""
            const assert = require("assert");
            const C = BillCraftCore;
            const tableC1 = [0x5412, 0x5125, 0x5E7C, 0x5B4B, 0x45F9, 0x40CE, 0x4F97, 0x4AA0];
            const tableD1 = {7:0x07C94, 8:0x085BC, 9:0x09A99, 10:0x0A4D3, 11:0x0BBF6, 12:0x0C762, 13:0x0D847, 14:0x0E60D, 15:0x0F928};

            function verifyQr(text, expectedVersion) {
              const qr = C.encodeQrMatrix(text);
              const { version, size, mask, modules } = qr;
              assert.strictEqual(version, expectedVersion);
              assert.strictEqual(size, 21 + 4 * (version - 1));
              assert.strictEqual(modules.length, size);
              assert.strictEqual(modules[size - 8][8], 1);

              // Check all 3 finder patterns (7x7)
              for (const [r0, c0] of [[0,0],[0,size-7],[size-7,0]]) {
                for (let dr = 0; dr < 7; dr++) {
                  for (let dc = 0; dc < 7; dc++) {
                    const exp = (dr === 0 || dr === 6 || dc === 0 || dc === 6 || (dr >= 2 && dr <= 4 && dc >= 2 && dc <= 4)) ? 1 : 0;
                    assert.strictEqual(modules[r0 + dr][c0 + dc], exp);
                  }
                }
              }
              // Check alternating timing patterns
              for (let i = 8; i <= size - 9; i++) {
                assert.strictEqual(modules[6][i], i % 2 === 0 ? 1 : 0);
                assert.strictEqual(modules[i][6], i % 2 === 0 ? 1 : 0);
              }
              // Check both format info BCH copies
              let f1 = 0;
              for (let k = 14; k >= 9; k--) f1 = (f1 << 1) | modules[8][14 - k];
              f1 = (f1 << 1) | modules[8][7];
              f1 = (f1 << 1) | modules[8][8];
              f1 = (f1 << 1) | modules[7][8];
              for (let k = 5; k >= 0; k--) f1 = (f1 << 1) | modules[k][8];
              let f2 = 0;
              for (let k = 14; k >= 8; k--) f2 = (f2 << 1) | modules[size - 1 - (14 - k)][8];
              for (let k = 7; k >= 0; k--) f2 = (f2 << 1) | modules[8][size - 1 - k];
              assert.strictEqual(f1, tableC1[mask]);
              assert.strictEqual(f2, tableC1[mask]);

              // Check both version info BCH copies for V >= 7
              if (version >= 7) {
                let vb1 = 0, vb2 = 0;
                for (let i = 17; i >= 0; i--) {
                  const a = Math.floor(i / 3), b = size - 11 + (i % 3);
                  vb1 = (vb1 << 1) | modules[a][b];
                  vb2 = (vb2 << 1) | modules[b][a];
                }
                assert.strictEqual(vb1, tableD1[version]);
                assert.strictEqual(vb2, tableD1[version]);
              }

              // Unmask, de-interleave, verify zero RS syndrome on EVERY block, and round-trip decode payload
              const isFunc = Array.from({length: size}, () => new Uint8Array(size));
              const mark = (r, c) => { if (r>=0&&r<size&&c>=0&&c<size) isFunc[r][c] = 1; };
              for (const [r0, c0] of [[0,0],[0,size-7],[size-7,0]]) {
                for (let dr=-1; dr<=7; dr++) for (let dc=-1; dc<=7; dc++) mark(r0+dr, c0+dc);
              }
              for (let i=8; i<=size-9; i++) { mark(6,i); mark(i,6); }
              for (const ar of ALIGN_POS[version]) for (const ac of ALIGN_POS[version]) {
                if ((ar<=8&&ac<=8)||(ar<=8&&ac>=size-9)||(ar>=size-9&&ac<=8)) continue;
                for (let dr=-2; dr<=2; dr++) for (let dc=-2; dc<=2; dc++) mark(ar+dr, ac+dc);
              }
              mark(size-8, 8);
              for (let i=0; i<=8; i++) { mark(8,i); mark(i,8); }
              for (let i=0; i<8; i++) mark(8, size-1-i);
              for (let i=0; i<7; i++) mark(size-1-i, 8);
              if (version >= 7) {
                for (let i=0; i<18; i++) { const a=Math.floor(i/3), b=size-11+(i%3); mark(a,b); mark(b,a); }
              }
              const [totalCw, ecPerBlock, numBlocks] = QR_VER_M[version];
              const rawBits = [];
              let up = true;
              for (let col = size - 1; col >= 1; col -= 2) {
                if (col === 6) col = 5;
                for (let step = 0; step < size; step++) {
                  const r = up ? size - 1 - step : step;
                  for (let dx = 0; dx < 2; dx++) {
                    const c = col - dx;
                    if (!isFunc[r][c]) rawBits.push(qrMaskCondition(mask, r, c) ? (modules[r][c] ^ 1) : modules[r][c]);
                  }
                }
                up = !up;
              }
              const cws = new Uint8Array(totalCw);
              for (let i = 0; i < totalCw; i++) {
                let v = 0;
                for (let b = 0; b < 8; b++) v = (v << 1) | rawBits[i * 8 + b];
                cws[i] = v;
              }
              const g2 = totalCw % numBlocks, g1 = numBlocks - g2;
              const g1Len = Math.floor(totalCw / numBlocks) - ecPerBlock;
              const dBlocks = Array.from({length: numBlocks}, (_, b) => new Uint8Array(b < g1 ? g1Len : g1Len + 1));
              const eBlocks = Array.from({length: numBlocks}, () => new Uint8Array(ecPerBlock));
              let idx = 0;
              for (let col = 0; col <= g1Len; col++) for (let b = 0; b < numBlocks; b++) if (col < dBlocks[b].length) dBlocks[b][col] = cws[idx++];
              for (let col = 0; col < ecPerBlock; col++) for (let b = 0; b < numBlocks; b++) eBlocks[b][col] = cws[idx++];
              for (let b = 0; b < numBlocks; b++) {
                const full = new Uint8Array([...dBlocks[b], ...eBlocks[b]]);
                for (let r = 0; r < ecPerBlock; r++) {
                  let syn = 0;
                  for (let k = 0; k < full.length; k++) syn = gfMul(syn, GF_EXP[r]) ^ full[k];
                  assert.strictEqual(syn, 0);
                }
              }
              const dBits = [];
              for (const blk of dBlocks) for (const byte of blk) for (let b = 7; b >= 0; b--) dBits.push((byte >>> b) & 1);
              const rb = (pos, len) => { let v = 0; for (let i=0; i<len; i++) v = (v<<1)|dBits[pos+i]; return v; };
              assert.strictEqual(rb(0, 4), 0b0100);
              const ccLen = version < 10 ? 8 : 16;
              const byteLen = rb(4, ccLen);
              const outBytes = [];
              for (let i = 0; i < byteLen; i++) outBytes.push(rb(4 + ccLen + i * 8, 8));
              assert.strictEqual(new TextDecoder().decode(new Uint8Array(outBytes)), text);

              // Verify crisp vector SVG with quiet zone 4
              const svg = C.renderQrSvg(qr, 4);
              const dim = size + 8;
              assert(svg.includes(`viewBox="0 0 ${dim} ${dim}"`));
              assert(svg.includes('<path d="M'));
            }

            const v1 = C.buildVietQrPayload({bankCode:"MB", accountNo:"0000123456", amount:2000000, memo:"INV-2026-001"});
            const v2 = C.buildVietQrPayload({bankCode:"VCB", accountNo:"1234567890", amount:0, memo:""});
            const v3 = C.buildVietQrPayload({bankCode:"TCB", accountNo:"19036123456789", amount:1500000, memo:"Thanh toán HĐ Đợt 1!"});
            verifyQr("HELLO-V1", 1);
            verifyQr(v2, 6);
            verifyQr(v1, 7);
            verifyQr(v3, 8);
            verifyQr("X".repeat(190), 10);
            verifyQr("Y".repeat(400), 15);
            console.log("OK");
            """
        )
        self.assertEqual(out, "OK")

    def test_rfc4180_csv_and_backup_merge_validation(self) -> None:
        core_js = extract_script_by_id(self.HTML, "billcraft-core")
        out = run_node_script(
            core_js
            + r'''
            const assert = require("assert");
            const C = BillCraftCore;
            const csv = C.buildRecordsCsv([
              {docNo: 'INV,"2026",01', docType: "INVOICE", clientName: 'ACME, "VN"\nCorp', issueDate: "2026-11-29", dueDate: "2026-12-05", docStatus: "paid", currency: "VND", grandTotal: 1500000, vietqrMemo: 'Memo, "A"'}
            ]);
            assert(csv.startsWith("\uFEFF"));
            assert(csv.includes("\r\n"));
            assert(csv.includes('"INV,""2026"",01"'));
            assert(csv.includes('"ACME, ""VN""\nCorp"'));
            assert(csv.includes('"Memo, ""A"""'));

            assert.strictEqual(C.validateBackupPayload({}).valid, false);
            assert.strictEqual(C.validateBackupPayload({records: [null]}).valid, false);
            assert.strictEqual(C.validateBackupPayload({records: [{docNo: "INV-2026-001"}]}).valid, true);

            const merged = C.mergeRecords(
              [{docNo: "INV-2026-001", grandTotal: 100}, {docNo: "INV-2026-002", grandTotal: 200}],
              [{docNo: "INV-2026-001", grandTotal: 999}, {docNo: "INV-2026-003", grandTotal: 300}]
            );
            assert.strictEqual(merged.length, 3);
            assert.strictEqual(merged.find((r) => r.docNo === "INV-2026-001").grandTotal, 999);
            assert.strictEqual(merged.find((r) => r.docNo === "INV-2026-002").grandTotal, 200);
            console.log("OK");
            '''
        )
        self.assertEqual(out, "OK")

    def test_r2_remediation_d1_to_d4_security_merge_qr_bounds_and_utf8_crc(self) -> None:
        html = self.HTML.read_text(encoding="utf-8")
        # D1: verify zero raw uncoerced item.qty / item.price / it.qty interpolation in HTML templates
        self.assertNotIn('value="${item.qty}"', html)
        self.assertNotIn('value="${item.price}"', html)
        self.assertNotIn('<td class="num">${it.qty}</td>', html)
        # D3: verify QR preview wraps renderQrSvg in try/catch
        self.assertRegex(html, r"try\s*\{\s*qrSvg\s*=\s*C\.renderQrSvg\(payload,\s*4\);\s*\}\s*catch")
        # D4: verify sample items swap & unconditional discount/tax label updates
        self.assertIn("SAMPLE_ITEM_PAIRS", html)

        core_js = extract_script_by_id(self.HTML, "billcraft-core")
        out = run_node_script(
            core_js
            + r'''
            const assert = require("assert");
            const C = BillCraftCore;

            // D1: Stored XSS payloads in numeric fields are sanitized on validateBackupPayload
            const xssPayload = {
              records: [{
                docNo: "  INV-2026-777  ",
                docType: "INVOICE",
                currency: "VND",
                discountPct: '10"><img src=x onerror=alert(1)>',
                taxPct: Infinity,
                grandTotal: "NaN",
                items: [{
                  desc: "Normal Item",
                  qty: '1"><img src=x onerror="window.__XSS=1">',
                  price: '100"><script>alert(1)</script>'
                }]
              }],
              clients: [{ name: "ACME Corp" }],
              counters: { "INV-2026": -9 }
            };
            const checked = C.validateBackupPayload(xssPayload);
            assert.strictEqual(checked.valid, true);
            assert.strictEqual(checked.records[0].docNo, "INV-2026-777");
            assert.strictEqual(checked.records[0].items[0].qty, 0);
            assert.strictEqual(checked.records[0].items[0].price, 0);
            assert.strictEqual(checked.records[0].discountPct, 0);
            assert.strictEqual(checked.records[0].taxPct, 0);
            assert.strictEqual(checked.records[0].grandTotal, 0);
            assert.strictEqual(checked.counters["INV-2026"], 0);
            // D2: deterministic fallback client id when missing
            assert(typeof checked.clients[0].id === "string" && checked.clients[0].id.startsWith("cli_"));

            // D2: mergeRecords deduplicates incoming duplicates & skips empty/invalid docNo
            const dedup = C.mergeRecords([], [
              { docNo: "INV-2026-010", clientName: "First" },
              { docNo: "INV-2026-010", clientName: "Second" }
            ]);
            assert.strictEqual(dedup.length, 1);
            assert.strictEqual(dedup[0].clientName, "Second");

            const filtered = C.mergeRecords(null, [null, { docNo: "" }, { docNo: "   " }, { docNo: "INV-2026-001" }]);
            assert.strictEqual(filtered.length, 1);
            assert.strictEqual(filtered[0].docNo, "INV-2026-001");
            assert.deepStrictEqual(C.mergeRecords({}, "bad"), []);

            const mergedClients = C.mergeClients({}, [{ name: "ACME" }, { name: "acme", info: "Updated" }]);
            assert.strictEqual(mergedClients.length, 1);
            assert(mergedClients[0].id.startsWith("cli_"));
            assert.strictEqual(mergedClients[0].info, "Updated");

            // D3: EMVCo TLV bounds, long accountNo cap <=32, and 1e21 scientific notation guard
            assert.strictEqual(C.tlv("08", "A".repeat(150)).slice(0, 4), "0899");
            assert.strictEqual(C.tlv("08", "A".repeat(150)).length, 103);

            const longAcctPayload = C.buildVietQrPayload({ bankCode: "MB", accountNo: "1".repeat(420), amount: 50000, memo: "OVERFLOW ACCT" });
            assert(longAcctPayload.length > 0 && longAcctPayload.length < 300);
            // Parse top-level TLVs to prove strict 2-digit length framing and valid CRC16
            let pos = 0;
            const tags = {};
            while (pos < longAcctPayload.length) {
              const tag = longAcctPayload.slice(pos, pos + 2);
              const len = parseInt(longAcctPayload.slice(pos + 2, pos + 4), 10);
              assert(Number.isInteger(len) && len >= 0 && pos + 4 + len <= longAcctPayload.length, "Broken TLV at " + tag);
              tags[tag] = longAcctPayload.slice(pos + 4, pos + 4 + len);
              pos += 4 + len;
            }
            assert.strictEqual(tags["63"], C.crc16CcittFalse(longAcctPayload.slice(0, -4)));
            assert.strictEqual(tags["53"], "704");
            assert.strictEqual(tags["58"], "VN");
            // Ensure encodeQrMatrix does not throw on capped long account payload
            const qrLong = C.encodeQrMatrix(longAcctPayload);
            assert(qrLong.version >= 1 && qrLong.version <= 15);

            const sciPayload = C.buildVietQrPayload({ bankCode: "MB", accountNo: "0000123456", amount: 1e21, memo: "SCI" });
            assert.strictEqual(sciPayload.includes("e+"), false);
            assert.strictEqual(sciPayload.includes("5405"), false);
            assert(sciPayload.startsWith("000201010211"));
            assert.strictEqual(sciPayload.slice(-4), C.crc16CcittFalse(sciPayload.slice(0, -4)));

            const max13 = C.buildVietQrPayload({ bankCode: "MB", accountNo: "0000123456", amount: 9999999999999, memo: "MAX" });
            assert(max13.includes("54139999999999999"));

            // D4: generateNextDocNo non-array & negative/float/Infinity counter safety + UTF-8 CRC16
            assert.strictEqual(C.generateNextDocNo("INVOICE", {}, { "INV-2026": -5 }, 2026).docNo, "INV-2026-001");
            assert.strictEqual(C.generateNextDocNo("INVOICE", 123, { "INV-2026": 1.5 }, 2026).docNo, "INV-2026-002");
            assert.strictEqual(C.generateNextDocNo("INVOICE", [], { "INV-2026": Infinity }, 2026).docNo, "INV-2026-001");
            assert.deepStrictEqual(C.syncCountersWithRecords({}, { "INV-2026": -7, "QUO-2026": 2.9 }), { "INV-2026": 0, "QUO-2026": 2 });
            assert(C.buildRecordsCsv({}).startsWith("\uFEFFDocNo,"));
            assert.strictEqual(C.crc16CcittFalse("123456789"), "29B1");
            assert.strictEqual(C.crc16CcittFalse("Đặng"), "CF95");
            console.log("OK");
            '''
        )
        self.assertEqual(out, "OK")

    def test_r3_remediation_new2_new4_polish1_and_edge_cases(self) -> None:
        html = self.HTML.read_text(encoding="utf-8")
        # NEW-2: both Merge and Replace handlers wire C.mergeCountersMax (no unsafe spread overwrite)
        self.assertNotIn("{ ...loadCounters(), ...(checked.counters || {}) }", html)
        self.assertGreaterEqual(html.count("C.mergeCountersMax("), 4)
        # POLISH-1: both #pvDiscountLabel and #pvTaxLabel use clamped percentages
        self.assertIn("clampedDiscountPct", html)
        self.assertIn("clampedTaxPct", html)

        core_js = extract_script_by_id(self.HTML, "billcraft-core")
        out = run_node_script(
            core_js
            + r'''
            const assert = require("assert");
            const C = BillCraftCore;

            // NEW-2: mergeCountersMax takes Math.max per valid prefix-year key & blocks prototype keys
            assert.deepStrictEqual(
              C.mergeCountersMax({ "INV-2026": 3, "QUO-2026": 1 }, { "INV-2026": 1, "QUO-2026": 4, "REC-2026": 2 }),
              { "INV-2026": 3, "QUO-2026": 4, "REC-2026": 2 }
            );
            const protoPayload = JSON.parse('{"__proto__":99,"constructor":88,"prototype":77,"toString":66,"INV-2026":2}');
            const mergedSafe = C.mergeCountersMax({ "INV-2026": 5 }, protoPayload);
            assert.deepStrictEqual(mergedSafe, { "INV-2026": 5 });
            assert.strictEqual(Object.prototype.hasOwnProperty.call(mergedSafe, "__proto__"), false);
            assert.strictEqual(Object.prototype.hasOwnProperty.call(mergedSafe, "constructor"), false);
            assert.strictEqual(Object.prototype.hasOwnProperty.call(mergedSafe, "prototype"), false);
            assert.strictEqual(Object.prototype.hasOwnProperty.call(mergedSafe, "toString"), false);
            assert.strictEqual(({}).polluted, undefined);

            assert.deepStrictEqual(C.mergeCountersMax(null, [1, 2]), {});
            assert.deepStrictEqual(
              C.mergeCountersMax({ "INV-2026": -7, "QUO-2026": 2.9 }, { "INV-2026": Infinity, "REC-2026": 1e30 }),
              { "INV-2026": 0, "QUO-2026": 2, "REC-2026": 999999999999 }
            );

            // NEW-4: prototype-safe lookups & allowlist clamping
            assert.strictEqual(C.formatMoney(1000, "toString"), "1,000.00");
            assert.strictEqual(C.formatMoney(1000, "constructor"), "1,000.00");
            assert.strictEqual(C.formatMoney(1000, "__proto__"), "1,000.00");
            assert.strictEqual(C.generateNextDocNo("toString", [], {}, 2026).docNo, "INV-2026-001");
            assert.strictEqual(C.buildVietQrPayload({ bankCode: "toString", accountNo: "123456", amount: 50000 }), "");

            const protoCheck = C.validateBackupPayload({
              records: [{
                docNo: "INV-2026-P",
                docType: "toString",
                currency: "toString",
                docStatus: "toString",
                bankCode: "toString",
                grandTotal: 1000
              }]
            });
            assert.strictEqual(protoCheck.valid, true);
            assert.strictEqual(protoCheck.records[0].docType, "INVOICE");
            assert.strictEqual(protoCheck.records[0].currency, "VND");
            assert.strictEqual(protoCheck.records[0].docStatus, "unpaid");
            assert.strictEqual(protoCheck.records[0].bankCode, "");

            // EDGE-1: validateBackupPayload deduplicates duplicate/padded docNo (exact Replace count parity)
            const dupBackup = C.validateBackupPayload({
              records: [
                { docNo: "INV-2026-001", clientName: "A" },
                { docNo: "  INV-2026-001  ", clientName: "B" }
              ],
              clients: [
                { name: "Acme", info: "Old" },
                { name: "ACME", info: "New" }
              ]
            });
            assert.strictEqual(dupBackup.valid, true);
            assert.strictEqual(dupBackup.records.length, 1);
            assert.strictEqual(dupBackup.records[0].clientName, "B");
            assert.strictEqual(dupBackup.records.length, C.mergeRecords([], dupBackup.records).length);
            assert.strictEqual(dupBackup.clients.length, 1);
            assert.strictEqual(dupBackup.clients[0].info, "New");

            // EDGE-2: hostile JSON object coercion {toString:"x", valueOf:"y"} never throws TypeError
            const badObj = JSON.parse('{"toString":"x","valueOf":"y"}');
            const hostileBackup = C.validateBackupPayload({
              records: [{
                docNo: "INV-2026-OBJ",
                clientName: badObj,
                items: [{ desc: badObj, qty: badObj, price: true }],
                grandTotal: badObj
              }],
              counters: { "INV-2026": badObj }
            });
            assert.strictEqual(hostileBackup.valid, true);
            assert.strictEqual(hostileBackup.records[0].clientName, "");
            assert.strictEqual(hostileBackup.records[0].items[0].desc, "");
            assert.strictEqual(hostileBackup.records[0].items[0].qty, 0);
            assert.strictEqual(hostileBackup.records[0].items[0].price, 0);
            assert.strictEqual(hostileBackup.counters["INV-2026"], 0);
            const hostileCsv = C.buildRecordsCsv([{ docNo: "INV-1", clientName: badObj, grandTotal: badObj }]);
            assert(hostileCsv.includes("INV-1,"));

            // EDGE-3: huge counter cap terminates immediately without scientific notation
            const hugeNext = C.generateNextDocNo("INVOICE", [{ docNo: "INV-2026-999999999999" }], { "INV-2026": 1e30 }, 2026);
            assert.strictEqual(hugeNext.docNo, "INV-2026-1000000000000");

            // EDGE-4: computeTotals overflow yields finite values (zero NaN)
            const ov = C.computeTotals({ items: [{ qty: 1e200, price: 1e200 }], discountPct: 0, taxPct: 0 });
            for (const k of ["subtotal", "discount", "tax", "grandTotal"]) {
              assert.strictEqual(Number.isFinite(ov[k]), true, "Non-finite " + k);
            }

            // EDGE-5: computeCurrencyStats ignores Infinity grandTotal poisoning
            const statsInf = C.computeCurrencyStats([
              { currency: "VND", docStatus: "paid", grandTotal: 500000 },
              { currency: "VND", docStatus: "paid", grandTotal: Infinity }
            ], "VND");
            assert.strictEqual(statsInf.paidSum, 500000);
            console.log("OK");
            '''
        )
        self.assertEqual(out, "OK")

    def test_r4_remediation_r3_c2_bad_obj_coercion_zero_throws(self) -> None:
        core_js = extract_script_by_id(self.HTML, "billcraft-core")
        out = run_node_script(
            core_js
            + r'''
            const assert = require("assert");
            const C = BillCraftCore;
            const BAD_OBJ = JSON.parse('{"toString":"x","valueOf":"y"}');

            // hasOwn rejects non-primitive keys without throwing
            assert.strictEqual(C.hasOwn({ VND: true }, BAD_OBJ), false);
            assert.strictEqual(C.hasOwn({ VND: true }, null), false);
            assert.strictEqual(C.hasOwn({ VND: true }, undefined), false);
            assert.strictEqual(C.hasOwn({ VND: true }, "VND"), true);

            // validateBackupPayload & mergeRecords handle BAD_OBJ in docType/currency/docStatus/bankCode
            const vb = C.validateBackupPayload({
              records: [{
                docNo: "INV-2026-BADOBJ",
                docType: BAD_OBJ,
                currency: BAD_OBJ,
                docStatus: BAD_OBJ,
                bankCode: BAD_OBJ,
                clientName: BAD_OBJ,
                grandTotal: BAD_OBJ
              }]
            });
            assert.strictEqual(vb.valid, true);
            assert.strictEqual(vb.records[0].docType, "INVOICE");
            assert.strictEqual(vb.records[0].currency, "VND");
            assert.strictEqual(vb.records[0].docStatus, "unpaid");
            assert.strictEqual(vb.records[0].bankCode, "");
            assert.strictEqual(vb.records[0].clientName, "");

            const mr = C.mergeRecords([], [{
              docNo: "INV-2026-BADOBJ",
              docType: BAD_OBJ,
              currency: BAD_OBJ,
              docStatus: BAD_OBJ
            }]);
            assert.strictEqual(mr.length, 1);
            assert.strictEqual(mr[0].currency, "VND");
            assert.strictEqual(mr[0].docStatus, "unpaid");

            // formatMoney, generateNextDocNo, encodeQrMatrix, renderQrSvg, tlv, buildVietQrPayload
            assert.strictEqual(C.formatMoney(1000, BAD_OBJ), "1,000.00");
            assert.strictEqual(C.formatMoney(BAD_OBJ, "VND"), "0 ₫");
            assert.strictEqual(C.generateNextDocNo(BAD_OBJ, [], {}, 2026).docNo, "INV-2026-001");

            const qr = C.encodeQrMatrix(BAD_OBJ);
            assert.strictEqual(qr.version, 1);
            assert.strictEqual(qr.size, 21);
            assert.strictEqual(C.renderQrSvg(BAD_OBJ), "");
            assert(C.renderQrSvg("OK", BAD_OBJ).startsWith("<svg"));
            assert.strictEqual(C.tlv(BAD_OBJ, BAD_OBJ), "00");
            assert.strictEqual(C.buildVietQrPayload({ bankCode: BAD_OBJ, bin: BAD_OBJ, accountNo: BAD_OBJ, amount: BAD_OBJ, memo: BAD_OBJ }), "");
            console.log("OK");
            '''
        )
        self.assertEqual(out, "OK")

    def test_t2_csv_formula_injection_neutralization_and_rfc4180(self) -> None:
        core_js = extract_script_by_id(self.HTML, "billcraft-core")
        raw_out = run_node_script(
            core_js
            + r'''
            const assert = require("assert");
            const C = globalThis.BillCraftCore;
            assert.strictEqual(C.escapeCsvCell, C.escapeCsvField);

            // All 6 OWASP CWE-1236 direct triggers
            assert.strictEqual(C.escapeCsvField("=CMD|'/C calc'!A0"), "'=CMD|'/C calc'!A0");
            assert.strictEqual(C.escapeCsvField("+1+1"), "'+1+1");
            assert.strictEqual(C.escapeCsvField("-2+3"), "'-2+3");
            assert.strictEqual(C.escapeCsvField("@SUM(A1:A10)"), "'@SUM(A1:A10)");
            assert.strictEqual(C.escapeCsvField("\t1+1"), "\"'\t1+1\"");
            assert.strictEqual(C.escapeCsvField("\r1+1"), "\"'\r1+1\"");

            // Leading whitespace, control chars, NBSP, and BOM evasion
            assert.strictEqual(C.escapeCsvField("  =CMD|'/C calc'!A0"), "'  =CMD|'/C calc'!A0");
            assert.strictEqual(C.escapeCsvField("\t+1"), "\"'\t+1\"");
            assert.strictEqual(C.escapeCsvField(" -2+3"), "' -2+3");
            assert.strictEqual(C.escapeCsvField("\n=1+1"), "\"'\n=1+1\"");
            assert.strictEqual(C.escapeCsvField(" \r\n=1+1"), "\"' \r\n=1+1\"");
            assert.strictEqual(C.escapeCsvField("\u00A0=HYPERLINK(\"https://example.com\")"), "\"'\u00A0=HYPERLINK(\"\"https://example.com\"\")\"");
            assert.strictEqual(C.escapeCsvField("\u0000=1+1"), "'\u0000=1+1");
            assert.strictEqual(C.escapeCsvField("\uFEFF=1+1"), "'\uFEFF=1+1");
            assert.strictEqual(C.escapeCsvField("  \tHello"), "\"'  \tHello\"");
            assert.strictEqual(C.escapeCsvField("  \rHello"), "\"'  \rHello\"");

            // Combined formula + comma + double-quote + newline RFC 4180 quoting
            assert.strictEqual(
              C.escapeCsvField('=CMD|\'/C calc\'!A0, "Quoted"'),
              "\"'=CMD|'/C calc'!A0, \"\"Quoted\"\"\""
            );
            assert.strictEqual(
              C.escapeCsvField('+SUM(A1:A2),\n"Line2"'),
              "\"'+SUM(A1:A2),\n\"\"Line2\"\"\""
            );

            // Finite JS numbers preserved cleanly (including negative and -0)
            assert.strictEqual(C.escapeCsvField(0), "0");
            assert.strictEqual(C.escapeCsvField(-0), "0");
            assert.strictEqual(C.escapeCsvField(1500000), "1500000");
            assert.strictEqual(C.escapeCsvField(123.45), "123.45");
            assert.strictEqual(C.escapeCsvField(-123.45), "-123.45");
            assert.strictEqual(C.escapeCsvField(-1584), "-1584");

            // Numeric-looking strings are NOT exempted
            assert.strictEqual(C.escapeCsvField("-1584"), "'-1584");
            assert.strictEqual(C.escapeCsvField("+84901234567"), "'+84901234567");

            // Non-finite numbers and hostile objects return "" without throwing
            const BAD_OBJ = JSON.parse('{"toString":"x","valueOf":"y"}');
            assert.strictEqual(C.escapeCsvField(NaN), "");
            assert.strictEqual(C.escapeCsvField(Infinity), "");
            assert.strictEqual(C.escapeCsvField(-Infinity), "");
            assert.strictEqual(C.escapeCsvField(BAD_OBJ), "");
            assert.strictEqual(C.escapeCsvField(null), "");
            assert.strictEqual(C.escapeCsvField(undefined), "");

            // Safe non-trigger strings remain untouched
            assert.strictEqual(C.escapeCsvField("ACME Corp"), "ACME Corp");
            assert.strictEqual(C.escapeCsvField("  Leading spaces safe"), "  Leading spaces safe");
            assert.strictEqual(C.escapeCsvField("hello\r\nworld"), '"hello\r\nworld"');
            assert.strictEqual(C.escapeCsvField('INV,"2026",01'), '"INV,""2026"",01"');
            assert.strictEqual(C.escapeCsvField("'90s Studio"), "'90s Studio");

            // Idempotency on already-neutralized string
            assert.strictEqual(C.escapeCsvField("'=CMD|'/C calc'!A0"), "'=CMD|'/C calc'!A0");

            const csvOut = C.buildRecordsCsv([
              {
                docNo: "=INV-01",
                docType: "+invoice",
                clientName: '=CMD|\'/C calc\'!A0, "Quoted"',
                issueDate: "-2026-11-29",
                dueDate: "@2026-12-05",
                docStatus: "\tunpaid",
                currency: "\rVND",
                grandTotal: 1500000,
                vietqrMemo: ""
              },
              {
                docNo: "  =INV-02",
                docType: "quote",
                clientName: "\u00A0+SUM(A1:A10)",
                issueDate: "2026-11-29",
                dueDate: "2026-12-05",
                docStatus: "paid",
                currency: "VND",
                grandTotal: 0,
                vietqrMemo: " -2+3"
              },
              {
                docNo: "\uFEFF@INV-03",
                docType: "receipt",
                clientName: "\u0000=1+1,\nLine2",
                issueDate: "2026-11-29",
                dueDate: "2026-12-05",
                docStatus: "paid",
                currency: "USD",
                grandTotal: 250000,
                vietqrMemo: "\t+MEMO"
              },
              {
                docNo: 'INV,"2026",04',
                docType: "invoice",
                clientName: 'ACME, "VN"\nCorp',
                issueDate: "2026-11-29",
                dueDate: "2026-12-05",
                docStatus: "paid",
                currency: "VND",
                grandTotal: 99000,
                vietqrMemo: "AIS BILLCRAFT"
              }
            ]);
            console.log(JSON.stringify({ csvOut }));
            '''
        )
        csv_out = json.loads(raw_out)["csvOut"]
        self.assertTrue(csv_out.startswith("\uFEFFDocNo,"))
        self.assertIn("\r\n", csv_out)

        rows = list(csv.reader(io.StringIO(csv_out.lstrip("\uFEFF"))))
        self.assertEqual(
            rows[0],
            ["DocNo", "Type", "Client", "IssueDate", "DueDate", "Status", "Currency", "GrandTotal", "VietQRMemo"],
        )
        self.assertEqual(len(rows), 5)
        trigger_re = re.compile(r"^[\s\x00-\x1f\ufeff]*[=+\-@\t\r]")
        for row in rows[1:]:
            self.assertEqual(len(row), 9)
            for cell in row:
                self.assertIsNone(
                    trigger_re.match(cell),
                    msg=f"Unescaped formula trigger in BillCraft CSV cell: {cell!r}",
                )

        self.assertEqual(rows[1][0], "'=INV-01")
        self.assertEqual(rows[1][2], '\'=CMD|\'/C calc\'!A0, "Quoted"')
        self.assertEqual(rows[1][7], "1500000")
        self.assertEqual(rows[1][8], "'=INV-01")  # fallback to docNo also neutralized
        self.assertEqual([r[7] for r in rows[1:]], ["1500000", "0", "250000", "99000"])
        self.assertEqual(rows[4][0], 'INV,"2026",04')
        self.assertEqual(rows[4][2], 'ACME, "VN"\nCorp')
        self.assertEqual(rows[4][8], "AIS BILLCRAFT")


# =============================================================================
# F12: Freelance Scope Shield Pro
# =============================================================================

class TestFreelanceScopeShieldProF12(unittest.TestCase):
    DIR = PRODUCTS_DIR / "freelance-scope-shield-kit"
    HTML = DIR / "index.html"
    GUIDE = DIR / "USER_GUIDE.md"
    TPL_VI = DIR / "templates" / "contract-vi.md"
    TPL_EN = DIR / "templates" / "contract-en.md"

    def test_files_templates_and_css_features(self) -> None:
        for p in (self.HTML, self.GUIDE, self.TPL_VI, self.TPL_EN):
            self.assertTrue(p.is_file(), f"Missing F12 file: {p}")

        html = self.HTML.read_text(encoding="utf-8")
        self.assertGreater(len(html), 15000)
        self.assertTrue(html.startswith("<!DOCTYPE html>"))
        self.assertIn("</html>", html)
        self.assertIn("@page", html)
        self.assertIn("size: A4", html)
        self.assertIn("print-color-adjust: exact", html)
        self.assertIn("-webkit-print-color-adjust: exact", html)
        self.assertRegex(html, r"@media\s*\(max-width:")
        self.assertIn("execCommand", html)
        self.assertIn("URL.revokeObjectURL", html)
        self.assertIn("localStorage", html)
        self.assertNotRegex(html, r"<(?:script|link)[^>]+https?://")
        self.assertNotIn("0343814123", html)

        vi_tpl = self.TPL_VI.read_text(encoding="utf-8")
        en_tpl = self.TPL_EN.read_text(encoding="utf-8")
        self.assertGreater(len(vi_tpl), 2500)
        self.assertGreater(len(en_tpl), 2500)
        for kw in ("Kill-Fee", "100%", "PHỤ LỤC A", "Change Order"):
            self.assertIn(kw, vi_tpl)
        for kw in ("Kill-Fee", "100%", "APPENDIX A", "Change Order"):
            self.assertIn(kw, en_tpl)
        self.assertNotIn("0343814123", vi_tpl)
        self.assertNotIn("0343814123", en_tpl)

    def test_js_syntax_node_check(self) -> None:
        assert_node_check_scripts(self, self.HTML)

    def test_milestone_split_validation_and_change_request_math(self) -> None:
        core_js = extract_script_by_id(self.HTML, "scopeshield-core")
        out = run_node_script(
            core_js
            + r"""
            const assert = require("assert");
            const C = ScopeShieldCore;

            const m1 = C.validateMilestones([{pct:40},{pct:30},{pct:30}], 10000000, "VND");
            assert.strictEqual(m1.isValid, true);
            assert.deepStrictEqual(m1.amounts, [4000000, 3000000, 3000000]);
            assert.strictEqual(m1.sumAmounts, 10000000);

            // Odd VND remainder reconciliation
            const mOdd = C.validateMilestones([{pct:33.33},{pct:33.33},{pct:33.34}], 10000001, "VND");
            assert.strictEqual(mOdd.isValid, true);
            assert.deepStrictEqual(mOdd.amounts, [3333000, 3333000, 3334001]);
            assert.strictEqual(mOdd.sumAmounts, 10000001);

            const mUnder = C.validateMilestones([{pct:40},{pct:30}], 10000000, "VND");
            assert.strictEqual(mUnder.isValid, false);
            assert.strictEqual(mUnder.deltaPct, -30);

            const mOver = C.validateMilestones([{pct:60},{pct:50}], 10000000, "VND");
            assert.strictEqual(mOver.isValid, false);
            assert.strictEqual(mOver.deltaPct, 10);

            // Change Request + UTC year rollover
            const cr = C.calculateChangeRequests(10000000, "2026-12-28", [
              {title:"API", type:"hourly", hours:5, rate:400000, extraDays:3, status:"approved"},
              {title:"Form", type:"fixed", fixedAmount:1500000, extraDays:2, status:"proposed"}
            ]);
            assert.strictEqual(cr.totalCrCost, 3500000);
            assert.strictEqual(cr.approvedCrCost, 2000000);
            assert.strictEqual(cr.proposedCrCost, 1500000);
            assert.strictEqual(cr.totalCrDays, 5);
            assert.strictEqual(cr.revisedTotal, 13500000);
            assert.strictEqual(cr.costIncreasePct, 35);
            assert.strictEqual(cr.revisedDeadlineIso, "2027-01-02");

            // Monotonic ID + Backup Merge
            const nid = C.nextProjectId([{projectId:"SOW-2026-001"}], 2026, 3);
            assert.strictEqual(nid.projectId, "SOW-2026-004");
            const vBad = C.validateBackupPayload('{"wrong":[]}');
            assert.strictEqual(vBad.ok, false);
            const mg = C.mergeProjects([{projectId:"SOW-2026-001", baseBudget:1},{projectId:"SOW-2026-002", baseBudget:2}], [{projectId:"SOW-2026-001", baseBudget:9},{projectId:"SOW-2026-003", baseBudget:3}], "merge");
            assert.strictEqual(mg.projects.length, 3);
            assert.strictEqual(mg.added, 1);
            assert.strictEqual(mg.updated, 1);
            console.log("OK");
            """
        )
        self.assertEqual(out, "OK")

    def test_bilingual_vi_en_and_markdown_output(self) -> None:
        core_js = extract_script_by_id(self.HTML, "scopeshield-core")
        out = run_node_script(
            core_js
            + r"""
            const assert = require("assert");
            const C = ScopeShieldCore;
            assert.deepStrictEqual(Object.keys(C.I18N.vi).sort(), Object.keys(C.I18N.en).sort());
            const vnRe = /[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđÀÁẠẢÃÂẦẤẬẨẪĂẰẮẶẲẴÈÉẸẺẼÊỀẾỆỂỄÌÍỊỈĨÒÓỌỎÕÔỒỐỘỔỖƠỜỚỢỞỠÙÚỤỦŨƯỪỨỰỬỮỲÝỴỶỸĐ]/;
            assert.strictEqual(vnRe.test(JSON.stringify(C.I18N.en)), false);

            const proj = {
              projectId: "SOW-2026-007",
              projectTitle: "Landing Page",
              currency: "USD",
              startDate: "2026-12-01",
              endDate: "2026-12-20",
              providerName: "Studio B",
              clientName: "Client A",
              baseBudget: 2000,
              hourlyRate: 60,
              revisionCap: 2,
              extraRevisionFee: 100,
              lateFeePctPerWeek: 2,
              killFeePct: 25,
              ipTransferMode: "strict_full_payment",
              deliverables: [{title: "UI", description: "Figma", acceptanceCriteria: "Signed"}],
              milestones: [{name: "Deposit", trigger: "Sign", pct: 50, dueDays: 2}, {name: "Final", trigger: "Done", pct: 50, dueDays: 5}],
              changeRequests: [{title: "Extra page", type: "fixed", fixedAmount: 400, extraDays: 3, status: "approved"}]
            };
            assert.strictEqual(C.computeProtectionScore(proj).score, 6);
            const mdVi = C.generateMarkdownAgreement(proj, "vi", true);
            const mdEn = C.generateMarkdownAgreement(proj, "en", true);
            const mdBi = C.generateMarkdownAgreement(proj, "bilingual", true);
            assert(mdVi.includes("THỎA THUẬN PHẠM VI") && mdVi.includes("PHỤ LỤC A"));
            assert(mdEn.includes("FREELANCE SERVICE & SCOPE") && mdEn.includes("APPENDIX A"));
            assert(mdBi.includes("THỎA THUẬN PHẠM VI") && mdBi.includes("FREELANCE SERVICE & SCOPE"));
            console.log("OK");
            """
        )
        self.assertEqual(out, "OK")

    def test_r2_remediation_d5_to_d9_xss_cr_rate_milestones_merge_calendar_i18n(self) -> None:
        html = self.HTML.read_text(encoding="utf-8")
        # D5: verify no raw uncoerced milestone/CR numeric interpolations remain
        self.assertNotIn('value="${m.pct}"', html)
        self.assertNotIn('value="${m.dueDays}"', html)
        self.assertNotIn('value="${qtyVal}"', html)
        self.assertNotIn('value="${cr.extraDays || 0}"', html)
        # D6: verify no frozen rate: 400000 on default or UI-created change requests
        self.assertNotIn("rate: 400000", html)
        self.assertNotIn('rate: parseFloat($("hourlyRate").value) || 400000', html)
        # D9: verify localized status helper & EN milestone naming
        self.assertIn("getStatusLabel", html)
        self.assertIn("Milestone ${n}", html)

        core_js = extract_script_by_id(self.HTML, "scopeshield-core")
        out = run_node_script(
            core_js
            + r'''
            const assert = require("assert");
            const C = ScopeShieldCore;

            // D5: Stored XSS numeric sanitization inside validateBackupPayload
            const xssBackup = {
              projects: [{
                projectId: "SOW-2026-999",
                status: 'draft"><img src=x onerror=alert(1)>',
                baseBudget: '1000"><img src=x>',
                milestones: [{
                  name: "Deposit",
                  pct: '100"><img src=x onerror=alert(1)>',
                  dueDays: '2"><img src=x onerror=alert(2)>'
                }],
                changeRequests: [{
                  title: "Extra",
                  type: "hourly",
                  hours: '5"><img src=x onerror=alert(3)>',
                  fixedAmount: '100"><img src=x>',
                  rate: '400"><img src=x>',
                  extraDays: '3"><img src=x onerror=alert(4)>'
                }]
              }]
            };
            const vXss = C.validateBackupPayload(xssBackup);
            assert.strictEqual(vXss.ok, true);
            const sp = vXss.projects[0];
            assert.strictEqual(sp.status, "draft");
            assert.strictEqual(sp.baseBudget, 0);
            assert.strictEqual(sp.milestones[0].pct, 0);
            assert.strictEqual(sp.milestones[0].dueDays, 0);
            assert.strictEqual(sp.changeRequests[0].hours, 0);
            assert.strictEqual(sp.changeRequests[0].fixedAmount, 0);
            assert.strictEqual(sp.changeRequests[0].rate, undefined);
            assert.strictEqual(sp.changeRequests[0].extraDays, 0);

            // D6: Dynamic hourly CR tracks defaultHourlyRate across currency switches (e.g., VND -> USD $60/hr)
            const dynCr = C.calculateChangeRequests(
              1500,
              "2026-12-20",
              [{ title: "Pricing Page", type: "hourly", hours: 5, extraDays: 2, status: "proposed" }],
              60,
              "USD"
            );
            assert.strictEqual(dynCr.totalCrCost, 300);
            assert.strictEqual(dynCr.revisedTotal, 1800);
            assert.strictEqual(dynCr.costIncreasePct, 20);
            // Explicit positive programmatic override still respected
            const overrideCr = C.calculateChangeRequests(
              1500,
              "2026-12-20",
              [{ title: "Specialist", type: "hourly", hours: 5, rate: 80, extraDays: 1, status: "approved" }],
              60,
              "USD"
            );
            assert.strictEqual(overrideCr.totalCrCost, 400);

            // D7: Reject negative, >100, and Infinity milestone percentages without negative payments or NaN
            for (const badMs of [
              [{ name: "A", pct: 150 }, { name: "B", pct: -50 }],
              [{ name: "A", pct: -50 }, { name: "B", pct: 150 }],
              [{ name: "A", pct: 120 }, { name: "B", pct: -20 }],
              [{ name: "A", pct: Infinity }, { name: "B", pct: 0 }]
            ]) {
              const res = C.validateMilestones(badMs, 10000000, "VND");
              assert.strictEqual(res.isValid, false);
              assert.strictEqual(res.hasInvalidPct, true);
              assert(Number.isFinite(res.totalPct) && Number.isFinite(res.deltaPct) && Number.isFinite(res.sumAmounts));
              assert(res.sumAmounts >= 0);
              for (const amt of res.amounts) {
                assert(Number.isFinite(amt) && amt >= 0, "Negative or non-finite milestone amount: " + amt);
              }
            }

            // D8: mergeProjects deduplicates incoming duplicates in both merge & replace modes & skips empty IDs
            const dupInc = [
              { projectId: "SOW-2026-009", projectTitle: "Version 1" },
              { projectId: "SOW-2026-009", projectTitle: "Version 2" },
              { projectId: "" },
              { projectId: "   " },
              null
            ];
            const mMerge = C.mergeProjects([], dupInc, "merge");
            assert.strictEqual(mMerge.projects.length, 1);
            assert.strictEqual(mMerge.projects[0].projectTitle, "Version 2");
            assert.strictEqual(mMerge.added, 1);

            const mReplace = C.mergeProjects([{ projectId: "SOW-2026-001" }], dupInc, "replace");
            assert.strictEqual(mReplace.projects.length, 1);
            assert.strictEqual(mReplace.projects[0].projectTitle, "Version 2");
            assert.strictEqual(mReplace.added, 1);
            assert.deepStrictEqual(C.mergeProjects({}, "bad", "merge").projects, []);

            // D9: addCalendarDaysIso rejects impossible calendar dates instead of silently overflowing
            assert.strictEqual(C.addCalendarDaysIso("2026-02-30", 1), "");
            assert.strictEqual(C.addCalendarDaysIso("2026-13-45", 0), "");
            assert.strictEqual(C.addCalendarDaysIso("2026-02-29", 1), "");
            assert.strictEqual(C.addCalendarDaysIso("2028-02-29", 1), "2028-03-01");
            assert.strictEqual(C.addCalendarDaysIso("2026-12-30", 5), "2027-01-04");
            console.log("OK");
            '''
        )
        self.assertEqual(out, "OK")

    def test_r3_remediation_new3_hamilton_new4_and_edge_cases(self) -> None:
        core_js = extract_script_by_id(self.HTML, "scopeshield-core")
        out = run_node_script(
            core_js
            + r'''
            const assert = require("assert");
            const C = ScopeShieldCore;

            // NEW-3: Exact integer minor-unit Hamilton monetary allocation across all required vectors
            const vectors = [
              [[40, 30, 30], 10000000, "VND", [4000000, 3000000, 3000000], 10000000],
              [[33.33, 33.33, 33.34], 10000001, "VND", [3333000, 3333000, 3334001], 10000001],
              [[33.33, 33.33, 33.34], 1000.01, "USD", [333.3, 333.3, 333.41], 1000.01],
              [[50, 50, 0], 100.01, "USD", [50, 50.01, 0], 100.01],
              [[50, 50, 0], 3, "VND", [1, 2, 0], 3],
              [[35, 35, 25, 5], 10, "VND", [3, 3, 3, 1], 10],
              [[100, 0, 0], 1, "VND", [1, 0, 0], 1],
              [[25, 25, 25, 25], 7777777, "VND", [1944444, 1944444, 1944444, 1944445], 7777777],
              [[50, 50, 0], 100.01, "EUR", [50, 50.01, 0], 100.01],
              [[50, 50, 0], 3, "JPY", [1, 2, 0], 3],
              [[0, 100, 0], 0.01, "USD", [0, 0.01, 0], 0.01],
              [[50, 50], 0, "VND", [0, 0], 0],
              [[100 / 3, 100 / 3, 100 / 3], 100, "VND", [33, 33, 34], 100]
            ];
            for (const [pcts, budget, cur, expAmounts, expSum] of vectors) {
              const res = C.validateMilestones(pcts.map((pct, i) => ({ name: "M" + i, pct })), budget, cur);
              assert.strictEqual(res.isValid, true, "Expected valid for " + JSON.stringify([pcts, budget, cur]));
              assert.strictEqual(res.hasInvalidPct, false);
              assert.deepStrictEqual(res.amounts, expAmounts);
              assert.strictEqual(res.sumAmounts, expSum);
              assert.strictEqual(res.sumAmounts, C.roundMoney(budget, cur));
              pcts.forEach((p, idx) => {
                assert(res.amounts[idx] >= 0);
                if (p === 0) assert.strictEqual(res.amounts[idx], 0);
              });
            }

            // NEW-3: Reject null/empty/boolean/array/Symbol milestone elements AND rounding-cheat totals
            const invalidCases = [
              [null, { pct: 100 }],
              [undefined, { pct: 100 }],
              [{}, { pct: 100 }],
              [{ pct: null }, { pct: 100 }],
              [{ pct: "" }, { pct: 100 }],
              [{ pct: "   " }, { pct: 100 }],
              [{ pct: false }, { pct: 100 }],
              [{ pct: true }, { pct: 99 }],
              [{ pct: [100] }],
              [{ pct: Symbol("s") }, { pct: 100 }],
              [[], { pct: 100 }],
              [123, { pct: 100 }]
            ];
            for (const bad of invalidCases) {
              const res = C.validateMilestones(bad, 1000, "USD");
              assert.strictEqual(res.isValid, false);
              assert.strictEqual(res.hasInvalidPct, true);
              for (const a of res.amounts) assert(Number.isFinite(a) && a >= 0);
            }
            const cheatOver = C.validateMilestones([{ pct: 50 }, { pct: 50.004 }], 1000, "USD");
            assert.strictEqual(cheatOver.isValid, false);
            assert.strictEqual(cheatOver.totalPct, 100.004);
            assert.strictEqual(cheatOver.deltaPct, 0.004);

            const cheatUnder = C.validateMilestones([{ pct: 50 }, { pct: 49.996 }], 1000, "USD");
            assert.strictEqual(cheatUnder.isValid, false);
            assert.strictEqual(cheatUnder.totalPct, 99.996);
            assert.strictEqual(cheatUnder.deltaPct, -0.004);

            // NEW-4: Prototype-lookup immunity in formatMoney & validateBackupPayload
            for (const protoCur of ["toString", "constructor", "__proto__", "valueOf"]) {
              const formatted = C.formatMoney(1000, protoCur);
              assert.strictEqual(formatted.includes("function"), false, "Prototype leaked: " + formatted);
            }
            assert.strictEqual(C.formatMoney(3, "JPY"), "¥3");
            const vProto = C.validateBackupPayload({
              projects: [{ projectId: "SOW-2026-P1", currency: "toString", ipTransferMode: "toString" }]
            });
            assert.strictEqual(vProto.ok, true);
            assert.strictEqual(vProto.projects[0].currency, "VND");
            assert.strictEqual(vProto.projects[0].ipTransferMode, "strict_full_payment");

            // EDGE-1: validateBackupPayload deduplicates incoming projectId (modal count === Replace count)
            const vDup = C.validateBackupPayload({
              projects: [
                { projectId: "SOW-2026-001", projectTitle: "A" },
                { projectId: "  SOW-2026-001  ", projectTitle: "B" }
              ]
            });
            assert.strictEqual(vDup.ok, true);
            assert.strictEqual(vDup.projects.length, 1);
            assert.strictEqual(vDup.projects[0].projectTitle, "B");
            assert.strictEqual(C.mergeProjects([], vDup.projects, "replace").projects.length, vDup.projects.length);

            // EDGE-2: Oversized sequence (2^53) never infinite-loops nextProjectId
            const safeNext = C.nextProjectId([{ projectId: "SOW-2026-9007199254740992" }], 2026, 0);
            assert.strictEqual(safeNext.projectId, "SOW-2026-001");

            // EDGE-3: Non-array deliverables does not throw in generateMarkdownAgreement & pipe escaping works
            const mdBadDel = C.generateMarkdownAgreement({
              projectId: "SOW-2026-009",
              deliverables: "not-an-array",
              milestones: [{ name: "M1|A", trigger: "Sign\nNow", pct: 100, dueDays: 3 }]
            }, "en");
            assert(mdBadDel.includes("M1\\|A"));
            assert(mdBadDel.includes("Sign Now"));

            // EDGE-4: computeProtectionScore rejects boolean / Infinity / clamped-invalid bypass
            const badScore = C.computeProtectionScore({
              milestones: [{ pct: 150 }, { pct: -50 }],
              revisionCap: true,
              hourlyRate: Infinity,
              lateFeePctPerWeek: true,
              killFeePct: Infinity,
              ipTransferMode: "strict_full_payment"
            });
            assert.strictEqual(badScore.checks.milestonesBalanced, false);
            assert.strictEqual(badScore.checks.depositHealthy, false);
            assert.strictEqual(badScore.checks.revisionCapSet, false);
            assert.strictEqual(badScore.checks.outOfScopeRateSet, false);
            assert.strictEqual(badScore.checks.lateAndKillFeeSet, false);
            assert.strictEqual(badScore.score, 1);

            // EDGE-5: calculateChangeRequests ignores boolean rate: true & addCalendarDaysIso ignores boolean extraDays
            const crBool = C.calculateChangeRequests(1000, "2026-12-01", [{ type: "hourly", hours: 5, rate: true }], 60, "USD");
            assert.strictEqual(crBool.totalCrCost, 300);
            assert.strictEqual(C.addCalendarDaysIso("2026-12-01", true), "2026-12-01");
            console.log("OK");
            '''
        )
        self.assertEqual(out, "OK")

    def test_r4_remediation_r3_c1_bad_obj_coercion_and_sanitize_project(self) -> None:
        core_js = extract_script_by_id(self.HTML, "scopeshield-core")
        out = run_node_script(
            core_js
            + r'''
            const assert = require("assert");
            const C = ScopeShieldCore;
            const BAD_OBJ = JSON.parse('{"toString":"x","valueOf":"y"}');

            // safeStr & primitive-key hasOwn guard
            assert.strictEqual(typeof C.safeStr, "function");
            assert.strictEqual(C.safeStr(BAD_OBJ, "fb"), "fb");
            assert.strictEqual(C.safeStr("ok"), "ok");
            assert.strictEqual(C.safeStr(42), "42");
            assert.strictEqual(C.hasOwn({ a: 1 }, BAD_OBJ), false);
            assert.strictEqual(C.hasOwn({ a: 1 }, null), false);
            assert.strictEqual(C.hasOwn({ a: 1 }, "a"), true);

            // validateBackupPayload coerces ALL project text fields & nested arrays cleanly
            const badBackup = {
              version: 2,
              projects: [{
                projectId: "SOW-2026-BRICK",
                projectTitle: BAD_OBJ,
                startDate: BAD_OBJ,
                endDate: BAD_OBJ,
                providerName: BAD_OBJ,
                providerContact: BAD_OBJ,
                clientName: BAD_OBJ,
                clientContact: BAD_OBJ,
                exclusions: BAD_OBJ,
                paymentInstructions: BAD_OBJ,
                savedAt: BAD_OBJ,
                currency: BAD_OBJ,
                status: BAD_OBJ,
                ipTransferMode: BAD_OBJ,
                baseBudget: 1000,
                deliverables: [{ title: BAD_OBJ, description: BAD_OBJ, acceptanceCriteria: BAD_OBJ }],
                milestones: [{ name: BAD_OBJ, trigger: BAD_OBJ, pct: 100, dueDays: BAD_OBJ }],
                changeRequests: [{ title: BAD_OBJ, type: "fixed", fixedAmount: 100, extraDays: BAD_OBJ }]
              }]
            };
            const vb = C.validateBackupPayload(badBackup);
            assert.strictEqual(vb.ok, true);
            assert.strictEqual(vb.projects.length, 1);
            const sp = vb.projects[0];
            for (const field of [
              "projectTitle", "startDate", "endDate",
              "providerName", "providerContact",
              "clientName", "clientContact",
              "exclusions", "paymentInstructions", "savedAt"
            ]) {
              assert.strictEqual(sp[field], "", "Expected empty coerced string for " + field);
            }
            assert.strictEqual(sp.deliverables[0].title, "");
            assert.strictEqual(sp.milestones[0].name, "");
            assert.strictEqual(sp.milestones[0].trigger, "");
            assert.strictEqual(sp.changeRequests[0].title, "");

            // Direct core calls with raw unsanitized BAD_OBJ never throw TypeError
            const rawHostile = {
              projectId: BAD_OBJ,
              projectTitle: BAD_OBJ,
              startDate: BAD_OBJ,
              endDate: BAD_OBJ,
              providerName: BAD_OBJ,
              providerContact: BAD_OBJ,
              clientName: BAD_OBJ,
              clientContact: BAD_OBJ,
              exclusions: BAD_OBJ,
              paymentInstructions: BAD_OBJ,
              currency: BAD_OBJ,
              baseBudget: BAD_OBJ,
              hourlyRate: BAD_OBJ,
              deliverables: [{ title: BAD_OBJ, description: BAD_OBJ, acceptanceCriteria: BAD_OBJ }],
              milestones: [{ name: BAD_OBJ, trigger: BAD_OBJ, pct: 100 }],
              changeRequests: [{ title: BAD_OBJ, type: "fixed", fixedAmount: 100 }]
            };
            const mdVi = C.generateMarkdownAgreement(rawHostile, "vi", true);
            const mdEn = C.generateMarkdownAgreement(rawHostile, "en", true);
            const coVi = C.generateChangeOrderMarkdown(rawHostile, "vi");
            const coEn = C.generateChangeOrderMarkdown(rawHostile, "en");
            assert(typeof mdVi === "string" && mdVi.includes("THỎA THUẬN PHẠM VI"));
            assert(typeof mdEn === "string" && mdEn.includes("FREELANCE SERVICE"));
            assert(typeof coVi === "string" && coVi.includes("PHỤ LỤC A"));
            assert(typeof coEn === "string" && coEn.includes("APPENDIX A"));

            const ms = C.validateMilestones([{ name: BAD_OBJ, trigger: BAD_OBJ, pct: 100 }], 1000, "USD");
            assert.strictEqual(ms.isValid, true);
            assert.strictEqual(ms.items[0].name, "");
            assert.strictEqual(ms.items[0].trigger, "");

            const cr = C.calculateChangeRequests(1000, "2026-12-01", [{ title: BAD_OBJ, type: "fixed", fixedAmount: 100 }], 50, "USD");
            assert.strictEqual(cr.totalCrCost, 100);
            assert.strictEqual(cr.items[0].title, "");
            console.log("OK");
            '''
        )
        self.assertEqual(out, "OK")


# =============================================================================
# F13: ShopMargin & HKD Tax Pro 2026
# =============================================================================

class TestShopMarginHkdTax2026F13(unittest.TestCase):
    HTML = PRODUCTS_DIR / "smallshop-profit-margin-calc" / "index.html"
    GUIDE = PRODUCTS_DIR / "smallshop-profit-margin-calc" / "USER_GUIDE.md"

    def test_files_disclaimer_presets_and_css(self) -> None:
        self.assertTrue(self.HTML.is_file())
        self.assertTrue(self.GUIDE.is_file())
        html = self.HTML.read_text(encoding="utf-8")
        guide = self.GUIDE.read_text(encoding="utf-8")

        self.assertGreater(len(html), 18000)
        self.assertTrue(html.startswith("<!DOCTYPE html>"))
        self.assertIn("</html>", html)
        self.assertIn("@page", html)
        self.assertIn("size: A4", html)
        self.assertIn("print-color-adjust: exact", html)
        self.assertIn("-webkit-print-color-adjust: exact", html)
        self.assertRegex(html, r"@media\s*\(max-width:")
        self.assertIn("localStorage", html)
        self.assertIn("URL.revokeObjectURL", html)
        self.assertNotRegex(html, r"<(?:script|link)[^>]+https?://")

        # Mandatory VI & EN legal disclaimer referencing thuedientu.gdt.gov.vn & eTax Mobile
        for doc in (html, guide):
            self.assertIn("thuedientu.gdt.gov.vn", doc)
            self.assertIn("eTax Mobile", doc)
            self.assertNotIn("0343814123", doc)

    def test_js_syntax_node_check(self) -> None:
        assert_node_check_scripts(self, self.HTML)

    def test_contract5_expected_profit_return_and_roas_vectors(self) -> None:
        core_js = extract_script_by_id(self.HTML, "shopmargin-core")
        out = run_node_script(
            core_js
            + r"""
            const assert = require("assert");
            const C = ShopMarginCore;
            const approx = (a, b, tol = 1e-3) => assert(Math.abs(a - b) <= tol, `${a} != ${b}`);

            assert.strictEqual(C.PRESETS_2026.length, 8);

            // Vector TV1
            const tv1 = C.calculateSku({price:250000, voucherShop:10000, cogs:90000, platformFeePct:21, fixedOrderFee:3000, taxWithholdPct:1.5, affiliatePct:5, packCost:7000, adsPerOrder:25000, returnRatePct:8, reverseShipCost:15000, damagedReturnPct:10});
            approx(tv1.expectedProfit, 40600);
            approx(tv1.profitBeforeAdsExpected, 65600);
            approx(tv1.breakEvenRoas, 3.658536585, 1e-4);

            // Vector TV2 (unprofitable before ads -> N/A)
            const tv2 = C.calculateSku({price:150000, voucherShop:10000, cogs:95000, platformFeePct:22, fixedOrderFee:3000, taxWithholdPct:1.5, affiliatePct:8, packCost:8000, adsPerOrder:30000, returnRatePct:15, reverseShipCost:20000, damagedReturnPct:20});
            approx(tv2.expectedProfit, -45635);
            approx(tv2.profitBeforeAdsExpected, -15635);
            assert.strictEqual(tv2.breakEvenRoas, null);
            assert.strictEqual(tv2.breakEvenRoasDisplay, "N/A");

            // Workbook Contract #5 Vectors 1, 2, 3
            const wb1 = C.calculateSku({price:299000, voucher_shop:10000, cogs:115000, platform_fee_pct:19, affiliate_pct:5, tax_withhold_pct:1.5, fixed_order_fee:3000, pack_cost:8000, ads_per_order:35000, return_rate_pct:8, reverse_ship_cost:18000, damaged_return_pct:10});
            approx(wb1.expectedProfit, 44160.6, 0.01);
            approx(wb1.breakEvenRoas, 3.65, 0.01);

            const wb2 = C.calculateSku({price:159000, voucher_shop:10000, cogs:80000, platform_fee_pct:22, affiliate_pct:6, tax_withhold_pct:1.5, fixed_order_fee:3000, pack_cost:8000, ads_per_order:40000, return_rate_pct:15, reverse_ship_cost:20000, damaged_return_pct:20});
            approx(wb2.expectedProfit, -34661.75, 0.01);
            approx(wb2.breakEvenRoas, 27.91, 0.01);

            const wb3 = C.calculateSku({price:100000, voucher_shop:5000, cogs:75000, platform_fee_pct:20, affiliate_pct:5, tax_withhold_pct:1.5, fixed_order_fee:3000, pack_cost:8000, ads_per_order:15000, return_rate_pct:10, reverse_ship_cost:15000, damaged_return_pct:20});
            approx(wb3.expectedProfit, -33357.5, 0.01);
            approx(wb3.profitBeforeAdsExpected, -18357.5, 0.01);
            assert.strictEqual(wb3.breakEvenRoas, null);
            console.log("OK");
            """
        )
        self.assertEqual(out, "OK")

    def test_reverse_price_solver_roundtrip_and_infeasible_guard(self) -> None:
        core_js = extract_script_by_id(self.HTML, "shopmargin-core")
        out = run_node_script(
            core_js
            + r"""
            const assert = require("assert");
            const C = ShopMarginCore;
            const base = {price:250000, voucherShop:10000, cogs:90000, platformFeePct:21, fixedOrderFee:3000, taxWithholdPct:1.5, affiliatePct:5, packCost:7000, adsPerOrder:25000, returnRatePct:8, reverseShipCost:15000, damagedReturnPct:10};

            for (const target of [0, 15, 25]) {
              const sNet = C.solveTargetPrice(base, target, "net_rev");
              assert.strictEqual(sNet.feasible, true);
              assert(Number.isFinite(sNet.requiredPrice) && sNet.requiredPrice > 0);
              const rt = C.calculateSku({...base, price: sNet.requiredPrice});
              assert(Math.abs(rt.marginOnNetRevPct - target) < 1e-5);

              const sPrice = C.solveTargetPrice(base, target, "price");
              assert.strictEqual(sPrice.feasible, true);
              const rt2 = C.calculateSku({...base, price: sPrice.requiredPrice});
              assert(Math.abs(rt2.marginOnPricePct - target) < 1e-5);
            }

            // Infeasible margin (> maxAchievableMarginPct = 66.7%) & 100% return rate
            for (const bad of [
              C.solveTargetPrice(base, 70, "net_rev"),
              C.solveTargetPrice(base, 85, "price"),
              C.solveTargetPrice({...base, returnRatePct: 100}, 10, "net_rev")
            ]) {
              assert.strictEqual(bad.feasible, false);
              assert.strictEqual(bad.requiredPrice, null);
            }
            console.log("OK");
            """
        )
        self.assertEqual(out, "OK")

    def test_2026_hkd_1ty_refund_30pct_cut_and_books(self) -> None:
        core_js = extract_script_by_id(self.HTML, "shopmargin-core")
        out = run_node_script(
            core_js
            + r"""
            const assert = require("assert");
            const C = ShopMarginCore;

            const r760 = C.calculateHkdTax2026({shopee:380e6, tiktok:220e6, fbZalo:100e6, offline:60e6});
            assert.strictEqual(r760.isExempt, true);
            assert.strictEqual(r760.mandatoryBook, "S1a-HKD");
            assert.strictEqual(r760.estimatedRefundableTax, 9000000);

            const r1B = C.calculateHkdTax2026({shopee:600e6, tiktok:400e6, fbZalo:0, offline:0});
            assert.strictEqual(r1B.isExempt, true);
            assert.strictEqual(r1B.mandatoryBook, "S1a-HKD");
            assert.strictEqual(r1B.estimatedRefundableTax, 15000000);

            const r12B_plat = C.calculateHkdTax2026({shopee:700e6, tiktok:500e6, fbZalo:0, offline:0});
            assert.strictEqual(r12B_plat.isExempt, false);
            assert.strictEqual(r12B_plat.mandatoryBook, "S2a-HKD");
            assert.strictEqual(r12B_plat.pitReduction30Eligible, true);
            assert.strictEqual(r12B_plat.estimatedTotalTax, 16200000);
            assert.strictEqual(r12B_plat.estimatedRefundableTax, 1800000);
            assert.strictEqual(r12B_plat.remainingTaxPayable, 0);

            const r15B = C.calculateHkdTax2026({shopee:700e6, tiktok:500e6, fbZalo:200e6, offline:100e6});
            assert.strictEqual(r15B.mandatoryBook, "S2a-HKD");
            assert.strictEqual(r15B.estimatedTotalTax, 20250000);
            assert.strictEqual(r15B.remainingTaxPayable, 2250000);

            const r45B = C.calculateHkdTax2026({shopee:2000e6, tiktok:1500e6, fbZalo:500e6, offline:500e6});
            assert.strictEqual(r45B.mandatoryBook, "S2b–S2e-HKD");
            assert.strictEqual(r45B.pitReduction30Eligible, true);

            const r12B = C.calculateHkdTax2026({shopee:6000e6, tiktok:4000e6, fbZalo:1000e6, offline:1000e6});
            assert.strictEqual(r12B.mandatoryBook, "S2b–S2e-HKD");
            assert.strictEqual(r12B.pitReduction30Eligible, false);
            assert.strictEqual(r12B.estimatedTotalTax, 180000000);
            console.log("OK");
            """
        )
        self.assertEqual(out, "OK")

    def test_2026_5_bracket_pit_luat_109_2025(self) -> None:
        core_js = extract_script_by_id(self.HTML, "shopmargin-core")
        out = run_node_script(
            core_js
            + r"""
            const assert = require("assert");
            const C = ShopMarginCore;
            const cases = [
              [{grossMonthly:15e6, dependents:0, mandatoryInsurance:0}, 0],
              [{grossMonthly:17e6, dependents:0, mandatoryInsurance:1785000}, 0],
              [{grossMonthly:20e6, dependents:0, mandatoryInsurance:2e6}, 125000],
              [{grossMonthly:25e6, dependents:0, mandatoryInsurance:2.5e6}, 350000],
              [{grossMonthly:45e6, dependents:1, mandatoryInsurance:3.5e6}, 1480000],
              [{grossMonthly:50e6, dependents:1, mandatoryInsurance:3.8e6}, 1950000],
              [{grossMonthly:70e6, dependents:1, mandatoryInsurance:4914000}, 5177200],
              [{grossMonthly:80e6, dependents:2, mandatoryInsurance:4.5e6}, 6020000],
              [{grossMonthly:100e6, dependents:0, mandatoryInsurance:4914000}, 14375800],
              [{grossMonthly:120.5e6, dependents:0, mandatoryInsurance:5e6}, 20500000],
              [{grossMonthly:150e6, dependents:0, mandatoryInsurance:5e6}, 30825000],
              [{grossMonthly:150e6, dependents:2, mandatoryInsurance:4914000}, 26515100]
            ];
            for (const [inp, expected] of cases) {
              assert.strictEqual(C.calculatePit2026(inp).monthlyTax, expected);
            }
            console.log("OK");
            """
        )
        self.assertEqual(out, "OK")

    def test_rfc4180_csv_roundtrip_and_i18n_parity(self) -> None:
        core_js = extract_script_by_id(self.HTML, "shopmargin-core")
        out = run_node_script(
            core_js
            + r"""
            const assert = require("assert");
            const C = ShopMarginCore;
            assert.deepStrictEqual(Object.keys(C.I18N.vi).sort(), Object.keys(C.I18N.en).sort());
            const vnRe = /[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđÀÁẠẢÃÂẦẤẬẨẪĂẰẮẶẲẴÈÉẸẺẼÊỀẾỆỂỄÌÍỊỈĨÒÓỌỎÕÔỒỐỘỔỖƠỜỚỢỞỠÙÚỤỦŨƯỪỨỰỬỮỲÝỴỶỸĐ]/;
            assert.strictEqual(vnRe.test(JSON.stringify(C.I18N.en)), false);

            const sample = [{
              skuCode: 'SKU,"X"',
              skuName: 'Áo thun "Cotton, 100%"\nSize L',
              platform: "Shopee",
              price: 250000, voucherShop: 10000, cogs: 90000,
              commissionPct: 12, paymentFeePct: 5, serviceFeePct: 4, platformFeePct: 21,
              affiliatePct: 5, taxWithholdPct: 1.5, fixedOrderFee: 3000,
              packCost: 7000, adsPerOrder: 25000, returnRatePct: 8,
              reverseShipCost: 15000, damagedReturnPct: 10, monthlyOrders: 55
            }];
            const csv = C.exportSkusToCsv(sample);
            assert(csv.startsWith("\uFEFF"));
            const parsed = C.importSkusFromCsv(csv);
            assert.strictEqual(parsed.length, 1);
            assert.strictEqual(parsed[0].skuCode, 'SKU,"X"');
            assert.strictEqual(parsed[0].skuName, 'Áo thun "Cotton, 100%"\nSize L');
            assert.strictEqual(parsed[0].monthlyOrders, 55);
            console.log("OK");
            """
        )
        self.assertEqual(out, "OK")

    def test_r2_remediation_d10_merge_replace_nan_platform_fee_csv_guard_i18n(self) -> None:
        html = self.HTML.read_text(encoding="utf-8")
        self.assertIn("DEFAULT_SKU_NAME_EN", html)
        self.assertIn('state.lang === "en" ? "Product" : "Sản phẩm"', html)
        self.assertIn("Báo cáo Tổng hợp A4", html)

        core_js = extract_script_by_id(self.HTML, "shopmargin-core")
        out = run_node_script(
            core_js
            + r'''
            const assert = require("assert");
            const C = ShopMarginCore;

            // D10: NaN platformFeePct falls back to commission + payment + service
            const norm = C.normalizeSkuInput({ commissionPct: 12, paymentFeePct: 5, serviceFeePct: 4, platformFeePct: NaN });
            assert.strictEqual(norm.platformFeePct, 21);
            const normZero = C.normalizeSkuInput({ commissionPct: 12, platformFeePct: 0 });
            assert.strictEqual(normZero.platformFeePct, 0);

            // D10: exportSkusToCsv non-array safety
            const emptyCsv = C.exportSkusToCsv({});
            assert(emptyCsv.startsWith("\uFEFFskuCode,"));

            // D10: mergeSkus deduplicates incoming duplicate skuCode in BOTH merge and replace modes and skips empty skuCode
            const dupSkus = [
              { skuCode: "SKU-A", skuName: "First", price: 100000 },
              { skuCode: "sku-a", skuName: "Second", price: 200000 },
              { skuCode: "", skuName: "NoCode", price: 50000 },
              { skuCode: "   ", price: 50000 }
            ];
            const rep = C.mergeSkus([{ skuCode: "OLD", price: 999 }], dupSkus, "replace");
            assert.strictEqual(rep.skus.length, 1);
            assert.strictEqual(rep.skus[0].price, 200000);

            const mrg = C.mergeSkus([], dupSkus, "merge");
            assert.strictEqual(mrg.skus.length, 1);
            assert.strictEqual(mrg.skus[0].price, 200000);
            console.log("OK");
            '''
        )
        self.assertEqual(out, "OK")

    def test_r3_remediation_new1_new4_and_edge_cases(self) -> None:
        core_js = extract_script_by_id(self.HTML, "shopmargin-core")
        out = run_node_script(
            core_js
            + r'''
            const assert = require("assert");
            const C = ShopMarginCore;

            // I18N includes toastRestoreEmpty in both locales
            assert(typeof C.I18N.vi.toastRestoreEmpty === "string" && C.I18N.vi.toastRestoreEmpty.length > 0);
            assert(typeof C.I18N.en.toastRestoreEmpty === "string" && C.I18N.en.toastRestoreEmpty.length > 0);

            // NEW-1 exact repro: skuName-only JSON backup receives fallback SKU-IMP-1 and Replace preserves 1 SKU
            const checked = C.validateBackupPayload(JSON.stringify({
              version: 2,
              skus: [{ skuName: "Only Name Hat", price: 200000 }]
            }));
            assert.strictEqual(checked.ok, true);
            assert.strictEqual(checked.skus.length, 1);
            assert.strictEqual(checked.skus[0].skuCode, "SKU-IMP-1");
            const rep = C.mergeSkus([{ skuCode: "SKU-01" }, { skuCode: "SKU-02" }], checked.skus, "replace");
            assert.strictEqual(rep.skus.length, 1);
            assert.strictEqual(rep.skus[0].skuCode, "SKU-IMP-1");

            // NEW-1 fallback collision avoidance (reserves explicit codes first)
            const col = C.validateBackupPayload({
              skus: [
                { skuName: "First" },
                { skuCode: "SKU-IMP-1", skuName: "Explicit" },
                { skuName: "Second" }
              ]
            });
            assert.strictEqual(col.ok, true);
            assert.deepStrictEqual(col.skus.map((s) => s.skuCode), ["SKU-IMP-2", "SKU-IMP-1", "SKU-IMP-3"]);

            // NEW-1 incoming duplicate dedup before modal
            const dup = C.validateBackupPayload({
              skus: [
                { skuCode: " SKU-A ", price: 100000 },
                { skuCode: "sku-a", price: 250000 }
              ]
            });
            assert.strictEqual(dup.ok, true);
            assert.strictEqual(dup.skus.length, 1);
            assert.strictEqual(dup.skus[0].price, 250000);

            // NEW-1 empty / all-invalid rejection
            for (const bad of [{ skus: [] }, { skus: [null, {}, { skuCode: "   ", skuName: "  " }, [], 42] }]) {
              const res = C.validateBackupPayload(bad);
              assert.strictEqual(res.ok, false);
              assert.strictEqual(res.error, "empty_skus");
              assert.strictEqual(res.skus.length, 0);
            }

            // NEW-1 CSV collision-free & dedup parity
            const csvImp = C.importSkusFromCsv("skuCode,skuName,price\n,FirstHat,100000\nSKU-IMP-1,Explicit,200000\nSKU-A,Old,50000\nsku-a,New,75000");
            assert.strictEqual(csvImp.length, 3);
            assert.deepStrictEqual(csvImp.map((s) => s.skuCode), ["SKU-IMP-2", "SKU-IMP-1", "sku-a"]);

            // NEW-4 prototype sector lookup safety in calculateHkdTax2026
            for (const badSector of ["toString", "valueOf", "constructor", "__proto__", "hasOwnProperty", ["goods"], null, 123]) {
              const hkd = C.calculateHkdTax2026({ shopee: 2e9, sector: badSector });
              assert.strictEqual(hkd.estimatedVat, 20000000);
              assert.strictEqual(hkd.estimatedTotalTax, 27000000);
              assert.strictEqual(hkd.estimatedRefundableTax, 3000000);
              assert.strictEqual(hkd.remainingTaxPayable, 0);
            }

            // S1: summarizeCatalog filters non-object/array elements & guards NaN weightedAvgMarginPct
            const sumMix = C.summarizeCatalog([null, 42, [], { skuCode: "A", price: 100000, monthlyOrders: 10 }]);
            assert.strictEqual(sumMix.count, 1);
            const sumBig = C.summarizeCatalog([{ skuCode: "BIG", price: 1e308, monthlyOrders: 1e10 }]);
            assert.strictEqual(Number.isFinite(sumBig.weightedAvgMarginPct), true);

            // S2: solveTargetPrice rejects null/""/boolean, normalizes basis, and catches rounded overflow
            const base = { price: 250000, voucherShop: 10000, cogs: 90000, platformFeePct: 21, fixedOrderFee: 3000, taxWithholdPct: 1.5, affiliatePct: 5, packCost: 7000, adsPerOrder: 25000, returnRatePct: 8, reverseShipCost: 15000, damagedReturnPct: 10 };
            assert.strictEqual(C.solveTargetPrice(base, null).feasible, false);
            assert.strictEqual(C.solveTargetPrice(base, "").feasible, false);
            assert.strictEqual(C.solveTargetPrice(base, true).feasible, false);
            assert.strictEqual(C.solveTargetPrice(base, 15, "toString").basis, "net_rev");
            assert.strictEqual(C.solveTargetPrice({ cogs: 1.797e308, platformFeePct: 21 }, 10).feasible, false);

            // S3: calculateHkdTax2026 clamps platformWithholdPct & handles NaN/null/"" fallback
            assert.strictEqual(C.calculateHkdTax2026({ shopee: 5e8, platformWithholdPct: 150 }).platformWithheldTax, 5e8);
            assert.strictEqual(C.calculateHkdTax2026({ shopee: 5e8, platformWithholdPct: NaN }).platformWithheldTax, 7500000);
            assert.strictEqual(C.calculateHkdTax2026({ shopee: 5e8, platformWithholdPct: 0 }).platformWithheldTax, 0);

            // S6: normalizeSkuInput trim-before-fallback & whitespace platform fallback
            const normTrim = C.normalizeSkuInput({ skuCode: "   ", sku_code: "SKU-99", platform: "   " });
            assert.strictEqual(normTrim.skuCode, "SKU-99");
            assert.strictEqual(normTrim.platform, "Shopee");
            console.log("OK");
            '''
        )
        self.assertEqual(out, "OK")

    def test_r4_remediation_r3_o1_bad_obj_coercion_and_hkd_overflow_finite(self) -> None:
        core_js = extract_script_by_id(self.HTML, "shopmargin-core")
        out = run_node_script(
            core_js
            + r'''
            const assert = require("assert");
            const C = ShopMarginCore;
            const BAD_OBJ = JSON.parse('{"toString":"x","valueOf":"y"}');

            // safeStr & primitive-key hasOwn guard
            assert.strictEqual(typeof C.safeStr, "function");
            assert.strictEqual(C.safeStr(BAD_OBJ, "fb"), "fb");
            assert.strictEqual(C.hasOwn({ goods: true }, BAD_OBJ), false);
            assert.strictEqual(C.hasOwn({ goods: true }, "goods"), true);

            // normalizeSkuInput & calculateSku never throw on BAD_OBJ across every field
            const n = C.normalizeSkuInput({
              skuCode: BAD_OBJ,
              skuName: BAD_OBJ,
              platform: BAD_OBJ,
              price: BAD_OBJ,
              voucherShop: BAD_OBJ,
              cogs: BAD_OBJ,
              commissionPct: BAD_OBJ,
              paymentFeePct: BAD_OBJ,
              serviceFeePct: BAD_OBJ,
              platformFeePct: BAD_OBJ,
              affiliatePct: BAD_OBJ,
              taxWithholdPct: BAD_OBJ,
              fixedOrderFee: BAD_OBJ,
              packCost: BAD_OBJ,
              adsPerOrder: BAD_OBJ,
              returnRatePct: BAD_OBJ,
              reverseShipCost: BAD_OBJ,
              damagedReturnPct: BAD_OBJ,
              monthlyOrders: BAD_OBJ
            });
            assert.strictEqual(n.skuCode, "");
            assert.strictEqual(n.skuName, "");
            assert.strictEqual(n.platform, "Shopee");
            assert.strictEqual(n.price, 0);
            assert.strictEqual(n.platformFeePct, 0);
            const skuCalc = C.calculateSku(n);
            assert(Number.isFinite(skuCalc.expectedProfit));

            // csvEscape & parseCsv safe on BAD_OBJ
            assert.strictEqual(C.csvEscape(BAD_OBJ), "");
            assert.deepStrictEqual(C.parseCsv(BAD_OBJ), []);

            // calculateHkdTax2026 & calculatePit2026 never throw on BAD_OBJ
            const hkdBad = C.calculateHkdTax2026({
              shopee: BAD_OBJ,
              tiktok: BAD_OBJ,
              fbZalo: BAD_OBJ,
              offline: BAD_OBJ,
              sector: BAD_OBJ,
              platformWithholdPct: BAD_OBJ
            });
            assert.strictEqual(hkdBad.isExempt, true);
            assert.strictEqual(hkdBad.totalRevenue, 0);
            assert.strictEqual(hkdBad.estimatedRefundableTax, 0);

            const pitBad = C.calculatePit2026({
              grossMonthly: BAD_OBJ,
              dependents: BAD_OBJ,
              mandatoryInsurance: BAD_OBJ
            });
            assert.strictEqual(pitBad.monthlyTax, 0);
            assert.strictEqual(pitBad.annualTax, 0);

            // 1e308 + 1e308 Infinity/NaN overflow guard in calculateHkdTax2026 & calculatePit2026
            for (const sector of ["goods", "services", "mfg", "other"]) {
              const ov = C.calculateHkdTax2026({ shopee: 1e308, tiktok: 1e308, fbZalo: 1e308, offline: 1e308, sector });
              for (const k of [
                "totalRevenue", "platformRevenue", "platformWithheldTax",
                "estimatedVat", "estimatedPitBeforeCut", "pitReductionAmount",
                "estimatedPitAfterCut", "estimatedTotalTax",
                "estimatedRefundableTax", "remainingTaxPayable", "thresholdRemaining"
              ]) {
                assert.strictEqual(Number.isFinite(ov[k]), true, `Expected finite ${k} for sector=${sector}, got ${ov[k]}`);
                assert.strictEqual(Number.isNaN(ov[k]), false, `NaN in ${k}`);
              }
            }
            const pitHuge = C.calculatePit2026({ grossMonthly: 1e308, dependents: 1e308, mandatoryInsurance: 0 });
            for (const k of ["grossMonthly", "dependentDeduction", "taxableIncome", "monthlyTax", "annualTax", "netMonthly", "effectiveRatePct"]) {
              assert.strictEqual(Number.isFinite(pitHuge[k]), true, `Expected finite PIT ${k}, got ${pitHuge[k]}`);
            }
            console.log("OK");
            '''
        )
        self.assertEqual(out, "OK")

    def test_t2_csv_formula_injection_negative_numbers_and_roundtrip(self) -> None:
        core_js = extract_script_by_id(self.HTML, "shopmargin-core")
        raw_out = run_node_script(
            core_js
            + r'''
            const assert = require("assert");
            const C = globalThis.ShopMarginCore;

            // Direct csvEscape checks: all 6 OWASP triggers + leading whitespace/control/NBSP/BOM evasion
            assert.strictEqual(C.csvEscape("=SUM(A1:A5)"), "'=SUM(A1:A5)");
            assert.strictEqual(C.csvEscape("+PROMO-01"), "'+PROMO-01");
            assert.strictEqual(C.csvEscape("-50% Xả Kho"), "'-50% Xả Kho");
            assert.strictEqual(C.csvEscape("@TikTok"), "'@TikTok");
            assert.strictEqual(C.csvEscape("\t+1"), "\"'\t+1\"");
            assert.strictEqual(C.csvEscape("\r-2+3"), "\"'\r-2+3\"");
            assert.strictEqual(C.csvEscape("  =CMD|'/C calc'!A0"), "'  =CMD|'/C calc'!A0");
            assert.strictEqual(C.csvEscape(" -2+3"), "' -2+3");
            assert.strictEqual(C.csvEscape("\n=1+1"), "\"'\n=1+1\"");
            assert.strictEqual(C.csvEscape("\u00A0@SUM(1,2)"), "\"'\u00A0@SUM(1,2)\"");
            assert.strictEqual(C.csvEscape("\u0000=1"), "'\u0000=1");
            assert.strictEqual(C.csvEscape("\uFEFF+1"), "'\uFEFF+1");

            // Finite JS numbers remain unprefixed (including negative profits & -0)
            assert.strictEqual(C.csvEscape(0), "0");
            assert.strictEqual(C.csvEscape(-0), "0");
            assert.strictEqual(C.csvEscape(-1584), "-1584");
            assert.strictEqual(C.csvEscape(-34662), "-34662");
            assert.strictEqual(C.csvEscape(-23.26), "-23.26");
            assert.strictEqual(C.csvEscape(-45635), "-45635");
            assert.strictEqual(C.csvEscape(250000), "250000");

            // Numeric-looking strings are neutralized
            assert.strictEqual(C.csvEscape("-1584"), "'-1584");
            assert.strictEqual(C.csvEscape("+100"), "'+100");

            // Non-finite numbers and hostile objects return "" without throwing
            const BAD_OBJ = JSON.parse('{"toString":"x","valueOf":"y"}');
            assert.strictEqual(C.csvEscape(NaN), "");
            assert.strictEqual(C.csvEscape(Infinity), "");
            assert.strictEqual(C.csvEscape(-Infinity), "");
            assert.strictEqual(C.csvEscape(BAD_OBJ), "");
            assert.strictEqual(C.csvEscape(null), "");
            assert.strictEqual(C.csvEscape(undefined), "");

            // Safe strings & idempotency
            assert.strictEqual(C.csvEscape("Shopee"), "Shopee");
            assert.strictEqual(C.csvEscape("N/A"), "N/A");
            assert.strictEqual(C.csvEscape("  Normal"), "  Normal");
            assert.strictEqual(C.csvEscape("'90s Vintage Tee"), "'90s Vintage Tee");
            assert.strictEqual(C.csvEscape("'=SUM(A1:A5)"), "'=SUM(A1:A5)");

            // parseCsv RFC 4180 mid-field unquoted quote fix
            assert.deepStrictEqual(
              C.parseCsv('SKU-1,15" Screen,200000'),
              [["SKU-1", '15" Screen', "200000"]]
            );
            assert.deepStrictEqual(
              C.parseCsv('SKU-1,"15"" Screen, HD",200000'),
              [["SKU-1", '15" Screen, HD', "200000"]]
            );

            const skus = [
              {
                // Exact expectedProfit = -1584, marginOnNetRevPct = -1.58, expectedMonthlyProfit = -15840
                skuCode: "+PROMO-01",
                skuName: '=SUM(A1:A5), "Promo"\nLine2',
                platform: "@TikTok",
                price: 100000,
                voucherShop: 0,
                cogs: 70000,
                commissionPct: 12,
                paymentFeePct: 4,
                serviceFeePct: 4,
                platformFeePct: 20,
                affiliatePct: 0,
                taxWithholdPct: 1.5,
                fixedOrderFee: 3000,
                packCost: 5000,
                adsPerOrder: 2084,
                returnRatePct: 0,
                reverseShipCost: 0,
                damagedReturnPct: 0,
                monthlyOrders: 10
              },
              {
                // TV2 deep-loss SKU: expectedProfit = -45635, marginOnNetRevPct = -32.6, breakEvenRoas = "N/A"
                skuCode: "-SKU-2",
                skuName: "-50% Xả Kho",
                platform: "+Shopee",
                price: 150000,
                voucherShop: 10000,
                cogs: 95000,
                commissionPct: 14,
                paymentFeePct: 4,
                serviceFeePct: 4,
                platformFeePct: 22,
                affiliatePct: 8,
                taxWithholdPct: 1.5,
                fixedOrderFee: 3000,
                packCost: 8000,
                adsPerOrder: 30000,
                returnRatePct: 15,
                reverseShipCost: 20000,
                damagedReturnPct: 20,
                monthlyOrders: 10
              },
              {
                skuCode: "=SKU-3",
                skuName: "+1 Tặng 1 Combo Tết",
                platform: "@Lazada",
                price: 200000,
                voucherShop: 0,
                cogs: 80000,
                commissionPct: 10,
                paymentFeePct: 4,
                serviceFeePct: 4,
                platformFeePct: 18,
                affiliatePct: 0,
                taxWithholdPct: 1.5,
                fixedOrderFee: 3000,
                packCost: 5000,
                adsPerOrder: 10000,
                returnRatePct: 0,
                reverseShipCost: 0,
                damagedReturnPct: 0,
                monthlyOrders: 5
              },
              {
                skuCode: "SKU-VINT-90",
                skuName: "'90s Vintage Tee",
                platform: "Shopee",
                price: 220000,
                voucherShop: 0,
                cogs: 90000,
                commissionPct: 12,
                paymentFeePct: 4,
                serviceFeePct: 4,
                platformFeePct: 20,
                affiliatePct: 0,
                taxWithholdPct: 1.5,
                fixedOrderFee: 3000,
                packCost: 5000,
                adsPerOrder: 15000,
                returnRatePct: 5,
                reverseShipCost: 15000,
                damagedReturnPct: 10,
                monthlyOrders: 20
              },
              {
                skuCode: 'SKU-OK,"5"',
                skuName: 'Áo thun "Cotton, 100%"\nSize M',
                platform: "Shopee",
                price: 250000,
                voucherShop: 10000,
                cogs: 80000,
                commissionPct: 10,
                paymentFeePct: 4,
                serviceFeePct: 4,
                platformFeePct: 18,
                affiliatePct: 5,
                taxWithholdPct: 1.5,
                fixedOrderFee: 3000,
                packCost: 6000,
                adsPerOrder: 40000,
                returnRatePct: 10,
                reverseShipCost: 18000,
                damagedReturnPct: 25,
                monthlyOrders: 55
              }
            ];

            const csv1 = C.exportSkusToCsv(skus);

            // parseCsv remains pure RFC 4180 (does NOT strip neutralizing apostrophe)
            const parsedPure = C.parseCsv(csv1);
            assert.strictEqual(parsedPure.length, 6);
            assert.strictEqual(parsedPure[1][0], "'+PROMO-01");
            assert.strictEqual(parsedPure[1][1], '\'=SUM(A1:A5), "Promo"\nLine2');
            assert.strictEqual(parsedPure[1][2], "'@TikTok");
            assert.strictEqual(parsedPure[2][0], "'-SKU-2");
            assert.strictEqual(parsedPure[2][1], "'-50% Xả Kho");
            assert.strictEqual(parsedPure[3][1], "'+1 Tặng 1 Combo Tết");
            assert.strictEqual(parsedPure[4][1], "'90s Vintage Tee");

            // importSkusFromCsv restores original text losslessly & preserves "'90s Vintage Tee"
            const imported = C.importSkusFromCsv(csv1);
            assert.strictEqual(imported.length, 5);
            assert.strictEqual(imported[0].skuCode, "+PROMO-01");
            assert.strictEqual(imported[0].skuName, '=SUM(A1:A5), "Promo"\nLine2');
            assert.strictEqual(imported[0].platform, "@TikTok");
            assert.strictEqual(imported[1].skuCode, "-SKU-2");
            assert.strictEqual(imported[1].skuName, "-50% Xả Kho");
            assert.strictEqual(imported[1].platform, "+Shopee");
            assert.strictEqual(imported[2].skuCode, "=SKU-3");
            assert.strictEqual(imported[2].skuName, "+1 Tặng 1 Combo Tết");
            assert.strictEqual(imported[2].platform, "@Lazada");
            assert.strictEqual(imported[3].skuName, "'90s Vintage Tee");
            assert.strictEqual(imported[4].skuCode, 'SKU-OK,"5"');
            assert.strictEqual(imported[4].skuName, 'Áo thun "Cotton, 100%"\nSize M');

            // Exact negative and positive profits recompute identically after round-trip
            assert.strictEqual(Math.round(C.calculateSku(imported[0]).expectedProfit), -1584);
            assert.strictEqual(Math.round(C.calculateSku(imported[1]).expectedProfit), -45635);
            assert.strictEqual(Math.round(C.calculateSku(imported[4]).expectedProfit), 38580);

            // mergeSkus produces zero duplicate SKUs for formula-prefixed skuCodes
            const existingNormalized = skus.map((s) => C.normalizeSkuInput(s));
            const merged = C.mergeSkus(existingNormalized, imported, "merge");
            assert.strictEqual(merged.skus.length, 5);
            assert.strictEqual(merged.added, 0);
            assert.strictEqual(merged.updated, 5);

            // Byte-for-byte identical neutralized CSV on re-export
            const csv2 = C.exportSkusToCsv(imported);
            assert.strictEqual(csv2, csv1);

            // Raw untrusted external CSV import -> neutralized re-export
            const rawImp = C.importSkusFromCsv("\uFEFFskuCode,skuName,platform,price,cogs\r\n=EVIL,+CMD,@Plat,100000,70000");
            assert.strictEqual(rawImp.length, 1);
            assert.strictEqual(rawImp[0].skuCode, "=EVIL");
            assert.strictEqual(rawImp[0].skuName, "+CMD");
            assert.strictEqual(rawImp[0].platform, "@Plat");
            const rawReExp = C.exportSkusToCsv(rawImp);

            console.log(JSON.stringify({ csv1, rawReExp }));
            '''
        )
        payload = json.loads(raw_out)
        csv1 = payload["csv1"]
        raw_re_exp = payload["rawReExp"]

        self.assertTrue(csv1.startswith("\uFEFFskuCode,"))
        self.assertIn("\r\n", csv1)

        rows = list(csv.reader(io.StringIO(csv1.lstrip("\uFEFF"))))
        self.assertEqual(len(rows), 6)
        self.assertEqual(len(rows[0]), 23)
        trigger_re = re.compile(r"^[\s\x00-\x1f\ufeff]*[=+\-@\t\r]")

        # String columns (0..2) for formula-trigger SKUs are neutralized
        for r_idx in (1, 2, 3):
            self.assertEqual(len(rows[r_idx]), 23)
            for c_idx in (0, 1, 2):
                cell = rows[r_idx][c_idx]
                self.assertTrue(cell.startswith("'"), msg=f"Expected leading quote on row {r_idx} col {c_idx}: {cell!r}")
                self.assertIsNone(trigger_re.match(cell), msg=f"Unescaped formula cell: {cell!r}")

        # Negative numeric columns remain accurate unprefixed signed numbers
        self.assertEqual(rows[1][19], "-1584")
        self.assertEqual(rows[1][20], "-1.58")
        self.assertEqual(rows[1][22], "-15840")
        self.assertEqual(rows[2][19], "-45635")
        self.assertEqual(rows[2][20], "-32.6")
        self.assertEqual(rows[2][21], "N/A")
        self.assertEqual(rows[2][22], "-456350")

        # Apostrophe-leading non-trigger and control SKU preserved cleanly
        self.assertEqual(rows[4][1], "'90s Vintage Tee")
        self.assertEqual(rows[5][0], 'SKU-OK,"5"')
        self.assertEqual(rows[5][1], 'Áo thun "Cotton, 100%"\nSize M')
        self.assertEqual(rows[5][2], "Shopee")
        self.assertEqual(rows[5][19], "38580")

        # Raw untrusted CSV import -> neutralized on re-export
        raw_rows = list(csv.reader(io.StringIO(raw_re_exp.lstrip("\uFEFF"))))
        self.assertEqual(len(raw_rows), 2)
        self.assertEqual(raw_rows[1][0], "'=EVIL")
        self.assertEqual(raw_rows[1][1], "'+CMD")
        self.assertEqual(raw_rows[1][2], "'@Plat")


# =============================================================================
# F14: Flagship Combo Tong Ket 2026 & Tet 2027 Pack
# =============================================================================

class TestComboTongKet2026F14(unittest.TestCase):
    COMBO_DIR = PRODUCTS_DIR / "combo-tong-ket-2026"
    GEN_SCRIPT = COMBO_DIR / "generate_workbooks.py"
    WB1 = COMBO_DIR / "So_S1a_S2a_HKD_TT152_2025.xlsx"
    WB2 = COMBO_DIR / "Shopee_TikTok_2026_Va_Ke_Hoach_Tet_2027.xlsx"
    GS_FILE = COMBO_DIR / "apps-script" / "AutoInvoiceAndDriveDelivery.gs"
    GS_GUIDE = COMBO_DIR / "apps-script" / "SETUP_GUIDE_APPS_SCRIPT.md"
    SETUP_BRIEF = COMBO_DIR / "CUSTOM_SETUP_BRIEF.md"
    GUIDE = COMBO_DIR / "USER_GUIDE.md"

    def test_generator_runs_in_tempdir_and_deterministic(self) -> None:
        self.assertTrue(self.WB1.is_file())
        self.assertTrue(self.WB2.is_file())

        with tempfile.TemporaryDirectory() as td1, tempfile.TemporaryDirectory() as td2:
            for td in (td1, td2):
                res = subprocess.run(
                    [sys.executable, str(self.GEN_SCRIPT), "--output-dir", td],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(res.returncode, 0, res.stderr)

            for fname, committed in [
                ("So_S1a_S2a_HKD_TT152_2025.xlsx", self.WB1),
                ("Shopee_TikTok_2026_Va_Ke_Hoach_Tet_2027.xlsx", self.WB2),
            ]:
                h1 = hashlib.sha256((Path(td1) / fname).read_bytes()).hexdigest()
                h2 = hashlib.sha256((Path(td2) / fname).read_bytes()).hexdigest()
                hc = hashlib.sha256(committed.read_bytes()).hexdigest()
                self.assertEqual(h1, h2, f"Non-deterministic workbook output for {fname}")
                self.assertEqual(h1, hc, f"Committed workbook {fname} is out of sync with generate_workbooks.py")

    def test_ooxml_validity_formulas_and_disclaimer(self) -> None:
        expected_sheets = {
            self.WB1: ["Huong_Dan", "S1a_HKD_Mien_Thue", "S2a_HKD_Doanh_Thu", "Tong_Hop_1Ty_Hoan_Thue"],
            self.WB2: ["Tinh_Lai_SKU_2026", "Doi_Soat_Don_Hang", "Ke_Hoach_Von_Tet_2027"],
        }
        ecma_order = [
            "dimension", "sheetViews", "sheetFormatPr", "cols",
            "sheetData", "mergeCells", "pageMargins", "pageSetup"
        ]

        for wb_path, exp_names in expected_sheets.items():
            with zipfile.ZipFile(wb_path, "r") as zf:
                self.assertIsNone(zf.testzip(), f"Corrupt ZIP: {wb_path}")
                names = zf.namelist()
                for req in (
                    "[Content_Types].xml", "_rels/.rels", "xl/workbook.xml",
                    "xl/_rels/workbook.xml.rels", "xl/styles.xml", "xl/sharedStrings.xml"
                ):
                    self.assertIn(req, names)

                # Every XML parses cleanly
                for member in names:
                    if member.endswith(".xml") or member.endswith(".rels"):
                        ET.fromstring(zf.read(member))

                # Workbook sheets & calcPr
                wb_root = ET.fromstring(zf.read("xl/workbook.xml"))
                actual_names = [sh.attrib["name"] for sh in wb_root.findall(f".//{NS_MAIN}sheet")]
                self.assertEqual(actual_names, exp_names)
                for sn in actual_names:
                    self.assertLessEqual(len(sn), 31)
                    self.assertNotRegex(sn, r"[\\/?*\[\]:]")
                calc_pr = wb_root.find(f"{NS_MAIN}calcPr")
                self.assertIsNotNone(calc_pr)
                self.assertEqual(calc_pr.attrib.get("fullCalcOnLoad"), "1")

                # Styles: Fill 0 = none, Fill 1 = gray125, custom numFmts #,##0 and 0.0%
                styles_root = ET.fromstring(zf.read("xl/styles.xml"))
                fills = styles_root.findall(f".//{NS_MAIN}fills/{NS_MAIN}fill")
                self.assertGreaterEqual(len(fills), 2)
                self.assertEqual(fills[0].find(f"{NS_MAIN}patternFill").attrib["patternType"], "none")
                self.assertEqual(fills[1].find(f"{NS_MAIN}patternFill").attrib["patternType"], "gray125")
                styles_text = zf.read("xl/styles.xml").decode("utf-8")
                self.assertIn("#,##0", styles_text)
                self.assertIn("0.0%", styles_text)

                # SharedStrings disclaimer check (both VI & EN + thuedientu.gdt.gov.vn + eTax Mobile)
                sst_root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
                sst_items = ["".join(t.text or "" for t in si.iter(f"{NS_MAIN}t")) for si in sst_root.findall(f"{NS_MAIN}si")]
                sst_blob = "\n".join(sst_items)
                self.assertIn("thuedientu.gdt.gov.vn", sst_blob)
                self.assertIn("eTax Mobile", sst_blob)
                self.assertIn("LEGAL DISCLAIMER", sst_blob)
                self.assertIn("LƯU Ý PHÁP LÝ", sst_blob)

                # Check every worksheet: strict ECMA-376 child order, ascending rows/cols, zero leading '=', formula coverage
                all_formulas: list[str] = []
                for idx in range(1, len(exp_names) + 1):
                    sh_root = ET.fromstring(zf.read(f"xl/worksheets/sheet{idx}.xml"))
                    child_tags = [el.tag.replace(NS_MAIN, "") for el in list(sh_root)]
                    order_indices = [ecma_order.index(tag) for tag in child_tags if tag in ecma_order]
                    self.assertEqual(order_indices, sorted(order_indices), f"ECMA-376 order violated in {wb_path.name} sheet{idx}: {child_tags}")

                    prev_r = 0
                    for row_el in sh_root.findall(f".//{NS_MAIN}sheetData/{NS_MAIN}row"):
                        r_num = int(row_el.attrib["r"])
                        self.assertGreater(r_num, prev_r)
                        prev_r = r_num
                        prev_c = 0
                        for c_el in row_el.findall(f"{NS_MAIN}c"):
                            c_num = col_to_index(c_el.attrib["r"])
                            self.assertGreater(c_num, prev_c)
                            prev_c = c_num
                            if c_el.attrib.get("t") == "s":
                                s_idx = int(c_el.find(f"{NS_MAIN}v").text)
                                self.assertLess(s_idx, len(sst_items))
                            f_el = c_el.find(f"{NS_MAIN}f")
                            if f_el is not None and f_el.text:
                                self.assertFalse(f_el.text.startswith("="), f"Leading '=' in formula {f_el.text}")
                                all_formulas.append(f_el.text)

                formulas_blob = "\n".join(all_formulas)
                for fn in ("SUM(", "SUMIF(", "IF(", "ROUND("):
                    self.assertIn(fn, formulas_blob, f"Missing formula function {fn} in {wb_path.name}")

    def test_workbook1_and_workbook2_exact_cached_vectors(self) -> None:
        # Workbook 1 checks
        s1a = read_xlsx_sheet_cells(self.WB1, "S1a_HKD_Mien_Thue")
        self.assertEqual(s1a["F26"]["val"], 760000000)
        self.assertEqual(s1a["G26"]["val"], 9000000)
        self.assertEqual(s1a["H26"]["val"], 751000000)

        s2a = read_xlsx_sheet_cells(self.WB1, "S2a_HKD_Doanh_Thu")
        self.assertEqual(s2a["F21"]["val"], 1850000000)
        self.assertEqual(s2a["G21"]["val"], 24900000)
        self.assertEqual(s2a["H21"]["val"], 11850000)
        self.assertEqual(s2a["I21"]["val"], 3555000)
        self.assertEqual(s2a["J21"]["val"], 18750000)
        self.assertEqual(s2a["K21"]["val"], 14445000)

        th = read_xlsx_sheet_cells(self.WB1, "Tong_Hop_1Ty_Hoan_Thue")
        self.assertEqual(th["C9"]["val"], 760000000)
        self.assertEqual(th["C15"]["val"], "S1a-HKD")
        self.assertEqual(th["C15"]["t"], "str")
        self.assertEqual(th["C17"]["val"], 9000000)
        self.assertEqual(th["C28"]["val"], 1480000)

        # Workbook 2 checks
        sku = read_xlsx_sheet_cells(self.WB2, "Tinh_Lai_SKU_2026")
        self.assertEqual(sku["S5"]["val"], 44161)
        self.assertAlmostEqual(float(sku["T5"]["val"]), 3.65, places=2)
        self.assertEqual(sku["S6"]["val"], -34662)
        self.assertAlmostEqual(float(sku["T6"]["val"]), 27.91, places=2)
        self.assertEqual(sku["S7"]["val"], -33358)
        self.assertEqual(sku["T7"]["val"], "N/A")
        self.assertEqual(sku["T7"]["t"], "str")

        ds = read_xlsx_sheet_cells(self.WB2, "Doi_Soat_Don_Hang")
        self.assertEqual(ds["B27"]["val"], 2)
        self.assertEqual(ds["B28"]["val"], -27500)

        tet = read_xlsx_sheet_cells(self.WB2, "Ke_Hoach_Von_Tet_2027")
        self.assertEqual(tet["J9"]["val"], 28000000)
        self.assertEqual(tet["L9"]["val"], "CANH BAO - DUOI NGUONG AN TOAN")
        self.assertEqual(tet["J17"]["val"], 291000000)
        self.assertEqual(tet["L17"]["val"], "AN TOAN")
        self.assertEqual(tet["C21"]["val"], 28000000)
        self.assertEqual(tet["C22"]["val"], 291000000)
        self.assertEqual(tet["C24"]["val"], 7)

    def test_apps_script_node_check_and_helpers(self) -> None:
        self.assertTrue(self.GS_FILE.is_file())
        self.assertTrue(self.GS_GUIDE.is_file())
        gs_code = self.GS_FILE.read_text(encoding="utf-8")

        res = subprocess.run(["node", "--check"], input=gs_code, capture_output=True, text=True, check=False)
        self.assertEqual(res.returncode, 0, res.stderr)

        for required_symbol in (
            "function onOpen()",
            "UrlFetchApp.fetch",
            "ScriptApp.getOAuthToken",
            "DriveApp",
            "GmailApp.createDraft",
            "SEND_IMMEDIATELY: false",
        ):
            self.assertIn(required_symbol, gs_code)

        out = run_node_script(
            f"""
            const assert = require("assert");
            const fs = require("fs");
            const vm = require("vm");
            const code = fs.readFileSync({json.dumps(str(self.GS_FILE))}, "utf8");
            const mod = {{ exports: {{}} }};
            vm.runInNewContext(code, {{ module: mod, exports: mod.exports }});
            const api = mod.exports;
            assert.strictEqual(api.CONFIG.SEND_IMMEDIATELY, false);
            assert.strictEqual(api.sanitizeFileName_("Hóa đơn Đợt #1/2026"), "Hoa_don_Dot_1_2026");
            assert.strictEqual(api.isValidEmail_("buyer@example.com"), true);
            assert.strictEqual(api.isValidEmail_("not-an-email"), false);
            const url = api.buildSheetPdfExportUrl_("sheet123", 99, true);
            assert(url.includes("/spreadsheets/d/sheet123/export?format=pdf&gid=99&size=A4&portrait=true"));
            const mail = api.buildDeliveryEmailPayload_("Khach A", "INV-2026-001", "https://drive.google.com/file/d/x", "2,000,000 VND");
            assert(mail.subject.includes("INV-2026-001"));
            assert(mail.htmlBody.includes("Khach A"));
            console.log("OK");
            """
        )
        self.assertEqual(out, "OK")

    def test_r2_remediation_d11_ooxml_dimension_merges_and_disclaimer_heights(self) -> None:
        def parse_a1(ref: str) -> tuple[int, int]:
            m = re.fullmatch(r"([A-Z]+)(\d+)", ref)
            self.assertIsNotNone(m, f"Invalid A1 ref: {ref}")
            return int(m.group(2)), col_to_index(m.group(1))

        def parse_range(rng: str) -> tuple[int, int, int, int]:
            parts = rng.split(":")
            r1, c1 = parse_a1(parts[0])
            r2, c2 = parse_a1(parts[1]) if len(parts) > 1 else (r1, c1)
            return r1, c1, r2, c2

        expected_disclaimer_heights = {
            (self.WB1, "Huong_Dan"): (5, 28.0),
            (self.WB1, "Tong_Hop_1Ty_Hoan_Thue"): (31, 28.0),
            (self.WB2, "Tinh_Lai_SKU_2026"): (24, 24.0),
            (self.WB2, "Ke_Hoach_Von_Tet_2027"): (27, 26.0),
        }

        for wb_path in (self.WB1, self.WB2):
            with zipfile.ZipFile(wb_path, "r") as zf:
                wb_root = ET.fromstring(zf.read("xl/workbook.xml"))
                rels_root = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
                rel_map = {el.attrib["Id"]: el.attrib["Target"] for el in rels_root}

                for sh in wb_root.findall(f".//{NS_MAIN}sheet"):
                    sh_name = sh.attrib["name"]
                    target = "xl/" + rel_map[sh.attrib[f"{NS_REL}id"]].lstrip("/")
                    sh_root = ET.fromstring(zf.read(target))

                    dim_el = sh_root.find(f"{NS_MAIN}dimension")
                    self.assertIsNotNone(dim_el)
                    dr1, dc1, dr2, dc2 = parse_range(dim_el.attrib["ref"])
                    self.assertEqual((dr1, dc1), (1, 1))

                    row_els = sh_root.findall(f".//{NS_MAIN}sheetData/{NS_MAIN}row")
                    row_map = {int(r.attrib["r"]): r for r in row_els}
                    # Strictly ascending row indices
                    row_nums = [int(r.attrib["r"]) for r in row_els]
                    self.assertEqual(row_nums, sorted(set(row_nums)))

                    # Every mergeCell must lie inside <dimension>, never overlap, and every merged row exists in <sheetData>
                    merge_boxes: list[tuple[int, int, int, int, str]] = []
                    for mc in sh_root.findall(f".//{NS_MAIN}mergeCells/{NS_MAIN}mergeCell"):
                        mref = mc.attrib["ref"]
                        r1, c1, r2, c2 = parse_range(mref)
                        self.assertLessEqual(r2, dr2, f"{wb_path.name}:{sh_name} merge {mref} exceeds dimension {dim_el.attrib['ref']}")
                        self.assertLessEqual(c2, dc2, f"{wb_path.name}:{sh_name} merge {mref} exceeds dimension {dim_el.attrib['ref']}")
                        for mr in range(r1, r2 + 1):
                            self.assertIn(mr, row_map, f"{wb_path.name}:{sh_name} merged row {mr} missing from <sheetData>")
                        for or1, oc1, or2, oc2, oref in merge_boxes:
                            overlaps = not (r2 < or1 or r1 > or2 or c2 < oc1 or c1 > oc2)
                            self.assertFalse(overlaps, f"{wb_path.name}:{sh_name} overlapping merges {mref} and {oref}")
                        merge_boxes.append((r1, c1, r2, c2, mref))

                    key = (wb_path, sh_name)
                    if key in expected_disclaimer_heights:
                        exp_row, exp_ht = expected_disclaimer_heights[key]
                        self.assertIn(exp_row, row_map, f"Missing disclaimer row {exp_row} in {sh_name}")
                        self.assertEqual(row_map[exp_row].attrib.get("customHeight"), "1")
                        self.assertAlmostEqual(float(row_map[exp_row].attrib.get("ht", "0")), exp_ht, places=1)

    def test_r2_remediation_d12_apps_script_email_before_drive_whitespace_and_filenames(self) -> None:
        out = run_node_script(
            f"""
            const assert = require("assert");
            const fs = require("fs");
            const vm = require("vm");
            const code = fs.readFileSync({json.dumps(str(self.GS_FILE))}, "utf8");

            function runWithCells(cells) {{
              let pdfFetchCalls = 0;
              let driveCreateCalls = 0;
              let uiAlertCalls = 0;
              let draftCalls = 0;
              let sendCalls = 0;
              const sheet = {{
                getName: () => "Sheet_Fallback",
                getSheetId: () => 42,
                getRange: (a1) => ({{ getDisplayValue: () => (cells[a1] !== undefined ? cells[a1] : "") }})
              }};
              const ss = {{ getId: () => "SS_1", getActiveSheet: () => sheet }};
              const ui = {{
                ButtonSet: {{ YES_NO: "YES_NO" }},
                Button: {{ YES: "YES", NO: "NO" }},
                alert: () => {{ uiAlertCalls += 1; return "YES"; }}
              }};
              const sandbox = {{
                module: {{ exports: {{}} }},
                exports: {{}},
                SpreadsheetApp: {{
                  getActiveSpreadsheet: () => ss,
                  getUi: () => ui,
                  flush: () => {{}}
                }},
                ScriptApp: {{ getOAuthToken: () => "tok" }},
                UrlFetchApp: {{
                  fetch: () => {{
                    pdfFetchCalls += 1;
                    return {{
                      getResponseCode: () => 200,
                      getBlob: () => ({{ setName: (n) => ({{ name: n }}) }})
                    }};
                  }}
                }},
                DriveApp: {{
                  getFoldersByName: () => ({{ hasNext: () => false }}),
                  createFolder: () => ({{
                    getUrl: () => "https://drive.google.com/drive/folders/f1",
                    createFile: (blob) => {{
                      driveCreateCalls += 1;
                      return {{ getId: () => "file_1", getUrl: () => "https://drive.google.com/file/d/file_1", blob }};
                    }}
                  }})
                }},
                GmailApp: {{
                  createDraft: () => {{ draftCalls += 1; return {{ getId: () => "draft_1" }}; }},
                  sendEmail: () => {{ sendCalls += 1; }}
                }}
              }};
              sandbox.exports = sandbox.module.exports;
              vm.runInNewContext(code, sandbox);
              return {{
                api: sandbox.module.exports,
                sheet,
                stats: () => ({{ pdfFetchCalls, driveCreateCalls, uiAlertCalls, draftCalls, sendCalls }})
              }};
            }}

            // 1. Invalid email MUST fail BEFORE PDF fetch, Drive upload, or YES/NO prompt
            for (const badEmail of ["", "   ", "not-an-email"]) {{
              const env1 = runWithCells({{ E5: "INV-01", B6: "Client", B7: badEmail }});
              assert.throws(() => env1.api.exportAndCreateDeliveryDraft(), /email/i);
              assert.strictEqual(env1.stats().pdfFetchCalls, 0);
              assert.strictEqual(env1.stats().driveCreateCalls, 0);

              const env2 = runWithCells({{ E5: "INV-01", B6: "Client", B7: badEmail }});
              assert.throws(() => env2.api.exportAndSendDeliveryEmail(), /email/i);
              assert.strictEqual(env2.stats().uiAlertCalls, 0);
              assert.strictEqual(env2.stats().pdfFetchCalls, 0);
              assert.strictEqual(env2.stats().driveCreateCalls, 0);
            }}

            // 2. Whitespace-only fallbacks in readSheetMeta_ and buildDeliveryEmailPayload_
            const envWs = runWithCells({{ E5: "   ", B6: "   ", B7: "buyer@example.com", E15: "   " }});
            const meta = envWs.api.readSheetMeta_(envWs.sheet);
            assert.strictEqual(meta.docCode, "Sheet_Fallback");
            const payload = envWs.api.buildDeliveryEmailPayload_("   ", "   ", "", "   ");
            assert(payload.subject.includes("DOC-2026"));
            assert(payload.textBody.includes("Quy khach / Customer"));

            // 3. Hardened dot-only / traversal filename sanitization
            assert.strictEqual(envWs.api.sanitizeFileName_("."), "invoice");
            assert.strictEqual(envWs.api.sanitizeFileName_(".."), "invoice");
            assert.strictEqual(envWs.api.sanitizeFileName_("../../../etc/passwd"), "etc_passwd");
            assert.strictEqual(envWs.api.sanitizeFileName_("   "), "invoice");

            // 4. exportAndDeliverByConfig respects CONFIG.SEND_IMMEDIATELY === false (Draft only)
            const res = envWs.api.exportAndDeliverByConfig();
            assert.strictEqual(res.mail.mode, "draft");
            assert.strictEqual(envWs.stats().draftCalls, 1);
            assert.strictEqual(envWs.stats().sendCalls, 0);
            console.log("OK");
            """
        )
        self.assertEqual(out, "OK")

    def test_r3_polish_apps_script_whitespace_bank_config(self) -> None:
        out = run_node_script(
            f"""
            const assert = require("assert");
            const fs = require("fs");
            const vm = require("vm");
            const code = fs.readFileSync({json.dumps(str(self.GS_FILE))}, "utf8");
            const mod = {{ exports: {{}} }};
            vm.runInNewContext(code, {{ module: mod, exports: mod.exports }});
            const api = mod.exports;

            // Whitespace-only bank config & driveUrl must omit bank block and Drive link cleanly
            api.CONFIG.BANK_ID = "   ";
            api.CONFIG.ACCOUNT_NO = "  \\t ";
            api.CONFIG.ACCOUNT_NAME = "   ";
            const blankMail = api.buildDeliveryEmailPayload_("Buyer", "INV-2026-01", "   ", "500,000 VND");
            assert.strictEqual(blankMail.textBody.includes("STK:"), false);
            assert.strictEqual(blankMail.htmlBody.includes("STK:"), false);
            assert.strictEqual(blankMail.textBody.includes("Account Holder"), false);
            assert.strictEqual(blankMail.htmlBody.includes("Account Holder"), false);
            assert.strictEqual(blankMail.textBody.includes("Link Google Drive"), false);
            assert.strictEqual(blankMail.htmlBody.includes("Link Google Drive"), false);

            // Padded bank config renders trimmed values & omits blank Account Holder
            api.CONFIG.BANK_ID = " MB ";
            api.CONFIG.ACCOUNT_NO = " 123456 ";
            api.CONFIG.ACCOUNT_NAME = "   ";
            const trimmedMail = api.buildDeliveryEmailPayload_("Buyer", "INV-2026-02", " https://drive.google.com/file/d/abc ", "500,000 VND");
            assert(trimmedMail.textBody.includes("MB - STK: 123456"));
            assert(trimmedMail.htmlBody.includes("MB - STK: 123456"));
            assert.strictEqual(trimmedMail.textBody.includes("Account Holder"), false);
            assert(trimmedMail.htmlBody.includes('href="https://drive.google.com/file/d/abc"'));
            console.log("OK");
            """
        )
        self.assertEqual(out, "OK")

    def test_guardrail_no_unverified_account_holder_name(self) -> None:
        # Check all M2 text files and scripts
        scan_files = list(PRODUCTS_DIR.rglob("*")) + [SCRIPTS_DIR / "build_releases.py"]
        for fpath in scan_files:
            if not fpath.is_file():
                continue
            if fpath.suffix.lower() == ".xlsx":
                with zipfile.ZipFile(fpath, "r") as zf:
                    blob = zf.read("xl/sharedStrings.xml").decode("utf-8", errors="ignore")
            elif fpath.suffix.lower() in (".html", ".md", ".py", ".gs", ".js", ".txt", ".json"):
                blob = fpath.read_text(encoding="utf-8", errors="ignore")
            else:
                continue

            for bad_name in BANNED_HOLDER_NAMES:
                self.assertNotIn(bad_name, blob, f"Unverified account holder name '{bad_name}' found in {fpath}")
            for hype in BANNED_HYPE:
                self.assertNotIn(hype, blob.lower(), f"Banned hype phrase '{hype}' found in {fpath}")

        # Verify CUSTOM_SETUP_BRIEF.md meets Contract #1 & Coordinator Guardrail #1
        brief = self.SETUP_BRIEF.read_text(encoding="utf-8")
        for token in ("590,000", "295,000", "890,000", "445,000", "AIS SETUP590", "AIS SETUP890", "0343814123", "baviet0502@gmail.com"):
            self.assertIn(token, brief)
        self.assertIn("VietQR", brief)


# =============================================================================
# F15: Batch Release Packager
# =============================================================================

class TestBatchReleasePackagerF15(unittest.TestCase):
    def test_build_all_releases_4_zips_and_manifest_sha256(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dist:
            results = build_releases.build_all_releases(
                PRODUCTS_DIR,
                Path(tmp_dist),
                env={"AIS_BUILD_TIMESTAMP": "2026-11-29T12:00:00Z", "AIS_RELEASE_VERSION": "2.0.0"},
            )
            self.assertEqual(len(results), 4)
            expected_slugs = [
                "billcraft-pro",
                "freelance-scope-shield-kit",
                "smallshop-profit-margin-calc",
                "combo-tong-ket-2026",
            ]
            self.assertEqual([r["slug"] for r in results], expected_slugs)

            for item in results:
                self.assertEqual(set(item.keys()), {"slug", "version", "zip_path", "sha256", "size_bytes", "files"})
                zp = Path(item["zip_path"])
                self.assertTrue(zp.is_file())
                raw_zip = zp.read_bytes()
                self.assertEqual(item["size_bytes"], len(raw_zip))
                self.assertEqual(item["sha256"], hashlib.sha256(raw_zip).hexdigest())

                with zipfile.ZipFile(zp, "r") as zf:
                    self.assertIsNone(zf.testzip())
                    members = zf.namelist()
                    self.assertEqual(len(members), len(set(members)), f"Duplicate arcnames in {zp.name}")
                    manifest_path = f"{item['slug']}/manifest.json"
                    self.assertIn(manifest_path, members)

                    manifest = json.loads(zf.read(manifest_path).decode("utf-8"))
                    self.assertEqual(set(manifest.keys()), {"slug", "version", "built_at", "files"})
                    self.assertEqual(manifest["slug"], item["slug"])
                    self.assertEqual(manifest["version"], "2.0.0")
                    self.assertEqual(manifest["built_at"], "2026-11-29T12:00:00Z")
                    self.assertEqual(manifest["files"], item["files"])

                    # Bijective check between ZIP payload entries and manifest["files"]
                    payload_members = sorted(m for m in members if m != manifest_path)
                    manifest_paths = sorted(f["path"] for f in manifest["files"])
                    self.assertEqual(payload_members, manifest_paths)

                    # Cryptographic verification of every single member
                    for entry in manifest["files"]:
                        self.assertEqual(set(entry.keys()), {"path", "sha256", "size_bytes"})
                        data = zf.read(entry["path"])
                        self.assertEqual(entry["size_bytes"], len(data))
                        self.assertEqual(entry["sha256"], hashlib.sha256(data).hexdigest())

    def test_combo_zip_bundles_all_assets_zero_collisions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dist:
            results = build_releases.build_all_releases(
                PRODUCTS_DIR,
                Path(tmp_dist),
                env={"AIS_BUILD_TIMESTAMP": "2026-11-29T12:00:00Z"},
            )
            combo = next(r for r in results if r["slug"] == "combo-tong-ket-2026")
            with zipfile.ZipFile(combo["zip_path"], "r") as zf:
                names = set(zf.namelist())
                self.assertEqual(len(names), len(zf.namelist()))
                required_members = {
                    "combo-tong-ket-2026/CUSTOM_SETUP_BRIEF.md",
                    "combo-tong-ket-2026/USER_GUIDE.md",
                    "combo-tong-ket-2026/manifest.json",
                    "combo-tong-ket-2026/apps-script/AutoInvoiceAndDriveDelivery.gs",
                    "combo-tong-ket-2026/apps-script/SETUP_GUIDE_APPS_SCRIPT.md",
                    "combo-tong-ket-2026/workbooks/So_S1a_S2a_HKD_TT152_2025.xlsx",
                    "combo-tong-ket-2026/workbooks/Shopee_TikTok_2026_Va_Ke_Hoach_Tet_2027.xlsx",
                    "combo-tong-ket-2026/apps/billcraft-pro/index.html",
                    "combo-tong-ket-2026/apps/billcraft-pro/USER_GUIDE.md",
                    "combo-tong-ket-2026/apps/freelance-scope-shield-kit/index.html",
                    "combo-tong-ket-2026/apps/freelance-scope-shield-kit/USER_GUIDE.md",
                    "combo-tong-ket-2026/apps/freelance-scope-shield-kit/templates/contract-vi.md",
                    "combo-tong-ket-2026/apps/freelance-scope-shield-kit/templates/contract-en.md",
                    "combo-tong-ket-2026/apps/smallshop-profit-margin-calc/index.html",
                    "combo-tong-ket-2026/apps/smallshop-profit-margin-calc/USER_GUIDE.md",
                }
                self.assertTrue(required_members.issubset(names), f"Missing combo members: {required_members - names}")

    def test_exclusions_and_cli_json_mode(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_root:
            tmp_products = Path(tmp_root) / "products"
            tmp_dist = Path(tmp_root) / "dist"
            shutil.copytree(PRODUCTS_DIR, tmp_products)

            # Drop decoy excluded files inside products copy
            (tmp_products / "billcraft-pro" / "sales_page_vietqr.html").write_text("<h1>Decoy</h1>", encoding="utf-8")
            (tmp_products / "billcraft-pro" / ".DS_Store").write_bytes(b"\x00\x01")
            pycache = tmp_products / "combo-tong-ket-2026" / "__pycache__"
            pycache.mkdir(exist_ok=True)
            (pycache / "generate_workbooks.cpython-312.pyc").write_bytes(b"pyc")

            res = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS_DIR / "build_releases.py"),
                    "--products-dir",
                    str(tmp_products),
                    "--dist-dir",
                    str(tmp_dist),
                    "--json",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            parsed = json.loads(res.stdout)
            self.assertEqual(len(parsed), 4)

            for item in parsed:
                with zipfile.ZipFile(item["zip_path"], "r") as zf:
                    for member in zf.namelist():
                        self.assertNotIn("sales_page_vietqr.html", member)
                        self.assertNotIn("generate_workbooks.py", member)
                        self.assertNotIn(".DS_Store", member)
                        self.assertNotIn("__pycache__", member)
                        self.assertFalse(member.endswith(".pyc"))

    def test_deterministic_zip_sha256_and_gitignored_dist(self) -> None:
        ts_env = {"AIS_BUILD_TIMESTAMP": "2026-11-29T18:00:00Z", "AIS_RELEASE_VERSION": "2.0.0"}
        with tempfile.TemporaryDirectory() as td1, tempfile.TemporaryDirectory() as td2:
            r1 = build_releases.build_all_releases(PRODUCTS_DIR, Path(td1), env=ts_env)
            r2 = build_releases.build_all_releases(PRODUCTS_DIR, Path(td2), env=ts_env)
            self.assertEqual(
                [(x["slug"], x["sha256"], x["size_bytes"]) for x in r1],
                [(x["slug"], x["sha256"], x["size_bytes"]) for x in r2],
            )

        gitignore = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8")
        self.assertIn("dist/", gitignore)
        repo_dist = REPO_ROOT / "dist"
        if repo_dist.exists():
            self.assertEqual(list(repo_dist.iterdir()), [], "Repo dist/ must stay clean during tests")

    def test_r2_remediation_d13_zip_year_clamp_whitespace_env_and_env_local(self) -> None:
        # 1. Years > 2107 (including leap 2108-02-29 & 9999) and < 1980 never crash and clamp cleanly in UTC
        self.assertEqual(build_releases._parse_zip_timestamp("2108-02-29T01:00:00+07:00"), (2107, 2, 28, 18, 0, 0))
        self.assertEqual(build_releases._parse_zip_timestamp("9999-12-31T23:59:59Z"), (2107, 12, 31, 23, 59, 59))
        self.assertEqual(build_releases._parse_zip_timestamp("1970-01-01T00:00:00Z"), (1980, 1, 1, 0, 0, 0))

        with tempfile.TemporaryDirectory() as tmp_root:
            tmp_products = Path(tmp_root) / "products"
            tmp_dist_far = Path(tmp_root) / "dist_far"
            tmp_dist_ws = Path(tmp_root) / "dist_ws"
            shutil.copytree(PRODUCTS_DIR, tmp_products)

            # Drop .env.local decoy
            (tmp_products / "billcraft-pro" / ".env.local").write_text("SECRET=123\n", encoding="utf-8")

            # Post-2107 timestamp must succeed cleanly without struct.error
            far_res = build_releases.build_all_releases(
                tmp_products,
                tmp_dist_far,
                env={"AIS_BUILD_TIMESTAMP": "2108-01-01T00:00:00Z", "AIS_RELEASE_VERSION": "2.0.1"},
            )
            self.assertEqual(len(far_res), 4)
            for item in far_res:
                with zipfile.ZipFile(item["zip_path"], "r") as zf:
                    for info in zf.infolist():
                        self.assertGreaterEqual(info.date_time[0], 1980)
                        self.assertLessEqual(info.date_time[0], 2107)
                        self.assertNotIn(".env.local", info.filename)

            # Whitespace-only env vars must fall back cleanly instead of writing empty version/built_at
            ws_res = build_releases.build_all_releases(
                tmp_products,
                tmp_dist_ws,
                env={"AIS_BUILD_TIMESTAMP": "   ", "AIS_RELEASE_VERSION": "   "},
            )
            for item in ws_res:
                self.assertEqual(item["version"], build_releases.DEFAULT_VERSION)
                with zipfile.ZipFile(item["zip_path"], "r") as zf:
                    manifest = json.loads(zf.read(f"{item['slug']}/manifest.json").decode("utf-8"))
                    self.assertEqual(manifest["version"], build_releases.DEFAULT_VERSION)
                    self.assertTrue(manifest["built_at"].strip(), "manifest.built_at must not be blank")

    def test_r3_polish_zip_timestamp_overflow_boundary_wraps(self) -> None:
        # UTC conversion wrapping past year 9999 or before year 0001 must clamp cleanly instead of OverflowError
        self.assertEqual(build_releases._parse_zip_timestamp("9999-12-31T23:59:59-05:00"), (2107, 12, 31, 23, 59, 59))
        self.assertEqual(build_releases._parse_zip_timestamp("0001-01-01T00:00:00+05:00"), (1980, 1, 1, 0, 0, 0))

        with tempfile.TemporaryDirectory() as tmp_dist:
            results = build_releases.build_all_releases(
                PRODUCTS_DIR,
                Path(tmp_dist),
                env={"AIS_BUILD_TIMESTAMP": "9999-12-31T23:59:59-05:00", "AIS_RELEASE_VERSION": "2.0.2"},
            )
            self.assertEqual(len(results), 4)
            for item in results:
                with zipfile.ZipFile(item["zip_path"], "r") as zf:
                    self.assertIsNone(zf.testzip())
                    for info in zf.infolist():
                        self.assertGreaterEqual(info.date_time[0], 1980)
                        self.assertLessEqual(info.date_time[0], 2107)


if __name__ == "__main__":
    unittest.main()
