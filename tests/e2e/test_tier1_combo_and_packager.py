"""Tier 1 E2E (Happy-Path): Flagship Combo Tổng Kết 2026 & Tết 2027 + Batch Release Packager (F14–F15)."""

from __future__ import annotations

import hashlib
import re
import tempfile
import unittest
from pathlib import Path

from tests.e2e._helpers import (
    DOWNLOADABLE_SLUGS,
    REPO_ROOT,
    assert_file_exists,
    assert_repo_dirs_unchanged,
    check_js_syntax,
    contains_vnd_amount,
    has_tax_disclaimer,
    import_contract_symbol,
    inspect_release_zip,
    parse_json_stdout,
    run_cli,
    snapshot_repo_dirs,
)
from tests.e2e._ooxml import inspect_xlsx

COMBO_DIR = REPO_ROOT / "products" / "combo-tong-ket-2026"
XLSX_S1A_S2A = COMBO_DIR / "So_S1a_S2a_HKD_TT152_2025.xlsx"
XLSX_SHOPEE_TET = COMBO_DIR / "Shopee_TikTok_2026_Va_Ke_Hoach_Tet_2027.xlsx"
BUILD_RELEASES_SCRIPT = REPO_ROOT / "scripts" / "build_releases.py"


def _find_apps_script_gs() -> Path:
    return next(COMBO_DIR.rglob("AutoInvoiceAndDriveDelivery.gs"), COMBO_DIR / "AutoInvoiceAndDriveDelivery.gs")


class TestTier1ComboAndPackager(unittest.TestCase):
    """Tier 1 feature coverage for Flagship Combo 2026 (F14) and Batch Release Packager (F15)."""

    def test_t1_cp_01_xlsx_s1a_s2a_hkd_ooxml_formulas_and_disclaimer(self) -> None:
        """[F14, Guardrail #5] So_S1a_S2a_HKD_TT152_2025.xlsx passes OOXML, has live formulas, zero errors & disclaimer."""
        info = inspect_xlsx(XLSX_S1A_S2A, req_tag="[F14]")
        self.assertGreaterEqual(len(info.sheet_names), 2, f"[F14] Expected >=2 sheets in {XLSX_S1A_S2A.name}, got {info.sheet_names}")
        self.assertGreaterEqual(len(info.formulas), 3, f"[F14] Expected live Excel <f> formulas in {XLSX_S1A_S2A.name}, found {len(info.formulas)}")
        formulas_upper = " ".join(info.formulas).upper()
        self.assertTrue(
            "SUM" in formulas_upper or "IF" in formulas_upper,
            f"[F14] Expected SUM/IF live formulas in S1a/S2a workbook, found: {info.formulas[:8]}",
        )
        self.assertEqual(info.error_cells, (), f"[F14] Excel error cells found: {info.error_cells}")
        self.assertEqual(info.broken_rels, (), f"[F14] Broken OOXML relationships: {info.broken_rels}")
        self.assertTrue(
            has_tax_disclaimer(info.all_text),
            "[F14/Guardrail #5] So_S1a_S2a_HKD_TT152_2025.xlsx missing mandatory reference-only tax disclaimer "
            "(thuedientu.gdt.gov.vn / eTax Mobile)",
        )

    def test_t1_cp_02_xlsx_shopee_tiktok_tet_2027_ooxml_formulas_and_disclaimer(self) -> None:
        """[F14, Guardrail #5] Shopee_TikTok_2026_Va_Ke_Hoach_Tet_2027.xlsx passes OOXML, has live formulas & disclaimer."""
        info = inspect_xlsx(XLSX_SHOPEE_TET, req_tag="[F14]")
        self.assertGreaterEqual(len(info.sheet_names), 2, f"[F14] Expected >=2 sheets in {XLSX_SHOPEE_TET.name}, got {info.sheet_names}")
        self.assertGreaterEqual(len(info.formulas), 3, f"[F14] Expected live Excel <f> formulas in {XLSX_SHOPEE_TET.name}")
        self.assertEqual(info.error_cells, (), f"[F14] Excel error cells found: {info.error_cells}")
        self.assertEqual(info.broken_rels, (), f"[F14] Broken OOXML relationships: {info.broken_rels}")
        lower_all = info.all_text.lower()
        self.assertTrue(
            any(k in lower_all for k in ("shopee", "tiktok", "tết", "tet", "2027")),
            "[F14] Shopee/TikTok Tết 2027 workbook missing expected domain terms",
        )
        self.assertTrue(
            has_tax_disclaimer(info.all_text),
            "[F14/Guardrail #5] Shopee_TikTok_2026_Va_Ke_Hoach_Tet_2027.xlsx missing mandatory tax disclaimer",
        )

    def test_t1_cp_03_apps_script_syntax_and_workflow(self) -> None:
        """[F14] AutoInvoiceAndDriveDelivery.gs passes node --check, implements PDF->Drive->Gmail, and has zero secrets."""
        gs_path = assert_file_exists(_find_apps_script_gs(), "[F14]")
        code = gs_path.read_text(encoding="utf-8")
        self.assertGreater(len(code), 500, "[F14] AutoInvoiceAndDriveDelivery.gs is too short / stub")
        check_js_syntax(code, label="AutoInvoiceAndDriveDelivery.gs")

        self.assertIn("DriveApp", code, "[F14] Apps Script must use DriveApp for Drive storage")
        self.assertTrue(
            "GmailApp" in code or "MailApp" in code,
            "[F14] Apps Script must use GmailApp or MailApp for Gmail delivery/drafts",
        )
        self.assertTrue(
            "SpreadsheetApp" in code or "DocumentApp" in code,
            "[F14] Apps Script must use SpreadsheetApp or DocumentApp for invoice/sheet generation",
        )
        self.assertIn("pdf", code.lower(), "[F14] Apps Script must generate/attach PDF")
        self.assertIsNone(
            re.search(r"AIza[0-9A-Za-z\-_]{35}|sk-[0-9A-Za-z]{20,}|ghp_[0-9A-Za-z]{30,}", code),
            "[F14] Hardcoded API key/secret detected in AutoInvoiceAndDriveDelivery.gs",
        )

    def test_t1_cp_04_setup_24h_intake_kit_present(self) -> None:
        """[F14] 24h Custom Setup Intake Kit exists in products/combo-tong-ket-2026/ covering 24h SLA and 590k/890k tiers."""
        assert_file_exists(COMBO_DIR, "[F14]")
        intake_candidates = [
            p
            for p in COMBO_DIR.rglob("*")
            if p.is_file()
            and p.suffix.lower() in (".md", ".html", ".txt")
            and any(k in p.name.lower() for k in ("setup", "intake", "24h", "may-do", "may_do"))
        ]
        self.assertTrue(
            intake_candidates,
            f"[F14] No 24h Setup Intake Kit file found under {COMBO_DIR}",
        )
        combined = "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in intake_candidates)
        lower = combined.lower()
        self.assertRegex(
            lower,
            r"\b24\s*(?:h|giờ|hours?)\b",
            "[F14] Intake kit missing explicit 24h SLA mention",
        )
        self.assertTrue(
            contains_vnd_amount(combined, 590000) and contains_vnd_amount(combined, 890000),
            "[F14] Intake kit missing 590,000 / 890,000 VND 24h Setup pricing tiers",
        )
        self.assertTrue(
            any(k in lower for k in ("logo", "vietqr", "ngân hàng", "bank", "màu", "brand")),
            "[F14] Intake kit missing brand/bank intake fields",
        )

    def test_t1_cp_05_build_releases_python_api(self) -> None:
        """[F15, Contract §2] build_all_releases(products_dir, dist_dir) returns exact schema for all 4 releases."""
        before = snapshot_repo_dirs()
        build_fn = import_contract_symbol("scripts.build_releases", "build_all_releases", "[F15/Contract §2]")
        with tempfile.TemporaryDirectory(prefix="ais_e2e_rel_api_") as tmp_dir:
            dist_dir = Path(tmp_dir) / "dist"
            results = build_fn(REPO_ROOT / "products", dist_dir)
            self.assertIsInstance(results, list, "[F15] build_all_releases must return list[dict]")
            by_slug = {r["slug"]: r for r in results}
            for slug in DOWNLOADABLE_SLUGS:
                self.assertIn(slug, by_slug, f"[F15] Missing release slug {slug!r} in {list(by_slug)}")
                entry = by_slug[slug]
                for key in ("slug", "version", "zip_path", "sha256", "size_bytes", "files"):
                    self.assertIn(key, entry, f"[F15/Contract §2] Missing key {key!r} in release entry {entry}")
                zp = Path(entry["zip_path"])
                self.assertTrue(zp.exists(), f"[F15] Returned zip_path does not exist: {zp}")
                raw = zp.read_bytes()
                self.assertEqual(entry["sha256"], hashlib.sha256(raw).hexdigest())
                self.assertEqual(entry["size_bytes"], len(raw))
        assert_repo_dirs_unchanged(before, context="[F15] build_all_releases Python API")

    def test_t1_cp_06_build_releases_cli_json(self) -> None:
        """[F15, Contract §2] scripts/build_releases.py --products-dir products --dist-dir <tmp> --json exits 0."""
        assert_file_exists(BUILD_RELEASES_SCRIPT, "[F15]")
        before = snapshot_repo_dirs()
        with tempfile.TemporaryDirectory(prefix="ais_e2e_rel_cli_") as tmp_dir:
            dist_dir = Path(tmp_dir) / "dist"
            proc = run_cli(
                ["--products-dir", "products", "--dist-dir", str(dist_dir), "--json"],
                script=BUILD_RELEASES_SCRIPT,
            )
            data = parse_json_stdout(proc, "[F15/Contract §2] scripts/build_releases.py --json")
            releases = data if isinstance(data, list) else data.get("releases") or data.get("results") or []
            slugs = {r["slug"] for r in releases if isinstance(r, dict) and "slug" in r}
            for slug in DOWNLOADABLE_SLUGS:
                self.assertIn(slug, slugs, f"[F15] CLI JSON missing slug {slug!r}; got {slugs}")
        assert_repo_dirs_unchanged(before, context="[F15] build_releases CLI")

    def test_t1_cp_07_zip_manifests_exact_keys_and_per_file_sha256(self) -> None:
        """[F15, Contract §2] Every built release ZIP has exact manifest keys, valid per-file SHA256s, no sales_page_vietqr.html."""
        build_fn = import_contract_symbol("scripts.build_releases", "build_all_releases", "[F15/Contract §2]")
        with tempfile.TemporaryDirectory(prefix="ais_e2e_rel_zip_") as tmp_dir:
            dist_dir = Path(tmp_dir) / "dist"
            build_fn(REPO_ROOT / "products", dist_dir)
            for slug in DOWNLOADABLE_SLUGS:
                zp = dist_dir / f"{slug}-release.zip"
                info = inspect_release_zip(zp, req_tag=f"[F15/{slug}]")
                self.assertEqual(info["manifest"]["slug"], slug)
                self.assertTrue(str(info["manifest"]["version"]).strip())
                self.assertTrue(str(info["manifest"]["built_at"]).strip())
                self.assertGreaterEqual(len(info["members"]), 1)


if __name__ == "__main__":
    unittest.main()
