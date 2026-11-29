"""Tier 3 E2E (Cross-Feature Combinations): Pro Apps <-> Free Live Tools <-> OOXML .xlsx <-> Apps Script."""

from __future__ import annotations

import hashlib
import re
import unittest
import zipfile

from tests.e2e._browser import (
    OfflineBrowserSession,
    click_action,
    extract_leaf_blocks,
    has_vnd_near,
    set_input_value,
)
from tests.e2e._helpers import (
    CANONICAL_OFFERS,
    DEFAULT_ACCOUNT_NO,
    DEFAULT_EMAIL,
    REPO_ROOT,
    IsolatedStudioEnv,
    assert_file_exists,
    contains_forbidden_holder_name,
    contains_vnd_amount,
    import_contract_symbol,
    inspect_release_zip,
    parse_html_doc,
    validate_all_inline_scripts,
)
from tests.e2e._math_oracle import (
    SHOPEE_TIKTOK_VECTORS,
    oracle_hkd_2026_tax,
    oracle_shopee_tiktok_expected_profit,
    round_vnd,
)
from tests.e2e._ooxml import inspect_xlsx

BILLCRAFT_HTML = REPO_ROOT / "products" / "billcraft-pro" / "index.html"
SCOPE_HTML = REPO_ROOT / "products" / "freelance-scope-shield-kit" / "index.html"
SHOPMARGIN_HTML = REPO_ROOT / "products" / "smallshop-profit-margin-calc" / "index.html"
COMBO_DIR = REPO_ROOT / "products" / "combo-tong-ket-2026"
XLSX_S1A_S2A = COMBO_DIR / "So_S1a_S2a_HKD_TT152_2025.xlsx"
XLSX_SHOPEE_TET = COMBO_DIR / "Shopee_TikTok_2026_Va_Ke_Hoach_Tet_2027.xlsx"


def _find_apps_script_gs():
    return next(COMBO_DIR.rglob("AutoInvoiceAndDriveDelivery.gs"), COMBO_DIR / "AutoInvoiceAndDriveDelivery.gs")


class TestTier3ProductsMathUx(unittest.TestCase):
    """Tier 3 cross-feature combination tests across M2 Pro apps, M3 free tools, OOXML workbooks & GAS."""

    def test_t3_pm_01_bilingual_a4_print_persistence_and_export_across_all_three_pro_apps(self) -> None:
        """[F11+F12+F13] All 3 Pro HTML apps consistently support VI/EN, @media print/@page, localStorage, export & valid JS."""
        for name, path in (
            ("billcraft-pro", BILLCRAFT_HTML),
            ("freelance-scope-shield-kit", SCOPE_HTML),
            ("smallshop-profit-margin-calc", SHOPMARGIN_HTML),
        ):
            assert_file_exists(path, f"[T3/{name}]")
            html_text = path.read_text(encoding="utf-8")
            lower = html_text.lower()
            doc = parse_html_doc(html_text)
            validate_all_inline_scripts(html_text, label=f"products/{name}/index.html")
            self.assertIn("@media print", doc.all_css, f"[T3] {name} missing @media print CSS")
            self.assertIn("localstorage", lower, f"[T3] {name} missing localStorage persistence")
            self.assertTrue(
                any(k in lower for k in ("export", "xuất", "download", "csv", "json", "markdown")),
                f"[T3] {name} missing structured export capability",
            )
            self.assertTrue(
                any(
                    re.search(r"\ben\b|english|vi\s*/\s*en|tiếng anh", b["text"], re.I)
                    for b in doc.buttons
                )
                or any(
                    k in lower
                    for k in ("data-en", "data-i18n", "setlang", "togglelang", "vi/en", "bilingual")
                ),
                f"[T3] {name} missing bilingual VI/EN switcher control",
            )

    def test_t3_pm_02_billcraft_pro_vs_billcraft_lite_capabilities_and_vietqr_consistency(self) -> None:
        """[F11<->F17] BillCraft Pro & Free BillCraft Lite share invoice/print/VietQR core; Pro adds offline EMVCo, logo, address book & guide."""
        build_sf = import_contract_symbol("scripts.build_storefront", "build_storefront", "[T3/M3]")
        assert_file_exists(BILLCRAFT_HTML, "[T3/F11]")
        assert_file_exists(BILLCRAFT_HTML.parent / "USER_GUIDE.md", "[T3/F11]")

        with IsolatedStudioEnv() as sandbox:
            build_sf(output_dir=sandbox.docs_dir, env=sandbox.clean_env())
            lite_html = assert_file_exists(sandbox.docs_dir / "tools" / "billcraft-lite.html", "[T3/F17]").read_text(encoding="utf-8")
            pro_html = BILLCRAFT_HTML.read_text(encoding="utf-8")
            pro_doc = parse_html_doc(pro_html)

            for label, txt in (("pro", pro_html), ("lite", lite_html)):
                self.assertIn("@media print", parse_html_doc(txt).all_css, f"[T3] {label} missing print CSS")
                self.assertIn("vietqr", txt.lower(), f"[T3] {label} missing VietQR")

            pro_lower = pro_html.lower()
            self.assertGreater(len(pro_html), len(lite_html), "[T3] BillCraft Pro should be richer than Free Lite tool")
            has_logo_file_input = any(
                inp.get("type", "").lower() == "file"
                and ("image" in inp.get("accept", "").lower() or "logo" in inp.get("id", "").lower())
                for inp in pro_doc.inputs
            )
            self.assertTrue(
                has_logo_file_input or bool(re.search(r"\blogo\b", pro_doc.visible_text, re.I)),
                "[T3] BillCraft Pro missing image/logo upload input or visible logo control",
            )
            self.assertTrue(any(k in pro_lower for k in ("signature", "chữ ký")))
            self.assertTrue(any(k in pro_lower for k in ("csv", "export")))

    def test_t3_pm_03_scope_shield_pro_vs_scope_estimator_and_md_templates(self) -> None:
        """[F12<->F17] Scope Shield Pro, standalone .md contract templates & Free Scope Estimator align on milestones/CR/IP/kill-fee."""
        build_sf = import_contract_symbol("scripts.build_storefront", "build_storefront", "[T3/M3]")
        assert_file_exists(SCOPE_HTML, "[T3/F12]")
        md_templates = [
            p for p in SCOPE_HTML.parent.rglob("*.md") if p.name.upper() != "USER_GUIDE.MD"
        ]
        self.assertGreaterEqual(len(md_templates), 1, "[T3/F12] Missing standalone .md contract templates")

        with IsolatedStudioEnv() as sandbox:
            build_sf(output_dir=sandbox.docs_dir, env=sandbox.clean_env())
            est_html = assert_file_exists(sandbox.docs_dir / "tools" / "scope-estimator.html", "[T3/F17]").read_text(encoding="utf-8").lower()

        pro_lower = SCOPE_HTML.read_text(encoding="utf-8").lower()
        tpl_lower = "\n".join(p.read_text(encoding="utf-8").lower() for p in md_templates)

        for corpus_name, text in (("pro", pro_lower), ("templates", tpl_lower)):
            self.assertTrue(any(k in text for k in ("milestone", "đợt")), f"[T3] {corpus_name} missing milestones")
            self.assertTrue(any(k in text for k in ("kill fee", "hủy", "cancellation")), f"[T3] {corpus_name} missing kill fee")
            self.assertTrue(any(k in text for k in ("sở hữu trí tuệ", "intellectual property", "bản quyền")), f"[T3] {corpus_name} missing IP clause")
        self.assertTrue(any(k in est_html for k in ("milestone", "đợt", "change", "phát sinh", "scope")))

    def test_t3_pm_04_shopee_tiktok_margin_feeds_hkd_1b_threshold_and_1_5pct_refund_across_html_and_xlsx(self) -> None:
        """[F13<->F14<->F17, §5] Reference scenario (27,680 VND/order -> 840M/yr -> S1a-HKD + 12.6M refund) matches across Pro, Free Tool & .xlsx."""
        vec = SHOPEE_TIKTOK_VECTORS["T3-ST-HKD"]
        st_res = oracle_shopee_tiktok_expected_profit(vec)
        self.assertEqual(round_vnd(st_res.expected_net_profit), 27_680)
        hkd_res = oracle_hkd_2026_tax(840_000_000, 0, 0, 0)
        self.assertTrue(hkd_res.exempt)
        self.assertEqual(hkd_res.mandatory_book, "S1a-HKD")
        self.assertEqual(round_vnd(hkd_res.refundable_platform_tax), 12_600_000)

        # Verify ShopMargin Pro live calculation on T3-ST-HKD + 840M HKD
        assert_file_exists(SHOPMARGIN_HTML, "[T3/F13]")
        from tests.e2e.test_tier1_shopmargin_hkd_pro import (
            _HKD_CURRENCY_VAL_RX,
            _HKD_REFUND_CARD_RX,
            _fill_margin_inputs,
        )

        with OfflineBrowserSession() as session:
            page = session.open_file(SHOPMARGIN_HTML)
            _fill_margin_inputs(page, vec)
            self.assertTrue(
                has_vnd_near(page.locator("body").inner_text(), 27_680, tolerance=2),
                "[T3/F13] ShopMargin Pro did not compute 27,680 VND expected profit for T3-ST-HKD",
            )
            click_action(page, [r"hkd|hộ kinh doanh|thuế\s*2026|s1a"], required=True, req_tag="[T3/F13]")
            page.wait_for_timeout(100)
            set_input_value(page, [r"shopee"], "840000000", numeric_only=True, required=True, req_tag="[T3/F13]")
            set_input_value(page, [r"tiktok"], "0", numeric_only=True, required=True, req_tag="[T3/F13]")
            set_input_value(page, [r"fb|facebook|zalo"], "0", numeric_only=True, required=True, req_tag="[T3/F13]")
            set_input_value(page, [r"offline|tại quán|trực tiếp|cửa hàng"], "0", numeric_only=True, required=True, req_tag="[T3/F13]")
            page.wait_for_timeout(120)
            hkd_txt = page.locator("body").inner_text()
            self.assertIn("S1a-HKD", hkd_txt)
            refund_blocks = extract_leaf_blocks(
                page, _HKD_REFUND_CARD_RX, value_pattern=_HKD_CURRENCY_VAL_RX, max_len=110
            )
            self.assertTrue(refund_blocks, "[T3/F13] Missing visible HKD refund KPI card for 840M revenue")
            self.assertTrue(
                has_vnd_near("\n".join(refund_blocks), 12_600_000, tolerance=5),
                f"[T3/F13] Missing 12,600,000 VND 1.5% refund in HKD refund KPI card; blocks={refund_blocks!r}",
            )
            session.assert_no_page_errors("[T3] ShopMargin <-> HKD parity")

        # Verify Free Tool visible UI and OOXML workbooks encode same 1B threshold & 1.5% rate
        build_sf = import_contract_symbol("scripts.build_storefront", "build_storefront", "[T3/M3]")
        with IsolatedStudioEnv() as sandbox:
            build_sf(output_dir=sandbox.docs_dir, env=sandbox.clean_env())
            free_txt = (sandbox.docs_dir / "tools" / "shopee-hkd-2026.html").read_text(encoding="utf-8")
            free_doc = parse_html_doc(free_txt)
            self.assertIn("S1a-HKD", free_doc.visible_text)
            self.assertRegex(
                free_doc.visible_text,
                r"1[.,]5\s*%",
                "[T3/F17] Free tool visible UI missing 1.5% platform-withheld tax indicator",
            )

        wb1 = inspect_xlsx(XLSX_S1A_S2A, req_tag="[T3/F14]")
        wb2 = inspect_xlsx(XLSX_SHOPEE_TET, req_tag="[T3/F14]")
        combined_formulas = " ".join(wb1.formulas + wb2.formulas)
        self.assertTrue(
            "1000000000" in combined_formulas or "1E9" in combined_formulas.upper() or "0.015" in combined_formulas,
            f"[T3/F14] Combo .xlsx formulas missing 1B threshold / 0.015 platform tax rate: {wb1.formulas[:6]}",
        )

    def test_t3_pm_05_combo_xlsx_vietnam_2026_rules_and_packager_byte_parity(self) -> None:
        """[F14<->F15, §5] Combo .xlsx live formulas encode all 2026 HKD/PIT/ROAS rules and match packaged Combo + standalone Pro ZIPs byte-for-byte."""
        wb_hkd = inspect_xlsx(XLSX_S1A_S2A, req_tag="[T3/F14]")
        hkd_formulas = " ".join(wb_hkd.formulas)
        for rule_token, label in (
            ("1000000000", "1B VND HKD exempt threshold"),
            ("3000000000", "3B VND S2a/S2b-S2e threshold"),
            ("10000000000", "10B VND 30% PIT cut cap"),
            ("0.015", "1.5% platform-withheld tax rate"),
            ("0.3", "30% PIT reduction factor"),
            ("6200000", "6.2M VND dependent deduction"),
            ("10000000", "PIT bracket 1 (10M)"),
            ("30000000", "PIT bracket 2 (30M)"),
            ("60000000", "PIT bracket 3 (60M)"),
            ("100000000", "PIT bracket 4 (100M)"),
            ("0.05", "PIT marginal rate 5%"),
            ("0.35", "PIT top marginal rate 35%"),
        ):
            self.assertRegex(
                hkd_formulas,
                rf"(?<![0-9.]){re.escape(rule_token)}(?![0-9.])",
                f"[T3/§5] {XLSX_S1A_S2A.name} live formulas missing {label} ({rule_token!r})",
            )
        for book_token, label in (
            ("S1a-HKD", "S1a-HKD formula output"),
            ("S2a-HKD", "S2a-HKD formula output"),
        ):
            self.assertIn(
                book_token,
                hkd_formulas,
                f"[T3/§5] {XLSX_S1A_S2A.name} live formulas missing {label} ({book_token!r})",
            )
        self.assertRegex(
            wb_hkd.all_text,
            r"(?<![0-9.])15500000(?![0-9.])",
            "[T3/§5] S1a/S2a workbook missing 15.5M VND self deduction",
        )

        wb_tet = inspect_xlsx(XLSX_SHOPEE_TET, req_tag="[T3/F14]")
        tet_formulas = " ".join(wb_tet.formulas)
        self.assertRegex(
            tet_formulas,
            r"(?<![0-9.])0\.015(?![0-9.])",
            "[T3/§5] Shopee/Tet workbook live formulas missing 1.5% platform tax rate",
        )
        self.assertIn('"N/A"', tet_formulas, "[T3/§5] Shopee/Tet workbook live formulas missing N/A break-even ROAS guard")

        build_rel = import_contract_symbol("scripts.build_releases", "build_all_releases", "[T3/F15]")
        with IsolatedStudioEnv() as sandbox:
            build_rel(REPO_ROOT / "products", sandbox.dist_dir)
            with zipfile.ZipFile(sandbox.dist_dir / "combo-tong-ket-2026-release.zip", "r") as czf:
                combo_members = czf.namelist()
                for src_xlsx in (XLSX_S1A_S2A, XLSX_SHOPEE_TET):
                    m = next((x for x in combo_members if x.endswith(src_xlsx.name)), None)
                    self.assertIsNotNone(m, f"[T3/F15] {src_xlsx.name} missing from combo-tong-ket-2026-release.zip")
                    self.assertEqual(
                        hashlib.sha256(czf.read(m)).hexdigest(),
                        hashlib.sha256(src_xlsx.read_bytes()).hexdigest(),
                        f"[T3/F15] Packaged {m} drifted from source {src_xlsx.name}",
                    )
                for slug in ("billcraft-pro", "freelance-scope-shield-kit", "smallshop-profit-margin-calc"):
                    src_sha = hashlib.sha256((REPO_ROOT / "products" / slug / "index.html").read_bytes()).hexdigest()
                    cm = next((x for x in combo_members if x.endswith(f"{slug}/index.html")), None)
                    self.assertIsNotNone(cm, f"[T3/F15] Bundled {slug}/index.html missing from combo ZIP")
                    self.assertEqual(
                        hashlib.sha256(czf.read(cm)).hexdigest(),
                        src_sha,
                        f"[T3/F15] Combo-bundled {slug}/index.html drifted from source",
                    )
                    with zipfile.ZipFile(sandbox.dist_dir / f"{slug}-release.zip", "r") as szf:
                        sm = next((x for x in szf.namelist() if x.endswith("index.html")), None)
                        self.assertIsNotNone(sm, f"[T3/F15] {slug}-release.zip missing index.html")
                        self.assertEqual(
                            hashlib.sha256(szf.read(sm)).hexdigest(),
                            src_sha,
                            f"[T3/F15] Standalone {slug}-release.zip drifted from Combo-bundled copy",
                        )

    def test_t3_pm_06_combo_release_zip_contains_verified_xlsx_apps_script_intake_and_manifest(self) -> None:
        """[F14+F15] Built combo-tong-ket-2026-release.zip bundles verified .xlsx, .gs, Setup Intake Kit & exact SHA256 manifest."""
        build_rel = import_contract_symbol("scripts.build_releases", "build_all_releases", "[T3/F15]")
        with IsolatedStudioEnv() as sandbox:
            build_rel(REPO_ROOT / "products", sandbox.dist_dir)
            info = inspect_release_zip(sandbox.dist_dir / "combo-tong-ket-2026-release.zip", req_tag="[T3/Combo]")
            members_lower = [m.lower() for m in info["members"]]
            self.assertTrue(any("s1a" in m and m.endswith(".xlsx") for m in members_lower))
            self.assertTrue(any("tet" in m and m.endswith(".xlsx") for m in members_lower))
            self.assertTrue(any(m.endswith(".gs") for m in members_lower))
            self.assertTrue(any(any(k in m for k in ("setup", "intake", "24h")) for m in members_lower))

    def test_t3_pm_07_apps_script_setup_brief_and_combo_zip_cross_feature_alignment(self) -> None:
        """[F14<->F15, §1, Guardrail #1] AutoInvoiceAndDriveDelivery.gs safe-draft defaults, CUSTOM_SETUP_BRIEF.md 590k/890k catalog alignment & byte-for-byte Combo ZIP parity."""
        gs_path = assert_file_exists(_find_apps_script_gs(), "[T3/F14]")
        intake_files = sorted(
            p
            for p in COMBO_DIR.rglob("*")
            if p.is_file()
            and p.suffix.lower() in (".md", ".html", ".txt")
            and any(k in p.name.lower() for k in ("setup", "intake", "24h", "may-do", "may_do"))
        )
        if not intake_files:
            intake_files = [assert_file_exists(COMBO_DIR / "CUSTOM_SETUP_BRIEF.md", "[T3/F14]")]
        gs_src = gs_path.read_text(encoding="utf-8")
        brief_txt = "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in intake_files)

        # Safe-by-default Gmail Draft mode & Guardrail #1 (blank buyer bank defaults, zero owner leakage)
        self.assertRegex(
            gs_src,
            r"SEND_IMMEDIATELY\s*:\s*false",
            "[T3/Guardrail] AutoInvoiceAndDriveDelivery.gs must default SEND_IMMEDIATELY to false",
        )
        self.assertIn(
            "createDraft",
            gs_src,
            "[T3/Guardrail] AutoInvoiceAndDriveDelivery.gs must support Gmail Draft creation via createDraft",
        )
        self.assertIsNone(contains_forbidden_holder_name(gs_src), "[T3/Guardrail #1] Unverified holder in Apps Script")
        self.assertNotIn(
            DEFAULT_ACCOUNT_NO,
            gs_src,
            "[T3/Guardrail] Buyer Apps Script template must not hardcode owner bank account number",
        )

        # 24h Setup Intake Kit aligns with CANONICAL_OFFERS (590k/295k, 890k/445k, memos, contacts), GAS & Guardrail #1
        for slug in ("setup-may-do-24h", "setup-automation-24h"):
            offer = CANONICAL_OFFERS[slug]
            self.assertIn(offer["memo"], brief_txt, f"[T3/§1] Setup brief missing {offer['memo']}")
            self.assertTrue(contains_vnd_amount(brief_txt, offer["price_vnd"]), f"[T3/§1] Setup brief missing {offer['price_vnd']:,}")
            self.assertTrue(contains_vnd_amount(brief_txt, offer["deposit_vnd"]), f"[T3/§1] Setup brief missing deposit {offer['deposit_vnd']:,}")
        self.assertIn(DEFAULT_ACCOUNT_NO, brief_txt)
        self.assertIn(DEFAULT_EMAIL, brief_txt)
        self.assertIn("Apps Script", brief_txt)
        self.assertIsNone(contains_forbidden_holder_name(brief_txt), "[T3/Guardrail #1] Unverified holder in Setup Brief")

        # Byte-for-byte SHA256 parity inside built combo-tong-ket-2026-release.zip
        build_rel = import_contract_symbol("scripts.build_releases", "build_all_releases", "[T3/F15]")
        with IsolatedStudioEnv() as sandbox:
            build_rel(REPO_ROOT / "products", sandbox.dist_dir)
            with zipfile.ZipFile(sandbox.dist_dir / "combo-tong-ket-2026-release.zip", "r") as czf:
                for src_file in (gs_path, *intake_files):
                    m = next((x for x in czf.namelist() if x.endswith(src_file.name)), None)
                    self.assertIsNotNone(m, f"[T3/F15] {src_file.name} missing from combo ZIP")
                    self.assertEqual(
                        hashlib.sha256(czf.read(m)).hexdigest(),
                        hashlib.sha256(src_file.read_bytes()).hexdigest(),
                        f"[T3/F15] Packaged {m} drifted from source {src_file.name}",
                    )

    def test_t3_pm_08_repo_wide_html_syntax_charset_viewport_and_no_placeholder_leaks(self) -> None:
        """[M2+M3] Every built storefront HTML page AND all 3 Pro HTML apps pass charset/viewport, node --check & zero TODO/FIXME leaks."""
        build_sf = import_contract_symbol("scripts.build_storefront", "build_storefront", "[T3/M3]")
        with IsolatedStudioEnv() as sandbox:
            build_sf(output_dir=sandbox.docs_dir, env=sandbox.clean_env())
            all_html_pages = [
                sandbox.docs_dir / "index.html",
                sandbox.docs_dir / "tools" / "shopee-hkd-2026.html",
                sandbox.docs_dir / "tools" / "billcraft-lite.html",
                sandbox.docs_dir / "tools" / "scope-estimator.html",
                BILLCRAFT_HTML,
                SCOPE_HTML,
                SHOPMARGIN_HTML,
            ]
            for page_path in all_html_pages:
                assert_file_exists(page_path, "[T3/HTML]")
                txt = page_path.read_text(encoding="utf-8")
                doc = parse_html_doc(txt)
                self.assertTrue(any("charset" in m for m in doc.metas), f"[T3] Missing charset in {page_path}")
                self.assertTrue(
                    any(m.get("name", "").lower() == "viewport" for m in doc.metas),
                    f"[T3] Missing viewport in {page_path}",
                )
                validate_all_inline_scripts(txt, label=str(page_path.name))
                self.assertNotIn("TODO", doc.visible_text, f"[T3] TODO leaked into visible UI of {page_path.name}")
                self.assertNotIn("FIXME", doc.visible_text, f"[T3] FIXME leaked into visible UI of {page_path.name}")


if __name__ == "__main__":
    unittest.main()
