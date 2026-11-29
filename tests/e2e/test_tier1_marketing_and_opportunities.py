"""Tier 1 E2E (Happy-Path): Organic SEO Guides, Multi-Channel Sales & Marketing Kit, Promo Cards & Opportunity Packages (F24–F27)."""

from __future__ import annotations

import ast
import json
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from tests.e2e._browser import OfflineBrowserSession
from tests.e2e._helpers import (
    DEFAULT_SITE_BASE_URL,
    REPO_ROOT,
    assert_file_exists,
    has_tax_disclaimer,
    parse_html_doc,
    parse_png_header,
    validate_all_inline_scripts,
)

MARKETING_DIR = REPO_ROOT / "marketing"
SEO_GUIDES_DIR = MARKETING_DIR / "seo_guides"
DOCS_GUIDES_DIR = REPO_ROOT / "docs" / "guides"
MARKETING_ASSETS_DIR = MARKETING_DIR / "assets"
OPPORTUNITIES_DIR = REPO_ROOT / "opportunities"
PAID_WRITING_DIR = OPPORTUNITIES_DIR / "paid-writing"
FREELANCE_DIR = OPPORTUNITIES_DIR / "freelance-pitches"


def _extract_jsonld_types(blocks: list[str]) -> tuple[set[str], list[dict]]:
    types: set[str] = set()
    parsed_objs: list[dict] = []

    def _walk(obj):
        if isinstance(obj, dict):
            parsed_objs.append(obj)
            t = obj.get("@type")
            if isinstance(t, str):
                types.add(t)
            elif isinstance(t, list):
                for item in t:
                    if isinstance(item, str):
                        types.add(item)
            for v in obj.values():
                _walk(v)
        elif isinstance(obj, list):
            for item in obj:
                _walk(item)

    for raw in blocks:
        _walk(json.loads(raw))
    return types, parsed_objs


def _count_words(text: str) -> int:
    return len([w for w in text.split() if any(ch.isalnum() for ch in w)])


class TestTier1MarketingAndOpportunities(unittest.TestCase):
    """Tier 1 feature coverage for F24, F25, F26 & F27."""

    def test_t1_mo_01_seo_guides_in_marketing_and_docs_with_sitemap(self) -> None:
        """[F24] >=3 organic SEO guide HTML pages exist in marketing/seo_guides/ and docs/guides/ and are listed in docs/sitemap.xml."""
        assert_file_exists(SEO_GUIDES_DIR, "[F24]")
        assert_file_exists(DOCS_GUIDES_DIR, "[F24]")

        src_guides = sorted(SEO_GUIDES_DIR.glob("*.html"))
        doc_guides = sorted(DOCS_GUIDES_DIR.glob("*.html"))
        self.assertGreaterEqual(len(src_guides), 3, f"[F24] Expected >=3 SEO guide HTML pages in marketing/seo_guides/, found {len(src_guides)}")
        self.assertGreaterEqual(len(doc_guides), 3, f"[F24] Expected >=3 integrated SEO guide HTML pages in docs/guides/, found {len(doc_guides)}")

        sitemap_path = assert_file_exists(REPO_ROOT / "docs" / "sitemap.xml", "[F24]")
        sm_root = ET.fromstring(sitemap_path.read_text(encoding="utf-8"))
        locs = [el.text.strip() for el in sm_root.iter() if el.tag.lower().endswith("loc") and el.text]

        for guide_path in doc_guides:
            html_text = guide_path.read_text(encoding="utf-8")
            doc = parse_html_doc(html_text)
            self.assertTrue(doc.title.strip(), f"[F24] Missing <title> in {guide_path.name}")
            meta_props = {m.get("property", "").lower(): m.get("content", "") for m in doc.metas if m.get("property")}
            for prop in ("og:title", "og:description", "og:url"):
                self.assertTrue(meta_props.get(prop), f"[F24] Missing OpenGraph {prop!r} in {guide_path.name}")
            self.assertTrue(
                any(lt.get("rel", "").lower() == "canonical" and lt.get("href") for lt in doc.link_tags),
                f"[F24] Missing <link rel='canonical'> in {guide_path.name}",
            )
            self.assertTrue(
                any(f"guides/{guide_path.name}" in loc for loc in locs),
                f"[F24] docs/sitemap.xml does not list docs/guides/{guide_path.name}",
            )

    def test_t1_mo_02_seo_guides_jsonld_article_faqpage_disclaimer_and_ctas(self) -> None:
        """[F24, Guardrail #5] Each SEO guide has JSON-LD Article + FAQPage (with Q&As), tax disclaimer & CTAs to tools + checkout."""
        assert_file_exists(SEO_GUIDES_DIR, "[F24]")
        guides = sorted(SEO_GUIDES_DIR.glob("*.html"))
        self.assertGreaterEqual(len(guides), 3, "[F24] Expected >=3 SEO guides in marketing/seo_guides/")

        combined_hrefs: list[str] = []
        tax_guides_checked = 0
        for gp in guides:
            txt = gp.read_text(encoding="utf-8")
            doc = parse_html_doc(txt)
            ld_blocks = doc.json_ld_blocks()
            self.assertTrue(ld_blocks, f"[F24] Missing JSON-LD in {gp.name}")
            types, objs = _extract_jsonld_types(ld_blocks)
            self.assertTrue(
                "Article" in types or "TechArticle" in types or "BlogPosting" in types,
                f"[F24] Missing Article JSON-LD schema in {gp.name}; found types={sorted(types)}",
            )
            self.assertIn("FAQPage", types, f"[F24] Missing FAQPage JSON-LD schema in {gp.name}; found types={sorted(types)}")
            faq_nodes = [o for o in objs if o.get("@type") == "FAQPage"]
            self.assertTrue(
                any(isinstance(f.get("mainEntity"), list) and len(f["mainEntity"]) >= 2 for f in faq_nodes),
                f"[F24] FAQPage in {gp.name} must contain >=2 mainEntity Q&A items",
            )

            lower = txt.lower()
            if any(k in lower for k in ("hkd", "thuế", "s1a", "s2a", "pit", "shopee", "tiktok")):
                tax_guides_checked += 1
                self.assertTrue(
                    has_tax_disclaimer(txt),
                    f"[F24/Guardrail #5] Tax/e-commerce guide {gp.name} missing mandatory tax disclaimer",
                )

            hrefs = [a.get("href", "") for a in doc.links]
            combined_hrefs.extend(hrefs)
            self.assertTrue(
                any("tools/" in h for h in hrefs),
                f"[F24] SEO guide {gp.name} missing direct CTA link to free browser tools",
            )
            self.assertTrue(
                any("index.html" in h or DEFAULT_SITE_BASE_URL.rstrip("/") in h for h in hrefs),
                f"[F24] SEO guide {gp.name} missing direct CTA link to storefront / VietQR checkout",
            )

        self.assertGreaterEqual(tax_guides_checked, 2, "[F24] Expected >=2 Vietnam 2026 tax/e-commerce SEO guides")
        for tool_file in ("shopee-hkd-2026.html", "billcraft-lite.html", "scope-estimator.html"):
            self.assertTrue(
                any(tool_file in h for h in combined_hrefs),
                f"[F24] SEO guides collectively must funnel to all 3 free tools; missing {tool_file}",
            )

    def test_t1_mo_03_channel_launch_copy_and_gmail_sales_drafts(self) -> None:
        """[F25] marketing/CHANNEL_LAUNCH_COPY.md & GMAIL_SALES_DRAFTS.md exist and cover required VN & Global channels."""
        channel_copy = assert_file_exists(MARKETING_DIR / "CHANNEL_LAUNCH_COPY.md", "[F25]").read_text(encoding="utf-8")
        gmail_drafts = assert_file_exists(MARKETING_DIR / "GMAIL_SALES_DRAFTS.md", "[F25]").read_text(encoding="utf-8")

        self.assertGreater(len(channel_copy.encode("utf-8")), 2000, "[F25] CHANNEL_LAUNCH_COPY.md too short")
        self.assertGreater(len(gmail_drafts.encode("utf-8")), 800, "[F25] GMAIL_SALES_DRAFTS.md too short")

        ch_lower = channel_copy.lower()
        for ch_kw in ("facebook", "j2team", "voz", "tinhte", "viblo", "reddit", "show hn", "product hunt"):
            self.assertIn(ch_kw, ch_lower, f"[F25] CHANNEL_LAUNCH_COPY.md missing tailored channel {ch_kw!r}")
        self.assertTrue(
            any(k in ch_lower for k in ("twitter", "x/twitter", "x (twitter)", "x thread", "threads")),
            "[F25] CHANNEL_LAUNCH_COPY.md missing X/Twitter/Threads channel copy",
        )
        self.assertIn(DEFAULT_SITE_BASE_URL.rstrip("/"), channel_copy, "[F25] CHANNEL_LAUNCH_COPY.md missing storefront URL")
        self.assertIn(DEFAULT_SITE_BASE_URL.rstrip("/"), gmail_drafts, "[F25] GMAIL_SALES_DRAFTS.md missing storefront URL")

    def test_t1_mo_04_sales_playbook_scripts_objections_vietqr_sop_and_upsell(self) -> None:
        """[F25] marketing/SALES_PLAYBOOK.md covers Zalo/Messenger scripts, objection handling, 1-min VietQR SOP & upsell ladder."""
        playbook = assert_file_exists(MARKETING_DIR / "SALES_PLAYBOOK.md", "[F25]").read_text(encoding="utf-8")
        self.assertGreater(len(playbook.encode("utf-8")), 1500, "[F25] SALES_PLAYBOOK.md too short")
        lower = playbook.lower()

        self.assertTrue("zalo" in lower and ("messenger" in lower or "inbox" in lower), "[F25] Missing Zalo/Messenger scripts")
        self.assertTrue(
            any(k in lower for k in ("objection", "từ chối", "xử lý phản đối", "phản hồi")),
            "[F25] Missing objection-handling scripts",
        )
        self.assertTrue(
            "vietqr" in lower and ("drive" in lower or "giao hàng" in lower or "delivery" in lower),
            "[F25] Missing 1-minute VietQR verification & Drive delivery SOP",
        )
        for tier in ("99", "249", "590", "890"):
            self.assertIn(tier, playbook, f"[F25] SALES_PLAYBOOK.md missing upsell ladder tier {tier}k")

    def test_t1_mo_05_promo_card_generator_and_png_svg_assets(self) -> None:
        """[F25] generate_promo_cards.py uses stdlib-only Python and marketing/assets/ has >=4 valid 1200x630 PNGs + SVGs."""
        gen_path = assert_file_exists(MARKETING_DIR / "generate_promo_cards.py", "[F25]")
        src = gen_path.read_text(encoding="utf-8")
        tree = ast.parse(src, filename=str(gen_path))

        stdlib_names = set(sys.stdlib_module_names)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".")[0]
                    self.assertIn(top, stdlib_names, f"[F25] generate_promo_cards.py imports non-stdlib module {top!r}")
            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                top = node.module.split(".")[0]
                self.assertIn(top, stdlib_names, f"[F25] generate_promo_cards.py imports non-stdlib module {top!r}")

        assert_file_exists(MARKETING_ASSETS_DIR, "[F25]")
        pngs = sorted(MARKETING_ASSETS_DIR.glob("*.png"))
        svgs = sorted(MARKETING_ASSETS_DIR.glob("*.svg"))
        self.assertGreaterEqual(len(pngs), 4, f"[F25] Expected >=4 PNG promo cards in marketing/assets/, found {len(pngs)}")
        self.assertGreaterEqual(len(svgs), 4, f"[F25] Expected >=4 SVG promo cards in marketing/assets/, found {len(svgs)}")

        for png_p in pngs:
            info = parse_png_header(png_p.read_bytes())
            self.assertEqual(
                (info["width"], info["height"]),
                (1200, 630),
                f"[F25] Promo PNG {png_p.name} must be 1200x630, got {info['width']}x{info['height']}",
            )
            self.assertTrue(info["ihdr_crc_valid"] and info["has_idat"] and info["has_iend"])

        for svg_p in svgs:
            root = ET.fromstring(svg_p.read_text(encoding="utf-8"))
            self.assertTrue(root.tag.lower().endswith("svg"), f"[F25] {svg_p.name} root element is not <svg>")

    def test_t1_mo_06_opportunity_radar_and_bounty_candidates_governance(self) -> None:
        """[F26] OPPORTUNITY_RADAR.md & BOUNTY_CANDIDATES.md exist with VN payout checks and pre-approval-before-PR rule."""
        radar = assert_file_exists(OPPORTUNITIES_DIR / "OPPORTUNITY_RADAR.md", "[F26]").read_text(encoding="utf-8")
        bounties = assert_file_exists(OPPORTUNITIES_DIR / "BOUNTY_CANDIDATES.md", "[F26]").read_text(encoding="utf-8")

        self.assertGreater(len(radar.encode("utf-8")), 1000, "[F26] OPPORTUNITY_RADAR.md too short")
        self.assertGreater(len(bounties.encode("utf-8")), 600, "[F26] BOUNTY_CANDIDATES.md too short")
        self.assertIn("https://", radar, "[F26] OPPORTUNITY_RADAR.md must include verified live URLs")

        b_lower = bounties.lower()
        self.assertTrue(
            any(k in b_lower for k in ("vietnam", "vn", "paypal", "wise", "payoneer", "payout")),
            "[F26] BOUNTY_CANDIDATES.md must explicitly evaluate VN payout accessibility",
        )
        self.assertTrue(
            any(k in b_lower for k in ("pre-approval", "approval", "coordinator", "duyệt trước", "xác nhận trước")),
            "[F26] BOUNTY_CANDIDATES.md must state Coordinator pre-approval required BEFORE any external PR",
        )

    def test_t1_mo_07_paid_writing_articles_and_pitch_emails(self) -> None:
        """[F27] opportunities/paid-writing/ has >=2 complete >=1,400-word publish-grade articles + PITCH_EMAILS.md."""
        assert_file_exists(PAID_WRITING_DIR, "[F27]")
        pitches = assert_file_exists(PAID_WRITING_DIR / "PITCH_EMAILS.md", "[F27]").read_text(encoding="utf-8")
        self.assertGreater(len(pitches.encode("utf-8")), 500, "[F27] PITCH_EMAILS.md too short")

        articles = [
            p
            for p in sorted(PAID_WRITING_DIR.glob("*.md"))
            if p.name.upper() not in ("PITCH_EMAILS.MD", "README.MD")
        ]
        self.assertGreaterEqual(
            len(articles),
            2,
            f"[F27] Expected >=2 complete paid-writing articles in {PAID_WRITING_DIR}, found {[p.name for p in articles]}",
        )
        for art in articles:
            wc = _count_words(art.read_text(encoding="utf-8"))
            self.assertGreaterEqual(
                wc,
                1400,
                f"[F27] Paid-writing article {art.name} has only {wc} words (minimum 1,400 required)",
            )

    def test_t1_mo_08_freelance_pitches_and_design_portfolio_offline(self) -> None:
        """[F27] vLance & Global pitch kits exist; DESIGN_MICROSERVICE_PORTFOLIO.html passes node --check and offline browser load."""
        vlance = assert_file_exists(FREELANCE_DIR / "VLANCE_AND_VN_GIG_PITCHES.md", "[F27]").read_text(encoding="utf-8")
        global_p = assert_file_exists(FREELANCE_DIR / "GLOBAL_MICROSERVICE_PITCHES.md", "[F27]").read_text(encoding="utf-8")
        portfolio_path = assert_file_exists(FREELANCE_DIR / "DESIGN_MICROSERVICE_PORTFOLIO.html", "[F27]")

        self.assertGreater(len(vlance.encode("utf-8")), 800, "[F27] VLANCE_AND_VN_GIG_PITCHES.md too short")
        self.assertGreater(len(global_p.encode("utf-8")), 800, "[F27] GLOBAL_MICROSERVICE_PITCHES.md too short")

        port_html = portfolio_path.read_text(encoding="utf-8")
        self.assertGreater(len(port_html.encode("utf-8")), 5000, "[F27] DESIGN_MICROSERVICE_PORTFOLIO.html looks like a stub")
        validate_all_inline_scripts(port_html, label="DESIGN_MICROSERVICE_PORTFOLIO.html")

        with OfflineBrowserSession() as session:
            session.open_file(portfolio_path)
            session.assert_no_page_errors("[F27] DESIGN_MICROSERVICE_PORTFOLIO.html offline load")
            self.assertGreater(len(session.page.locator("body").inner_text().strip()), 100)


if __name__ == "__main__":
    unittest.main()
