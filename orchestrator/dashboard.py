"""Lightweight mobile-friendly Web Dashboard & Webhook receiver (Ko-fi / Manual VietQR)."""

from __future__ import annotations

import hmac
import html
import json
import urllib.parse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from .config import Settings
from .lead import LeadOrchestratorAgent
from .storage import StudioStorage


def parse_kofi_webhook(raw_body: bytes, expected_token: str) -> dict[str, Any] | None:
    """Validate and parse a Ko-fi form-encoded webhook payload (`data=<json>`)."""
    if not expected_token:
        return None
    text = raw_body.decode("utf-8", errors="replace")
    parsed_qs = urllib.parse.parse_qs(text)
    raw_json = parsed_qs.get("data", [""])[0]
    if not raw_json:
        try:
            payload = json.loads(text)
        except json.JSONDecodeError:
            return None
    else:
        try:
            payload = json.loads(raw_json)
        except json.JSONDecodeError:
            return None

    token = str(payload.get("verification_token", ""))
    if not hmac.compare_digest(token, expected_token):
        return None
    return payload


def render_dashboard_html(
    settings: Settings, storage: StudioStorage
) -> str:
    rev = storage.get_revenue_summary(settings.revenue_goal_usd)
    approvals = storage.list_approvals(limit=30)
    runs = storage.list_runs(limit=10)

    approval_cards = []
    for item in approvals:
        status_cls = {
            "pending": "badge-pending",
            "approved": "badge-ok",
            "published": "badge-ok",
            "rejected": "badge-rej",
        }.get(item["status"], "badge-pending")
        payload_preview = html.escape(json.dumps(item["payload"], ensure_ascii=False, indent=2))
        approval_cards.append(
            f"""
            <div class="item-card">
              <div class="row">
                <strong>#{item['id']} · {html.escape(item['title'])}</strong>
                <span class="badge {status_cls}">{html.escape(item['status'])}</span>
              </div>
              <div class="meta">Loại: {html.escape(item['item_type'])} · Kênh: {html.escape(item['channel'])}</div>
              <details><summary>Xem nội dung chi tiết để copy / đăng</summary><pre>{payload_preview}</pre></details>
              <div class="actions">
                <button onclick="setApproval({item['id']}, 'approved')">Duyệt</button>
                <button onclick="setApproval({item['id']}, 'published')">Đã đăng</button>
                <button class="danger" onclick="setApproval({item['id']}, 'rejected')">Từ chối</button>
              </div>
            </div>
            """
        )

    runs_rows = "".join(
        f"<tr><td>#{r['id']}</td><td>{html.escape(r['status'])}</td>"
        f"<td>{html.escape(r.get('product_slug') or '—')}</td>"
        f"<td>{html.escape(r['provider'])}</td><td>{html.escape(r['started_at'])}</td></tr>"
        for r in runs
    )

    tx_rows = "".join(
        f"<tr><td>{html.escape(t['source'])}</td><td>{html.escape(t['product_slug'])}</td>"
        f"<td>${t['amount_usd']:.2f}</td><td>{t['amount_vnd']:,} ₫</td>"
        f"<td>{'Đã xác thực' if t['verified'] else 'Nhập tay'}</td></tr>"
        for t in rev["recent_transactions"]
    ) or '<tr><td colspan="5" style="color:#64748b">Chưa có giao dịch thực tế nào (0 VNĐ / $0.00).</td></tr>'

    return f"""<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Agent Income Studio — Bảng điều khiển</title>
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; margin: 0; background: #f1f5f9; color: #0f172a; }}
    .wrap {{ max-width: 980px; margin: 20px auto; padding: 0 16px 40px; }}
    .card {{ background: #fff; border: 1px solid #e2e8f0; border-radius: 14px; padding: 20px; margin-bottom: 16px; }}
    h1 {{ margin: 0 0 6px; font-size: 22px; }}
    h2 {{ margin: 0 0 12px; font-size: 16px; }}
    .progress {{ height: 14px; background: #e2e8f0; border-radius: 999px; overflow: hidden; margin: 10px 0; }}
    .progress-bar {{ height: 100%; background: #4f46e5; width: {rev['progress_pct']}%; }}
    .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; }}
    .kpi {{ background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 10px; padding: 12px; }}
    .kpi small {{ color: #64748b; display: block; }}
    .kpi strong {{ font-size: 20px; }}
    .item-card {{ border: 1px solid #e2e8f0; border-radius: 10px; padding: 12px; margin-bottom: 10px; }}
    .row {{ display: flex; justify-content: space-between; align-items: center; gap: 8px; flex-wrap: wrap; }}
    .meta {{ font-size: 12px; color: #64748b; margin: 4px 0 8px; }}
    pre {{ background: #f8fafc; padding: 10px; border-radius: 8px; overflow-x: auto; font-size: 12px; }}
    .actions {{ display: flex; gap: 8px; margin-top: 8px; }}
    button {{ padding: 7px 12px; border-radius: 8px; border: 1px solid #cbd5e1; background: #fff; cursor: pointer; font-weight: 600; }}
    button.primary {{ background: #4f46e5; color: #fff; border-color: #4f46e5; }}
    button.danger {{ color: #dc2626; border-color: #fecaca; }}
    .badge {{ padding: 2px 8px; border-radius: 999px; font-size: 11px; font-weight: 700; }}
    .badge-pending {{ background: #fef3c7; color: #92400e; }}
    .badge-ok {{ background: #dcfce7; color: #166534; }}
    .badge-rej {{ background: #fee2e2; color: #991b1b; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
    th, td {{ text-align: left; padding: 8px; border-bottom: 1px solid #e2e8f0; }}
    input {{ padding: 8px; border: 1px solid #cbd5e1; border-radius: 8px; }}
  </style>
</head>
<body>
  <div class="wrap">
    <div class="card">
      <div class="row">
        <div>
          <h1>Agent Income Studio</h1>
          <div class="meta">Human-in-the-loop Multi-Agent Orchestrator · Provider: <b>{html.escape(settings.llm_provider)}</b></div>
        </div>
        <button class="primary" onclick="triggerRun()">Chạy 1 chu kỳ Agent mới</button>
      </div>
      <div class="progress"><div class="progress-bar"></div></div>
      <div class="grid">
        <div class="kpi"><small>Doanh thu thực tế</small><strong>${rev['total_usd']:.2f} / ${rev['goal_usd']:.2f}</strong></div>
        <div class="kpi"><small>Tổng VNĐ ghi nhận</small><strong>{rev['total_vnd']:,} ₫</strong></div>
        <div class="kpi"><small>Số đơn hàng</small><strong>{rev['tx_count']}</strong></div>
        <div class="kpi"><small>Tiến độ mục tiêu</small><strong>{rev['progress_pct']}%</strong></div>
      </div>
    </div>

    <div class="card">
      <h2>Hàng chờ duyệt (Human-in-the-Loop)</h2>
      {''.join(approval_cards) or '<p class="meta">Chưa có mục chờ duyệt. Nhấn nút phía trên để Agent trưởng chạy 1 chu kỳ.</p>'}
    </div>

    <div class="card">
      <h2>Ghi nhận giao dịch VietQR / Chuyển khoản thực tế</h2>
      <form id="saleForm" class="row" onsubmit="recordSale(event)">
        <input id="saleProduct" placeholder="Mã sản phẩm (VD: billcraft-pro)" value="billcraft-pro" required />
        <input id="saleVnd" type="number" placeholder="Số tiền VNĐ (VD: 79000)" value="79000" required />
        <input id="saleNote" placeholder="Ghi chú (VD: MB Bank CK)" />
        <button class="primary" type="submit">Ghi nhận đơn thật</button>
      </form>
      <table style="margin-top:14px">
        <thead><tr><th>Nguồn</th><th>Sản phẩm</th><th>USD</th><th>VNĐ</th><th>Trạng thái</th></tr></thead>
        <tbody>{tx_rows}</tbody>
      </table>
    </div>

    <div class="card">
      <h2>Lịch sử chạy của Agent trưởng</h2>
      <table>
        <thead><tr><th>Run</th><th>Trạng thái</th><th>Sản phẩm</th><th>Provider</th><th>Bắt đầu (UTC)</th></tr></thead>
        <tbody>{runs_rows}</tbody>
      </table>
    </div>
  </div>
  <script>
    async function setApproval(id, status) {{
      await fetch('/api/approvals/' + id, {{
        method: 'POST',
        headers: {{ 'Content-Type': 'application/json' }},
        body: JSON.stringify({{ status }})
      }});
      location.reload();
    }}
    async function triggerRun() {{
      await fetch('/api/run', {{ method: 'POST', headers: {{ 'Content-Type': 'application/json' }}, body: '{{}}' }});
      location.reload();
    }}
    async function recordSale(e) {{
      e.preventDefault();
      const vnd = parseInt(document.getElementById('saleVnd').value, 10) || 0;
      const usd = +(vnd / 25400).toFixed(2);
      await fetch('/api/revenue', {{
        method: 'POST',
        headers: {{ 'Content-Type': 'application/json' }},
        body: JSON.stringify({{
          source: 'vietqr_manual',
          product_slug: document.getElementById('saleProduct').value,
          amount_usd: usd,
          amount_vnd: vnd,
          currency: 'VND',
          buyer_note: document.getElementById('saleNote').value
        }})
      }});
      location.reload();
    }}
  </script>
</body>
</html>
"""


def create_dashboard_server(
    settings: Settings, storage: StudioStorage, lead: LeadOrchestratorAgent
) -> ThreadingHTTPServer:
    """Create a ThreadingHTTPServer serving the approval dashboard and Ko-fi webhook."""

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:
            return  # Keep server output clean

        def _send_json(self, code: int, payload: dict[str, Any]) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _read_body(self) -> bytes:
            length = int(self.headers.get("Content-Length", "0") or "0")
            return self.rfile.read(min(length, 1_000_000))

        def do_GET(self) -> None:
            if self.path == "/" or self.path.startswith("/?"):
                page = render_dashboard_html(settings, storage).encode("utf-8")
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(page)))
                self.end_headers()
                self.wfile.write(page)
                return
            if self.path == "/api/status":
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "revenue": storage.get_revenue_summary(settings.revenue_goal_usd),
                        "pending_approvals": len(storage.list_approvals(status="pending")),
                        "runs": storage.list_runs(limit=5),
                    },
                )
                return
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "not_found"})

        def do_POST(self) -> None:
            raw = self._read_body()

            if self.path == "/webhooks/kofi":
                payload = parse_kofi_webhook(raw, settings.kofi_verification_token)
                if payload is None:
                    self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "invalid_kofi_token"})
                    return
                amount_usd = float(payload.get("amount", 0) or 0)
                tx_id = str(payload.get("kofi_transaction_id", "") or payload.get("message_id", ""))
                row_id = storage.record_revenue(
                    source="kofi_webhook",
                    product_slug=str(payload.get("tier_name") or "kofi_shop"),
                    amount_usd=amount_usd,
                    currency=str(payload.get("currency", "USD")),
                    external_tx_id=tx_id or None,
                    verified=True,
                    buyer_note=str(payload.get("from_name", "")),
                )
                self._send_json(HTTPStatus.OK, {"ok": True, "recorded_id": row_id})
                return

            if self.path.startswith("/api/approvals/"):
                try:
                    item_id = int(self.path.rsplit("/", 1)[-1])
                    body = json.loads(raw.decode("utf-8") or "{}")
                    updated = storage.update_approval_status(
                        item_id, str(body.get("status", "")), str(body.get("note", ""))
                    )
                    self._send_json(HTTPStatus.OK, {"ok": updated})
                except (ValueError, json.JSONDecodeError) as exc:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                return

            if self.path == "/api/run":
                body = json.loads(raw.decode("utf-8") or "{}") if raw else {}
                res = lead.run_cycle(niche_hint=str(body.get("niche", "")), force=True)
                self._send_json(HTTPStatus.OK, res.to_dict())
                return

            if self.path == "/api/revenue":
                try:
                    body = json.loads(raw.decode("utf-8") or "{}")
                    row_id = storage.record_revenue(
                        source=str(body.get("source", "manual")),
                        product_slug=str(body.get("product_slug", "billcraft-pro")),
                        amount_usd=float(body.get("amount_usd", 0)),
                        amount_vnd=int(body.get("amount_vnd", 0)),
                        currency=str(body.get("currency", "VND")),
                        verified=False,
                        buyer_note=str(body.get("buyer_note", "")),
                    )
                    self._send_json(HTTPStatus.OK, {"ok": True, "id": row_id})
                except (ValueError, json.JSONDecodeError) as exc:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                return

            self._send_json(HTTPStatus.NOT_FOUND, {"error": "not_found"})

    return ThreadingHTTPServer((settings.dashboard_host, settings.dashboard_port), Handler)
