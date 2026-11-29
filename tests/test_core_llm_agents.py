"""Unit tests for F3 (LLMClient), F4 (DistributionDraftAgent & ListingCopyAgent), F5 (QualityAuditAgent), F6 (ProductBuilderAgent)."""

from __future__ import annotations

import hashlib
import io
import json
import lzma
import os
import stat
import struct
import tempfile
import unittest
import urllib.error
import urllib.parse
import zipfile
import zlib
from pathlib import Path
from unittest import mock

from orchestrator.agents import (
    CANONICAL_OFFERS,
    DistributionDraftAgent,
    ListingCopyAgent,
    MarketResearchAgent,
    ProductBuilderAgent,
    QualityAuditAgent,
    _validate_html_tags,
)
from orchestrator.config import Settings
from orchestrator.llm import LLMClient, TelegramNotifier, _sanitize_error, extract_gemini_text
from orchestrator.models import ListingPackage, MarketBrief, ProductArtifact

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _make_settings(tmp_path: Path, **overrides: object) -> Settings:
    base = dict(
        root_dir=PROJECT_ROOT,
        data_dir=tmp_path / "data",
        db_path=tmp_path / "data" / "studio.db",
        output_dir=tmp_path / "dist",
        llm_provider="offline",
        gemini_api_key="",
        gemini_model="gemini-3.8-flash",
        openai_api_key="",
        openai_base_url="https://api.openai.com/v1",
        openai_model="gpt-4o-mini",
        revenue_goal_usd=100.0,
        primary_channel="kofi_vietqr",
        max_runs_per_day=4,
        max_llm_calls_per_run=5,
        cycle_interval_seconds=60,
        telegram_bot_token="",
        telegram_chat_id="",
        kofi_verification_token="",
        payhip_webhook_secret="",
        dashboard_host="127.0.0.1",
        dashboard_port=0,
        live_signals_enabled=False,
    )
    base.update(overrides)
    return Settings(**base)  # type: ignore[arg-type]


class _FakeHTTPResponse:
    def __init__(self, payload: dict, status: int = 200) -> None:
        self._body = json.dumps(payload).encode("utf-8")
        self.status = status

    def read(self) -> bytes:
        return self._body

    def __enter__(self) -> "_FakeHTTPResponse":
        return self

    def __exit__(self, *args: object) -> None:
        return None


class LlmAndAgentsTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    # --- F3: LLMClient & Gemini 3.8 Flash ---

    def test_gemini_filters_thought_parts_uses_header_auth_and_2400_tokens(self) -> None:
        settings = _make_settings(
            self.tmp_path,
            llm_provider="gemini",
            gemini_api_key="super-secret-gemini-key",
            gemini_model="gemini-3.8-flash",
        )
        client = LLMClient(settings)
        captured: dict = {}

        def fake_urlopen(req, timeout=30):
            captured["url"] = req.full_url
            captured["headers"] = dict(req.header_items())
            captured["body"] = json.loads(req.data.decode("utf-8"))
            return _FakeHTTPResponse(
                {
                    "candidates": [
                        {
                            "finishReason": "STOP",
                            "content": {
                                "parts": [
                                    {"text": "Internal chain of thought...", "thought": True},
                                    {"text": "Clean visible output copy."},
                                ]
                            },
                        }
                    ]
                }
            )

        with mock.patch("urllib.request.urlopen", side_effect=fake_urlopen):
            resp = client.generate("sys", "usr", "fallback")

        self.assertFalse(resp.used_fallback)
        self.assertEqual(resp.text, "Clean visible output copy.")
        self.assertNotIn("Internal chain of thought", resp.text)
        self.assertNotIn("key=", captured["url"])
        headers_lower = {k.lower(): v for k, v in captured["headers"].items()}
        self.assertEqual(headers_lower.get("x-goog-api-key"), "super-secret-gemini-key")
        self.assertEqual(captured["body"]["generationConfig"]["maxOutputTokens"], 2400)

    def test_gemini_thought_only_and_network_errors_log_sanitized_warnings(self) -> None:
        settings = _make_settings(
            self.tmp_path,
            llm_provider="gemini",
            gemini_api_key="secret-xyz-123",
        )
        client = LLMClient(settings)

        # Thought-only response must raise internally, log warning, and return fallback
        thought_only = _FakeHTTPResponse(
            {
                "candidates": [
                    {
                        "finishReason": "MAX_TOKENS",
                        "content": {"parts": [{"text": "Only thinking", "thought": True}]},
                    }
                ]
            }
        )
        with (
            mock.patch("urllib.request.urlopen", return_value=thought_only),
            self.assertLogs("orchestrator.llm", level="WARNING") as logs,
        ):
            resp = client.generate("sys", "usr", "safe-fallback")

        self.assertTrue(resp.used_fallback)
        self.assertEqual(resp.text, "safe-fallback")
        self.assertIn("thought-only", resp.error)
        self.assertIn("thought-only", client.last_error)
        self.assertTrue(any("thought-only" in line for line in logs.output))

        # HTTP 500 leaking API key in message must be redacted in logs & last_error
        err_fp = io.BytesIO(b"Upstream error with secret-xyz-123 exposed")
        http_err = urllib.error.HTTPError(
            "https://example.invalid", 500, "Server Error", {}, err_fp
        )
        with (
            mock.patch("urllib.request.urlopen", side_effect=http_err),
            self.assertLogs("orchestrator.llm", level="WARNING") as logs2,
        ):
            resp2 = client.generate("sys", "usr", "fallback-2")

        self.assertTrue(resp2.used_fallback)
        self.assertEqual(resp2.text, "fallback-2")
        self.assertNotIn("secret-xyz-123", resp2.error)
        self.assertNotIn("secret-xyz-123", client.last_error)
        self.assertIn("[REDACTED]", resp2.error)
        self.assertFalse(any("secret-xyz-123" in line for line in logs2.output))

        # extract_gemini_text rejects missing candidates
        with self.assertRaises(ValueError):
            extract_gemini_text({"candidates": [], "promptFeedback": {"blockReason": "SAFETY"}})

    def test_openai_structured_content_budget_cap_and_telegram_redaction(self) -> None:
        settings = _make_settings(
            self.tmp_path,
            llm_provider="openai",
            openai_api_key="sk-secret-openai",
            max_llm_calls_per_run=1,
            telegram_bot_token="tg-secret-token",
            telegram_chat_id="12345",
        )
        client = LLMClient(settings)
        openai_resp = _FakeHTTPResponse(
            {
                "choices": [
                    {
                        "message": {
                            "reasoning_content": "hidden reasoning",
                            "content": [{"type": "text", "text": "Clean OpenAI output"}],
                        }
                    }
                ]
            }
        )
        with mock.patch("urllib.request.urlopen", return_value=openai_resp):
            r1 = client.generate("sys", "usr", "fb")
        self.assertFalse(r1.used_fallback)
        self.assertEqual(r1.text, "Clean OpenAI output")

        # Second call hits budget cap
        r2 = client.generate("sys", "usr", "budget-fb")
        self.assertTrue(r2.used_fallback)
        self.assertEqual(r2.model, "budget-capped-fallback")

        # TelegramNotifier logs sanitized error on URLError
        notifier = TelegramNotifier(settings)
        with (
            mock.patch(
                "urllib.request.urlopen",
                side_effect=urllib.error.URLError("Failed for tg-secret-token"),
            ),
            self.assertLogs("orchestrator.llm", level="WARNING") as logs,
        ):
            ok = notifier.send("hello")
        self.assertFalse(ok)
        self.assertNotIn("tg-secret-token", notifier.last_error)
        self.assertIn("[REDACTED]", notifier.last_error)
        self.assertFalse(any("tg-secret-token" in line for line in logs.output))

    # --- F4: Product-Accurate DistributionDraftAgent & ListingCopyAgent ---

    def test_distribution_draft_agent_is_product_accurate_for_all_six_offers_and_calls_llm_for_en(self) -> None:
        settings = _make_settings(
            self.tmp_path,
            payhip_store_url="https://payhip.com/agentstudio",
        )
        llm = LLMClient(settings)
        researcher = MarketResearchAgent(llm, settings=settings)
        dist_agent = DistributionDraftAgent(llm, settings=settings)
        copy_agent = ListingCopyAgent(llm, settings=settings)

        for slug in CANONICAL_OFFERS:
            brief = researcher.run(niche_hint=slug)
            bundle_dir = self.tmp_path / "dummy" / slug
            bundle_dir.mkdir(parents=True, exist_ok=True)
            artifact = ProductArtifact(
                slug=slug,
                bundle_dir=str(bundle_dir),
                zip_path=str(self.tmp_path / f"{slug}.zip"),
                files_created=[],
                summary="test",
            )
            listing = copy_agent.run(brief, artifact)
            drafts = dist_agent.run(brief, listing)
            self.assertEqual(len(drafts), 2)
            vi_draft, en_draft = drafts[0], drafts[1]

            self.assertEqual(vi_draft.language, "vi")
            self.assertEqual(en_draft.language, "en")
            self.assertIn(brief.vietqr_memo, vi_draft.title + "\n" + vi_draft.body + "\n" + vi_draft.call_to_action)
            self.assertIn("https://payhip.com/agentstudio", en_draft.call_to_action)

            if slug != "billcraft-pro":
                # Guarantee ZERO hardcoded BillCraft-only leakage
                self.assertNotIn("Tạo hóa đơn / báo giá song ngữ", vi_draft.body)
                self.assertNotIn("local invoice history", en_draft.body)

        # Verify DistributionDraftAgent calls LLM for BOTH VI and EN drafts
        mock_llm = mock.Mock()
        mock_llm.generate.side_effect = [
            mock.Mock(text="VI LLM Draft"),
            mock.Mock(text="EN LLM Draft"),
        ]
        dist_with_mock = DistributionDraftAgent(mock_llm, settings=settings)
        brief = researcher.run(niche_hint="smallshop-profit-margin-calc")
        dummy_listing = ListingPackage(
            slug=brief.slug,
            title_en=brief.title,
            title_vi=brief.title,
            tagline_en="",
            tagline_vi="",
            description_en="desc",
            description_vi="desc",
            price_usd=brief.suggested_price_usd,
            price_vnd=brief.suggested_price_vnd,
            faq_markdown="",
            listing_file="",
        )
        drafts = dist_with_mock.run(brief, dummy_listing)
        self.assertEqual(mock_llm.generate.call_count, 2)
        self.assertEqual(drafts[0].body, "VI LLM Draft")
        self.assertEqual(drafts[1].body, "EN LLM Draft")

    # --- F5 & F6: QualityAuditAgent & ProductBuilderAgent ---

    def test_quality_audit_passes_real_products_and_rejects_stubs_and_defects(self) -> None:
        settings = _make_settings(self.tmp_path)
        llm = LLMClient(settings)
        researcher = MarketResearchAgent(llm, settings=settings)
        builder = ProductBuilderAgent(settings)
        copy_agent = ListingCopyAgent(llm, settings=settings)
        auditor = QualityAuditAgent()

        # 1. Real curated billcraft-pro MUST pass 100/100
        bc_brief = researcher.run(niche_hint="billcraft-pro")
        bc_artifact = builder.run(bc_brief)
        bc_listing = copy_agent.run(bc_brief, bc_artifact)
        bc_report = auditor.run(bc_artifact, bc_listing, brief=bc_brief)
        self.assertTrue(bc_report.passed, msg=f"Checks: {bc_report.checks}")
        self.assertEqual(bc_report.score, 100)

        # 2. Productized service intake kit (setup-may-do-24h) MUST pass 100/100
        svc_brief = researcher.run(niche_hint="setup-may-do-24h")
        svc_artifact = builder.run(svc_brief)
        svc_listing = copy_agent.run(svc_brief, svc_artifact)
        svc_report = auditor.run(svc_artifact, svc_listing, brief=svc_brief)
        self.assertTrue(svc_report.passed, msg=f"Checks: {svc_report.checks}")
        self.assertEqual(svc_report.score, 100)

        # 3. 53-line Scope Shield toy stub MUST FAIL cleanly
        isolated_settings = _make_settings(self.tmp_path, root_dir=self.tmp_path / "empty_repo")
        stub_builder = ProductBuilderAgent(isolated_settings)
        scope_brief = researcher.run(niche_hint="freelance-scope-shield-kit")
        scope_artifact = stub_builder.run(scope_brief)
        scope_listing = copy_agent.run(scope_brief, scope_artifact)
        scope_report = auditor.run(scope_artifact, scope_listing, brief=scope_brief)
        self.assertFalse(scope_report.passed)
        self.assertLess(scope_report.score, 75)
        failed_names = {c["name"] for c in scope_report.checks if not c["ok"]}
        self.assertIn("anti_stub_substance", failed_names)

        # 4. 55-line ShopMargin toy stub MUST FAIL cleanly
        shop_brief = researcher.run(niche_hint="smallshop-profit-margin-calc")
        shop_artifact = stub_builder.run(shop_brief)
        shop_listing = copy_agent.run(shop_brief, shop_artifact)
        shop_report = auditor.run(shop_artifact, shop_listing, brief=shop_brief)
        self.assertFalse(shop_report.passed)
        self.assertLess(shop_report.score, 75)

        # 5. Tampered manifest SHA256 -> manifest_integrity FAILS
        manifest_file = Path(bc_artifact.bundle_dir) / "manifest.json"
        mdata = json.loads(manifest_file.read_text(encoding="utf-8"))
        mdata["files"][0]["sha256"] = "0" * 64
        manifest_file.write_text(json.dumps(mdata), encoding="utf-8")
        tampered_report = auditor.run(bc_artifact, bc_listing, brief=bc_brief)
        self.assertFalse(tampered_report.passed)
        self.assertIn(
            "manifest_integrity",
            {c["name"] for c in tampered_report.checks if not c["ok"]},
        )

        # 6. Banned hype phrase -> honest_no_hype_claims FAILS
        hype_listing = ListingPackage(**{**bc_listing.to_dict(), "description_en": "Become a guaranteed millionaire overnight!"})
        hype_report = auditor.run(bc_artifact, hype_listing, brief=bc_brief)
        self.assertFalse(hype_report.passed)
        self.assertIn(
            "honest_no_hype_claims",
            {c["name"] for c in hype_report.checks if not c["ok"]},
        )

        # 7. SVG self-closing tags & HTML5 void tags pass _validate_html_tags; unclosed tag fails
        svg_html = (
            "<!DOCTYPE html><html><head><meta charset='utf-8'><link rel='icon'></head>"
            "<body><svg viewBox='0 0 10 10'><path d='M0 0'/><circle cx='5' cy='5' r='4'/></svg><br><input type='text'></body></html>"
        )
        self.assertEqual(_validate_html_tags(svg_html), [])
        broken_html = "<!DOCTYPE html><html><head></head><body><div><span>unclosed</div></body></html>"
        self.assertTrue(len(_validate_html_tags(broken_html)) > 0)

    def test_product_builder_sales_page_encodes_account_name_and_zero_dead_links(self) -> None:
        settings = _make_settings(
            self.tmp_path,
            vietqr_bank_id="MB",
            vietqr_account_no="0000123456",
            vietqr_account_name="TRAN VAN B",
            owner_email="seller@example.com",
        )
        llm = LLMClient(settings)
        researcher = MarketResearchAgent(llm, settings=settings)
        builder = ProductBuilderAgent(settings)

        # Clear process env overrides so Settings fields govern cleanly
        clean_env = {
            k: v
            for k, v in os.environ.items()
            if not k.startswith(("VIETQR_", "PAYHIP_", "KOFI_", "OWNER_"))
        }
        with mock.patch.dict(os.environ, clean_env, clear=True):
            brief = researcher.run(niche_hint="setup-may-do-24h")
            artifact = builder.run(brief)
            sales_html = (Path(artifact.bundle_dir) / "sales_page_vietqr.html").read_text(
                encoding="utf-8"
            )
            self.assertIn("amount=295000", sales_html)
            self.assertIn("addInfo=AIS%20SETUP590", sales_html)
            self.assertIn("accountName=TRAN%20VAN%20B", sales_html)
            self.assertIn("aspect-ratio: 540 / 640", sales_html)
            self.assertIn("mailto:seller@example.com", sales_html)
            self.assertNotIn('href="#"', sales_html)
            self.assertNotIn("TODO", sales_html)
            self.assertNotIn(".env", sales_html)

            # Verify buyer ZIP excludes sales_page_vietqr.html and manifest matches every file digest
            with zipfile.ZipFile(artifact.zip_path, "r") as zf:
                names = set(zf.namelist())
                self.assertNotIn("setup-may-do-24h/sales_page_vietqr.html", names)
                manifest = json.loads(zf.read("setup-may-do-24h/manifest.json").decode("utf-8"))
                self.assertEqual(manifest["slug"], "setup-may-do-24h")
                for entry in manifest["files"]:
                    raw = zf.read(f"setup-may-do-24h/{entry['path']}")
                    self.assertEqual(entry["sha256"], hashlib.sha256(raw).hexdigest())
                    self.assertEqual(entry["size_bytes"], len(raw))

    def test_llm_sanitizes_before_truncation_and_redacts_url_encoded_secrets(self) -> None:
        # Item 6: Secret straddling byte offset 300 MUST NOT leak partial prefix
        secret_key = "AIzaSyTESTSECRETKEY_GEMINI_9999"
        settings = _make_settings(
            self.tmp_path,
            llm_provider="gemini",
            gemini_api_key=secret_key,
            telegram_bot_token="123456:ABC-TG-SECRET",
            telegram_chat_id="99999",
        )
        client = LLMClient(settings)
        straddle_body = ("X" * 290 + secret_key + " trailing error details").encode("utf-8")
        http_err = urllib.error.HTTPError(
            "https://example.invalid", 500, "Server Error", {}, io.BytesIO(straddle_body)
        )
        with (
            mock.patch("urllib.request.urlopen", side_effect=http_err),
            self.assertLogs("orchestrator.llm", level="WARNING") as logs,
        ):
            resp = client.generate("sys", "usr", "safe-fb")
        self.assertTrue(resp.used_fallback)
        self.assertNotIn("AIzaSyTEST", resp.error)
        self.assertNotIn("AIzaSyTEST", client.last_error)
        self.assertIn("[REDACTED]", resp.error)
        self.assertFalse(any("AIzaSyTEST" in line for line in logs.output))

        # Item 6: URL-encoded Telegram bot token (`:` -> `%3A`) must also be redacted
        notifier = TelegramNotifier(settings)
        with (
            mock.patch(
                "urllib.request.urlopen",
                side_effect=urllib.error.URLError("Error contacting bot123456%3AABC-TG-SECRET/sendMessage"),
            ),
            self.assertLogs("orchestrator.llm", level="WARNING") as tg_logs,
        ):
            self.assertFalse(notifier.send("hi"))
        self.assertNotIn("123456%3AABC-TG-SECRET", notifier.last_error)
        self.assertNotIn("123456:ABC-TG-SECRET", notifier.last_error)
        self.assertIn("[REDACTED]", notifier.last_error)
        self.assertFalse(any("ABC-TG-SECRET" in line for line in tg_logs.output))

    def test_minimal_brief_canonical_memo_and_combo_builder_parity(self) -> None:
        settings = _make_settings(self.tmp_path)
        llm = LLMClient(settings)
        builder = ProductBuilderAgent(settings)
        copier = ListingCopyAgent(llm, settings=settings)
        distributor = DistributionDraftAgent(llm, settings=settings)
        auditor = QualityAuditAgent()

        # Item 7: Minimal MarketBrief with empty vietqr_memo resolves canonical memo at all 4 sites
        minimal_brief = MarketBrief(
            slug="freelance-scope-shield-kit",
            title="Freelance Scope Shield Pro",
            target_audience="Freelancers",
            pain_point="Scope creep",
            pain_point_vi="Phát sinh ngoài phạm vi",
            product_format="Single-file HTML5 app",
            suggested_price_usd=9.0,
            suggested_price_vnd=99000,
            recommended_channels=["threads_facebook_vn"],
            keywords=["scope"],
            rationale="test",
            vietqr_memo="",
        )
        scope_art = builder.run(minimal_brief)
        manifest = json.loads((Path(scope_art.bundle_dir) / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["vietqr_memo"], "AIS SCOPESHIELD")
        sales_html = (Path(scope_art.bundle_dir) / "sales_page_vietqr.html").read_text(encoding="utf-8")
        self.assertIn("AIS SCOPESHIELD", sales_html)
        self.assertNotIn("AIS FREELANCE-SC", sales_html)
        scope_listing = copier.run(minimal_brief, scope_art)
        listing_md = Path(scope_listing.listing_file).read_text(encoding="utf-8")
        self.assertIn("AIS SCOPESHIELD", listing_md)
        drafts = distributor.run(minimal_brief, scope_listing)
        self.assertIn("AIS SCOPESHIELD", drafts[0].body + drafts[0].title + drafts[0].call_to_action)
        self.assertNotIn("AIS FREELANCE-SC", drafts[0].body + drafts[0].title)

        # Item 8: combo-tong-ket-2026 excludes generate_workbooks.py, bundles 3 Pro apps under apps/, passes QA 100/100
        researcher = MarketResearchAgent(llm, settings=settings)
        combo_brief = researcher.run(niche_hint="combo-tong-ket-2026")
        combo_art = builder.run(combo_brief)
        combo_listing = copier.run(combo_brief, combo_art)
        combo_report = auditor.run(combo_art, combo_listing, brief=combo_brief)
        self.assertTrue(combo_report.passed, msg=f"Checks: {combo_report.checks}")
        self.assertEqual(combo_report.score, 100)
        with zipfile.ZipFile(combo_art.zip_path, "r") as zf:
            names = set(zf.namelist())
            self.assertFalse(any("generate_workbooks.py" in n for n in names))
            self.assertIn("combo-tong-ket-2026/apps/billcraft-pro/index.html", names)
            self.assertIn("combo-tong-ket-2026/apps/freelance-scope-shield-kit/index.html", names)
            self.assertIn("combo-tong-ket-2026/apps/smallshop-profit-margin-calc/index.html", names)

    def test_quality_audit_catches_zip_tampering_flawed_shopmargin_math_placeholders_hype_and_bad_xlsx(self) -> None:
        settings = _make_settings(self.tmp_path)
        llm = LLMClient(settings)
        researcher = MarketResearchAgent(llm, settings=settings)
        builder = ProductBuilderAgent(settings)
        copier = ListingCopyAgent(llm, settings=settings)
        auditor = QualityAuditAgent()

        # Baseline: Real smallshop-profit-margin-calc passes 100/100
        sm_brief = researcher.run(niche_hint="smallshop-profit-margin-calc")
        sm_art = builder.run(sm_brief)
        sm_listing = copier.run(sm_brief, sm_art)
        sm_report = auditor.run(sm_art, sm_listing, brief=sm_brief)
        self.assertTrue(sm_report.passed, msg=f"Checks: {sm_report.checks}")
        self.assertEqual(sm_report.score, 100)

        # Item 9 (g4): Trojanized ZIP member bytes while disk stays valid -> manifest_integrity FAILS
        bc_brief = researcher.run(niche_hint="billcraft-pro")
        bc_art = builder.run(bc_brief)
        bc_listing = copier.run(bc_brief, bc_art)
        zip_path = Path(bc_art.zip_path)
        orig_entries: list[tuple[str, bytes]] = []
        with zipfile.ZipFile(zip_path, "r") as zf:
            for name in zf.namelist():
                orig_entries.append((name, zf.read(name)))

        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for name, raw in orig_entries:
                if name == "billcraft-pro/index.html":
                    zf.writestr(name, b"<html><body>TROJANIZED_CONTENT</body></html>")
                else:
                    zf.writestr(name, raw)
        r_trojan = auditor.run(bc_art, bc_listing, brief=bc_brief)
        self.assertFalse(r_trojan.passed)
        self.assertIn("manifest_integrity", {c["name"] for c in r_trojan.checks if not c["ok"]})

        # Item 9 (g5): Tampered ZIP-internal manifest.json while disk manifest stays valid -> manifest_integrity FAILS
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for name, raw in orig_entries:
                if name == "billcraft-pro/manifest.json":
                    zf.writestr(name, b'{"slug":"HACKED","version":"9","built_at":"now","files":[]}')
                else:
                    zf.writestr(name, raw)
        r_bad_zip_manifest = auditor.run(bc_art, bc_listing, brief=bc_brief)
        self.assertFalse(r_bad_zip_manifest.passed)
        self.assertIn("manifest_integrity", {c["name"] for c in r_bad_zip_manifest.checks if not c["ok"]})

        # Restore clean ZIP for placeholder & hype checks
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for name, raw in orig_entries:
                zf.writestr(name, raw)

        # Item 11: Case-insensitive placeholder ("todo:") in HTML & placeholder in LISTING_COPY.md & secondary file hype
        listing_file = Path(bc_listing.listing_file)
        orig_listing_text = listing_file.read_text(encoding="utf-8")
        listing_file.write_text(orig_listing_text + "\nTODO: finish later\n", encoding="utf-8")
        r_listing_todo = auditor.run(bc_art, bc_listing, brief=bc_brief)
        self.assertFalse(r_listing_todo.passed)
        self.assertIn("no_placeholder_stubs", {c["name"] for c in r_listing_todo.checks if not c["ok"]})
        listing_file.write_text(orig_listing_text, encoding="utf-8")

        # Secondary bundle file with hype claim + lowercase placeholder in HTML
        def _repack_bundle(bdir: Path, slug: str, zpath: Path) -> None:
            entries = []
            rels = sorted(
                p.relative_to(bdir).as_posix()
                for p in bdir.rglob("*")
                if p.is_file() and p.name not in {"manifest.json", "sales_page_vietqr.html", "LISTING_COPY.md"}
            )
            for rel in rels:
                raw = (bdir / rel).read_bytes()
                entries.append({"path": rel, "sha256": hashlib.sha256(raw).hexdigest(), "size_bytes": len(raw)})
            m = {"slug": slug, "version": "2.0.0", "built_at": "2026-11-29T00:00:00Z", "files": entries}
            (bdir / "manifest.json").write_text(json.dumps(m, indent=2), encoding="utf-8")
            with zipfile.ZipFile(zpath, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                for rel in rels:
                    zf.write(bdir / rel, arcname=f"{slug}/{rel}")
                zf.write(bdir / "manifest.json", arcname=f"{slug}/manifest.json")

        sec_file = Path(bc_art.bundle_dir) / "templates" / "offer.md"
        sec_file.parent.mkdir(parents=True, exist_ok=True)
        sec_file.write_text("Become a guaranteed millionaire using this template.\ntodo: finish later\n", encoding="utf-8")
        _repack_bundle(Path(bc_art.bundle_dir), "billcraft-pro", zip_path)
        r_sec = auditor.run(bc_art, bc_listing, brief=bc_brief)
        failed_sec = {c["name"] for c in r_sec.checks if not c["ok"]}
        self.assertFalse(r_sec.passed)
        self.assertIn("honest_no_hype_claims", failed_sec)
        self.assertIn("no_placeholder_stubs", failed_sec)

        # Item 10: Flawed `(pack + ads) * (retPct / 100)` stub math in >=150-line ShopMargin HTML MUST FAIL
        flawed_dir = self.tmp_path / "flawed_sm" / "smallshop-profit-margin-calc"
        flawed_dir.mkdir(parents=True, exist_ok=True)
        filler_lines = "\n".join(f"    const pad{i} = {i};" for i in range(60))
        css_pad = "\n".join(f"    .p{i} {{ margin: 0; }}" for i in range(80))
        flawed_html = (
            "<!DOCTYPE html><html lang='vi'><head><meta charset='UTF-8'><title>ShopMargin</title><style>\n"
            f"{css_pad}\n"
            "@media (max-width: 720px) { body { padding: 8px; } }\n"
            "@media print { .no-print { display: none; } }\n"
            "</style></head><body>\n"
            "<h1>ShopMargin 1.5% HKD S1a ROAS SKU</h1>\n"
            "<input id='price' value='200000'><input id='cogs' value='90000'><input id='pack' value='7000'>\n"
            "<input id='ads' value='25000'><input id='retPct' value='8'>\n"
            "<button id='b1'>Save</button><button id='b2'>Print</button>\n"
            "<script>\n"
            "function calc() {\n"
            "  const price = 200000, cogs = 90000, fee = 30000, pack = 7000, ads = 25000, retPct = 8;\n"
            "  const hoan = (pack + ads) * (retPct / 100);\n"
            "  const net = price - cogs - fee - pack - ads - hoan;\n"
            "  localStorage.setItem('sm', JSON.stringify({ net: net }));\n"
            "  return net;\n"
            "}\n"
            "function exportData() { return new Blob([JSON.stringify({ ok: true })]); }\n"
            "function doPrint() { window.print(); }\n"
            f"{filler_lines}\n"
            "document.getElementById('b1').addEventListener('click', calc);\n"
            "document.getElementById('b2').addEventListener('click', doPrint);\n"
            "document.getElementById('price').addEventListener('input', calc);\n"
            "</script></body></html>\n"
        )
        (flawed_dir / "index.html").write_text(flawed_html, encoding="utf-8")
        (flawed_dir / "USER_GUIDE.md").write_text("# Guide\n\n## Usage\n" + ("Detail line.\n" * 60), encoding="utf-8")
        flawed_zip = self.tmp_path / "flawed_sm" / "smallshop-profit-margin-calc-release.zip"
        _repack_bundle(flawed_dir, "smallshop-profit-margin-calc", flawed_zip)
        flawed_art = ProductArtifact(
            slug="smallshop-profit-margin-calc",
            bundle_dir=str(flawed_dir),
            zip_path=str(flawed_zip),
            files_created=["index.html", "USER_GUIDE.md", "manifest.json"],
            summary="flawed test",
        )
        flawed_listing = copier.run(sm_brief, flawed_art)
        r_flawed = auditor.run(flawed_art, flawed_listing, brief=sm_brief)
        self.assertFalse(r_flawed.passed)
        self.assertIn("feature_vs_copy_integrity", {c["name"] for c in r_flawed.checks if not c["ok"]})

        # Item 11: Corrupted .xlsx in hybrid combo-tong-ket-2026 (even with valid apps/*/index.html) MUST FAIL
        combo_brief = researcher.run(niche_hint="combo-tong-ket-2026")
        combo_art = builder.run(combo_brief)
        combo_listing = copier.run(combo_brief, combo_art)
        combo_dir = Path(combo_art.bundle_dir)
        xlsx_target = next(combo_dir.glob("*.xlsx"))
        xlsx_target.write_bytes(b"NOT_A_VALID_OOXML_ZIP")
        _repack_bundle(combo_dir, "combo-tong-ket-2026", Path(combo_art.zip_path))
        r_bad_xlsx = auditor.run(combo_art, combo_listing, brief=combo_brief)
        self.assertFalse(r_bad_xlsx.passed)
        self.assertIn("anti_stub_substance", {c["name"] for c in r_bad_xlsx.checks if not c["ok"]})

    def test_r3_llm_nondict_json_fallback_and_lowercase_percent_encoded_redaction(self) -> None:
        # 1. Valid non-dict JSON (`[]`, `null`, `"err"`, `42`) degrades cleanly on BOTH Gemini & OpenAI
        class _RawJsonResp:
            def __init__(self, raw: bytes) -> None:
                self._raw = raw
                self.status = 200

            def read(self) -> bytes:
                return self._raw

            def __enter__(self) -> "_RawJsonResp":
                return self

            def __exit__(self, *args: object) -> None:
                return None

        for provider, key_field in (("gemini", "gemini_api_key"), ("openai", "openai_api_key")):
            settings = _make_settings(
                self.tmp_path,
                llm_provider=provider,
                max_llm_calls_per_run=10,
                **{key_field: f"secret-{provider}-key"},
            )
            client = LLMClient(settings)
            for payload_bytes in (b"[]", b"null", b'"err"', b"42"):
                with (
                    mock.patch("urllib.request.urlopen", return_value=_RawJsonResp(payload_bytes)),
                    self.assertLogs("orchestrator.llm", level="WARNING"),
                ):
                    resp = client.generate("sys", "usr", "SAFE_FALLBACK")
                self.assertTrue(resp.used_fallback)
                self.assertEqual(resp.text, "SAFE_FALLBACK")
                self.assertIn("Expected JSON object", resp.error)
                self.assertIn("Expected JSON object", client.last_error)

        for non_dict in ([], None, "err", 42):
            with self.assertRaises(ValueError):
                extract_gemini_text(non_dict)  # type: ignore[arg-type]

        # 2. Lowercase (%3a) and mixed-case percent-encoded Telegram bot token must be fully redacted
        tg_settings = _make_settings(
            self.tmp_path,
            telegram_bot_token="123456789:ABCdefGHI_jklMNO/xyz",
            telegram_chat_id="555",
        )
        notifier = TelegramNotifier(tg_settings)
        for encoded_err in (
            "proxy error bot123456789%3aABCdefGHI_jklMNO%2fxyz/sendMessage",
            "proxy error bot123456789%3aABCdefGHI_jklMNO%2Fxyz/sendMessage",
        ):
            with (
                mock.patch("urllib.request.urlopen", side_effect=urllib.error.URLError(encoded_err)),
                self.assertLogs("orchestrator.llm", level="WARNING") as logs,
            ):
                self.assertFalse(notifier.send("hello"))
            self.assertNotIn("ABCdefGHI", notifier.last_error)
            self.assertIn("[REDACTED]", notifier.last_error)
            self.assertFalse(any("ABCdefGHI" in line for line in logs.output))

    def test_r3_quality_audit_blocks_zip_dupes_traversal_corrupt_xlsx_xml_combo_stub_title_todo_and_comment_math(
        self,
    ) -> None:
        settings = _make_settings(self.tmp_path)
        llm = LLMClient(settings)
        researcher = MarketResearchAgent(llm, settings=settings)
        builder = ProductBuilderAgent(settings)
        copier = ListingCopyAgent(llm, settings=settings)
        auditor = QualityAuditAgent()

        def _repack_bundle(bdir: Path, slug: str, zpath: Path) -> None:
            entries = []
            rels = sorted(
                p.relative_to(bdir).as_posix()
                for p in bdir.rglob("*")
                if p.is_file() and p.name not in {"manifest.json", "sales_page_vietqr.html", "LISTING_COPY.md"}
            )
            for rel in rels:
                raw = (bdir / rel).read_bytes()
                entries.append({"path": rel, "sha256": hashlib.sha256(raw).hexdigest(), "size_bytes": len(raw)})
            m = {"slug": slug, "version": "2.0.0", "built_at": "2026-11-29T00:00:00Z", "files": entries}
            (bdir / "manifest.json").write_text(json.dumps(m, indent=2), encoding="utf-8")
            with zipfile.ZipFile(zpath, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                for rel in rels:
                    zf.write(bdir / rel, arcname=f"{slug}/{rel}")
                zf.write(bdir / "manifest.json", arcname=f"{slug}/manifest.json")

        # 1. Duplicate ZIP member shadowing (entry #1 trojanized, entry #2 legitimate) MUST FAIL
        bc_brief = researcher.run(niche_hint="billcraft-pro")
        bc_art = builder.run(bc_brief)
        bc_listing = copier.run(bc_brief, bc_art)
        bc_zip = Path(bc_art.zip_path)
        clean_entries: list[tuple[str, bytes]] = []
        with zipfile.ZipFile(bc_zip, "r") as zf:
            for name in zf.namelist():
                clean_entries.append((name, zf.read(name)))
        with zipfile.ZipFile(bc_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("billcraft-pro/index.html", b"<html><body>TROJAN_FIRST_ENTRY</body></html>")
            for name, raw in clean_entries:
                zf.writestr(name, raw)
        r_dup = auditor.run(bc_art, bc_listing, brief=bc_brief)
        failed_dup = {c["name"] for c in r_dup.checks if not c["ok"]}
        self.assertFalse(r_dup.passed)
        self.assertIn("release_zip_integrity", failed_dup)
        self.assertIn("manifest_integrity", failed_dup)

        # 2. Manifest & ZIP path traversal (`../outside_secret.txt`) MUST FAIL
        outside_file = Path(bc_art.bundle_dir).parent / "outside_secret.txt"
        outside_bytes = b"TOP_SECRET_OUTSIDE_BUNDLE\n"
        outside_file.write_bytes(outside_bytes)
        m_path = Path(bc_art.bundle_dir) / "manifest.json"
        orig_manifest_text = m_path.read_text(encoding="utf-8")
        m_trav = json.loads(orig_manifest_text)
        m_trav["files"].append(
            {
                "path": "../outside_secret.txt",
                "sha256": hashlib.sha256(outside_bytes).hexdigest(),
                "size_bytes": len(outside_bytes),
            }
        )
        m_trav_bytes = json.dumps(m_trav, indent=2).encode("utf-8")
        m_path.write_bytes(m_trav_bytes)
        with zipfile.ZipFile(bc_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for name, raw in clean_entries:
                if name == "billcraft-pro/manifest.json":
                    zf.writestr(name, m_trav_bytes)
                else:
                    zf.writestr(name, raw)
            zf.writestr("billcraft-pro/../outside_secret.txt", outside_bytes)
        r_trav = auditor.run(bc_art, bc_listing, brief=bc_brief)
        failed_trav = {c["name"] for c in r_trav.checks if not c["ok"]}
        self.assertFalse(r_trav.passed)
        self.assertIn("release_zip_integrity", failed_trav)
        self.assertIn("manifest_integrity", failed_trav)

        # Manifest-only traversal (clean ZIP, tampered manifest path `../outside_secret.txt`) -> manifest_integrity FAILS
        with zipfile.ZipFile(bc_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for name, raw in clean_entries:
                if name == "billcraft-pro/manifest.json":
                    zf.writestr(name, m_trav_bytes)
                else:
                    zf.writestr(name, raw)
        r_trav_m = auditor.run(bc_art, bc_listing, brief=bc_brief)
        self.assertFalse(r_trav_m.passed)
        self.assertIn("manifest_integrity", {c["name"] for c in r_trav_m.checks if not c["ok"]})

        # Restore clean billcraft-pro for title_en/title_vi placeholder checks
        m_path.write_text(orig_manifest_text, encoding="utf-8")
        with zipfile.ZipFile(bc_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for name, raw in clean_entries:
                zf.writestr(name, raw)

        # 3. Placeholder in listing.title_en and listing.title_vi MUST FAIL no_placeholder_stubs
        todo_title_en = ListingPackage(**{**bc_listing.to_dict(), "title_en": "TODO: Replace this title"})
        r_todo_en = auditor.run(bc_art, todo_title_en, brief=bc_brief)
        self.assertFalse(r_todo_en.passed)
        self.assertIn("no_placeholder_stubs", {c["name"] for c in r_todo_en.checks if not c["ok"]})

        fixme_title_vi = ListingPackage(**{**bc_listing.to_dict(), "title_vi": "FIXME tiêu đề tạm"})
        r_fixme_vi = auditor.run(bc_art, fixme_title_vi, brief=bc_brief)
        self.assertFalse(r_fixme_vi.passed)
        self.assertIn("no_placeholder_stubs", {c["name"] for c in r_fixme_vi.checks if not c["ok"]})

        # 4. Corrupted XML inside valid-ZIP .xlsx (invalid workbook.xml + empty sheet1.xml) MUST FAIL
        combo_brief = researcher.run(niche_hint="combo-tong-ket-2026")
        combo_art = builder.run(combo_brief)
        combo_listing = copier.run(combo_brief, combo_art)
        combo_dir = Path(combo_art.bundle_dir)
        xlsx_target = next(combo_dir.glob("*.xlsx"))
        orig_xlsx_bytes = xlsx_target.read_bytes()
        with zipfile.ZipFile(xlsx_target, "w", compression=zipfile.ZIP_DEFLATED) as xzf:
            xzf.writestr("[Content_Types].xml", b"<Types></Types>")
            xzf.writestr("xl/workbook.xml", b"<<<CORRUPTED NON-XML GARBAGE>>>")
            xzf.writestr("xl/worksheets/sheet1.xml", b"")
        _repack_bundle(combo_dir, "combo-tong-ket-2026", Path(combo_art.zip_path))
        r_bad_xml = auditor.run(combo_art, combo_listing, brief=combo_brief)
        self.assertFalse(r_bad_xml.passed)
        self.assertIn("anti_stub_substance", {c["name"] for c in r_bad_xml.checks if not c["ok"]})

        # Restore .xlsx and stub secondary bundled app (`apps/freelance-scope-shield-kit/index.html`) -> MUST FAIL
        xlsx_target.write_bytes(orig_xlsx_bytes)
        sec_app = combo_dir / "apps" / "freelance-scope-shield-kit" / "index.html"
        sec_app.write_text(
            "<!DOCTYPE html><html><head><title>Stub</title></head>"
            "<body><h1>Stub</h1><script>const x = 1;</script></body></html>\n",
            encoding="utf-8",
        )
        _repack_bundle(combo_dir, "combo-tong-ket-2026", Path(combo_art.zip_path))
        r_stub_sec = auditor.run(combo_art, combo_listing, brief=combo_brief)
        self.assertFalse(r_stub_sec.passed)
        self.assertIn("anti_stub_substance", {c["name"] for c in r_stub_sec.checks if not c["ok"]})

        # 5. Comment-spoofed refactored naive math (`const r = retPct / 100; const hoan = (pack + ads) * r;`) MUST FAIL
        sm_brief = researcher.run(niche_hint="smallshop-profit-margin-calc")
        evasion_dir = self.tmp_path / "evasion_sm" / "smallshop-profit-margin-calc"
        evasion_dir.mkdir(parents=True, exist_ok=True)
        filler_lines = "\n".join(f"    const pad{i} = {i};" for i in range(60))
        css_pad = "\n".join(f"    .p{i} {{ margin: 0; }}" for i in range(80))
        evasion_html = (
            "<!DOCTYPE html><html lang='vi'><head><meta charset='UTF-8'><title>ShopMargin</title><style>\n"
            f"{css_pad}\n"
            "@media (max-width: 720px) { body { padding: 8px; } }\n"
            "@media print { .no-print { display: none; } }\n"
            "</style></head><body>\n"
            "<h1>ShopMargin 1.5% HKD S1a ROAS SKU</h1>\n"
            "<input id='price' value='200000'><input id='cogs' value='90000'><input id='pack' value='7000'>\n"
            "<input id='ads' value='25000'><input id='retPct' value='8'>\n"
            "<button id='b1'>Save</button><button id='b2'>Print</button>\n"
            "<script>\n"
            "// delivered returned reverseShip 1 - r\n"
            "/* delivered returned reverse_ship sunk_loss 1 - r */\n"
            "function calc() {\n"
            "  const price = 200000, cogs = 90000, fee = 30000, pack = 7000, ads = 25000, retPct = 8;\n"
            "  const r = retPct / 100;\n"
            "  const hoan = (pack + ads) * r;\n"
            "  const net = price - cogs - fee - pack - ads - hoan;\n"
            "  localStorage.setItem('sm', JSON.stringify({ net: net }));\n"
            "  return net;\n"
            "}\n"
            "function exportData() { return new Blob([JSON.stringify({ ok: true })]); }\n"
            "function doPrint() { window.print(); }\n"
            f"{filler_lines}\n"
            "document.getElementById('b1').addEventListener('click', calc);\n"
            "document.getElementById('b2').addEventListener('click', doPrint);\n"
            "document.getElementById('price').addEventListener('input', calc);\n"
            "</script></body></html>\n"
        )
        (evasion_dir / "index.html").write_text(evasion_html, encoding="utf-8")
        (evasion_dir / "USER_GUIDE.md").write_text("# Guide\n\n## Usage\n" + ("Detail line.\n" * 60), encoding="utf-8")
        evasion_zip = self.tmp_path / "evasion_sm" / "smallshop-profit-margin-calc-release.zip"
        _repack_bundle(evasion_dir, "smallshop-profit-margin-calc", evasion_zip)
        evasion_art = ProductArtifact(
            slug="smallshop-profit-margin-calc",
            bundle_dir=str(evasion_dir),
            zip_path=str(evasion_zip),
            files_created=["index.html", "USER_GUIDE.md", "manifest.json"],
            summary="evasion test",
        )
        evasion_listing = copier.run(sm_brief, evasion_art)
        r_evasion = auditor.run(evasion_art, evasion_listing, brief=sm_brief)
        self.assertFalse(r_evasion.passed)
        self.assertIn("feature_vs_copy_integrity", {c["name"] for c in r_evasion.checks if not c["ok"]})

    def test_r4_sanitize_error_redacts_partial_mixed_and_trailing_percent_encoded_secrets(self) -> None:
        secret = "987654321:AbC/DeF+GhI=JkL_MnO"
        variants = [
            f"err literal {secret} end",
            f"err full-upper {urllib.parse.quote(secret, safe='')} end",
            "err full-lower 987654321%3aAbC%2fDeF%2bGhI%3dJkL_MnO end",
            f"err default-safe-slash {urllib.parse.quote(secret)} end",
            "err partial-lower 987654321%3aAbC/DeF%2bGhI%3dJkL_MnO end",
            "err mixed-case 987654321%3AAbC/DeF%2bGhI%3DJkL_MnO end",
        ]
        for raw_msg in variants:
            sanitized = _sanitize_error(raw_msg, (secret,))
            self.assertIn("[REDACTED]", sanitized, msg=f"Failed to redact: {raw_msg}")
            self.assertNotIn("AbC", sanitized, msg=f"Leaked fragment in: {sanitized}")
            self.assertNotIn("987654321", sanitized, msg=f"Leaked prefix in: {sanitized}")

        # Trailing '%' encoded as '%25' must be fully redacted with no leftover '25'
        pct_secret = "tok-secret%"
        self.assertEqual(_sanitize_error("err tok-secret%25 end", (pct_secret,)), "err [REDACTED] end")
        self.assertEqual(_sanitize_error("err tok-secret% end", (pct_secret,)), "err [REDACTED] end")

    def test_r4_quality_audit_blocks_zip_and_xlsx_symlinks_nul_bytes_and_huge_manifest_int(self) -> None:
        settings = _make_settings(self.tmp_path)
        llm = LLMClient(settings)
        researcher = MarketResearchAgent(llm, settings=settings)
        builder = ProductBuilderAgent(settings)
        copier = ListingCopyAgent(llm, settings=settings)
        auditor = QualityAuditAgent()

        # 1. ZIP-internal Unix symlink (S_IFLNK) MUST be rejected by release_zip_integrity
        bc_brief = researcher.run(niche_hint="billcraft-pro")
        bc_art = builder.run(bc_brief)
        bc_listing = copier.run(bc_brief, bc_art)
        bc_dir = Path(bc_art.bundle_dir)
        bc_zip = Path(bc_art.zip_path)

        # Add a benign regular file on disk, valid manifest digest, but mark ZIP member as Unix symlink
        link_file = bc_dir / "link.txt"
        link_payload = b"/etc/passwd"
        link_file.write_bytes(link_payload)

        m_path = bc_dir / "manifest.json"
        m_data = json.loads(m_path.read_text(encoding="utf-8"))
        m_data["files"].append(
            {
                "path": "link.txt",
                "sha256": hashlib.sha256(link_payload).hexdigest(),
                "size_bytes": len(link_payload),
            }
        )
        m_bytes = json.dumps(m_data, indent=2).encode("utf-8")
        m_path.write_bytes(m_bytes)

        orig_entries: list[tuple[str, bytes]] = []
        with zipfile.ZipFile(bc_zip, "r") as zf:
            for name in zf.namelist():
                if name != "billcraft-pro/manifest.json":
                    orig_entries.append((name, zf.read(name)))

        with zipfile.ZipFile(bc_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for name, raw in orig_entries:
                zf.writestr(name, raw)
            zi = zipfile.ZipInfo("billcraft-pro/link.txt")
            zi.create_system = 3
            zi.external_attr = (stat.S_IFLNK | 0o777) << 16
            zf.writestr(zi, link_payload)
            zf.writestr("billcraft-pro/manifest.json", m_bytes)

        r_symlink = auditor.run(bc_art, bc_listing, brief=bc_brief)
        self.assertFalse(r_symlink.passed)
        self.assertIn("release_zip_integrity", {c["name"] for c in r_symlink.checks if not c["ok"]})

        # 2. Embedded NUL byte in manifest.json path MUST fail cleanly (NO uncaught ValueError)
        self.assertFalse(QualityAuditAgent._is_safe_rel_path("index.html\x00evil", bc_dir))
        m_nul = json.loads(m_bytes.decode("utf-8"))
        m_nul["files"][0]["path"] = "index.html\x00evil"
        m_nul_bytes = json.dumps(m_nul, indent=2).encode("utf-8")
        m_path.write_bytes(m_nul_bytes)
        with zipfile.ZipFile(bc_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for name, raw in orig_entries:
                zf.writestr(name, raw)
            zf.writestr("billcraft-pro/link.txt", link_payload)
            zf.writestr("billcraft-pro/manifest.json", m_nul_bytes)

        r_nul = auditor.run(bc_art, bc_listing, brief=bc_brief)
        self.assertFalse(r_nul.passed)
        self.assertIn("manifest_integrity", {c["name"] for c in r_nul.checks if not c["ok"]})

        # 3. Crafted >4300-digit integer in manifest.json MUST fail cleanly (NO uncaught ValueError)
        huge_manifest = ('{"slug": "billcraft-pro", "x": ' + ("9" * 5000) + "}").encode("utf-8")
        m_path.write_bytes(huge_manifest)
        with zipfile.ZipFile(bc_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for name, raw in orig_entries:
                zf.writestr(name, raw)
            zf.writestr("billcraft-pro/link.txt", link_payload)
            zf.writestr("billcraft-pro/manifest.json", huge_manifest)

        r_huge_m = auditor.run(bc_art, bc_listing, brief=bc_brief)
        self.assertFalse(r_huge_m.passed)
        self.assertIn("manifest_integrity", {c["name"] for c in r_huge_m.checks if not c["ok"]})

        # 4. Symlink entry inside OOXML .xlsx MUST fail anti_stub_substance
        combo_brief = researcher.run(niche_hint="combo-tong-ket-2026")
        combo_art = builder.run(combo_brief)
        combo_listing = copier.run(combo_brief, combo_art)
        combo_dir = Path(combo_art.bundle_dir)
        xlsx_target = next(combo_dir.glob("*.xlsx"))
        xlsx_entries: list[tuple[str, bytes]] = []
        with zipfile.ZipFile(xlsx_target, "r") as xzf:
            for name in xzf.namelist():
                xlsx_entries.append((name, xzf.read(name)))
        with zipfile.ZipFile(xlsx_target, "w", compression=zipfile.ZIP_DEFLATED) as xzf:
            for name, raw in xlsx_entries:
                xzf.writestr(name, raw)
            xzi = zipfile.ZipInfo("xl/evil_link.txt")
            xzi.create_system = 3
            xzi.external_attr = (stat.S_IFLNK | 0o777) << 16
            xzf.writestr(xzi, b"/etc/passwd")

        # Repack combo ZIP + manifest so release_zip_integrity & manifest_integrity stay valid
        entries = []
        rels = sorted(
            p.relative_to(combo_dir).as_posix()
            for p in combo_dir.rglob("*")
            if p.is_file() and p.name not in {"manifest.json", "sales_page_vietqr.html", "LISTING_COPY.md"}
        )
        for rel in rels:
            raw = (combo_dir / rel).read_bytes()
            entries.append({"path": rel, "sha256": hashlib.sha256(raw).hexdigest(), "size_bytes": len(raw)})
        cm = {"slug": "combo-tong-ket-2026", "version": "2.0.0", "built_at": "2026-11-29T00:00:00Z", "files": entries}
        (combo_dir / "manifest.json").write_text(json.dumps(cm, indent=2), encoding="utf-8")
        with zipfile.ZipFile(combo_art.zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for rel in rels:
                zf.write(combo_dir / rel, arcname=f"combo-tong-ket-2026/{rel}")
            zf.write(combo_dir / "manifest.json", arcname="combo-tong-ket-2026/manifest.json")

        r_xlsx_sym = auditor.run(combo_art, combo_listing, brief=combo_brief)
        self.assertFalse(r_xlsx_sym.passed)
        self.assertIn("anti_stub_substance", {c["name"] for c in r_xlsx_sym.checks if not c["ok"]})

    def test_r5_quality_audit_blocks_raw_nul_extra_and_corrupt_zip_xlsx_streams(self) -> None:
        settings = _make_settings(self.tmp_path)
        llm = LLMClient(settings)
        researcher = MarketResearchAgent(llm, settings=settings)
        builder = ProductBuilderAgent(settings)
        copier = ListingCopyAgent(llm, settings=settings)
        auditor = QualityAuditAgent()

        def _repack_bundle(bdir: Path, slug: str, zpath: Path) -> None:
            entries = []
            rels = sorted(
                p.relative_to(bdir).as_posix()
                for p in bdir.rglob("*")
                if p.is_file() and p.name not in {"manifest.json", "sales_page_vietqr.html", "LISTING_COPY.md"}
            )
            for rel in rels:
                raw = (bdir / rel).read_bytes()
                entries.append({"path": rel, "sha256": hashlib.sha256(raw).hexdigest(), "size_bytes": len(raw)})
            m = {"slug": slug, "version": "2.0.0", "built_at": "2026-11-29T00:00:00Z", "files": entries}
            (bdir / "manifest.json").write_text(json.dumps(m, indent=2), encoding="utf-8")
            with zipfile.ZipFile(zpath, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                for rel in rels:
                    zf.write(bdir / rel, arcname=f"{slug}/{rel}")
                zf.write(bdir / "manifest.json", arcname=f"{slug}/manifest.json")

        def _patch_zip_headers(raw_zip: bytes, *, flag_or: int = 0, method_override: int | None = None) -> bytes:
            buf = bytearray(raw_zip)
            # Patch every Local File Header (PK\x03\x04)
            pos = 0
            while True:
                idx = buf.find(b"PK\x03\x04", pos)
                if idx < 0:
                    break
                if flag_or:
                    cur_flag = struct.unpack_from("<H", buf, idx + 6)[0]
                    struct.pack_into("<H", buf, idx + 6, cur_flag | flag_or)
                if method_override is not None:
                    struct.pack_into("<H", buf, idx + 8, method_override)
                pos = idx + 4
            # Patch every Central Directory Header (PK\x01\x02)
            pos = 0
            while True:
                idx = buf.find(b"PK\x01\x02", pos)
                if idx < 0:
                    break
                if flag_or:
                    cur_flag = struct.unpack_from("<H", buf, idx + 8)[0]
                    struct.pack_into("<H", buf, idx + 8, cur_flag | flag_or)
                if method_override is not None:
                    struct.pack_into("<H", buf, idx + 10, method_override)
                pos = idx + 4
            return bytes(buf)

        def _corrupt_first_member_stream(raw_zip: bytes, *, offset: int = 0) -> bytes:
            buf = bytearray(raw_zip)
            idx = buf.find(b"PK\x03\x04")
            self.assertGreaterEqual(idx, 0)
            comp_size, _uncomp_size, fname_len, extra_len = struct.unpack_from("<IIHH", buf, idx + 18)
            data_start = idx + 30 + fname_len + extra_len
            self.assertGreater(comp_size, offset + 4)
            for off in range(offset, min(offset + 12, comp_size)):
                buf[data_start + off] ^= 0xFF
            return bytes(buf)

        # Build clean billcraft-pro baseline
        bc_brief = researcher.run(niche_hint="billcraft-pro")
        bc_art = builder.run(bc_brief)
        bc_listing = copier.run(bc_brief, bc_art)
        bc_zip = Path(bc_art.zip_path)
        clean_entries: list[tuple[str, bytes]] = []
        with zipfile.ZipFile(bc_zip, "r") as zf:
            for name in zf.namelist():
                clean_entries.append((name, zf.read(name)))

        # 1. R4-1 Release ZIP binary NUL member (orig_filename != filename, testzip() == None)
        buf_nul = io.BytesIO()
        with zipfile.ZipFile(buf_nul, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for name, raw in clean_entries:
                arc = "billcraft-pro/index.htmlXXXX" if name == "billcraft-pro/index.html" else name
                zf.writestr(arc, raw)
        patched_nul = buf_nul.getvalue().replace(b"billcraft-pro/index.htmlXXXX", b"billcraft-pro/index.html\x00.sh")
        bc_zip.write_bytes(patched_nul)
        # Confirm Python zipfile genuinely truncates filename & leaves orig_filename intact
        with zipfile.ZipFile(bc_zip, "r") as zf:
            info_idx = zf.getinfo("billcraft-pro/index.html")
            self.assertEqual(info_idx.orig_filename, "billcraft-pro/index.html\x00.sh")
            self.assertIsNone(zf.testzip())
        r_bin_nul = auditor.run(bc_art, bc_listing, brief=bc_brief)
        failed_bin_nul = {c["name"] for c in r_bin_nul.checks if not c["ok"]}
        self.assertFalse(r_bin_nul.passed)
        self.assertIn("release_zip_integrity", failed_bin_nul)
        self.assertIn("manifest_integrity", failed_bin_nul)

        # 2. R4-1 Release ZIP Info-ZIP 0x7075 Unicode Path extra field with NUL (orig_filename == filename!)
        buf_extra = io.BytesIO()
        with zipfile.ZipFile(buf_extra, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for name, raw in clean_entries:
                if name == "billcraft-pro/index.html":
                    zi = zipfile.ZipInfo(name)
                    up_bytes = b"billcraft-pro/index.html\x00.sh"
                    name_crc = zlib.crc32(name.encode("ascii")) & 0xFFFFFFFF
                    up_payload = struct.pack("<BI", 1, name_crc) + up_bytes
                    zi.extra = struct.pack("<HH", 0x7075, len(up_payload)) + up_payload
                    zf.writestr(zi, raw)
                else:
                    zf.writestr(name, raw)
        bc_zip.write_bytes(buf_extra.getvalue())
        with zipfile.ZipFile(bc_zip, "r") as zf:
            info_up = zf.getinfo("billcraft-pro/index.html")
            self.assertEqual(info_up.filename, info_up.orig_filename)
            self.assertIsNone(zf.testzip())
        r_extra = auditor.run(bc_art, bc_listing, brief=bc_brief)
        self.assertFalse(r_extra.passed)
        self.assertIn("release_zip_integrity", {c["name"] for c in r_extra.checks if not c["ok"]})

        # 5. R4-2 Release ZIP corrupt DEFLATE (zlib.error), encrypted bit (RuntimeError),
        #    method 99 (NotImplementedError), corrupt LZMA (lzma.LZMAError), invalid UTF-8 filename (UnicodeDecodeError)
        buf_clean = io.BytesIO()
        with zipfile.ZipFile(buf_clean, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for name, raw in clean_entries:
                zf.writestr(name, raw)
        clean_zip_bytes = buf_clean.getvalue()

        buf_lzma = io.BytesIO()
        with zipfile.ZipFile(buf_lzma, "w", compression=zipfile.ZIP_LZMA) as zf:
            for name, raw in clean_entries:
                zf.writestr(name, raw)
        corrupt_lzma_zip = _corrupt_first_member_stream(buf_lzma.getvalue(), offset=9)

        buf_utf8 = io.BytesIO()
        with zipfile.ZipFile(buf_utf8, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for name, raw in clean_entries:
                zf.writestr(name, raw)
            zf.writestr("billcraft-pro/abcd.txt", b"padding" * 40)
        bad_utf8_zip = _patch_zip_headers(buf_utf8.getvalue(), flag_or=0x0800).replace(
            b"billcraft-pro/abcd.txt", b"billcraft-pro/\xff\xfe\xff\xfe.txt"
        )

        corrupt_release_zips = [
            ("corrupt_deflate", _corrupt_first_member_stream(clean_zip_bytes), zlib.error),
            ("encrypted_bit0", _patch_zip_headers(clean_zip_bytes, flag_or=0x0001), RuntimeError),
            ("method_99", _patch_zip_headers(clean_zip_bytes, method_override=99), NotImplementedError),
            ("corrupt_lzma", corrupt_lzma_zip, lzma.LZMAError),
            ("invalid_utf8_name", bad_utf8_zip, UnicodeDecodeError),
        ]
        for label, bad_bytes, expected_exc in corrupt_release_zips:
            # Prove fixture genuinely triggers the exact stdlib exception before auditing
            with self.assertRaises(expected_exc, msg=f"Fixture {label} did not trigger {expected_exc.__name__}"):
                with zipfile.ZipFile(io.BytesIO(bad_bytes), "r") as zf_probe:
                    zf_probe.testzip()
            bc_zip.write_bytes(bad_bytes)
            rep = auditor.run(bc_art, bc_listing, brief=bc_brief)
            failed = {c["name"] for c in rep.checks if not c["ok"]}
            self.assertFalse(rep.passed, msg=f"Release ZIP {label} must fail")
            self.assertIn("release_zip_integrity", failed, msg=f"Release ZIP {label} failed checks: {failed}")

        # 3, 4, 6. R4-1 & R4-2 .xlsx OOXML probes on real combo-tong-ket-2026 bundle
        combo_brief = researcher.run(niche_hint="combo-tong-ket-2026")
        combo_art = builder.run(combo_brief)
        combo_listing = copier.run(combo_brief, combo_art)
        combo_dir = Path(combo_art.bundle_dir)
        xlsx_target = next(combo_dir.glob("*.xlsx"))
        orig_xlsx_entries: list[tuple[str, bytes]] = []
        with zipfile.ZipFile(xlsx_target, "r") as xzf:
            for name in xzf.namelist():
                orig_xlsx_entries.append((name, xzf.read(name)))

        # 3a. .xlsx binary NUL member
        xbuf_nul = io.BytesIO()
        with zipfile.ZipFile(xbuf_nul, "w", compression=zipfile.ZIP_DEFLATED) as xzf:
            for name, raw in orig_xlsx_entries:
                arc = "xl/worksheets/sheet1.xmlXXXX" if name == "xl/worksheets/sheet1.xml" else name
                xzf.writestr(arc, raw)
        xlsx_nul_bytes = xbuf_nul.getvalue().replace(
            b"xl/worksheets/sheet1.xmlXXXX", b"xl/worksheets/sheet1.xml\x00.sh"
        )

        # 4a & 4b. .xlsx backslash and traversal members
        xbuf_bs = io.BytesIO()
        with zipfile.ZipFile(xbuf_bs, "w", compression=zipfile.ZIP_DEFLATED) as xzf:
            for name, raw in orig_xlsx_entries:
                xzf.writestr(name, raw)
            xzf.writestr(r"xl\evil.xml", b"<x/>")

        xbuf_trav = io.BytesIO()
        with zipfile.ZipFile(xbuf_trav, "w", compression=zipfile.ZIP_DEFLATED) as xzf:
            for name, raw in orig_xlsx_entries:
                xzf.writestr(name, raw)
            xzf.writestr("../evil.xml", b"<x/>")

        # 6. .xlsx R4-2 corrupt DEFLATE, encrypted bit, method 99, corrupt LZMA, invalid UTF-8 filename
        xbuf_clean = io.BytesIO()
        with zipfile.ZipFile(xbuf_clean, "w", compression=zipfile.ZIP_DEFLATED) as xzf:
            for name, raw in orig_xlsx_entries:
                xzf.writestr(name, raw)
        xclean_bytes = xbuf_clean.getvalue()

        xbuf_lzma = io.BytesIO()
        with zipfile.ZipFile(xbuf_lzma, "w", compression=zipfile.ZIP_LZMA) as xzf:
            for name, raw in orig_xlsx_entries:
                xzf.writestr(name, raw)
        xcorrupt_lzma = _corrupt_first_member_stream(xbuf_lzma.getvalue(), offset=9)

        xbuf_utf8 = io.BytesIO()
        with zipfile.ZipFile(xbuf_utf8, "w", compression=zipfile.ZIP_DEFLATED) as xzf:
            for name, raw in orig_xlsx_entries:
                xzf.writestr(name, raw)
            xzf.writestr("xl/abcd.xml", b"<x/>")
        xbad_utf8 = _patch_zip_headers(xbuf_utf8.getvalue(), flag_or=0x0800).replace(
            b"xl/abcd.xml", b"xl/\xff\xfe\xff\xfe.xml"
        )

        xlsx_probes: list[tuple[str, bytes, type[BaseException] | None]] = [
            ("xlsx_bin_nul", xlsx_nul_bytes, None),
            ("xlsx_backslash", xbuf_bs.getvalue(), None),
            ("xlsx_traversal", xbuf_trav.getvalue(), None),
            ("xlsx_corrupt_deflate", _corrupt_first_member_stream(xclean_bytes), zlib.error),
            ("xlsx_encrypted", _patch_zip_headers(xclean_bytes, flag_or=0x0001), RuntimeError),
            ("xlsx_method_99", _patch_zip_headers(xclean_bytes, method_override=99), NotImplementedError),
            ("xlsx_corrupt_lzma", xcorrupt_lzma, lzma.LZMAError),
            ("xlsx_invalid_utf8", xbad_utf8, UnicodeDecodeError),
        ]
        for label, bad_xlsx, expected_exc in xlsx_probes:
            if expected_exc is not None:
                with self.assertRaises(expected_exc, msg=f"Fixture {label} did not trigger {expected_exc.__name__}"):
                    with zipfile.ZipFile(io.BytesIO(bad_xlsx), "r") as xzf_probe:
                        xzf_probe.testzip()
            xlsx_target.write_bytes(bad_xlsx)
            _repack_bundle(combo_dir, "combo-tong-ket-2026", Path(combo_art.zip_path))
            rep = auditor.run(combo_art, combo_listing, brief=combo_brief)
            failed = {c["name"] for c in rep.checks if not c["ok"]}
            self.assertFalse(rep.passed, msg=f".xlsx probe {label} must fail")
            self.assertIn("anti_stub_substance", failed, msg=f".xlsx probe {label} failed checks: {failed}")

        # 7. Positive regression check: all 6 canonical offers pass 100/100 cleanly
        for slug in CANONICAL_OFFERS:
            clean_settings = _make_settings(self.tmp_path / f"pos_{slug}")
            clean_llm = LLMClient(clean_settings)
            brief = MarketResearchAgent(clean_llm, settings=clean_settings).run(niche_hint=slug)
            art = ProductBuilderAgent(clean_settings).run(brief)
            listing = ListingCopyAgent(clean_llm, settings=clean_settings).run(brief, art)
            report = auditor.run(art, listing, brief=brief)
            self.assertTrue(report.passed, msg=f"Offer {slug} failed QA: {report.checks}")
            self.assertEqual(report.score, 100, msg=f"Offer {slug} score != 100: {report.checks}")


if __name__ == "__main__":
    unittest.main()

