#!/usr/bin/env python3
"""CLI entrypoint for Multi-Agent Income Studio."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from orchestrator.config import Settings
from orchestrator.dashboard import create_dashboard_server
from orchestrator.lead import LeadOrchestratorAgent
from orchestrator.runner import ContinuousRunner
from orchestrator.storage import StudioStorage


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Multi-Agent Income Studio — Agent trưởng điều phối tạo sản phẩm số (Human-in-the-Loop)"
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--once", action="store_true", help="Chạy 1 chu kỳ điều phối đủ 5 sub-agents")
    group.add_argument("--daemon", action="store_true", help="Chạy định kỳ 24/7 trên VPS/máy cá nhân")
    group.add_argument("--dashboard", action="store_true", help="Khởi chạy giao diện web duyệt & theo dõi doanh thu")
    group.add_argument("--status", action="store_true", help="Xem trạng thái doanh thu & hàng chờ duyệt")
    group.add_argument("--record-sale-vnd", type=int, metavar="VND", help="Ghi nhận 1 giao dịch VietQR thực tế (VNĐ)")

    parser.add_argument("--niche", default="", help="Gợi ý sản phẩm (VD: billcraft-pro, shopmargin)")
    parser.add_argument("--product", default="billcraft-pro", help="Mã sản phẩm khi ghi nhận doanh thu")
    parser.add_argument("--note", default="", help="Ghi chú giao dịch")
    parser.add_argument("--interval", type=int, default=0, help="Chu kỳ lặp (giây) khi chạy --daemon")
    parser.add_argument("--force", action="store_true", help="Bỏ qua giới hạn chu kỳ/ngày cho lần chạy thủ công")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    settings = Settings.load(Path(__file__).resolve().parent)
    storage = StudioStorage(settings.db_path)
    lead = LeadOrchestratorAgent(settings, storage)

    if args.once:
        result = lead.run_cycle(niche_hint=args.niche, force=args.force)
        print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
        return 0 if result.status != "failed" else 1

    if args.daemon:
        runner = ContinuousRunner(settings, storage, lead)
        runner.run_forever(interval_seconds=args.interval or None)
        return 0

    if args.dashboard:
        server = create_dashboard_server(settings, storage, lead)
        print(
            f"[Dashboard] Listening at http://{settings.dashboard_host}:{settings.dashboard_port} "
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
        payload = {
            "provider": settings.llm_provider,
            "revenue": storage.get_revenue_summary(settings.revenue_goal_usd),
            "pending_approvals": len(storage.list_approvals(status="pending")),
            "recent_runs": storage.list_runs(limit=5),
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0

    if args.record_sale_vnd is not None:
        usd = round(args.record_sale_vnd / 25400.0, 2)
        row_id = storage.record_revenue(
            source="vietqr_cli",
            product_slug=args.product,
            amount_usd=usd,
            amount_vnd=args.record_sale_vnd,
            currency="VND",
            verified=False,
            buyer_note=args.note,
        )
        print(
            json.dumps(
                {
                    "recorded_id": row_id,
                    "revenue": storage.get_revenue_summary(settings.revenue_goal_usd),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    return 0


if __name__ == "__main__":
    sys.exit(main())
