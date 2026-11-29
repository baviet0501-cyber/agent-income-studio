"""Comprehensive unit tests for Milestone 6 (F24 SEO Guides & F25 Sales/Marketing Engine)."""

from __future__ import annotations

import ast
import html
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import unittest
import xml.etree.ElementTree as ET
import zlib
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MARKETING_DIR = ROOT / "marketing"
SEO_GUIDES_DIR = MARKETING_DIR / "seo_guides"
ASSETS_DIR = MARKETING_DIR / "assets"
DOCS_DIR = ROOT / "docs"
GENERATOR_PATH = MARKETING_DIR / "generate_promo_cards.py"

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from marketing import generate_promo_cards as card_gen  # noqa: E402

SITE_BASE = "https://baviet0501-cyber.github.io/agent-income-studio"

EXPECTED_GUIDES: tuple[str, ...] = (
    "huong-dan-thue-ho-kinh-doanh-2026-s1a-s2a.html",
    "huong-dan-tinh-phi-san-shopee-tiktok-2026.html",
    "huong-dan-bao-gia-hop-dong-freelance-vietqr.html",
)

CANONICAL_PRICES = ("99.000", "249.000", "590.000", "890.000")
CANONICAL_MEMOS = (
    "AIS BILLCRAFT",
    "AIS SCOPESHIELD",
    "AIS SHOPMARGIN",
    "AIS COMBO2026",
    "AIS SETUP590",
    "AIS SETUP890",
)

ALLOWED_SITE_PATHS = {
    "",
    "/",
    "/index.html",
    "/og-preview.png",
    "/favicon.svg",
    "/tools/shopee-hkd-2026.html",
    "/tools/billcraft-lite.html",
    "/tools/scope-estimator.html",
    "/guides/huong-dan-thue-ho-kinh-doanh-2026-s1a-s2a.html",
    "/guides/huong-dan-tinh-phi-san-shopee-tiktok-2026.html",
    "/guides/huong-dan-bao-gia-hop-dong-freelance-vietqr.html",
}

HTML_VOID_ELEMENTS = frozenset(
    {
        "area",
        "base",
        "br",
        "col",
        "embed",
        "hr",
        "img",
        "input",
        "link",
        "meta",
        "param",
        "source",
        "track",
        "wbr",
    }
)


class _HtmlInspector(HTMLParser):
    """Stdlib HTML parser capturing ids, duplicate ids, tag balance, styles, links, metas, scripts, and visible text."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.ids: set[str] = set()
        self.duplicate_ids: list[str] = []
        self.hrefs: list[str] = []
        self.links: list[dict[str, str]] = []
        self.metas: list[dict[str, str]] = []
        self.script_srcs: list[str] = []
        self.jsonld_blocks: list[str] = []
        self.inline_scripts: list[str] = []
        self.style_blocks: list[str] = []
        self.titles: list[str] = []
        self.h1s: list[str] = []
        self.visible_text_parts: list[str] = []
        self.tag_errors: list[str] = []
        self._tag_stack: list[str] = []
        self._in_script = False
        self._in_style = False
        self._in_jsonld = False
        self._in_inline_script = False
        self._in_title = False
        self._in_h1 = False
        self._buf: list[str] = []
        self._script_buf: list[str] = []
        self._style_buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        elem_id = attr_map.get("id", "")
        if elem_id:
            if elem_id in self.ids:
                self.duplicate_ids.append(elem_id)
            self.ids.add(elem_id)
        t = tag.lower()
        if t not in HTML_VOID_ELEMENTS:
            self._tag_stack.append(t)
        if t == "a" and "href" in attr_map:
            self.hrefs.append(attr_map["href"])
        elif t == "link":
            self.links.append(attr_map)
        elif t == "meta":
            self.metas.append(attr_map)
        elif t == "script":
            self._in_script = True
            if attr_map.get("src"):
                self.script_srcs.append(attr_map["src"])
            if attr_map.get("type", "").lower() == "application/ld+json":
                self._in_jsonld = True
                self._buf = []
            elif not attr_map.get("src"):
                self._in_inline_script = True
                self._script_buf = []
        elif t == "style":
            self._in_style = True
            self._style_buf = []
        elif t == "title":
            self._in_title = True
            self._buf = []
        elif t == "h1":
            self._in_h1 = True
            self._buf = []

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        elem_id = attr_map.get("id", "")
        if elem_id:
            if elem_id in self.ids:
                self.duplicate_ids.append(elem_id)
            self.ids.add(elem_id)
        t = tag.lower()
        if t == "link":
            self.links.append(attr_map)
        elif t == "meta":
            self.metas.append(attr_map)

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t not in HTML_VOID_ELEMENTS:
            if not self._tag_stack:
                self.tag_errors.append(f"Unexpected closing </{t}> with empty stack")
            elif self._tag_stack[-1] == t:
                self._tag_stack.pop()
            else:
                self.tag_errors.append(f"Mismatched closing </{t}> (expected </{self._tag_stack[-1]}>)")
                if t in self._tag_stack:
                    while self._tag_stack and self._tag_stack[-1] != t:
                        self._tag_stack.pop()
                    if self._tag_stack:
                        self._tag_stack.pop()
        if t == "script":
            if self._in_jsonld:
                self.jsonld_blocks.append("".join(self._buf).strip())
                self._in_jsonld = False
                self._buf = []
            if self._in_inline_script:
                self.inline_scripts.append("".join(self._script_buf).strip())
                self._in_inline_script = False
                self._script_buf = []
            self._in_script = False
        elif t == "style":
            self.style_blocks.append("".join(self._style_buf))
            self._style_buf = []
            self._in_style = False
        elif t == "title":
            self.titles.append("".join(self._buf).strip())
            self._in_title = False
            self._buf = []
        elif t == "h1":
            self.h1s.append("".join(self._buf).strip())
            self._in_h1 = False
            self._buf = []

    def handle_data(self, data: str) -> None:
        if self._in_jsonld or self._in_title or self._in_h1:
            self._buf.append(data)
        if self._in_inline_script:
            self._script_buf.append(data)
        if self._in_style:
            self._style_buf.append(data)
        if not self._in_script and not self._in_style:
            self.visible_text_parts.append(data)

    @property
    def unclosed_tags(self) -> list[str]:
        return list(self._tag_stack)

    @property
    def visible_text(self) -> str:
        return re.sub(r"\s+", " ", " ".join(self.visible_text_parts)).strip()


def _estimate_svg_text_width(text: str, fs: float, cls: str, fw: int, ls: float) -> float:
    """Conservative pure-Python SVG glyph width estimate calibrated against Linux Chromium DejaVu metrics."""
    if not text:
        return 0.0
    if "mono" in cls:
        w = len(text) * fs * 0.615
    else:
        scale = 1.15 if fw >= 800 else (1.11 if fw >= 700 else 1.05)
        units = 0.0
        for ch in text:
            if ch in "ilI1|!.,;:'`· ":
                units += 0.30
            elif ch in "MWĐÔƠƯÂÊĂ":
                units += 0.78
            elif ch.isupper():
                units += 0.68
            elif ch in "mw@%&":
                units += 0.76
            elif ch in "fjrt()-/":
                units += 0.38
            else:
                units += 0.55
        w = units * fs * scale
    if ls and len(text) > 1:
        w += ls * (len(text) - 1)
    return w


def _extract_ids(html_path: Path) -> set[str]:
    parser = _HtmlInspector()
    parser.feed(html_path.read_text(encoding="utf-8"))
    return parser.ids


def _parse_png_chunks(png_bytes: bytes) -> list[tuple[bytes, bytes]]:
    if not png_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        raise AssertionError("Invalid PNG signature")
    chunks: list[tuple[bytes, bytes]] = []
    pos = 8
    while pos < len(png_bytes):
        length = struct.unpack(">I", png_bytes[pos : pos + 4])[0]
        ctype = png_bytes[pos + 4 : pos + 8]
        cdata = png_bytes[pos + 8 : pos + 8 + length]
        stored_crc = struct.unpack(">I", png_bytes[pos + 8 + length : pos + 12 + length])[0]
        calc_crc = zlib.crc32(ctype + cdata) & 0xFFFFFFFF
        if stored_crc != calc_crc:
            raise AssertionError(f"CRC mismatch on chunk {ctype!r}: {stored_crc:#x} != {calc_crc:#x}")
        chunks.append((ctype, cdata))
        pos += 12 + length
    return chunks


class TestSeoGuides(unittest.TestCase):
    """F24: Validate all 3 SEO guide HTML pages, metadata, dual JSON-LD, live anchors, and math."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.docs_index_ids = _extract_ids(DOCS_DIR / "index.html")
        cls.tool_ids = {
            p.name: _extract_ids(p)
            for p in (DOCS_DIR / "tools").glob("*.html")
        }

    def _parse_guide(self, filename: str) -> tuple[str, _HtmlInspector]:
        path = SEO_GUIDES_DIR / filename
        self.assertTrue(path.is_file(), f"Missing SEO guide: {path}")
        raw = path.read_text(encoding="utf-8")
        self.assertGreater(len(raw.encode("utf-8")), 12_000, f"{filename} looks too small / stubbed")
        parser = _HtmlInspector()
        parser.feed(raw)
        return raw, parser

    def test_structure_toc_css_contrast_and_zero_external_cdns(self) -> None:
        for filename in EXPECTED_GUIDES:
            with self.subTest(guide=filename):
                raw, parsed = self._parse_guide(filename)
                self.assertTrue(raw.lstrip().startswith("<!DOCTYPE html>"))
                self.assertIn('<html lang="vi">', raw)
                self.assertEqual(len(parsed.h1s), 1, f"{filename} should have exactly one <h1>")
                self.assertTrue(parsed.h1s[0])
                self.assertEqual(parsed.duplicate_ids, [], f"{filename} has duplicate HTML IDs: {parsed.duplicate_ids}")
                self.assertEqual(parsed.tag_errors, [], f"{filename} has HTML tag errors: {parsed.tag_errors}")
                self.assertEqual(parsed.unclosed_tags, [], f"{filename} has unclosed tags: {parsed.unclosed_tags}")

                # Navbar .nav-links CSS must not override .btn-primary white text color
                css_text = "\n".join(parsed.style_blocks)
                self.assertIsNone(
                    re.search(r"\.nav-links\s+a\s*(?:\{|,|:hover)", css_text),
                    f"{filename}: bare .nav-links a selector overrides .btn-primary color",
                )
                self.assertIn(".nav-links a:not(.btn)", css_text)
                self.assertIsNotNone(
                    re.search(
                        r"\.nav-links\s+a\.btn-primary\s*,\s*\.nav-links\s+a\.btn-primary:hover\s*\{\s*color:\s*#ffffff;",
                        css_text,
                    ),
                    f"{filename}: missing explicit white color rule for .nav-links a.btn-primary",
                )

                # Every in-page #anchor link (TOC, etc.) resolves to an actual id in this guide
                in_page_refs = [h[1:] for h in parsed.hrefs if h.startswith("#") and len(h) > 1]
                self.assertGreaterEqual(len(in_page_refs), 5, f"{filename} should have >=5 TOC anchors")
                for anchor in in_page_refs:
                    self.assertIn(anchor, parsed.ids, f"{filename}: broken in-page anchor #{anchor}")

                # Zero external CDN scripts or font/CSS links
                for src in parsed.script_srcs:
                    self.assertFalse(src.startswith(("http://", "https://", "//")), f"External script {src}")
                for link in parsed.links:
                    href = link.get("href", "")
                    rel = link.get("rel", "").lower()
                    if rel in ("stylesheet", "preconnect", "preload"):
                        self.assertFalse(href.startswith(("http://", "https://", "//")), f"External asset {href}")
                    self.assertNotIn("fonts.googleapis.com", href)
                    self.assertNotIn("cdn.jsdelivr.net", href)

    def test_head_seo_canonical_og_and_twitter_tags(self) -> None:
        for filename in EXPECTED_GUIDES:
            with self.subTest(guide=filename):
                _, parsed = self._parse_guide(filename)
                expected_url = f"{SITE_BASE}/guides/{filename}"

                self.assertTrue(parsed.titles and len(parsed.titles[0]) >= 30)

                meta_by_name = {m.get("name", "").lower(): m.get("content", "") for m in parsed.metas if m.get("name")}
                meta_by_prop = {m.get("property", "").lower(): m.get("content", "") for m in parsed.metas if m.get("property")}

                self.assertGreaterEqual(len(meta_by_name.get("description", "")), 80)
                self.assertEqual(meta_by_prop.get("og:type"), "article")
                self.assertTrue(meta_by_prop.get("og:title"))
                self.assertTrue(meta_by_prop.get("og:description"))
                self.assertEqual(meta_by_prop.get("og:url"), expected_url)
                self.assertEqual(meta_by_prop.get("og:image"), f"{SITE_BASE}/og-preview.png")

                self.assertEqual(meta_by_name.get("twitter:card"), "summary_large_image")
                self.assertTrue(meta_by_name.get("twitter:title"))
                self.assertTrue(meta_by_name.get("twitter:description"))
                self.assertEqual(meta_by_name.get("twitter:image"), f"{SITE_BASE}/og-preview.png")

                canonicals = [l.get("href") for l in parsed.links if l.get("rel", "").lower() == "canonical"]
                self.assertEqual(canonicals, [expected_url])

                icons = [l.get("href") for l in parsed.links if "icon" in l.get("rel", "").lower()]
                self.assertIn("../favicon.svg", icons)

    def test_dual_jsonld_article_and_visible_matching_faqpage(self) -> None:
        total_faqs = 0
        for filename in EXPECTED_GUIDES:
            with self.subTest(guide=filename):
                _, parsed = self._parse_guide(filename)
                self.assertGreaterEqual(len(parsed.jsonld_blocks), 2, f"{filename} needs separate Article & FAQPage blocks")
                types_found: set[str] = set()
                faq_entities: list[dict] = []

                for block in parsed.jsonld_blocks:
                    data = json.loads(block)
                    self.assertNotIn("AggregateRating", block)
                    dtype = data.get("@type")
                    types_found.add(dtype)
                    if dtype == "Article":
                        headline = data.get("headline", "")
                        self.assertTrue(headline)
                        self.assertLessEqual(
                            len(headline),
                            110,
                            f"{filename}: Article.headline exceeds 110 chars ({len(headline)}): {headline}",
                        )
                        self.assertEqual(data.get("image"), f"{SITE_BASE}/og-preview.png")
                        self.assertEqual(data.get("mainEntityOfPage", {}).get("@id"), f"{SITE_BASE}/guides/{filename}")
                    elif dtype == "FAQPage":
                        faq_entities = data.get("mainEntity", [])

                self.assertIn("Article", types_found)
                self.assertIn("FAQPage", types_found)
                self.assertGreaterEqual(len(faq_entities), 5, f"{filename} FAQPage needs >= 5 Q&As")

                visible = parsed.visible_text
                for item in faq_entities:
                    total_faqs += 1
                    self.assertEqual(item.get("@type"), "Question")
                    q_text = html.unescape(item.get("name", "")).strip()
                    a_text = html.unescape(item.get("acceptedAnswer", {}).get("text", "")).strip()
                    self.assertTrue(q_text)
                    self.assertTrue(a_text)
                    self.assertIn(q_text, visible, f"{filename}: FAQPage question not visible in HTML: {q_text}")
                    self.assertIn(a_text, visible, f"{filename}: FAQPage answer not visible in HTML: {a_text}")
        self.assertEqual(total_faqs, 18)

    def test_relative_links_resolve_against_live_docs_and_anchors(self) -> None:
        for filename in EXPECTED_GUIDES:
            with self.subTest(guide=filename):
                raw, parsed = self._parse_guide(filename)
                self.assertNotIn("#combo-2026", raw, f"{filename} must use #offer-combo-tong-ket-2026, not #combo-2026")

                found_combo_link = False
                found_tool_link = False
                for href in parsed.hrefs:
                    if href.startswith(("#", "http://", "https://", "mailto:")):
                        continue
                    path_part, _, frag = href.partition("#")
                    if path_part == "../index.html":
                        if frag:
                            self.assertIn(
                                frag,
                                self.docs_index_ids,
                                f"{filename}: anchor #{frag} does not exist in docs/index.html",
                            )
                            if frag == "offer-combo-tong-ket-2026":
                                found_combo_link = True
                    elif path_part.startswith("../tools/"):
                        found_tool_link = True
                        tool_name = path_part.split("/", 2)[-1]
                        self.assertIn(tool_name, self.tool_ids, f"{filename}: missing target tool {tool_name}")
                        if frag:
                            self.assertIn(
                                frag,
                                self.tool_ids[tool_name],
                                f"{filename}: anchor #{frag} missing in docs/tools/{tool_name}",
                            )
                    elif path_part.startswith("../"):
                        asset_rel = path_part[3:]
                        self.assertTrue((DOCS_DIR / asset_rel).is_file(), f"{filename}: missing docs/{asset_rel}")
                    elif path_part.endswith(".html"):
                        self.assertTrue(
                            (SEO_GUIDES_DIR / path_part).is_file(),
                            f"{filename}: broken sibling guide link {path_part}",
                        )

                self.assertTrue(found_combo_link, f"{filename} must link to ../index.html#offer-combo-tong-ket-2026")
                self.assertTrue(found_tool_link, f"{filename} must funnel to at least one ../tools/*.html")

    def test_worked_math_and_policy_requirements(self) -> None:
        # Independently verify Contract #5 math used in Guide 1 (Ex 1A, 1B, 1C)
        self.assertEqual(int(850_000_000 * 0.015), 12_750_000)
        self.assertEqual(int(2_400_000_000 * 0.01 + 2_400_000_000 * 0.005 * 0.7), 32_400_000)
        self.assertEqual(32_400_000 - int(2_000_000_000 * 0.015), 2_400_000)
        # Ex 1C: 2026 5-bracket PIT (60M gross, 15.5M self, 6.2M 1 dep, 3.3M ins -> 35M taxable)
        taxable_1c = 60_000_000 - (15_500_000 + 6_200_000 + 3_300_000)
        self.assertEqual(taxable_1c, 35_000_000)
        pit_1c = 10_000_000 * 0.05 + 20_000_000 * 0.10 + (taxable_1c - 30_000_000) * 0.20
        self.assertEqual(int(pit_1c), 3_500_000)
        self.assertEqual(int(60_000_000 - 3_300_000 - pit_1c), 53_200_000)

        # Guide 2A exact expected profit & Break-even ROAS
        net_rev = 250_000 - 10_000
        fees_2a = net_rev * (22.0 + 1.5) / 100.0 + 3_000
        prof_del_2a = net_rev - 90_000 - fees_2a - 6_000 - 25_000
        sunk_2a = 6_000 + 25_000 + 20_000 + 90_000 * 0.15
        exp_2a = 0.92 * prof_del_2a - 0.08 * sunk_2a
        self.assertEqual(round(exp_2a), 49_672)
        self.assertEqual(round(net_rev / (exp_2a + 25_000), 2), 3.21)

        # Guide 2B hidden loss trap & exact Math.ceil reverse pricing solver
        fees_2b = net_rev * (22.0 + 6.0 + 1.5) / 100.0 + 3_000
        prof_del_2b = net_rev - 110_000 - fees_2b - 6_000 - 40_000
        sunk_2b = 6_000 + 40_000 + 20_000 + 110_000 * 0.20
        exp_2b = 0.88 * prof_del_2b - 0.12 * sunk_2b
        self.assertEqual(round(exp_2b), -1_584)
        self.assertEqual(round(net_rev / (exp_2b + 40_000), 2), 6.25)

        # Exact Math.ceil reverse pricing matching docs/tools/shopee-hkd-2026.html
        k_2b = 0.88 * (110_000 + 3_000) + 6_000 + 40_000 + 0.12 * (20_000 + 110_000 * 0.20)
        be_denom_2b = 0.88 * (1.0 - 0.295)
        be_price_2b = math.ceil(k_2b / be_denom_2b + 10_000)
        target_15_price_2b = math.ceil(k_2b / (be_denom_2b - 0.15) + 10_000)
        self.assertEqual(be_price_2b, 252_554)
        self.assertEqual(target_15_price_2b, 329_898)
        # Confirm 252,554 is truly break-even (E[profit] >= 0) while 252,553 is strictly negative
        for test_p, expect_non_neg in ((252_554, True), (252_553, False)):
            nr = test_p - 10_000
            pd_v = nr - 110_000 - (nr * 0.295 + 3_000) - 6_000 - 40_000
            ep_v = 0.88 * pd_v - 0.12 * sunk_2b
            self.assertEqual(ep_v >= 0, expect_non_neg)

        # Guide 2C: 500-order Tết Đinh Mùi 2027 return-rate sensitivity (8% vs 15%)
        exp_2c_8 = exp_2a
        exp_2c_15 = 0.85 * prof_del_2a - 0.15 * sunk_2a
        self.assertEqual(round(exp_2c_8 * 500), 24_836_000)
        self.assertEqual(round(exp_2c_15), 40_985)
        self.assertEqual(round(exp_2c_15 * 500), 20_492_500)
        self.assertEqual(round((exp_2c_8 - exp_2c_15) * 500), 4_343_500)
        self.assertEqual(round(net_rev / (exp_2c_15 + 25_000), 2), 3.64)

        # Guide 3A & 3B: Freelance milestones, CR-01, invoice INV-2026-003 & 10% PIT withholding
        base_3a = 12_000_000
        m1, m2, m3 = int(base_3a * 0.40), int(base_3a * 0.40), int(base_3a * 0.20)
        kill_fee = int(base_3a * 0.25)
        cr01 = 2 * 500_000 + 5 * 400_000
        total_3a = base_3a + cr01
        inv3 = m3 + cr01
        pit_3b = int(total_3a * 0.10)
        self.assertEqual((m1, m2, m3, kill_fee, cr01, total_3a, inv3, pit_3b, total_3a - pit_3b), (
            4_800_000, 4_800_000, 2_400_000, 3_000_000, 3_000_000, 15_000_000, 5_400_000, 1_500_000, 13_500_000
        ))

        g1 = (SEO_GUIDES_DIR / EXPECTED_GUIDES[0]).read_text(encoding="utf-8")
        for token in (
            "850.000.000", "950.000.000", "12.750.000", "2.400.000.000", "3.600.000",
            "32.400.000", "2.400.000", "15.500.000", "6.200.000", "3.500.000", "53.200.000",
            "S1a-HKD", "S2a-HKD", "S2b", "31/01/2027", "NĐ 68", "NĐ 117",
            "NQ 43", "TT 152", "Luật 109/2025/QH15", "tạo nháp/gửi hóa đơn PDF qua Gmail",
        ):
            self.assertIn(token, g1, f"Guide 1 missing verified token: {token}")

        g2 = (SEO_GUIDES_DIR / EXPECTED_GUIDES[1]).read_text(encoding="utf-8")
        self.assertNotIn("252.553", g2, "Guide 2 still contains off-by-1 break-even price 252.553")
        for token in (
            "250.000", "240.000", "59.400", "59.600", "64.500", "49.672", "74.672",
            "3,21x", "−1.584", "6,25x", "252.554", "329.898", "24.836.000", "20.492.500",
            "4.343.500", "40.985", "3,64x", "06/02/2027",
        ):
            self.assertIn(token, g2, f"Guide 2 missing verified token: {token}")

        g3 = (SEO_GUIDES_DIR / EXPECTED_GUIDES[2]).read_text(encoding="utf-8")
        for token in (
            "12.000.000", "4.800.000", "2.400.000", "3.000.000", "15.000.000",
            "5.400.000", "1.500.000", "13.500.000", "40%", "20%", "186.000.000",
            "contract-vi.md", "contract-en.md", "tạo nháp/gửi PDF qua Gmail",
        ):
            self.assertIn(token, g3, f"Guide 3 missing verified token: {token}")

        # Common policy checks across all 3 guides (including Draft-first Apps Script wording)
        forbidden_auto_send = (
            "tự gửi hóa đơn PDF",
            "tự động gửi PDF qua Gmail",
            "gửi hóa đơn tự động",
            "gửi PDF tự động",
        )
        for filename, text in zip(EXPECTED_GUIDES, (g1, g2, g3)):
            self.assertIn("thuedientu.gdt.gov.vn", text, f"{filename} missing thuedientu.gdt.gov.vn disclaimer")
            self.assertIn("eTax Mobile", text, f"{filename} missing eTax Mobile disclaimer")
            self.assertIn("MB Bank", text)
            self.assertIn("0343814123", text)
            self.assertIn("baviet0502@gmail.com", text)
            for price in CANONICAL_PRICES:
                self.assertIn(price, text, f"{filename} missing canonical price {price}")
            for memo in CANONICAL_MEMOS:
                self.assertIn(memo, text, f"{filename} missing canonical memo {memo}")
            for phrase in forbidden_auto_send:
                self.assertNotIn(phrase, text, f"{filename} contains non-Draft-first wording: {phrase!r}")

    def test_funnel_telemetry_schema_aligns_with_storefront(self) -> None:
        docs_index = (DOCS_DIR / "index.html").read_text(encoding="utf-8")
        self.assertIn('var FUNNEL_KEY = "ais_funnel_v1"', docs_index)
        self.assertIn("Array.isArray(parsed.events)", docs_index)
        self.assertIn("{ utm: {}, counts: {}, events: [] }", docs_index)
        self.assertIn("st.events.length > 200", docs_index)

        expected_view_keys = {
            EXPECTED_GUIDES[0]: "guide_view_hkd_2026",
            EXPECTED_GUIDES[1]: "guide_view_shopee_2026",
            EXPECTED_GUIDES[2]: "guide_view_freelance_vietqr",
        }
        node_bin = shutil.which("node")

        for filename, view_key in expected_view_keys.items():
            with self.subTest(guide=filename):
                _, parsed = self._parse_guide(filename)
                self.assertEqual(len(parsed.inline_scripts), 1, f"{filename} must have exactly 1 inline telemetry script")
                script = parsed.inline_scripts[0]
                for required_tok in (
                    '"ais_funnel_v1"',
                    "Array.isArray(parsed.events)",
                    "{ utm: {}, counts: {}, events: [] }",
                    "data.counts[key]",
                    "data.events.push(",
                    "MAX_EVENTS = 200",
                    view_key,
                ):
                    self.assertIn(required_tok, script, f"{filename} telemetry script missing {required_tok!r}")
                for forbidden_net in ("fetch(", "XMLHttpRequest", "sendBeacon"):
                    self.assertNotIn(forbidden_net, script, f"{filename} telemetry script must not make external requests")

                if node_bin:
                    harness = """
const vm = require("vm");
const scriptCode = process.env.GUIDE_SCRIPT;
const viewKey = process.env.VIEW_KEY;
const guideFile = process.env.GUIDE_FILE;

function runScenario(initialRaw, searchStr, fireClick) {
  const store = {};
  if (initialRaw !== null) store["ais_funnel_v1"] = initialRaw;
  let clickHandler = null;
  const ctx = {
    URLSearchParams,
    Date,
    JSON,
    Array,
    Object,
    window: { location: { pathname: "/agent-income-studio/guides/" + guideFile, search: searchStr || "" } },
    localStorage: {
      getItem: (k) => (Object.prototype.hasOwnProperty.call(store, k) ? store[k] : null),
      setItem: (k, v) => { store[k] = String(v); },
    },
    document: {
      addEventListener: (ev, fn) => { if (ev === "click") clickHandler = fn; },
    },
  };
  vm.runInNewContext(scriptCode, ctx);
  if (fireClick && clickHandler) {
    const fakeEl = {
      getAttribute: (a) => (a === "data-track" ? "mid_combo" : a === "href" ? "../index.html#offer-combo-tong-ket-2026" : null),
    };
    clickHandler({ target: { closest: (sel) => (sel === "[data-track]" ? fakeEl : null) } });
  }
  return JSON.parse(store["ais_funnel_v1"]);
}

// 1. Fresh visitor with UTM query params
const s1 = runScenario(null, "?utm_source=fb_group&utm_campaign=hkd2026", false);
if (s1.utm.utm_source !== "fb_group" || s1.utm.utm_campaign !== "hkd2026") throw new Error("UTM capture failed");
if (s1.counts[viewKey] !== 1 || !Array.isArray(s1.events) || s1.events.length !== 1) throw new Error("Fresh view failed");
if (s1.events[0].event !== viewKey || s1.events[0].meta.detail !== guideFile) throw new Error("Event payload mismatch");

// 2. Existing storefront state preserved cleanly
const seed = JSON.stringify({
  utm: { utm_source: "direct" },
  counts: { page_view: 3 },
  events: [{ ts: "2026-11-29T00:00:00.000Z", page: "/", event: "page_view", meta: {} }],
});
const s2 = runScenario(seed, "", false);
if (s2.utm.utm_source !== "direct" || s2.counts.page_view !== 3 || s2.counts[viewKey] !== 1) throw new Error("Storefront state not preserved");
if (s2.events.length !== 2 || s2.events[0].event !== "page_view" || s2.events[1].event !== viewKey) throw new Error("Events append failed");

// 3. Malformed & legacy flat localStorage recovery
for (const bad of ['{"guide_view_old":5}', '{bad-json', 'null']) {
  const s3 = runScenario(bad, "", false);
  if (!Array.isArray(s3.events) || s3.events.length !== 1 || s3.counts[viewKey] !== 1) throw new Error("Recovery failed for " + bad);
}

// 4. 200-event cap + click tracking
const fullEvents = Array.from({ length: 200 }, (_, i) => ({ ts: "2026-11-29T00:00:00.000Z", page: "/", event: "e" + i, meta: {} }));
const s4 = runScenario(JSON.stringify({ utm: {}, counts: {}, events: fullEvents }), "", true);
if (s4.events.length !== 200) throw new Error("200-event cap violated: " + s4.events.length);
if (s4.counts[viewKey] !== 1 || s4.counts["guide_click_mid_combo"] !== 1) throw new Error("Click count failed");
const lastEv = s4.events[s4.events.length - 1];
if (lastEv.event !== "guide_click_mid_combo" || lastEv.meta.detail !== "../index.html#offer-combo-tong-ket-2026") throw new Error("Last click event mismatch");
process.stdout.write("OK");
"""
                    proc = subprocess.run(
                        [node_bin, "-e", harness],
                        env={**os.environ, "GUIDE_SCRIPT": script, "VIEW_KEY": view_key, "GUIDE_FILE": filename},
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    self.assertEqual(
                        proc.returncode,
                        0,
                        f"{filename} telemetry Node.js verification failed: {proc.stderr or proc.stdout}",
                    )
                    self.assertEqual(proc.stdout.strip(), "OK")


class TestPromoCardGeneratorAndAssets(unittest.TestCase):
    """F25: Validate pure-Python stdlib generator, binary PNG integrity, SVG XML, and parity."""

    def test_generator_uses_stdlib_only(self) -> None:
        tree = ast.parse(GENERATOR_PATH.read_text(encoding="utf-8"))
        stdlib_names = sys.stdlib_module_names
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".")[0]
                    self.assertIn(top, stdlib_names, f"Non-stdlib import: {top}")
            elif isinstance(node, ast.ImportFrom):
                self.assertEqual(node.level, 0, "Generator must not use relative imports")
                if node.module:
                    top = node.module.split(".")[0]
                    self.assertIn(top, stdlib_names, f"Non-stdlib from-import: {top}")

    def test_api_cli_png_binary_svg_xml_and_committed_parity(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_api_str, tempfile.TemporaryDirectory() as tmp_cli_str:
            tmp_api = Path(tmp_api_str)
            tmp_cli = Path(tmp_cli_str)

            # 1. Python API execution & speed gate
            t0 = time.monotonic()
            records = card_gen.generate_all_cards(tmp_api)
            elapsed = time.monotonic() - t0
            self.assertLess(elapsed, 10.0, f"Promo card generation too slow: {elapsed:.2f}s")
            self.assertEqual([r["slug"] for r in records], list(card_gen.CARD_SLUGS))

            # 2. CLI execution with --output-dir & --json
            proc = subprocess.run(
                [sys.executable, str(GENERATOR_PATH), "--output-dir", str(tmp_cli), "--json"],
                check=True,
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0)
            cli_records = json.loads(proc.stdout)
            self.assertEqual(len(cli_records), 4)
            self.assertEqual([r["slug"] for r in cli_records], list(card_gen.CARD_SLUGS))
            for rec in cli_records:
                self.assertEqual(rec["width"], 1200)
                self.assertEqual(rec["height"], 630)
                self.assertGreater(rec["png_size_bytes"], 10_000)
                self.assertEqual(len(rec["png_sha256"]), 64)
                self.assertEqual(len(rec["svg_sha256"]), 64)

            # 3. Deep PNG binary, pixel variance, quadrant diversity, and pairwise distinctness
            sampled_grids: dict[str, list[tuple[int, int, int]]] = {}
            png_hashes: set[str] = set()

            for slug in card_gen.CARD_SLUGS:
                gen_png = tmp_api / f"{slug}.png"
                gen_svg = tmp_api / f"{slug}.svg"
                committed_png = ASSETS_DIR / f"{slug}.png"
                committed_svg = ASSETS_DIR / f"{slug}.svg"

                self.assertTrue(committed_png.is_file(), f"Missing committed {committed_png}")
                self.assertTrue(committed_svg.is_file(), f"Missing committed {committed_svg}")

                png_bytes = gen_png.read_bytes()
                svg_bytes = gen_svg.read_bytes()

                # Deterministic byte-for-byte parity across API, CLI, and committed assets
                self.assertEqual(png_bytes, (tmp_cli / f"{slug}.png").read_bytes())
                self.assertEqual(svg_bytes, (tmp_cli / f"{slug}.svg").read_bytes())
                self.assertEqual(png_bytes, committed_png.read_bytes(), f"Committed {slug}.png out of sync")
                self.assertEqual(svg_bytes, committed_svg.read_bytes(), f"Committed {slug}.svg out of sync")

                self.assertGreater(len(png_bytes), 10_000)
                chunks = _parse_png_chunks(png_bytes)
                self.assertEqual(chunks[0][0], b"IHDR")
                self.assertEqual(chunks[-1][0], b"IEND")

                w, h, bit_depth, color_type, comp, flt, interlace = struct.unpack(">IIBBBBB", chunks[0][1])
                self.assertEqual((w, h, bit_depth, color_type, comp, flt, interlace), (1200, 630, 8, 2, 0, 0, 0))

                idat_raw = zlib.decompress(b"".join(d for t, d in chunks if t == b"IDAT"))
                row_stride = 1 + w * 3
                self.assertEqual(len(idat_raw), h * row_stride)
                for y in range(h):
                    self.assertEqual(idat_raw[y * row_stride], 0)

                # 8x8 pixel stride sampling
                distinct_colors: set[tuple[int, int, int]] = set()
                quads: list[set[tuple[int, int, int]]] = [set(), set(), set(), set()]
                min_luma = 255.0
                max_luma = 0.0
                samples: list[tuple[int, int, int]] = []
                for y in range(0, h, 8):
                    row_off = y * row_stride + 1
                    q_row = 0 if y < h // 2 else 2
                    for x in range(0, w, 8):
                        off = row_off + x * 3
                        rgb = (idat_raw[off], idat_raw[off + 1], idat_raw[off + 2])
                        samples.append(rgb)
                        distinct_colors.add(rgb)
                        q_idx = q_row + (0 if x < w // 2 else 1)
                        quads[q_idx].add(rgb)
                        luma = 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]
                        if luma < min_luma:
                            min_luma = luma
                        if luma > max_luma:
                            max_luma = luma

                self.assertGreaterEqual(len(distinct_colors), 80, f"{slug}.png lacks color richness")
                self.assertGreaterEqual(max_luma - min_luma, 180.0, f"{slug}.png lacks contrast range")
                for qi, qcolors in enumerate(quads):
                    self.assertGreaterEqual(len(qcolors), 10, f"{slug}.png quadrant {qi} looks blank")

                sampled_grids[slug] = samples
                png_hashes.add(next(r["png_sha256"] for r in records if r["slug"] == slug))

                # 4. Deep SVG XML & semantic checks
                svg_text = svg_bytes.decode("utf-8")
                root = ET.fromstring(svg_text)
                self.assertTrue(root.tag.endswith("svg"))
                self.assertEqual(root.attrib.get("viewBox"), "0 0 1200 630")
                self.assertEqual(root.attrib.get("width"), "1200")
                self.assertEqual(root.attrib.get("height"), "630")
                self.assertIn("<defs>", svg_text)
                self.assertIn("<linearGradient", svg_text)
                self.assertGreaterEqual(svg_text.count("<rect"), 10)
                self.assertGreaterEqual(svg_text.count("<text"), 10)
                self.assertIn("baviet0501-cyber.github.io/agent-income-studio", svg_text)
                self.assertIn("MB Bank", svg_text)
                self.assertIn("0343814123", svg_text)

            self.assertEqual(len(png_hashes), 4)
            # Pairwise distinctness > 20%
            slugs = list(card_gen.CARD_SLUGS)
            for i in range(len(slugs)):
                for j in range(i + 1, len(slugs)):
                    s1 = sampled_grids[slugs[i]]
                    s2 = sampled_grids[slugs[j]]
                    diff = sum(1 for a, b in zip(s1, s2) if a != b) / len(s1)
                    self.assertGreater(diff, 0.20, f"{slugs[i]} vs {slugs[j]} too similar ({diff:.2%})")

            # Card-specific SVG semantic tokens
            expected_svg_tokens = {
                "card_shopee_hkd_2026": ("Shopee", "TikTok", "1 Tỷ", "S1a", "99.000", "AIS SHOPMARGIN", "thuedientu.gdt.gov.vn"),
                "card_combo_2026": ("Combo", "2026", "2027", "249.000", "AIS COMBO2026"),
                "card_setup_24h": ("24", "590.000", "890.000", "AIS SETUP590", "AIS SETUP890"),
                "card_billcraft_scope": ("BillCraft", "Scope Shield", "99.000", "AIS BILLCRAFT", "AIS SCOPESHIELD"),
            }
            for slug, tokens in expected_svg_tokens.items():
                svg_text = (ASSETS_DIR / f"{slug}.svg").read_text(encoding="utf-8")
                for tok in tokens:
                    self.assertIn(tok, svg_text, f"{slug}.svg missing canonical token: {tok}")

    def test_invalid_slug_error_handling_and_human_cli_mode(self) -> None:
        for bad_slug in ("invalid-slug", "", "../etc/passwd", "CARD_COMBO_2026", "card_combo_2026.png"):
            with self.subTest(bad_slug=bad_slug):
                with self.assertRaises(ValueError):
                    card_gen.render_card_png(bad_slug)
                with self.assertRaises(ValueError):
                    card_gen.render_card_svg(bad_slug)

        with tempfile.TemporaryDirectory() as tmp_str:
            tmp_dir = Path(tmp_str)
            proc = subprocess.run(
                [sys.executable, str(GENERATOR_PATH), "--output-dir", str(tmp_dir)],
                check=True,
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0)
            self.assertIn("Generated 4 promo card pairs", proc.stdout)
            for slug in card_gen.CARD_SLUGS:
                self.assertIn(slug, proc.stdout)
                self.assertEqual((tmp_dir / f"{slug}.png").read_bytes(), (ASSETS_DIR / f"{slug}.png").read_bytes())
                self.assertEqual((tmp_dir / f"{slug}.svg").read_bytes(), (ASSETS_DIR / f"{slug}.svg").read_bytes())

    def test_svg_text_bounds_and_container_overflow_guards(self) -> None:
        ns = {"svg": "http://www.w3.org/2000/svg"}
        for slug in card_gen.CARD_SLUGS:
            with self.subTest(svg=slug):
                root = ET.fromstring((ASSETS_DIR / f"{slug}.svg").read_text(encoding="utf-8"))
                rects = [
                    (
                        float(r.attrib.get("x", 0)),
                        float(r.attrib.get("y", 0)),
                        float(r.attrib.get("width", 0)),
                        float(r.attrib.get("height", 0)),
                    )
                    for r in root.findall(".//svg:rect", ns)
                ]
                top_pill = next(r for r in rects if r[0] == 72 and r[1] == 66)
                top_pill_x2 = top_pill[0] + top_pill[2]

                text_nodes = root.findall(".//svg:text", ns)
                self.assertGreaterEqual(len(text_nodes), 15)
                parsed_texts: list[dict[str, float | str]] = []

                for idx, node in enumerate(text_nodes):
                    txt = "".join(node.itertext())
                    x = float(node.attrib["x"])
                    y = float(node.attrib["y"])
                    fs = float(node.attrib.get("font-size", "12"))
                    cls = node.attrib.get("class", "")
                    fw = int(node.attrib.get("font-weight", "400"))
                    ls = float(node.attrib.get("letter-spacing", "0"))
                    anchor = node.attrib.get("text-anchor", "start")
                    est_w = _estimate_svg_text_width(txt, fs, cls, fw, ls)
                    if anchor == "middle":
                        x1, x2 = x - est_w / 2.0, x + est_w / 2.0
                    elif anchor == "end":
                        x1, x2 = x - est_w, x
                    else:
                        x1, x2 = x, x + est_w

                    parsed_texts.append({"text": txt, "x1": x1, "x2": x2, "y": y, "fs": fs})

                    if idx == 0:
                        self.assertLessEqual(
                            x2,
                            top_pill_x2 - 12.0,
                            f"{slug}: top pill text overflows pill ({x2:.1f} vs {top_pill_x2:.1f}): {txt!r}",
                        )
                    elif x1 < 756.0:
                        if 364.0 <= y <= 514.0:
                            self.assertLessEqual(
                                x2,
                                712.0,
                                f"{slug}: callout text overflows callout x=720 ({x2:.1f}): {txt!r}",
                            )
                        else:
                            self.assertLessEqual(
                                x2,
                                740.0,
                                f"{slug}: left-column text collides with right panel x=756 ({x2:.1f}): {txt!r}",
                            )
                    else:
                        limit = 1108.0 if y >= 110.0 else 1114.0
                        self.assertLessEqual(
                            x2,
                            limit,
                            f"{slug}: right-panel text overflows border ({x2:.1f} > {limit}): {txt!r}",
                        )

                if slug == "card_shopee_hkd_2026":
                    chart_hdr = next(t for t in parsed_texts if "240.000" in str(t["text"]))
                    bar_90k = next(t for t in parsed_texts if t["text"] == "90k")
                    self.assertGreaterEqual(
                        float(bar_90k["y"]) - float(chart_hdr["y"]),
                        20.0,
                        "Card 1 '90k' bar label sits too close to bar chart title",
                    )
                elif slug == "card_setup_24h":
                    step_boxes = [r for r in rects if r[1] == 484 and r[3] == 50]
                    self.assertEqual(len(step_boxes), 3)
                    for box, label in zip(step_boxes, ("Gửi yêu cầu", "Thiết lập", "Chạy thật")):
                        t_info = next(t for t in parsed_texts if t["text"] == label)
                        self.assertGreaterEqual(float(t_info["x1"]), box[0] + 6.0)
                        self.assertLessEqual(float(t_info["x2"]), box[0] + box[2] - 6.0)
                elif slug == "card_billcraft_scope":
                    clause_boxes = [r for r in rects if r[1] == 436 and r[3] == 44]
                    self.assertEqual(len(clause_boxes), 2)
                    for box, label in zip(clause_boxes, ("Phụ lục CR & Kill Fee", "IP sau khi trả 100%")):
                        t_info = next(t for t in parsed_texts if t["text"] == label)
                        self.assertGreaterEqual(float(t_info["x1"]), box[0] + 6.0)
                        self.assertLessEqual(float(t_info["x2"]), box[0] + box[2] - 6.0)


class TestChannelLaunchCopy(unittest.TestCase):
    """F25: Validate all 13 channels, strict X/Twitter & Product Hunt limits, prices & memos."""

    def test_all_channels_limits_and_canonical_references(self) -> None:
        path = MARKETING_DIR / "CHANNEL_LAUNCH_COPY.md"
        self.assertTrue(path.is_file())
        text = path.read_text(encoding="utf-8")

        required_sections = (
            "Shopee / TikTok Shop",
            "Hộ Kinh Doanh & Kế Toán Thuế 2026",
            "Freelancer Việt Nam",
            "J2TEAM Community",
            "### 2.1 Voz",
            "### 2.2 TinhTe",
            "### 2.3 Viblo.asia",
            "### 2.4 Threads VN",
            "Personal Zalo",
            "LinkedIn",
            "X / Twitter",
            "r/SideProject",
            "r/freelance",
            "Show HN",
            "Product Hunt",
        )
        for sec in required_sections:
            self.assertIn(sec, text, f"CHANNEL_LAUNCH_COPY.md missing required channel: {sec}")

        # Verify exact 5 X/Twitter tweets each strictly <= 280 characters
        tweet_matches = re.findall(r"#### Tweet (\d)/5\s*\n```text\n(.*?)\n```", text, re.DOTALL)
        self.assertEqual([m[0] for m in tweet_matches], ["1", "2", "3", "4", "5"])
        for num, body in tweet_matches:
            cleaned = body.strip()
            self.assertGreater(len(cleaned), 80, f"Tweet {num}/5 looks too short")
            self.assertLessEqual(
                len(cleaned),
                280,
                f"Tweet {num}/5 exceeds 280 chars ({len(cleaned)}): {cleaned}",
            )

        # Verify Show HN title <= 80 chars
        hn_match = re.search(r"### 3\.3 Hacker News.*?Title.*?\n```text\n(.*?)\n```", text, re.DOTALL)
        self.assertIsNotNone(hn_match, "Missing Show HN title block")
        hn_title = hn_match.group(1).strip()
        self.assertTrue(hn_title.startswith("Show HN:"))
        self.assertLessEqual(len(hn_title), 80, f"Show HN title > 80 chars ({len(hn_title)})")

        # Verify Product Hunt Tagline <= 60 chars, 3 Key Features & Maker Comment
        ph_match = re.search(r"### 3\.4 Product Hunt.*?Tagline.*?\n```text\n(.*?)\n```", text, re.DOTALL)
        self.assertIsNotNone(ph_match, "Missing Product Hunt tagline block")
        ph_tagline = ph_match.group(1).strip()
        self.assertGreater(len(ph_tagline), 15)
        self.assertLessEqual(len(ph_tagline), 60, f"Product Hunt tagline > 60 chars ({len(ph_tagline)})")
        self.assertIn("3 Key Features", text)
        self.assertIn("Maker Comment", text)

        # Canonical prices, memos, free tool URLs, and tax disclaimer
        for price in CANONICAL_PRICES:
            self.assertIn(price, text)
        for memo in CANONICAL_MEMOS:
            self.assertIn(memo, text)
        for tool in ("shopee-hkd-2026.html", "billcraft-lite.html", "scope-estimator.html"):
            self.assertIn(f"{SITE_BASE}/tools/{tool}", text)
        self.assertIn("thuedientu.gdt.gov.vn", text)
        self.assertIn("eTax Mobile", text)

        # Verify Scenario 2 Contract #5 exact math & forbid false "+3% return turns negative" regression
        nr2 = 199_000 - 10_000
        fees2 = nr2 * (22.0 + 5.0 + 1.5) / 100.0 + 3_000
        prof_del2 = nr2 - 85_000 - fees2 - 5_000 - 25_000
        sunk2 = 5_000 + 25_000 + 20_000 + 85_000 * 0.20
        self.assertEqual(int(fees2), 56_865)
        self.assertEqual(int(prof_del2), 17_135)
        self.assertEqual(int(sunk2), 67_000)
        exp2_10 = 0.90 * prof_del2 - 0.10 * sunk2
        exp2_13 = 0.87 * prof_del2 - 0.13 * sunk2
        exp2_21 = 0.79 * prof_del2 - 0.21 * sunk2
        exp2_15_ads30 = 0.85 * (prof_del2 - 5_000) - 0.15 * (sunk2 + 5_000)
        self.assertEqual(round(exp2_10), 8_722)
        self.assertEqual(round(nr2 / (exp2_10 + 25_000), 2), 5.60)
        self.assertGreater(exp2_13, 6_000, "At 13% return rate Scenario 2 is still positive")
        self.assertEqual(round(exp2_21), -533)
        self.assertEqual(round(exp2_15_ads30), -485)

        self.assertIn("ship hoàn 20k", text)
        self.assertIn("−533đ/đơn", text)
        self.assertIn("−485đ/đơn", text)
        self.assertNotIn("hoàn tăng thêm 3% là âm", text)
        self.assertIn("Vietnam domestic tier: 99.000 VNĐ / ~$3.80", text)
        self.assertIn("Vietnam domestic tier: 249.000 VNĐ / ~$9.60", text)


class TestSalesPlaybook(unittest.TestCase):
    """F25: Validate Sales Playbook SLA, objections, 1-min VietQR/Drive SOP, upsell & refund."""

    def test_playbook_sections_commands_and_guardrails(self) -> None:
        path = MARKETING_DIR / "SALES_PLAYBOOK.md"
        self.assertTrue(path.is_file())
        text = path.read_text(encoding="utf-8")

        for required in (
            "< 5 phút",
            "KiotViet",
            "hoàn tiền 100% trong 7 ngày",
            "localStorage",
            "thuedientu.gdt.gov.vn",
            "eTax Mobile",
            "MB Bank · STK: 0343814123",
            "https://zalo.me/0343814123",
            "baviet0502@gmail.com",
            "14SU6Vtf4jQWEG_U0kiFePG7_d6h9izmR",
            "gdrive readonly ls 14SU6Vtf4jQWEG_U0kiFePG7_d6h9izmR --json",
            "gdrive mutate share <FILE_ID> --type user --role reader --email <buyer@gmail.com> --no-notify",
            "python3 main.py --record-sale-vnd",
            "--product",
            "--buyer",
            "--ref",
            "--verified",
            "python3 main.py --sync-orders",
            "python3 main.py --sync-drive",
            "python3 main.py --status",
            "295.000",
            "445.000",
            "150.000",
            "341.000",
            "48 giờ",
        ):
            self.assertIn(required, text, f"SALES_PLAYBOOK.md missing required element: {required}")

        for price in CANONICAL_PRICES:
            self.assertIn(price, text)
        for memo in CANONICAL_MEMOS:
            self.assertIn(memo, text)

        # Must NEVER recommend public Google Drive link sharing; harmonize Draft-first Apps Script wording
        self.assertNotIn("--type anyone", text)
        self.assertIn("tạo nháp/gửi hóa đơn PDF qua Gmail", text)
        self.assertIn("tạo nháp/gửi PDF qua Gmail", text)
        for forbidden_phrase in (
            "tự gửi hóa đơn PDF",
            "tự động gửi PDF qua Gmail",
            "gửi hóa đơn tự động",
            "gửi PDF tự động",
        ):
            self.assertNotIn(forbidden_phrase, text, f"SALES_PLAYBOOK.md contains non-Draft-first phrase: {forbidden_phrase!r}")
        self.assertIsNone(
            re.search(r"(?<!không\s)tự\s*(?:động\s*)?gửi", text, re.IGNORECASE),
            "SALES_PLAYBOOK.md contains unqualified auto-send phrasing",
        )


class TestGmailSalesDrafts(unittest.TestCase):
    """F25: Validate structured M4-parseable Gmail Draft templates and strict zero-spam policy."""

    def test_draft_structure_safety_and_coverage(self) -> None:
        path = MARKETING_DIR / "GMAIL_SALES_DRAFTS.md"
        self.assertTrue(path.is_file())
        text = path.read_text(encoding="utf-8")

        self.assertIn("Zero Cold Spam", text)
        self.assertIn("Drafts-only", text)
        self.assertIn("gmail mutate create-draft", text)
        self.assertIn("MB Bank · STK: 0343814123", text)
        self.assertIn("thuedientu.gdt.gov.vn", text)
        self.assertIn("eTax Mobile", text)

        sections = re.split(r"(?m)^## Draft \d+:", text)[1:]
        self.assertGreaterEqual(len(sections), 7, f"Expected >=7 structured drafts, found {len(sections)}")

        draft_ids: list[str] = []
        for idx, sec in enumerate(sections, start=1):
            id_m = re.search(r"-\s+\*\*Draft ID:\*\*\s*`([^`]+)`", sec)
            trig_m = re.search(r"-\s+\*\*Trigger:\*\*\s*(.+)", sec)
            to_m = re.search(r"-\s+\*\*To:\*\*\s*`([^`]+)`", sec)
            subj_m = re.search(r"-\s+\*\*Subject:\*\*\s*`([^`]+)`", sec)
            body_m = re.search(r"-\s+\*\*Body:\*\*\s*\n+```markdown\n(.*?)\n```", sec, re.DOTALL)

            self.assertIsNotNone(id_m, f"Draft {idx} missing Draft ID")
            self.assertIsNotNone(trig_m, f"Draft {idx} missing Trigger")
            self.assertIsNotNone(to_m, f"Draft {idx} missing To")
            self.assertIsNotNone(subj_m, f"Draft {idx} missing Subject")
            self.assertIsNotNone(body_m, f"Draft {idx} missing fenced markdown Body")

            draft_ids.append(id_m.group(1))
            self.assertEqual(
                to_m.group(1),
                "baviet0502@gmail.com",
                f"Draft {idx} To: must safely target owner email placeholder",
            )
            self.assertGreaterEqual(len(subj_m.group(1).strip()), 15)
            self.assertGreaterEqual(len(body_m.group(1).strip()), 120)

        self.assertEqual(len(set(draft_ids)), len(draft_ids), "Duplicate Draft IDs found")
        for price in CANONICAL_PRICES:
            self.assertIn(price, text)
        for memo in CANONICAL_MEMOS:
            self.assertIn(memo, text)
        self.assertIn("Vietnam domestic tier: 99.000 VNĐ / ~$3.80", text)
        self.assertIn("Vietnam domestic tier: 249.000 VNĐ / ~$9.60", text)
        self.assertNotIn("local equivalent", text)


class TestMarketingComplianceAndAntiFabrication(unittest.TestCase):
    """Cross-artifact negative compliance, bank-holder safety, anti-fabrication & URL allowlist."""

    FORBIDDEN_HOLDER_PATTERNS = (
        re.compile(r"\bnguy[ễe]n\s+duy\b", re.IGNORECASE),
        re.compile(r"\bvi[ệe]t\s+ph[ạa]m\b", re.IGNORECASE),
        re.compile(r"\bph[ạa]m\s+vi[ệe]t\b", re.IGNORECASE),
        re.compile(
            r"(?:ch[ủu]\s*t[àa]i\s*kho[ảa]n|account\s*(?:holder\s*)?name)\s*[:\-]\s*"
            r"(?!hi[ểe]n\s*th[ịi]|tr[ựu]c\s*ti[ếe]p|x[áa]c\s*nh[ậa]n|t[êe]n|\[|<|\()"
            r"[A-ZĐÀ-Ỹ]{2,}(?:\s+[A-ZĐÀ-Ỹ]{2,}){1,3}\b"
        ),
        re.compile(r"accountName=(?!\s*(?:$|&|\"|'|%7B|\{|<))", re.IGNORECASE),
    )

    FORBIDDEN_CONTENT_PATTERNS = (
        re.compile(r"guaranteed\s+millionaire|get\s+rich\s+overnight|100%\s+passive\s+riches", re.IGNORECASE),
        re.compile(r"cam\s+k[ếe]t\s+gi[àa]u\s+nhanh|ki[ếe]m\s+ti[ềe]n\s+th[ụu]\s+[đd][ộo]ng\s+100%|cam\s+k[ếe]t\s+l[ãa]i\s+100%|cam\s+k[ếe]t\s+thu\s+nh[ậa]p", re.IGNORECASE),
        re.compile(r"guaranteed\s+income|zero\s+effort\s+riches", re.IGNORECASE),
        re.compile(r"\b(?:h[ơo]n|over|more\s+than)\s+\d{3,}[+]?\s*(?:kh[áa]ch\s*h[àa]ng|ch[ủu]\s*shop|freelancer|ng[ườu][ờo]i\s*d[ùu]ng|buyers|customers|users|downloads)\b", re.IGNORECASE),
        re.compile(r"\b(?:500\+|1[,0]00\+|5[,0]00\+|10[,0]00\+)\s*(?:users|customers|buyers|kh[áa]ch|ng[ườu][ờo]i\s*d[ùu]ng)\b", re.IGNORECASE),
        re.compile(r"\b(?:4\.[89]|5\.0)\s*/\s*5\b|\b5\s*sao\s*t[ừu]\s*\d+\b", re.IGNORECASE),
        re.compile(r"\"[^\"]{15,}\"\s*[—–\-]\s*(?:Ch[ịi]|Anh|Mr\.|Ms\.|Mrs\.)\s+[A-ZĐÀ-Ỹ]"),
        re.compile(r"\b(?:made|earned|generated|hit)\s+\$\d[\d,]*(?:\s*MRR|\s+in\s+\d+\s+days?)\b", re.IGNORECASE),
        re.compile(r"\b[đd][ãa]\s+b[áa]n\s+[đd][ượu][ợo]c\s+\d{2,}\s*(?:b[ảa]n|[đd][ơo]n|combo|g[óo]i)\b", re.IGNORECASE),
        re.compile(r"\bTODO:\b|\bFIXME\b|Lorem\s+ipsum|\[INSERT\s+", re.IGNORECASE),
        re.compile(r"MUA\s+(?:BILLCRAFTPRO|FREELANCESCOPESHIE|SMALLSHOPPROFITMAR)\b", re.IGNORECASE),
        re.compile(r"\bLemon\s*Squeezy\b", re.IGNORECASE),
        re.compile(r"\b(?:79\.000|69\.000|59\.000)\b"),
        re.compile(r"#combo-2026\b", re.IGNORECASE),
        re.compile(r"\b3\s+(?:m[ẫa]u\s+h[ợo]p\s+[đd][ồo]ng|standalone\s+\.?md|markdown\s+contract\s+templates|contract\s+templates)\b", re.IGNORECASE),
        re.compile(r"AggregateRating", re.IGNORECASE),
        re.compile(r"tự\s+gửi\s+hóa\s+đơn\s+PDF|tự\s+động\s+gửi\s+PDF\s+qua\s+Gmail|gửi\s+hóa\s+đơn\s+tự\s+động|gửi\s+PDF\s+tự\s+động", re.IGNORECASE),
    )

    def _marketing_text_files(self) -> list[Path]:
        files = sorted(
            p for p in MARKETING_DIR.rglob("*")
            if p.is_file() and p.suffix.lower() in {".html", ".md", ".svg", ".py"}
        )
        self.assertGreaterEqual(len(files), 11)
        return files

    def test_zero_forbidden_names_claims_and_outdated_pricing(self) -> None:
        for path in self._marketing_text_files():
            text = path.read_text(encoding="utf-8")
            rel = path.relative_to(ROOT)
            for pat in self.FORBIDDEN_HOLDER_PATTERNS:
                self.assertIsNone(pat.search(text), f"{rel} matched forbidden bank-holder pattern {pat.pattern}")
            for pat in self.FORBIDDEN_CONTENT_PATTERNS:
                self.assertIsNone(pat.search(text), f"{rel} matched forbidden content pattern {pat.pattern}")

    def test_all_live_site_urls_belong_to_verified_allowlist(self) -> None:
        docs_index_ids = _extract_ids(DOCS_DIR / "index.html")
        url_re = re.compile(r"https://baviet0501-cyber\.github\.io/agent-income-studio([^\s\"'<>`)\]]*)")
        for path in self._marketing_text_files():
            text = path.read_text(encoding="utf-8")
            rel = path.relative_to(ROOT)
            for match in url_re.finditer(text):
                raw_tail = match.group(1).rstrip(".,;:!?")
                path_only, _, frag = raw_tail.partition("#")
                self.assertIn(
                    path_only,
                    ALLOWED_SITE_PATHS,
                    f"{rel}: unverified storefront URL path {raw_tail!r}",
                )
                if frag and path_only in ("", "/", "/index.html"):
                    self.assertIn(
                        frag,
                        docs_index_ids,
                        f"{rel}: storefront anchor #{frag} missing in docs/index.html",
                    )


if __name__ == "__main__":
    unittest.main()
