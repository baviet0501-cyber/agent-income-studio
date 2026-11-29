#!/usr/bin/env python3
"""Zero-dependency pure-Python 1200x630 PNG & SVG promo card generator (M6 / F25).

Generates 4 deterministic visual promo card pairs (PNG + SVG) for Agent Income Studio
using Python 3.12 stdlib only (zlib, struct, xml.sax.saxutils, unicodedata, etc.).

Usage:
    python3 marketing/generate_promo_cards.py
    python3 marketing/generate_promo_cards.py --output-dir /tmp/cards --json
"""

from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import math
import struct
import unicodedata
import zlib
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape as _xml_escape

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT_DIR = ROOT / "marketing" / "assets"
CARD_WIDTH = 1200
CARD_HEIGHT = 630

SITE_DISPLAY_URL = "baviet0501-cyber.github.io/agent-income-studio"
SITE_FULL_URL = "https://baviet0501-cyber.github.io/agent-income-studio/"
BANK_LINE = "MB Bank · STK: 0343814123"
OWNER_ZALO = "0343814123"
OWNER_EMAIL = "baviet0502@gmail.com"
FX_VND_PER_USD = 25850

CARD_SLUGS: tuple[str, ...] = (
    "card_shopee_hkd_2026",
    "card_combo_2026",
    "card_setup_24h",
    "card_billcraft_scope",
)


@dataclasses.dataclass(frozen=True)
class PromoCardSpec:
    slug: str
    offer_slug: str
    title_vi: str
    title_en: str
    price_label: str
    memos: tuple[str, ...]
    url_path: str


PROMO_CARDS: tuple[PromoCardSpec, ...] = (
    PromoCardSpec(
        slug="card_shopee_hkd_2026",
        offer_slug="smallshop-profit-margin-calc",
        title_vi="Tính Lãi Shopee / TikTok 2026 & Thuế HKD Ngưỡng 1 Tỷ",
        title_en="Shopee / TikTok 2026 Margin & HKD 1-Ty Tax Estimator",
        price_label="FREE / 99.000 VND",
        memos=("AIS SHOPMARGIN",),
        url_path="tools/shopee-hkd-2026.html",
    ),
    PromoCardSpec(
        slug="card_combo_2026",
        offer_slug="combo-tong-ket-2026",
        title_vi="Combo Tổng Kết 2026 & Kế Hoạch Tết Đinh Mùi 2027",
        title_en="2026 Year-End & Tet Dinh Mui 2027 Hero Bundle",
        price_label="249.000 VND",
        memos=("AIS COMBO2026",),
        url_path="#offer-combo-tong-ket-2026",
    ),
    PromoCardSpec(
        slug="card_setup_24h",
        offer_slug="setup-may-do-24h",
        title_vi="Dịch Vụ Setup May Đo 24h · Thương Hiệu Riêng & Tự Động Hóa",
        title_en="24h Custom Branded Setup & Full Automation Service",
        price_label="590.000 / 890.000 VND",
        memos=("AIS SETUP590", "AIS SETUP890"),
        url_path="#offer-setup-may-do-24h",
    ),
    PromoCardSpec(
        slug="card_billcraft_scope",
        offer_slug="billcraft-pro",
        title_vi="BillCraft Pro v2.0 + Freelance Scope Shield Pro",
        title_en="BillCraft Pro v2.0 + Freelance Scope Shield Pro",
        price_label="99.000 VND / App",
        memos=("AIS BILLCRAFT", "AIS SCOPESHIELD"),
        url_path="tools/billcraft-lite.html",
    ),
)

_CARD_SPECS_BY_SLUG: dict[str, PromoCardSpec] = {spec.slug: spec for spec in PROMO_CARDS}

# =============================================================================
# Section 1: Expanded Crisp 5x7 Bitmap Font (2x2 center dot for '·')
# =============================================================================

_FONT_5X7: dict[str, tuple[int, ...]] = {
    " ": (0, 0, 0, 0, 0, 0, 0),
    "A": (0b01110, 0b10001, 0b10001, 0b11111, 0b10001, 0b10001, 0b10001),
    "B": (0b11110, 0b10001, 0b10001, 0b11110, 0b10001, 0b10001, 0b11110),
    "C": (0b01111, 0b10000, 0b10000, 0b10000, 0b10000, 0b10000, 0b01111),
    "D": (0b11110, 0b10001, 0b10001, 0b10001, 0b10001, 0b10001, 0b11110),
    "E": (0b11111, 0b10000, 0b10000, 0b11110, 0b10000, 0b10000, 0b11111),
    "F": (0b11111, 0b10000, 0b10000, 0b11110, 0b10000, 0b10000, 0b10000),
    "G": (0b01111, 0b10000, 0b10000, 0b10111, 0b10001, 0b10001, 0b01110),
    "H": (0b10001, 0b10001, 0b10001, 0b11111, 0b10001, 0b10001, 0b10001),
    "I": (0b01110, 0b00100, 0b00100, 0b00100, 0b00100, 0b00100, 0b01110),
    "J": (0b00111, 0b00010, 0b00010, 0b00010, 0b10010, 0b10010, 0b01100),
    "K": (0b10001, 0b10010, 0b10100, 0b11000, 0b10100, 0b10010, 0b10001),
    "L": (0b10000, 0b10000, 0b10000, 0b10000, 0b10000, 0b10000, 0b11111),
    "M": (0b10001, 0b11011, 0b10101, 0b10101, 0b10001, 0b10001, 0b10001),
    "N": (0b10001, 0b11001, 0b10101, 0b10011, 0b10001, 0b10001, 0b10001),
    "O": (0b01110, 0b10001, 0b10001, 0b10001, 0b10001, 0b10001, 0b01110),
    "P": (0b11110, 0b10001, 0b10001, 0b11110, 0b10000, 0b10000, 0b10000),
    "Q": (0b01110, 0b10001, 0b10001, 0b10001, 0b10101, 0b10010, 0b01101),
    "R": (0b11110, 0b10001, 0b10001, 0b11110, 0b10100, 0b10010, 0b10001),
    "S": (0b01111, 0b10000, 0b10000, 0b01110, 0b00001, 0b00001, 0b11110),
    "T": (0b11111, 0b00100, 0b00100, 0b00100, 0b00100, 0b00100, 0b00100),
    "U": (0b10001, 0b10001, 0b10001, 0b10001, 0b10001, 0b10001, 0b01110),
    "V": (0b10001, 0b10001, 0b10001, 0b10001, 0b10001, 0b01010, 0b00100),
    "W": (0b10001, 0b10001, 0b10001, 0b10101, 0b10101, 0b11011, 0b10001),
    "X": (0b10001, 0b10001, 0b01010, 0b00100, 0b01010, 0b10001, 0b10001),
    "Y": (0b10001, 0b10001, 0b01010, 0b00100, 0b00100, 0b00100, 0b00100),
    "Z": (0b11111, 0b00001, 0b00010, 0b00100, 0b01000, 0b10000, 0b11111),
    "0": (0b01110, 0b10001, 0b10011, 0b10101, 0b11001, 0b10001, 0b01110),
    "1": (0b00100, 0b01100, 0b00100, 0b00100, 0b00100, 0b00100, 0b01110),
    "2": (0b01110, 0b10001, 0b00001, 0b00110, 0b01000, 0b10000, 0b11111),
    "3": (0b11110, 0b00001, 0b00001, 0b01110, 0b00001, 0b00001, 0b11110),
    "4": (0b00010, 0b00110, 0b01010, 0b10010, 0b11111, 0b00010, 0b00010),
    "5": (0b11111, 0b10000, 0b11110, 0b00001, 0b00001, 0b10001, 0b01110),
    "6": (0b01110, 0b10000, 0b11110, 0b10001, 0b10001, 0b10001, 0b01110),
    "7": (0b11111, 0b00001, 0b00010, 0b00100, 0b01000, 0b01000, 0b01000),
    "8": (0b01110, 0b10001, 0b10001, 0b01110, 0b10001, 0b10001, 0b01110),
    "9": (0b01110, 0b10001, 0b10001, 0b01111, 0b00001, 0b00001, 0b01110),
    ".": (0b00000, 0b00000, 0b00000, 0b00000, 0b00000, 0b01100, 0b01100),
    ",": (0b00000, 0b00000, 0b00000, 0b00000, 0b00110, 0b00100, 0b01000),
    ":": (0b00000, 0b01100, 0b01100, 0b00000, 0b01100, 0b01100, 0b00000),
    "-": (0b00000, 0b00000, 0b00000, 0b11111, 0b00000, 0b00000, 0b00000),
    "+": (0b00000, 0b00100, 0b00100, 0b11111, 0b00100, 0b00100, 0b00000),
    "/": (0b00001, 0b00010, 0b00100, 0b00100, 0b01000, 0b10000, 0b00000),
    "|": (0b00100, 0b00100, 0b00100, 0b00100, 0b00100, 0b00100, 0b00100),
    "&": (0b01100, 0b10010, 0b10100, 0b01000, 0b10101, 0b10010, 0b01101),
    "%": (0b11001, 0b11010, 0b00100, 0b00100, 0b01011, 0b10011, 0b00000),
    "$": (0b00100, 0b01111, 0b10100, 0b01110, 0b00101, 0b11110, 0b00100),
    "<": (0b00010, 0b00100, 0b01000, 0b10000, 0b01000, 0b00100, 0b00010),
    ">": (0b01000, 0b00100, 0b00010, 0b00001, 0b00010, 0b00100, 0b01000),
    "=": (0b00000, 0b00000, 0b11111, 0b00000, 0b11111, 0b00000, 0b00000),
    "(": (0b00010, 0b00100, 0b01000, 0b01000, 0b01000, 0b00100, 0b00010),
    ")": (0b01000, 0b00100, 0b00010, 0b00010, 0b00010, 0b00100, 0b01000),
    "[": (0b01110, 0b01000, 0b01000, 0b01000, 0b01000, 0b01000, 0b01110),
    "]": (0b01110, 0b00010, 0b00010, 0b00010, 0b00010, 0b00010, 0b01110),
    "!": (0b00100, 0b00100, 0b00100, 0b00100, 0b00100, 0b00000, 0b00100),
    "_": (0b00000, 0b00000, 0b00000, 0b00000, 0b00000, 0b00000, 0b11111),
    "#": (0b01010, 0b11111, 0b01010, 0b01010, 0b11111, 0b01010, 0b00000),
    "*": (0b00000, 0b10101, 0b01110, 0b11111, 0b01110, 0b10101, 0b00000),
    "?": (0b01110, 0b10001, 0b00010, 0b00100, 0b00100, 0b00000, 0b00100),
    "~": (0b00000, 0b01000, 0b10101, 0b00010, 0b00000, 0b00000, 0b00000),
    "·": (0b00000, 0b00000, 0b00110, 0b00110, 0b00000, 0b00000, 0b00000),
}


def _fold_ascii_upper(text: str) -> str:
    """Fold Vietnamese UTF-8 text cleanly into uppercase 5x7 font glyph keys."""
    replaced = (
        text.replace("Đ", "D")
        .replace("đ", "D")
        .replace("•", "·")
        .replace("–", "-")
        .replace("—", "-")
        .replace("→", "->")
        .replace("≤", "<=")
        .replace("≥", ">=")
    )
    normalized = unicodedata.normalize("NFKD", replaced)
    out: list[str] = []
    for ch in normalized:
        if unicodedata.category(ch) == "Mn":
            continue
        up = ch.upper()
        out.append(up if up in _FONT_5X7 else " ")
    return "".join(out)


def _xml_text(text: str) -> str:
    return _xml_escape(text, {'"': "&quot;", "'": "&apos;"})


# =============================================================================
# Section 2: Pure-Python 1200x630 RGB Rasterizer & Deterministic PNG Encoder
# =============================================================================


class _RgbCanvas:
    """Fast pure-Python bytearray RGB canvas optimized for 1200x630 social cards."""

    def __init__(self, width: int = CARD_WIDTH, height: int = CARD_HEIGHT) -> None:
        self.w = width
        self.h = height
        self.stride = width * 3
        self.buf = bytearray(width * height * 3)

    def fill_vgrad(self, c_top: tuple[int, int, int], c_bot: tuple[int, int, int]) -> None:
        w, h = self.w, self.h
        buf = self.buf
        r0, g0, b0 = c_top
        r1, g1, b1 = c_bot
        denom = max(1, h - 1)
        for y in range(h):
            t = y / denom
            r = int(r0 + (r1 - r0) * t)
            g = int(g0 + (g1 - g0) * t)
            b = int(b0 + (b1 - b0) * t)
            off = y * self.stride
            buf[off : off + self.stride] = bytes((r, g, b)) * w

    def fill_rect(self, x: int, y: int, w: int, h: int, color: tuple[int, int, int]) -> None:
        x0 = max(0, x)
        y0 = max(0, y)
        x1 = min(self.w, x + w)
        y1 = min(self.h, y + h)
        if x0 >= x1 or y0 >= y1:
            return
        span_w = x1 - x0
        row = bytes(color) * span_w
        row_bytes = span_w * 3
        buf = self.buf
        stride = self.stride
        x0_3 = x0 * 3
        for yy in range(y0, y1):
            off = yy * stride + x0_3
            buf[off : off + row_bytes] = row

    def fill_hgrad_rect(
        self,
        x: int,
        y: int,
        w: int,
        h: int,
        stops: tuple[tuple[int, int, int], ...],
    ) -> None:
        x0 = max(0, x)
        y0 = max(0, y)
        x1 = min(self.w, x + w)
        y1 = min(self.h, y + h)
        if x0 >= x1 or y0 >= y1 or len(stops) < 2:
            return
        span_w = x1 - x0
        seg_count = len(stops) - 1
        row = bytearray(span_w * 3)
        denom = max(1, w - 1)
        for i in range(span_w):
            t = ((x0 + i) - x) / denom
            pos = min(seg_count - 1e-9, max(0.0, t * seg_count))
            idx = int(pos)
            frac = pos - idx
            r0, g0, b0 = stops[idx]
            r1, g1, b1 = stops[idx + 1]
            p = i * 3
            row[p] = int(r0 + (r1 - r0) * frac)
            row[p + 1] = int(g0 + (g1 - g0) * frac)
            row[p + 2] = int(b0 + (b1 - b0) * frac)
        row_b = bytes(row)
        row_bytes = len(row_b)
        buf = self.buf
        stride = self.stride
        x0_3 = x0 * 3
        for yy in range(y0, y1):
            off = yy * stride + x0_3
            buf[off : off + row_bytes] = row_b

    def fill_rounded_rect(
        self,
        x: int,
        y: int,
        w: int,
        h: int,
        r: int,
        fill: tuple[int, int, int],
        border: tuple[int, int, int] | None = None,
        border_w: int = 2,
    ) -> None:
        if w <= 0 or h <= 0:
            return
        rr = max(0, min(r, w // 2, h // 2))
        if border is not None and border_w > 0:
            self._fill_rounded_solid(x, y, w, h, rr, border)
            inner_r = max(0, rr - border_w)
            self._fill_rounded_solid(
                x + border_w,
                y + border_w,
                w - 2 * border_w,
                h - 2 * border_w,
                inner_r,
                fill,
            )
        else:
            self._fill_rounded_solid(x, y, w, h, rr, fill)

    def _fill_rounded_solid(
        self,
        x: int,
        y: int,
        w: int,
        h: int,
        r: int,
        color: tuple[int, int, int],
    ) -> None:
        if w <= 0 or h <= 0:
            return
        if r <= 0:
            self.fill_rect(x, y, w, h, color)
            return
        # Middle band
        if h > 2 * r:
            self.fill_rect(x, y + r, w, h - 2 * r, color)
        # Top and bottom rounded arcs
        r2 = r * r
        for dy in range(r):
            cy_dist = r - 0.5 - dy
            dx = int(math.sqrt(max(0.0, r2 - cy_dist * cy_dist)) + 0.5)
            inset = max(0, r - dx)
            span_x = x + inset
            span_w = w - 2 * inset
            if span_w > 0:
                self.fill_rect(span_x, y + dy, span_w, 1, color)
                self.fill_rect(span_x, y + h - 1 - dy, span_w, 1, color)

    def fill_circle(self, cx: int, cy: int, r: int, color: tuple[int, int, int]) -> None:
        if r <= 0:
            return
        r2 = r * r
        for dy in range(-r, r + 1):
            dx = int(math.sqrt(max(0.0, r2 - dy * dy)) + 0.35)
            self.fill_rect(cx - dx, cy + dy, 2 * dx + 1, 1, color)

    def add_radial_glow_4x4(
        self,
        cx: int,
        cy: int,
        radius: int,
        color: tuple[int, int, int],
        alpha: float,
    ) -> None:
        """4x4 block-accelerated soft quadratic radial glow."""
        if radius <= 0 or alpha <= 0.0:
            return
        x0 = max(0, (cx - radius) // 4 * 4)
        y0 = max(0, (cy - radius) // 4 * 4)
        x1 = min(self.w, cx + radius + 4)
        y1 = min(self.h, cy + radius + 4)
        inv_r2 = 1.0 / (radius * radius)
        cr, cg, cb = color
        buf = self.buf
        stride = self.stride
        for yy in range(y0, y1, 4):
            dy = (yy + 2) - cy
            dy2 = dy * dy
            bh = min(4, self.h - yy)
            for xx in range(x0, x1, 4):
                dx = (xx + 2) - cx
                dist2 = dx * dx + dy2
                if dist2 >= radius * radius:
                    continue
                falloff = 1.0 - dist2 * inv_r2
                w_alpha = alpha * falloff * falloff
                if w_alpha < 0.004:
                    continue
                bw = min(4, self.w - xx)
                # Blend against top-left pixel of 4x4 block for fast smooth lighting
                base_off = yy * stride + xx * 3
                br = buf[base_off]
                bg = buf[base_off + 1]
                bb = buf[base_off + 2]
                nr = min(255, int(br + (cr - br) * w_alpha))
                ng = min(255, int(bg + (cg - bg) * w_alpha))
                nb = min(255, int(bb + (cb - bb) * w_alpha))
                block_row = bytes((nr, ng, nb)) * bw
                row_len = bw * 3
                for ry in range(yy, yy + bh):
                    off = ry * stride + xx * 3
                    buf[off : off + row_len] = block_row

    def draw_dot_grid(
        self,
        step: int,
        color: tuple[int, int, int],
        dot_size: int = 2,
        x0: int = 16,
        y0: int = 16,
        x1: int | None = None,
        y1: int | None = None,
    ) -> None:
        mx = self.w if x1 is None else min(self.w, x1)
        my = self.h if y1 is None else min(self.h, y1)
        for yy in range(y0, my, step):
            for xx in range(x0, mx, step):
                self.fill_rect(xx, yy, dot_size, dot_size, color)

    def draw_check_badge(
        self,
        cx: int,
        cy: int,
        r: int,
        bg_color: tuple[int, int, int],
        check_color: tuple[int, int, int],
    ) -> None:
        self.fill_circle(cx, cy, r, bg_color)
        # Crisp multi-pixel checkmark inside circle
        s = max(2, r // 5)
        # Left downward stroke
        for i in range(4):
            self.fill_rect(cx - r // 2 + i * s, cy - s // 2 + i * s, s + 1, s + 1, check_color)
        # Right upward stroke
        for i in range(6):
            self.fill_rect(
                cx - r // 2 + 3 * s + i * s,
                cy - s // 2 + 3 * s - i * s,
                s + 1,
                s + 1,
                check_color,
            )

    def draw_arrow_right(
        self,
        x: int,
        y: int,
        length: int,
        color: tuple[int, int, int],
    ) -> None:
        shaft = max(4, length - 7)
        self.fill_rect(x, y - 1, shaft, 3, color)
        head_x = x + shaft
        for i in range(7):
            half = max(0, 5 - i)
            self.fill_rect(head_x + i, y - half, 1, 2 * half + 1, color)

    def draw_stylized_qr(
        self,
        x: int,
        y: int,
        size: int,
        accent: tuple[int, int, int],
        seed: int = 2026,
    ) -> None:
        """Render a crisp white plate with a 21x21 stylized VietQR matrix."""
        self.fill_rounded_rect(x, y, size, size, 10, (255, 255, 255), border=(226, 232, 240), border_w=2)
        pad = max(6, size // 12)
        inner = size - 2 * pad
        modules = 21
        cell = max(2, inner // modules)
        grid_px = cell * modules
        ox = x + (size - grid_px) // 2
        oy = y + (size - grid_px) // 2
        dark = (15, 23, 42)

        def _is_finder(r: int, c: int, fr: int, fc: int) -> int:
            dr = r - fr
            dc = c - fc
            if 0 <= dr < 7 and 0 <= dc < 7:
                if dr in (0, 6) or dc in (0, 6):
                    return 2
                if 2 <= dr <= 4 and 2 <= dc <= 4:
                    return 2
                return 0
            return -1

        for r in range(modules):
            for c in range(modules):
                state = -1
                for fr, fc in ((0, 0), (0, 14), (14, 0)):
                    res = _is_finder(r, c, fr, fc)
                    if res >= 0:
                        state = res
                        break
                if state == -1:
                    # Quiet separator around finders
                    if (r == 7 and (c <= 7 or c >= 13)) or (c == 7 and (r <= 7 or r >= 13)):
                        state = 0
                    elif r == 13 and c <= 7:
                        state = 0
                    elif c == 13 and r <= 7:
                        state = 0
                    elif 8 <= r <= 12 and 8 <= c <= 12:
                        # Center accent emblem
                        state = 3 if (r in (8, 12) or c in (8, 12) or (r == 10 and c == 10)) else 0
                    else:
                        # Deterministic high-contrast data modules
                        hval = ((r * 37 + c * 17 + seed) ^ (r * c * 13 + 7)) % 11
                        state = 1 if hval in (0, 1, 3, 5, 7, 9) else 0
                if state == 1:
                    self.fill_rect(ox + c * cell, oy + r * cell, cell, cell, dark)
                elif state == 2:
                    self.fill_rect(ox + c * cell, oy + r * cell, cell, cell, dark)
                elif state == 3:
                    self.fill_rect(ox + c * cell, oy + r * cell, cell, cell, accent)

    def measure_text(self, text: str, scale: int, letter_gap: int = 1) -> int:
        folded = _fold_ascii_upper(text)
        if not folded:
            return 0
        return len(folded) * (5 + letter_gap) * scale - letter_gap * scale

    def draw_text(
        self,
        x: int,
        y: int,
        text: str,
        scale: int,
        color: tuple[int, int, int],
        *,
        shadow: tuple[int, int, int] | None = None,
        letter_gap: int = 1,
    ) -> int:
        folded = _fold_ascii_upper(text)
        step = (5 + letter_gap) * scale
        if shadow is not None:
            s_off = max(1, scale // 2)
            self._draw_glyph_run(x + s_off, y + s_off, folded, scale, step, shadow)
        self._draw_glyph_run(x, y, folded, scale, step, color)
        return self.measure_text(folded, scale, letter_gap)

    def _draw_glyph_run(
        self,
        x: int,
        y: int,
        folded: str,
        scale: int,
        step: int,
        color: tuple[int, int, int],
    ) -> None:
        cx = x
        for ch in folded:
            rows = _FONT_5X7.get(ch, _FONT_5X7[" "])
            for ry, bits in enumerate(rows):
                if bits == 0:
                    continue
                py = y + ry * scale
                for rx in range(5):
                    if bits & (1 << (4 - rx)):
                        self.fill_rect(cx + rx * scale, py, scale, scale, color)
            cx += step

    def draw_pill(
        self,
        x: int,
        y: int,
        text: str,
        scale: int,
        bg: tuple[int, int, int],
        border: tuple[int, int, int],
        fg: tuple[int, int, int],
        *,
        pad_x: int = 16,
        pad_y: int = 9,
        dot_color: tuple[int, int, int] | None = None,
    ) -> int:
        tw = self.measure_text(text, scale)
        th = 7 * scale
        dot_space = 18 if dot_color is not None else 0
        w = tw + 2 * pad_x + dot_space
        h = th + 2 * pad_y
        self.fill_rounded_rect(x, y, w, h, h // 2, bg, border=border, border_w=2)
        tx = x + pad_x
        if dot_color is not None:
            self.fill_circle(x + pad_x + 4, y + h // 2, 4, dot_color)
            tx += dot_space
        self.draw_text(tx, y + pad_y, text, scale, fg)
        return w


def _png_chunk(chunk_type: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(chunk_type + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + chunk_type + data + struct.pack(">I", crc)


def _encode_png_rgb(canvas: _RgbCanvas) -> bytes:
    w, h = canvas.w, canvas.h
    stride = canvas.stride
    buf = canvas.buf
    raw = bytearray(h * (stride + 1))
    dst = 0
    for y in range(h):
        raw[dst] = 0
        dst += 1
        src = y * stride
        raw[dst : dst + stride] = buf[src : src + stride]
        dst += stride
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    idat = zlib.compress(bytes(raw), level=6)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", idat)
        + _png_chunk(b"IEND", b"")
    )


# =============================================================================
# Section 3: Four Card PNG Renderers (1200x630, Safe Non-Overlapping Grid)
# =============================================================================


def _draw_card_shell(
    canvas: _RgbCanvas,
    bg_top: tuple[int, int, int],
    bg_bot: tuple[int, int, int],
    glow1: tuple[int, int, int, tuple[int, int, int], float],
    glow2: tuple[int, int, int, tuple[int, int, int], float],
    top_stops: tuple[tuple[int, int, int], ...],
    shell_fill: tuple[int, int, int],
    shell_border: tuple[int, int, int],
    grid_color: tuple[int, int, int],
) -> None:
    canvas.fill_vgrad(bg_top, bg_bot)
    canvas.add_radial_glow_4x4(*glow1)
    canvas.add_radial_glow_4x4(*glow2)
    canvas.draw_dot_grid(28, grid_color, dot_size=2, x0=18, y0=18)
    # Main inner container (36, 32, 1128, 566, r=24)
    canvas.fill_rounded_rect(36, 32, 1128, 566, 24, shell_fill, border=shell_border, border_w=2)
    # Inset top accent bar inside container
    canvas.fill_hgrad_rect(64, 34, 1072, 5, top_stops)


def _draw_left_footer_url(
    canvas: _RgbCanvas,
    accent: tuple[int, int, int],
    brand_label: str = "AGENT INCOME STUDIO",
) -> None:
    canvas.fill_rounded_rect(72, 540, 26, 26, 7, accent)
    canvas.fill_rect(78, 554, 4, 7, (255, 255, 255))
    canvas.fill_rect(84, 549, 4, 12, (255, 255, 255))
    canvas.fill_rect(90, 545, 4, 16, (52, 211, 153))
    canvas.draw_text(108, 541, brand_label, 1, (148, 163, 184))
    canvas.draw_text(108, 553, SITE_DISPLAY_URL, 2, (226, 232, 240))


def _render_png_shopee_hkd() -> bytes:
    c = _RgbCanvas()
    _draw_card_shell(
        c,
        bg_top=(8, 14, 28),
        bg_bot=(17, 28, 51),
        glow1=(210, 140, 390, (16, 185, 129), 0.24),
        glow2=(1020, 490, 420, (6, 182, 212), 0.22),
        top_stops=((16, 185, 129), (6, 182, 212), (99, 102, 241)),
        shell_fill=(13, 21, 40),
        shell_border=(36, 54, 86),
        grid_color=(24, 36, 62),
    )

    # Left column (x = 72..724)
    c.draw_pill(
        72,
        66,
        "FREE 2026 TOOL · NO LOGIN",
        2,
        bg=(12, 46, 44),
        border=(16, 185, 129),
        fg=(110, 231, 183),
        dot_color=(52, 211, 153),
    )
    c.draw_text(72, 126, "SHOPEE / TIKTOK 2026", 5, (248, 250, 252), shadow=(4, 8, 18))
    c.draw_text(72, 178, "MARGIN & HKD 1-TY", 5, (52, 211, 153), shadow=(4, 18, 16))

    c.draw_text(72, 240, "PHI SAN 18-28%+ · HOAN HANG · BREAK-EVEN ROAS", 2, (203, 213, 225))
    c.draw_text(72, 268, "SO S1A/S2A-HKD · HOAN 1.5% · GIAM 30% TNCN", 2, (148, 163, 184))

    # 3 feature chips
    cx = 72
    for label, bg, bd, fg in (
        ("FREE WEB TOOL", (15, 42, 58), (6, 182, 212), (165, 243, 252)),
        ("S1A/S2A-HKD", (12, 46, 44), (16, 185, 129), (167, 243, 208)),
        ("TNCN 5 BAC", (31, 29, 74), (99, 102, 241), (199, 210, 254)),
    ):
        w = c.draw_pill(cx, 310, label, 2, bg=bg, border=bd, fg=fg, pad_x=14, pad_y=8)
        cx += w + 12

    # Callout box with inset rounded accent bar (zero corner overhang)
    c.fill_rounded_rect(72, 370, 648, 144, 16, (18, 30, 54), border=(46, 72, 110), border_w=2)
    c.fill_rounded_rect(84, 384, 6, 116, 3, (16, 185, 129))
    c.draw_text(104, 388, "FREE WEB TOOL | PRO APP: 99.000 VND (~$3.80)", 2, (248, 250, 252))
    c.draw_text(104, 418, "MEMO: AIS SHOPMARGIN · MB BANK · STK: 0343814123", 2, (52, 211, 153))
    c.draw_text(104, 452, "CHECK RECIPIENT NAME IN BANKING APP UPON VIETQR SCAN", 1, (203, 213, 225))
    c.draw_text(
        104,
        472,
        "REF TOOL ONLY · VERIFY AT THUEDIENTU.GDT.GOV.VN / ETAX MOBILE",
        1,
        (253, 230, 138),
    )

    _draw_left_footer_url(c, (16, 185, 129))

    # Right Mockup Panel (x=756, y=66, w=376, h=498)
    c.fill_rounded_rect(756, 66, 376, 498, 20, (15, 25, 46), border=(45, 70, 108), border_w=2)
    # Window chrome dots
    c.fill_circle(780, 90, 5, (248, 113, 113))
    c.fill_circle(798, 90, 5, (251, 191, 36))
    c.fill_circle(816, 90, 5, (52, 211, 153))
    c.draw_text(836, 83, "SHOPEE & HKD 2026", 2, (226, 232, 240))
    c.fill_rect(774, 108, 340, 1, (38, 56, 88))

    # Input assumption pill line (transparent math)
    c.draw_text(778, 118, "250K ORD · VOUCH 10K · FEE 23% · RET 8%", 1, (148, 163, 184))

    # 2 KPI tiles (Contract #5 exact verified math: +47.464 VND & ROAS 3.31X)
    c.fill_rounded_rect(776, 138, 162, 74, 12, (12, 42, 46), border=(16, 185, 129), border_w=2)
    c.draw_text(790, 150, "NET PROFIT / ORD", 1, (167, 243, 208))
    c.draw_text(790, 174, "+47.464 VND", 2, (52, 211, 153))

    c.fill_rounded_rect(950, 138, 162, 74, 12, (22, 34, 66), border=(56, 189, 248), border_w=2)
    c.draw_text(964, 150, "BREAK-EVEN ROAS", 1, (186, 230, 253))
    c.draw_text(964, 174, "ROAS 3.31X", 2, (56, 189, 248))

    # 5-bar cost/profit breakdown chart
    c.fill_rounded_rect(776, 224, 336, 126, 12, (19, 31, 56), border=(38, 56, 88), border_w=1)
    c.draw_text(792, 236, "240K NET REV SPLIT (EXACT MODEL)", 1, (203, 213, 225))
    # Subtle gridlines
    for gy in (264, 290, 316):
        c.fill_rect(792, gy, 304, 1, (30, 46, 74))
    bars = (
        ("COGS", "90K", 54, (99, 102, 241)),
        ("FEES", "62K", 40, (245, 158, 11)),
        ("ADS", "25K", 22, (56, 189, 248)),
        ("RET", "10K", 14, (244, 63, 94)),
        ("NET", "47K", 34, (16, 185, 129)),
    )
    bx = 796
    base_y = 326
    for label, val, bh, col in bars:
        c.fill_rounded_rect(bx, base_y - bh, 44, bh, 6, col)
        c.draw_text(bx + 8, base_y - bh - 12, val, 1, (226, 232, 240))
        c.draw_text(bx + 8, base_y + 8, label, 1, (148, 163, 184))
        bx += 62

    # Emerald HKD 1-Ty Status Tile
    c.fill_rounded_rect(776, 362, 336, 76, 12, (10, 44, 40), border=(16, 185, 129), border_w=2)
    c.draw_text(792, 374, "HKD <= 1 TY (ND 68/141)", 2, (110, 231, 183))
    c.draw_text(792, 398, "EXEMPT VAT/PIT · S1A-HKD · REFUND 1.5%", 1, (248, 250, 252))
    c.draw_text(792, 416, "1-10 TY: S2A-HKD · -30% PIT (NQ 43)", 1, (167, 243, 208))

    # Bottom mini card with stylized QR + 5-Bracket PIT
    c.fill_rounded_rect(776, 450, 336, 98, 12, (19, 31, 56), border=(46, 70, 108), border_w=1)
    c.draw_stylized_qr(788, 461, 76, (16, 185, 129), seed=20261)
    c.draw_text(876, 464, "5-BRACKET PIT (LUAT 109)", 1, (56, 189, 248))
    c.draw_text(876, 482, "SELF: 15.5M/MO", 2, (248, 250, 252))
    c.draw_text(876, 506, "DEP: 6.2M/MO · 5%-35%", 1, (203, 213, 225))
    c.draw_text(876, 524, "DEADLINE: 31/01/2027", 1, (253, 230, 138))

    return _encode_png_rgb(c)


def _render_png_combo_2026() -> bytes:
    c = _RgbCanvas()
    _draw_card_shell(
        c,
        bg_top=(17, 14, 27),
        bg_bot=(29, 22, 51),
        glow1=(230, 150, 400, (245, 158, 11), 0.24),
        glow2=(1010, 480, 420, (225, 29, 72), 0.22),
        top_stops=((245, 158, 11), (244, 63, 94), (16, 185, 129)),
        shell_fill=(22, 18, 38),
        shell_border=(68, 52, 98),
        grid_color=(36, 28, 58),
    )

    c.draw_pill(
        72,
        66,
        "HERO BUNDLE · SAVE >50% · ONE-TIME",
        2,
        bg=(56, 36, 14),
        border=(245, 158, 11),
        fg=(253, 230, 138),
        dot_color=(245, 158, 11),
    )
    c.draw_text(72, 126, "COMBO TONG KET 2026", 5, (248, 250, 252), shadow=(10, 6, 18))
    c.draw_text(72, 178, "& TET DINH MUI 2027", 5, (251, 191, 36), shadow=(24, 12, 6))

    c.draw_text(72, 240, "3 PRO OFFLINE APPS + EXCEL S1A/S2A-HKD (TT 152)", 2, (226, 232, 240))
    c.draw_text(72, 268, "KE HOACH NHAP TET + APPS SCRIPT PDF-DRIVE-MAIL", 2, (168, 162, 196))

    cx = 72
    for label, bg, bd, fg in (
        ("3 PRO APPS", (54, 34, 18), (245, 158, 11), (253, 230, 138)),
        ("2 XLSX WORKBOOKS", (58, 20, 40), (244, 63, 94), (254, 205, 211)),
        ("APPS SCRIPT", (14, 48, 44), (16, 185, 129), (167, 243, 208)),
    ):
        w = c.draw_pill(cx, 310, label, 2, bg=bg, border=bd, fg=fg, pad_x=14, pad_y=8)
        cx += w + 12

    # Callout box
    c.fill_rounded_rect(72, 370, 648, 144, 16, (30, 24, 52), border=(84, 64, 118), border_w=2)
    c.fill_rounded_rect(84, 384, 6, 116, 3, (245, 158, 11))
    c.draw_text(104, 388, "249.000 VND (~$9.60 USD · 7-DAY REFUND)", 2, (253, 230, 138))
    c.draw_text(104, 418, "MEMO: AIS COMBO2026 · MB BANK · STK: 0343814123", 2, (52, 211, 153))
    c.draw_text(104, 452, "PRIVATE GOOGLE DRIVE ZIP · FREE UPDATES THROUGH Q1 2027", 1, (226, 232, 240))
    c.draw_text(
        104,
        472,
        "VERIFY RECIPIENT NAME IN BANKING APP · ZALO: 0343814123",
        1,
        (203, 213, 225),
    )

    _draw_left_footer_url(c, (245, 158, 11))

    # Right Mockup Panel: 4 Stacked Deliverable Tiles + VietQR Checkout Card
    c.fill_rounded_rect(756, 66, 376, 498, 20, (25, 20, 44), border=(76, 58, 110), border_w=2)
    c.fill_circle(780, 90, 5, (248, 113, 113))
    c.fill_circle(798, 90, 5, (251, 191, 36))
    c.fill_circle(816, 90, 5, (52, 211, 153))
    c.draw_text(836, 83, "BUNDLE CONTENTS", 2, (248, 250, 252))
    c.fill_rect(774, 108, 340, 1, (64, 48, 94))

    items = (
        ("BILLCRAFT PRO V2.0", "A4 PDF · OFFLINE EMVCO VIETQR", (16, 185, 129)),
        ("SCOPE SHIELD PRO", "VI/EN SOW · 2 .MD + CHANGE ORDER", (56, 189, 248)),
        ("SHOPMARGIN HKD 2026", "8 PRESETS · MULTI-SKU · 5-BAC PIT", (245, 158, 11)),
        ("2X .XLSX + APPS SCRIPT", "S1A/S2A-HKD · TET 2027 · PDF-MAIL", (244, 63, 94)),
    )
    iy = 120
    for title, sub, badge_col in items:
        c.fill_rounded_rect(776, iy, 336, 58, 12, (34, 28, 58), border=(70, 56, 104), border_w=1)
        c.draw_check_badge(802, iy + 29, 14, badge_col, (15, 23, 42))
        c.draw_text(828, iy + 13, title, 2, (248, 250, 252))
        c.draw_text(828, iy + 36, sub, 1, (196, 181, 253))
        iy += 66

    # Bottom VietQR Checkout Card
    c.fill_rounded_rect(776, 392, 336, 156, 14, (36, 26, 54), border=(245, 158, 11), border_w=2)
    c.draw_stylized_qr(792, 412, 114, (245, 158, 11), seed=20262)
    c.draw_text(920, 412, "HERO COMBO 2026", 1, (253, 230, 138))
    c.draw_text(920, 432, "249.000 VND", 2, (248, 250, 252))
    c.draw_text(920, 458, "AIS COMBO2026", 2, (52, 211, 153))
    c.draw_text(920, 486, "MB BANK · 0% FEE", 1, (203, 213, 225))
    c.draw_text(920, 504, "STK: 0343814123", 1, (203, 213, 225))
    c.draw_text(920, 522, "3 APPS = 297K+ ALONE", 1, (251, 191, 36))

    return _encode_png_rgb(c)


def _render_png_setup_24h() -> bytes:
    c = _RgbCanvas()
    _draw_card_shell(
        c,
        bg_top=(11, 16, 38),
        bg_bot=(23, 29, 66),
        glow1=(220, 150, 400, (99, 102, 241), 0.26),
        glow2=(1010, 490, 420, (14, 165, 233), 0.24),
        top_stops=((99, 102, 241), (14, 165, 233), (16, 185, 129)),
        shell_fill=(15, 22, 50),
        shell_border=(50, 66, 116),
        grid_color=(26, 36, 74),
    )

    c.draw_pill(
        72,
        66,
        "DONE-FOR-YOU 24H · 50% DEPOSIT",
        2,
        bg=(26, 32, 82),
        border=(99, 102, 241),
        fg=(199, 210, 254),
        dot_color=(56, 189, 248),
    )
    c.draw_text(72, 126, "24H CUSTOM SETUP", 5, (248, 250, 252), shadow=(6, 10, 28))
    c.draw_text(72, 178, "BRANDED & AUTOMATED", 5, (56, 189, 248), shadow=(6, 18, 36))

    c.draw_text(72, 240, "LOGO · VIETQR · 30-100 SKU · S1A/S2A SHEETS", 2, (226, 232, 240))
    c.draw_text(72, 268, "PRO: VIETQR LANDING PAGE + APPS SCRIPT AUTO", 2, (165, 180, 252))

    cx = 72
    for label, bg, bd, fg in (
        ("INCLUDES COMBO 249K", (28, 34, 84), (99, 102, 241), (199, 210, 254)),
        ("50% DEPOSIT", (14, 46, 66), (14, 165, 233), (186, 230, 253)),
        ("24H DELIVERY", (12, 48, 44), (16, 185, 129), (167, 243, 208)),
    ):
        w = c.draw_pill(cx, 310, label, 2, bg=bg, border=bd, fg=fg, pad_x=13, pad_y=8)
        cx += w + 10

    # Callout box
    c.fill_rounded_rect(72, 370, 648, 144, 16, (21, 30, 66), border=(62, 82, 142), border_w=2)
    c.fill_rounded_rect(84, 384, 6, 116, 3, (56, 189, 248))
    c.draw_text(104, 388, "STD: 590.000 VND (DEP 295K) · AIS SETUP590", 2, (248, 250, 252))
    c.draw_text(104, 418, "PRO: 890.000 VND (DEP 445K) · AIS SETUP890", 2, (56, 189, 248))
    c.draw_text(104, 452, "MB BANK · STK: 0343814123 · ZALO: 0343814123 · PAY 50% ON DEMO", 1, (167, 243, 208))
    c.draw_text(
        104,
        472,
        "VERIFY RECIPIENT NAME IN BANKING APP UPON VIETQR SCAN",
        1,
        (203, 213, 225),
    )

    _draw_left_footer_url(c, (99, 102, 241))

    # Right Mockup Panel: 2 Service Tier Cards + 3-Step Horizontal Workflow
    c.fill_rounded_rect(756, 66, 376, 498, 20, (19, 27, 58), border=(56, 74, 128), border_w=2)
    c.fill_circle(780, 90, 5, (248, 113, 113))
    c.fill_circle(798, 90, 5, (251, 191, 36))
    c.fill_circle(816, 90, 5, (52, 211, 153))
    c.draw_text(836, 83, "24H SERVICE TIERS", 2, (248, 250, 252))
    c.fill_rect(774, 108, 340, 1, (48, 64, 112))

    # Tier 1: Standard 590k
    c.fill_rounded_rect(776, 120, 336, 144, 14, (26, 36, 78), border=(99, 102, 241), border_w=2)
    c.draw_pill(790, 132, "STANDARD", 1, bg=(44, 52, 114), border=(129, 140, 248), fg=(224, 231, 255), pad_x=10, pad_y=5)
    c.draw_text(968, 136, "590.000 VND", 2, (248, 250, 252))
    c.draw_text(792, 168, "MEMO: AIS SETUP590 · DEP 295K", 1, (56, 189, 248))
    c.draw_text(792, 190, "+ FULL COMBO 249K INCLUDED", 1, (226, 232, 240))
    c.draw_text(792, 210, "+ BRAND LOGO + VIETQR + 30 SKUS", 1, (203, 213, 225))
    c.draw_text(792, 230, "+ S1A/S2A GOOGLE SHEET ON DRIVE", 1, (203, 213, 225))

    # Tier 2: Full Automation Pro 890k
    c.fill_rounded_rect(776, 278, 336, 158, 14, (16, 40, 64), border=(16, 185, 129), border_w=2)
    c.draw_pill(790, 290, "FULL AUTO PRO", 1, bg=(12, 66, 62), border=(52, 211, 153), fg=(167, 243, 208), pad_x=10, pad_y=5)
    c.draw_text(968, 294, "890.000 VND", 2, (52, 211, 153))
    c.draw_text(792, 326, "MEMO: AIS SETUP890 · DEP 445K", 1, (253, 230, 138))
    c.draw_text(792, 348, "+ EVERYTHING IN STANDARD 590K", 1, (226, 232, 240))
    c.draw_text(792, 368, "+ CUSTOM VIETQR LANDING PAGE", 1, (203, 213, 225))
    c.draw_text(792, 388, "+ APPS SCRIPT PDF-DRIVE-GMAIL", 1, (203, 213, 225))
    c.draw_text(792, 408, "+ UP TO 100 SKUS · 14D SUPPORT", 1, (167, 243, 208))

    # Bottom 3-step workflow bar
    c.fill_rounded_rect(776, 450, 336, 98, 14, (24, 33, 70), border=(56, 74, 128), border_w=1)
    c.draw_text(792, 464, "3-STEP 24H WORKFLOW", 1, (165, 180, 252))
    steps = (
        ("1", "INTAKE", (99, 102, 241)),
        ("2", "BUILD", (14, 165, 233)),
        ("3", "GO-LIVE", (16, 185, 129)),
    )
    sx = 788
    for idx, (num, lbl, col) in enumerate(steps):
        c.fill_rounded_rect(sx, 486, 88, 48, 10, (17, 24, 52), border=col, border_w=2)
        c.fill_circle(sx + 16, 510, 9, col)
        c.draw_text(sx + 14, 506, num, 1, (15, 23, 42))
        c.draw_text(sx + 31, 506, lbl, 1, (248, 250, 252))
        if idx < 2:
            c.draw_arrow_right(sx + 92, 510, 18, (148, 163, 184))
        sx += 112

    return _encode_png_rgb(c)


def _render_png_billcraft_scope() -> bytes:
    c = _RgbCanvas()
    _draw_card_shell(
        c,
        bg_top=(9, 21, 29),
        bg_bot=(16, 36, 54),
        glow1=(220, 150, 400, (20, 184, 166), 0.24),
        glow2=(1010, 490, 420, (79, 70, 229), 0.24),
        top_stops=((79, 70, 229), (20, 184, 166), (52, 211, 153)),
        shell_fill=(13, 27, 39),
        shell_border=(38, 72, 96),
        grid_color=(22, 42, 60),
    )

    c.draw_pill(
        72,
        66,
        "FREELANCER PRO KIT · 100% OFFLINE",
        2,
        bg=(14, 48, 52),
        border=(20, 184, 166),
        fg=(153, 246, 228),
        dot_color=(45, 212, 191),
    )
    c.draw_text(72, 126, "BILLCRAFT PRO +", 5, (248, 250, 252), shadow=(4, 12, 18))
    c.draw_text(72, 178, "SCOPE SHIELD PRO", 5, (45, 212, 191), shadow=(4, 22, 24))

    c.draw_text(72, 240, "A4 PDF INVOICE + OFFLINE EMVCO VIETQR + LOGO", 2, (226, 232, 240))
    c.draw_text(72, 268, "VI/EN SOW CONTRACT · MILESTONES · KILL FEE · .MD", 2, (148, 163, 184))

    cx = 72
    for label, bg, bd, fg in (
        ("A4 PDF + VIETQR", (28, 30, 74), (99, 102, 241), (199, 210, 254)),
        ("VI/EN CONTRACTS", (14, 48, 52), (20, 184, 166), (153, 246, 228)),
        ("FREE LITE DEMO", (14, 48, 40), (16, 185, 129), (167, 243, 208)),
    ):
        w = c.draw_pill(cx, 310, label, 2, bg=bg, border=bd, fg=fg, pad_x=14, pad_y=8)
        cx += w + 12

    # Callout box
    c.fill_rounded_rect(72, 370, 648, 144, 16, (18, 36, 52), border=(46, 86, 114), border_w=2)
    c.fill_rounded_rect(84, 384, 6, 116, 3, (20, 184, 166))
    c.draw_text(104, 388, "99.000 VND / APP (ALL IN COMBO: 249.000 VND)", 2, (248, 250, 252))
    c.draw_text(104, 418, "MEMOS: AIS BILLCRAFT · AIS SCOPESHIELD", 2, (45, 212, 191))
    c.draw_text(104, 452, "MB BANK · STK: 0343814123 · 7-DAY REFUND · ZERO SUBSCRIPTION", 1, (226, 232, 240))
    c.draw_text(
        104,
        472,
        "VERIFY RECIPIENT NAME IN BANKING APP · 2 .MD TEMPLATES + APPX A",
        1,
        (203, 213, 225),
    )

    _draw_left_footer_url(c, (20, 184, 166))

    # Right Mockup Panel: Light A4 Invoice Sheet + Scope Shield Milestones Card
    c.fill_rounded_rect(756, 66, 376, 498, 20, (16, 32, 46), border=(44, 80, 108), border_w=2)
    c.fill_circle(780, 90, 5, (248, 113, 113))
    c.fill_circle(798, 90, 5, (251, 191, 36))
    c.fill_circle(816, 90, 5, (52, 211, 153))
    c.draw_text(836, 83, "A4 INVOICE + SOW", 2, (248, 250, 252))
    c.fill_rect(774, 108, 340, 1, (38, 70, 96))

    # Light A4 Invoice Mockup Card
    c.fill_rounded_rect(776, 120, 336, 220, 14, (248, 250, 252), border=(203, 213, 225), border_w=2)
    # Indigo header inside invoice
    c.fill_rounded_rect(784, 128, 320, 38, 9, (67, 56, 202))
    c.draw_text(798, 143, "INVOICE #INV-2026-001", 1, (255, 255, 255))
    c.draw_text(1046, 143, "A4 PDF", 1, (199, 210, 254))

    # Invoice line items (exact math: 3,150,000 + 8% VAT 252,000 = 3,402,000 VND)
    c.draw_text(794, 180, "LANDING PAGE DESIGN", 1, (15, 23, 42))
    c.draw_text(794, 196, "SUBTOTAL: 3.150.000 VND", 1, (71, 85, 105))
    c.draw_text(794, 212, "VAT (8%):   252.000 VND", 1, (71, 85, 105))
    c.fill_rect(794, 228, 196, 1, (203, 213, 225))
    c.fill_rounded_rect(794, 238, 196, 40, 8, (236, 253, 245), border=(16, 185, 129), border_w=2)
    c.draw_text(808, 251, "3.402.000 VND", 2, (4, 120, 87))
    c.draw_text(794, 290, "OFFLINE EMVCO VIETQR", 1, (67, 56, 202))
    c.draw_text(794, 308, "5 CURRENCIES · LOGO · SIGN", 1, (100, 116, 139))

    # Right 92x92 stylized VietQR on A4 sheet
    c.draw_stylized_qr(1004, 182, 92, (67, 56, 202), seed=20264)
    c.draw_text(1014, 282, "NAPAS 247", 1, (71, 85, 105))

    # Scope Shield Milestone Card
    c.fill_rounded_rect(776, 354, 336, 194, 14, (20, 40, 58), border=(20, 184, 166), border_w=2)
    c.draw_text(792, 370, "SCOPE SHIELD · MILESTONES (100%)", 1, (153, 246, 228))
    # Segmented 40 / 30 / 30 bar (total width 304)
    c.fill_rounded_rect(792, 392, 120, 30, 6, (79, 70, 229))
    c.draw_text(826, 403, "40% DEP", 1, (255, 255, 255))
    c.fill_rounded_rect(916, 392, 88, 30, 6, (13, 148, 136))
    c.draw_text(934, 403, "30% BETA", 1, (255, 255, 255))
    c.fill_rounded_rect(1008, 392, 88, 30, 6, (16, 185, 129))
    c.draw_text(1024, 403, "30% FIN", 1, (15, 23, 42))

    # 2 clause pills
    c.fill_rounded_rect(792, 438, 146, 42, 8, (26, 48, 70), border=(56, 189, 248), border_w=1)
    c.draw_text(804, 448, "CHANGE / KILL FEE", 1, (186, 230, 253))
    c.draw_text(804, 464, "SCOPE GUARD", 1, (148, 163, 184))

    c.fill_rounded_rect(950, 438, 146, 42, 8, (26, 48, 70), border=(52, 211, 153), border_w=1)
    c.draw_text(962, 448, "IP ON 100% PAY", 1, (167, 243, 208))
    c.draw_text(962, 464, "VI / EN / BILINGUAL", 1, (148, 163, 184))

    c.draw_text(792, 498, "EXPORT: A4 PDF · 2 .MD · JSON", 1, (226, 232, 240))
    c.draw_text(792, 518, "FREE LITE DEMO ONLINE · NO LOGIN", 1, (45, 212, 191))

    return _encode_png_rgb(c)


# =============================================================================
# Section 4: Four Crisp Vector SVG Renderers (1200x630, Full Vietnamese UTF-8)
# =============================================================================


def _svg_qr_group(x: int, y: int, size: int, accent: str, seed: int) -> str:
    """Emit crisp deterministic vector QR group inside SVG."""
    pad = max(6, size // 12)
    inner = size - 2 * pad
    modules = 21
    cell = inner / modules
    ox = x + pad
    oy = y + pad
    parts = [
        f'<rect x="{x}" y="{y}" width="{size}" height="{size}" rx="10" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.5"/>'
    ]
    for r in range(modules):
        for c in range(modules):
            in_finder = False
            dark = False
            is_accent = False
            for fr, fc in ((0, 0), (0, 14), (14, 0)):
                dr = r - fr
                dc = c - fc
                if 0 <= dr < 7 and 0 <= dc < 7:
                    in_finder = True
                    if dr in (0, 6) or dc in (0, 6) or (2 <= dr <= 4 and 2 <= dc <= 4):
                        dark = True
                    break
            if not in_finder:
                sep = (
                    (r == 7 and (c <= 7 or c >= 13))
                    or (c == 7 and (r <= 7 or r >= 13))
                    or (r == 13 and c <= 7)
                    or (c == 13 and r <= 7)
                )
                if not sep:
                    if 8 <= r <= 12 and 8 <= c <= 12:
                        if r in (8, 12) or c in (8, 12) or (r == 10 and c == 10):
                            is_accent = True
                    else:
                        hval = ((r * 37 + c * 17 + seed) ^ (r * c * 13 + 7)) % 11
                        dark = hval in (0, 1, 3, 5, 7, 9)
            if dark or is_accent:
                fill = accent if is_accent else "#0f172a"
                rx = ox + c * cell
                ry = oy + r * cell
                parts.append(
                    f'<rect x="{rx:.1f}" y="{ry:.1f}" width="{cell + 0.2:.1f}" height="{cell + 0.2:.1f}" fill="{fill}"/>'
                )
    return "\n    ".join(parts)


def _svg_wrap(
    slug: str,
    title: str,
    desc: str,
    bg_stops: tuple[str, str],
    top_stops: tuple[str, str, str],
    glow1: tuple[int, int, int, str, float],
    glow2: tuple[int, int, int, str, float],
    shell_fill: str,
    shell_stroke: str,
    body_markup: str,
) -> str:
    g1x, g1y, g1r, g1c, g1a = glow1
    g2x, g2y, g2r, g2c, g2a = glow2
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {CARD_WIDTH} {CARD_HEIGHT}" width="{CARD_WIDTH}" height="{CARD_HEIGHT}" role="img" aria-labelledby="{_xml_text(slug)}-title {_xml_text(slug)}-desc">
  <title id="{_xml_text(slug)}-title">{_xml_text(title)}</title>
  <desc id="{_xml_text(slug)}-desc">{_xml_text(desc)}</desc>
  <defs>
    <linearGradient id="bg-grad" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{bg_stops[0]}"/>
      <stop offset="100%" stop-color="{bg_stops[1]}"/>
    </linearGradient>
    <linearGradient id="top-bar" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{top_stops[0]}"/>
      <stop offset="50%" stop-color="{top_stops[1]}"/>
      <stop offset="100%" stop-color="{top_stops[2]}"/>
    </linearGradient>
    <radialGradient id="glow-a" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{g1c}" stop-opacity="{g1a}"/>
      <stop offset="100%" stop-color="{g1c}" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="glow-b" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{g2c}" stop-opacity="{g2a}"/>
      <stop offset="100%" stop-color="{g2c}" stop-opacity="0"/>
    </radialGradient>
    <pattern id="dot-grid" width="28" height="28" patternUnits="userSpaceOnUse">
      <circle cx="2" cy="2" r="1.2" fill="#94a3b8" fill-opacity="0.16"/>
    </pattern>
    <style>
      .sans {{ font-family: Inter, 'Segoe UI', system-ui, -apple-system, Roboto, Arial, sans-serif; }}
      .mono {{ font-family: 'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }}
    </style>
  </defs>
  <rect width="{CARD_WIDTH}" height="{CARD_HEIGHT}" fill="url(#bg-grad)"/>
  <circle cx="{g1x}" cy="{g1y}" r="{g1r}" fill="url(#glow-a)"/>
  <circle cx="{g2x}" cy="{g2y}" r="{g2r}" fill="url(#glow-b)"/>
  <rect width="{CARD_WIDTH}" height="{CARD_HEIGHT}" fill="url(#dot-grid)"/>
  <rect x="36" y="32" width="1128" height="566" rx="24" fill="{shell_fill}" stroke="{shell_stroke}" stroke-width="2"/>
  <rect x="64" y="34" width="1072" height="5" rx="2.5" fill="url(#top-bar)"/>
  {body_markup}
</svg>
"""


def _render_svg_shopee_hkd() -> str:
    qr = _svg_qr_group(788, 460, 76, "#10b981", 20261)
    body = f"""
  <!-- Left Column -->
  <rect x="72" y="66" width="380" height="34" rx="17" fill="#0c2e2c" stroke="#10b981" stroke-width="1.5"/>
  <circle cx="92" cy="83" r="4.5" fill="#34d399"/>
  <text x="106" y="88" class="sans" font-size="13" font-weight="700" fill="#6ee7b7" letter-spacing="0.4">{_xml_text("MIỄN PHÍ 100% · KHÔNG CẦN ĐĂNG NHẬP")}</text>

  <text x="72" y="154" class="sans" font-size="38" font-weight="800" fill="#f8fafc">{_xml_text("Tính Lãi Shopee / TikTok 2026")}</text>
  <text x="72" y="202" class="sans" font-size="36" font-weight="800" fill="#34d399">{_xml_text("& Thuế HKD Ngưỡng 1 Tỷ")}</text>

  <text x="72" y="248" class="sans" font-size="17" font-weight="500" fill="#cbd5e1">{_xml_text("Phí sàn 18%–28%+ · Lỗ chìm hoàn hàng · Break-even ROAS")}</text>
  <text x="72" y="274" class="sans" font-size="16" font-weight="500" fill="#94a3b8">{_xml_text("Sổ S1a/S2a-HKD (TT 152) · Hoàn thuế 1,5% · Giảm 30% TNCN")}</text>

  <!-- Feature Chips -->
  <rect x="72" y="304" width="166" height="34" rx="17" fill="#0f2a3a" stroke="#06b6d4" stroke-width="1.5"/>
  <text x="155" y="326" text-anchor="middle" class="sans" font-size="13.5" font-weight="700" fill="#a5f3fc">{_xml_text("Công cụ Web Free")}</text>
  <rect x="250" y="304" width="150" height="34" rx="17" fill="#0c2e2c" stroke="#10b981" stroke-width="1.5"/>
  <text x="325" y="326" text-anchor="middle" class="sans" font-size="13.5" font-weight="700" fill="#a7f3d0">{_xml_text("S1a / S2a-HKD")}</text>
  <rect x="412" y="304" width="168" height="34" rx="17" fill="#1f1d4a" stroke="#6366f1" stroke-width="1.5"/>
  <text x="496" y="326" text-anchor="middle" class="sans" font-size="13.5" font-weight="700" fill="#c7d2fe">{_xml_text("TNCN 5 Bậc 2026")}</text>

  <!-- Callout Box -->
  <rect x="72" y="364" width="648" height="150" rx="16" fill="#121e36" stroke="#2e486e" stroke-width="2"/>
  <rect x="84" y="378" width="6" height="122" rx="3" fill="#10b981"/>
  <text x="104" y="396" class="sans" font-size="16" font-weight="800" fill="#f8fafc">{_xml_text("Dùng thử miễn phí online | Bản Pro Offline: 99.000 VNĐ (~$3.80)")}</text>
  <text x="104" y="426" class="mono" font-size="15.5" font-weight="700" fill="#34d399">{_xml_text("Memo: AIS SHOPMARGIN · MB Bank · STK: 0343814123")}</text>
  <text x="104" y="456" class="sans" font-size="13" fill="#cbd5e1">{_xml_text("Kiểm tra tên chủ TK hiển thị trực tiếp trên app ngân hàng khi quét VietQR.")}</text>
  <text x="104" y="482" class="sans" font-size="12.5" font-weight="600" fill="#fde68a">{_xml_text("Công cụ tham khảo — đối chiếu chính thức tại thuedientu.gdt.gov.vn / eTax Mobile.")}</text>

  <!-- Footer Brand & URL -->
  <rect x="72" y="540" width="28" height="28" rx="7" fill="#10b981"/>
  <rect x="78" y="555" width="4" height="8" rx="1" fill="#ffffff"/>
  <rect x="84" y="550" width="4" height="13" rx="1" fill="#ffffff"/>
  <rect x="90" y="546" width="4" height="17" rx="1" fill="#0f172a"/>
  <text x="110" y="551" class="sans" font-size="11.5" font-weight="700" fill="#94a3b8" letter-spacing="0.8">{_xml_text("AGENT INCOME STUDIO")}</text>
  <text x="110" y="568" class="mono" font-size="13.5" font-weight="600" fill="#e2e8f0">{_xml_text(SITE_DISPLAY_URL + "/tools/shopee-hkd-2026.html")}</text>

  <!-- Right Panel -->
  <rect x="756" y="66" width="376" height="498" rx="20" fill="#0f192e" stroke="#2d466c" stroke-width="2"/>
  <circle cx="780" cy="90" r="5" fill="#f87171"/>
  <circle cx="798" cy="90" r="5" fill="#fbbf24"/>
  <circle cx="816" cy="90" r="5" fill="#34d399"/>
  <text x="836" y="95" class="sans" font-size="14.5" font-weight="700" fill="#e2e8f0">{_xml_text("Shopee & HKD 2026 Calculator")}</text>
  <line x1="774" y1="108" x2="1114" y2="108" stroke="#263858" stroke-width="1"/>
  <text x="778" y="126" class="mono" font-size="11" fill="#94a3b8">{_xml_text("Đơn 250k · Voucher 10k · Phí 23% · Hoàn 8%")}</text>

  <!-- 2 KPI Tiles -->
  <rect x="776" y="138" width="162" height="74" rx="12" fill="#0c2a2e" stroke="#10b981" stroke-width="1.5"/>
  <text x="790" y="160" class="sans" font-size="11.5" font-weight="600" fill="#a7f3d0">{_xml_text("Lãi ròng kỳ vọng/đơn")}</text>
  <text x="790" y="192" class="mono" font-size="21" font-weight="800" fill="#34d399">{_xml_text("+47.464 đ")}</text>

  <rect x="950" y="138" width="162" height="74" rx="12" fill="#162242" stroke="#38bdf8" stroke-width="1.5"/>
  <text x="964" y="160" class="sans" font-size="11.5" font-weight="600" fill="#bae6fd">{_xml_text("Break-even ROAS")}</text>
  <text x="964" y="192" class="mono" font-size="21" font-weight="800" fill="#38bdf8">{_xml_text("3,31x")}</text>

  <!-- 5-Bar Chart -->
  <rect x="776" y="224" width="336" height="126" rx="12" fill="#131f38" stroke="#263858" stroke-width="1"/>
  <text x="792" y="241" class="sans" font-size="12" font-weight="700" fill="#cbd5e1">{_xml_text("Phân bổ doanh thu ròng 240.000đ / đơn")}</text>
  <line x1="792" y1="276" x2="1096" y2="276" stroke="#1e2e4a" stroke-width="1"/>
  <line x1="792" y1="301" x2="1096" y2="301" stroke="#1e2e4a" stroke-width="1"/>
  <line x1="792" y1="326" x2="1096" y2="326" stroke="#1e2e4a" stroke-width="1"/>
  <rect x="796" y="272" width="44" height="54" rx="6" fill="#6366f1"/>
  <text x="818" y="266" text-anchor="middle" class="mono" font-size="10.5" fill="#e2e8f0">90k</text>
  <text x="818" y="342" text-anchor="middle" class="sans" font-size="10.5" fill="#94a3b8">{_xml_text("Vốn")}</text>
  <rect x="858" y="289" width="44" height="37" rx="6" fill="#f59e0b"/>
  <text x="880" y="283" text-anchor="middle" class="mono" font-size="10.5" fill="#e2e8f0">62k</text>
  <text x="880" y="342" text-anchor="middle" class="sans" font-size="10.5" fill="#94a3b8">{_xml_text("Phí+Thuế")}</text>
  <rect x="920" y="311" width="44" height="15" rx="6" fill="#38bdf8"/>
  <text x="942" y="305" text-anchor="middle" class="mono" font-size="10.5" fill="#e2e8f0">25k</text>
  <text x="942" y="342" text-anchor="middle" class="sans" font-size="10.5" fill="#94a3b8">Ads</text>
  <rect x="982" y="318" width="44" height="8" rx="4" fill="#f43f5e"/>
  <text x="1004" y="312" text-anchor="middle" class="mono" font-size="10.5" fill="#e2e8f0">10k</text>
  <text x="1004" y="342" text-anchor="middle" class="sans" font-size="10.5" fill="#94a3b8">{_xml_text("Hoàn")}</text>
  <rect x="1044" y="298" width="44" height="28" rx="6" fill="#10b981"/>
  <text x="1066" y="292" text-anchor="middle" class="mono" font-size="10.5" fill="#e2e8f0">47k</text>
  <text x="1066" y="342" text-anchor="middle" class="sans" font-size="10.5" fill="#6ee7b7">{_xml_text("Lãi ròng")}</text>

  <!-- HKD 1 Ty Box -->
  <rect x="776" y="362" width="336" height="76" rx="12" fill="#0a2c28" stroke="#10b981" stroke-width="1.5"/>
  <text x="792" y="384" class="sans" font-size="13.5" font-weight="800" fill="#6ee7b7">{_xml_text("HKD ≤ 1 Tỷ/năm (NĐ 68 & 141/2026)")}</text>
  <text x="792" y="405" class="sans" font-size="10.8" fill="#f8fafc">{_xml_text("Miễn GTGT & TNCN · Sổ S1a-HKD · Hoàn 1,5% thuế sàn")}</text>
  <text x="792" y="424" class="sans" font-size="10.8" fill="#a7f3d0">{_xml_text("1–10 Tỷ: Sổ S2a-HKD · Giảm 30% TNCN (NQ 43/2026)")}</text>

  <!-- Bottom PIT + QR -->
  <rect x="776" y="450" width="336" height="98" rx="12" fill="#131f38" stroke="#2e466c" stroke-width="1"/>
  {qr}
  <text x="876" y="476" class="sans" font-size="11.5" font-weight="700" fill="#38bdf8">{_xml_text("Biểu thuế TNCN 5 bậc (Luật 109)")}</text>
  <text x="876" y="499" class="mono" font-size="15.5" font-weight="800" fill="#f8fafc">{_xml_text("Bản thân: 15,5 tr/th")}</text>
  <text x="876" y="518" class="sans" font-size="11.5" fill="#cbd5e1">{_xml_text("Phụ thuộc: 6,2 tr/th · 5%–35%")}</text>
  <text x="876" y="536" class="sans" font-size="10.8" font-weight="700" fill="#fde68a">{_xml_text("Hạn đối soát năm 2026: 31/01/2027")}</text>
"""
    return _svg_wrap(
        "card_shopee_hkd_2026",
        "Tính Lãi Shopee / TikTok 2026 & Thuế HKD Ngưỡng 1 Tỷ — Agent Income Studio",
        "Công cụ web miễn phí và ShopMargin & HKD Tax Pro 2026 (99.000 VNĐ, AIS SHOPMARGIN) cho chủ shop Việt Nam.",
        ("#080e1c", "#111c33"),
        ("#10b981", "#06b6d4", "#6366f1"),
        (210, 140, 390, "#10b981", 0.24),
        (1020, 490, 420, "#06b6d4", 0.22),
        "#0d1528",
        "#243656",
        body,
    )


def _render_svg_combo_2026() -> str:
    qr = _svg_qr_group(792, 412, 114, "#f59e0b", 20262)
    body = f"""
  <!-- Left Column -->
  <rect x="72" y="66" width="356" height="34" rx="17" fill="#38240e" stroke="#f59e0b" stroke-width="1.5"/>
  <circle cx="92" cy="83" r="4.5" fill="#fbbf24"/>
  <text x="106" y="88" class="sans" font-size="13.5" font-weight="700" fill="#fde68a" letter-spacing="0.4">{_xml_text("GÓI CHỦ LỰC 2026 · TIẾT KIỆM >50%")}</text>

  <text x="72" y="154" class="sans" font-size="44" font-weight="800" fill="#f8fafc">{_xml_text("Combo Tổng Kết 2026")}</text>
  <text x="72" y="204" class="sans" font-size="36" font-weight="800" fill="#fbbf24">{_xml_text("& Kế Hoạch Tết Đinh Mùi 2027")}</text>

  <text x="72" y="248" class="sans" font-size="17" font-weight="500" fill="#e2e8f0">{_xml_text("3 Ứng dụng Pro Offline + 2 File Excel S1a/S2a-HKD (TT 152)")}</text>
  <text x="72" y="274" class="sans" font-size="16" font-weight="500" fill="#c4b5fd">{_xml_text("Bảng nhập hàng Tết 06/02/2027 + Google Apps Script PDF → Drive → Gmail")}</text>

  <!-- Feature Chips -->
  <rect x="72" y="304" width="156" height="34" rx="17" fill="#362212" stroke="#f59e0b" stroke-width="1.5"/>
  <text x="150" y="326" text-anchor="middle" class="sans" font-size="13.5" font-weight="700" fill="#fde68a">{_xml_text("3 App Pro Offline")}</text>
  <rect x="240" y="304" width="176" height="34" rx="17" fill="#3a1428" stroke="#f43f5e" stroke-width="1.5"/>
  <text x="328" y="326" text-anchor="middle" class="sans" font-size="13.5" font-weight="700" fill="#fecdd3">{_xml_text("2 File Excel (.xlsx)")}</text>
  <rect x="428" y="304" width="158" height="34" rx="17" fill="#0e302c" stroke="#10b981" stroke-width="1.5"/>
  <text x="507" y="326" text-anchor="middle" class="sans" font-size="13.5" font-weight="700" fill="#a7f3d0">{_xml_text("Apps Script Auto")}</text>

  <!-- Callout Box -->
  <rect x="72" y="364" width="648" height="150" rx="16" fill="#1e1834" stroke="#544076" stroke-width="2"/>
  <rect x="84" y="378" width="6" height="122" rx="3" fill="#f59e0b"/>
  <text x="104" y="396" class="sans" font-size="17.5" font-weight="800" fill="#fde68a">{_xml_text("249.000 VNĐ (~$9.60 USD) · Mua 1 lần · Hoàn tiền 7 ngày")}</text>
  <text x="104" y="426" class="mono" font-size="15.5" font-weight="700" fill="#34d399">{_xml_text("Memo: AIS COMBO2026 · MB Bank · STK: 0343814123")}</text>
  <text x="104" y="456" class="sans" font-size="13" fill="#e2e8f0">{_xml_text("Giao bộ ZIP riêng tư qua Google Drive · Hỗ trợ Zalo 0343814123 · Cập nhật hết Q1/2027.")}</text>
  <text x="104" y="482" class="sans" font-size="12.5" fill="#cbd5e1">{_xml_text("Kiểm tra kỹ tên chủ tài khoản trực tiếp trên app ngân hàng của bạn khi quét VietQR.")}</text>

  <!-- Footer -->
  <rect x="72" y="540" width="28" height="28" rx="7" fill="#f59e0b"/>
  <rect x="78" y="555" width="4" height="8" rx="1" fill="#0f172a"/>
  <rect x="84" y="550" width="4" height="13" rx="1" fill="#0f172a"/>
  <rect x="90" y="546" width="4" height="17" rx="1" fill="#ffffff"/>
  <text x="110" y="551" class="sans" font-size="11.5" font-weight="700" fill="#94a3b8" letter-spacing="0.8">{_xml_text("AGENT INCOME STUDIO")}</text>
  <text x="110" y="568" class="mono" font-size="13.5" font-weight="600" fill="#e2e8f0">{_xml_text(SITE_DISPLAY_URL + "/#offer-combo-tong-ket-2026")}</text>

  <!-- Right Panel: Bundle Checklist + VietQR -->
  <rect x="756" y="66" width="376" height="498" rx="20" fill="#19142c" stroke="#4c3a6e" stroke-width="2"/>
  <circle cx="780" cy="90" r="5" fill="#f87171"/>
  <circle cx="798" cy="90" r="5" fill="#fbbf24"/>
  <circle cx="816" cy="90" r="5" fill="#34d399"/>
  <text x="836" y="95" class="sans" font-size="13.5" font-weight="700" fill="#f8fafc">{_xml_text("Trọn Bộ Combo 2026 (6 Hạng Mục)")}</text>
  <line x1="774" y1="108" x2="1114" y2="108" stroke="#40305e" stroke-width="1"/>

  <!-- 4 Checklist Cards -->
  <rect x="776" y="120" width="336" height="58" rx="12" fill="#221c3a" stroke="#463868" stroke-width="1"/>
  <circle cx="802" cy="149" r="14" fill="#10b981"/>
  <path d="M796 149 L800 153 L809 144" fill="none" stroke="#0f172a" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>
  <text x="826" y="144" class="sans" font-size="13.8" font-weight="700" fill="#f8fafc">{_xml_text("BillCraft Pro v2.0")}</text>
  <text x="826" y="164" class="sans" font-size="10.3" fill="#c4b5fd">{_xml_text("Hóa đơn A4 PDF · Offline EMVCo VietQR · Logo")}</text>

  <rect x="776" y="186" width="336" height="58" rx="12" fill="#221c3a" stroke="#463868" stroke-width="1"/>
  <circle cx="802" cy="215" r="14" fill="#38bdf8"/>
  <path d="M796 215 L800 219 L809 210" fill="none" stroke="#0f172a" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>
  <text x="826" y="210" class="sans" font-size="13.8" font-weight="700" fill="#f8fafc">{_xml_text("Freelance Scope Shield Pro")}</text>
  <text x="826" y="230" class="sans" font-size="10.3" fill="#c4b5fd">{_xml_text("Hợp đồng SOW song ngữ · 2 file .md + Phụ lục CR")}</text>

  <rect x="776" y="252" width="336" height="58" rx="12" fill="#221c3a" stroke="#463868" stroke-width="1"/>
  <circle cx="802" cy="281" r="14" fill="#f59e0b"/>
  <path d="M796 281 L800 285 L809 276" fill="none" stroke="#0f172a" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>
  <text x="826" y="276" class="sans" font-size="13.8" font-weight="700" fill="#f8fafc">{_xml_text("ShopMargin & HKD Tax Pro 2026")}</text>
  <text x="826" y="296" class="sans" font-size="10.3" fill="#c4b5fd">{_xml_text("8 mẫu phí sàn · Multi-SKU CSV · HKD 1 tỷ & 5 bậc")}</text>

  <rect x="776" y="318" width="336" height="58" rx="12" fill="#221c3a" stroke="#463868" stroke-width="1"/>
  <circle cx="802" cy="347" r="14" fill="#f43f5e"/>
  <path d="M796 347 L800 351 L809 342" fill="none" stroke="#ffffff" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>
  <text x="826" y="342" class="sans" font-size="13.8" font-weight="700" fill="#f8fafc">{_xml_text("2 File .xlsx + Apps Script Auto")}</text>
  <text x="826" y="362" class="sans" font-size="10.3" fill="#c4b5fd">{_xml_text("Sổ S1a/S2a-HKD + Kế hoạch Tết 2027 + PDF-Gmail")}</text>

  <!-- Bottom VietQR Checkout Card -->
  <rect x="776" y="392" width="336" height="156" rx="14" fill="#241a36" stroke="#f59e0b" stroke-width="2"/>
  {qr}
  <text x="920" y="424" class="sans" font-size="12" font-weight="700" fill="#fde68a">{_xml_text("COMBO TỔNG KẾT 2026")}</text>
  <text x="920" y="452" class="mono" font-size="22" font-weight="800" fill="#f8fafc">{_xml_text("249.000 VNĐ")}</text>
  <text x="920" y="478" class="mono" font-size="15" font-weight="800" fill="#34d399">{_xml_text("AIS COMBO2026")}</text>
  <text x="920" y="502" class="sans" font-size="11.5" fill="#cbd5e1">{_xml_text("MB Bank · STK: 0343814123")}</text>
  <text x="920" y="522" class="sans" font-size="10.4" font-weight="700" fill="#fbbf24">{_xml_text("Mua lẻ 3 app đã 297.000 VNĐ")}</text>
"""
    return _svg_wrap(
        "card_combo_2026",
        "Combo Tổng Kết 2026 & Kế Hoạch Tết Đinh Mùi 2027 — 249.000 VNĐ",
        "Gói Combo chủ lực gồm 3 Pro App offline, 2 file Excel S1a/S2a-HKD & Tết 2027, và Google Apps Script (AIS COMBO2026).",
        ("#110e1b", "#1d1633"),
        ("#f59e0b", "#f43f5e", "#10b981"),
        (230, 150, 400, "#f59e0b", 0.24),
        (1010, 480, 420, "#e11d48", 0.22),
        "#161226",
        "#443462",
        body,
    )


def _render_svg_setup_24h() -> str:
    body = f"""
  <!-- Left Column -->
  <rect x="72" y="66" width="382" height="34" rx="17" fill="#1a2052" stroke="#6366f1" stroke-width="1.5"/>
  <circle cx="92" cy="83" r="4.5" fill="#38bdf8"/>
  <text x="106" y="88" class="sans" font-size="13" font-weight="700" fill="#c7d2fe" letter-spacing="0.4">{_xml_text("DỊCH VỤ THIẾT LẬP 24H · CỌC TRƯỚC 50%")}</text>

  <text x="72" y="154" class="sans" font-size="44" font-weight="800" fill="#f8fafc">{_xml_text("Setup May Đo 24h")}</text>
  <text x="72" y="202" class="sans" font-size="32.5" font-weight="800" fill="#38bdf8">{_xml_text("Thương Hiệu Riêng & Tự Động Hóa")}</text>

  <text x="72" y="248" class="sans" font-size="17" font-weight="500" fill="#e2e8f0">{_xml_text("Cài Logo · VietQR riêng · Nhập sẵn 30–100 SKU · Google Sheet S1a/S2a")}</text>
  <text x="72" y="274" class="sans" font-size="16" font-weight="500" fill="#a5b4fc">{_xml_text("Gói Pro: Landing Page VietQR riêng + Apps Script PDF → Drive → Gmail")}</text>

  <!-- Feature Chips -->
  <rect x="72" y="304" width="196" height="34" rx="17" fill="#1c2254" stroke="#6366f1" stroke-width="1.5"/>
  <text x="170" y="326" text-anchor="middle" class="sans" font-size="13.5" font-weight="700" fill="#c7d2fe">{_xml_text("Gồm sẵn Combo 249k")}</text>
  <rect x="280" y="304" width="144" height="34" rx="17" fill="#0e2e42" stroke="#0ea5e9" stroke-width="1.5"/>
  <text x="352" y="326" text-anchor="middle" class="sans" font-size="13.5" font-weight="700" fill="#bae6fd">{_xml_text("Cọc trước 50%")}</text>
  <rect x="436" y="304" width="170" height="34" rx="17" fill="#0c302c" stroke="#10b981" stroke-width="1.5"/>
  <text x="521" y="326" text-anchor="middle" class="sans" font-size="13.5" font-weight="700" fill="#a7f3d0">{_xml_text("Bàn giao trong 24h")}</text>

  <!-- Callout Box -->
  <rect x="72" y="364" width="648" height="150" rx="16" fill="#151e42" stroke="#3e528e" stroke-width="2"/>
  <rect x="84" y="378" width="6" height="122" rx="3" fill="#38bdf8"/>
  <text x="104" y="396" class="sans" font-size="16.2" font-weight="800" fill="#f8fafc">{_xml_text("Standard: 590.000 VNĐ (cọc 295.000 VNĐ) · AIS SETUP590")}</text>
  <text x="104" y="426" class="sans" font-size="16.2" font-weight="800" fill="#38bdf8">{_xml_text("Full Auto Pro: 890.000 VNĐ (cọc 445.000 VNĐ) · AIS SETUP890")}</text>
  <text x="104" y="456" class="mono" font-size="12.8" font-weight="700" fill="#a7f3d0">{_xml_text("MB Bank · STK: 0343814123 · Zalo: 0343814123 · Email: baviet0502@gmail.com")}</text>
  <text x="104" y="482" class="sans" font-size="11.5" fill="#cbd5e1">{_xml_text("Nghiệm thu bản demo rồi mới thanh toán 50% còn lại · Kiểm tra tên chủ TK trên app ngân hàng.")}</text>

  <!-- Footer -->
  <rect x="72" y="540" width="28" height="28" rx="7" fill="#6366f1"/>
  <rect x="78" y="555" width="4" height="8" rx="1" fill="#ffffff"/>
  <rect x="84" y="550" width="4" height="13" rx="1" fill="#ffffff"/>
  <rect x="90" y="546" width="4" height="17" rx="1" fill="#34d399"/>
  <text x="110" y="551" class="sans" font-size="11.5" font-weight="700" fill="#94a3b8" letter-spacing="0.8">{_xml_text("AGENT INCOME STUDIO")}</text>
  <text x="110" y="568" class="mono" font-size="13.5" font-weight="600" fill="#e2e8f0">{_xml_text(SITE_DISPLAY_URL + "/#offer-setup-may-do-24h")}</text>

  <!-- Right Panel -->
  <rect x="756" y="66" width="376" height="498" rx="20" fill="#131b3a" stroke="#384a80" stroke-width="2"/>
  <circle cx="780" cy="90" r="5" fill="#f87171"/>
  <circle cx="798" cy="90" r="5" fill="#fbbf24"/>
  <circle cx="816" cy="90" r="5" fill="#34d399"/>
  <text x="836" y="95" class="sans" font-size="14.5" font-weight="700" fill="#f8fafc">{_xml_text("2 Gói Thiết Lập May Đo 24h")}</text>
  <line x1="774" y1="108" x2="1114" y2="108" stroke="#304070" stroke-width="1"/>

  <!-- Tier 1 -->
  <rect x="776" y="120" width="336" height="144" rx="14" fill="#1a244e" stroke="#6366f1" stroke-width="2"/>
  <rect x="790" y="132" width="116" height="24" rx="12" fill="#2c3472" stroke="#818cf8" stroke-width="1"/>
  <text x="848" y="148" text-anchor="middle" class="sans" font-size="11" font-weight="800" fill="#e0e7ff">{_xml_text("STANDARD 24H")}</text>
  <text x="1098" y="151" text-anchor="end" class="mono" font-size="19" font-weight="800" fill="#f8fafc">{_xml_text("590.000 VNĐ")}</text>
  <text x="792" y="176" class="mono" font-size="12.5" font-weight="700" fill="#38bdf8">{_xml_text("Memo: AIS SETUP590 · Cọc 295.000 VNĐ")}</text>
  <text x="792" y="198" class="sans" font-size="10.5" fill="#e2e8f0">{_xml_text("✓ Bao gồm trọn bộ Combo 2026 (249k)")}</text>
  <text x="792" y="219" class="sans" font-size="10.5" fill="#cbd5e1">{_xml_text("✓ Gắn logo, thông tin shop, VietQR & tối đa 30 SKU")}</text>
  <text x="792" y="240" class="sans" font-size="10.5" fill="#cbd5e1">{_xml_text("✓ Cấu hình sẵn Google Sheet S1a/S2a-HKD trên Drive")}</text>

  <!-- Tier 2 -->
  <rect x="776" y="278" width="336" height="158" rx="14" fill="#102840" stroke="#10b981" stroke-width="2"/>
  <rect x="790" y="290" width="128" height="24" rx="12" fill="#0c423e" stroke="#34d399" stroke-width="1"/>
  <text x="854" y="306" text-anchor="middle" class="sans" font-size="11" font-weight="800" fill="#a7f3d0">{_xml_text("FULL AUTO PRO")}</text>
  <text x="1098" y="309" text-anchor="end" class="mono" font-size="19" font-weight="800" fill="#34d399">{_xml_text("890.000 VNĐ")}</text>
  <text x="792" y="334" class="mono" font-size="12.5" font-weight="700" fill="#fde68a">{_xml_text("Memo: AIS SETUP890 · Cọc 445.000 VNĐ")}</text>
  <text x="792" y="356" class="sans" font-size="10.5" fill="#e2e8f0">{_xml_text("✓ Toàn bộ gói Standard 590k + tối đa 100 SKU")}</text>
  <text x="792" y="377" class="sans" font-size="10.5" fill="#cbd5e1">{_xml_text("✓ Landing Page bán hàng VietQR trên GitHub Pages")}</text>
  <text x="792" y="398" class="sans" font-size="10.5" fill="#cbd5e1">{_xml_text("✓ Cài luồng Apps Script PDF → Drive → Gmail")}</text>
  <text x="792" y="419" class="sans" font-size="10.5" font-weight="600" fill="#a7f3d0">{_xml_text("✓ Hỗ trợ kỹ thuật trực tiếp 14 ngày qua Zalo/Email")}</text>

  <!-- 3-Step Workflow -->
  <rect x="776" y="450" width="336" height="98" rx="14" fill="#182146" stroke="#384a80" stroke-width="1"/>
  <text x="792" y="471" class="sans" font-size="12" font-weight="700" fill="#a5b4fc">{_xml_text("QUY TRÌNH BÀN GIAO TRONG 24 GIỜ")}</text>

  <rect x="786" y="484" width="96" height="50" rx="10" fill="#111834" stroke="#6366f1" stroke-width="1.5"/>
  <circle cx="834" cy="498" r="8.5" fill="#6366f1"/>
  <text x="834" y="502" text-anchor="middle" class="sans" font-size="10.5" font-weight="800" fill="#ffffff">1</text>
  <text x="834" y="524" text-anchor="middle" class="sans" font-size="11" font-weight="700" fill="#f8fafc">{_xml_text("Gửi yêu cầu")}</text>

  <path d="M884 509 L893 509 M889 505 L894 509 L889 513" fill="none" stroke="#94a3b8" stroke-width="1.8" stroke-linecap="round"/>

  <rect x="896" y="484" width="96" height="50" rx="10" fill="#111834" stroke="#0ea5e9" stroke-width="1.5"/>
  <circle cx="944" cy="498" r="8.5" fill="#0ea5e9"/>
  <text x="944" y="502" text-anchor="middle" class="sans" font-size="10.5" font-weight="800" fill="#0f172a">2</text>
  <text x="944" y="524" text-anchor="middle" class="sans" font-size="11" font-weight="700" fill="#f8fafc">{_xml_text("Thiết lập")}</text>

  <path d="M994 509 L1003 509 M999 505 L1004 509 L999 513" fill="none" stroke="#94a3b8" stroke-width="1.8" stroke-linecap="round"/>

  <rect x="1006" y="484" width="96" height="50" rx="10" fill="#111834" stroke="#10b981" stroke-width="1.5"/>
  <circle cx="1054" cy="498" r="8.5" fill="#10b981"/>
  <text x="1054" y="502" text-anchor="middle" class="sans" font-size="10.5" font-weight="800" fill="#0f172a">3</text>
  <text x="1054" y="524" text-anchor="middle" class="sans" font-size="11" font-weight="700" fill="#f8fafc">{_xml_text("Chạy thật")}</text>
"""
    return _svg_wrap(
        "card_setup_24h",
        "Dịch Vụ Setup May Đo 24h — 590.000 VNĐ & 890.000 VNĐ",
        "Dịch vụ thiết lập thương hiệu riêng, VietQR, bảng SKU, sổ S1a/S2a-HKD và Apps Script tự động trong 24h (AIS SETUP590 / AIS SETUP890).",
        ("#0b1026", "#171d42"),
        ("#6366f1", "#0ea5e9", "#10b981"),
        (220, 150, 400, "#6366f1", 0.26),
        (1010, 490, 420, "#0ea5e9", 0.24),
        "#0f1632",
        "#324274",
        body,
    )


def _render_svg_billcraft_scope() -> str:
    qr = _svg_qr_group(1004, 182, 92, "#4338ca", 20264)
    body = f"""
  <!-- Left Column -->
  <rect x="72" y="66" width="432" height="34" rx="17" fill="#0e3034" stroke="#14b8a6" stroke-width="1.5"/>
  <circle cx="92" cy="83" r="4.5" fill="#2dd4bf"/>
  <text x="106" y="88" class="sans" font-size="13" font-weight="700" fill="#99f6e4" letter-spacing="0.4">{_xml_text("BỘ CÔNG CỤ FREELANCER · 100% OFFLINE HTML")}</text>

  <text x="72" y="154" class="sans" font-size="44" font-weight="800" fill="#f8fafc">{_xml_text("BillCraft Pro v2.0 +")}</text>
  <text x="72" y="204" class="sans" font-size="38" font-weight="800" fill="#2dd4bf">{_xml_text("Freelance Scope Shield Pro")}</text>

  <text x="72" y="248" class="sans" font-size="17" font-weight="500" fill="#e2e8f0">{_xml_text("Hóa đơn A4 PDF · Offline EMVCo VietQR · Tải Logo & Danh bạ khách")}</text>
  <text x="72" y="274" class="sans" font-size="16" font-weight="500" fill="#94a3b8">{_xml_text("Hợp đồng SOW song ngữ VI/EN · Chia mốc 40/30/30 · Kill Fee · 2 mẫu .md")}</text>

  <!-- Feature Chips -->
  <rect x="72" y="304" width="168" height="34" rx="17" fill="#1c1e4a" stroke="#6366f1" stroke-width="1.5"/>
  <text x="156" y="326" text-anchor="middle" class="sans" font-size="13.5" font-weight="700" fill="#c7d2fe">{_xml_text("A4 PDF + VietQR")}</text>
  <rect x="252" y="304" width="174" height="34" rx="17" fill="#0e3034" stroke="#14b8a6" stroke-width="1.5"/>
  <text x="339" y="326" text-anchor="middle" class="sans" font-size="13.5" font-weight="700" fill="#99f6e4">{_xml_text("Hợp đồng VI / EN")}</text>
  <rect x="438" y="304" width="154" height="34" rx="17" fill="#0e3028" stroke="#10b981" stroke-width="1.5"/>
  <text x="515" y="326" text-anchor="middle" class="sans" font-size="13.5" font-weight="700" fill="#a7f3d0">{_xml_text("Bản Lite Free")}</text>

  <!-- Callout Box -->
  <rect x="72" y="364" width="648" height="150" rx="16" fill="#122434" stroke="#2e5672" stroke-width="2"/>
  <rect x="84" y="378" width="6" height="122" rx="3" fill="#14b8a6"/>
  <text x="104" y="396" class="sans" font-size="16.3" font-weight="800" fill="#f8fafc">{_xml_text("99.000 VNĐ / App (~$3.80) · Hoặc trọn bộ Combo 249.000 VNĐ")}</text>
  <text x="104" y="426" class="mono" font-size="15" font-weight="700" fill="#2dd4bf">{_xml_text("Memos: AIS BILLCRAFT · AIS SCOPESHIELD")}</text>
  <text x="104" y="456" class="mono" font-size="14" font-weight="600" fill="#e2e8f0">{_xml_text("MB Bank · STK: 0343814123 · Hoàn tiền 7 ngày · Không phí hàng tháng")}</text>
  <text x="104" y="482" class="sans" font-size="12" fill="#cbd5e1">{_xml_text("Kiểm tra tên chủ tài khoản trực tiếp trên app ngân hàng khi quét VietQR. Không cần đăng nhập.")}</text>

  <!-- Footer -->
  <rect x="72" y="540" width="28" height="28" rx="7" fill="#14b8a6"/>
  <rect x="78" y="555" width="4" height="8" rx="1" fill="#0f172a"/>
  <rect x="84" y="550" width="4" height="13" rx="1" fill="#0f172a"/>
  <rect x="90" y="546" width="4" height="17" rx="1" fill="#ffffff"/>
  <text x="110" y="551" class="sans" font-size="11.5" font-weight="700" fill="#94a3b8" letter-spacing="0.8">{_xml_text("AGENT INCOME STUDIO")}</text>
  <text x="110" y="568" class="mono" font-size="13.5" font-weight="600" fill="#e2e8f0">{_xml_text(SITE_DISPLAY_URL + "/tools/billcraft-lite.html")}</text>

  <!-- Right Panel: A4 Invoice + Scope Shield Milestones -->
  <rect x="756" y="66" width="376" height="498" rx="20" fill="#10202e" stroke="#2c506c" stroke-width="2"/>
  <circle cx="780" cy="90" r="5" fill="#f87171"/>
  <circle cx="798" cy="90" r="5" fill="#fbbf24"/>
  <circle cx="816" cy="90" r="5" fill="#34d399"/>
  <text x="836" y="95" class="sans" font-size="14" font-weight="700" fill="#f8fafc">{_xml_text("Hóa Đơn A4 + SOW Scope Shield")}</text>
  <line x1="774" y1="108" x2="1114" y2="108" stroke="#264660" stroke-width="1"/>

  <!-- Light A4 Invoice Card -->
  <rect x="776" y="120" width="336" height="220" rx="14" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1.5"/>
  <rect x="784" y="128" width="320" height="38" rx="9" fill="#4338ca"/>
  <text x="798" y="152" class="mono" font-size="13" font-weight="700" fill="#ffffff">{_xml_text("INVOICE #INV-2026-001")}</text>
  <text x="1090" y="152" text-anchor="end" class="sans" font-size="11.5" font-weight="700" fill="#c7d2fe">{_xml_text("A4 PDF")}</text>

  <text x="794" y="188" class="sans" font-size="12.5" font-weight="700" fill="#0f172a">{_xml_text("Thiết kế Landing Page SME")}</text>
  <text x="794" y="207" class="mono" font-size="11.5" fill="#475569">{_xml_text("Tạm tính: 3.150.000 VNĐ")}</text>
  <text x="794" y="224" class="mono" font-size="11.5" fill="#475569">{_xml_text("VAT (8%):   252.000 VNĐ")}</text>
  <line x1="794" y1="234" x2="990" y2="234" stroke="#cbd5e1" stroke-width="1"/>
  <rect x="794" y="242" width="196" height="38" rx="8" fill="#ecfdf5" stroke="#10b981" stroke-width="1.5"/>
  <text x="892" y="267" text-anchor="middle" class="mono" font-size="16" font-weight="800" fill="#047857">{_xml_text("3.402.000 VNĐ")}</text>
  <text x="794" y="298" class="sans" font-size="11.5" font-weight="700" fill="#4338ca">{_xml_text("Offline EMVCo VietQR · 20 NH")}</text>
  <text x="794" y="316" class="sans" font-size="11" fill="#64748b">{_xml_text("5 tiền tệ · Logo · Chữ ký · CSV")}</text>

  {qr}
  <text x="1050" y="290" text-anchor="middle" class="mono" font-size="10.5" font-weight="700" fill="#475569">{_xml_text("NAPAS 247")}</text>

  <!-- Scope Shield Milestone Card -->
  <rect x="776" y="354" width="336" height="194" rx="14" fill="#14283a" stroke="#14b8a6" stroke-width="2"/>
  <text x="792" y="378" class="sans" font-size="12" font-weight="800" fill="#99f6e4">{_xml_text("Scope Shield · Chia mốc thanh toán (100%)")}</text>

  <rect x="790" y="392" width="122" height="30" rx="6" fill="#4f46e5"/>
  <text x="851" y="411" text-anchor="middle" class="sans" font-size="11.5" font-weight="700" fill="#ffffff">{_xml_text("40% Cọc")}</text>
  <rect x="916" y="392" width="89" height="30" rx="6" fill="#0d9488"/>
  <text x="960.5" y="411" text-anchor="middle" class="sans" font-size="11.5" font-weight="700" fill="#ffffff">{_xml_text("30% Beta")}</text>
  <rect x="1009" y="392" width="89" height="30" rx="6" fill="#10b981"/>
  <text x="1053.5" y="411" text-anchor="middle" class="sans" font-size="11.5" font-weight="700" fill="#0f172a">{_xml_text("30% Final")}</text>

  <rect x="788" y="436" width="150" height="44" rx="8" fill="#1a3046" stroke="#38bdf8" stroke-width="1"/>
  <text x="863" y="454" text-anchor="middle" class="sans" font-size="10.5" font-weight="700" fill="#bae6fd">{_xml_text("Phụ lục CR & Kill Fee")}</text>
  <text x="863" y="471" text-anchor="middle" class="sans" font-size="10" fill="#94a3b8">{_xml_text("Chống sửa vô hạn")}</text>

  <rect x="948" y="436" width="150" height="44" rx="8" fill="#1a3046" stroke="#34d399" stroke-width="1"/>
  <text x="1023" y="454" text-anchor="middle" class="sans" font-size="10.5" font-weight="700" fill="#a7f3d0">{_xml_text("IP sau khi trả 100%")}</text>
  <text x="1023" y="471" text-anchor="middle" class="sans" font-size="10" fill="#94a3b8">{_xml_text("Song ngữ VI / EN")}</text>

  <text x="792" y="505" class="sans" font-size="10.8" fill="#e2e8f0">{_xml_text("Xuất A4 PDF · 2 mẫu hợp đồng .md + Phụ lục A · JSON")}</text>
  <text x="792" y="527" class="sans" font-size="10.6" font-weight="700" fill="#2dd4bf">{_xml_text("Dùng thử bản Lite miễn phí ngay trên trình duyệt")}</text>
"""
    return _svg_wrap(
        "card_billcraft_scope",
        "BillCraft Pro v2.0 + Freelance Scope Shield Pro — 99.000 VNĐ/App",
        "Bộ đôi công cụ offline cho freelancer: hóa đơn A4 PDF tích hợp VietQR offline và hợp đồng SOW chống scope creep (AIS BILLCRAFT / AIS SCOPESHIELD).",
        ("#09151d", "#102436"),
        ("#4f46e5", "#14b8a6", "#34d399"),
        (220, 150, 400, "#14b8a6", 0.24),
        (1010, 490, 420, "#4f46e5", 0.24),
        "#0d1b27",
        "#264860",
        body,
    )


_PNG_RENDERERS = {
    "card_shopee_hkd_2026": _render_png_shopee_hkd,
    "card_combo_2026": _render_png_combo_2026,
    "card_setup_24h": _render_png_setup_24h,
    "card_billcraft_scope": _render_png_billcraft_scope,
}

_SVG_RENDERERS = {
    "card_shopee_hkd_2026": _render_svg_shopee_hkd,
    "card_combo_2026": _render_svg_combo_2026,
    "card_setup_24h": _render_svg_setup_24h,
    "card_billcraft_scope": _render_svg_billcraft_scope,
}


# =============================================================================
# Section 5: Public Python API & CLI Entry Point
# =============================================================================


def render_card_png(slug: str) -> bytes:
    """Render a single 1200x630 PNG promo card deterministically."""
    if slug not in _PNG_RENDERERS:
        raise ValueError(f"Unknown promo card slug: {slug!r}. Expected one of {CARD_SLUGS}.")
    return _PNG_RENDERERS[slug]()


def render_card_svg(slug: str) -> str:
    """Render a single 1200x630 SVG promo card deterministically."""
    if slug not in _SVG_RENDERERS:
        raise ValueError(f"Unknown promo card slug: {slug!r}. Expected one of {CARD_SLUGS}.")
    return _SVG_RENDERERS[slug]()


def generate_all_cards(output_dir: Path | str | None = None) -> list[dict[str, Any]]:
    """Generate all 4 promo card pairs (PNG + SVG) into output_dir and return metadata."""
    target_dir = Path(output_dir) if output_dir is not None else DEFAULT_OUTPUT_DIR
    target_dir.mkdir(parents=True, exist_ok=True)

    results: list[dict[str, Any]] = []
    for slug in CARD_SLUGS:
        spec = _CARD_SPECS_BY_SLUG[slug]
        png_bytes = render_card_png(slug)
        svg_text = render_card_svg(slug)
        svg_bytes = svg_text.encode("utf-8")

        png_path = target_dir / f"{slug}.png"
        svg_path = target_dir / f"{slug}.svg"
        png_path.write_bytes(png_bytes)
        svg_path.write_bytes(svg_bytes)

        results.append(
            {
                "slug": spec.slug,
                "offer_slug": spec.offer_slug,
                "width": CARD_WIDTH,
                "height": CARD_HEIGHT,
                "png_path": str(png_path.resolve()),
                "png_size_bytes": len(png_bytes),
                "png_sha256": hashlib.sha256(png_bytes).hexdigest(),
                "svg_path": str(svg_path.resolve()),
                "svg_size_bytes": len(svg_bytes),
                "svg_sha256": hashlib.sha256(svg_bytes).hexdigest(),
                "price_label": spec.price_label,
                "memos": list(spec.memos),
            }
        )
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate 4 deterministic 1200x630 PNG & SVG promo cards (pure Python stdlib)."
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Directory to write generated PNG and SVG promo cards (default: marketing/assets).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="Print structured JSON metadata only to stdout.",
    )
    args = parser.parse_args(argv)

    records = generate_all_cards(args.output_dir)
    if args.as_json:
        print(json.dumps(records, ensure_ascii=False, indent=2))
    else:
        print(f"Generated {len(records)} promo card pairs in {Path(args.output_dir).resolve()}:")
        for rec in records:
            print(
                f"  - {rec['slug']}: PNG {rec['png_size_bytes']:,} B "
                f"({rec['width']}x{rec['height']}) | SVG {rec['svg_size_bytes']:,} B"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
