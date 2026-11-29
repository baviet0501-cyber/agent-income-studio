"""Tier 2 E2E (Boundary/Edge/Guardrails): Storefront, VietQR Guardrail #1, USD Fallback Guardrail #2 & SEO (F16–F19)."""

from __future__ import annotations

import re
import unittest
import urllib.parse
import xml.etree.ElementTree as ET

from tests.e2e._helpers import (
    DEFAULT_ACCOUNT_NO,
    DEFAULT_EMAIL,
    REPO_ROOT,
    REQUIRED_STOREFRONT_FILES,
    IsolatedStudioEnv,
    contains_forbidden_holder_name,
    extract_vietqr_urls,
    find_broken_relative_links,
    import_contract_symbol,
    is_dead_href,
    parse_html_doc,
    parse_png_header,
    validate_all_inline_scripts,
)


def _build(sandbox: IsolatedStudioEnv, out_name: str, overrides: dict[str, str] | None = None):
    build_fn = import_contract_symbol("scripts.build_storefront", "build_storefront", "[F16/Contract §3]")
    out_dir = sandbox.root / out_name
    result = build_fn(output_dir=out_dir, env=sandbox.clean_env(overrides))
    return out_dir, result


class TestTier2StorefrontGuardrailsSeo(unittest.TestCase):
    """Tier 2 boundary, edge, and Coordinator Guardrail #1 & #2 tests for F16–F19."""

    def test_t2_sf_01_guardrail_1_unset_vietqr_account_name_no_hardcoded_guess_and_has_verify_note(self) -> None:
        """[Guardrail #1, F18] Unset VIETQR_ACCOUNT_NAME displays MB Bank + 0343814123, zero guessed names, plus verify-recipient note."""
        with IsolatedStudioEnv() as sandbox:
            out_dir, _ = _build(sandbox, "g1_unset", {"VIETQR_ACCOUNT_NAME": ""})
            html_text = (out_dir / "index.html").read_text(encoding="utf-8")
            lower = html_text.lower()

            self.assertIn(DEFAULT_ACCOUNT_NO, html_text, "[Guardrail #1] Missing MB Bank account number 0343814123")
            self.assertTrue("mb bank" in lower or "mbbank" in lower, "[Guardrail #1] Missing MB Bank label")
            # Scan index.html + all built tools/*.html + all products/*/index.html (diacritic-insensitive)
            scan_targets = [
                ("index.html", html_text),
                *[
                    (f"tools/{tp.name}", tp.read_text(encoding="utf-8"))
                    for tp in sorted((out_dir / "tools").glob("*.html"))
                ],
                *[
                    (f"products/{pp.parent.name}/index.html", pp.read_text(encoding="utf-8"))
                    for pp in sorted((REPO_ROOT / "products").glob("*/index.html"))
                ],
            ]
            for label, content in scan_targets:
                bad_hit = contains_forbidden_holder_name(content)
                self.assertIsNone(
                    bad_hit,
                    f"[Guardrail #1] Forbidden unverified holder name {bad_hit!r} found in {label} when VIETQR_ACCOUNT_NAME is unset!",
                )
            for bad_param in ("accountname=none", "accountname=undefined", "accountname=null"):
                self.assertNotIn(bad_param, lower, f"[Guardrail #1] Broken VietQR param {bad_param!r}")

            # Buyer note advising recipient verification in banking app
            self.assertTrue(
                any(
                    kw in lower
                    for kw in (
                        "kiểm tra tên",
                        "xác nhận tên",
                        "tên người nhận",
                        "chủ tài khoản hiển thị",
                        "verify the recipient",
                        "verify recipient",
                        "banking app",
                        "ứng dụng ngân hàng",
                        "app ngân hàng",
                    )
                ),
                "[Guardrail #1] Missing helpful buyer note advising recipient name verification inside banking app",
            )

    def test_t2_sf_02_guardrail_1_set_vietqr_account_name_url_encoded_and_rendered(self) -> None:
        """[Guardrail #1, F18, §3] VIETQR_ACCOUNT_NAME='NGUYEN VAN A' renders on UI and URL-encodes as NGUYEN%20VAN%20A."""
        with IsolatedStudioEnv() as sandbox:
            out_dir, _ = _build(sandbox, "g1_set", {"VIETQR_ACCOUNT_NAME": "NGUYEN VAN A"})
            html_text = (out_dir / "index.html").read_text(encoding="utf-8")
            self.assertIn("NGUYEN VAN A", html_text, "[Guardrail #1] Set VIETQR_ACCOUNT_NAME not rendered on checkout UI")

            urls = extract_vietqr_urls(html_text)
            self.assertTrue(urls, "[Guardrail #1] No VietQR URLs found")
            self.assertTrue(
                any("NGUYEN%20VAN%20A" in u for u in urls),
                f"[Guardrail #1] Expected percent-encoded NGUYEN%20VAN%20A in VietQR URLs: {urls[:3]}",
            )
            for u in urls:
                self.assertNotIn(" ", u, f"[Guardrail #1] Unencoded whitespace in VietQR URL: {u}")
                qs = urllib.parse.parse_qs(urllib.parse.urlsplit(u).query)
                if "accountName" in qs:
                    self.assertEqual(qs["accountName"][0], "NGUYEN VAN A")

    def test_t2_sf_03_guardrail_1_special_chars_and_xss_in_vietqr_account_name(self) -> None:
        """[Guardrail #1, F18] '&' percent-encodes to %26 and raw <script> in VIETQR_ACCOUNT_NAME is HTML-escaped."""
        with IsolatedStudioEnv() as sandbox:
            out_amp, _ = _build(sandbox, "g1_amp", {"VIETQR_ACCOUNT_NAME": "NGUYEN VAN A & CO"})
            html_amp = (out_amp / "index.html").read_text(encoding="utf-8")
            urls_amp = extract_vietqr_urls(html_amp)
            self.assertTrue(urls_amp)
            self.assertTrue(
                any("%26" in u for u in urls_amp),
                f"[Guardrail #1] '&' was not percent-encoded as %26 in VietQR URL: {urls_amp[:3]}",
            )
            decoded = [
                urllib.parse.parse_qs(urllib.parse.urlsplit(u).query).get("accountName", [""])[0]
                for u in urls_amp
            ]
            self.assertIn(
                "NGUYEN VAN A & CO",
                decoded,
                f"[Guardrail #1] parse_qs split accountName at unencoded '&': {decoded}",
            )

            xss_name = "STUDIO <script>alert(1)</script> & CO"
            out_xss, _ = _build(sandbox, "g1_xss", {"VIETQR_ACCOUNT_NAME": xss_name})
            html_xss = (out_xss / "index.html").read_text(encoding="utf-8")
            self.assertNotIn(
                "<script>alert(1)</script>",
                html_xss,
                "[Guardrail #1] Unescaped <script> tag leaked into HTML from VIETQR_ACCOUNT_NAME!",
            )

    def test_t2_sf_04_guardrail_2_unset_payhip_and_kofi_zero_dead_links_and_working_fallback(self) -> None:
        """[Guardrail #2, F16] Unset Payhip/Ko-fi produces zero dead href='#', href='', None/TODO, and working mailto/VietQR fallback."""
        with IsolatedStudioEnv() as sandbox:
            out_dir, _ = _build(
                sandbox,
                "g2_unset",
                {
                    "PAYHIP_STORE_URL": "",
                    "PAYHIP_URL": "",
                    "KOFI_PAGE_URL": "",
                    "KOFI_URL": "",
                },
            )
            html_text = (out_dir / "index.html").read_text(encoding="utf-8")
            doc = parse_html_doc(html_text)
            for a in doc.links:
                href = a.get("href", "").strip()
                self.assertFalse(
                    is_dead_href(href),
                    f"[Guardrail #2] Dead/broken link href={href!r} rendered when Payhip/Ko-fi unset!",
                )
            self.assertNotIn("TODO", doc.visible_text, "[Guardrail #2] 'TODO' placeholder text visible in storefront")
            self.assertNotIn("TBD", doc.visible_text, "[Guardrail #2] 'TBD' placeholder text visible in storefront")
            self.assertTrue(
                any(f"mailto:{DEFAULT_EMAIL}" in a.get("href", "").lower() for a in doc.links),
                f"[Guardrail #2] Missing working mailto:{DEFAULT_EMAIL} fallback when USD URLs unset",
            )
            self.assertTrue(extract_vietqr_urls(html_text), "[Guardrail #2] Missing VietQR fallback")

    def test_t2_sf_05_guardrail_2_both_payhip_and_kofi_configured(self) -> None:
        """[Guardrail #2, F16, §3] Setting PAYHIP_STORE_URL/PAYHIP_URL & KOFI_PAGE_URL/KOFI_URL renders clickable checkout links."""
        payhip_url = "https://payhip.com/teststudio"
        kofi_url = "https://ko-fi.com/teststudio"
        with IsolatedStudioEnv() as sandbox:
            # 1. Primary env vars
            out_dir, _ = _build(
                sandbox,
                "g2_both",
                {"PAYHIP_STORE_URL": payhip_url, "KOFI_PAGE_URL": kofi_url},
            )
            doc = parse_html_doc((out_dir / "index.html").read_text(encoding="utf-8"))
            hrefs = [a.get("href", "") for a in doc.links]
            self.assertTrue(any(payhip_url in h for h in hrefs), "[Guardrail #2] Payhip URL missing from <a> hrefs")
            self.assertTrue(any(kofi_url in h for h in hrefs), "[Guardrail #2] Ko-fi URL missing from <a> hrefs")

            # 2. Alias env vars PAYHIP_URL & KOFI_URL (SCOPE.md Guardrail #2)
            alias_payhip = "https://payhip.com/aliasstudio"
            alias_kofi = "https://ko-fi.com/aliasstudio"
            out_alias, _ = _build(
                sandbox,
                "g2_alias",
                {
                    "PAYHIP_STORE_URL": "",
                    "KOFI_PAGE_URL": "",
                    "PAYHIP_URL": alias_payhip,
                    "KOFI_URL": alias_kofi,
                },
            )
            doc_alias = parse_html_doc((out_alias / "index.html").read_text(encoding="utf-8"))
            hrefs_alias = [a.get("href", "") for a in doc_alias.links]
            self.assertTrue(
                any(alias_payhip in h for h in hrefs_alias),
                "[Guardrail #2] PAYHIP_URL alias not honored by storefront builder",
            )
            self.assertTrue(
                any(alias_kofi in h for h in hrefs_alias),
                "[Guardrail #2] KOFI_URL alias not honored by storefront builder",
            )

    def test_t2_sf_06_guardrail_2_partial_usd_config_and_whitespace_urls(self) -> None:
        """[Guardrail #2, F16] Partial Payhip-only, Ko-fi-only, and whitespace-only configs emit zero dead links."""
        cases = [
            ("payhip_only", {"PAYHIP_STORE_URL": "https://payhip.com/only", "KOFI_PAGE_URL": ""}),
            ("kofi_only", {"PAYHIP_STORE_URL": "", "KOFI_PAGE_URL": "https://ko-fi.com/only"}),
            ("whitespace", {"PAYHIP_STORE_URL": "   ", "KOFI_PAGE_URL": "  \t "}),
        ]
        with IsolatedStudioEnv() as sandbox:
            for name, ov in cases:
                with self.subTest(case=name):
                    out_dir, _ = _build(sandbox, f"g2_{name}", ov)
                    doc = parse_html_doc((out_dir / "index.html").read_text(encoding="utf-8"))
                    hrefs = [a.get("href", "").strip() for a in doc.links]
                    for h in hrefs:
                        self.assertFalse(
                            is_dead_href(h),
                            f"[Guardrail #2] Dead/broken link href={h!r} rendered for case={name}",
                        )
                    if name == "payhip_only":
                        self.assertTrue(any("https://payhip.com/only" in h for h in hrefs))
                    elif name == "kofi_only":
                        self.assertTrue(any("https://ko-fi.com/only" in h for h in hrefs))
                    else:
                        self.assertTrue(any(f"mailto:{DEFAULT_EMAIL}" in h.lower() for h in hrefs))

    def test_t2_sf_07_custom_site_base_url_with_and_without_trailing_slash(self) -> None:
        """[F19, §3] SITE_BASE_URL with/without trailing slash normalizes cleanly (no '//' or missing '/') across SEO files."""
        with IsolatedStudioEnv() as sandbox:
            for tag, base_url in (
                ("no_slash", "https://custom.example.com/shop"),
                ("with_slash", "https://custom.example.com/shop/"),
            ):
                with self.subTest(variant=tag):
                    out_dir, _ = _build(sandbox, f"base_{tag}", {"SITE_BASE_URL": base_url})
                    robots = (out_dir / "robots.txt").read_text(encoding="utf-8")
                    sitemap = (out_dir / "sitemap.xml").read_text(encoding="utf-8")
                    index_html = (out_dir / "index.html").read_text(encoding="utf-8")

                    for label, txt in (("robots.txt", robots), ("sitemap.xml", sitemap), ("index.html", index_html)):
                        self.assertNotIn(
                            "custom.example.com/shop//",
                            txt,
                            f"[F19] Double slash generated in {label} for {base_url}",
                        )
                        self.assertNotIn("shopsitemap.xml", txt)
                        self.assertNotIn("shopog-preview.png", txt)
                    self.assertIn("https://custom.example.com/shop/sitemap.xml", robots)
                    self.assertIn("https://custom.example.com/shop/og-preview.png", index_html)

    def test_t2_sf_08_custom_vnd_per_usd_fx_rate_updates_usd_prices(self) -> None:
        """[F16, §3] Custom AIS_VND_PER_USD=20000 shifts 249,000 VND to ~$12.45 USD (not stuck at $9.60)."""
        with IsolatedStudioEnv() as sandbox:
            out_dir, _ = _build(sandbox, "fx_20k", {"AIS_VND_PER_USD": "20000"})
            html_text = (out_dir / "index.html").read_text(encoding="utf-8")
            self.assertTrue(
                "20,000" in html_text or "20.000" in html_text or "20000" in html_text,
                "[F16] Custom FX rate 20,000 not reflected in storefront",
            )
            usd_vals = [float(m) for m in re.findall(r"\$\s*(\d+(?:\.\d{1,2})?)", html_text)]
            self.assertTrue(
                any(abs(u - 12.45) <= 0.15 for u in usd_vals),
                f"[F16] Expected 249,000/20,000 ≈ $12.45 USD in storefront; found={usd_vals[:15]}",
            )

    def test_t2_sf_09_invalid_vnd_per_usd_env_falls_back_safely(self) -> None:
        """[F16, §3] Invalid AIS_VND_PER_USD ('0', '-25850', 'abc', '') never crashes and safely falls back to 25850."""
        with IsolatedStudioEnv() as sandbox:
            for idx, bad_fx in enumerate(("0", "-25850", "abc", "")):
                with self.subTest(fx=bad_fx):
                    out_dir, res = _build(sandbox, f"bad_fx_{idx}", {"AIS_VND_PER_USD": bad_fx})
                    self.assertTrue((out_dir / "index.html").exists())
                    self.assertGreaterEqual(int(res["offers_count"]), 6)

    def test_t2_sf_10_custom_bank_account_zalo_email_env_overrides(self) -> None:
        """[F18, §3] Custom VIETQR_BANK_ID, VIETQR_ACCOUNT_NO, OWNER_ZALO, OWNER_EMAIL & OWNER_CONTACT propagate cleanly everywhere."""
        with IsolatedStudioEnv() as sandbox:
            out_dir, _ = _build(
                sandbox,
                "custom_contact",
                {
                    "VIETQR_BANK_ID": "VCB",
                    "VIETQR_ACCOUNT_NO": "9988776655",
                    "OWNER_ZALO": "0999888777",
                    "OWNER_EMAIL": "custom@example.com",
                    "OWNER_CONTACT": "Support Desk Custom 24/7",
                },
            )
            html_text = (out_dir / "index.html").read_text(encoding="utf-8")
            doc = parse_html_doc(html_text)
            urls = extract_vietqr_urls(html_text)
            self.assertTrue(
                any("vcb" in u.lower() and "9988776655" in u for u in urls),
                f"[F18] Custom VCB/9988776655 missing from VietQR URLs: {urls[:3]}",
            )
            hrefs = [a.get("href", "") for a in doc.links]
            self.assertTrue(any("zalo.me/0999888777" in h for h in hrefs), "[F18] Custom Zalo link missing")
            self.assertTrue(any("mailto:custom@example.com" in h.lower() for h in hrefs), "[F18] Custom mailto missing")
            self.assertIn(
                "Support Desk Custom 24/7",
                html_text,
                "[F18/Contract §3] OWNER_CONTACT display override not rendered in storefront",
            )

    def test_t2_sf_11_storefront_idempotent_rebuild_into_existing_dir(self) -> None:
        """[F16, F19] Rebuilding twice into the same directory is idempotent with valid PNG/XML and zero duplication."""
        build_fn = import_contract_symbol("scripts.build_storefront", "build_storefront", "[F16]")
        with IsolatedStudioEnv() as sandbox:
            env = sandbox.clean_env()
            build_fn(output_dir=sandbox.docs_dir, env=env)
            first_html = (sandbox.docs_dir / "index.html").read_text(encoding="utf-8")
            build_fn(output_dir=sandbox.docs_dir, env=env)
            second_html = (sandbox.docs_dir / "index.html").read_text(encoding="utf-8")

            self.assertEqual(
                len(first_html),
                len(second_html),
                "[F16] Idempotent rebuild changed index.html length (possible duplicate append)",
            )
            png_info = parse_png_header((sandbox.docs_dir / "og-preview.png").read_bytes())
            self.assertEqual((png_info["width"], png_info["height"]), (1200, 630))
            ET.fromstring((sandbox.docs_dir / "sitemap.xml").read_text(encoding="utf-8"))
            ET.fromstring((sandbox.docs_dir / "favicon.svg").read_text(encoding="utf-8"))

    def test_t2_sf_12_committed_docs_dir_satisfies_guardrails_and_zero_broken_links(self) -> None:
        """[F16–F19, Guardrails #1–#2] Read-only verification of committed <repo>/docs/ artifacts, guardrails & JS syntax."""
        docs_dir = REPO_ROOT / "docs"
        for rel in REQUIRED_STOREFRONT_FILES:
            self.assertTrue(
                (docs_dir / rel).exists(),
                f"[F16–F19] Committed docs/ missing required file: {rel}",
            )

        png_info = parse_png_header((docs_dir / "og-preview.png").read_bytes())
        self.assertEqual((png_info["width"], png_info["height"]), (1200, 630))

        index_html = (docs_dir / "index.html").read_text(encoding="utf-8")
        doc = parse_html_doc(index_html)
        for a in doc.links:
            href = a.get("href", "").strip()
            self.assertFalse(
                is_dead_href(href),
                f"[Guardrail #2] Committed docs/index.html contains dead link href={href!r}",
            )
        self.assertNotIn("TODO", doc.visible_text)

        for rel_html in (
            "index.html",
            "tools/shopee-hkd-2026.html",
            "tools/billcraft-lite.html",
            "tools/scope-estimator.html",
        ):
            p = docs_dir / rel_html
            txt = p.read_text(encoding="utf-8")
            bad_hit = contains_forbidden_holder_name(txt)
            self.assertIsNone(
                bad_hit,
                f"[Guardrail #1] Committed docs/{rel_html} contains unverified account holder name {bad_hit!r}",
            )
            broken = find_broken_relative_links(p, docs_dir)
            self.assertEqual(broken, [], f"[F16/F17] Broken links in committed docs/{rel_html}: {broken}")
            validate_all_inline_scripts(txt, label=f"docs/{rel_html}")

        # Also verify products/*/index.html never hardcode unverified holder names
        for prod_html in sorted((REPO_ROOT / "products").glob("*/index.html")):
            bad_hit = contains_forbidden_holder_name(prod_html.read_text(encoding="utf-8"))
            self.assertIsNone(
                bad_hit,
                f"[Guardrail #1] Product {prod_html.relative_to(REPO_ROOT)} contains unverified holder name {bad_hit!r}",
            )


if __name__ == "__main__":
    unittest.main()
