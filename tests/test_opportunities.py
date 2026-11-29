"""Comprehensive unit tests for Milestone 7 Opportunity Hunter deliverables (F26-F27)."""

from __future__ import annotations

import ast
import html.parser
import json
import re
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OPP_DIR = PROJECT_ROOT / "opportunities"

HTML5_VOID_ELEMENTS = frozenset(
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
STRUCTURAL_TAGS = frozenset(
    {"html", "head", "body", "main", "section", "header", "footer", "nav", "div", "script", "style"}
)


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _list_paid_writing_articles() -> list[Path]:
    pw_dir = OPP_DIR / "paid-writing"
    if not pw_dir.exists():
        return []
    return sorted(
        p
        for p in pw_dir.glob("*.md")
        if p.name not in {"PITCH_EMAILS.md", "README.md"}
    )


def _list_all_opportunity_files() -> list[Path]:
    if not OPP_DIR.exists():
        return []
    return sorted(p for p in OPP_DIR.rglob("*") if p.is_file())


def _extract_fenced_blocks(md_text: str) -> tuple[list[tuple[str, str]], bool]:
    """Parse triple-backtick fenced blocks (including indented fences inside lists)."""
    blocks: list[tuple[str, str]] = []
    in_fence = False
    fence_marker = "```"
    current_lang = ""
    current_lines: list[str] = []

    for line in md_text.splitlines():
        stripped = line.lstrip()
        if not in_fence:
            m = re.match(r"^(`{3,})([A-Za-z0-9_+-]*)\s*$", stripped)
            if m:
                in_fence = True
                fence_marker = m.group(1)
                current_lang = m.group(2).lower()
                current_lines = []
        else:
            if re.match(r"^" + re.escape(fence_marker) + r"`*\s*$", stripped):
                blocks.append((current_lang, "\n".join(current_lines)))
                in_fence = False
                current_lang = ""
                current_lines = []
            else:
                current_lines.append(line)

    return blocks, (not in_fence)


def _strip_fenced_blocks(md_text: str) -> str:
    """Remove triple-backtick fenced code blocks while preserving prose/tables."""
    out: list[str] = []
    in_fence = False
    fence_marker = "```"
    for line in md_text.splitlines():
        stripped = line.lstrip()
        if not in_fence:
            m = re.match(r"^(`{3,})([A-Za-z0-9_+-]*)\s*$", stripped)
            if m:
                in_fence = True
                fence_marker = m.group(1)
            else:
                out.append(line)
        else:
            if re.match(r"^" + re.escape(fence_marker) + r"`*\s*$", stripped):
                in_fence = False
    return "\n".join(out)


def _count_words(md_text: str) -> int:
    return len(re.findall(r"[A-Za-z0-9À-ỹ_'-]+", md_text))


def _validate_js_with_node(js_code: str, label: str) -> None:
    is_esm = bool(re.search(r"^\s*(?:import|export)\s+", js_code, flags=re.MULTILINE))
    ext = ".mjs" if is_esm else ".js"
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_file = Path(tmpdir) / f"snippet{ext}"
        tmp_file.write_text(js_code, encoding="utf-8")
        proc = subprocess.run(
            ["node", "--check", str(tmp_file)],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        if proc.returncode != 0:
            raise AssertionError(
                f"JavaScript syntax check failed for {label}:\n{proc.stderr or proc.stdout}"
            )


def _extract_js_function(js_code: str, func_name: str) -> str | None:
    """Extract a full JS function declaration using matched closing-brace indentation."""
    pattern = re.compile(
        rf"(?m)^(?P<indent>[ \t]*)(?:export\s+)?function\s+{re.escape(func_name)}\s*\([^)]*\)\s*\{{[\s\S]*?\n(?P=indent)\}}"
    )
    m = pattern.search(js_code)
    return m.group(0) if m else None


class _HTMLStructureValidator(html.parser.HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self.stack: list[str] = []
        self.mismatches: list[str] = []
        self.has_title = False
        self.has_viewport = False
        self.external_scripts: list[str] = []
        self.external_stylesheets: list[str] = []
        self.external_images: list[str] = []
        self.inline_scripts: list[str] = []
        self.inline_styles: list[str] = []
        self.style_attrs: list[str] = []
        self.visible_text_chunks: list[str] = []
        self.role_group_classes: list[str] = []
        self.hrefs: list[str] = []
        self.srcs: list[str] = []
        self._in_script = False
        self._script_is_js = True
        self._script_buf: list[str] = []
        self._in_style = False
        self._style_buf: list[str] = []
        self._in_title = False
        self._title_buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}

        if "href" in attr_map:
            self.hrefs.append(attr_map["href"])
        if "src" in attr_map:
            self.srcs.append(attr_map["src"])
        if "style" in attr_map:
            self.style_attrs.append(attr_map["style"])
        if attr_map.get("role", "").strip().lower() == "group":
            self.role_group_classes.append(attr_map.get("class", ""))

        if t == "meta" and attr_map.get("name", "").lower() == "viewport":
            self.has_viewport = True
        elif t == "img":
            src = attr_map.get("src", "")
            if src.startswith(("http://", "https://", "//")):
                self.external_images.append(src)
        elif t == "link":
            rel = attr_map.get("rel", "").lower()
            href = attr_map.get("href", "")
            if "stylesheet" in rel and href.startswith(("http://", "https://", "//")):
                self.external_stylesheets.append(href)
        elif t == "script":
            src = attr_map.get("src", "")
            stype = attr_map.get("type", "").strip().lower()
            if src.startswith(("http://", "https://", "//")):
                self.external_scripts.append(src)
            self._in_script = True
            self._script_is_js = stype in {"", "text/javascript", "application/javascript", "module"}
            self._script_buf = []
        elif t == "style":
            self._in_style = True
            self._style_buf = []
        elif t == "title":
            self._in_title = True
            self._title_buf = []

        if t not in HTML5_VOID_ELEMENTS:
            self.stack.append(t)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        if "href" in attr_map:
            self.hrefs.append(attr_map["href"])
        if "src" in attr_map:
            self.srcs.append(attr_map["src"])
        if "style" in attr_map:
            self.style_attrs.append(attr_map["style"])
        if attr_map.get("role", "").strip().lower() == "group":
            self.role_group_classes.append(attr_map.get("class", ""))
        if t == "meta" and attr_map.get("name", "").lower() == "viewport":
            self.has_viewport = True
        elif t == "img":
            src = attr_map.get("src", "")
            if src.startswith(("http://", "https://", "//")):
                self.external_images.append(src)
        elif t == "link":
            rel = attr_map.get("rel", "").lower()
            href = attr_map.get("href", "")
            if "stylesheet" in rel and href.startswith(("http://", "https://", "//")):
                self.external_stylesheets.append(href)

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t == "script" and self._in_script:
            code = "".join(self._script_buf).strip()
            if code and self._script_is_js:
                self.inline_scripts.append(code)
            self._in_script = False
            self._script_buf = []
        elif t == "style" and self._in_style:
            css = "".join(self._style_buf).strip()
            if css:
                self.inline_styles.append(css)
            self._in_style = False
            self._style_buf = []
        elif t == "title" and self._in_title:
            if "".join(self._title_buf).strip():
                self.has_title = True
            self._in_title = False
            self._title_buf = []

        if t in HTML5_VOID_ELEMENTS:
            return
        if self.stack and self.stack[-1] == t:
            self.stack.pop()
        elif t in self.stack:
            while self.stack and self.stack[-1] != t:
                popped = self.stack.pop()
                if popped in STRUCTURAL_TAGS:
                    self.mismatches.append(f"Unclosed <{popped}> before </{t}>")
            if self.stack:
                self.stack.pop()
        else:
            self.mismatches.append(f"Unexpected closing tag </{t}>")

    def handle_data(self, data: str) -> None:
        if self._in_script:
            self._script_buf.append(data)
        elif self._in_style:
            self._style_buf.append(data)
        else:
            self.visible_text_chunks.append(data)
        if self._in_title:
            self._title_buf.append(data)


class OpportunitiesDeliverablesTestCase(unittest.TestCase):
    """T1-T11 verification suite for Milestone 7 Opportunity Hunter deliverables."""

    def test_required_files_exist_and_non_empty(self) -> None:
        """T1: All 6 fixed owned deliverables and >=2 paid writing articles exist and are non-empty."""
        required_files = [
            OPP_DIR / "OPPORTUNITY_RADAR.md",
            OPP_DIR / "BOUNTY_CANDIDATES.md",
            OPP_DIR / "paid-writing" / "PITCH_EMAILS.md",
            OPP_DIR / "freelance-pitches" / "VLANCE_AND_VN_GIG_PITCHES.md",
            OPP_DIR / "freelance-pitches" / "DESIGN_MICROSERVICE_PORTFOLIO.html",
            OPP_DIR / "freelance-pitches" / "GLOBAL_MICROSERVICE_PITCHES.md",
        ]
        for path in required_files:
            self.assertTrue(path.is_file(), f"Missing required file: {path}")
            self.assertGreater(path.stat().st_size, 200, f"File unexpectedly tiny: {path}")

        articles = _list_paid_writing_articles()
        self.assertGreaterEqual(
            len(articles),
            2,
            f"Expected >= 2 paid writing articles in opportunities/paid-writing/, found {len(articles)}",
        )
        for art in articles:
            self.assertGreater(art.stat().st_size, 200, f"Article unexpectedly tiny: {art}")

    def test_opportunity_radar_tracks_date_and_ranked_table(self) -> None:
        """T2: OPPORTUNITY_RADAR.md has live date, Tracks A-D, ranked table, URLs, and VN rails."""
        text = _read_text(OPP_DIR / "OPPORTUNITY_RADAR.md")

        self.assertIn("2026-11-29", text)
        for track in ("Track A", "Track B", "Track C", "Track D"):
            self.assertIn(track, text, f"Missing {track} in OPPORTUNITY_RADAR.md")

        self.assertRegex(text, r"(?i)paid\s+technical\s+writing|paid\s+writing")
        self.assertRegex(text, r"(?i)vlance\.vn")
        self.assertRegex(text, r"(?i)micro-?service")
        self.assertIn("BOUNTY_CANDIDATES.md", text)

        # Ranked table header with required columns
        table_header_pattern = re.compile(
            r"\|[^\n]*Cash Speed[^\n]*Expected Payout[^\n]*VN Payout Feasibility[^\n]*Competition[^\n]*Action Link[^\n]*\|",
            re.IGNORECASE,
        )
        self.assertRegex(text, table_header_pattern)

        urls = re.findall(r"https://[^\s)>\]]+", text)
        self.assertGreaterEqual(len(set(urls)), 6, "Expected >= 6 distinct live https:// URLs")

        self.assertRegex(text, r"\bOPEN\b")
        self.assertRegex(text, r"\bPAUSED\b|\bCLOSED\b")
        self.assertIn("PayPal", text)
        self.assertRegex(text, r"\bWise\b|\bPayoneer\b")
        self.assertIn("VietQR", text)

        # Canonical PROJECT.md constants
        for contract_const in (
            "25,850",
            "2026-12-05",
            "$100",
            "AIS COMBO2026",
            "AIS SETUP590",
            "AIS SETUP890",
            "0343814123",
        ):
            self.assertIn(
                contract_const,
                text,
                f"Missing canonical PROJECT.md constant '{contract_const}' in OPPORTUNITY_RADAR.md",
            )

    def test_bounty_candidates_guardrail_audit_and_honesty(self) -> None:
        """T3: BOUNTY_CANDIDATES.md enforces pre-approval gate, audits 4+ platforms, and provides gh watch commands."""
        text = _read_text(OPP_DIR / "BOUNTY_CANDIDATES.md")

        self.assertIn("2026-11-29", text)
        self.assertRegex(text, r"(?i)pre-?approval|coordinator")
        self.assertRegex(text, r"(?i)(?:do not|never)[^\n]*(?:fork|pull request|\bpr\b)")

        for platform in ("BountyHub", "Opire", "Algora"):
            self.assertIn(platform, text, f"Missing audited platform {platform}")
        self.assertRegex(text, r"(?i)\bHHS\b|simpler-grants-gov")
        self.assertRegex(text, r"(?i)US citizens")

        gh_issue_urls = set(re.findall(r"https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/issues/\d+", text))
        self.assertGreaterEqual(len(gh_issue_urls), 8, "Expected >= 8 verified GitHub issue URLs in audit table")
        self.assertRegex(text, r"\bREJECT\b|\bPASS\b")
        self.assertIn("gh search issues", text)

        # Must not falsely claim external PRs were opened
        self.assertNotRegex(text, r"(?i)opened\s+\d+\s+external\s+pr|submitted\s+pr\s+#\d+")

    def test_paid_writing_articles_depth_words_and_runnable_code(self) -> None:
        """T4: >=2 articles, >=1,400 words each, balanced fences, valid Python/JS/JSON syntax."""
        articles = _list_paid_writing_articles()
        self.assertGreaterEqual(len(articles), 2)

        for art in articles:
            text = _read_text(art)
            word_count = _count_words(text)
            self.assertGreaterEqual(
                word_count,
                1400,
                f"{art.name} has only {word_count} words (must be >= 1400)",
            )

            headings = re.findall(r"^#{1,3}\s+\S+", text, flags=re.MULTILINE)
            self.assertGreaterEqual(len(headings), 4, f"{art.name} needs >= 4 headings")

            blocks, is_balanced = _extract_fenced_blocks(text)
            self.assertTrue(is_balanced, f"Unbalanced code fences in {art.name}")
            self.assertGreaterEqual(len(blocks), 2, f"{art.name} needs >= 2 fenced code blocks")

            syntax_checked_blocks = 0
            for idx, (lang, code) in enumerate(blocks):
                if lang in {"python", "py"}:
                    syntax_checked_blocks += 1
                    try:
                        ast.parse(textwrap.dedent(code))
                    except SyntaxError as exc:
                        self.fail(f"Python SyntaxError in {art.name} block #{idx + 1}: {exc}")
                elif lang in {"javascript", "js"}:
                    syntax_checked_blocks += 1
                    _validate_js_with_node(code, f"{art.name} JS block #{idx + 1}")
                elif lang == "json":
                    try:
                        json.loads(code)
                    except json.JSONDecodeError as exc:
                        self.fail(f"Invalid JSON in {art.name} block #{idx + 1}: {exc}")

            self.assertGreaterEqual(
                syntax_checked_blocks,
                1,
                f"{art.name} must contain >= 1 syntax-verified Python or JavaScript code block",
            )

            if art.name == "article_01_print_css_offline_qr.md":
                self.assertRegex(
                    text,
                    r"function\s+escapeXmlAttr\s*\(",
                    "article_01 must define escapeXmlAttr() for safe SVG attribute interpolation",
                )
                js_blocks_joined = "\n".join(code for lang, code in blocks if lang in {"javascript", "js"})
                render_body = _extract_js_function(js_blocks_joined, "renderCrispQrSvg")
                self.assertIsNotNone(render_body, "Missing renderCrispQrSvg() in article_01")
                self.assertIn(
                    "escapeXmlAttr(",
                    render_body or "",
                    "renderCrispQrSvg() in article_01 must escape interpolated SVG attributes via escapeXmlAttr()",
                )

            self.assertRegex(
                text,
                r"(?i)Target Publication|CSS-Tricks|Vultr Creator Program|Smashing Magazine|Simple Talk|Civo|SigNoz",
                f"{art.name} must explicitly identify its target open publication",
            )

    def test_paid_writing_pitch_emails_completeness_and_draft_guardrail(self) -> None:
        """T5: PITCH_EMAILS.md has >=2 subjects, live storefront/repo URLs, draft guardrail, and owner email."""
        text = _read_text(OPP_DIR / "paid-writing" / "PITCH_EMAILS.md")

        subjects = re.findall(r"(?i)\*{0,2}Subject:\*{0,2}\s+\S+", text)
        self.assertGreaterEqual(len(subjects), 2, "Expected >= 2 pitch email Subject lines")

        self.assertIn("https://baviet0501-cyber.github.io/agent-income-studio/", text)
        self.assertIn("https://github.com/baviet0501-cyber/agent-income-studio", text)
        self.assertIn("baviet0502@gmail.com", text)
        self.assertRegex(text, r"(?i)gmail\s+draft")
        self.assertRegex(text, r"(?i)never\s+auto-?send|never[^\n]*send[^\n]*automated")

    def test_vlance_and_vn_gig_pitches_four_proposals_and_links(self) -> None:
        """T6: VLANCE_AND_VN_GIG_PITCHES.md covers all 4 VN niches, live links, contact, and tax disclaimer."""
        text = _read_text(OPP_DIR / "freelance-pitches" / "VLANCE_AND_VN_GIG_PITCHES.md")

        proposals = re.findall(r"^##\s+Mẫu Chào Giá\s+\d+", text, flags=re.MULTILINE)
        self.assertGreaterEqual(len(proposals), 4, "Expected >= 4 numbered Vietnamese proposals")

        self.assertRegex(text, r"(?is)Google Sheets.*(?:HKD|Excel)")
        self.assertRegex(text, r"(?is)Apps Script.*(?:PDF|Gmail)")
        self.assertRegex(text, r"(?is)Landing [Pp]age.*VietQR")
        self.assertRegex(text, r"(?is)(?:Web [Aa]pp|offline).*(?:lợi nhuận|tính giá)")

        self.assertIn("https://baviet0501-cyber.github.io/agent-income-studio/", text)
        self.assertIn("DESIGN_MICROSERVICE_PORTFOLIO.html", text)
        self.assertRegex(text, r"0343814123|baviet0502@gmail\.com")
        self.assertIn("thuedientu.gdt.gov.vn", text)
        self.assertRegex(text, r"(?i)eTax Mobile")

        # Anti-ban compliance: ALL 4 on-platform bid boxes AND both Gói Dịch Vụ templates must leak 0 contacts
        on_platform_bids = re.findall(
            r"###\s+`?\[Bản dán vào ô Chào giá vLance / Fastlance — KHÔNG kèm SĐT/Email\]`?\n([\s\S]*?)(?=\n###\s+|\n---\n|\Z)",
            text,
        )
        self.assertEqual(
            len(on_platform_bids),
            4,
            f"Expected 4 on-platform vLance/Fastlance bid blocks, found {len(on_platform_bids)}",
        )
        service_packages = re.findall(
            r"###\s+Gói Dịch Vụ\s+[A-Z][^\n]*\n([\s\S]*?)(?=\n###\s+|\n##\s+|\Z)",
            text,
        )
        self.assertGreaterEqual(
            len(service_packages),
            2,
            f"Expected >= 2 Gói Dịch Vụ platform templates, found {len(service_packages)}",
        )
        leaked_contacts = ("0343814123", "baviet0502@gmail.com", "zalo.me")
        for idx, block in enumerate(on_platform_bids, start=1):
            for secret in leaked_contacts:
                self.assertNotIn(
                    secret,
                    block.lower(),
                    f"Contact '{secret}' leaked inside on-platform vLance bid block #{idx}",
                )
        for idx, block in enumerate(service_packages, start=1):
            for secret in leaked_contacts:
                self.assertNotIn(
                    secret,
                    block.lower(),
                    f"Contact '{secret}' leaked inside Gói Dịch Vụ platform template #{idx}",
                )

    def test_global_microservice_pitches_packages_and_pricing(self) -> None:
        """T7: GLOBAL_MICROSERVICE_PITCHES.md has >=3 fixed-scope packages, $29-$99 pricing, and live links."""
        text = _read_text(OPP_DIR / "freelance-pitches" / "GLOBAL_MICROSERVICE_PITCHES.md")

        self.assertRegex(text, r"(?i)local-?first|single-?file")
        self.assertRegex(text, r"(?i)GitHub Actions.*Pages|Pages.*GitHub Actions")
        self.assertRegex(text, r"(?i)Apps Script.*PDF|PDF.*Drive")

        usd_matches = [int(m) for m in re.findall(r"\$(\d+)", text)]
        in_range = [v for v in usd_matches if 29 <= v <= 99]
        self.assertGreaterEqual(len(in_range), 3, "Expected >= 3 USD prices within the $29-$99 range")

        self.assertIn("https://github.com/baviet0501-cyber/agent-income-studio", text)
        self.assertIn("https://baviet0501-cyber.github.io/agent-income-studio/", text)
        self.assertIn("baviet0502@gmail.com", text)
        self.assertNotRegex(text, r'href=["\']#["\']')

    def test_design_microservice_portfolio_html_js_mockups_and_offline_safety(self) -> None:
        """T8: DESIGN_MICROSERVICE_PORTFOLIO.html is valid offline HTML5 with node-checked JS & 3 interactive mockups."""
        html_path = OPP_DIR / "freelance-pitches" / "DESIGN_MICROSERVICE_PORTFOLIO.html"
        raw = _read_text(html_path)

        self.assertTrue(raw.lstrip().lower().startswith("<!doctype html>"), "Missing <!DOCTYPE html>")

        parser = _HTMLStructureValidator()
        parser.feed(raw)
        parser.close()

        self.assertTrue(parser.has_title, "Missing non-empty <title>")
        self.assertTrue(parser.has_viewport, 'Missing <meta name="viewport">')
        self.assertEqual(parser.mismatches, [], f"HTML tag mismatches: {parser.mismatches}")
        unclosed_structural = [t for t in parser.stack if t in STRUCTURAL_TAGS]
        self.assertEqual(unclosed_structural, [], f"Unclosed structural HTML tags: {unclosed_structural}")

        self.assertEqual(
            parser.external_scripts,
            [],
            f"External CDN <script> not allowed in standalone offline showcase: {parser.external_scripts}",
        )
        self.assertEqual(
            parser.external_stylesheets,
            [],
            f"External CDN stylesheet not allowed in standalone offline showcase: {parser.external_stylesheets}",
        )
        self.assertEqual(
            parser.external_images,
            [],
            f"External <img src='http...'> not allowed in standalone offline showcase: {parser.external_images}",
        )

        combined_css = "\n".join(parser.inline_styles)
        all_css_and_inline = combined_css + "\n" + "\n".join(parser.style_attrs)
        self.assertNotRegex(
            all_css_and_inline,
            r"(?i)@import\b",
            "External CSS @import not allowed in standalone offline showcase",
        )
        self.assertNotRegex(
            all_css_and_inline,
            r"(?i)url\(\s*['\"]?(?:https?:|//)",
            "External CSS url(http...) not allowed in standalone offline showcase",
        )

        # Zero literal Markdown backticks in rendered HTML text nodes (outside <script> and <style>)
        visible_text = "".join(parser.visible_text_chunks)
        self.assertNotIn(
            "`",
            visible_text,
            "Literal Markdown backtick found in rendered HTML text nodes of DESIGN_MICROSERVICE_PORTFOLIO.html",
        )

        self.assertGreaterEqual(len(parser.inline_scripts), 1, "Expected >= 1 inline <script> block")
        for idx, js_code in enumerate(parser.inline_scripts):
            _validate_js_with_node(js_code, f"DESIGN_MICROSERVICE_PORTFOLIO.html <script> #{idx + 1}")
        combined_js = "\n".join(parser.inline_scripts)

        # Verify all 3 interactive mockups and interactive controls
        for mid in ("mockup-1", "mockup-2", "mockup-3"):
            self.assertIn(f'id="{mid}"', raw, f"Missing #{mid} section")
        self.assertIn("VietQR", raw)
        self.assertRegex(raw, r"\bA4\b")
        self.assertIn("Google Sheets", raw)
        self.assertIn("addEventListener", raw)
        self.assertIn("<button", raw)
        self.assertIn("<input", raw)

        # Bilingual setLang re-renders dynamic mockups
        set_lang_body = _extract_js_function(combined_js, "setLang")
        self.assertIsNotNone(set_lang_body, "Missing setLang() function")
        self.assertIn("renderMockup1(", set_lang_body or "", "setLang() must re-render Mockup 1")
        self.assertIn("renderMockup3(", set_lang_body or "", "setLang() must re-render Mockup 3")

        # file:// clipboard fallbackCopy uses textarea + execCommand and is invoked in BOTH .catch() and else
        fallback_body = _extract_js_function(combined_js, "fallbackCopy")
        self.assertIsNotNone(fallback_body, "Missing fallbackCopy() helper")
        self.assertIn("textarea", fallback_body or "", "fallbackCopy() must create a textarea element")
        self.assertIn("execCommand", fallback_body or "", "fallbackCopy() must invoke document.execCommand('copy')")
        self.assertRegex(
            combined_js,
            r"\.catch\s*\(\s*function\s*\(\s*\)\s*\{\s*fallbackCopy\s*\(",
            "navigator.clipboard.writeText().catch() must invoke fallbackCopy()",
        )
        self.assertRegex(
            combined_js,
            r"\}\s*else\s*\{\s*fallbackCopy\s*\(",
            "Clipboard else branch must invoke fallbackCopy()",
        )

        # Demo QR clarity, ISO q=4 quiet zone, and full XML escaping in buildDeterministicQrSvg
        qr_captions = re.findall(r'<div class="qr-caption"[^>]*>([\s\S]*?)</div>', raw)
        self.assertGreaterEqual(len(qr_captions), 2, "Expected explicit Demo QR captions on Mockup 1 and Mockup 2")
        for cap in qr_captions:
            self.assertRegex(cap, r"(?i)Demo|UI Preview|Minh Họa")
        qr_fn_body = _extract_js_function(combined_js, "buildDeterministicQrSvg")
        self.assertIsNotNone(qr_fn_body, "Missing buildDeterministicQrSvg()")
        self.assertRegex(qr_fn_body or "", r"\bvar\s+q\s*=\s*4\s*;", "buildDeterministicQrSvg must use ISO 4-module quiet zone q = 4")
        self.assertIn("escapeXmlAttr(", qr_fn_body or "", "buildDeterministicQrSvg must escape XML attributes via escapeXmlAttr()")
        esc_fn_body = _extract_js_function(combined_js, "escapeXmlAttr")
        self.assertIsNotNone(esc_fn_body, "Missing escapeXmlAttr() helper in portfolio JS")
        for entity in ("&amp;", "&lt;", "&gt;", "&quot;"):
            self.assertIn(entity, esc_fn_body or "", f"escapeXmlAttr() must escape {entity}")

        # ARIA role="group" on interactive toggle rows + :focus-visible in <style>
        toggle_groups = [
            cls for cls in parser.role_group_classes
            if any(token in cls.split() for token in ("swatch-row", "pill-row"))
        ]
        self.assertGreaterEqual(
            len(toggle_groups),
            4,
            f"Expected role='group' on all 4 .swatch-row / .pill-row toggle rows, found {len(toggle_groups)}",
        )
        self.assertIn(":focus-visible", combined_css, "Missing :focus-visible styling in <style>")

        # PROJECT.md Section 5 calculation constants + accurate Mockup 3 KPI #3 label (no erroneous '/ Đơn')
        for calc_const in ("25850", "0.015", "S1a-HKD", "S2a-HKD", "S2b-S2e-HKD"):
            self.assertIn(calc_const, raw, f"Missing Section 5 constant '{calc_const}' in portfolio")
        mockup3_match = re.search(r'id="mockup-3"[\s\S]*?</section>', raw)
        self.assertIsNotNone(mockup3_match, "Missing #mockup-3 section block")
        mockup3_html = mockup3_match.group(0) if mockup3_match else ""
        self.assertNotIn(
            "/ Đơn",
            mockup3_html,
            "KPI #3 in #mockup-3 must NOT mislabel the annual 1.5% refund as '/ Đơn'",
        )
        self.assertNotIn(
            "Refund / Margin",
            mockup3_html,
            "KPI #3 in #mockup-3 must NOT mislabel the annual 1.5% refund as 'Refund / Margin'",
        )

        # Canonical MB Bank rail & recipient verification note + tax disclaimer
        self.assertIn("MB Bank", raw)
        self.assertIn("0343814123", raw)
        self.assertRegex(raw, r"(?i)đối chiếu tên người nhận|verify the recipient name")
        self.assertIn("thuedientu.gdt.gov.vn", raw)

    def test_zero_placeholder_stubs_across_all_deliverables(self) -> None:
        """T9: Zero placeholder stubs (TODO/FIXME/TBD/Lorem/[INSERT]/[YOUR ...]/href=#/example.com)."""
        forbidden_patterns = [
            (r"\bTODO\b", "TODO"),
            (r"\bFIXME\b", "FIXME"),
            (r"\bTBD\b", "TBD"),
            (r"(?i)lorem\s+ipsum", "lorem ipsum"),
            (r"(?i)\[INSERT\b", "[INSERT"),
            (r"\[YOUR\s+[A-Z ]+\]", "[YOUR ...]"),
            (r"(?i)\[LINK\]", "[LINK]"),
            (r"(?i)\[URL\]", "[URL]"),
            (r'href=["\']#["\']', 'href="#"'),
            (r"(?i)https?://example\.com", "example.com"),
        ]
        files = _list_all_opportunity_files()
        self.assertGreater(len(files), 0)

        for path in files:
            text = _read_text(path)
            for pattern, label in forbidden_patterns:
                m = re.search(pattern, text)
                self.assertIsNone(
                    m,
                    f"Forbidden placeholder '{label}' found in {path.relative_to(PROJECT_ROOT)}: {m.group(0) if m else ''}",
                )

    def test_zero_unverified_account_names_and_zero_fake_claims(self) -> None:
        """T10: Zero unverified MB Bank holder names and zero fabricated testimonials/earnings."""
        unverified_names = [
            r"(?i)nguyen\s+duy",
            r"(?i)nguyễn\s+duy",
            r"(?i)viet\s+pham",
            r"(?i)phạm\s+việt",
            r"(?i)pham\s+viet",
        ]
        fake_claim_patterns = [
            r"(?i)\d+\+?\s*(?:khách hàng hài lòng|satisfied clients|5-star reviews|đã bán \d+)",
            r"(?i)earned\s+\$\d+,\d+\s+from",
            r"(?i)\btestimonial\b",
            r"(?i)verified buyer quote",
        ]

        for path in _list_all_opportunity_files():
            text = _read_text(path)
            for pat in unverified_names:
                m = re.search(pat, text)
                self.assertIsNone(
                    m,
                    f"Unverified MB Bank holder name matched in {path.relative_to(PROJECT_ROOT)}: {m.group(0) if m else ''}",
                )
            for pat in fake_claim_patterns:
                m = re.search(pat, text)
                self.assertIsNone(
                    m,
                    f"Fabricated claim/testimonial pattern matched in {path.relative_to(PROJECT_ROOT)}: {m.group(0) if m else ''}",
                )

    def test_internal_relative_links_resolve(self) -> None:
        """T11: Every relative Markdown and HTML file link across opportunities/** resolves on disk."""
        skip_prefixes = ("http://", "https://", "mailto:", "data:", "javascript:", "#", "//", "tel:")

        for path in _list_all_opportunity_files():
            raw = _read_text(path)
            targets: list[str] = []

            if path.suffix.lower() == ".md":
                prose = _strip_fenced_blocks(raw)
                for match in re.finditer(r"!?\[[^\]]*\]\(([^)]+)\)", prose):
                    raw_target = match.group(1).strip().split()[0]
                    targets.append(raw_target)
            elif path.suffix.lower() == ".html":
                parser = _HTMLStructureValidator()
                parser.feed(raw)
                parser.close()
                targets.extend(parser.hrefs)
                targets.extend(parser.srcs)

            for target in targets:
                if not target or target.startswith(skip_prefixes) or "${" in target:
                    continue
                clean_target = target.split("#", 1)[0].split("?", 1)[0]
                if not clean_target:
                    continue
                resolved = (path.parent / clean_target).resolve()
                self.assertTrue(
                    resolved.exists(),
                    f"Broken relative link '{target}' in {path.relative_to(PROJECT_ROOT)} -> {resolved}",
                )


if __name__ == "__main__":
    unittest.main()
