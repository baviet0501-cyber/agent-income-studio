"""Tier 3 E2E (Cross-Feature Combinations): Catalog <-> Storefront <-> Release Packager <-> MB Bank Parser."""

from __future__ import annotations

import json
import re
import unittest
import urllib.parse

from tests.e2e._helpers import (
    CANONICAL_OFFERS,
    DEFAULT_ACCOUNT_NO,
    DEFAULT_EMAIL,
    DEFAULT_SITE_BASE_URL,
    DEFAULT_VND_PER_USD,
    DOWNLOADABLE_SLUGS,
    LEGACY_MEMO_MAP,
    REPO_ROOT,
    IsolatedStudioEnv,
    assert_file_exists,
    assert_repo_dirs_unchanged,
    contains_vnd_amount,
    extract_status_metrics,
    extract_vietqr_urls,
    has_tax_disclaimer,
    import_contract_symbol,
    inspect_release_zip,
    parse_html_doc,
    parse_json_stdout,
    snapshot_repo_dirs,
)
from tests.e2e._ooxml import inspect_xlsx


class TestTier3CatalogStorefrontParser(unittest.TestCase):
    """Tier 3 cross-feature combination tests spanning M1, M2, M3 & M4 interfaces."""

    def test_t3_01_all_six_storefront_memos_parsed_by_mb_bank_parser(self) -> None:
        """[M1<->M3, Contract §1] Every canonical memo on built storefront parses cleanly via parse_mb_bank_credit_text."""
        build_sf = import_contract_symbol("scripts.build_storefront", "build_storefront", "[T3/M3]")
        parse_mb = import_contract_symbol("orchestrator.integrations", "parse_mb_bank_credit_text", "[T3/M1]")

        with IsolatedStudioEnv() as sandbox:
            build_sf(output_dir=sandbox.docs_dir, env=sandbox.clean_env())
            html_text = (sandbox.docs_dir / "index.html").read_text(encoding="utf-8")

            for slug, offer in CANONICAL_OFFERS.items():
                memo = offer["memo"]
                vnd = offer["price_vnd"]
                self.assertIn(memo, html_text, f"[T3] Storefront missing canonical memo {memo!r} ({slug})")
                self.assertTrue(contains_vnd_amount(html_text, vnd), f"[T3] Storefront missing price {vnd:,} ({slug})")

                bank_alert_text = f"MB Bank: TK 0000111222 GD: +{vnd:,} VND. Noi dung: {memo} ORD123"
                parsed = parse_mb(f"t3-mb-{slug}", bank_alert_text)
                self.assertIsNotNone(parsed, f"[T3] parse_mb_bank_credit_text failed for storefront memo {memo!r}")
                self.assertEqual(parsed.product_slug, slug)
                self.assertEqual(parsed.amount_vnd, vnd)

    def test_t3_02_legacy_memo_tags_resolve_to_packaged_release_slugs(self) -> None:
        """[M1<->M2, Contract §1] All 5 legacy memo tags resolve to slugs actually built by build_all_releases()."""
        parse_mb = import_contract_symbol("orchestrator.integrations", "parse_mb_bank_credit_text", "[T3/M1]")
        build_rel = import_contract_symbol("scripts.build_releases", "build_all_releases", "[T3/M2]")

        with IsolatedStudioEnv() as sandbox:
            releases = build_rel(REPO_ROOT / "products", sandbox.dist_dir)
            built_slugs = {r["slug"] for r in releases}
            for tag, expected_slug in LEGACY_MEMO_MAP.items():
                alert = parse_mb(f"legacy-{tag}", f"MB Bank GD: +99,000 VND ND: {tag} REF9")
                self.assertIsNotNone(alert, f"[T3] Legacy memo {tag!r} failed to parse")
                self.assertEqual(alert.product_slug, expected_slug)
                self.assertIn(
                    alert.product_slug,
                    built_slugs,
                    f"[T3] Legacy memo {tag!r} resolved to {alert.product_slug!r} not in packaged releases {built_slugs}",
                )

    def test_t3_03_storefront_downloadable_offers_match_built_release_zips(self) -> None:
        """[M2<->M3] All 4 downloadable offers exist consistently across built storefront and SHA256-verified ZIPs."""
        build_sf = import_contract_symbol("scripts.build_storefront", "build_storefront", "[T3/M3]")
        build_rel = import_contract_symbol("scripts.build_releases", "build_all_releases", "[T3/M2]")

        with IsolatedStudioEnv() as sandbox:
            build_rel(REPO_ROOT / "products", sandbox.dist_dir)
            build_sf(output_dir=sandbox.docs_dir, env=sandbox.clean_env())
            sf_html = (sandbox.docs_dir / "index.html").read_text(encoding="utf-8")

            for slug in DOWNLOADABLE_SLUGS:
                offer = CANONICAL_OFFERS[slug]
                zp = sandbox.dist_dir / offer["release_zip"]
                info = inspect_release_zip(zp, req_tag=f"[T3/{slug}]")
                self.assertEqual(info["manifest"]["slug"], slug)
                self.assertIn(offer["memo"], sf_html, f"[T3] Memo for packaged ZIP {slug} missing on storefront")

    def test_t3_04_setup_service_50pct_deposits_parse_and_record_cleanly(self) -> None:
        """[M1<->Contract §1] 50% deposits (295k AIS SETUP590, 445k AIS SETUP890) parse and record cleanly into SQLite."""
        parse_mb = import_contract_symbol("orchestrator.integrations", "parse_mb_bank_credit_text", "[T3/M1]")
        with IsolatedStudioEnv() as sandbox:
            deposits = [
                ("setup-may-do-24h", 295000, "AIS SETUP590"),
                ("setup-automation-24h", 445000, "AIS SETUP890"),
            ]
            total_vnd = 0
            for idx, (slug, dep_vnd, memo) in enumerate(deposits, 1):
                alert = parse_mb(f"dep-{idx}", f"MB Bank: TK 0000111222 GD: +{dep_vnd:,} VND ND: {memo} COC50")
                self.assertIsNotNone(alert, f"[T3] Failed to parse 50% deposit memo {memo!r}")
                self.assertEqual(alert.product_slug, slug)
                self.assertEqual(alert.amount_vnd, dep_vnd)
                total_vnd += dep_vnd

                parse_json_stdout(
                    sandbox.run_cli(
                        [
                            "--record-sale-vnd",
                            str(alert.amount_vnd),
                            "--product",
                            alert.product_slug,
                            "--buyer",
                            f"smb{idx}@example.com",
                            "--ref",
                            f"DEP-{idx}",
                            "--verified",
                        ]
                    ),
                    f"[T3] record deposit {slug}",
                )

            st = extract_status_metrics(
                parse_json_stdout(sandbox.run_cli(["--status", "--json"]), "[T3] status after deposits")
            )
            expected_usd = round(total_vnd / DEFAULT_VND_PER_USD, 2)
            self.assertAlmostEqual(st["verified_usd"] or 0.0, expected_usd, delta=0.05)

    def test_t3_05_custom_vietqr_account_name_encoding_consistent_across_storefront_and_builder(self) -> None:
        """[M1<->M3, Guardrail #1] VIETQR_ACCOUNT_NAME='NGUYEN VAN A & CO' encodes identically across storefront & builder."""
        build_sf = import_contract_symbol("scripts.build_storefront", "build_storefront", "[T3/M3]")
        target_name = "NGUYEN VAN A & CO"
        with IsolatedStudioEnv() as sandbox:
            env = sandbox.clean_env({"VIETQR_ACCOUNT_NAME": target_name})
            build_sf(output_dir=sandbox.docs_dir, env=env)
            sf_urls = extract_vietqr_urls((sandbox.docs_dir / "index.html").read_text(encoding="utf-8"))
            self.assertTrue(sf_urls)
            sf_decoded = {
                urllib.parse.parse_qs(urllib.parse.urlsplit(u).query).get("accountName", [""])[0]
                for u in sf_urls
            }
            self.assertIn(target_name, sf_decoded, f"[T3] Storefront VietQR encoding mismatch: {sf_urls[:2]}")

            # Also verify main.py --once builder packaging respects same bank + accountName env cleanly
            proc = sandbox.run_cli(
                ["--once", "--force", "--niche", "billcraft-pro"],
                env_overrides={
                    "VIETQR_BANK_ID": "MB",
                    "VIETQR_ACCOUNT_NO": "0000999888",
                    "VIETQR_ACCOUNT_NAME": target_name,
                },
            )
            self.assertEqual(proc.returncode, 0, f"[T3] --once --niche billcraft-pro failed: {proc.stderr[:300]}")
            sales_pages = list(sandbox.dist_dir.rglob("*vietqr*.html"))
            self.assertTrue(
                sales_pages,
                f"[T3] ProductBuilderAgent did not generate *vietqr*.html in {sandbox.dist_dir}",
            )
            pb_urls = extract_vietqr_urls(sales_pages[0].read_text(encoding="utf-8"))
            self.assertTrue(pb_urls, f"[T3] No VietQR URLs found in {sales_pages[0]}")
            pb_decoded = {
                urllib.parse.parse_qs(urllib.parse.urlsplit(u).query).get("accountName", [""])[0]
                for u in pb_urls
            }
            self.assertIn(target_name, pb_decoded, f"[T3] ProductBuilder VietQR encoding mismatch: {pb_urls[:2]}")

    def test_t3_06_distribution_kits_and_readme_align_with_catalog_and_storefront(self) -> None:
        """[M3<->M4] distribution/*.md, README.md, and built storefront align on pricing (99k/249k/590k/890k) and contacts."""
        build_sf = import_contract_symbol("scripts.build_storefront", "build_storefront", "[T3/M3]")
        dist_dir = assert_file_exists(REPO_ROOT / "distribution", "[T3/M4]")
        readme_path = assert_file_exists(REPO_ROOT / "README.md", "[T3/M4]")

        docs_combined = "\n".join(
            p.read_text(encoding="utf-8")
            for p in list(sorted(dist_dir.glob("*.md"))) + [readme_path]
        )
        with IsolatedStudioEnv() as sandbox:
            build_sf(output_dir=sandbox.docs_dir, env=sandbox.clean_env())
            sf_html = (sandbox.docs_dir / "index.html").read_text(encoding="utf-8")

        for token in (DEFAULT_EMAIL, DEFAULT_ACCOUNT_NO, DEFAULT_SITE_BASE_URL.rstrip("/")):
            self.assertIn(token, docs_combined, f"[T3] M4 docs/README missing {token!r}")
            self.assertIn(token, sf_html, f"[T3] M3 storefront missing {token!r}")

        for price in (99000, 249000, 590000, 890000):
            self.assertTrue(contains_vnd_amount(sf_html, price), f"[T3] Storefront missing {price:,}")
            short_k = f"{price // 1000}k"
            self.assertTrue(
                contains_vnd_amount(docs_combined, price) or short_k in docs_combined.lower(),
                f"[T3] Distribution kits/README missing price {price:,} / {short_k}",
            )

    def test_t3_07_main_cli_package_all_and_build_storefront_coexist_cleanly(self) -> None:
        """[M1<->M2<->M3] main.py --package-all and --build-storefront succeed sequentially in temp dirs without repo mutation."""
        before = snapshot_repo_dirs()
        with IsolatedStudioEnv() as sandbox:
            p_pkg = sandbox.run_cli(["--package-all", "--dist-dir", str(sandbox.dist_dir)])
            self.assertEqual(p_pkg.returncode, 0, f"[T3] --package-all failed: {p_pkg.stderr[:300]}")
            p_sf = sandbox.run_cli(["--build-storefront", "--output-dir", str(sandbox.docs_dir)])
            self.assertEqual(p_sf.returncode, 0, f"[T3] --build-storefront failed: {p_sf.stderr[:300]}")

            for slug in DOWNLOADABLE_SLUGS:
                inspect_release_zip(sandbox.dist_dir / f"{slug}-release.zip", req_tag="[T3]")
            self.assertTrue((sandbox.docs_dir / "index.html").exists())
            self.assertTrue((sandbox.docs_dir / "og-preview.png").exists())
        assert_repo_dirs_unchanged(before, context="[T3] package-all + build-storefront")

    def test_t3_08_free_tools_upgrade_ctas_align_with_storefront_offers(self) -> None:
        """[M3/F16<->F17] All 3 built free tools resolve #anchor upgrade CTAs into index.html and visibly promote 99k Pro & 249k Combo."""
        build_sf = import_contract_symbol("scripts.build_storefront", "build_storefront", "[T3/M3]")
        with IsolatedStudioEnv() as sandbox:
            build_sf(output_dir=sandbox.docs_dir, env=sandbox.clean_env())
            idx_html = (sandbox.docs_dir / "index.html").read_text(encoding="utf-8")
            idx_ids = set(re.findall(r'\bid=["\']([^"\']+)["\']', idx_html))

            for tool_name in ("shopee-hkd-2026.html", "billcraft-lite.html", "scope-estimator.html"):
                p = assert_file_exists(sandbox.docs_dir / "tools" / tool_name, "[T3/F17]")
                doc = parse_html_doc(p.read_text(encoding="utf-8"))
                vis = doc.visible_text

                back_hrefs = [
                    a.get("href", "")
                    for a in doc.links
                    if "../index.html" in a.get("href", "") or a.get("href", "") == "../"
                ]
                self.assertTrue(back_hrefs, f"[T3] {tool_name} missing CTA link back to ../index.html")
                frags = [h.split("#", 1)[1] for h in back_hrefs if "#" in h]
                self.assertTrue(frags, f"[T3] {tool_name} missing targeted ../index.html#<offer> upgrade CTA anchor")
                for frag in frags:
                    self.assertIn(
                        frag,
                        idx_ids,
                        f"[T3] {tool_name} upgrade CTA anchor #{frag} missing in built storefront index.html",
                    )

                self.assertTrue(
                    contains_vnd_amount(vis, 99000) or bool(re.search(r"\b99k\b", vis, re.I)),
                    f"[T3] {tool_name} visible UI missing 99k / 99,000 VND single Pro tier CTA",
                )
                self.assertTrue(
                    contains_vnd_amount(vis, 249000) or bool(re.search(r"\b249k\b", vis, re.I)),
                    f"[T3] {tool_name} visible UI missing 249k / 249,000 VND Hero Combo tier CTA",
                )
                self.assertRegex(
                    vis,
                    re.compile(r"\bpro\b", re.I),
                    f"[T3] {tool_name} visible UI missing word-boundary 'Pro' upgrade CTA",
                )
                self.assertRegex(
                    vis,
                    re.compile(r"\bcombo\b", re.I),
                    f"[T3] {tool_name} visible UI missing word-boundary 'Combo' upgrade CTA",
                )

    def test_t3_09_reference_only_tax_disclaimer_consistent_across_all_tax_surfaces(self) -> None:
        """[M2<->M3, Guardrail #5] Mandatory reference-only tax disclaimer exists on ALL 4 tax surfaces (docs, tool, Pro app, .xlsx)."""
        build_sf = import_contract_symbol("scripts.build_storefront", "build_storefront", "[T3/Guardrail #5]")
        with IsolatedStudioEnv() as sandbox:
            build_sf(output_dir=sandbox.docs_dir, env=sandbox.clean_env())

            surfaces = [
                ("docs/index.html", (sandbox.docs_dir / "index.html").read_text(encoding="utf-8")),
                (
                    "docs/tools/shopee-hkd-2026.html",
                    assert_file_exists(sandbox.docs_dir / "tools" / "shopee-hkd-2026.html", "[T3]").read_text(encoding="utf-8"),
                ),
                (
                    "products/smallshop-profit-margin-calc/index.html",
                    assert_file_exists(REPO_ROOT / "products" / "smallshop-profit-margin-calc" / "index.html", "[T3]").read_text(encoding="utf-8"),
                ),
                (
                    "products/combo-tong-ket-2026/So_S1a_S2a_HKD_TT152_2025.xlsx",
                    inspect_xlsx(REPO_ROOT / "products" / "combo-tong-ket-2026" / "So_S1a_S2a_HKD_TT152_2025.xlsx", req_tag="[T3]").all_text,
                ),
            ]
            for name, content in surfaces:
                self.assertTrue(
                    has_tax_disclaimer(content),
                    f"[T3/Guardrail #5] Missing mandatory reference-only Vietnam 2026 tax disclaimer on {name}",
                )

    def test_t3_10_distribution_draft_and_quality_audit_product_specific_for_all_slugs(self) -> None:
        """[M1/F4<->F5] Running cycles for billcraft, scope-shield, and shopmargin produces product-specific drafts & passing audits."""
        with IsolatedStudioEnv() as sandbox:
            expectations = [
                ("billcraft-pro", ("billcraft", "hóa đơn", "invoice"), ()),
                ("freelance-scope-shield-kit", ("scope", "freelance", "hợp đồng", "contract"), ("billcraft",)),
                ("smallshop-profit-margin-calc", ("margin", "shopee", "tiktok", "hkd", "lợi nhuận"), ("billcraft",)),
            ]
            for slug, must_any, must_none in expectations:
                data = parse_json_stdout(
                    sandbox.run_cli(["--once", "--force", "--niche", slug]),
                    f"[T3] --once --niche {slug}",
                )
                draft_str = json.dumps(data.get("drafts") or [], ensure_ascii=False).lower()
                self.assertTrue(
                    any(k in draft_str for k in must_any),
                    f"[T3/F4] Drafts for {slug} lack product-specific terms {must_any}: {draft_str[:300]}",
                )
                for bad in must_none:
                    self.assertNotIn(bad, draft_str, f"[T3/F4] Drafts for {slug} leaked {bad!r} copy")
                self.assertIs(
                    (data.get("audit") or {}).get("passed"),
                    True,
                    f"[T3/F5] Curated {slug} failed QualityAuditAgent: {data.get('audit')}",
                )


if __name__ == "__main__":
    unittest.main()
