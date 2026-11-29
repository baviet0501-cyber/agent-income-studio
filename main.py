#!/usr/bin/env python3
"""CLI entrypoint for Multi-Agent Income Studio."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import inspect
import json
import math
import os
import sys
import zipfile
from dataclasses import replace
from pathlib import Path
from typing import Any

from orchestrator.agents import CATALOG_SEEDS, ProductBuilderAgent
from orchestrator.bounties import BountyScanner
from orchestrator.config import Settings, compute_deadline_status
from orchestrator.dashboard import create_dashboard_server
from orchestrator.integrations import GmailOperations, GoogleDriveSync
from orchestrator.lead import LeadOrchestratorAgent
from orchestrator.models import MarketBrief
from orchestrator.runner import ContinuousRunner
from orchestrator.storage import SQLITE_MAX_INT, StudioStorage


def _dump_json(payload: Any, *, indent: int | None = 2) -> str:
    return json.dumps(payload, ensure_ascii=False, indent=indent, allow_nan=False)


def _load_script_module(script_path: Path, module_name: str) -> Any | None:
    if not script_path.exists():
        return None
    spec = importlib.util.spec_from_file_location(module_name, script_path)
    if spec is None or spec.loader is None:
        return None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = mod
    try:
        spec.loader.exec_module(mod)
    except Exception:
        sys.modules.pop(module_name, None)
        raise
    return mod


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _run_package_all(
    settings: Settings,
    products_dir: Path,
    dist_dir: Path,
) -> dict[str, Any]:
    """Invoke `scripts/build_releases.py` (M2 contract) or fall back to ProductBuilderAgent."""
    script_path = settings.root_dir / "scripts" / "build_releases.py"
    mod = _load_script_module(script_path, "ais_build_releases")
    if mod is not None and hasattr(mod, "build_all_releases"):
        releases = mod.build_all_releases(products_dir, dist_dir, env=dict(os.environ))
        return {
            "ok": True,
            "packager": "scripts/build_releases.py",
            "products_dir": str(products_dir),
            "dist_dir": str(dist_dir),
            "releases": releases,
        }

    # Parallel-safe fallback when scripts/build_releases.py is not yet present
    local_settings = replace(settings, root_dir=products_dir.parent, output_dir=dist_dir)
    builder = ProductBuilderAgent(local_settings)
    releases: list[dict[str, Any]] = []
    for seed in CATALOG_SEEDS:
        if seed.get("offer_type") == "productized_service":
            continue
        curated = products_dir / seed["slug"]
        if not curated.exists() and seed["slug"] != "combo-tong-ket-2026":
            continue
        brief = MarketBrief(
            slug=seed["slug"],
            title=seed["title"],
            target_audience=seed["target_audience"],
            pain_point=seed["pain_point"],
            pain_point_vi=seed["pain_point_vi"],
            product_format=seed["product_format"],
            suggested_price_usd=float(seed["suggested_price_usd"]),
            suggested_price_vnd=int(seed["suggested_price_vnd"]),
            recommended_channels=list(seed["recommended_channels"]),
            keywords=list(seed["keywords"]),
            rationale=seed["rationale"],
            vietqr_memo=str(seed.get("vietqr_memo") or ""),
            offer_type=str(seed.get("offer_type") or "digital_product"),
            track=str(seed.get("track") or "vn_single"),
            hypothesis_id=str(seed.get("hypothesis_id") or "H1"),
            deposit_vnd=int(seed.get("deposit_vnd") or 0),
            features_vi=list(seed.get("features_vi") or []),
            features_en=list(seed.get("features_en") or []),
        )
        artifact = builder.run(brief)
        zpath = Path(artifact.zip_path)
        with zipfile.ZipFile(zpath, "r") as zf:
            zfiles = [n for n in zf.namelist() if not n.endswith("/")]
        releases.append(
            {
                "slug": brief.slug,
                "version": str(seed.get("version") or "2.0.0"),
                "zip_path": str(zpath),
                "sha256": _sha256_file(zpath),
                "size_bytes": zpath.stat().st_size,
                "files": zfiles,
            }
        )
    return {
        "ok": True,
        "packager": "fallback_product_builder",
        "products_dir": str(products_dir),
        "dist_dir": str(dist_dir),
        "releases": releases,
    }


def _run_build_storefront(settings: Settings, output_dir: Path) -> tuple[int, dict[str, Any]]:
    """Invoke `scripts/build_storefront.py` cleanly across both M3 and legacy 0-arg signatures."""
    script_path = settings.root_dir / "scripts" / "build_storefront.py"
    mod = _load_script_module(script_path, "ais_build_storefront")
    if mod is None or not hasattr(mod, "build_storefront"):
        return 1, {
            "ok": False,
            "error": f"scripts/build_storefront.py not found at {script_path}",
        }

    fn = mod.build_storefront
    sig = inspect.signature(fn)
    if "output_dir" in sig.parameters:
        kwargs: dict[str, Any] = {"output_dir": output_dir}
        if "env" in sig.parameters:
            kwargs["env"] = dict(os.environ)
        result = fn(**kwargs)
        if isinstance(result, dict):
            payload = {"ok": True, **result}
        else:
            payload = {
                "ok": True,
                "output_dir": str(output_dir),
                "files_written": [str(result)],
            }
        return 0, payload

    # Legacy 0-arg scripts/build_storefront.py compatibility
    out_file = fn()
    return 0, {
        "ok": True,
        "output_dir": str(Path(out_file).parent),
        "files_written": [str(out_file)],
        "legacy_mode": True,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Multi-Agent Income Studio — Agent trưởng điều phối tạo sản phẩm số (Human-in-the-Loop)"
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--once", action="store_true", help="Chạy 1 chu kỳ điều phối đủ 5 sub-agents")
    group.add_argument("--daemon", action="store_true", help="Chạy định kỳ 24/7 trên VPS/máy cá nhân")
    group.add_argument(
        "--dashboard", action="store_true", help="Khởi chạy giao diện web duyệt & webhooks thanh toán"
    )
    group.add_argument("--status", action="store_true", help="Xem trạng thái doanh thu, hạn chót & giả thuyết")
    group.add_argument(
        "--record-sale-vnd",
        type=int,
        metavar="VND",
        help="Ghi nhận 1 giao dịch VietQR thực tế (VNĐ)",
    )
    group.add_argument(
        "--sync-orders",
        action="store_true",
        help="Quét Gmail tìm thông báo nhận tiền MB Bank, ghi nhận doanh thu xác thực & tạo nháp giao hàng",
    )
    group.add_argument(
        "--sync-drive",
        action="store_true",
        help="Đồng bộ gói release ZIP & .xlsx lên Google Drive riêng tư",
    )
    group.add_argument(
        "--evaluate-pivots",
        action="store_true",
        help="Đánh giá giả thuyết H1–H4 theo quy tắc 48 giờ và ghi nhận quyết định pivot",
    )
    group.add_argument(
        "--scan-bounties",
        action="store_true",
        help="Quét BountyHub PayPal (<12h, 0 PR, <3 comments, Python/JS/TS; loại trừ HHS/Algora/Opire/crypto)",
    )
    group.add_argument(
        "--package-all",
        action="store_true",
        help="Đóng gói toàn bộ sản phẩm & Combo release ZIP kèm manifest SHA256",
    )
    group.add_argument(
        "--build-storefront",
        action="store_true",
        help="Xây dựng storefront song ngữ & công cụ miễn phí vào docs/",
    )

    parser.add_argument("--json", action="store_true", help="Xuất kết quả định dạng JSON chuẩn")
    parser.add_argument("--niche", default="", help="Gợi ý sản phẩm (VD: billcraft-pro, combo-tong-ket-2026)")
    parser.add_argument("--product", default="billcraft-pro", help="Mã sản phẩm khi ghi nhận doanh thu")
    parser.add_argument("--buyer", default="", help="Thông tin liên hệ khách hàng (Zalo/Email)")
    parser.add_argument("--ref", default="", help="Mã tham chiếu giao dịch (chống trùng lặp)")
    parser.add_argument("--note", default="", help="Ghi chú giao dịch")
    parser.add_argument(
        "--verified",
        action="store_true",
        help="Đánh dấu giao dịch đã xác thực ngân hàng khi dùng --record-sale-vnd",
    )
    parser.add_argument("--interval", type=int, default=0, help="Chu kỳ lặp (giây) khi chạy --daemon")
    parser.add_argument("--force", action="store_true", help="Bỏ qua giới hạn ngày/mục tiêu/hạn chót")
    parser.add_argument("--port", type=int, default=None, help="Cổng lắng nghe của --dashboard")
    parser.add_argument("--host", default="", help="Host lắng nghe của --dashboard")
    parser.add_argument("--dry-run", action="store_true", help="Chạy mô phỏng chỉ đọc (không ghi/gửi)")
    parser.add_argument(
        "--send",
        action="store_true",
        help="Cho phép gửi email giao hàng trực tiếp trong --sync-orders (mặc định chỉ tạo Draft)",
    )
    parser.add_argument("--max", type=int, default=20, help="Số lượng tối đa tin nhắn/issue cần quét")
    parser.add_argument("--folder-id", default="", help="Google Drive folder ID đích cho --sync-drive")
    parser.add_argument("--products-dir", default="", help="Thư mục products nguồn cho --package-all")
    parser.add_argument("--dist-dir", default="", help="Thư mục dist cho --package-all / --sync-drive")
    parser.add_argument("--output-dir", default="", help="Thư mục xuất storefront cho --build-storefront")
    parser.add_argument(
        "--max-age-hours",
        type=float,
        default=12.0,
        help="Tuổi tối đa (giờ) của issue trong --scan-bounties (mặc định: 12.0)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    root_dir = Path(__file__).resolve().parent
    settings = Settings.load(root_dir)
    storage = StudioStorage(settings.db_path)
    lead = LeadOrchestratorAgent(settings, storage)

    if args.once:
        result = lead.run_cycle(niche_hint=args.niche, force=args.force)
        print(_dump_json(result.to_dict()))
        return 0 if result.status != "failed" else 1

    if args.daemon:
        runner = ContinuousRunner(settings, storage, lead)
        runner.run_forever(interval_seconds=args.interval or None)
        return 0

    if args.dashboard:
        dash_settings = replace(
            settings,
            dashboard_host=args.host.strip() or settings.dashboard_host,
            dashboard_port=args.port if args.port is not None else settings.dashboard_port,
        )
        server = create_dashboard_server(dash_settings, storage, lead)
        bound_host, bound_port = server.server_address[:2]
        print(
            f"[Dashboard] Listening at http://{bound_host}:{bound_port} "
            "(Ctrl+C to stop)"
        )
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\n[Dashboard] Shutting down cleanly.")
        finally:
            server.server_close()
        return 0

    if args.status:
        storage.ensure_default_hypotheses()
        rev = storage.get_revenue_summary(
            settings.revenue_goal_usd, goal_deadline=settings.goal_deadline
        )
        deadline = compute_deadline_status(settings.goal_deadline)
        payload = {
            "provider": settings.llm_provider,
            "goal_usd": settings.revenue_goal_usd,
            "goal_deadline": deadline["goal_deadline"],
            "days_remaining": deadline["days_remaining"],
            "deadline_passed": deadline["deadline_passed"],
            "vnd_per_usd": settings.vnd_per_usd,
            "revenue": rev,
            "active_hypotheses": storage.list_hypotheses(status="active"),
            "latest_pivot_decisions": storage.list_pivot_decisions(limit=10),
            "pending_approvals": len(storage.list_approvals(status="pending")),
            "recent_runs": storage.list_runs(limit=5),
        }
        print(_dump_json(payload))
        return 0

    if args.record_sale_vnd is not None:
        if args.record_sale_vnd <= 0 or args.record_sale_vnd > SQLITE_MAX_INT:
            print(
                _dump_json(
                    {"ok": False, "error": "amount_vnd must be a positive 64-bit integer"},
                    indent=None,
                )
            )
            return 1
        try:
            usd = round(args.record_sale_vnd / settings.vnd_per_usd, 2)
            if not math.isfinite(usd) or usd <= 0:
                raise ValueError("amount_vnd is too small (rounds to $0.00 USD)")
            buyer_note = " | ".join(p for p in (args.buyer.strip(), args.note.strip()) if p)
            ext_ref = args.ref.strip() or None
            row_id = storage.record_revenue(
                source="vietqr_cli",
                product_slug=args.product,
                amount_usd=usd,
                amount_vnd=args.record_sale_vnd,
                currency="VND",
                external_tx_id=ext_ref,
                verified=bool(args.verified),
                buyer_note=buyer_note,
            )
        except (ValueError, OverflowError) as exc:
            print(_dump_json({"ok": False, "error": str(exc) or "invalid_sale_amount"}, indent=None))
            return 1
        print(
            _dump_json(
                {
                    "ok": True,
                    "recorded_id": row_id,
                    "duplicate": row_id is None,
                    "verified": bool(args.verified),
                    "amount_vnd": args.record_sale_vnd,
                    "amount_usd": usd,
                    "revenue": storage.get_revenue_summary(
                        settings.revenue_goal_usd, goal_deadline=settings.goal_deadline
                    ),
                }
            )
        )
        return 0

    if args.sync_orders:
        gmail_ops = GmailOperations()
        res = gmail_ops.sync_orders(
            storage,
            max_messages=max(1, args.max),
            vnd_per_usd=settings.vnd_per_usd,
            dry_run=bool(args.dry_run),
            send=bool(args.send),
            owner_email=settings.owner_email,
            site_base_url=settings.site_base_url,
            owner_contact=settings.owner_contact or settings.owner_zalo or settings.owner_email,
        )
        print(_dump_json(res))
        return 0

    if args.sync_drive:
        drive = GoogleDriveSync()
        folder_id = args.folder_id.strip() or settings.gdrive_folder_id
        dist_dir = Path(args.dist_dir).resolve() if args.dist_dir else settings.output_dir
        res = drive.sync_artifacts(dist_dir, folder_id, dry_run=bool(args.dry_run))
        print(_dump_json(res))
        return 0 if res.get("ok") else 1

    if args.evaluate_pivots:
        decisions = lead.evaluate_pivots()
        payload = {
            "ok": True,
            "evaluated_count": len(decisions),
            "decisions": [d.to_dict() for d in decisions],
            "hypotheses": storage.list_hypotheses(),
        }
        print(_dump_json(payload))
        return 0

    if args.scan_bounties:
        try:
            scanner = BountyScanner(max_age_hours=args.max_age_hours)
        except ValueError as exc:
            print(_dump_json({"ok": False, "error": str(exc)}, indent=None))
            return 1
        report = scanner.scan(limit=max(1, args.max))
        print(_dump_json(report))
        return 0

    if args.package_all:
        products_dir = (
            Path(args.products_dir).resolve() if args.products_dir else (settings.root_dir / "products")
        )
        dist_dir = Path(args.dist_dir).resolve() if args.dist_dir else settings.output_dir
        res = _run_package_all(settings, products_dir, dist_dir)
        print(_dump_json(res))
        return 0 if res.get("ok") else 1

    if args.build_storefront:
        out_dir = Path(args.output_dir).resolve() if args.output_dir else (settings.root_dir / "docs")
        rc, res = _run_build_storefront(settings, out_dir)
        print(_dump_json(res))
        return rc

    return 0


if __name__ == "__main__":
    sys.exit(main())
