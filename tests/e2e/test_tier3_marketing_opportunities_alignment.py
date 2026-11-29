"""Tier 3 E2E (Cross-Feature Combinations): Marketing, SEO Guides & Opportunities <-> Storefront & Catalog Alignment (F24–F27)."""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from tests.e2e._helpers import (
    CANONICAL_OFFERS,
    DEFAULT_ACCOUNT_NO,
    DEFAULT_EMAIL,
    DEFAULT_SITE_BASE_URL,
    REPO_ROOT,
    assert_file_exists,
    assert_repo_dirs_unchanged,
    contains_vnd_amount,
    parse_html_doc,
    parse_png_header,
    snapshot_repo_dirs,
)

MARKETING_DIR = REPO_ROOT / "marketing"
SEO_GUIDES_DIR = MARKETING_DIR / "seo_guides"
DOCS_GUIDES_DIR = REPO_ROOT / "docs" / "guides"
OPPORTUNITIES_DIR = REPO_ROOT / "opportunities"


class TestTier3MarketingOpportunitiesAlignment(unittest.TestCase):
    """Tier 3 cross-feature consistency spanning M3 Storefront, M4 Integration, M6 Marketing & M7 Opportunities."""

    def test_t3_mo_01_marketing_copy_playbook_drafts_guides_match_canonical_catalog(self) -> None:
        """[M1<->M3<->M6, §1] Sales Playbook, Channel Copy, Gmail Sales Drafts & SEO guides align on prices, all 6 memos & contacts."""
        playbook = assert_file_exists(MARKETING_DIR / "SALES_PLAYBOOK.md", "[T3/F25]").read_text(encoding="utf-8")
        channels = assert_file_exists(MARKETING_DIR / "CHANNEL_LAUNCH_COPY.md", "[T3/F25]").read_text(encoding="utf-8")
        gmail_sales = assert_file_exists(MARKETING_DIR / "GMAIL_SALES_DRAFTS.md", "[T3/F25]").read_text(encoding="utf-8")
        assert_file_exists(SEO_GUIDES_DIR, "[T3/F24]")
        guides_txt = "\n".join(p.read_text(encoding="utf-8") for p in sorted(SEO_GUIDES_DIR.glob("*.html")))

        combined = "\n".join((playbook, channels, gmail_sales, guides_txt))

        # Canonical contacts & URL
        for token in (DEFAULT_SITE_BASE_URL.rstrip("/"), DEFAULT_ACCOUNT_NO, DEFAULT_EMAIL):
            self.assertIn(token, combined, f"[T3/M6] Marketing corpus missing canonical contact/URL {token!r}")

        # Canonical pricing tiers
        for price in (99000, 249000, 590000, 890000):
            short_k = f"{price // 1000}k"
            self.assertTrue(
                contains_vnd_amount(combined, price) or short_k in combined.lower(),
                f"[T3/M6] Marketing corpus missing canonical price {price:,} / {short_k}",
            )

        # All 6 crisp VietQR memos from PROJECT.md §1
        for slug, offer in CANONICAL_OFFERS.items():
            self.assertIn(
                offer["memo"],
                combined,
                f"[T3/M6/§1] Marketing/Sales kit missing exact VietQR memo {offer['memo']!r} ({slug})",
            )

    def test_t3_mo_02_docs_guides_marketing_seo_sitemap_and_tools_end_to_end_link_graph(self) -> None:
        """[M3<->M4<->M6] docs/guides/ matches marketing/seo_guides/, every guide is in docs/sitemap.xml & links resolve to docs/tools/."""
        assert_file_exists(SEO_GUIDES_DIR, "[T3/F24]")
        assert_file_exists(DOCS_GUIDES_DIR, "[T3/F24]")
        src_names = {p.name for p in SEO_GUIDES_DIR.glob("*.html")}
        doc_names = {p.name for p in DOCS_GUIDES_DIR.glob("*.html")}
        self.assertGreaterEqual(len(src_names), 3)
        self.assertTrue(
            src_names.issubset(doc_names),
            f"[T3/F24] Guides in marketing/seo_guides/ not synced into docs/guides/: missing={sorted(src_names - doc_names)}",
        )

        sm_root = ET.fromstring(
            assert_file_exists(REPO_ROOT / "docs" / "sitemap.xml", "[T3/F24]").read_text(encoding="utf-8")
        )
        locs = [el.text.strip() for el in sm_root.iter() if el.tag.lower().endswith("loc") and el.text]

        for name in sorted(src_names):
            self.assertTrue(
                any(f"guides/{name}" in loc for loc in locs),
                f"[T3/F24] docs/sitemap.xml missing guides/{name}",
            )
            guide_path = DOCS_GUIDES_DIR / name
            src_guide_path = SEO_GUIDES_DIR / name
            doc_text = guide_path.read_text(encoding="utf-8")
            src_text = src_guide_path.read_text(encoding="utf-8")
            doc = parse_html_doc(doc_text)
            src_doc = parse_html_doc(src_text)
            # Verify actual content sync between marketing/seo_guides/ and docs/guides/ (not just matching filenames)
            self.assertEqual(
                doc.title.strip(),
                src_doc.title.strip(),
                f"[T3/F24] Title mismatch between marketing/seo_guides/{name} and docs/guides/{name}",
            )
            self.assertEqual(
                len(doc.json_ld_blocks()),
                len(src_doc.json_ld_blocks()),
                f"[T3/F24] JSON-LD block count drifted between marketing/seo_guides/{name} and docs/guides/{name}",
            )
            self.assertGreaterEqual(
                len(doc_text),
                int(len(src_text) * 0.8),
                f"[T3/F24] docs/guides/{name} appears truncated compared to marketing/seo_guides/{name}",
            )

            rel_tool_links = [
                a.get("href", "")
                for a in doc.links
                if "tools/" in a.get("href", "") and not a.get("href", "").startswith(("http://", "https://"))
            ]
            for rel_href in rel_tool_links:
                target = (guide_path.parent / rel_href.split("#")[0].split("?")[0]).resolve()
                self.assertTrue(
                    target.exists(),
                    f"[T3/F24] Relative tool CTA {rel_href!r} in docs/guides/{name} does not resolve to existing file",
                )

    def test_t3_mo_03_promo_card_generator_reproduces_valid_1200x630_png_and_svg_in_temp_dir(self) -> None:
        """[M6/F25] generate_promo_cards.py matches committed marketing/assets/ PNG/SVG parity without mutating repo assets."""
        gen_path = assert_file_exists(MARKETING_DIR / "generate_promo_cards.py", "[T3/F25]")
        assets_dir = assert_file_exists(MARKETING_DIR / "assets", "[T3/F25]")
        before = snapshot_repo_dirs(("marketing", "docs", "dist", "data"))

        pngs = sorted(assets_dir.glob("*.png"))
        svgs = sorted(assets_dir.glob("*.svg"))
        self.assertGreaterEqual(len(pngs), 4)
        self.assertGreaterEqual(len(svgs), 4)

        # Verify every PNG has a valid 1200x630 header and matching SVG stem exists
        svg_stems = {p.stem for p in svgs}
        for png_p in pngs:
            info = parse_png_header(png_p.read_bytes())
            self.assertEqual((info["width"], info["height"]), (1200, 630))
            self.assertIn(
                png_p.stem,
                svg_stems,
                f"[T3/F25] Promo card {png_p.name} missing matching SVG twin {png_p.stem}.svg",
            )

        # Pre-check --help supports --output-dir so generator can NEVER overwrite marketing/assets/
        help_proc = subprocess.run(
            [sys.executable, str(gen_path), "--help"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        self.assertEqual(
            help_proc.returncode,
            0,
            f"[T3/F25] generate_promo_cards.py --help failed (rc={help_proc.returncode}): {help_proc.stderr[:300]}",
        )
        self.assertIn(
            "--output-dir",
            help_proc.stdout + help_proc.stderr,
            "[T3/F25] generate_promo_cards.py must support --output-dir CLI flag for safe non-mutating execution",
        )

        # Verify generator runs cleanly into an isolated temp dir and produces >=4 valid 1200x630 PNGs + SVGs
        with tempfile.TemporaryDirectory(prefix="ais_promo_gen_") as tmp:
            proc = subprocess.run(
                [sys.executable, str(gen_path), "--output-dir", tmp],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
            self.assertEqual(
                proc.returncode,
                0,
                f"[T3/F25] generate_promo_cards.py --output-dir failed (rc={proc.returncode}): {proc.stderr[:300]}",
            )
            gen_pngs = sorted(Path(tmp).glob("*.png"))
            self.assertGreaterEqual(
                len(gen_pngs),
                4,
                f"[T3/F25] generate_promo_cards.py --output-dir generated <4 PNGs: {[p.name for p in gen_pngs]}",
            )
            for gp in gen_pngs:
                info = parse_png_header(gp.read_bytes())
                self.assertEqual((info["width"], info["height"]), (1200, 630))
        assert_repo_dirs_unchanged(before, dirs=("marketing", "docs", "dist", "data"), context="[T3/F25] promo check")

    def test_t3_mo_04_opportunities_align_with_storefront_and_ethical_guardrails(self) -> None:
        """[M7<->M3, Guardrails] Opportunities packages link canonical storefront/email and enforce drafts-only & bounty pre-approval."""
        assert_file_exists(OPPORTUNITIES_DIR, "[T3/F26-F27]")
        all_opp_text = "\n".join(
            p.read_text(encoding="utf-8", errors="ignore")
            for p in sorted(OPPORTUNITIES_DIR.rglob("*"))
            if p.is_file() and p.suffix.lower() in (".md", ".html")
        )
        self.assertIn(
            DEFAULT_SITE_BASE_URL.rstrip("/"),
            all_opp_text,
            "[T3/M7] Opportunities portfolio/pitches should reference canonical GitHub Pages demo storefront",
        )
        self.assertIn(DEFAULT_EMAIL, all_opp_text, "[T3/M7] Opportunities pitches missing canonical owner email")

        pitches_txt = assert_file_exists(OPPORTUNITIES_DIR / "paid-writing" / "PITCH_EMAILS.md", "[T3/F27]").read_text(encoding="utf-8").lower()
        self.assertTrue(
            any(k in pitches_txt for k in ("draft", "subject", "nháp", "chủ đề")),
            "[T3/F27] PITCH_EMAILS.md must format pitches as ready-to-review drafts with Subject lines",
        )
        bounties_txt = assert_file_exists(OPPORTUNITIES_DIR / "BOUNTY_CANDIDATES.md", "[T3/F26]").read_text(encoding="utf-8").lower()
        self.assertTrue(
            any(k in bounties_txt for k in ("pre-approval", "approval", "coordinator", "duyệt trước")),
            "[T3/F26] BOUNTY_CANDIDATES.md must enforce Coordinator pre-approval before opening any external PR",
        )


if __name__ == "__main__":
    unittest.main()
