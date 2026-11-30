"""Comprehensive unit, UX, SEO, security, and live Node.js math tests for Milestone 3 storefront.

Runs cleanly with pure Python 3.12 stdlib + Node.js (`node --check` & `node -e`):
    PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tests/test_storefront.py -v

NEVER mutates committed ``docs/`` during test execution (all builds target TemporaryDirectory).
"""

from __future__ import annotations

import ast
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.parse
import xml.etree.ElementTree as ET
import zlib

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.build_storefront import (  # noqa: E402
    BANK_VERIFY_NOTE_EN,
    BANK_VERIFY_NOTE_VI,
    DEFAULT_SITE_BASE_URL,
    DEFAULT_VND_PER_USD,
    TAX_DISCLAIMER_EN,
    TAX_DISCLAIMER_VI,
    _parse_dotenv_value,
    _parse_fx_rate,
    _safe_json_for_script,
    _sanitize_base_url,
    _sanitize_http_url,
    approx_usd_str,
    build_storefront,
    generate_og_preview_png,
    load_config,
    parse_dotenv,
)

EXPECTED_FILES = [
    ".nojekyll",
    "favicon.svg",
    "guides/huong-dan-bao-gia-hop-dong-freelance-vietqr.html",
    "guides/huong-dan-thue-ho-kinh-doanh-2026-s1a-s2a.html",
    "guides/huong-dan-tinh-phi-san-shopee-tiktok-2026.html",
    "index.html",
    "og-preview.png",
    "robots.txt",
    "sitemap.xml",
    "tools/billcraft-lite.html",
    "tools/scope-estimator.html",
    "tools/shopee-hkd-2026.html",
]

HTML_FILES = [
    "index.html",
    "tools/shopee-hkd-2026.html",
    "tools/billcraft-lite.html",
    "tools/scope-estimator.html",
]

GUIDE_FILES = [
    "guides/huong-dan-thue-ho-kinh-doanh-2026-s1a-s2a.html",
    "guides/huong-dan-tinh-phi-san-shopee-tiktok-2026.html",
    "guides/huong-dan-bao-gia-hop-dong-freelance-vietqr.html",
]


class HtmlInspector(HTMLParser):
    """Stdlib HTML parser collecting metadata, links, images, styles, scripts, and IDs."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.metas: list[dict[str, str]] = []
        self.links: list[dict[str, str]] = []
        self.anchors: list[dict[str, str]] = []
        self.images: list[dict[str, str]] = []
        self.hidden_elements: list[tuple[str, dict[str, str]]] = []
        self.ids: set[str] = set()
        self.styles: list[str] = []
        self.js_scripts: list[tuple[dict[str, str], str]] = []
        self.json_ld_scripts: list[str] = []
        self.external_script_srcs: list[str] = []

        self._in_style = False
        self._style_buf: list[str] = []
        self._in_script = False
        self._script_attrs: dict[str, str] = {}
        self._script_buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = {k.lower(): ("" if v is None else v) for k, v in attrs}
        if "id" in attr_map and attr_map["id"]:
            self.ids.add(attr_map["id"])

        t = tag.lower()
        if "hidden" in attr_map:
            self.hidden_elements.append((t, attr_map))
        if t == "meta":
            self.metas.append(attr_map)
        elif t == "link":
            self.links.append(attr_map)
        elif t == "a":
            self.anchors.append(attr_map)
        elif t == "img":
            self.images.append(attr_map)
        elif t == "style":
            self._in_style = True
            self._style_buf = []
        elif t == "script":
            self._in_script = True
            self._script_attrs = attr_map
            self._script_buf = []
            if attr_map.get("src"):
                self.external_script_srcs.append(attr_map["src"])

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t == "style" and self._in_style:
            self.styles.append("".join(self._style_buf))
            self._in_style = False
            self._style_buf = []
        elif t == "script" and self._in_script:
            body = "".join(self._script_buf)
            stype = self._script_attrs.get("type", "").strip().lower()
            if stype == "application/ld+json":
                self.json_ld_scripts.append(body)
            elif not self._script_attrs.get("src"):
                self.js_scripts.append((dict(self._script_attrs), body))
            self._in_script = False
            self._script_attrs = {}
            self._script_buf = []

    def handle_data(self, data: str) -> None:
        if self._in_style:
            self._style_buf.append(data)
        elif self._in_script:
            self._script_buf.append(data)


def inspect_html(path: Path) -> HtmlInspector:
    parser = HtmlInspector()
    parser.feed(path.read_text(encoding="utf-8"))
    parser.close()
    return parser


def parse_png_info(path: Path) -> dict[str, object]:
    """Validate PNG signature, IHDR, every chunk CRC32, IDAT decompression, and color richness."""
    raw = path.read_bytes()
    if raw[:8] != b"\x89PNG\r\n\x1a\n":
        raise AssertionError("Invalid PNG magic signature")
    pos = 8
    chunks: list[str] = []
    ihdr_info: dict[str, int] = {}
    idat_parts: list[bytes] = []
    while pos < len(raw):
        length = struct.unpack(">I", raw[pos : pos + 4])[0]
        ctype = raw[pos + 4 : pos + 8]
        cdata = raw[pos + 8 : pos + 8 + length]
        expected_crc = struct.unpack(">I", raw[pos + 8 + length : pos + 12 + length])[0]
        actual_crc = zlib.crc32(ctype + cdata) & 0xFFFFFFFF
        if actual_crc != expected_crc:
            raise AssertionError(f"CRC mismatch on chunk {ctype!r}: {actual_crc:#x} != {expected_crc:#x}")
        chunks.append(ctype.decode("ascii"))
        if ctype == b"IHDR":
            w, h, bit_depth, color_type, comp, filt, interlace = struct.unpack(">IIBBBBB", cdata)
            ihdr_info = {
                "width": w,
                "height": h,
                "bit_depth": bit_depth,
                "color_type": color_type,
                "compression": comp,
                "filter": filt,
                "interlace": interlace,
            }
        elif ctype == b"IDAT":
            idat_parts.append(cdata)
        pos += 12 + length

    decompressed = zlib.decompress(b"".join(idat_parts))
    w = ihdr_info["width"]
    h = ihdr_info["height"]
    expected_len = h * (1 + w * 3)
    if len(decompressed) != expected_len:
        raise AssertionError(f"Decompressed IDAT length {len(decompressed)} != {expected_len}")

    # Sample grid of pixels across the canvas to confirm rich multi-color visual content
    distinct_colors: set[tuple[int, int, int]] = set()
    stride = 1 + w * 3
    for y in range(0, h, 7):
        row_off = y * stride + 1
        for x in range(0, w, 11):
            p = row_off + x * 3
            distinct_colors.add((decompressed[p], decompressed[p + 1], decompressed[p + 2]))

    return {
        "chunks": chunks,
        "ihdr": ihdr_info,
        "distinct_colors": len(distinct_colors),
        "size_bytes": len(raw),
    }


def extract_script_by_id(html_path: Path, script_id: str) -> str:
    ins = inspect_html(html_path)
    for attrs, body in ins.js_scripts:
        if attrs.get("id") == script_id:
            return body
    raise AssertionError(f"Missing <script id='{script_id}'> in {html_path}")


def assert_all_scripts_pass_node_check(test_case: unittest.TestCase, html_path: Path) -> None:
    ins = inspect_html(html_path)
    test_case.assertGreater(len(ins.js_scripts), 0, f"No inline JS scripts in {html_path}")
    for idx, (attrs, code) in enumerate(ins.js_scripts):
        proc = subprocess.run(
            ["node", "--check"],
            input=code,
            text=True,
            capture_output=True,
            check=False,
        )
        test_case.assertEqual(
            proc.returncode,
            0,
            f"node --check failed for {html_path.name} script #{idx} (id={attrs.get('id')}):\n{proc.stderr}",
        )


def assert_relative_links_valid(test_case: unittest.TestCase, out_dir: Path) -> None:
    pages = [*HTML_FILES, *(rel for rel in GUIDE_FILES if (out_dir / rel).is_file())]
    inspectors = {rel: inspect_html(out_dir / rel) for rel in pages}
    for rel, ins in inspectors.items():
        cur_dir = (out_dir / rel).parent
        candidates: list[tuple[str, str]] = []
        for a in ins.anchors:
            if "href" in a:
                candidates.append(("a[href]", a["href"]))
        for lk in ins.links:
            if "href" in lk and lk.get("rel", "").lower() != "canonical":
                candidates.append(("link[href]", lk["href"]))
        for img in ins.images:
            if img.get("src"):
                candidates.append(("img[src]", img["src"]))
        for src in ins.external_script_srcs:
            candidates.append(("script[src]", src))

        for tag_desc, raw_url in candidates:
            url = raw_url.strip()
            if not url:
                continue
            if url.startswith(("http://", "https://", "mailto:", "tel:", "data:")):
                continue
            test_case.assertFalse(
                url.lower().startswith("javascript:"),
                f"Forbidden javascript: URL in {rel} {tag_desc}: {url}",
            )
            parsed = urllib.parse.urlsplit(url)
            if not parsed.path and parsed.fragment:
                test_case.assertIn(
                    parsed.fragment,
                    ins.ids,
                    f"Broken same-page fragment #{parsed.fragment} in {rel} ({tag_desc})",
                )
                continue
            target = (cur_dir / parsed.path).resolve()
            test_case.assertTrue(
                target.is_file(),
                f"Broken relative target '{url}' in {rel} ({tag_desc}) -> {target}",
            )
            if parsed.fragment:
                target_rel = target.relative_to(out_dir.resolve()).as_posix()
                target_ins = inspectors.get(target_rel) or inspect_html(target)
                test_case.assertIn(
                    parsed.fragment,
                    target_ins.ids,
                    f"Broken cross-page fragment '{url}' in {rel}: id='{parsed.fragment}' missing in {target_rel}",
                )


class StorefrontTestSuite(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.out_dir = Path(self.tmp.name) / "docs"

    def tearDown(self) -> None:
        self.tmp.cleanup()

    # 1. Python API contract & emitted files
    def test_python_api_contract_and_emitted_files(self) -> None:
        result = build_storefront(output_dir=self.out_dir, env={})
        self.assertEqual(result["output_dir"], str(self.out_dir.resolve()))
        self.assertEqual(result["offers_count"], 6)
        self.assertEqual(result["tools_count"], 3)
        self.assertEqual(result["guides_count"], 3)
        self.assertEqual(sorted(result["files_written"]), EXPECTED_FILES)
        for rel in EXPECTED_FILES:
            self.assertTrue((self.out_dir / rel).is_file(), f"Missing emitted file: {rel}")

    # 2. CLI contract (--output-dir & --json)
    def test_cli_output_dir_and_json_flag(self) -> None:
        proc = subprocess.run(
            [
                sys.executable,
                str(PROJECT_ROOT / "scripts" / "build_storefront.py"),
                "--output-dir",
                str(self.out_dir),
                "--json",
            ],
            cwd=str(PROJECT_ROOT),
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        payload = json.loads(proc.stdout)
        self.assertEqual(payload["offers_count"], 6)
        self.assertEqual(payload["tools_count"], 3)
        self.assertEqual(payload["guides_count"], 3)
        self.assertEqual(sorted(payload["files_written"]), EXPECTED_FILES)
        self.assertEqual(payload["output_dir"], str(self.out_dir.resolve()))

    # 3. Zero dependency on orchestrator/ package (AST inspection)
    def test_zero_dependency_on_orchestrator_package(self) -> None:
        src = (PROJECT_ROOT / "scripts" / "build_storefront.py").read_text(encoding="utf-8")
        tree = ast.parse(src)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    self.assertFalse(
                        alias.name == "orchestrator" or alias.name.startswith("orchestrator."),
                        f"Forbidden import from orchestrator: {alias.name}",
                    )
            elif isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                self.assertFalse(
                    mod == "orchestrator" or mod.startswith("orchestrator."),
                    f"Forbidden from-import from orchestrator: {mod}",
                )

    # 4. Self-contained .env parser & layered hermetic precedence
    def test_dotenv_parsing_and_layered_precedence(self) -> None:
        dotenv_file = Path(self.tmp.name) / ".env"
        dotenv_file.write_bytes(
            (
                "\ufeff# Leading comment\r\n"
                "export VIETQR_BANK_ID=vcb  # inline comment\r\n"
                'VIETQR_ACCOUNT_NAME="NGUYEN \\"TEST\\" A" # trailing comment\r\n'
                "OWNER_EMAIL='team@example.com' # single quoted\r\n"
                "PAYHIP_URL=https://payhip.com/demo#section\r\n"
                "MALFORMED LINE WITHOUT EQUALS\r\n"
                "AIS_VND_PER_USD=25500\r\n"
            ).encode("utf-8")
        )
        before_env = dict(os.environ)
        parsed = parse_dotenv(dotenv_file)
        self.assertEqual(dict(os.environ), before_env, "parse_dotenv must NEVER mutate os.environ")
        self.assertEqual(parsed["VIETQR_BANK_ID"], "vcb")
        self.assertEqual(parsed["VIETQR_ACCOUNT_NAME"], 'NGUYEN "TEST" A')
        self.assertEqual(parsed["OWNER_EMAIL"], "team@example.com")
        self.assertEqual(parsed["PAYHIP_URL"], "https://payhip.com/demo#section")
        self.assertEqual(parsed["AIS_VND_PER_USD"], "25500")

        # Precedence: environ > .env > defaults
        cfg_env_layer = load_config(
            env=None,
            dotenv_path=dotenv_file,
            environ={"VIETQR_BANK_ID": "TCB", "AIS_VND_PER_USD": "26000"},
        )
        self.assertEqual(cfg_env_layer.bank_id, "TCB")
        self.assertEqual(cfg_env_layer.owner_email, "team@example.com")
        self.assertEqual(cfg_env_layer.payhip_url, "https://payhip.com/demo#section")
        self.assertEqual(cfg_env_layer.vnd_per_usd, 26000.0)

        # Explicit env={} is strictly hermetic (ignores local .env and process os.environ)
        cfg_hermetic = load_config(env={})
        self.assertEqual(cfg_hermetic.bank_id, "MB")
        self.assertEqual(cfg_hermetic.account_no, "0343814123")
        self.assertEqual(cfg_hermetic.account_name, "")
        self.assertEqual(cfg_hermetic.payhip_url, "")
        self.assertEqual(cfg_hermetic.kofi_url, "")

        # Explicit env overrides environ and .env (including blank override clearing URL)
        cfg_override = load_config(
            env={"PAYHIP_STORE_URL": "", "PAYHIP_URL": "", "VIETQR_ACCOUNT_NAME": ""},
            dotenv_path=dotenv_file,
            environ={"PAYHIP_STORE_URL": "https://payhip.com/inherited"},
        )
        self.assertEqual(cfg_override.payhip_url, "")
        self.assertEqual(cfg_override.account_name, "")

    # 5. Pure-Python 1200x630 PNG social card verification
    def test_og_preview_png_ihdr_dimensions_and_visual_content(self) -> None:
        cfg = load_config(env={})
        t0 = time.perf_counter()
        png_bytes = generate_og_preview_png(cfg)
        elapsed = time.perf_counter() - t0
        self.assertLess(elapsed, 0.5, f"PNG generation took {elapsed:.3f}s (>0.5s budget)")

        build_storefront(output_dir=self.out_dir, env={})
        og_path = self.out_dir / "og-preview.png"
        self.assertEqual(og_path.read_bytes(), png_bytes)
        info = parse_png_info(og_path)
        ihdr = info["ihdr"]
        self.assertEqual(ihdr["width"], 1200)
        self.assertEqual(ihdr["height"], 630)
        self.assertEqual(ihdr["bit_depth"], 8)
        self.assertEqual(ihdr["color_type"], 2)
        self.assertIn("IHDR", info["chunks"])
        self.assertIn("IDAT", info["chunks"])
        self.assertEqual(info["chunks"][-1], "IEND")
        self.assertGreater(info["distinct_colors"], 20, "PNG should be a rich multi-color visual card")

    # 6. Anti-squish VietQR CSS & dimensions
    def test_vietqr_anti_squish_css_and_dimensions(self) -> None:
        build_storefront(output_dir=self.out_dir, env={})
        for rel in ("index.html", "tools/billcraft-lite.html"):
            ins = inspect_html(self.out_dir / rel)
            css = "\n".join(ins.styles)
            self.assertIn("aspect-ratio: 540 / 640", css, f"Missing 540/640 ratio in {rel}")
            self.assertIn("object-fit: contain", css, f"Missing object-fit: contain in {rel}")
            self.assertIn("height: auto", css, f"Missing height: auto in {rel}")
            self.assertNotIn("112px", css, f"Legacy squished 112px CSS found in {rel}")
            self.assertNotIn("108px", css, f"Legacy squished 108px CSS found in {rel}")
            self.assertRegex(css, r"(?:min-width|width):\s*(?:2[2-9]\d|3\d\d)px")

        idx_ins = inspect_html(self.out_dir / "index.html")
        qr_imgs = [im for im in idx_ins.images if "img.vietqr.io" in im.get("src", "")]
        self.assertEqual(len(qr_imgs), 1)
        self.assertIn("img.vietqr.io/image/MB-0343814123-compact2.png", qr_imgs[0]["src"])
        self.assertGreaterEqual(int(qr_imgs[0]["width"]), 220)

    # 7. Guardrail #1: Zero hardcoded unverified bank account holder name
    def test_no_hardcoded_unverified_account_holder_name(self) -> None:
        build_storefront(output_dir=self.out_dir, env={})
        index_html = (self.out_dir / "index.html").read_text(encoding="utf-8")
        self.assertIn("MB Bank · STK:", index_html)
        self.assertIn("0343814123", index_html)
        self.assertIn(BANK_VERIFY_NOTE_VI, index_html)
        self.assertIn(BANK_VERIFY_NOTE_EN, index_html)

        # Default VietQR URL must omit accountName when VIETQR_ACCOUNT_NAME is blank
        idx_ins = inspect_html(self.out_dir / "index.html")
        qr_img = [im for im in idx_ins.images if "img.vietqr.io" in im.get("src", "")][0]
        self.assertNotIn("accountName=", qr_img["src"])

        # Forbidden guessed account names must NEVER appear anywhere in emitted files
        for rel in [*HTML_FILES, *GUIDE_FILES]:
            text = (self.out_dir / rel).read_text(encoding="utf-8")
            self.assertNotIn("Nguyen Duy", text)
            self.assertNotIn("Viet Pham", text)

        # BillCraft Lite must default user's bank account & owner inputs to empty (never pre-fill owner STK)
        bc_html = (self.out_dir / "tools/billcraft-lite.html").read_text(encoding="utf-8")
        self.assertIn('id="bc-bank-acc" type="text" value=""', bc_html)
        self.assertIn('id="bc-bank-owner" type="text" value=""', bc_html)
        self.assertNotIn("0343814123", bc_html)
        self.assertIn(BANK_VERIFY_NOTE_VI, bc_html)

    # 8. Configured VIETQR_ACCOUNT_NAME URL-encoded and displayed cleanly
    def test_vietqr_account_name_url_encoded_when_configured(self) -> None:
        build_storefront(
            output_dir=self.out_dir,
            env={"VIETQR_ACCOUNT_NAME": "NGUYEN VAN TEST"},
        )
        index_html = (self.out_dir / "index.html").read_text(encoding="utf-8")
        idx_ins = inspect_html(self.out_dir / "index.html")
        qr_img = [im for im in idx_ins.images if "img.vietqr.io" in im.get("src", "")][0]
        self.assertIn("accountName=NGUYEN%20VAN%20TEST", qr_img["src"])
        self.assertNotIn(" ", qr_img["src"])
        self.assertIn("NGUYEN VAN TEST", index_html)
        self.assertIn(BANK_VERIFY_NOTE_VI, index_html)

    # 9. Canonical 6 offers, untruncated memos, prices & 50% deposit amounts
    def test_canonical_offers_untruncated_memos_and_deposit_amounts(self) -> None:
        build_storefront(output_dir=self.out_dir, env={})
        text = (self.out_dir / "index.html").read_text(encoding="utf-8")
        for memo in (
            "AIS COMBO2026",
            "AIS BILLCRAFT",
            "AIS SCOPESHIELD",
            "AIS SHOPMARGIN",
            "AIS SETUP590",
            "AIS SETUP890",
        ):
            self.assertIn(memo, text)
        for amount in ("249.000", "99.000", "590.000", "890.000", "295.000", "445.000"):
            self.assertIn(amount, text)
        self.assertNotIn("FREELANCESCOPESHIE", text)
        self.assertNotIn("SMALLSHOPPROFITMAR", text)

    # 10. Exact FX math at default 25,850 and custom AIS_VND_PER_USD
    def test_accurate_fx_math_default_and_custom_env(self) -> None:
        build_storefront(output_dir=self.out_dir, env={})
        default_text = (self.out_dir / "index.html").read_text(encoding="utf-8")
        for expected_usd in ("~$3.80", "~$9.60", "~$22.80", "~$34.40", "~$11.40", "~$17.20"):
            self.assertIn(expected_usd, default_text)
        for bogus in ("~$7 USD", "~$6 USD", "~$5 USD"):
            self.assertNotIn(bogus, default_text)

        custom_dir = Path(self.tmp.name) / "docs_fx"
        build_storefront(output_dir=custom_dir, env={"AIS_VND_PER_USD": "25000"})
        custom_text = (custom_dir / "index.html").read_text(encoding="utf-8")
        self.assertIn("25.000 VNĐ", custom_text)
        for expected_usd in ("~$4.00", "~$10.00", "~$23.60", "~$35.60"):
            self.assertIn(expected_usd, custom_text)

        # Invalid FX values safely fall back to 25,850
        cfg_bad = load_config(env={"AIS_VND_PER_USD": "NaN"})
        self.assertEqual(cfg_bad.vnd_per_usd, 25850.0)
        cfg_neg = load_config(env={"AIS_VND_PER_USD": "-100"})
        self.assertEqual(cfg_neg.vnd_per_usd, 25850.0)

    # 11. Guardrail #2: Zero broken UI when Payhip/Ko-fi unset + working mailto fallback
    def test_payhip_kofi_unset_zero_broken_ui_and_mailto_fallback(self) -> None:
        build_storefront(output_dir=self.out_dir, env={})
        for rel in [*HTML_FILES, *GUIDE_FILES]:
            path = self.out_dir / rel
            text = path.read_text(encoding="utf-8")
            ins = inspect_html(path)
            for a in ins.anchors:
                href = a.get("href", "").strip()
                self.assertNotEqual(href, "#", f"Broken href='#' in {rel}")
                self.assertNotEqual(href, "", f"Empty href='' in {rel}")
                self.assertFalse(href.lower().startswith("javascript:"), f"javascript: link in {rel}")
            upper = text.upper()
            self.assertNotIn("COMING SOON", upper)
            self.assertNotRegex(text, r"\bTODO\b|\bTBD\b")

        idx_ins = inspect_html(self.out_dir / "index.html")
        intl_mailtos = [
            a["href"]
            for a in idx_ins.anchors
            if a.get("href", "").startswith("mailto:baviet0502@gmail.com?subject=")
            and "USD" in urllib.parse.unquote(a["href"])
        ]
        self.assertGreaterEqual(len(intl_mailtos), 6)

    # 12. Payhip & Ko-fi primary vars, aliases, and invalid-scheme rejection
    def test_payhip_kofi_env_vars_and_aliases(self) -> None:
        # Primary env vars
        d1 = Path(self.tmp.name) / "d_primary"
        build_storefront(
            output_dir=d1,
            env={
                "PAYHIP_STORE_URL": "https://payhip.com/agentincomestudio",
                "KOFI_PAGE_URL": "https://ko-fi.com/agentincomestudio",
            },
        )
        ins1 = inspect_html(d1 / "index.html")
        payhip_links = [a for a in ins1.anchors if a.get("href") == "https://payhip.com/agentincomestudio"]
        kofi_links = [a for a in ins1.anchors if a.get("href") == "https://ko-fi.com/agentincomestudio"]
        self.assertGreaterEqual(len(payhip_links), 6)
        self.assertGreaterEqual(len(kofi_links), 6)
        for a in payhip_links + kofi_links:
            self.assertEqual(a.get("target"), "_blank")
            self.assertIn("noopener", a.get("rel", ""))
            self.assertIn("noreferrer", a.get("rel", ""))

        # Alias env vars
        d2 = Path(self.tmp.name) / "d_alias"
        build_storefront(
            output_dir=d2,
            env={
                "PAYHIP_URL": "https://payhip.com/alias-store",
                "KOFI_URL": "https://ko-fi.com/alias-page",
            },
        )
        t2 = (d2 / "index.html").read_text(encoding="utf-8")
        self.assertIn("https://payhip.com/alias-store", t2)
        self.assertIn("https://ko-fi.com/alias-page", t2)

        # Invalid/hostile schemes rejected cleanly with mailto fallback
        d3 = Path(self.tmp.name) / "d_invalid"
        build_storefront(
            output_dir=d3,
            env={
                "PAYHIP_URL": "javascript:alert(1)",
                "KOFI_URL": "#",
            },
        )
        t3 = (d3 / "index.html").read_text(encoding="utf-8")
        self.assertNotIn("javascript:alert(1)", t3)
        self.assertIn("mailto:baviet0502@gmail.com?subject=", t3)

    # 13. Mobile checkout controls, clickable Zalo, pre-filled mailto & Order ID
    def test_mobile_checkout_controls_zalo_and_prefilled_mailto(self) -> None:
        build_storefront(output_dir=self.out_dir, env={})
        text = (self.out_dir / "index.html").read_text(encoding="utf-8")
        ins = inspect_html(self.out_dir / "index.html")

        zalo_links = [a["href"] for a in ins.anchors if a.get("href") == "https://zalo.me/0343814123"]
        self.assertGreaterEqual(len(zalo_links), 2)

        email_btn = [a for a in ins.anchors if a.get("id") == "checkout-email-btn"]
        self.assertEqual(len(email_btn), 1)
        href = email_btn[0]["href"]
        self.assertTrue(href.startswith("mailto:baviet0502@gmail.com?subject="))
        self.assertIn("&body=", href)
        self.assertIn("AIS-COMBO2026-", urllib.parse.unquote(href))

        for ctrl_id in (
            "btn-copy-stk",
            "btn-copy-memo",
            "btn-copy-amount",
            "checkout-download-qr",
            "checkout-order-id",
            "btn-mode-deposit",
            "btn-mode-full",
        ):
            self.assertIn(ctrl_id, ins.ids)
        self.assertIn('execCommand("copy")', text)

    # 14. Guardrail #3: Verbatim mandatory Vietnam 2026 tax disclaimer visible on both pages
    def test_mandatory_2026_tax_disclaimer_visible(self) -> None:
        build_storefront(output_dir=self.out_dir, env={})
        for rel in ("index.html", "tools/shopee-hkd-2026.html"):
            text = (self.out_dir / rel).read_text(encoding="utf-8")
            self.assertIn(TAX_DISCLAIMER_VI, text, f"Missing exact VI disclaimer in {rel}")
            self.assertIn(TAX_DISCLAIMER_EN, text, f"Missing EN disclaimer in {rel}")
            self.assertIn("thuedientu.gdt.gov.vn", text)
            self.assertIn("eTax Mobile", text)

    # 15. Bilingual VI/EN toggle across all pages + privacy-safe telemetry (zero third-party trackers)
    def test_bilingual_vi_en_toggle_and_privacy_telemetry(self) -> None:
        build_storefront(output_dir=self.out_dir, env={})
        forbidden_trackers = (
            "googletagmanager",
            "google-analytics",
            "adsbygoogle",
            "fbevents.js",
            "doubleclick",
        )
        for rel in HTML_FILES:
            text = (self.out_dir / rel).read_text(encoding="utf-8")
            ins = inspect_html(self.out_dir / rel)
            self.assertIn("ais_lang", text)
            self.assertIn('params.get("lang")', text)
            self.assertIn("btn-lang-vi", ins.ids)
            self.assertIn("btn-lang-en", ins.ids)
            self.assertIn("ais_funnel_v1", text)
            for tracker in forbidden_trackers:
                self.assertNotIn(tracker, text.lower(), f"Forbidden tracker {tracker} in {rel}")

        idx_ins = inspect_html(self.out_dir / "index.html")
        self.assertIn("ais-stats-panel", idx_ins.ids)
        self.assertIn("btn-stats-export", idx_ins.ids)
        self.assertIn("btn-stats-reset", idx_ins.ids)

    # 16. Zero broken relative links & fragment anchors across all 4 HTML pages
    def test_zero_broken_relative_links_and_fragment_anchors(self) -> None:
        build_storefront(output_dir=self.out_dir, env={})
        assert_relative_links_valid(self, self.out_dir)

    # 17. SEO, OpenGraph, Twitter Card & valid JSON-LD on ALL 4 pages
    def test_seo_opengraph_twitter_and_json_ld_all_pages(self) -> None:
        base = "https://example.org/studio/"
        build_storefront(output_dir=self.out_dir, env={"SITE_BASE_URL": base})
        expected_canonicals = {
            "index.html": base,
            "tools/shopee-hkd-2026.html": f"{base}tools/shopee-hkd-2026.html",
            "tools/billcraft-lite.html": f"{base}tools/billcraft-lite.html",
            "tools/scope-estimator.html": f"{base}tools/scope-estimator.html",
        }
        for rel, expected_canonical in expected_canonicals.items():
            ins = inspect_html(self.out_dir / rel)
            meta_name = {m.get("name", ""): m.get("content", "") for m in ins.metas if m.get("name")}
            meta_prop = {m.get("property", ""): m.get("content", "") for m in ins.metas if m.get("property")}

            self.assertTrue(meta_name.get("description"), f"Missing meta description in {rel}")
            self.assertEqual(meta_name.get("twitter:card"), "summary_large_image")
            self.assertTrue(meta_name.get("twitter:title"))
            self.assertTrue(meta_name.get("twitter:description"))
            self.assertEqual(meta_name.get("twitter:image"), f"{base}og-preview.png")

            self.assertEqual(meta_prop.get("og:type"), "website")
            self.assertTrue(meta_prop.get("og:title"))
            self.assertTrue(meta_prop.get("og:description"))
            self.assertEqual(meta_prop.get("og:url"), expected_canonical)
            self.assertEqual(meta_prop.get("og:image"), f"{base}og-preview.png")
            self.assertEqual(meta_prop.get("og:image:width"), "1200")
            self.assertEqual(meta_prop.get("og:image:height"), "630")

            canon_links = [lk["href"] for lk in ins.links if lk.get("rel") == "canonical"]
            self.assertEqual(canon_links, [expected_canonical])

            self.assertEqual(len(ins.json_ld_scripts), 1, f"Expected 1 JSON-LD block in {rel}")
            ld = json.loads(ins.json_ld_scripts[0])
            self.assertEqual(ld["@type"], "SoftwareApplication")
            if rel == "index.html":
                offers = ld["offers"]
                self.assertEqual(len(offers), 7)  # 1 free tier + 6 canonical paid offers
                for off in offers:
                    self.assertEqual(off["@type"], "Offer")
                    self.assertEqual(off["priceCurrency"], "VND")
            else:
                self.assertEqual(ld["offers"]["price"], "0")
                self.assertEqual(ld["offers"]["priceCurrency"], "VND")

    # 18. robots.txt, sitemap.xml, favicon.svg, and .nojekyll
    def test_robots_sitemap_favicon_and_nojekyll(self) -> None:
        base = "https://example.org/studio/"
        build_storefront(output_dir=self.out_dir, env={"SITE_BASE_URL": base})

        self.assertTrue((self.out_dir / ".nojekyll").is_file())

        robots = (self.out_dir / "robots.txt").read_text(encoding="utf-8")
        self.assertIn("User-agent: *", robots)
        self.assertIn("Allow: /", robots)
        self.assertIn(f"Sitemap: {base}sitemap.xml", robots)

        sm_root = ET.fromstring((self.out_dir / "sitemap.xml").read_text(encoding="utf-8"))
        ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        locs = [el.text for el in sm_root.findall("s:url/s:loc", ns)]
        self.assertEqual(
            locs,
            [
                base,
                f"{base}tools/shopee-hkd-2026.html",
                f"{base}tools/billcraft-lite.html",
                f"{base}tools/scope-estimator.html",
                f"{base}guides/huong-dan-thue-ho-kinh-doanh-2026-s1a-s2a.html",
                f"{base}guides/huong-dan-tinh-phi-san-shopee-tiktok-2026.html",
                f"{base}guides/huong-dan-bao-gia-hop-dong-freelance-vietqr.html",
            ],
        )

        fav_root = ET.fromstring((self.out_dir / "favicon.svg").read_text(encoding="utf-8"))
        self.assertTrue(fav_root.tag.endswith("svg"))

    # 19. Every executable <script> block across all 7 HTML pages passes `node --check`
    def test_all_html_script_blocks_pass_node_syntax_check(self) -> None:
        build_storefront(output_dir=self.out_dir, env={})
        for rel in [*HTML_FILES, *GUIDE_FILES]:
            assert_all_scripts_pass_node_check(self, self.out_dir / rel)

    # 20. Live Node.js verification of AISCalc / AISMath against ALL golden vectors (Explorer 2 + Explorer 3)
    def test_shopee_hkd_2026_js_math_against_all_golden_vectors(self) -> None:
        build_storefront(output_dir=self.out_dir, env={})
        tool_engine = extract_script_by_id(self.out_dir / "tools/shopee-hkd-2026.html", "ais-calc-engine")
        index_engine = extract_script_by_id(self.out_dir / "index.html", "ais-calc-engine")
        self.assertEqual(tool_engine, index_engine, "Hero quick calc and full tool MUST share identical math engine")

        runner_js = r"""
const vm = require("vm");
const fs = require("fs");
const payload = JSON.parse(fs.readFileSync(0, "utf8"));
const ctx = { globalThis: null };
ctx.globalThis = ctx;
vm.runInNewContext(payload.code, ctx);
const C = ctx.AISCalc;
const M = ctx.AISMath;
if (!C || C !== M) throw new Error("AISMath alias mismatch");

const out = {
  // Explorer 2 Shopee vectors S1..S5 + S_NaN + S6 solver round-trip
  S1: C.calcShopeeOrder({ price:250000, cogs:90000, platform_fee_pct:20, fixed_order_fee:3000, tax_withhold_pct:1.5, voucher_shop:10000, affiliate_pct:5, pack_cost:6000, ads_per_order:25000, return_rate_pct:10, reverse_ship_cost:20000, damaged_return_pct:20, monthly_orders:300 }),
  S2: C.calcShopeeOrder({ price:200000, cogs:80000, platform_fee_pct:18.5, fixed_order_fee:0, tax_withhold_pct:1.5, voucher_shop:0, affiliate_pct:0, pack_cost:5000, ads_per_order:20000, return_rate_pct:0, reverse_ship_cost:20000, damaged_return_pct:10, monthly_orders:100 }),
  S3: C.calcShopeeOrder({ price:100000, cogs:80000, platform_fee_pct:22, fixed_order_fee:3000, tax_withhold_pct:1.5, voucher_shop:10000, affiliate_pct:5, pack_cost:6000, ads_per_order:15000, return_rate_pct:10, reverse_ship_cost:20000, damaged_return_pct:50, monthly_orders:50 }),
  S4: C.calcShopeeOrder({ price:50000, voucher_shop:80000, cogs:20000, platform_fee_pct:20, fixed_order_fee:2000, tax_withhold_pct:1.5, affiliate_pct:0, pack_cost:4000, ads_per_order:5000, return_rate_pct:5, reverse_ship_cost:15000, damaged_return_pct:0 }),
  S5: C.calcShopeeOrder({ price:300000, cogs:100000, platform_fee_pct:20, fixed_order_fee:0, tax_withhold_pct:1.5, voucher_shop:0, affiliate_pct:0, pack_cost:5000, ads_per_order:20000, return_rate_pct:100, reverse_ship_cost:25000, damaged_return_pct:10 }),
  S_NaN: C.calcShopeeOrder({ price:-100, cogs:"abc", platform_fee_pct:150, fixed_order_fee:-5, voucher_shop:NaN, return_rate_pct:120, damaged_return_pct:200 }),
  S6_solve: C.solveShopeePrice({ mode:"margin", target_value:20, cogs:90000, platform_fee_pct:20, fixed_order_fee:3000, tax_withhold_pct:1.5, voucher_shop:10000, affiliate_pct:5, pack_cost:6000, ads_per_order:25000, return_rate_pct:10, reverse_ship_cost:20000, damaged_return_pct:20 }),

  // Explorer 3 camelCase Shopee vectors V1..V4
  V1: M.calcShopeeOrder({ price:250000, cogs:90000, platformFeePct:18.5, fixedOrderFee:3000, taxWithholdPct:1.5, voucherShop:10000, affiliatePct:5, packCost:5000, adsPerOrder:20000, returnRatePct:10, reverseShipCost:15000, damagedReturnPct:20 }),
  V2: M.calcShopeeOrder({ price:120000, cogs:80000, platformFeePct:22, fixedOrderFee:3000, taxWithholdPct:1.5, voucherShop:10000, affiliatePct:5, packCost:5000, adsPerOrder:15000, returnRatePct:15, reverseShipCost:15000, damagedReturnPct:50 }),
  V3: M.calcShopeeOrder({ price:200000, cogs:80000, platformFeePct:16.5, fixedOrderFee:0, taxWithholdPct:1.5, voucherShop:0, affiliatePct:2, packCost:4000, adsPerOrder:0, returnRatePct:0, reverseShipCost:0, damagedReturnPct:0 }),
  V4: M.calcShopeeOrder({ price:50000, cogs:20000, platformFeePct:18, fixedOrderFee:3000, taxWithholdPct:1.5, voucherShop:80000, affiliatePct:0, packCost:3000, adsPerOrder:5000, returnRatePct:0, reverseShipCost:10000, damagedReturnPct:0 }),

  // Explorer 2 HKD vectors H1..H5
  H1: C.calcHkdTax2026({ shopee:600e6, tiktok:200e6, fb_zalo:150e6, offline:50e6, sector:"goods" }),
  H2: C.calcHkdTax2026({ shopee:700e6, tiktok:300e6, fb_zalo:300e6, offline:200e6, sector:"goods" }),
  H3: C.calcHkdTax2026({ shopee:0, tiktok:0, fb_zalo:2500e6, offline:1500e6, sector:"services" }),
  H4: C.calcHkdTax2026({ shopee:5000e6, tiktok:3000e6, fb_zalo:2000e6, offline:2000e6, sector:"production" }),
  H5: C.calcHkdTax2026({ shopee:1200e6, tiktok:0, fb_zalo:0, offline:0, sector:"goods" }),

  // Explorer 3 camelCase HKD vectors HKD1..HKD4
  HKD1: M.calcHkdTax2026({ shopee:600e6, tiktok:200e6, fbZalo:100e6, offline:100e6 }),
  HKD2: M.calcHkdTax2026({ shopee:1000e6, tiktok:300e6, fbZalo:100e6, offline:100e6 }),
  HKD3: M.calcHkdTax2026({ shopee:2500e6, tiktok:1000e6, fbZalo:300e6, offline:200e6 }),
  HKD4: M.calcHkdTax2026({ shopee:8000e6, tiktok:3000e6, fbZalo:500e6, offline:500e6 }),

  // Explorer 2 PIT vectors P0..P7
  P0: C.calcPit2026({ gross_monthly:15000000, insurance_monthly:1575000, dependents:0 }),
  P1: C.calcPit2026({ gross_monthly:25500000, insurance_monthly:0, dependents:0 }),
  P2: C.calcPit2026({ gross_monthly:46700000, insurance_monthly:0, dependents:1 }),
  P3: C.calcPit2026({ gross_monthly:45500000, insurance_monthly:0, dependents:0 }),
  P4: C.calcPit2026({ gross_monthly:75500000, insurance_monthly:0, dependents:0 }),
  P5: C.calcPit2026({ gross_monthly:115500000, insurance_monthly:0, dependents:0 }),
  P6: C.calcPit2026({ gross_monthly:150000000, insurance_monthly:4914000, dependents:0 }),
  P7: C.calcPit2026({ gross_monthly:100000000, insurance_monthly:4914000, dependents:2 }),

  // Explorer 3 camelCase PIT vectors PIT1..PIT5
  PIT1: M.calcPit2026({ grossMonthly:20000000, dependents:1, mandatoryInsurance:2000000 }),
  PIT2: M.calcPit2026({ grossMonthly:25500000, dependents:0, mandatoryInsurance:0 }),
  PIT3: M.calcPit2026({ grossMonthly:45500000, dependents:0, mandatoryInsurance:0 }),
  PIT4: M.calcPit2026({ grossMonthly:80000000, dependents:1, mandatoryInsurance:3300000 }),
  PIT5: M.calcPit2026({ grossMonthly:140000000, dependents:2, mandatoryInsurance:4100000 })
};

out.S6_roundtrip = C.calcShopeeOrder({
  price: out.S6_solve.required_price,
  cogs:90000, platform_fee_pct:20, fixed_order_fee:3000, tax_withhold_pct:1.5,
  voucher_shop:10000, affiliate_pct:5, pack_cost:6000, ads_per_order:25000,
  return_rate_pct:10, reverse_ship_cost:20000, damaged_return_pct:20
});

console.log(JSON.stringify(out));
"""
        proc = subprocess.run(
            ["node", "-e", runner_js],
            input=json.dumps({"code": tool_engine}),
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        r = json.loads(proc.stdout)

        # S1..S6 & S_NaN assertions
        self.assertAlmostEqual(r["S1"]["expected_profit"], 40260.0, places=2)
        self.assertAlmostEqual(r["S1"]["fees_and_tax"], 66600.0, places=2)
        self.assertAlmostEqual(r["S1"]["profit_if_delivered"], 52400.0, places=2)
        self.assertAlmostEqual(r["S1"]["sunk_loss"], 69000.0, places=2)
        self.assertAlmostEqual(r["S1"]["break_even_roas"], 3.677597, places=4)
        self.assertEqual(r["S1"]["break_even_roas_display"], "3.68x")
        self.assertAlmostEqual(r["S1"]["expected_margin_pct"], 16.775, places=3)
        self.assertAlmostEqual(r["S1"]["batch"]["monthly_expected_profit"], 12078000.0, places=2)

        self.assertAlmostEqual(r["S2"]["expected_profit"], 55000.0, places=2)
        self.assertEqual(r["S2"]["break_even_roas_display"], "2.67x")
        self.assertAlmostEqual(r["S2"]["expected_margin_pct"], 27.5, places=3)

        self.assertAlmostEqual(r["S3"]["expected_profit"], -43785.0, places=2)
        self.assertIsNone(r["S3"]["break_even_roas"])
        self.assertEqual(r["S3"]["break_even_roas_display"], "N/A")

        self.assertEqual(r["S4"]["net_rev"], 0)
        self.assertAlmostEqual(r["S4"]["expected_profit"], -30650.0, places=2)
        self.assertIsNone(r["S4"]["break_even_roas"])

        self.assertEqual(r["S5"]["d"], 0)
        self.assertEqual(r["S5"]["r"], 1)
        self.assertAlmostEqual(r["S5"]["expected_profit"], -60000.0, places=2)
        self.assertIsNone(r["S5"]["break_even_roas"])

        self.assertEqual(r["S_NaN"]["net_rev"], 0)
        self.assertEqual(r["S_NaN"]["expected_profit"], 0)
        self.assertEqual(r["S_NaN"]["break_even_roas_display"], "N/A")

        self.assertTrue(r["S6_solve"]["solvable"])
        self.assertAlmostEqual(r["S6_solve"]["break_even_price"], 189138.32, places=1)
        self.assertAlmostEqual(r["S6_solve"]["required_price"], 266771.40, places=1)
        self.assertAlmostEqual(r["S6_roundtrip"]["expected_margin_pct"], 20.0, places=5)

        # V1..V4 camelCase assertions
        self.assertAlmostEqual(r["V1"]["expectedProfit"], 50000.0, places=2)
        self.assertAlmostEqual(r["V1"]["profitBeforeAdsExpected"], 70000.0, places=2)
        self.assertAlmostEqual(r["V1"]["breakEvenRoas"], 3.4286, places=4)
        self.assertAlmostEqual(r["V2"]["expectedProfit"], -31947.5, places=2)
        self.assertIsNone(r["V2"]["breakEvenRoas"])
        self.assertAlmostEqual(r["V3"]["expectedProfit"], 76000.0, places=2)
        self.assertAlmostEqual(r["V3"]["breakEvenRoas"], 2.6316, places=4)
        self.assertEqual(r["V4"]["netRev"], 0)
        self.assertAlmostEqual(r["V4"]["expectedProfit"], -31000.0, places=2)
        self.assertIsNone(r["V4"]["breakEvenRoas"])

        # H1..H5 assertions
        self.assertTrue(r["H1"]["is_exempt"])
        self.assertEqual(r["H1"]["accounting_book"], "S1a-HKD")
        self.assertEqual(r["H1"]["estimated_refund"], 12000000)
        self.assertEqual(r["H1"]["remaining_tax_due"], 0)

        self.assertFalse(r["H2"]["is_exempt"])
        self.assertEqual(r["H2"]["accounting_book"], "S2a-HKD")
        self.assertTrue(r["H2"]["pit_reduction_eligible"])
        self.assertEqual(r["H2"]["pit_reduction_amount"], 2250000)
        self.assertEqual(r["H2"]["total_tax_payable"], 20250000)
        self.assertEqual(r["H2"]["remaining_tax_due"], 5250000)

        self.assertEqual(r["H3"]["accounting_book"], "S2b-S2e-HKD")
        self.assertTrue(r["H3"]["pit_reduction_eligible"])
        self.assertEqual(r["H3"]["total_tax_payable"], 256000000)

        self.assertFalse(r["H4"]["pit_reduction_eligible"])
        self.assertEqual(r["H4"]["pit_reduction_amount"], 0)
        self.assertEqual(r["H4"]["total_tax_payable"], 540000000)
        self.assertEqual(r["H4"]["remaining_tax_due"], 420000000)

        self.assertEqual(r["H5"]["total_tax_payable"], 16200000)
        self.assertEqual(r["H5"]["remaining_tax_due"], 0)
        self.assertEqual(r["H5"]["estimated_refund"], 1800000)

        # HKD1..HKD4 camelCase assertions
        self.assertTrue(r["HKD1"]["exempt"])
        self.assertEqual(r["HKD1"]["mandatoryBook"], "S1a-HKD")
        self.assertEqual(r["HKD1"]["refundablePlatformTax"], 12000000)
        self.assertFalse(r["HKD1"]["eligible30PctPitCut"])

        self.assertFalse(r["HKD2"]["exempt"])
        self.assertEqual(r["HKD2"]["mandatoryBook"], "S2a-HKD")
        self.assertEqual(r["HKD2"]["refundablePlatformTax"], 0)
        self.assertTrue(r["HKD2"]["eligible30PctPitCut"])

        self.assertEqual(r["HKD3"]["mandatoryBook"], "S2b-S2e-HKD")
        self.assertTrue(r["HKD3"]["eligible30PctPitCut"])

        self.assertEqual(r["HKD4"]["mandatoryBook"], "S2b-S2e-HKD")
        self.assertFalse(r["HKD4"]["eligible30PctPitCut"])

        # P0..P7 & PIT1..PIT5 assertions
        self.assertEqual(r["P0"]["pit_monthly"], 0)
        self.assertEqual(r["P1"]["pit_monthly"], 500000)
        self.assertEqual(r["P2"]["pit_monthly"], 2000000)
        self.assertEqual(r["P3"]["pit_monthly"], 2500000)
        self.assertEqual(r["P4"]["pit_monthly"], 8500000)
        self.assertEqual(r["P5"]["pit_monthly"], 20500000)
        self.assertEqual(r["P6"]["pit_monthly"], 30855100)
        self.assertEqual(r["P7"]["pit_monthly"], 10655800)

        self.assertEqual(r["PIT1"]["totalTax"], 0)
        self.assertEqual(r["PIT2"]["totalTax"], 500000)
        self.assertEqual(r["PIT3"]["totalTax"], 2500000)
        self.assertEqual(r["PIT4"]["totalTax"], 7500000)
        self.assertEqual(r["PIT5"]["totalTax"], 23300000)

    # 21. BillCraft Lite & Scope Estimator JS engines (B1-B2, SC1-SC2) & UI feature checks
    def test_billcraft_lite_and_scope_estimator_js_engines_and_features(self) -> None:
        build_storefront(output_dir=self.out_dir, env={})
        bc_path = self.out_dir / "tools/billcraft-lite.html"
        sc_path = self.out_dir / "tools/scope-estimator.html"
        bc_text = bc_path.read_text(encoding="utf-8")
        sc_text = sc_path.read_text(encoding="utf-8")

        self.assertIn("@page", bc_text)
        self.assertIn("print-color-adjust: exact", bc_text)
        self.assertIn("Created with BillCraft Lite", bc_text)
        self.assertIn("540 / 640", bc_text)

        self.assertIn("btn-auto-balance", sc_text)
        self.assertIn("sc-rush-pct", sc_text)
        self.assertIn("sc-kill-pct", sc_text)
        self.assertIn('execCommand("copy")', sc_text)

        bc_engine = extract_script_by_id(bc_path, "ais-billcraft-engine")
        sc_engine = extract_script_by_id(sc_path, "ais-scope-engine")

        runner_js = r"""
const vm = require("vm");
const fs = require("fs");
const payload = JSON.parse(fs.readFileSync(0, "utf8"));

const ctx1 = { globalThis: null }; ctx1.globalThis = ctx1;
vm.runInNewContext(payload.bc, ctx1);
const BC = ctx1.AISBillCraftLite;

const ctx2 = { globalThis: null }; ctx2.globalThis = ctx2;
vm.runInNewContext(payload.sc, ctx2);
const SC = ctx2.AISScopeEstimator;

console.log(JSON.stringify({
  B1: BC.calcInvoiceTotals({ items:[{qty:2, price:1500000}, {qty:1, price:500000}], discountPct:10, taxPct:8 }),
  B2_blank: BC.buildVietQrUrl({ bankCode:"MB", accountNo:"0000123456", amount:3402000, addInfo:"INV-2026-001", accountName:"" }),
  B2_named: BC.buildVietQrUrl({ bankCode:"MB", accountNo:"0000123456", amount:3402000, addInfo:"INV-2026-001", accountName:"NGUYEN VAN A" }),
  SC1: SC.calcScopeEstimate({
    baseBudget:10000000, rushFeePct:20, killFeePct:25,
    extraRevisions:2, feePerRevision:500000, extraHours:3, hourlyRate:400000,
    milestones:[{label:"M1", pct:40}, {label:"M2", pct:30}, {label:"M3", pct:30}]
  }),
  SC2: SC.calcScopeEstimate({
    baseBudget:10000000, milestones:[{label:"M1", pct:50}, {label:"M2", pct:40}]
  }),
  SC_norm: SC.normalizeMilestones([{label:"M1", pct:50}, {label:"M2", pct:40}])
}));
"""
        proc = subprocess.run(
            ["node", "-e", runner_js],
            input=json.dumps({"bc": bc_engine, "sc": sc_engine}),
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        res = json.loads(proc.stdout)

        self.assertEqual(res["B1"]["subtotal"], 3500000)
        self.assertEqual(res["B1"]["discountAmount"], 350000)
        self.assertEqual(res["B1"]["taxableAmount"], 3150000)
        self.assertEqual(res["B1"]["taxAmount"], 252000)
        self.assertEqual(res["B1"]["grandTotal"], 3402000)

        self.assertEqual(
            res["B2_blank"],
            "https://img.vietqr.io/image/MB-0000123456-compact2.png?amount=3402000&addInfo=INV-2026-001",
        )
        self.assertNotIn("accountName", res["B2_blank"])
        self.assertEqual(
            res["B2_named"],
            "https://img.vietqr.io/image/MB-0000123456-compact2.png?amount=3402000&addInfo=INV-2026-001&accountName=NGUYEN%20VAN%20A",
        )

        self.assertEqual(res["SC1"]["rushFeeAmount"], 2000000)
        self.assertEqual(res["SC1"]["totalWithRush"], 12000000)
        self.assertEqual(res["SC1"]["killFeeAmount"], 3000000)
        self.assertEqual(res["SC1"]["changeRequestCost"], 2200000)
        self.assertEqual(res["SC1"]["grandTotalWithChanges"], 14200000)
        self.assertTrue(res["SC1"]["milestonesValid"])
        self.assertEqual([m["amount"] for m in res["SC1"]["milestoneSchedule"]], [4800000, 3600000, 3600000])

        self.assertEqual(res["SC2"]["milestoneSumPct"], 90)
        self.assertFalse(res["SC2"]["milestonesValid"])
        self.assertEqual(sum(m["pct"] for m in res["SC_norm"]), 100)

    # 22. Security: XSS / HTML / JSON-LD / XML / JS escaping safety under hostile env payloads
    def test_xss_and_html_escaping_safety_with_hostile_env(self) -> None:
        build_storefront(
            output_dir=self.out_dir,
            env={
                "OWNER_CONTACT": '<script>alert(1)</script>',
                "VIETQR_ACCOUNT_NAME": 'A" onclick="x()</script>',
                "OWNER_EMAIL": 'a@b.com"><svg/onload=1>',
                "SITE_BASE_URL": 'https://ex.com/"<script>',
            },
        )
        index_text = (self.out_dir / "index.html").read_text(encoding="utf-8")
        self.assertNotIn("<script>alert(1)</script>", index_text)
        self.assertNotIn("<svg/onload=1>", index_text)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", index_text)

        ins = inspect_html(self.out_dir / "index.html")
        for ld_raw in ins.json_ld_scripts:
            json.loads(ld_raw)
        ET.fromstring((self.out_dir / "sitemap.xml").read_text(encoding="utf-8"))
        for rel in HTML_FILES:
            assert_all_scripts_pass_node_check(self, self.out_dir / rel)

    # 23. Read-only sync smoke check on committed docs/ directory
    def test_committed_docs_directory_synced_and_valid(self) -> None:
        committed_docs = PROJECT_ROOT / "docs"
        build_storefront(output_dir=self.out_dir, env={})
        for rel in EXPECTED_FILES:
            committed_file = committed_docs / rel
            self.assertTrue(committed_file.is_file(), f"Committed docs/{rel} missing")
            self.assertEqual(
                committed_file.read_bytes(),
                (self.out_dir / rel).read_bytes(),
                f"Committed docs/{rel} is out of sync with scripts/build_storefront.py",
            )
        info = parse_png_info(committed_docs / "og-preview.png")
        self.assertEqual(info["ihdr"]["width"], 1200)
        self.assertEqual(info["ihdr"]["height"], 630)
        assert_relative_links_valid(self, committed_docs)
        for rel in [*HTML_FILES, *GUIDE_FILES]:
            assert_all_scripts_pass_node_check(self, committed_docs / rel)
            txt = (committed_docs / rel).read_text(encoding="utf-8")
            self.assertNotIn("Nguyen Duy", txt)
            self.assertNotIn("Viet Pham", txt)
        src_guides = PROJECT_ROOT / "marketing" / "seo_guides"
        for rel in GUIDE_FILES:
            fname = Path(rel).name
            self.assertEqual(
                (committed_docs / rel).read_bytes(),
                (src_guides / fname).read_bytes(),
                f"Committed docs/{rel} diverges from marketing/seo_guides/{fname}",
            )

    # 24. Regression (FIX-1 & FIX-2): [hidden] CSS rule, zero inline display on [hidden], zero empty <img src="">
    def test_hidden_css_rule_no_inline_display_and_no_empty_img_src(self) -> None:
        build_storefront(output_dir=self.out_dir, env={})
        for rel in HTML_FILES:
            ins = inspect_html(self.out_dir / rel)
            css = "\n".join(ins.styles)
            self.assertRegex(
                css,
                r"\[hidden\]\s*\{\s*display:\s*none\s*!important;\s*\}",
                f"Missing [hidden] {{ display: none !important; }} in {rel}",
            )
            for tag, attrs in ins.hidden_elements:
                style = attrs.get("style", "")
                self.assertNotRegex(
                    style,
                    r"(?i)\bdisplay\s*:",
                    f"Inline display style on [hidden] <{tag} id={attrs.get('id')!r}> in {rel}: {style}",
                )
            for im in ins.images:
                if "src" in im:
                    self.assertTrue(
                        im["src"].strip(),
                        f"Invalid empty <img src=''> found in {rel}: {im}",
                    )

        bc_html = (self.out_dir / "tools/billcraft-lite.html").read_text(encoding="utf-8")
        self.assertIn('id="pv-qr-placeholder" class="qr-row no-print"', bc_html)
        self.assertIn('id="pv-qr-active" class="qr-row" hidden', bc_html)
        self.assertIn('qrImg.removeAttribute("src")', bc_html)
        self.assertIn('if (!qrImg.getAttribute("src")) return;', bc_html)

    # 25. Regression (FIX-3): Mobile 360px layout hardening (.table-scroll, minmax(0, 1fr), static mobile nav)
    def test_mobile_overflow_wrappers_and_minmax_grid_rules(self) -> None:
        build_storefront(output_dir=self.out_dir, env={})
        for rel in HTML_FILES:
            ins = inspect_html(self.out_dir / rel)
            css = "\n".join(ins.styles)
            self.assertIn("scroll-margin-top: 76px", css, f"Missing scroll-margin-top in {rel}")
            self.assertIn("@media (max-width: 720px) { .site-nav { position: static; } }", css)
            self.assertIn(".table-scroll", css)
            self.assertIn("min-width: 0;", css)
            self.assertNotRegex(
                css,
                r"grid-template-columns:\s*1fr\s*;",
                f"Raw grid-template-columns: 1fr; can overflow 360px mobile in {rel}",
            )
            self.assertIn("minmax(0, 1fr)", css)

        sp_html = (self.out_dir / "tools/shopee-hkd-2026.html").read_text(encoding="utf-8")
        self.assertRegex(sp_html, r'<div class="table-scroll">\s*<table class="data-table">')

        sc_html = (self.out_dir / "tools/scope-estimator.html").read_text(encoding="utf-8")
        self.assertRegex(sc_html, r'<div class="table-scroll">\s*<table class="sched">')

        bc_html = (self.out_dir / "tools/billcraft-lite.html").read_text(encoding="utf-8")
        self.assertRegex(bc_html, r'<div class="table-scroll">\s*<table class="pv-table">')

    # 26. Regression (FIX-4): Scope Estimator Largest-Remainder apportionment & null safety
    def test_scope_estimator_hamilton_apportionment_and_null_safety(self) -> None:
        build_storefront(output_dir=self.out_dir, env={})
        sc_engine = extract_script_by_id(self.out_dir / "tools/scope-estimator.html", "ais-scope-engine")
        runner_js = r"""
const vm = require("vm");
const fs = require("fs");
const payload = JSON.parse(fs.readFileSync(0, "utf8"));
const ctx = { globalThis: null }; ctx.globalThis = ctx;
vm.runInNewContext(payload.code, ctx);
const SC = ctx.AISScopeEstimator;

const cases = [
  [{label:"M1", pct:67}, {label:"M2", pct:67}, {label:"M3", pct:66}, {label:"M4", pct:0}],
  [{label:"M1", pct:15}, {label:"M2", pct:25}, {label:"M3", pct:0}],
  [{label:"M1", pct:50}, {label:"M2", pct:50}, {label:"M3", pct:1}, {label:"M4", pct:0}],
  [{label:"M1", pct:0}, {label:"M2", pct:0}, {label:"M3", pct:0}],
  [null, {label:"B", pct:50}, undefined]
];
const normResults = cases.map(c => {
  const n = SC.normalizeMilestones(c);
  const est = SC.calcScopeEstimate({ baseBudget: 10000001, rushFeePct: 0, milestones: n });
  return {
    pcts: n.map(x => x.pct),
    sum: n.reduce((a, x) => a + x.pct, 0),
    valid: est.milestonesValid,
    amtSum: est.milestoneSchedule.reduce((a, x) => a + x.amount, 0)
  };
});

const r5050 = SC.calcScopeEstimate({
  baseBudget: 10000001, rushFeePct: 0,
  milestones: [{label:"M1", pct:50}, {label:"M2", pct:50}, {label:"M3", pct:0}]
});
const r25 = SC.calcScopeEstimate({
  baseBudget: 2, rushFeePct: 0,
  milestones: [{label:"M1", pct:25}, {label:"M2", pct:25}, {label:"M3", pct:25}, {label:"M4", pct:25}]
});
const r30 = SC.calcScopeEstimate({
  baseBudget: 2, rushFeePct: 0,
  milestones: [{label:"M1", pct:30}, {label:"M2", pct:30}, {label:"M3", pct:30}, {label:"M4", pct:10}]
});
const rNull = SC.calcScopeEstimate({
  baseBudget: 10000000, rushFeePct: 0,
  milestones: [null, {label:"B", pct:100}]
});

console.log(JSON.stringify({ normResults, r5050, r25, r30, rNull }));
"""
        proc = subprocess.run(
            ["node", "-e", runner_js],
            input=json.dumps({"code": sc_engine}),
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        res = json.loads(proc.stdout)

        for idx, nr in enumerate(res["normResults"]):
            self.assertEqual(nr["sum"], 100, f"normalizeMilestones case #{idx} failed 100% sum: {nr}")
            self.assertTrue(nr["valid"], f"normalizeMilestones case #{idx} not valid: {nr}")
            self.assertEqual(nr["amtSum"], 10000001, f"case #{idx} amount sum mismatch: {nr}")

        # 0%-weight items stay 0 when rawSum > 0
        self.assertEqual(res["normResults"][0]["pcts"][3], 0)
        self.assertEqual(res["normResults"][1]["pcts"][2], 0)
        self.assertEqual(res["normResults"][2]["pcts"][3], 0)
        self.assertEqual(res["normResults"][3]["pcts"], [34, 33, 33])

        # Exact rounding sum invariant on calcScopeEstimate
        amts_5050 = [m["amount"] for m in res["r5050"]["milestoneSchedule"]]
        self.assertEqual(amts_5050, [5000001, 5000000, 0])
        self.assertEqual(sum(amts_5050), 10000001)

        amts_25 = [m["amount"] for m in res["r25"]["milestoneSchedule"]]
        self.assertEqual(sum(amts_25), 2)
        self.assertEqual(amts_25, [1, 1, 0, 0])

        amts_30 = [m["amount"] for m in res["r30"]["milestoneSchedule"]]
        self.assertEqual(sum(amts_30), 2)

        self.assertTrue(res["rNull"]["milestonesValid"])
        self.assertEqual([m["amount"] for m in res["rNull"]["milestoneSchedule"]], [0, 10000000])

    # 27. Regression (FIX-9): Prototype-chain sector safety, unreachable solver target, finite formatters
    def test_js_edge_case_hardening_prototype_solver_and_formatters(self) -> None:
        build_storefront(output_dir=self.out_dir, env={})
        calc_code = extract_script_by_id(self.out_dir / "tools/shopee-hkd-2026.html", "ais-calc-engine")
        utils_code = extract_script_by_id(self.out_dir / "index.html", "ais-shared-utils")
        runner_js = r"""
const vm = require("vm");
const fs = require("fs");
const payload = JSON.parse(fs.readFileSync(0, "utf8"));

const ctx = { globalThis: null }; ctx.globalThis = ctx;
vm.runInNewContext(payload.calc, ctx);
const C = ctx.AISCalc;

// Mock minimal browser globals to test AISUtils.fmtVnd & fmtNumber
const uCtx = {
  window: null,
  document: {
    readyState: "complete",
    documentElement: { dataset: { lang: "vi" }, lang: "vi" },
    getElementById: () => null,
    addEventListener: () => {}
  },
  localStorage: { getItem: () => null, setItem: () => {} },
  URLSearchParams: URLSearchParams
};
uCtx.window = uCtx;
uCtx.window.location = { search: "", pathname: "/" };
vm.runInNewContext(payload.utils, uCtx);
const U = uCtx.window.AISUtils;

const baseInp = {
  cogs: 90000, platform_fee_pct: 20, fixed_order_fee: 3000, tax_withhold_pct: 1.5,
  voucher_shop: 10000, affiliate_pct: 3.5, pack_cost: 6000, ads_per_order: 25000,
  return_rate_pct: 10, reverse_ship_cost: 20000, damaged_return_pct: 20
};

console.log(JSON.stringify({
  hkdCtor: C.calcHkdTax2026({ shopee: 1500000000, sector: "constructor" }),
  hkdToStr: C.calcHkdTax2026({ shopee: 1500000000, sector: "toString" }),
  hkdProto: C.calcHkdTax2026({ shopee: 1500000000, sector: "__proto__" }),
  svNegProfit: C.solveShopeePrice(Object.assign({}, baseInp, { mode: "profit", target_value: -500000 })),
  svZeroDelivMargin: C.solveShopeePrice(Object.assign({}, baseInp, { mode: "margin", return_rate_pct: 100, target_value: -50 })),
  fmtInf: U.fmtVnd(Infinity),
  fmtNegInf: U.fmtVnd(-Infinity),
  fmtNumNegInf: U.fmtNumber(-Infinity),
  fmtNegZero: U.fmtVnd(-0.1)
}));
"""
        proc = subprocess.run(
            ["node", "-e", runner_js],
            input=json.dumps({"calc": calc_code, "utils": utils_code}),
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        r = json.loads(proc.stdout)

        for key in ("hkdCtor", "hkdToStr", "hkdProto"):
            self.assertEqual(r[key]["sector"], "goods")
            self.assertEqual(r[key]["vat_payable"], 15000000)
            self.assertEqual(r[key]["total_tax_payable"], 20250000)

        self.assertFalse(r["svNegProfit"]["solvable"])
        self.assertIsNone(r["svNegProfit"]["required_price"])
        self.assertFalse(r["svZeroDelivMargin"]["solvable"])
        self.assertIsNone(r["svZeroDelivMargin"]["required_price"])

        self.assertEqual(r["fmtInf"], "0 đ")
        self.assertEqual(r["fmtNegInf"], "0 đ")
        self.assertEqual(r["fmtNumNegInf"], "0")
        self.assertEqual(r["fmtNegZero"], "0 đ")

    # 28. Regression (FIX-5, FIX-6, FIX-7, FIX-8, FIX-10): FX bounds, RFC 8259 JSON, URL/BaseURL, same-layer alias, non-UTF-8 dotenv, bilingual & OG bank label
    def test_security_fx_bounds_json_rfc8259_url_alias_and_dotenv_hardening(self) -> None:
        # FIX-5: _parse_fx_rate realistic bounds (100..1_000_000) & approx_usd_str finite guard
        for bad_fx in ("0", "-100", "0.4", "1e-305", "1e-300", "1e300", "NaN", "inf", "-inf", "abc"):
            self.assertEqual(_parse_fx_rate(bad_fx), DEFAULT_VND_PER_USD, f"Failed fallback for FX={bad_fx}")
        self.assertEqual(_parse_fx_rate("25000"), 25000.0)
        self.assertEqual(approx_usd_str(249000, 1e-305), approx_usd_str(249000, DEFAULT_VND_PER_USD))

        d_fx = Path(self.tmp.name) / "docs_bad_fx"
        build_storefront(output_dir=d_fx, env={"AIS_VND_PER_USD": "1e-305"})
        bad_fx_html = (d_fx / "index.html").read_text(encoding="utf-8")
        self.assertNotIn("~$inf", bad_fx_html.lower())
        self.assertNotIn("1 USD ≈ 0 VND", bad_fx_html)
        self.assertIn("25.850", bad_fx_html)

        # FIX-6: _safe_json_for_script strict RFC 8259 Unicode escapes
        hostile_payload = {"text": "<!-- <script>alert(1)</script> & -->"}
        encoded = _safe_json_for_script(hostile_payload)
        self.assertNotIn("<script>", encoded)
        self.assertNotIn("</script>", encoded)
        self.assertNotIn("<!--", encoded)
        self.assertNotIn("-->", encoded)
        self.assertEqual(json.loads(encoded), hostile_payload)

        # FIX-7: _sanitize_http_url & _sanitize_base_url hardening
        for bad_url in (
            "https://:80/",
            "https://:443/pay",
            "https://evil.com:notaport/kofi",
            "https://evil.com/a\\b",
            "https://.evil.com/",
            "https://evil.com./",
            "https://a..b.com/",
        ):
            self.assertEqual(_sanitize_http_url(bad_url), "", f"Expected rejection for {bad_url}")

        for bad_base in (
            "https://evil.com/path?a=1&b=2",
            "https://evil.com/path#frag",
            "https://evil.com/path?",
            "https://:80/",
            "https://evil.com/a\\b",
        ):
            self.assertEqual(_sanitize_base_url(bad_base), DEFAULT_SITE_BASE_URL, f"Expected fallback for {bad_base}")

        # FIX-8: Same-layer alias resolution & non-UTF-8 parse_dotenv resilience
        cfg_alias = load_config(env={"PAYHIP_STORE_URL": "", "PAYHIP_URL": "https://payhip.com/x"})
        self.assertEqual(cfg_alias.payhip_url, "https://payhip.com/x")
        cfg_kofi_alias = load_config(env={"KOFI_PAGE_URL": "", "KOFI_URL": "https://ko-fi.com/x"})
        self.assertEqual(cfg_kofi_alias.kofi_url, "https://ko-fi.com/x")
        cfg_blank_override = load_config(
            env={"PAYHIP_STORE_URL": ""},
            environ={"PAYHIP_STORE_URL": "https://old.example"},
        )
        self.assertEqual(cfg_blank_override.payhip_url, "")

        bad_dotenv = Path(self.tmp.name) / ".env_binary"
        bad_dotenv.write_bytes(b"VALID=1\nBAD=\xff\xfe\x80\nOWNER_ZALO=0987654321\n")
        parsed_bin = parse_dotenv(bad_dotenv)
        self.assertEqual(parsed_bin.get("VALID"), "1")
        self.assertEqual(parsed_bin.get("OWNER_ZALO"), "0987654321")

        # FIX-10: Dynamic bank display name in OG PNG + EN bilingual labels
        png_mb = generate_og_preview_png(load_config(env={"VIETQR_BANK_ID": "MB"}))
        png_vcb = generate_og_preview_png(load_config(env={"VIETQR_BANK_ID": "VCB"}))
        self.assertNotEqual(png_mb, png_vcb, "OG PNG should reflect custom VIETQR_BANK_ID dynamically")

        build_storefront(output_dir=self.out_dir, env={})
        idx_html = (self.out_dir / "index.html").read_text(encoding="utf-8")
        sp_html = (self.out_dir / "tools/shopee-hkd-2026.html").read_text(encoding="utf-8")
        sc_html = (self.out_dir / "tools/scope-estimator.html").read_text(encoding="utf-8")
        self.assertIn("Break-Even ROAS", idx_html)
        self.assertIn("Est. Annual Tax (>10B — No 30% PIT Cut)", idx_html)
        self.assertIn("Shopee Standard (~19.5%)", sp_html)
        self.assertIn("1B VND Threshold (Decree 68/141/2026)", sp_html)
        self.assertIn("Bilingual VI + EN", sc_html)

    # 29. Regression (Iter-3 DEFECT-1 & DEFECT-4): Fractional USD precision & 1e308 overflow safety
    def test_scope_estimator_fractional_usd_and_overflow_invariants(self) -> None:
        build_storefront(output_dir=self.out_dir, env={})
        sc_engine = extract_script_by_id(self.out_dir / "tools/scope-estimator.html", "ais-scope-engine")
        runner_js = r"""
const vm = require("vm");
const fs = require("fs");
const payload = JSON.parse(fs.readFileSync(0, "utf8"));
const ctx = { globalThis: null }; ctx.globalThis = ctx;
vm.runInNewContext(payload.code, ctx);
const SC = ctx.AISScopeEstimator;

const f1 = SC.calcScopeEstimate({
  baseBudget: 100.5, rushFeePct: 0,
  milestones: [{label:"M1", pct:50}, {label:"M2", pct:50}]
});
const f2 = SC.calcScopeEstimate({
  baseBudget: 99.99, rushFeePct: 0,
  milestones: [{label:"M1", pct:40}, {label:"M2", pct:30}, {label:"M3", pct:30}]
});
const f3 = SC.calcScopeEstimate({
  baseBudget: 10.5, rushFeePct: 15,
  milestones: [{label:"M1", pct:50}, {label:"M2", pct:50}]
});
const f4_usd = SC.calcScopeEstimate({
  currency: "USD", baseBudget: 100, rushFeePct: 15.5,
  milestones: [{label:"M1", pct:33}, {label:"M2", pct:33}, {label:"M3", pct:34}]
});

const normHuge2 = SC.normalizeMilestones([{label:"A", pct:1e308}, {label:"B", pct:1e308}]);
const normMax3 = SC.normalizeMilestones([
  {label:"A", pct:Number.MAX_VALUE},
  {label:"B", pct:Number.MAX_VALUE},
  {label:"C", pct:Number.MAX_VALUE}
]);

const estHuge = SC.calcScopeEstimate({
  baseBudget: 1e308, rushFeePct: 200, killFeePct: 100,
  extraRevisions: 1e9, feePerRevision: 1e308, extraHours: 1e9, hourlyRate: 1e308,
  milestones: [{label:"A", pct:50}, {label:"B", pct:50}]
});
const estHugeUsd = SC.calcScopeEstimate({
  currency: "USD", baseBudget: 1e308, rushFeePct: 200,
  milestones: [{label:"A", pct:33}, {label:"B", pct:33}, {label:"C", pct:34}]
});
const estHugeUnnorm = SC.calcScopeEstimate({
  baseBudget: 1e308, rushFeePct: 200,
  milestones: [{label:"A", pct:1e308}, {label:"B", pct:1e308}]
});

function allFiniteEstimate(e) {
  const nums = [
    e.baseBudget, e.rushFeePct, e.rushFeeAmount, e.totalWithRush,
    e.killFeePct, e.killFeeAmount, e.extraRevisions, e.feePerRevision,
    e.extraHours, e.hourlyRate, e.changeRequestCost, e.grandTotalWithChanges,
    e.milestoneSumPct
  ].concat(e.milestoneSchedule.map(m => m.amount)).concat(e.milestoneSchedule.map(m => m.pct));
  return nums.every(Number.isFinite);
}

console.log(JSON.stringify({
  f1, f2, f3, f4_usd,
  normHuge2Pcts: normHuge2.map(x => x.pct),
  normMax3Pcts: normMax3.map(x => x.pct),
  estHugeFinite: allFiniteEstimate(estHuge),
  estHugeSumEq: estHuge.milestoneSchedule.reduce((a, m) => a + m.amount, 0) === estHuge.totalWithRush,
  estHugeUsdFinite: allFiniteEstimate(estHugeUsd),
  estHugeUsdSumEq: estHugeUsd.milestoneSchedule.reduce((a, m) => a + m.amount, 0) === estHugeUsd.totalWithRush,
  estHugeUnnormFinite: allFiniteEstimate(estHugeUnnorm)
}));
"""
        proc = subprocess.run(
            ["node", "-e", runner_js],
            input=json.dumps({"code": sc_engine}),
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        r = json.loads(proc.stdout)

        # Fractional USD sum invariants
        self.assertEqual(r["f1"]["totalWithRush"], 100.5)
        self.assertEqual([m["amount"] for m in r["f1"]["milestoneSchedule"]], [50.25, 50.25])
        self.assertEqual(sum(m["amount"] for m in r["f1"]["milestoneSchedule"]), r["f1"]["totalWithRush"])

        self.assertEqual(r["f2"]["totalWithRush"], 99.99)
        self.assertEqual([m["amount"] for m in r["f2"]["milestoneSchedule"]], [39.99, 30, 30])
        self.assertAlmostEqual(sum(m["amount"] for m in r["f2"]["milestoneSchedule"]), r["f2"]["totalWithRush"], places=9)

        self.assertEqual(r["f3"]["rushFeeAmount"], 1.58)
        self.assertEqual(r["f3"]["totalWithRush"], 12.08)
        self.assertEqual([m["amount"] for m in r["f3"]["milestoneSchedule"]], [6.04, 6.04])
        self.assertAlmostEqual(sum(m["amount"] for m in r["f3"]["milestoneSchedule"]), r["f3"]["totalWithRush"], places=9)

        self.assertEqual(r["f4_usd"]["rushFeeAmount"], 15.5)
        self.assertEqual(r["f4_usd"]["totalWithRush"], 115.5)
        self.assertEqual([m["amount"] for m in r["f4_usd"]["milestoneSchedule"]], [38.12, 38.11, 39.27])
        self.assertAlmostEqual(sum(m["amount"] for m in r["f4_usd"]["milestoneSchedule"]), 115.5, places=9)

        # Huge finite weight & budget overflow guards
        self.assertEqual(r["normHuge2Pcts"], [50, 50])
        self.assertEqual(sum(r["normHuge2Pcts"]), 100)
        self.assertEqual(r["normMax3Pcts"], [34, 33, 33])
        self.assertEqual(sum(r["normMax3Pcts"]), 100)
        self.assertTrue(r["estHugeFinite"])
        self.assertTrue(r["estHugeSumEq"])
        self.assertTrue(r["estHugeUsdFinite"])
        self.assertTrue(r["estHugeUsdSumEq"])
        self.assertTrue(r["estHugeUnnormFinite"])

    # 30. Regression (Iter-3 DEFECT-2 & DEFECT-3): Zero -0 formatting & clamped #sc-free-revs
    def test_no_negative_zero_formatting_and_free_revs_clamp(self) -> None:
        build_storefront(output_dir=self.out_dir, env={})
        sp_html = (self.out_dir / "tools/shopee-hkd-2026.html").read_text(encoding="utf-8")
        bc_html = (self.out_dir / "tools/billcraft-lite.html").read_text(encoding="utf-8")
        sc_html = (self.out_dir / "tools/scope-estimator.html").read_text(encoding="utf-8")

        # Shopee/HKD must pass negated numbers into U.fmtVnd (never manual "-" + U.fmtVnd)
        self.assertIn("U.fmtVnd(-res.sunk_loss)", sp_html)
        self.assertIn("U.fmtVnd(-res.pit_reduction_amount)", sp_html)
        self.assertIn("U.fmtVnd(-s.sunk_loss)", sp_html)
        self.assertIn("U.fmtVnd(-h.pit_reduction_amount)", sp_html)
        self.assertNotIn('(res.sunk_loss > 0 ? "-" : "")', sp_html)
        self.assertNotIn('(res.pit_reduction_amount > 0 ? "-" : "")', sp_html)

        # BillCraft discount must pass -totals.discountAmount into formatMoney
        self.assertIn("formatMoney(-totals.discountAmount, currency)", bc_html)
        self.assertNotIn('(totals.discountAmount > 0 ? "-" : "")', bc_html)

        # Scope Estimator clamps #sc-free-revs and passes currency into calcScopeEstimate
        self.assertIn("Number.isFinite(rawFree) && rawFree > 0 ? Math.floor(rawFree) : 0", sc_html)
        self.assertIn("currency: currency,", sc_html)

        # Execute real formatMoney (BillCraft), fmtMoney (Scope), and AISUtils.fmtVnd in Node.js
        utils_code = extract_script_by_id(self.out_dir / "index.html", "ais-shared-utils")
        bc_app_code = extract_script_by_id(self.out_dir / "tools/billcraft-lite.html", "ais-billcraft-app")
        sc_app_code = extract_script_by_id(self.out_dir / "tools/scope-estimator.html", "ais-scope-app")

        bc_fn_match = re.search(r"function formatMoney\(amount, currency\) \{.*?\n  \}", bc_app_code, re.S)
        sc_fn_match = re.search(r"function fmtMoney\(amount, currency\) \{.*?\n  \}", sc_app_code, re.S)
        self.assertIsNotNone(bc_fn_match, "Could not locate formatMoney in billcraft-lite.html")
        self.assertIsNotNone(sc_fn_match, "Could not locate fmtMoney in scope-estimator.html")

        runner_js = r"""
const vm = require("vm");
const fs = require("fs");
const payload = JSON.parse(fs.readFileSync(0, "utf8"));

const uCtx = {
  window: null,
  document: {
    readyState: "complete",
    documentElement: { dataset: { lang: "vi" }, lang: "vi" },
    getElementById: () => null,
    addEventListener: () => {}
  },
  localStorage: { getItem: () => null, setItem: () => {} },
  URLSearchParams: URLSearchParams
};
uCtx.window = uCtx;
uCtx.window.location = { search: "", pathname: "/" };
vm.runInNewContext(payload.utils, uCtx);
const U = uCtx.window.AISUtils;

const fnCtx = { U };
vm.runInNewContext(payload.bcFn + "\n" + payload.scFn, fnCtx);

console.log(JSON.stringify({
  vndNegSmall: U.fmtVnd(-0.1),
  vndNegZero: U.fmtVnd(-0),
  bcNegZeroUsd: fnCtx.formatMoney(-0, "USD"),
  bcTinyNegUsd: fnCtx.formatMoney(-0.001, "USD"),
  bcTinyNegVnd: fnCtx.formatMoney(-0.1, "VND"),
  bcTinyNegJpy: fnCtx.formatMoney(-0.1, "JPY"),
  bcNegUsd: fnCtx.formatMoney(-10.5, "USD"),
  bcNegVnd: fnCtx.formatMoney(-350000, "VND"),
  scNegZeroUsd: fnCtx.fmtMoney(-0, "USD"),
  scTinyNegUsd: fnCtx.fmtMoney(-0.001, "USD"),
  scTinyNegVnd: fnCtx.fmtMoney(-0.1, "VND"),
  scNegUsd: fnCtx.fmtMoney(-10.5, "USD")
}));
"""
        proc = subprocess.run(
            ["node", "-e", runner_js],
            input=json.dumps({
                "utils": utils_code,
                "bcFn": bc_fn_match.group(0),
                "scFn": sc_fn_match.group(0),
            }),
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        r = json.loads(proc.stdout)

        self.assertEqual(r["vndNegSmall"], "0 đ")
        self.assertEqual(r["vndNegZero"], "0 đ")
        self.assertEqual(r["bcNegZeroUsd"], "$0.00")
        self.assertEqual(r["bcTinyNegUsd"], "$0.00")
        self.assertEqual(r["bcTinyNegVnd"], "0 VNĐ")
        self.assertEqual(r["bcTinyNegJpy"], "¥0")
        self.assertEqual(r["bcNegUsd"], "-$10.50")
        self.assertEqual(r["bcNegVnd"], "-350.000 VNĐ")
        self.assertEqual(r["scNegZeroUsd"], "$0")
        self.assertEqual(r["scTinyNegUsd"], "$0")
        self.assertEqual(r["scTinyNegVnd"], "0 VNĐ")
        self.assertEqual(r["scNegUsd"], "-$10.5")

    # 31. Regression (Iter-3 Polish): Zero-cost margin solver, change listeners, EN checkout VND, Hero break-even
    def test_polish_zero_cost_margin_solver_change_listeners_and_ui_consistency(self) -> None:
        build_storefront(output_dir=self.out_dir, env={})
        idx_html = (self.out_dir / "index.html").read_text(encoding="utf-8")
        sp_html = (self.out_dir / "tools/shopee-hkd-2026.html").read_text(encoding="utf-8")
        calc_code = extract_script_by_id(self.out_dir / "tools/shopee-hkd-2026.html", "ais-calc-engine")

        # Change listeners attached alongside input
        self.assertIn('document.getElementById(hkdIds[h]).addEventListener("change", renderQuickHkd);', idx_html)
        self.assertIn('pitInputs[k].addEventListener("change", renderPit);', sp_html)

        # EN checkout suffix & Hero Quick Shopee exact break-even handling
        self.assertIn('(lang === "en" ? " VND (~$" : " VNĐ (~$")', idx_html)
        self.assertIn('res.expected_profit >= -1e-9 ? "val-pos" : "val-neg"', idx_html)
        self.assertIn("else if (isBreakEven)", idx_html)

        runner_js = r"""
const vm = require("vm");
const fs = require("fs");
const payload = JSON.parse(fs.readFileSync(0, "utf8"));
const ctx = { globalThis: null }; ctx.globalThis = ctx;
vm.runInNewContext(payload.code, ctx);
const C = ctx.AISCalc;

const zeroCost = {
  cogs: 0, platform_fee_pct: 18.5, fixed_order_fee: 0, tax_withhold_pct: 1.5,
  voucher_shop: 10000, affiliate_pct: 0, pack_cost: 0, ads_per_order: 0,
  return_rate_pct: 0, reverse_ship_cost: 0, damaged_return_pct: 0
};
const m20 = C.solveShopeePrice(Object.assign({}, zeroCost, { mode: "margin", target_value: 20 }));
const m0 = C.solveShopeePrice(Object.assign({}, zeroCost, { mode: "margin", target_value: 0 }));
const m80 = C.solveShopeePrice(Object.assign({}, zeroCost, { mode: "margin", target_value: 80 }));
const m80Check = m80.solvable ? C.calcShopeeOrder(Object.assign({}, zeroCost, { price: m80.required_price })) : null;
const m0Check = m0.solvable ? C.calcShopeeOrder(Object.assign({}, zeroCost, { price: m0.required_price })) : null;

console.log(JSON.stringify({ m20, m0, m80, m80Check, m0Check }));
"""
        proc = subprocess.run(
            ["node", "-e", runner_js],
            input=json.dumps({"code": calc_code}),
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        r = json.loads(proc.stdout)

        self.assertFalse(r["m20"]["solvable"])
        self.assertIsNone(r["m20"]["required_price"])
        self.assertTrue(r["m0"]["solvable"])
        self.assertEqual(r["m0"]["required_price"], 10000)
        self.assertEqual(r["m0Check"]["expected_margin_pct"], 0)
        self.assertTrue(r["m80"]["solvable"])
        self.assertEqual(r["m80"]["required_price"], 10001)
        self.assertAlmostEqual(r["m80Check"]["expected_margin_pct"], 80.0, places=6)

    # 32. F24: Verbatim SEO guides copy into custom output_dir, dual JSON-LD & ais_funnel_v1 telemetry
    def test_f24_seo_guides_verbatim_parity_jsonld_and_custom_output_dir(self) -> None:
        custom_out = Path(self.tmp.name) / "custom_guides_site"
        res = build_storefront(output_dir=custom_out, env={})
        self.assertEqual(res["guides_count"], 3)
        self.assertEqual(sorted(res["files_written"]), EXPECTED_FILES)

        src_dir = PROJECT_ROOT / "marketing" / "seo_guides"
        for rel in GUIDE_FILES:
            fname = Path(rel).name
            dst = custom_out / rel
            self.assertTrue(dst.is_file(), f"Missing copied guide {rel}")
            self.assertEqual(
                dst.read_bytes(),
                (src_dir / fname).read_bytes(),
                f"Guide {rel} was not copied verbatim byte-for-byte",
            )
            ins = inspect_html(dst)
            self.assertGreaterEqual(len(ins.json_ld_scripts), 2, f"Expected Article + FAQPage JSON-LD in {rel}")
            types = {json.loads(raw).get("@type") for raw in ins.json_ld_scripts}
            self.assertIn("Article", types)
            self.assertIn("FAQPage", types)
            txt = dst.read_text(encoding="utf-8")
            self.assertIn("ais_funnel_v1", txt)
        assert_relative_links_valid(self, custom_out)

    # 33. F24: Storefront index #guides bilingual section, funnel tracking & harmonized contract copy
    def test_f24_index_bilingual_guides_section_tracking_and_contract_wording(self) -> None:
        build_storefront(output_dir=self.out_dir, env={})
        idx_path = self.out_dir / "index.html"
        idx_text = idx_path.read_text(encoding="utf-8")
        ins = inspect_html(idx_path)

        # Bilingual #guides section, nav link & footer links
        self.assertIn("guides", ins.ids)
        self.assertIn("Hướng dẫn chi tiết 2026", idx_text)
        self.assertIn("In-Depth 2026 Guides", idx_text)
        nav_guide_links = [a for a in ins.anchors if a.get("href") == "#guides"]
        self.assertGreaterEqual(len(nav_guide_links), 1)
        for rel in GUIDE_FILES:
            matching = [a for a in ins.anchors if a.get("href") == rel]
            self.assertGreaterEqual(len(matching), 2, f"Expected card + footer links to {rel}")
            self.assertTrue(
                any(a.get("data-track") == "guide_open" for a in matching),
                f"Missing data-track='guide_open' on {rel}",
            )

        # Harmonized Freelance Scope Shield Pro contract count (2 bilingual templates + Change Order)
        self.assertIn(
            "Kèm sẵn 2 mẫu hợp đồng song ngữ VI/EN + Phụ lục Change Order (contract-vi.md &amp; contract-en.md)",
            idx_text,
        )
        self.assertIn(
            "Includes 2 bilingual VI/EN contract templates + Change Order Addendum (contract-vi.md &amp; contract-en.md)",
            idx_text,
        )
        self.assertNotIn("3 mẫu hợp đồng", idx_text)
        self.assertNotIn("3 ready-to-edit", idx_text)

        src_text = (PROJECT_ROOT / "scripts" / "build_storefront.py").read_text(encoding="utf-8")
        self.assertNotIn("3 mẫu hợp đồng", src_text)
        self.assertNotIn("3 ready-to-edit", src_text)

    # 34. F24: Graceful fallback when guides_source_dir is missing (zero crash, 4-URL sitemap, zero dead links)
    def test_f24_missing_guides_source_dir_graceful_fallback(self) -> None:
        missing_src = Path(self.tmp.name) / "nonexistent_guides_dir"
        out_missing = Path(self.tmp.name) / "docs_no_guides"
        res = build_storefront(output_dir=out_missing, env={}, guides_source_dir=missing_src)
        self.assertEqual(res["guides_count"], 0)
        self.assertFalse((out_missing / "guides").exists())
        self.assertEqual(
            sorted(res["files_written"]),
            sorted(f for f in EXPECTED_FILES if not f.startswith("guides/")),
        )

        sm_root = ET.fromstring((out_missing / "sitemap.xml").read_text(encoding="utf-8"))
        ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        locs = [el.text for el in sm_root.findall("s:url/s:loc", ns)]
        self.assertEqual(len(locs), 4)
        self.assertTrue(all("/guides/" not in (u or "") for u in locs))

        idx_ins = inspect_html(out_missing / "index.html")
        self.assertNotIn("guides", idx_ins.ids)
        self.assertFalse(any(a.get("href") == "#guides" for a in idx_ins.anchors))
        assert_relative_links_valid(self, out_missing)

    # 35. T3-R4: Blank-key unquoted inline `# comment` returns empty while quoted `#` values remain intact
    def test_t3_r4_blank_key_inline_comment_returns_empty_preserving_quoted_hash(self) -> None:
        self.assertEqual(_parse_dotenv_value("   # leave empty unless verified"), "")
        self.assertEqual(_parse_dotenv_value("# comment without leading space"), "")
        self.assertEqual(_parse_dotenv_value("\t# tabbed comment"), "")
        self.assertEqual(_parse_dotenv_value('"#quoted"'), "#quoted")
        self.assertEqual(_parse_dotenv_value("'#single-quoted'"), "#single-quoted")
        self.assertEqual(_parse_dotenv_value("https://payhip.com/demo#section # live"), "https://payhip.com/demo#section")

        dotenv_file = Path(self.tmp.name) / ".env.blank_comment"
        dotenv_file.write_text(
            "VIETQR_ACCOUNT_NAME=   # leave empty unless verified\n"
            "BLANK_NO_SPACE=#immediate comment\n"
            'FOO="#quoted"\n'
            "BAR='#single'\n"
            "PAYHIP_URL=https://payhip.com/demo#section\n",
            encoding="utf-8",
        )
        parsed = parse_dotenv(dotenv_file)
        self.assertEqual(parsed["VIETQR_ACCOUNT_NAME"], "")
        self.assertEqual(parsed["BLANK_NO_SPACE"], "")
        self.assertEqual(parsed["FOO"], "#quoted")
        self.assertEqual(parsed["BAR"], "#single")
        self.assertEqual(parsed["PAYHIP_URL"], "https://payhip.com/demo#section")

        cfg = load_config(env=None, dotenv_path=dotenv_file, environ={})
        self.assertEqual(cfg.account_name, "")


if __name__ == "__main__":
    unittest.main()

