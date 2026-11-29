"""Tier 2 E2E (Boundary/Edge/Negative): ShopMargin & HKD Tax Pro 2026 (F13, PROJECT.md §5)."""

from __future__ import annotations

import csv
import io
import tempfile
import unittest
from pathlib import Path

from tests.e2e._browser import (
    OfflineBrowserSession,
    click_action,
    diff_rendered_lines,
    extract_leaf_blocks,
    has_vnd_near,
    parse_roas_values,
    parse_vnd_numbers,
    set_input_value,
    trigger_download,
)
from tests.e2e._helpers import REPO_ROOT, assert_file_exists
from tests.e2e._math_oracle import (
    HKD_2026_VECTORS,
    PIT_2026_VECTORS,
    SHOPEE_TIKTOK_VECTORS,
    oracle_hkd_2026_tax,
    oracle_pit_2026_5_bracket,
    oracle_shopee_tiktok_expected_profit,
    round_2dp,
    round_vnd,
)
from tests.e2e.test_tier1_shopmargin_hkd_pro import (
    _CATALOG_TAB_PATTERNS,
    _HKD_CURRENCY_VAL_RX,
    _HKD_REFUND_CARD_RX,
    _PIT_MONTHLY_CARD_RX,
    _ROAS_BE_CARD_RX,
    _SAVE_SKU_PATTERNS,
    SHOPMARGIN_HTML,
    _fill_margin_inputs,
)


def _fill_hkd(page, shopee: int, tiktok: int, fb_zalo: int, offline: int) -> None:
    click_action(page, [r"hkd|hộ kinh doanh|thuế\s*2026|s1a|hoàn thuế"])
    page.wait_for_timeout(80)
    ok = (
        set_input_value(page, [r"shopee"], str(shopee))
        and set_input_value(page, [r"tiktok"], str(tiktok))
        and set_input_value(page, [r"fb|facebook|zalo"], str(fb_zalo))
        and set_input_value(page, [r"offline|tại quán|trực tiếp|cửa hàng"], str(offline))
    )
    if not ok:
        raise AssertionError("[F13] Could not locate all 4 HKD multi-channel revenue inputs")
    page.wait_for_timeout(120)


def _fill_pit(page, gross: int, deps: int, ins: int) -> None:
    click_action(page, [r"tncn|pit\b|thu nhập cá nhân|5\s*bậc|luật\s*109"])
    page.wait_for_timeout(80)
    ok = (
        set_input_value(page, [r"thu nhập.*tháng|lương\s*gross|gross|thu nhập chịu|tổng thu nhập"], str(gross))
        and set_input_value(page, [r"người phụ thuộc|dependents?|npt"], str(deps))
        and set_input_value(page, [r"bảo hiểm|bhxh|insurance"], str(ins))
    )
    if not ok:
        raise AssertionError("[F13] Could not locate PIT gross/dependents/insurance inputs")
    page.wait_for_timeout(120)


class TestTier2ShopMarginHkdPro(unittest.TestCase):
    """Tier 2 boundary, edge, and security tests for ShopMargin & HKD Tax Pro 2026 (F13)."""

    def test_t2_sm_01_return_rate_0_and_100_boundaries(self) -> None:
        """[F13, §5] Vectors T2-ST-01 (0% return -> +55,000 / ROAS 2.86) and T2-ST-02 (100% return -> -74,000 / ROAS N/A)."""
        assert_file_exists(SHOPMARGIN_HTML, "[F13]")
        with OfflineBrowserSession() as session:
            page = session.open_file(SHOPMARGIN_HTML)

            # 0% return
            v0 = SHOPEE_TIKTOK_VECTORS["T2-ST-01"]
            o0 = oracle_shopee_tiktok_expected_profit(v0)
            _fill_margin_inputs(page, v0)
            txt0 = page.locator("body").inner_text()
            self.assertTrue(has_vnd_near(txt0, round_vnd(o0.expected_net_profit), tolerance=2))
            assert o0.break_even_roas is not None
            exp_r0 = float(round_2dp(o0.break_even_roas))
            self.assertTrue(any(abs(r - exp_r0) <= 0.03 for r in parse_roas_values(txt0)))

            # 100% return
            v100 = SHOPEE_TIKTOK_VECTORS["T2-ST-02"]
            o100 = oracle_shopee_tiktok_expected_profit(v100)
            _fill_margin_inputs(page, v100)
            txt100 = page.locator("body").inner_text()
            self.assertTrue(
                has_vnd_near(txt100, round_vnd(o100.expected_net_profit), tolerance=2),
                f"[F13/T2-ST-02] Expected -74,000 VND at 100% return rate",
            )
            roas_100 = extract_leaf_blocks(page, _ROAS_BE_CARD_RX, value_pattern=r"\d|\bN/A\b", max_len=100)
            self.assertTrue(
                roas_100 and any("N/A" in b for b in roas_100),
                f"[F13/T2-ST-02] Break-even ROAS KPI card must display N/A at 100% return rate; blocks={roas_100!r}",
            )
            session.assert_no_page_errors("[F13] 0%/100% return boundaries")

    def test_t2_sm_02_zero_and_negative_price_boundaries(self) -> None:
        """[F13, §5] Vectors T2-ST-03 (price=0) & T2-ST-04 (price=-100k): zero NaN/Infinity and ROAS N/A."""
        assert_file_exists(SHOPMARGIN_HTML, "[F13]")
        with OfflineBrowserSession() as session:
            page = session.open_file(SHOPMARGIN_HTML)
            for vid in ("T2-ST-03", "T2-ST-04"):
                _fill_margin_inputs(page, SHOPEE_TIKTOK_VECTORS[vid])
                txt = page.locator("body").inner_text()
                self.assertNotIn("NaN", txt, f"[F13/{vid}] NaN rendered")
                self.assertNotIn("Infinity", txt, f"[F13/{vid}] Infinity rendered")
                roas_card = extract_leaf_blocks(page, _ROAS_BE_CARD_RX, value_pattern=r"\d|\bN/A\b", max_len=100)
                self.assertTrue(
                    roas_card and any("N/A" in b for b in roas_card),
                    f"[F13/{vid}] Break-even ROAS KPI card must display N/A for non-positive price; blocks={roas_card!r}",
                )
            session.assert_no_page_errors("[F13] zero/negative price")

    def test_t2_sm_03_voucher_exceeding_price_clamped_zero(self) -> None:
        """[F13, §5] Vector T2-ST-05 (price=100k, voucher=150k -> net_rev clamped to 0, profit=-55,200, ROAS=N/A)."""
        assert_file_exists(SHOPMARGIN_HTML, "[F13]")
        vec = SHOPEE_TIKTOK_VECTORS["T2-ST-05"]
        exp = oracle_shopee_tiktok_expected_profit(vec)
        with OfflineBrowserSession() as session:
            page = session.open_file(SHOPMARGIN_HTML)
            _fill_margin_inputs(page, vec)
            txt = page.locator("body").inner_text()
            self.assertTrue(
                has_vnd_near(txt, round_vnd(exp.expected_net_profit), tolerance=2),
                f"[F13/T2-ST-05] Expected -55,200 VND when voucher > price",
            )
            roas_card = extract_leaf_blocks(page, _ROAS_BE_CARD_RX, value_pattern=r"\d|\bN/A\b", max_len=100)
            self.assertTrue(
                roas_card and any("N/A" in b for b in roas_card),
                f"[F13/T2-ST-05] Break-even ROAS KPI card must display N/A when voucher > price; blocks={roas_card!r}",
            )
            session.assert_no_page_errors("[F13] voucher > price")

    def test_t2_sm_04_damaged_returns_0_50_100_exact_steps(self) -> None:
        """[F13, §5] Vectors T2-ST-06/07/08: damaged returns 0/50/100% step profit 78,000 -> 68,000 -> 58,000."""
        assert_file_exists(SHOPMARGIN_HTML, "[F13]")
        with OfflineBrowserSession() as session:
            page = session.open_file(SHOPMARGIN_HTML)
            for vid in ("T2-ST-06", "T2-ST-07", "T2-ST-08"):
                vec = SHOPEE_TIKTOK_VECTORS[vid]
                exp = oracle_shopee_tiktok_expected_profit(vec)
                _fill_margin_inputs(page, vec)
                txt = page.locator("body").inner_text()
                self.assertTrue(
                    has_vnd_near(txt, round_vnd(exp.expected_net_profit), tolerance=2),
                    f"[F13/{vid}] Expected {round_vnd(exp.expected_net_profit):,} VND",
                )
                assert exp.break_even_roas is not None
                exp_roas = float(round_2dp(exp.break_even_roas))
                self.assertTrue(
                    any(abs(r - exp_roas) <= 0.03 for r in parse_roas_values(txt)),
                    f"[F13/{vid}] Expected ROAS ≈ {exp_roas:.2f}x",
                )
            session.assert_no_page_errors("[F13] damaged returns step")

    def test_t2_sm_05_unprofitable_before_ads_roas_na(self) -> None:
        """[F13, §5] Vector T2-ST-09 (28% fee + high COGS): unprofitable before ads -> ROAS displays N/A."""
        assert_file_exists(SHOPMARGIN_HTML, "[F13]")
        vec = SHOPEE_TIKTOK_VECTORS["T2-ST-09"]
        exp = oracle_shopee_tiktok_expected_profit(vec)
        with OfflineBrowserSession() as session:
            page = session.open_file(SHOPMARGIN_HTML)
            _fill_margin_inputs(page, vec)
            txt = page.locator("body").inner_text()
            self.assertTrue(has_vnd_near(txt, round_vnd(exp.expected_net_profit), tolerance=2))
            roas_card = extract_leaf_blocks(page, _ROAS_BE_CARD_RX, value_pattern=r"\d|\bN/A\b", max_len=100)
            self.assertTrue(
                roas_card and any("N/A" in b for b in roas_card),
                f"[F13/T2-ST-09] Break-even ROAS KPI card MUST display N/A when unprofitable before ads; blocks={roas_card!r}",
            )
            self.assertNotIn("Infinity", txt)
            session.assert_no_page_errors("[F13] unprofitable ROAS N/A")

    def test_t2_sm_06_hkd_exact_1b_vs_1b_plus_1_boundary(self) -> None:
        """[F13, §5] Exact 0 VND (T2-HKD-03) and 1 tỷ transition: 1B (S1a-HKD, 12M refund) -> 1B+1 (S2a-HKD, 0 refund, 30% PIT cut)."""
        assert_file_exists(SHOPMARGIN_HTML, "[F13]")
        with OfflineBrowserSession() as session:
            page = session.open_file(SHOPMARGIN_HTML)

            # Zero revenue vector T2-HKD-03 (0, 0, 0, 0)
            _fill_hkd(page, *HKD_2026_VECTORS["T2-HKD-03"])
            txt_zero = page.locator("body").inner_text()
            self.assertNotIn("NaN", txt_zero)
            self.assertIn("S1a-HKD", txt_zero, "[F13/T2-HKD-03] 0 VND revenue must map to S1a-HKD exempt")

            # Exact 1,000,000,000 VND -> Exempt, S1a-HKD, refund KPI card = 12,000,000 VND
            _fill_hkd(page, *HKD_2026_VECTORS["T2-HKD-01"])
            txt_1b = page.locator("body").inner_text()
            refund_1b_blocks = extract_leaf_blocks(
                page, _HKD_REFUND_CARD_RX, value_pattern=_HKD_CURRENCY_VAL_RX, max_len=110
            )
            self.assertTrue(refund_1b_blocks, "[F13/T2-HKD-01] Missing visible HKD refund KPI card")
            refund_1b = "\n".join(refund_1b_blocks)
            self.assertIn("S1a-HKD", txt_1b, "[F13/T2-HKD-01] Exact 1B MUST stay S1a-HKD exempt")
            self.assertTrue(
                has_vnd_near(refund_1b, 12_000_000, tolerance=5),
                f"[F13/T2-HKD-01] Exact 1B with 800M platform rev MUST show 12,000,000 VND refund; blocks={refund_1b_blocks!r}",
            )

            # Exact 1,000,000,001 VND -> Taxable, S2a-HKD, refund KPI card drops strictly to 0, 30% PIT cut added
            _fill_hkd(page, *HKD_2026_VECTORS["T2-HKD-02"])
            txt_1b1 = page.locator("body").inner_text()
            refund_1b1_blocks = extract_leaf_blocks(
                page, _HKD_REFUND_CARD_RX, value_pattern=_HKD_CURRENCY_VAL_RX, max_len=110
            )
            self.assertTrue(refund_1b1_blocks, "[F13/T2-HKD-02] Missing visible HKD refund KPI card")
            refund_1b1 = "\n".join(refund_1b1_blocks)
            self.assertFalse(
                has_vnd_near(refund_1b1, 12_000_000, tolerance=5),
                f"[F13/T2-HKD-02] Refund card MUST drop from 12,000,000 VND when crossing > 1B VND! blocks={refund_1b1_blocks!r}",
            )
            refund_1b1_nums = parse_vnd_numbers(refund_1b1)
            self.assertTrue(
                len(refund_1b1_nums) >= 1 and all(n == 0 for n in refund_1b1_nums),
                f"[F13/T2-HKD-02] Refund card MUST equal strictly 0 VND when crossing > 1B VND; nums={refund_1b1_nums!r}, blocks={refund_1b1_blocks!r}",
            )

            removed_1b1, added_1b1 = diff_rendered_lines(txt_1b, txt_1b1)
            self.assertIn(
                "s1a-hkd",
                removed_1b1.lower(),
                f"[F13/T2-HKD-01->02] Mandatory book did not leave S1a-HKD at 1B+1; removed={removed_1b1!r}",
            )
            self.assertIn(
                "s2a-hkd",
                added_1b1.lower(),
                f"[F13/T2-HKD-01->02] Mandatory book did not transition to S2a-HKD at 1B+1; added={added_1b1!r}",
            )
            pit30_lines = [
                ln.lower()
                for ln in added_1b1.splitlines()
                if any(k in ln.lower() for k in ("30%", "giảm 30", "nq 43"))
            ]
            self.assertTrue(
                pit30_lines
                and all(
                    not any(
                        neg in ln
                        for neg in (
                            "không áp dụng",
                            "không được giảm",
                            "không đủ điều kiện",
                            "not applicable",
                            "not eligible",
                            "ineligible",
                        )
                    )
                    for ln in pit30_lines
                ),
                f"[F13/T2-HKD-01->02] Added lines at 1B+1 MUST affirmatively indicate 30% PIT cut eligibility (not negated); added={added_1b1!r}",
            )
            session.assert_no_page_errors("[F13] 1B vs 1B+1 boundary")

    def test_t2_sm_07_hkd_exact_10b_vs_10b_plus_1_boundary(self) -> None:
        """[F13, §5] Exact 10 tỷ PIT 30% cut boundary: 10,000,000,000 (ELIGIBLE) vs 10,000,000,001 (INELIGIBLE) via line diff."""
        assert_file_exists(SHOPMARGIN_HTML, "[F13]")
        with OfflineBrowserSession() as session:
            page = session.open_file(SHOPMARGIN_HTML)

            _fill_hkd(page, *HKD_2026_VECTORS["T2-HKD-04"])
            txt_10b = page.locator("body").inner_text()

            _fill_hkd(page, *HKD_2026_VECTORS["T2-HKD-05"])
            txt_10b1 = page.locator("body").inner_text()

            removed_10b1, added_10b1 = diff_rendered_lines(txt_10b, txt_10b1)
            rem_l = removed_10b1.lower()
            add_l = added_10b1.lower()

            self.assertTrue(
                any(k in rem_l for k in ("đủ điều kiện", "giảm 30%", "30%", "nq 43", "eligible")),
                f"[F13/T2-HKD-04->05] 30% PIT cut eligibility line did not disappear when crossing > 10B VND; removed={removed_10b1!r}",
            )
            self.assertTrue(
                any(
                    k in add_l
                    for k in (
                        "không được giảm",
                        "không áp dụng",
                        "không đủ điều kiện",
                        "không thuộc diện giảm",
                        "vượt 10 tỷ",
                        "trên 10 tỷ",
                        "ineligible",
                        "not eligible",
                        "not applicable",
                        "no 30%",
                    )
                ),
                f"[F13/T2-HKD-05] Added lines at 10B+1 MUST explicitly mark 30% PIT cut ineligible (no bare '> 10'); added={added_10b1!r}",
            )
            session.assert_no_page_errors("[F13] 10B vs 10B+1 boundary")

    def test_t2_sm_08_pit_zero_and_negative_taxable_clamped(self) -> None:
        """[F13, §5] Monthly PIT KPI card transitions from 500,000 VND (T2-PIT-03) strictly to [0] on T2-PIT-01 & T2-PIT-02."""
        assert_file_exists(SHOPMARGIN_HTML, "[F13]")
        with OfflineBrowserSession() as session:
            page = session.open_file(SHOPMARGIN_HTML)

            # First verify a positive PIT baseline directly in the Monthly PIT payable KPI card
            _fill_pit(page, *PIT_2026_VECTORS["T2-PIT-03"])
            txt_pos = page.locator("body").inner_text()
            pit_pos_blocks = extract_leaf_blocks(page, _PIT_MONTHLY_CARD_RX, value_pattern=r"\d")
            self.assertTrue(
                pit_pos_blocks,
                "[F13/T2-PIT-03] Could not locate visible Monthly PIT payable KPI card",
            )
            self.assertTrue(
                has_vnd_near("\n".join(pit_pos_blocks), 500_000, tolerance=2),
                f"[F13/T2-PIT-03] Monthly PIT KPI card did not render 500,000 VND: {pit_pos_blocks!r}",
            )

            for vid in ("T2-PIT-01", "T2-PIT-02"):
                gross, deps, ins = PIT_2026_VECTORS[vid]
                _fill_pit(page, gross, deps, ins)
                txt_zero = page.locator("body").inner_text()
                self.assertNotEqual(txt_zero, txt_pos, f"[F13/{vid}] PIT UI did not update from positive baseline to 0")
                self.assertNotIn("NaN", txt_zero)
                self.assertNotIn("-5,400,000", txt_zero)
                self.assertNotIn("-5.400.000", txt_zero)

                pit_zero_blocks = extract_leaf_blocks(page, _PIT_MONTHLY_CARD_RX, value_pattern=r"\d")
                self.assertTrue(
                    pit_zero_blocks,
                    f"[F13/{vid}] Monthly PIT payable KPI card missing/blank on zero/negative taxable income",
                )
                pit_zero_nums = parse_vnd_numbers("\n".join(pit_zero_blocks))
                self.assertTrue(
                    len(pit_zero_nums) >= 1 and all(n == 0 for n in pit_zero_nums),
                    f"[F13/{vid}] Monthly PIT KPI card MUST equal strictly 0 VND (rejecting non-zero/negative leaks); "
                    f"got nums={pit_zero_nums!r} from blocks={pit_zero_blocks!r}",
                )
            session.assert_no_page_errors("[F13] PIT zero clamp")

    def test_t2_sm_09_pit_all_5_bracket_kinks_and_top_35pct(self) -> None:
        """[F13, §5] All 5 PIT bracket kinks verified in Monthly PIT KPI card + 35% bracket row activates above 100M via line diff."""
        assert_file_exists(SHOPMARGIN_HTML, "[F13]")
        with OfflineBrowserSession() as session:
            page = session.open_file(SHOPMARGIN_HTML)
            txt_100m = ""
            for vid in (
                "T2-PIT-03",
                "T1-PIT-01",
                "T1-PIT-02",
                "T1-PIT-03",
                "T2-PIT-04",
                "T2-PIT-05",
                "T2-PIT-06",
                "T2-PIT-07",
            ):
                gross, deps, ins = PIT_2026_VECTORS[vid]
                expected = oracle_pit_2026_5_bracket(gross, deps, ins)
                _fill_pit(page, gross, deps, ins)
                txt = page.locator("body").inner_text()
                exp_int = round_vnd(expected.monthly_pit)
                pit_card = extract_leaf_blocks(page, _PIT_MONTHLY_CARD_RX, value_pattern=r"\d")
                self.assertTrue(pit_card, f"[F13/{vid}] Missing visible Monthly PIT payable KPI card")
                self.assertTrue(
                    has_vnd_near("\n".join(pit_card), exp_int, tolerance=2),
                    f"[F13/{vid}] Expected PIT ≈ {exp_int:,} VND in PIT KPI card (gross={gross:,}, deps={deps}, ins={ins:,}); blocks={pit_card!r}",
                )
                if vid == "T2-PIT-04":
                    txt_100m = txt
                elif vid in ("T2-PIT-05", "T2-PIT-06", "T2-PIT-07"):
                    _, added_35 = diff_rendered_lines(txt_100m, txt)
                    self.assertIn(
                        "35%",
                        added_35,
                        f"[F13/{vid}] Top 35% bracket row did not activate vs 100M baseline; added={added_35!r}",
                    )
            session.assert_no_page_errors("[F13] 5-bracket PIT kinks")

    def test_t2_sm_10_csv_injection_and_corrupt_json_import(self) -> None:
        """[F13] Formula-injection SKU name is safely escaped in CSV export; corrupt JSON import preserves saved SKUs."""
        assert_file_exists(SHOPMARGIN_HTML, "[F13]")
        with tempfile.TemporaryDirectory(prefix="ais_sm_bad_") as tmp:
            with OfflineBrowserSession() as session:
                page = session.open_file(SHOPMARGIN_HTML)
                page.on("dialog", lambda d: d.accept())

                set_input_value(
                    page,
                    [r"tên sản phẩm|tên.*sku|mã.*sku|product\s*name|sku"],
                    "=SUM(A1:A5)",
                    exclude_select=True,
                    required=True,
                    req_tag="[F13]",
                )
                click_action(page, _SAVE_SKU_PATTERNS, required=True, req_tag="[F13]")
                page.wait_for_timeout(120)

                _, raw_csv = trigger_download(
                    page, [r"xuất\s*csv|export\s*csv|\bcsv\b"], encoding="utf-8-sig", req_tag="[F13] CSV"
                )
                rows = list(csv.reader(io.StringIO(raw_csv)))
                self.assertGreaterEqual(len(rows), 2)
                csv_flat = "\n".join(",".join(r) for r in rows[1:])
                self.assertIn("SUM(A1:A5)", csv_flat, "[F13] Injected SKU formula payload missing from exported CSV")
                for row in rows[1:]:
                    for cell in row:
                        if cell.lstrip().startswith(("=", "@")):
                            raise AssertionError(f"[F13] Unescaped CSV formula injection cell: {cell!r}")

                # Corrupt JSON import must not crash or wipe saved SKU
                file_inputs = page.locator('input[type="file"]')
                if file_inputs.count() >= 1:
                    bad = Path(tmp) / "bad.json"
                    bad.write_text("{corrupt", encoding="utf-8")
                    file_inputs.first.set_input_files(str(bad))
                    page.wait_for_timeout(150)

                # Switch to Catalog / SKU List tab if tabbed before asserting saved SKU survived
                click_action(page, _CATALOG_TAB_PATTERNS)
                page.wait_for_timeout(100)
                self.assertIn("SUM(A1:A5)", page.locator("body").inner_text())
                session.assert_no_page_errors("[F13] CSV injection & corrupt JSON")

    def test_t2_sm_11_hkd_exact_3b_vs_3b_plus_1_book_transition(self) -> None:
        """[F13, §5] Exact 3 tỷ book transition: 3,000,000,000 -> S2a-HKD removed, 3,000,000,001 -> S2b–S2e-HKD added."""
        assert_file_exists(SHOPMARGIN_HTML, "[F13]")
        o_3b = oracle_hkd_2026_tax(1_500_000_000, 1_000_000_000, 300_000_000, 200_000_000)
        o_3b1 = oracle_hkd_2026_tax(1_500_000_001, 1_000_000_000, 300_000_000, 200_000_000)
        self.assertEqual(o_3b.mandatory_book, "S2a-HKD")
        self.assertEqual(o_3b1.mandatory_book, "S2b-S2e-HKD")

        with OfflineBrowserSession() as session:
            page = session.open_file(SHOPMARGIN_HTML)
            _fill_hkd(page, 1_500_000_000, 1_000_000_000, 300_000_000, 200_000_000)
            txt_3b = page.locator("body").inner_text()

            _fill_hkd(page, 1_500_000_001, 1_000_000_000, 300_000_000, 200_000_000)
            txt_3b1 = page.locator("body").inner_text()
            removed_3b1, added_3b1 = diff_rendered_lines(txt_3b, txt_3b1)

            self.assertIn(
                "s2a-hkd",
                removed_3b1.lower(),
                f"[F13/3B->3B+1] Mandatory book did not leave S2a-HKD across 3B -> 3B+1 boundary; removed={removed_3b1!r}",
            )
            self.assertTrue(
                "s2b" in added_3b1.lower() or "s2e" in added_3b1.lower(),
                f"[F13/3B->3B+1] Mandatory book did not transition to S2b–S2e-HKD above 3 tỷ VND; added={added_3b1!r}",
            )
            session.assert_no_page_errors("[F13] 3B vs 3B+1 boundary")


if __name__ == "__main__":
    unittest.main()
