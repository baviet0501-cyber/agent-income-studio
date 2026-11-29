"""Tier 2 E2E (Boundary/Edge/Guardrails): Marketing, SEO Guides & Opportunity Packages Hygiene (F24–F27)."""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

from tests.e2e._helpers import (
    REPO_ROOT,
    assert_file_exists,
    contains_forbidden_holder_name,
    find_broken_relative_links,
    parse_html_doc,
    validate_all_inline_scripts,
)

NEGATION_PREFIX_RE = re.compile(
    r"(?:\b(?:never|not|no|zero|don't|do\s+not|forbid\w*|prohibit\w*|avoid|without)\b|"
    r"(?:không|khong|cấm|cam|tránh|tranh|tuyệt\s+đối\s+không))\s+(?:\S+\s+){0,4}$",
    re.IGNORECASE,
)

MARKETING_DIR = REPO_ROOT / "marketing"
OPPORTUNITIES_DIR = REPO_ROOT / "opportunities"
DOCS_GUIDES_DIR = REPO_ROOT / "docs" / "guides"


def _iter_text_files(base: Path) -> list[Path]:
    assert_file_exists(base, "[F24–F27]")
    exts = {".md", ".html", ".txt", ".py", ".svg", ".json"}
    files = [
        p
        for p in sorted(base.rglob("*"))
        if p.is_file() and p.suffix.lower() in exts and "__pycache__" not in p.parts
    ]
    if not files:
        raise AssertionError(f"[F24–F27] Directory {base} contains no text deliverables")
    return files


class TestTier2MarketingAndOpportunities(unittest.TestCase):
    """Tier 2 boundary, schema, link, and ethical guardrail tests for F24–F27."""

    def test_t2_mo_01_zero_placeholders_in_marketing_and_opportunities(self) -> None:
        """[F24–F27] Zero TODO, TBD, Lorem ipsum, or [INSERT placeholders anywhere under marketing/** or opportunities/**."""
        all_files = _iter_text_files(MARKETING_DIR) + _iter_text_files(OPPORTUNITIES_DIR)
        placeholder_re = re.compile(r"\bTODO\b|\bTBD\b|lorem\s+ipsum|\[INSERT\b", re.IGNORECASE)
        hits: list[str] = []
        for p in all_files:
            txt = p.read_text(encoding="utf-8", errors="ignore")
            m = placeholder_re.search(txt)
            if m:
                hits.append(f"{p.relative_to(REPO_ROOT)}: matched {m.group(0)!r}")
        self.assertEqual(hits, [], f"[F24–F27] Unfinished placeholder text detected: {hits}")

    def test_t2_mo_02_zero_fabricated_revenue_fake_testimonials_or_unverified_holder_names(self) -> None:
        """[Guardrail #1 & Ethical] Zero fabricated revenue, fake testimonials, or unverified MB Bank holder names in marketing/** & opportunities/**."""
        all_files = _iter_text_files(MARKETING_DIR) + _iter_text_files(OPPORTUNITIES_DIR)
        forbidden_claims = (
            "100% guaranteed income",
            "cam kết làm giàu",
            "đã kiếm được 50 triệu",
            "verified 1,000+ buyers",
            "10,000+ happy customers",
            "hơn 10.000 khách hàng đã mua",
        )
        hits: list[str] = []
        for p in all_files:
            txt = p.read_text(encoding="utf-8", errors="ignore")
            lower = txt.lower()
            bad_hit = contains_forbidden_holder_name(txt)
            if bad_hit:
                hits.append(f"{p.relative_to(REPO_ROOT)}: unverified holder {bad_hit!r}")
            for claim in forbidden_claims:
                for m in re.finditer(re.escape(claim), lower):
                    prefix = lower[max(0, m.start() - 60) : m.start()]
                    if not NEGATION_PREFIX_RE.search(prefix):
                        hits.append(f"{p.relative_to(REPO_ROOT)}: forbidden claim {claim!r}")
        self.assertEqual(hits, [], f"[Guardrail #1/Ethical] Violations in marketing/opportunities: {hits}")

    def test_t2_mo_03_zero_cold_spam_or_captcha_bypass_instructions(self) -> None:
        """[Ethical Guardrail] Zero cold-spam email blasts, fake accounts, or CAPTCHA/anti-bot bypass instructions."""
        all_files = _iter_text_files(MARKETING_DIR) + _iter_text_files(OPPORTUNITIES_DIR)
        forbidden_re = re.compile(
            r"bypass\s+captcha|solve\s+captcha\s+automatically|2captcha|anticaptcha|"
            r"scrape\s+emails\s+and\s+(?:spam|blast)|mass\s+cold\s+email\s+blast|"
            r"create\s+fake\s+accounts",
            re.IGNORECASE,
        )
        hits: list[str] = []
        for p in all_files:
            txt = p.read_text(encoding="utf-8", errors="ignore")
            for m in forbidden_re.finditer(txt):
                prefix = txt[max(0, m.start() - 60) : m.start()]
                if not NEGATION_PREFIX_RE.search(prefix):
                    hits.append(f"{p.relative_to(REPO_ROOT)}: {m.group(0)!r}")
        self.assertEqual(hits, [], f"[Ethical Guardrail] Forbidden spam/CAPTCHA-bypass guidance: {hits}")

    def test_t2_mo_04_seo_guides_and_portfolio_valid_js_and_zero_broken_relative_links(self) -> None:
        """[F24, F27] All HTML files in docs/guides/, marketing/seo_guides/ & DESIGN_MICROSERVICE_PORTFOLIO.html pass node --check & link checks."""
        assert_file_exists(DOCS_GUIDES_DIR, "[F24]")
        doc_guides = sorted(DOCS_GUIDES_DIR.glob("*.html"))
        self.assertGreaterEqual(len(doc_guides), 3, "[F24] Expected >=3 guides in docs/guides/")
        for gp in doc_guides:
            txt = gp.read_text(encoding="utf-8")
            validate_all_inline_scripts(txt, label=f"docs/guides/{gp.name}")
            broken = find_broken_relative_links(gp, REPO_ROOT / "docs")
            self.assertEqual(broken, [], f"[F24] Broken relative links in docs/guides/{gp.name}: {broken}")

        src_guides_dir = assert_file_exists(MARKETING_DIR / "seo_guides", "[F24]")
        for gp in sorted(src_guides_dir.glob("*.html")):
            validate_all_inline_scripts(gp.read_text(encoding="utf-8"), label=f"marketing/seo_guides/{gp.name}")

        portfolio = assert_file_exists(
            OPPORTUNITIES_DIR / "freelance-pitches" / "DESIGN_MICROSERVICE_PORTFOLIO.html", "[F27]"
        )
        validate_all_inline_scripts(portfolio.read_text(encoding="utf-8"), label="DESIGN_MICROSERVICE_PORTFOLIO.html")
        broken_port = find_broken_relative_links(portfolio, portfolio.parent)
        self.assertEqual(broken_port, [], f"[F27] Broken relative links in DESIGN_MICROSERVICE_PORTFOLIO.html: {broken_port}")

    def test_t2_mo_05_seo_guides_jsonld_article_and_faqpage_schema_strict_validation(self) -> None:
        """[F24] Strict structural validation of Article (headline/author) and FAQPage (Question + acceptedAnswer.text) JSON-LD."""
        assert_file_exists(DOCS_GUIDES_DIR, "[F24]")
        doc_guides = sorted(DOCS_GUIDES_DIR.glob("*.html"))
        self.assertGreaterEqual(len(doc_guides), 3)

        for gp in doc_guides:
            doc = parse_html_doc(gp.read_text(encoding="utf-8"))
            blocks = doc.json_ld_blocks()
            self.assertTrue(blocks, f"[F24] Missing JSON-LD blocks in docs/guides/{gp.name}")

            articles: list[dict] = []
            faqs: list[dict] = []

            def _collect(node):
                if isinstance(node, dict):
                    t = node.get("@type")
                    t_list = [t] if isinstance(t, str) else (t if isinstance(t, list) else [])
                    if any(x in ("Article", "TechArticle", "BlogPosting") for x in t_list):
                        articles.append(node)
                    if "FAQPage" in t_list:
                        faqs.append(node)
                    for v in node.values():
                        _collect(v)
                elif isinstance(node, list):
                    for item in node:
                        _collect(item)

            for raw in blocks:
                _collect(json.loads(raw))

            self.assertTrue(articles, f"[F24] Missing Article object in {gp.name}")
            for art in articles:
                self.assertTrue(str(art.get("headline", "")).strip(), f"[F24] Article missing headline in {gp.name}")
                self.assertTrue(
                    art.get("author") or art.get("publisher"),
                    f"[F24] Article missing author/publisher in {gp.name}",
                )

            self.assertTrue(faqs, f"[F24] Missing FAQPage object in {gp.name}")
            for faq in faqs:
                entities = faq.get("mainEntity")
                self.assertIsInstance(entities, list, f"[F24] FAQPage mainEntity must be list in {gp.name}")
                self.assertGreaterEqual(len(entities), 2, f"[F24] FAQPage needs >=2 Questions in {gp.name}")
                for q in entities:
                    self.assertEqual(q.get("@type"), "Question", f"[F24] Non-Question in FAQPage mainEntity of {gp.name}")
                    self.assertTrue(str(q.get("name", "")).strip(), f"[F24] Empty Question name in {gp.name}")
                    ans = q.get("acceptedAnswer") or {}
                    self.assertEqual(ans.get("@type"), "Answer", f"[F24] Missing Answer @type in {gp.name}")
                    self.assertTrue(str(ans.get("text", "")).strip(), f"[F24] Empty Answer text in {gp.name}")

    def test_t2_mo_06_paid_writing_articles_1400_word_boundary_and_structure(self) -> None:
        """[F27] Every paid-writing article meets >=1,400 words boundary, has >=3 '##' sections, and real code/examples."""
        pw_dir = assert_file_exists(OPPORTUNITIES_DIR / "paid-writing", "[F27]")
        articles = [
            p
            for p in sorted(pw_dir.glob("*.md"))
            if p.name.upper() not in ("PITCH_EMAILS.MD", "README.MD")
        ]
        self.assertGreaterEqual(len(articles), 2, f"[F27] Need >=2 paid-writing articles in {pw_dir}")

        for art in articles:
            text = art.read_text(encoding="utf-8")
            words = [w for w in text.split() if any(ch.isalnum() for ch in w)]
            self.assertGreaterEqual(
                len(words),
                1400,
                f"[F27] Article {art.name} below 1,400-word boundary ({len(words)} words)",
            )
            h2_count = len(re.findall(r"^##\s+\S+", text, re.MULTILINE))
            self.assertGreaterEqual(
                h2_count,
                3,
                f"[F27] Article {art.name} lacks structured depth (<3 '##' headings, found {h2_count})",
            )
            self.assertTrue(
                "```" in text or "example" in text.lower() or "ví dụ" in text.lower(),
                f"[F27] Article {art.name} missing concrete code blocks or worked examples",
            )


if __name__ == "__main__":
    unittest.main()
