"""Tier 1 E2E (Happy-Path): Value-First Storefront, Free Live Tools, VietQR UX & SEO (F16–F19)."""

from __future__ import annotations

import json
import re
import unittest
import xml.etree.ElementTree as ET

from tests.e2e._browser import (
    OfflineBrowserSession,
    assert_no_horizontal_overflow,
    click_action,
    diff_rendered_lines,
    has_vnd_near,
    parse_roas_values,
    set_input_value,
)
from tests.e2e._helpers import (
    CANONICAL_OFFERS,
    DEFAULT_ACCOUNT_NO,
    DEFAULT_EMAIL,
    DEFAULT_VND_PER_USD,
    DEFAULT_ZALO,
    REPO_ROOT,
    REQUIRED_STOREFRONT_FILES,
    IsolatedStudioEnv,
    StaticSiteServer,
    assert_file_exists,
    assert_repo_dirs_unchanged,
    contains_vnd_amount,
    extract_vietqr_urls,
    find_broken_relative_links,
    has_tax_disclaimer,
    import_contract_symbol,
    parse_html_doc,
    parse_json_stdout,
    parse_png_header,
    snapshot_repo_dirs,
    validate_all_inline_scripts,
)
from tests.e2e._math_oracle import (
    SHOPEE_TIKTOK_VECTORS,
    oracle_shopee_tiktok_expected_profit,
    round_2dp,
    round_vnd,
)

BUILD_STOREFRONT_SCRIPT = REPO_ROOT / "scripts" / "build_storefront.py"


def _build_to_sandbox(sandbox: IsolatedStudioEnv, overrides: dict[str, str] | None = None) -> dict:
    build_fn = import_contract_symbol("scripts.build_storefront", "build_storefront", "[F16/Contract §3]")
    env = sandbox.clean_env(overrides)
    return build_fn(output_dir=sandbox.docs_dir, env=env)


class TestTier1StorefrontToolsVietQRSSEO(unittest.TestCase):
    """Tier 1 feature coverage for F16, F17, F18, F19."""

    def test_t1_sf_01_build_storefront_cli_and_python_api_contract(self) -> None:
        """[F16, Contract §3] CLI --output-dir --json and Python API build_storefront() emit all 9 required artifacts."""
        assert_file_exists(BUILD_STOREFRONT_SCRIPT, "[F16]")
        before = snapshot_repo_dirs()
        with IsolatedStudioEnv() as sandbox:
            out_cli = sandbox.root / "docs_cli"
            proc = sandbox.run_cli(
                ["--output-dir", str(out_cli), "--json"],
                script=BUILD_STOREFRONT_SCRIPT,
            )
            cli_data = parse_json_stdout(proc, "[F16/Contract §3] scripts/build_storefront.py --json")
            for k in ("output_dir", "files_written", "offers_count", "tools_count"):
                self.assertIn(k, cli_data, f"[F16/Contract §3] Missing CLI JSON key {k!r}: {cli_data}")
            self.assertGreaterEqual(int(cli_data["offers_count"]), 6)
            self.assertGreaterEqual(int(cli_data["tools_count"]), 3)
            for rel in REQUIRED_STOREFRONT_FILES:
                self.assertTrue((out_cli / rel).exists(), f"[F16/F19] CLI build missing {rel}")

            api_data = _build_to_sandbox(sandbox)
            for k in ("output_dir", "files_written", "offers_count", "tools_count"):
                self.assertIn(k, api_data, f"[F16/Contract §3] Missing Python API key {k!r}: {api_data}")
            for rel in REQUIRED_STOREFRONT_FILES:
                self.assertTrue((sandbox.docs_dir / rel).exists(), f"[F16/F19] API build missing {rel}")
        assert_repo_dirs_unchanged(before, context="[F16] build_storefront isolation")

    def test_t1_sf_02_bilingual_vi_en_toggle_and_pricing_ladder(self) -> None:
        """[F16, §1] Storefront provides VI/EN toggle, all 6 offers, 99k/249k/590k/890k ladder & 25,850 FX."""
        with IsolatedStudioEnv() as sandbox:
            _build_to_sandbox(sandbox, {"AIS_VND_PER_USD": "25850"})
            html_text = (sandbox.docs_dir / "index.html").read_text(encoding="utf-8")
            doc = parse_html_doc(html_text)
            lower = html_text.lower()

            # Genuine VI/EN language switcher control + JS switching + real VI & EN copy
            has_lang_button = any(
                re.search(r"\ben\b|english|vi\s*/\s*en|tiếng anh", b["text"], re.I)
                for b in doc.buttons
            )
            has_lang_select = any(
                inp.get("_tag") == "select"
                and any(k in (inp.get("id", "") + inp.get("aria-label", "")).lower() for k in ("lang", "ngon", "language"))
                for inp in doc.inputs
            )
            self.assertTrue(
                has_lang_button or has_lang_select,
                "[F16] Storefront missing real VI/EN switcher control (button or select)",
            )
            self.assertTrue(
                ("data-en" in lower or "data-lang" in lower or "lang-en" in lower or "setlang" in lower)
                and any(w in lower for w in ("thanh toán", "miễn phí", "công cụ"))
                and any(w in lower for w in ("free", "offline", "checkout", "bundle")),
                "[F16] Storefront missing genuine bilingual VI + EN content and switching markup",
            )
            # All 3 pricing tiers + 50% deposits
            for amt in (99000, 249000, 590000, 890000):
                self.assertTrue(
                    contains_vnd_amount(html_text, amt),
                    f"[F16/Contract §1] Storefront missing canonical price {amt:,} VND",
                )
            self.assertTrue(
                contains_vnd_amount(html_text, 295000) or contains_vnd_amount(html_text, 445000),
                "[F16/Contract §1] Storefront missing 50% setup deposit pricing (295k / 445k)",
            )
            # All 6 canonical offer memos / slugs
            for slug, offer in CANONICAL_OFFERS.items():
                self.assertTrue(
                    offer["memo"] in html_text or slug in lower,
                    f"[F16/Contract §1] Storefront missing offer {slug} / {offer['memo']}",
                )
            # Accurate 25,850 FX rate USD equivalents (within ±$0.15)
            usd_vals = [float(m) for m in re.findall(r"\$\s*(\d+(?:\.\d{1,2})?)", html_text)]
            self.assertTrue(
                any(abs(u - round(249000 / DEFAULT_VND_PER_USD, 2)) <= 0.15 for u in usd_vals),
                f"[F16/Contract §1] Missing accurate ~$9.60/$9.63 USD conversion for 249k at 25,850 FX; found USD={usd_vals[:15]}",
            )

    def test_t1_sf_03_trust_elements_faq_guarantee_svg_disclaimer_telemetry(self) -> None:
        """[F16, §5] 7-day guarantee, FAQ, feature comparison, SVG previews, tax disclaimer & zero 3rd-party trackers."""
        with IsolatedStudioEnv() as sandbox:
            _build_to_sandbox(sandbox)
            html_text = (sandbox.docs_dir / "index.html").read_text(encoding="utf-8")
            doc = parse_html_doc(html_text)
            lower = html_text.lower()

            self.assertTrue(
                "7 ngày" in lower or "7-day" in lower or "7 day" in lower,
                "[F16] Missing 7-day refund guarantee on storefront",
            )
            self.assertTrue("faq" in lower or "câu hỏi thường gặp" in lower, "[F16] Missing FAQ section")
            self.assertGreaterEqual(doc.svg_count, 1, "[F16] Missing inline <svg> visual previews")
            self.assertTrue(
                has_tax_disclaimer(html_text),
                "[F16/Guardrail #5] Storefront index.html missing mandatory Vietnam 2026 tax disclaimer",
            )
            for tracker in (
                "google-analytics.com",
                "googletagmanager.com",
                "connect.facebook.net",
                "fbevents.js",
                "hotjar.com",
            ):
                self.assertNotIn(
                    tracker,
                    lower,
                    f"[F16] Privacy violation: third-party tracker {tracker!r} found in storefront",
                )

    def test_t1_sf_04_zero_broken_internal_links_and_valid_js(self) -> None:
        """[F16, F17] All 4 built HTML pages have UTF-8 charset, viewport, zero broken relative links, and valid JS."""
        with IsolatedStudioEnv() as sandbox:
            _build_to_sandbox(sandbox)
            pages = [
                sandbox.docs_dir / "index.html",
                sandbox.docs_dir / "tools" / "shopee-hkd-2026.html",
                sandbox.docs_dir / "tools" / "billcraft-lite.html",
                sandbox.docs_dir / "tools" / "scope-estimator.html",
            ]
            for page_path in pages:
                assert_file_exists(page_path, "[F16/F17]")
                text = page_path.read_text(encoding="utf-8")
                doc = parse_html_doc(text)
                self.assertTrue(
                    any("charset" in m for m in doc.metas),
                    f"[F16/F17] Missing <meta charset> in {page_path.name}",
                )
                self.assertTrue(
                    any(m.get("name", "").lower() == "viewport" for m in doc.metas),
                    f"[F16/F17] Missing <meta name='viewport'> in {page_path.name}",
                )
                broken = find_broken_relative_links(page_path, sandbox.docs_dir)
                self.assertEqual(broken, [], f"[F16/F17] Broken relative links in {page_path.name}: {broken}")
                validate_all_inline_scripts(text, label=str(page_path.relative_to(sandbox.docs_dir)))

    def test_t1_sf_05_embedded_quick_calculator_present(self) -> None:
        """[F17] Storefront index.html embeds an interactive zero-login quick calculator before checkout."""
        with IsolatedStudioEnv() as sandbox:
            _build_to_sandbox(sandbox)
            doc = parse_html_doc((sandbox.docs_dir / "index.html").read_text(encoding="utf-8"))
            self.assertGreaterEqual(
                len(doc.inputs),
                2,
                f"[F17] Expected interactive quick-calculator inputs on index.html, found {len(doc.inputs)}",
            )
            self.assertGreaterEqual(
                len(doc.executable_inline_scripts()),
                1,
                "[F17] Missing interactive client-side JS on index.html",
            )

    def test_t1_sf_06_free_tool_shopee_hkd_2026_complete(self) -> None:
        """[F17, §5] docs/tools/shopee-hkd-2026.html covers Shopee/TikTok fees, 1.5%, 1B HKD, S1a/S2a, PIT & disclaimer."""
        with IsolatedStudioEnv() as sandbox:
            _build_to_sandbox(sandbox)
            tool = assert_file_exists(sandbox.docs_dir / "tools" / "shopee-hkd-2026.html", "[F17]")
            text = tool.read_text(encoding="utf-8")
            lower = text.lower()
            doc = parse_html_doc(text)

            self.assertGreaterEqual(len(doc.inputs), 4, "[F17] shopee-hkd-2026.html needs interactive inputs")
            validate_all_inline_scripts(text, label="tools/shopee-hkd-2026.html")
            vis_lower = doc.visible_text.lower()
            for kw in ("shopee", "tiktok", "s1a", "s2a", "roas"):
                self.assertIn(kw, vis_lower, f"[F17/§5] shopee-hkd-2026.html visible UI missing {kw!r}")
            self.assertRegex(
                doc.visible_text,
                r"1[.,]5\s*%",
                "[F17/§5] shopee-hkd-2026.html visible UI missing 1.5% platform-withheld tax rate",
            )
            self.assertTrue(
                "1000000000" in text or "1.000.000.000" in text or "1,000,000,000" in text or "1e9" in lower or "1 tỷ" in lower,
                "[F17/§5] shopee-hkd-2026.html missing 1 tỷ VND HKD threshold",
            )
            self.assertTrue(
                has_tax_disclaimer(text),
                "[F17/Guardrail #5] shopee-hkd-2026.html missing mandatory tax disclaimer",
            )
            self.assertTrue(
                any("../index.html" in a.get("href", "") or a.get("href", "") == "../" for a in doc.links),
                "[F17] shopee-hkd-2026.html missing back-link / upgrade CTA to ../index.html",
            )

    def test_t1_sf_07_free_tool_billcraft_lite_complete(self) -> None:
        """[F17] docs/tools/billcraft-lite.html has interactive invoice inputs, print CSS, VietQR & upgrade link."""
        with IsolatedStudioEnv() as sandbox:
            _build_to_sandbox(sandbox)
            tool = assert_file_exists(sandbox.docs_dir / "tools" / "billcraft-lite.html", "[F17]")
            text = tool.read_text(encoding="utf-8")
            doc = parse_html_doc(text)

            self.assertGreaterEqual(len(doc.inputs), 3, "[F17] billcraft-lite.html needs interactive invoice inputs")
            self.assertIn("@media print", doc.all_css, "[F17] billcraft-lite.html missing @media print styling")
            self.assertIn("vietqr", text.lower(), "[F17] billcraft-lite.html missing VietQR preview")
            validate_all_inline_scripts(text, label="tools/billcraft-lite.html")
            self.assertTrue(
                any("../index.html" in a.get("href", "") or a.get("href", "") == "../" for a in doc.links),
                "[F17] billcraft-lite.html missing back-link / upgrade CTA to ../index.html",
            )

    def test_t1_sf_08_free_tool_scope_estimator_complete(self) -> None:
        """[F17] docs/tools/scope-estimator.html has scope/milestone/CR inputs, copy/export action & upgrade link."""
        with IsolatedStudioEnv() as sandbox:
            _build_to_sandbox(sandbox)
            tool = assert_file_exists(sandbox.docs_dir / "tools" / "scope-estimator.html", "[F17]")
            text = tool.read_text(encoding="utf-8")
            lower = text.lower()
            doc = parse_html_doc(text)

            self.assertGreaterEqual(len(doc.inputs), 3, "[F17] scope-estimator.html needs interactive inputs")
            self.assertTrue(
                any(k in lower for k in ("milestone", "đợt", "change", "phát sinh", "scope")),
                "[F17] scope-estimator.html missing scope/milestone/change-request terminology",
            )
            self.assertTrue(
                len(doc.buttons) >= 1 and any(k in lower for k in ("copy", "sao chép", "export", "xuất")),
                "[F17] scope-estimator.html missing copy/export action",
            )
            validate_all_inline_scripts(text, label="tools/scope-estimator.html")
            self.assertTrue(
                any("../index.html" in a.get("href", "") or a.get("href", "") == "../" for a in doc.links),
                "[F17] scope-estimator.html missing back-link / upgrade CTA to ../index.html",
            )

    def test_t1_sf_09_mobile_first_vietqr_checkout_ux_and_contacts(self) -> None:
        """[F18, §1] Un-squished VietQR (>=220px, object-fit:contain/height:auto), all 6 crisp memos, copy/download/Zalo/mailto."""
        with IsolatedStudioEnv() as sandbox:
            _build_to_sandbox(sandbox)
            html_text = (sandbox.docs_dir / "index.html").read_text(encoding="utf-8")
            doc = parse_html_doc(html_text)
            css = doc.all_css.lower()

            urls = extract_vietqr_urls(html_text)
            self.assertTrue(urls, "[F18] No img.vietqr.io URLs found on storefront")
            self.assertTrue(
                any(DEFAULT_ACCOUNT_NO in u and "mb" in u.lower() for u in urls),
                f"[F18] VietQR URLs missing MB + {DEFAULT_ACCOUNT_NO}: {urls[:4]}",
            )
            # Aspect-ratio squish fix
            self.assertTrue(
                "object-fit" in css or "height: auto" in css or "height:auto" in css or "aspect-ratio" in css,
                "[F18] CSS missing object-fit:contain / height:auto to prevent 540x640 VietQR squish",
            )
            # All 6 crisp untruncated memos verbatim
            for slug, offer in CANONICAL_OFFERS.items():
                memo = offer["memo"]
                self.assertLessEqual(len(memo), 25)
                self.assertIn(memo, html_text, f"[F18/Contract §1] Storefront missing exact memo {memo!r} ({slug})")

            # 1-tap Copy, Download QR, Zalo, pre-filled mailto
            lower = html_text.lower()
            self.assertTrue(
                "copy" in lower or "sao chép" in lower,
                "[F18] Storefront missing 1-tap Copy controls for STK/Memo/Amount",
            )
            self.assertTrue(
                "download" in lower or "tải qr" in lower or "tải mã" in lower,
                "[F18] Storefront missing Download QR control",
            )
            self.assertTrue(
                any(f"zalo.me/{DEFAULT_ZALO}" in a.get("href", "") for a in doc.links),
                f"[F18] Storefront missing clickable https://zalo.me/{DEFAULT_ZALO} link",
            )
            self.assertTrue(
                any(
                    f"mailto:{DEFAULT_EMAIL}" in a.get("href", "").lower()
                    and ("subject=" in a.get("href", "").lower() or "body=" in a.get("href", "").lower())
                    for a in doc.links
                ),
                f"[F18] Storefront missing pre-filled mailto:{DEFAULT_EMAIL}?subject=... CTA",
            )
            self.assertIn("@media", css, "[F18] Storefront CSS missing responsive @media rules")

    def test_t1_sf_10_seo_opengraph_twitter_jsonld_favicon_robots_sitemap(self) -> None:
        """[F19] Complete OpenGraph, Twitter Card, canonical, valid JSON-LD, SVG favicon, robots.txt & sitemap.xml."""
        with IsolatedStudioEnv() as sandbox:
            _build_to_sandbox(sandbox)
            html_text = (sandbox.docs_dir / "index.html").read_text(encoding="utf-8")
            doc = parse_html_doc(html_text)

            self.assertTrue(doc.title.strip(), "[F19] Missing <title>")
            meta_names = {m.get("name", "").lower(): m.get("content", "") for m in doc.metas if m.get("name")}
            meta_props = {m.get("property", "").lower(): m.get("content", "") for m in doc.metas if m.get("property")}

            self.assertTrue(meta_names.get("description"), "[F19] Missing meta description")
            for prop in ("og:title", "og:description", "og:type", "og:url", "og:image"):
                self.assertTrue(meta_props.get(prop), f"[F19] Missing OpenGraph meta {prop!r}")
            for tw in ("twitter:card", "twitter:title", "twitter:image"):
                self.assertTrue(
                    meta_names.get(tw) or meta_props.get(tw),
                    f"[F19] Missing Twitter Card meta {tw!r}",
                )
            self.assertTrue(
                any(lt.get("rel", "").lower() == "canonical" and lt.get("href") for lt in doc.link_tags),
                "[F19] Missing <link rel='canonical'>",
            )

            # JSON-LD
            ld_blocks = doc.json_ld_blocks()
            self.assertTrue(ld_blocks, "[F19] Missing <script type='application/ld+json'>")
            ld_parsed = [json.loads(b) for b in ld_blocks]
            ld_str = json.dumps(ld_parsed)
            self.assertIn("schema.org", ld_str.lower(), "[F19] JSON-LD missing schema.org @context")
            self.assertIn("VND", ld_str, "[F19] JSON-LD missing VND offer currency")

            # favicon.svg
            fav_root = ET.fromstring((sandbox.docs_dir / "favicon.svg").read_text(encoding="utf-8"))
            self.assertTrue(fav_root.tag.lower().endswith("svg"), "[F19] favicon.svg root is not <svg>")

            # robots.txt
            robots = (sandbox.docs_dir / "robots.txt").read_text(encoding="utf-8")
            self.assertIn("User-agent:", robots)
            self.assertIn("Sitemap:", robots)
            self.assertIn("sitemap.xml", robots)

            # sitemap.xml
            sm_root = ET.fromstring((sandbox.docs_dir / "sitemap.xml").read_text(encoding="utf-8"))
            self.assertTrue(sm_root.tag.lower().endswith("urlset"), "[F19] sitemap.xml root is not <urlset>")
            locs = [el.text.strip() for el in sm_root.iter() if el.tag.lower().endswith("loc") and el.text]
            self.assertGreaterEqual(len(locs), 4, f"[F19] sitemap.xml should list root + 3 tools, got {locs}")
            for tool_name in ("shopee-hkd-2026.html", "billcraft-lite.html", "scope-estimator.html"):
                self.assertTrue(
                    any(tool_name in loc for loc in locs),
                    f"[F19] sitemap.xml missing {tool_name}: {locs}",
                )

    def test_t1_sf_11_og_preview_png_valid_1200x630_binary(self) -> None:
        """[F19] og-preview.png is a valid binary 1200x630 PNG with valid IHDR CRC32, IDAT & IEND."""
        with IsolatedStudioEnv() as sandbox:
            _build_to_sandbox(sandbox)
            png_path = assert_file_exists(sandbox.docs_dir / "og-preview.png", "[F19]")
            info = parse_png_header(png_path.read_bytes())
            self.assertEqual(info["width"], 1200, f"[F19] og-preview.png width={info['width']} != 1200")
            self.assertEqual(info["height"], 630, f"[F19] og-preview.png height={info['height']} != 630")
            self.assertTrue(info["ihdr_crc_valid"])
            self.assertTrue(info["has_idat"], "[F19] og-preview.png missing IDAT chunk")
            self.assertTrue(info["has_iend"], "[F19] og-preview.png missing IEND chunk")
            self.assertGreater(info["byte_size"], 500, "[F19] og-preview.png suspiciously tiny")

    def test_t1_sf_12_storefront_and_free_tool_live_chromium_ux_vi_en_vietqr_and_math(self) -> None:
        """[F16–F18] Live Chromium E2E on built storefront & tools/shopee-hkd-2026.html: VI/EN toggle, VietQR >=220px & aspect ratio, 375x812 zero overflow, live math & zero pageerror."""
        with IsolatedStudioEnv() as sandbox:
            _build_to_sandbox(sandbox)
            with StaticSiteServer(sandbox.docs_dir) as site:
                with OfflineBrowserSession(allow_loopback=True) as session:
                    # 1. Main Storefront /index.html
                    page = session.open_url(f"{site.base_url}/index.html")
                    session.assert_no_page_errors("[F16] storefront live Chromium load")

                    vi_body = page.locator("body").inner_text()
                    self.assertTrue(
                        any(w in vi_body.lower() for w in ("miễn phí", "thanh toán", "công cụ")),
                        "[F16] Initial storefront body missing Vietnamese copy",
                    )

                    # Click EN toggle -> visible UI lines MUST genuinely translate to English (defeats no-op/label-only toggle)
                    click_action(page, [r"^en$|english"], required=True, req_tag="[F16]")
                    page.wait_for_timeout(120)
                    en_body = page.locator("body").inner_text()
                    self.assertNotEqual(
                        en_body,
                        vi_body,
                        "[F16] Clicking EN toggle on storefront did not change rendered page text",
                    )
                    _, added_en = diff_rendered_lines(vi_body, en_body)
                    added_en_l = added_en.lower()
                    en_markers_found = [
                        w
                        for w in (
                            "free tools",
                            "pricing",
                            "checkout",
                            "pay via",
                            "hero bundle",
                            "one-time payment",
                            "selling price",
                            "frequently asked",
                            "7-day",
                        )
                        if w in added_en_l
                    ]
                    self.assertGreaterEqual(
                        len(en_markers_found),
                        2,
                        f"[F16] EN toggle did not translate visible UI into English (found {en_markers_found!r}); added={added_en[:350]!r}",
                    )
                    vi_nav_markers = ("công cụ miễn phí", "bảng giá", "thanh toán", "câu hỏi thường gặp")
                    vi_present_before = [m for m in vi_nav_markers if m in vi_body.lower()]
                    self.assertGreaterEqual(
                        len(vi_present_before),
                        2,
                        f"[F16] Initial VI storefront missing expected Vietnamese nav/heading markers: {vi_present_before!r}",
                    )
                    leaked_vi = [m for m in vi_present_before if m in en_body.lower()]
                    self.assertEqual(
                        leaked_vi,
                        [],
                        f"[F16] Storefront left Vietnamese nav/section headings untranslated after EN toggle: {leaked_vi!r}",
                    )

                    # Verify rendered VietQR <img> geometry (>=220px width, aspect-ratio preserved)
                    qr_img_info = page.evaluate(
                        """() => {
                            const imgs = Array.from(document.querySelectorAll('img')).filter(
                                i => (i.getAttribute('src') || '').includes('img.vietqr.io')
                            );
                            if (!imgs.length) return null;
                            const img = imgs[0];
                            const s = window.getComputedStyle(img);
                            const r = img.getBoundingClientRect();
                            return {
                                src: img.getAttribute('src') || '',
                                width: Math.max(r.width, parseFloat(s.width) || 0, parseFloat(s.minWidth) || 0),
                                objectFit: s.objectFit || '',
                                heightRule: s.height || '',
                                aspectRatio: s.aspectRatio || '',
                            };
                        }"""
                    )
                    self.assertIsNotNone(qr_img_info, "[F18] No rendered VietQR <img> found on storefront")
                    self.assertGreaterEqual(
                        qr_img_info["width"],
                        220.0,
                        f"[F18] Rendered VietQR width {qr_img_info['width']}px < 220px: {qr_img_info}",
                    )
                    self.assertTrue(
                        qr_img_info["objectFit"] == "contain"
                        or qr_img_info["heightRule"] == "auto"
                        or qr_img_info["aspectRatio"] not in ("", "auto"),
                        f"[F18] VietQR <img> lacks aspect-ratio protection (object-fit:contain/height:auto): {qr_img_info}",
                    )

                    # Mobile 375x812 zero overflow on storefront
                    assert_no_horizontal_overflow(
                        page, viewport=(375, 812), context="[F16/F18] storefront mobile"
                    )

                    # 2. Free Tool /tools/shopee-hkd-2026.html live calculation + mobile check
                    page.set_viewport_size({"width": 1280, "height": 900})
                    session.open_url(f"{site.base_url}/tools/shopee-hkd-2026.html")
                    session.assert_no_page_errors("[F17] shopee-hkd-2026.html live load")

                    vec = SHOPEE_TIKTOK_VECTORS["T1-ST-01"]
                    expected = oracle_shopee_tiktok_expected_profit(vec)
                    set_input_value(page, [r"giá bán|selling\s*price"], str(vec.price), numeric_only=True, required=True, req_tag="[F17]")
                    set_input_value(page, [r"giá vốn|cogs"], str(vec.cogs), numeric_only=True, required=True, req_tag="[F17]")
                    set_input_value(page, [r"tổng phí sàn|platform\s*fee"], str(vec.platform_fee_pct), numeric_only=True, required=True, req_tag="[F17]")
                    set_input_value(page, [r"phí cố định/đơn|fixed\s*order\s*fee|hạ tầng"], str(vec.fixed_order_fee), numeric_only=True, required=True, req_tag="[F17]")
                    set_input_value(page, [r"thuế.*sàn|tax\s*withhold"], str(vec.tax_withhold_pct), numeric_only=True, required=True, req_tag="[F17]")
                    set_input_value(page, [r"voucher"], str(vec.voucher_shop), numeric_only=True, required=True, req_tag="[F17]")
                    set_input_value(page, [r"affiliate|koc"], str(vec.affiliate_pct), numeric_only=True, required=True, req_tag="[F17]")
                    set_input_value(page, [r"đóng gói|packaging"], str(vec.pack_cost), numeric_only=True, required=True, req_tag="[F17]")
                    set_input_value(page, [r"quảng cáo|ads"], str(vec.ads_per_order), numeric_only=True, required=True, req_tag="[F17]")
                    set_input_value(page, [r"tỷ lệ hoàn|return\s*rate"], str(vec.return_rate_pct), numeric_only=True, required=True, req_tag="[F17]")
                    set_input_value(page, [r"ship hoàn|reverse\s*ship"], str(vec.reverse_ship_cost), numeric_only=True, required=True, req_tag="[F17]")
                    set_input_value(page, [r"hàng hoàn bị hư|damaged"], str(vec.damaged_return_pct), numeric_only=True, required=True, req_tag="[F17]")
                    page.wait_for_timeout(150)

                    tool_body = page.locator("body").inner_text()
                    self.assertTrue(
                        has_vnd_near(tool_body, round_vnd(expected.expected_net_profit), tolerance=5),
                        f"[F17/§5] Free tool shopee-hkd-2026.html did not render T1-ST-01 expected profit ≈ {round_vnd(expected.expected_net_profit):,} VND",
                    )
                    assert expected.break_even_roas is not None
                    exp_roas = float(round_2dp(expected.break_even_roas))
                    self.assertTrue(
                        any(abs(r - exp_roas) <= 0.03 for r in parse_roas_values(tool_body)),
                        f"[F17/§5] Free tool shopee-hkd-2026.html did not render Break-even ROAS ≈ {exp_roas:.2f}x",
                    )
                    assert_no_horizontal_overflow(
                        page, viewport=(375, 812), context="[F17] shopee-hkd-2026 mobile"
                    )
                    session.assert_no_page_errors("[F16/F17] storefront & free tool live E2E")


if __name__ == "__main__":
    unittest.main()
