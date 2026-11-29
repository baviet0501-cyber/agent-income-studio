"""Tier 2 E2E (Boundary/Edge/Negative): Combo Tổng Kết 2026 OOXML & Batch Packager (F14–F15)."""

from __future__ import annotations

import shutil
import tempfile
import unittest
import zipfile
from pathlib import Path

from tests.e2e._helpers import (
    DOWNLOADABLE_SLUGS,
    REPO_ROOT,
    assert_file_exists,
    check_js_syntax,
    import_contract_symbol,
    inspect_release_zip,
    run_cli,
)
from tests.e2e._ooxml import inspect_xlsx

COMBO_DIR = REPO_ROOT / "products" / "combo-tong-ket-2026"
XLSX_S1A_S2A = COMBO_DIR / "So_S1a_S2a_HKD_TT152_2025.xlsx"
XLSX_SHOPEE_TET = COMBO_DIR / "Shopee_TikTok_2026_Va_Ke_Hoach_Tet_2027.xlsx"
BUILD_RELEASES_SCRIPT = REPO_ROOT / "scripts" / "build_releases.py"


class TestTier2ComboAndPackager(unittest.TestCase):
    """Tier 2 edge and structural integrity tests for F14 & F15."""

    def test_t2_cp_01_excludes_sales_page_vietqr_and_junk(self) -> None:
        """[F15, Contract §2] Packager excludes sales_page_vietqr.html and __pycache__/*.pyc from ZIPs & manifests."""
        build_fn = import_contract_symbol("scripts.build_releases", "build_all_releases", "[F15]")
        with tempfile.TemporaryDirectory(prefix="ais_cp_excl_") as tmp:
            tmp_path = Path(tmp)
            fake_products = tmp_path / "products"
            shutil.copytree(REPO_ROOT / "products", fake_products)

            # Inject synthetic sales_page_vietqr.html and __pycache__/junk.pyc into every product dir
            product_subdirs = [p for p in fake_products.iterdir() if p.is_dir()]
            self.assertTrue(product_subdirs, "[F15] No product subdirectories found")
            for pdir in product_subdirs:
                (pdir / "sales_page_vietqr.html").write_text("<html>SHOULD NOT BE PACKAGED</html>", encoding="utf-8")
                pc = pdir / "__pycache__"
                pc.mkdir(exist_ok=True)
                (pc / "junk.pyc").write_bytes(b"\x00\x01\x02")

            dist_dir = tmp_path / "dist"
            build_fn(fake_products, dist_dir)
            zips = sorted(dist_dir.glob("*-release.zip"))
            self.assertTrue(zips, "[F15] No release ZIPs produced")
            for zp in zips:
                info = inspect_release_zip(zp, req_tag="[F15] exclusion")
                for m in info["members"]:
                    self.assertNotIn("__pycache__", m, f"[F15] __pycache__ leaked into {zp.name}: {m}")
                    self.assertFalse(m.endswith(".pyc"), f"[F15] .pyc leaked into {zp.name}: {m}")

    def test_t2_cp_02_deterministic_file_hashes_across_runs(self) -> None:
        """[F15] Running build_all_releases twice produces 100% identical per-file sha256 & size_bytes in every manifest."""
        build_fn = import_contract_symbol("scripts.build_releases", "build_all_releases", "[F15]")
        with tempfile.TemporaryDirectory(prefix="ais_cp_det_") as tmp:
            d1 = Path(tmp) / "run1"
            d2 = Path(tmp) / "run2"
            build_fn(REPO_ROOT / "products", d1)
            build_fn(REPO_ROOT / "products", d2)

            for slug in DOWNLOADABLE_SLUGS:
                i1 = inspect_release_zip(d1 / f"{slug}-release.zip", req_tag="[F15] det1")
                i2 = inspect_release_zip(d2 / f"{slug}-release.zip", req_tag="[F15] det2")
                self.assertEqual(
                    i1["files"],
                    i2["files"],
                    f"[F15] Non-deterministic file hashes/sizes across runs for {slug}",
                )

    def test_t2_cp_03_empty_and_missing_products_dir(self) -> None:
        """[F15] Empty --products-dir returns [] or raises clean FileNotFoundError/ValueError without broken ZIPs; missing dir fails cleanly."""
        build_fn = import_contract_symbol("scripts.build_releases", "build_all_releases", "[F15]")
        assert_file_exists(BUILD_RELEASES_SCRIPT, "[F15]")
        with tempfile.TemporaryDirectory(prefix="ais_cp_empty_") as tmp:
            empty_prod = Path(tmp) / "empty_products"
            empty_prod.mkdir()
            dist1 = Path(tmp) / "dist1"
            try:
                res = build_fn(empty_prod, dist1)
            except (FileNotFoundError, ValueError):
                res = []
            self.assertEqual(res, [], f"[F15] Expected [] or clean FileNotFoundError for empty products dir, got {res}")
            if dist1.exists():
                self.assertEqual(list(dist1.glob("*.zip")), [], "[F15] Broken ZIP created for empty products dir")

            missing_prod = Path(tmp) / "does_not_exist"
            dist2 = Path(tmp) / "dist2"
            proc = run_cli(
                ["--products-dir", str(missing_prod), "--dist-dir", str(dist2)],
                script=BUILD_RELEASES_SCRIPT,
            )
            self.assertNotEqual(proc.returncode, 0, "[F15] Non-existent --products-dir should exit non-zero")
            if dist2.exists():
                self.assertEqual(list(dist2.glob("*.zip")), [], "[F15] Broken ZIP created for missing products dir")

    def test_t2_cp_04_nested_nonexistent_dist_dir_created(self) -> None:
        """[F15] --dist-dir <tmp>/a/b/c automatically creates nested parent directories and exits 0."""
        assert_file_exists(BUILD_RELEASES_SCRIPT, "[F15]")
        with tempfile.TemporaryDirectory(prefix="ais_cp_nested_") as tmp:
            nested = Path(tmp) / "a" / "b" / "c"
            proc = run_cli(
                ["--products-dir", "products", "--dist-dir", str(nested), "--json"],
                script=BUILD_RELEASES_SCRIPT,
            )
            self.assertEqual(
                proc.returncode,
                0,
                f"[F15] Nested --dist-dir failed (rc={proc.returncode}): {proc.stderr[:300]}",
            )
            self.assertTrue(nested.is_dir())
            self.assertGreaterEqual(len(list(nested.glob("*-release.zip"))), 4)

    def test_t2_cp_05_xlsx_relationships_and_formula_syntax_integrity(self) -> None:
        """[F14] Every OOXML relationship resolves to an existing member and every <f> formula has balanced parens."""
        for wb in (XLSX_S1A_S2A, XLSX_SHOPEE_TET):
            info = inspect_xlsx(wb, req_tag="[F14]")
            self.assertEqual(
                info.broken_rels,
                (),
                f"[F14] Unresolved OOXML relationship(s) in {wb.name}: {info.broken_rels}",
            )
            self.assertEqual(
                info.unbalanced_formulas,
                (),
                f"[F14] Unbalanced formula parentheses in {wb.name}: {info.unbalanced_formulas}",
            )

    def test_t2_cp_06_xlsx_shared_strings_index_bounds(self) -> None:
        """[F14] Every <c t='s'><v>idx</v></c> in both workbooks is strictly within [0, len(sharedStrings))."""
        for wb in (XLSX_S1A_S2A, XLSX_SHOPEE_TET):
            info = inspect_xlsx(wb, req_tag="[F14]")
            self.assertEqual(
                info.oob_shared_string_refs,
                (),
                f"[F14] Out-of-bounds sharedStrings index in {wb.name}: {info.oob_shared_string_refs}",
            )

    def test_t2_cp_07_combo_zip_embedded_artifacts_remain_valid(self) -> None:
        """[F14, F15] Extracting .xlsx workbooks & .gs script from combo-tong-ket-2026-release.zip preserves full integrity."""
        build_fn = import_contract_symbol("scripts.build_releases", "build_all_releases", "[F14/F15]")
        with tempfile.TemporaryDirectory(prefix="ais_cp_extract_") as tmp:
            tmp_path = Path(tmp)
            dist_dir = tmp_path / "dist"
            unpack_dir = tmp_path / "unpack"
            build_fn(REPO_ROOT / "products", dist_dir)

            combo_zip = dist_dir / "combo-tong-ket-2026-release.zip"
            inspect_release_zip(combo_zip, req_tag="[F14/F15]")
            with zipfile.ZipFile(combo_zip, "r") as zf:
                zf.extractall(unpack_dir)

            xlsx_files = sorted(unpack_dir.rglob("*.xlsx"))
            self.assertGreaterEqual(len(xlsx_files), 2, f"[F14/F15] Expected >=2 .xlsx files inside combo ZIP, found {xlsx_files}")
            for xf in xlsx_files:
                info = inspect_xlsx(xf, req_tag="[F14/F15] extracted")
                self.assertEqual(info.error_cells, ())
                self.assertEqual(info.broken_rels, ())
                self.assertEqual(info.oob_shared_string_refs, ())

            gs_files = sorted(unpack_dir.rglob("*.gs"))
            self.assertGreaterEqual(len(gs_files), 1, "[F14/F15] Missing .gs Apps Script inside combo ZIP")
            for gsf in gs_files:
                check_js_syntax(gsf.read_text(encoding="utf-8"), label=f"combo-zip/{gsf.name}")


if __name__ == "__main__":
    unittest.main()
