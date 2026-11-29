"""Independent Decimal reference math oracle for PROJECT.md §5 (Vietnam 2026).

This module implements the mathematical specifications from PROJECT.md §5 using
exact ``decimal.Decimal`` arithmetic without importing any product or
orchestrator code, plus all verified Golden Reference Test Vectors.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP


def _D(value: int | float | str | Decimal) -> Decimal:
    return value if isinstance(value, Decimal) else Decimal(str(value))


def round_vnd(value: Decimal) -> int:
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def round_2dp(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


# ---------------------------------------------------------------------------
# 1. Shopee / TikTok 2026 Expected Net Profit & Break-even ROAS
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ShopeeTikTokInput:
    price: Decimal
    cogs: Decimal
    platform_fee_pct: Decimal
    fixed_order_fee: Decimal
    tax_withhold_pct: Decimal
    voucher_shop: Decimal
    affiliate_pct: Decimal
    pack_cost: Decimal
    ads_per_order: Decimal
    return_rate_pct: Decimal
    reverse_ship_cost: Decimal
    damaged_return_pct: Decimal


@dataclass(frozen=True)
class ShopeeTikTokResult:
    net_rev: Decimal
    fees_and_tax: Decimal
    profit_if_delivered: Decimal
    profit_if_returned: Decimal
    expected_net_profit: Decimal
    profit_before_ads_expected: Decimal
    break_even_roas: Decimal | None  # None represents N/A


def oracle_shopee_tiktok_expected_profit(inp: ShopeeTikTokInput) -> ShopeeTikTokResult:
    """Reference implementation of PROJECT.md §5 Shopee/TikTok expected profit."""
    hundred = Decimal("100")
    r = max(Decimal("0"), min(Decimal("1"), _D(inp.return_rate_pct) / hundred))
    d = Decimal("1") - r

    net_rev = max(Decimal("0"), _D(inp.price) - _D(inp.voucher_shop))
    pct_sum = _D(inp.platform_fee_pct) + _D(inp.affiliate_pct) + _D(inp.tax_withhold_pct)
    fees_and_tax = net_rev * pct_sum / hundred + _D(inp.fixed_order_fee)

    profit_if_delivered = (
        net_rev
        - _D(inp.cogs)
        - fees_and_tax
        - _D(inp.pack_cost)
        - _D(inp.ads_per_order)
    )
    sunk_loss = (
        _D(inp.pack_cost)
        + _D(inp.ads_per_order)
        + _D(inp.reverse_ship_cost)
        + _D(inp.cogs) * (_D(inp.damaged_return_pct) / hundred)
    )
    profit_if_returned = -sunk_loss

    expected_net_profit = d * profit_if_delivered + r * profit_if_returned
    profit_before_ads_expected = expected_net_profit + _D(inp.ads_per_order)

    if net_rev > 0 and profit_before_ads_expected > 0:
        denom = max(Decimal("1"), profit_before_ads_expected)
        break_even_roas = net_rev / denom
    else:
        break_even_roas = None

    return ShopeeTikTokResult(
        net_rev=net_rev,
        fees_and_tax=fees_and_tax,
        profit_if_delivered=profit_if_delivered,
        profit_if_returned=profit_if_returned,
        expected_net_profit=expected_net_profit,
        profit_before_ads_expected=profit_before_ads_expected,
        break_even_roas=break_even_roas,
    )


def oracle_reverse_price_for_target_profit(
    inp: ShopeeTikTokInput, target_expected_profit: Decimal
) -> Decimal | None:
    """Solve selling price P* such that expected_net_profit(P*) == target."""
    hundred = Decimal("100")
    r = max(Decimal("0"), min(Decimal("1"), _D(inp.return_rate_pct) / hundred))
    d = Decimal("1") - r
    if d <= 0:
        return None
    rate = (_D(inp.platform_fee_pct) + _D(inp.affiliate_pct) + _D(inp.tax_withhold_pct)) / hundred
    net_keep_ratio = Decimal("1") - rate
    if net_keep_ratio <= 0:
        return None

    returned_loss = (
        _D(inp.pack_cost)
        + _D(inp.ads_per_order)
        + _D(inp.reverse_ship_cost)
        + _D(inp.cogs) * (_D(inp.damaged_return_pct) / hundred)
    )
    delivered_fixed_costs = (
        _D(inp.cogs) + _D(inp.fixed_order_fee) + _D(inp.pack_cost) + _D(inp.ads_per_order)
    )
    # d * (net_rev * net_keep_ratio - delivered_fixed_costs) - r * returned_loss = target
    needed_delivered_profit = (_D(target_expected_profit) + r * returned_loss) / d
    needed_net_rev = (needed_delivered_profit + delivered_fixed_costs) / net_keep_ratio
    return needed_net_rev + _D(inp.voucher_shop)


# ---------------------------------------------------------------------------
# 2. 2026 Vietnam HKD Tax & 1.5% Refund Estimator
# ---------------------------------------------------------------------------

HKD_EXEMPT_THRESHOLD_VND = Decimal("1000000000")
HKD_PIT_CUT_MAX_VND = Decimal("10000000000")
PLATFORM_WITHHOLD_RATE = Decimal("0.015")


@dataclass(frozen=True)
class HKD2026Result:
    total_revenue: Decimal
    platform_revenue: Decimal
    exempt: bool
    mandatory_book: str  # "S1a-HKD" or "S2a-HKD" (or S2b-S2e-HKD for >3B)
    refundable_platform_tax: Decimal
    pit_30pct_cut_eligible: bool


def oracle_hkd_2026_tax(
    shopee: int | Decimal,
    tiktok: int | Decimal,
    fb_zalo: int | Decimal,
    offline: int | Decimal,
) -> HKD2026Result:
    """Reference implementation of PROJECT.md §5 2026 HKD rules."""
    s, t, f, o = _D(shopee), _D(tiktok), _D(fb_zalo), _D(offline)
    total = s + t + f + o
    platform = s + t
    if total <= HKD_EXEMPT_THRESHOLD_VND:
        return HKD2026Result(
            total_revenue=total,
            platform_revenue=platform,
            exempt=True,
            mandatory_book="S1a-HKD",
            refundable_platform_tax=platform * PLATFORM_WITHHOLD_RATE,
            pit_30pct_cut_eligible=False,  # Exempt (N/A)
        )
    book = "S2a-HKD" if total <= Decimal("3000000000") else "S2b-S2e-HKD"
    return HKD2026Result(
        total_revenue=total,
        platform_revenue=platform,
        exempt=False,
        mandatory_book=book,
        refundable_platform_tax=Decimal("0"),
        pit_30pct_cut_eligible=total <= HKD_PIT_CUT_MAX_VND,
    )


# ---------------------------------------------------------------------------
# 3. 2026 Vietnam 5-Bracket Progressive PIT (Luật 109/2025/QH15)
# ---------------------------------------------------------------------------

PIT_SELF_DEDUCTION = Decimal("15500000")
PIT_DEPENDENT_DEDUCTION = Decimal("6200000")

PIT_2026_BRACKETS: tuple[tuple[Decimal | None, Decimal], ...] = (
    (Decimal("10000000"), Decimal("0.05")),
    (Decimal("30000000"), Decimal("0.10")),
    (Decimal("60000000"), Decimal("0.20")),
    (Decimal("100000000"), Decimal("0.30")),
    (None, Decimal("0.35")),
)


@dataclass(frozen=True)
class PIT2026Result:
    gross_monthly: Decimal
    dependents: int
    insurance: Decimal
    taxable_income: Decimal
    monthly_pit: Decimal
    marginal_rate_pct: int


def oracle_pit_2026_5_bracket(
    gross_monthly: int | Decimal,
    dependents: int = 0,
    insurance: int | Decimal = 0,
) -> PIT2026Result:
    """Reference implementation of PROJECT.md §5 5-bracket PIT (Luật 109/2025/QH15)."""
    gross = _D(gross_monthly)
    ins = _D(insurance)
    taxable = max(
        Decimal("0"),
        gross - PIT_SELF_DEDUCTION - Decimal(dependents) * PIT_DEPENDENT_DEDUCTION - ins,
    )
    if taxable <= 0:
        return PIT2026Result(
            gross_monthly=gross,
            dependents=dependents,
            insurance=ins,
            taxable_income=Decimal("0"),
            monthly_pit=Decimal("0"),
            marginal_rate_pct=0,
        )

    tax = Decimal("0")
    prev_cap = Decimal("0")
    marginal_rate = Decimal("0.05")
    for cap, rate in PIT_2026_BRACKETS:
        if cap is None:
            tax += (taxable - prev_cap) * rate
            marginal_rate = rate
            break
        if taxable <= cap:
            tax += (taxable - prev_cap) * rate
            marginal_rate = rate
            break
        tax += (cap - prev_cap) * rate
        prev_cap = cap

    return PIT2026Result(
        gross_monthly=gross,
        dependents=dependents,
        insurance=ins,
        taxable_income=taxable,
        monthly_pit=tax,
        marginal_rate_pct=int(marginal_rate * 100),
    )


# ---------------------------------------------------------------------------
# Verified Golden Reference Vectors
# ---------------------------------------------------------------------------

def _st(
    price, cogs, fee, fixed, tax, voucher, aff, pack, ads, ret, rev_ship, dmg
) -> ShopeeTikTokInput:
    return ShopeeTikTokInput(
        price=_D(price),
        cogs=_D(cogs),
        platform_fee_pct=_D(fee),
        fixed_order_fee=_D(fixed),
        tax_withhold_pct=_D(tax),
        voucher_shop=_D(voucher),
        affiliate_pct=_D(aff),
        pack_cost=_D(pack),
        ads_per_order=_D(ads),
        return_rate_pct=_D(ret),
        reverse_ship_cost=_D(rev_ship),
        damaged_return_pct=_D(dmg),
    )


SHOPEE_TIKTOK_VECTORS: dict[str, ShopeeTikTokInput] = {
    "T1-ST-01": _st(250000, 95000, 22, 3000, "1.5", 10000, 5, 5000, 25000, 10, 18000, 20),
    "T1-ST-02": _st(350000, 110000, 25, 3000, "1.5", 20000, 8, 6000, 30000, 5, 20000, 0),
    "T2-ST-01": _st(200000, 80000, 20, 3000, "1.5", 0, 0, 4000, 15000, 0, 15000, 50),
    "T2-ST-02": _st(200000, 80000, 20, 3000, "1.5", 0, 0, 4000, 15000, 100, 15000, 50),
    "T2-ST-03": _st(0, 50000, 20, 3000, "1.5", 0, 0, 4000, 10000, 10, 15000, 0),
    "T2-ST-04": _st(-100000, 50000, 20, 3000, "1.5", 0, 0, 4000, 10000, 0, 15000, 0),
    "T2-ST-05": _st(100000, 40000, 20, 3000, "1.5", 150000, 5, 5000, 10000, 10, 15000, 0),
    "T2-ST-06": _st(300000, 100000, 20, 3000, "1.5", 0, 0, 5000, 20000, 20, 15000, 0),
    "T2-ST-07": _st(300000, 100000, 20, 3000, "1.5", 0, 0, 5000, 20000, 20, 15000, 50),
    "T2-ST-08": _st(300000, 100000, 20, 3000, "1.5", 0, 0, 5000, 20000, 20, 15000, 100),
    "T2-ST-09": _st(150000, 115000, 28, 3000, "1.5", 0, 5, 5000, 10000, 10, 15000, 20),
    # Tier 3 cross-feature vector (3,500 delivered orders/yr -> 840M VND -> S1a-HKD + 12.6M refund)
    "T3-ST-HKD": _st(250000, 110000, 18, 3000, "1.5", 10000, 5, 5000, 25000, 10, 15000, 20),
}

HKD_2026_VECTORS: dict[str, tuple[int, int, int, int]] = {
    "T1-HKD-01": (400_000_000, 200_000_000, 150_000_000, 50_000_000),
    "T2-HKD-01": (500_000_000, 300_000_000, 100_000_000, 100_000_000),
    "T2-HKD-02": (500_000_001, 300_000_000, 100_000_000, 100_000_000),
    "T2-HKD-03": (0, 0, 0, 0),
    "T2-HKD-04": (4_000_000_000, 3_000_000_000, 2_000_000_000, 1_000_000_000),
    "T2-HKD-05": (4_000_000_001, 3_000_000_000, 2_000_000_000, 1_000_000_000),
}

PIT_2026_VECTORS: dict[str, tuple[int, int, int]] = {
    "T2-PIT-01": (25_000_000, 2, 2_500_000),
    "T2-PIT-02": (15_500_000, 0, 0),
    "T2-PIT-03": (25_500_000, 0, 0),
    "T1-PIT-01": (35_500_000, 0, 0),
    "T1-PIT-02": (55_000_000, 1, 3_300_000),
    "T1-PIT-03": (92_900_000, 2, 5_000_000),
    "T2-PIT-04": (115_500_000, 0, 0),
    "T2-PIT-05": (115_500_001, 0, 0),
    "T2-PIT-06": (115_501_000, 0, 0),
    "T2-PIT-07": (175_000_000, 1, 3_300_000),
}
