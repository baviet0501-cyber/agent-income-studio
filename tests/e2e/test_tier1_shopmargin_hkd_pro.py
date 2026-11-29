"""Tier 1 E2E (Happy-Path): ShopMargin & HKD Tax Pro 2026 (F13, PROJECT.md §5)."""

from __future__ import annotations

import csv
import io
import json
import unittest
from decimal import Decimal

from tests.e2e._browser import (
    OfflineBrowserSession,
    assert_no_horizontal_overflow,
    click_action,
    diff_rendered_lines,
    extract_leaf_blocks,
    find_input,
    has_vnd_near,
    parse_roas_values,
    parse_vnd_numbers,
    set_input_value,
    trigger_download,
)
from tests.e2e._helpers import (
    REPO_ROOT,
    assert_file_exists,
    has_tax_disclaimer,
    parse_html_doc,
    validate_all_inline_scripts,
)
from tests.e2e._math_oracle import (
    HKD_2026_VECTORS,
    PIT_2026_VECTORS,
    SHOPEE_TIKTOK_VECTORS,
    ShopeeTikTokInput,
    oracle_hkd_2026_tax,
    oracle_pit_2026_5_bracket,
    oracle_reverse_price_for_target_profit,
    oracle_shopee_tiktok_expected_profit,
    round_2dp,
    round_vnd,
)

SHOPMARGIN_DIR = REPO_ROOT / "products" / "smallshop-profit-margin-calc"
SHOPMARGIN_HTML = SHOPMARGIN_DIR / "index.html"
SHOPMARGIN_GUIDE = SHOPMARGIN_DIR / "USER_GUIDE.md"


_COMM_PCT_PATTERNS = [r"phí cố định ngành hàng|commission|ngành hàng.*%"]
_PAY_PCT_PATTERNS = [r"phí thanh toán|payment\s*fee"]
_SVC_PCT_PATTERNS = [r"voucher\s*xtra|phí.*dịch vụ|service\s*fee"]
_SINGLE_FEE_PCT_PATTERNS = [r"tổng phí sàn|phí sàn|platform\s*fee|tổng phí"]
_FIXED_ORDER_FEE_PATTERNS = [r"hạ tầng|mỗi đơn|fixed\s*order|order\s*fee|cố định/đơn"]
_SAVE_SKU_PATTERNS = [r"(?:lưu|thêm|save|add).{0,25}sku|lưu sản phẩm"]
_CATALOG_TAB_PATTERNS = [r"danh mục.*sku|bảng.*sku|sku\s*list|catalog"]

_PIT_MONTHLY_CARD_RX = r"thuế\s*tncn\s*/\s*tháng|monthly\s*pit|thuế\s*tncn\s*phải\s*nộp|pit\s*payable"
_HKD_REFUND_CARD_RX = r"được\s*hoàn|hoàn\s*/\s*bù\s*trừ|hoàn\s*thuế|hoàn:|refundable|refund\b"
_HKD_CURRENCY_VAL_RX = r"^(?=.*\d).*(?:₫|vnđ|\bvnd\b|\d\s*đ(?=$|[\s,.;:)\]])|\$)"
_ROAS_BE_CARD_RX = r"roas\s*hòa\s*vốn|break[- ]?even\s*roas"


def _read_total_platform_fee_pct(page) -> float:
    """Sum split platform fee % components (commission + payment + service) or read single platform fee %."""
    def _num(loc, label: str) -> float:
        raw = loc.input_value().strip().replace(",", ".")
        try:
            return float(raw)
        except ValueError as exc:
            raise AssertionError(f"[F13] Expected numeric value for {label}, got {raw!r}") from exc

    comm = find_input(page, _COMM_PCT_PATTERNS, numeric_only=True)
    pay = find_input(page, _PAY_PCT_PATTERNS, numeric_only=True)
    svc = find_input(page, _SVC_PCT_PATTERNS, numeric_only=True)
    if comm is not None and (pay is not None or svc is not None):
        total = _num(comm, "commission %")
        if pay is not None:
            total += _num(pay, "payment fee %")
        if svc is not None:
            total += _num(svc, "service/voucher fee %")
        return total

    single = find_input(page, _SINGLE_FEE_PCT_PATTERNS, numeric_only=True)
    if single is None:
        raise AssertionError("[F13] Missing numeric platform fee % input(s)")
    return _num(single, "platform fee %")


def _fill_margin_inputs(page, vec: ShopeeTikTokInput) -> None:
    """Semantically populate the Shopee/TikTok 2026 margin inputs (supports both split and combined platform fee %)."""
    missing: list[str] = []

    # 1. Platform fee % (either split commission + payment + service OR single combined platform_fee_pct)
    comm = find_input(page, _COMM_PCT_PATTERNS, numeric_only=True)
    pay = find_input(page, _PAY_PCT_PATTERNS, numeric_only=True)
    svc = find_input(page, _SVC_PCT_PATTERNS, numeric_only=True)
    if comm is not None and (pay is not None or svc is not None):
        if not set_input_value(page, _COMM_PCT_PATTERNS, str(vec.platform_fee_pct), numeric_only=True):
            missing.append("commission %")
        if pay is not None and not set_input_value(page, _PAY_PCT_PATTERNS, "0", numeric_only=True):
            missing.append("payment fee %")
        if svc is not None and not set_input_value(page, _SVC_PCT_PATTERNS, "0", numeric_only=True):
            missing.append("service fee %")
    else:
        if not set_input_value(page, _SINGLE_FEE_PCT_PATTERNS, str(vec.platform_fee_pct), numeric_only=True):
            missing.append("platform_fee_pct")

    fields = [
        ([r"giá bán|selling\s*price|price\b"], vec.price),
        ([r"giá vốn|cogs|cost\s*of\s*goods|nhập hàng"], vec.cogs),
        (_FIXED_ORDER_FEE_PATTERNS, vec.fixed_order_fee),
        ([r"thuế.*sàn|thuế.*khấu|tax.*withhold|1\.5%|nđ\s*117"], vec.tax_withhold_pct),
        ([r"voucher\s*của\s*shop|voucher\s*shop|shop\s*voucher|mã giảm|khuyến mãi"], vec.voucher_shop),
        ([r"affiliate|tiếp thị|koc|kol"], vec.affiliate_pct),
        ([r"đóng gói|pack|bao bì|packaging"], vec.pack_cost),
        ([r"quảng cáo|ads|chi phí ads|marketing"], vec.ads_per_order),
        ([r"tỷ lệ hoàn|hoàn\s*/\s*boom|hoàn hàng|return\s*rate|bom hàng"], vec.return_rate_pct),
        ([r"ship.*hoàn|phí hoàn|reverse\s*ship|vận chuyển hoàn"], vec.reverse_ship_cost),
        ([r"bị hỏng|hư hỏng|hàng hỏng|damaged"], vec.damaged_return_pct),
    ]
    for patterns, val in fields:
        if not set_input_value(page, patterns, str(val), numeric_only=True):
            missing.append(patterns[0])
    if missing:
        raise AssertionError(
            f"[F13] Could not semantically locate ShopMargin input field(s): {missing}"
        )
    page.wait_for_timeout(120)


class TestTier1ShopMarginHkdPro(unittest.TestCase):
    """Tier 1 feature coverage for ShopMargin & HKD Tax Pro 2026 (F13)."""

    def test_t1_sm_01_non_stub_offline_syntax_and_mandatory_disclaimer(self) -> None:
        """[F13, Guardrail #5] Full production app (>15KB), valid JS, offline load, USER_GUIDE.md & tax disclaimer."""
        assert_file_exists(SHOPMARGIN_HTML, "[F13]")
        assert_file_exists(SHOPMARGIN_GUIDE, "[F13]")
        html_text = SHOPMARGIN_HTML.read_text(encoding="utf-8")
        self.assertGreater(
            len(html_text.encode("utf-8")),
            15_000,
            f"[F13] ShopMargin Pro HTML is still a stub ({len(html_text)} bytes)",
        )
        validate_all_inline_scripts(html_text, label="smallshop-profit-margin-calc/index.html")

        with OfflineBrowserSession() as session:
            page = session.open_file(SHOPMARGIN_HTML)
            session.assert_no_page_errors("[F13] offline load")
            rendered = page.locator("body").inner_text()
            if not has_tax_disclaimer(rendered):
                click_action(page, [r"hkd|hộ kinh doanh|thuế\s*2026|tncn|s1a"])
                page.wait_for_timeout(120)
                rendered = page.locator("body").inner_text()
            self.assertTrue(
                has_tax_disclaimer(rendered),
                "[F13/Guardrail #5] Mandatory Vietnam 2026 reference-only tax disclaimer "
                "(thuedientu.gdt.gov.vn / eTax Mobile) is not visibly rendered on initial view or Tax tab!",
            )

    def test_t1_sm_02_shopee_tiktok_2026_presets_18_to_28_plus(self) -> None:
        """[F13] 2026 Shopee & TikTok Shop presets configure >=18%–28%+ total platform fees and 1.5% tax withholding."""
        assert_file_exists(SHOPMARGIN_HTML, "[F13]")
        with OfflineBrowserSession() as session:
            page = session.open_file(SHOPMARGIN_HTML)
            tax_loc = find_input(
                page, [r"thuế.*sàn|thuế.*khấu|tax.*withhold|1\.5%|nđ\s*117"], numeric_only=True
            )
            self.assertIsNotNone(tax_loc, "[F13] Missing numeric 1.5% tax withholding input")

            def _parse_float(loc, label):
                raw = loc.input_value().strip().replace(",", ".")
                try:
                    return float(raw)
                except ValueError as exc:
                    raise AssertionError(f"[F13] Expected numeric value for {label}, got {raw!r}") from exc

            clicked_shopee = click_action(page, [r"shopee.*2026|shopee\b"])
            self.assertTrue(clicked_shopee, "[F13] Missing Shopee 2026 preset control")
            page.wait_for_timeout(100)
            shopee_fee = _read_total_platform_fee_pct(page)
            self.assertGreaterEqual(
                shopee_fee,
                18.0,
                f"[F13] Shopee 2026 preset total platform fee % too low (<18%): {shopee_fee}%",
            )

            clicked_tiktok = click_action(page, [r"tiktok.*2026|tiktok\b"])
            self.assertTrue(clicked_tiktok, "[F13] Missing TikTok Shop 2026 preset control")
            page.wait_for_timeout(100)
            tiktok_fee = _read_total_platform_fee_pct(page)
            self.assertGreaterEqual(
                tiktok_fee,
                18.0,
                f"[F13] TikTok 2026 preset total platform fee % too low (<18%): {tiktok_fee}%",
            )

            tax_val = _parse_float(tax_loc, "tax withholding %")
            self.assertAlmostEqual(tax_val, 1.5, places=1, msg=f"[F13] Expected 1.5% tax default, got {tax_val}")
            session.assert_no_page_errors("[F13] presets")

    def test_t1_sm_03_golden_shopee_and_tiktok_profit_and_be_roas(self) -> None:
        """[F13, §5] Golden Vectors T1-ST-01 (32,540 VND / ROAS 4.17) and T1-ST-02 (60,993 VND / ROAS 3.63)."""
        assert_file_exists(SHOPMARGIN_HTML, "[F13]")
        with OfflineBrowserSession() as session:
            page = session.open_file(SHOPMARGIN_HTML)
            for vec_id in ("T1-ST-01", "T1-ST-02"):
                vec = SHOPEE_TIKTOK_VECTORS[vec_id]
                expected = oracle_shopee_tiktok_expected_profit(vec)
                _fill_margin_inputs(page, vec)
                rendered = page.locator("body").inner_text()

                exp_profit = round_vnd(expected.expected_net_profit)
                self.assertTrue(
                    has_vnd_near(rendered, exp_profit, tolerance=2),
                    f"[F13/{vec_id}] Expected net profit ≈ {exp_profit:,} VND not found in UI output",
                )
                assert expected.break_even_roas is not None
                exp_roas = float(round_2dp(expected.break_even_roas))
                roas_vals = parse_roas_values(rendered)
                self.assertTrue(
                    any(abs(r - exp_roas) <= 0.03 for r in roas_vals),
                    f"[F13/{vec_id}] Expected Break-even ROAS ≈ {exp_roas:.2f}x, parsed={roas_vals}",
                )
            session.assert_no_page_errors("[F13] golden vectors")

    def test_t1_sm_04_reverse_pricing_solver_roundtrip(self) -> None:
        """[F13, §5] Reverse pricing solver finds P* ≈ 250,000 VND for T1-ST-01 target profit 32,540 VND."""
        assert_file_exists(SHOPMARGIN_HTML, "[F13]")
        vec = SHOPEE_TIKTOK_VECTORS["T1-ST-01"]
        expected_p = round_vnd(oracle_reverse_price_for_target_profit(vec, Decimal("32540")) or Decimal("0"))
        self.assertEqual(expected_p, 250_000)

        with OfflineBrowserSession() as session:
            page = session.open_file(SHOPMARGIN_HTML)
            _fill_margin_inputs(page, vec)
            # Trigger reverse pricing tab if separated
            click_action(page, [r"định giá ngược|reverse\s*pric|tính giá bán"])
            # Support BOTH target-margin % (32,540 / 240,000 = 13.56% -> 250,000 VND) AND target-profit VND (32,540 -> 250,000 VND)
            margin_loc = find_input(
                page, [r"biên lãi mục tiêu|target\s*margin|mục tiêu.*%"], numeric_only=True
            )
            if margin_loc is not None:
                # For T1-ST-01: expected profit = 32,540 on net_rev = 240,000 -> 13.56% target margin
                set_input_value(
                    page,
                    [r"biên lãi mục tiêu|target\s*margin|mục tiêu.*%"],
                    "13.56",
                    numeric_only=True,
                    required=True,
                    req_tag="[F13]",
                )
            else:
                set_input_value(
                    page,
                    [r"lợi nhuận mục tiêu|target\s*(?:profit|net)|mục tiêu.*lãi|desired\s*profit"],
                    "32540",
                    numeric_only=True,
                    required=True,
                    req_tag="[F13]",
                )
            page.wait_for_timeout(150)
            rendered = page.locator("body").inner_text()
            self.assertTrue(
                has_vnd_near(rendered, 250_000, tolerance=600),
                f"[F13] Reverse pricing solver did not output ≈ 250,000 VND for T1-ST-01 target",
            )
            session.assert_no_page_errors("[F13] reverse pricing")

    def test_t1_sm_05_multi_sku_localstorage_csv_json_and_print(self) -> None:
        """[F13] Multi-SKU table persists in localStorage, exports CSV & JSON downloads, and includes print CSS."""
        assert_file_exists(SHOPMARGIN_HTML, "[F13]")
        css = parse_html_doc(SHOPMARGIN_HTML.read_text(encoding="utf-8")).all_css
        self.assertIn("@media print", css, "[F13] Missing @media print CSS")

        with OfflineBrowserSession() as session:
            page = session.open_file(SHOPMARGIN_HTML)
            for sku_name, price in (("SKU-AO-TET-01", "250000"), ("SKU-GIAY-TET-02", "350000")):
                set_input_value(
                    page,
                    [r"tên sản phẩm|tên.*sku|mã.*sku|product\s*name|sku"],
                    sku_name,
                    exclude_select=True,
                    required=True,
                    req_tag="[F13]",
                )
                set_input_value(
                    page,
                    [r"giá bán|selling\s*price|price\b"],
                    price,
                    numeric_only=True,
                    required=True,
                    req_tag="[F13]",
                )
                click_action(page, _SAVE_SKU_PATTERNS, required=True, req_tag="[F13]")
                page.wait_for_timeout(100)

            page.reload(wait_until="load")
            page.wait_for_timeout(150)
            # Switch to Catalog / SKU List tab if tabbed
            click_action(page, _CATALOG_TAB_PATTERNS)
            page.wait_for_timeout(100)
            reloaded = page.locator("body").inner_text()
            self.assertIn("SKU-AO-TET-01", reloaded, "[F13] Saved SKU #1 lost on reload")
            self.assertIn("SKU-GIAY-TET-02", reloaded, "[F13] Saved SKU #2 lost on reload")

            _, csv_text = trigger_download(
                page, [r"xuất\s*csv|export\s*csv|\bcsv\b"], encoding="utf-8-sig", req_tag="[F13] CSV"
            )
            rows = list(csv.reader(io.StringIO(csv_text)))
            self.assertGreaterEqual(len(rows), 2, "[F13] Exported SKU CSV has <2 rows")

            _, json_text = trigger_download(
                page, [r"xuất\s*json|export\s*json|sao lưu\s*json|\bjson\b"], encoding="utf-8", req_tag="[F13] JSON"
            )
            parsed = json.loads(json_text)
            self.assertTrue(parsed, "[F13] Exported SKU JSON is empty")
            session.assert_no_page_errors("[F13] multi-SKU & export")

    def test_t1_sm_06_hkd_multi_channel_under_1b_s1a_and_refund(self) -> None:
        """[F13, §5] Vector T1-HKD-01 (400M+200M+150M+50M = 800M) vs zero baseline: Exempt, S1a-HKD, 9,000,000 VND 1.5% refund."""
        assert_file_exists(SHOPMARGIN_HTML, "[F13]")
        s, t, f, o = HKD_2026_VECTORS["T1-HKD-01"]
        expected = oracle_hkd_2026_tax(s, t, f, o)
        self.assertEqual(round_vnd(expected.refundable_platform_tax), 9_000_000)

        with OfflineBrowserSession() as session:
            page = session.open_file(SHOPMARGIN_HTML)
            click_action(page, [r"hkd|hộ kinh doanh|thuế\s*2026|s1a|hoàn thuế"])
            page.wait_for_timeout(100)

            # 1. Clear pre-populated defaults to zero baseline so frozen/disconnected HKD inputs cannot vacuously pass
            for pat in ([r"shopee"], [r"tiktok"], [r"fb|facebook|zalo"], [r"offline|tại quán|trực tiếp|cửa hàng"]):
                self.assertTrue(set_input_value(page, pat, "0"), f"[F13] Missing HKD input matching {pat}")
            page.wait_for_timeout(120)
            txt_zero = page.locator("body").inner_text()
            zero_refund_blocks = extract_leaf_blocks(
                page, _HKD_REFUND_CARD_RX, value_pattern=_HKD_CURRENCY_VAL_RX, max_len=110
            )
            self.assertTrue(zero_refund_blocks, "[F13/T1-HKD-01] Missing visible HKD refund KPI card at zero baseline")
            zero_refund_nums = parse_vnd_numbers("\n".join(zero_refund_blocks))
            self.assertTrue(
                len(zero_refund_nums) >= 1 and all(n == 0 for n in zero_refund_nums),
                f"[F13/T1-HKD-01] Zero HKD baseline did not clear refund KPI card to 0: nums={zero_refund_nums!r}, blocks={zero_refund_blocks!r}",
            )

            # 2. Fill T1-HKD-01 (800M total, 600M platform -> 9,000,000 VND refund)
            self.assertTrue(set_input_value(page, [r"shopee"], str(s)), "[F13] Missing HKD Shopee revenue input")
            self.assertTrue(set_input_value(page, [r"tiktok"], str(t)), "[F13] Missing HKD TikTok revenue input")
            self.assertTrue(set_input_value(page, [r"fb|facebook|zalo"], str(f)), "[F13] Missing HKD FB/Zalo revenue input")
            self.assertTrue(set_input_value(page, [r"offline|tại quán|trực tiếp|cửa hàng"], str(o)), "[F13] Missing HKD Offline revenue input")
            page.wait_for_timeout(150)

            rendered = page.locator("body").inner_text()
            _, added_800m = diff_rendered_lines(txt_zero, rendered)
            self.assertTrue(
                has_vnd_near(added_800m, 800_000_000, tolerance=5),
                f"[F13/T1-HKD-01] Total 800,000,000 VND did not appear in updated lines vs zero baseline; added={added_800m!r}",
            )
            self.assertIn("S1a-HKD", rendered, "[F13/T1-HKD-01] Expected S1a-HKD mandatory book for 800M revenue")
            refund_800_blocks = extract_leaf_blocks(
                page, _HKD_REFUND_CARD_RX, value_pattern=_HKD_CURRENCY_VAL_RX, max_len=110
            )
            self.assertTrue(refund_800_blocks, "[F13/T1-HKD-01] Missing visible HKD refund KPI card for 800M revenue")
            self.assertTrue(
                has_vnd_near("\n".join(refund_800_blocks), 9_000_000, tolerance=5),
                f"[F13/T1-HKD-01] Expected 9,000,000 VND refundable 1.5% platform tax in refund card; blocks={refund_800_blocks!r}",
            )
            self.assertTrue(
                any(k in rendered.lower() for k in ("miễn thuế", "exempt", "dưới 1 tỷ", "không phải nộp")),
                "[F13/T1-HKD-01] Missing exempt status indicator for 800M <= 1B VND",
            )
            session.assert_no_page_errors("[F13] HKD 800M")

    def test_t1_sm_07_pit_5_bracket_with_dependents_and_insurance(self) -> None:
        """[F13, §5] 2026 5-bracket PIT vectors T1-PIT-02 (2,500,000) and T1-PIT-03 (8,500,000) verified in Monthly PIT KPI card."""
        assert_file_exists(SHOPMARGIN_HTML, "[F13]")
        with OfflineBrowserSession() as session:
            page = session.open_file(SHOPMARGIN_HTML)
            click_action(page, [r"tncn|pit\b|thu nhập cá nhân|5\s*bậc|luật\s*109"])
            page.wait_for_timeout(100)

            for vec_id in ("T1-PIT-02", "T1-PIT-03"):
                gross, deps, ins = PIT_2026_VECTORS[vec_id]
                expected = oracle_pit_2026_5_bracket(gross, deps, ins)
                self.assertTrue(
                    set_input_value(page, [r"thu nhập.*tháng|lương\s*gross|gross|thu nhập chịu|tổng thu nhập"], str(gross)),
                    f"[F13/{vec_id}] Missing PIT gross monthly income input",
                )
                self.assertTrue(
                    set_input_value(page, [r"người phụ thuộc|dependents?|npt"], str(deps)),
                    f"[F13/{vec_id}] Missing PIT dependents input",
                )
                self.assertTrue(
                    set_input_value(page, [r"bảo hiểm|bhxh|insurance"], str(ins)),
                    f"[F13/{vec_id}] Missing PIT insurance deduction input",
                )
                page.wait_for_timeout(150)

                exp_pit = round_vnd(expected.monthly_pit)
                pit_card = extract_leaf_blocks(page, _PIT_MONTHLY_CARD_RX, value_pattern=r"\d")
                self.assertTrue(pit_card, f"[F13/{vec_id}] Missing visible Monthly PIT payable KPI card")
                self.assertTrue(
                    has_vnd_near("\n".join(pit_card), exp_pit, tolerance=2),
                    f"[F13/{vec_id}] Expected monthly PIT = {exp_pit:,} VND in PIT KPI card; blocks={pit_card!r}",
                )
            session.assert_no_page_errors("[F13] 5-bracket PIT")

    def test_t1_sm_08_mobile_responsiveness_all_tabs(self) -> None:
        """[F13] Zero horizontal overflow at 375x812 across Margin, HKD, and PIT tabs/sections."""
        assert_file_exists(SHOPMARGIN_HTML, "[F13]")
        with OfflineBrowserSession() as session:
            page = session.open_file(SHOPMARGIN_HTML)
            assert_no_horizontal_overflow(page, viewport=(375, 812), context="[F13] Margin view")
            if click_action(page, [r"hkd|hộ kinh doanh|thuế\s*2026"]):
                assert_no_horizontal_overflow(page, viewport=(375, 812), context="[F13] HKD view")
            if click_action(page, [r"tncn|pit\b|thu nhập cá nhân|5\s*bậc"]):
                assert_no_horizontal_overflow(page, viewport=(375, 812), context="[F13] PIT view")
            session.assert_no_page_errors("[F13] mobile responsiveness")


if __name__ == "__main__":
    unittest.main()
