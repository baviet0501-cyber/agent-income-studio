"""Lightweight mobile-friendly Web Dashboard & Verified Payment Webhooks (Ko-fi / Payhip / SePay)."""

from __future__ import annotations

import hashlib
import hmac
import html
import json
import logging
import math
import re
import urllib.parse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from .agents import CATALOG_SEEDS, resolve_product_slug_from_text
from .config import DEFAULT_VND_PER_USD, Settings, compute_deadline_status
from .lead import LeadOrchestratorAgent
from .models import ExperimentKpi
from .storage import SQLITE_MAX_INT, StudioStorage, sanitize_surrogates, sanitize_text

logger = logging.getLogger(__name__)

MAX_BODY_BYTES = 1_000_000
MAX_AMOUNT_USD = 1e9
MAX_AMOUNT_VND = 1e14
MAX_KPI_VALUE = 1e15

FX_TO_USD: dict[str, float] = {
    "USD": 1.0,
    "EUR": 1.08,
    "GBP": 1.27,
    "AUD": 0.65,
    "CAD": 0.71,
    "SGD": 0.74,
    "JPY": 0.0065,
    "KRW": 0.00072,
}
ZERO_DECIMAL_CURRENCIES: frozenset[str] = frozenset({"VND", "JPY", "KRW"})


def _safe_compare_digest(a: str, b: str) -> bool:
    """Constant-time string comparison via UTF-8 bytes (safe for arbitrary non-ASCII & surrogate inputs)."""
    return hmac.compare_digest(
        a.encode("utf-8", errors="surrogatepass"),
        b.encode("utf-8", errors="surrogatepass"),
    )


def convert_currency_to_usd_vnd(
    amount: float,
    currency: str,
    vnd_per_usd: float = DEFAULT_VND_PER_USD,
) -> tuple[float, int, str]:
    """Convert a positive finite amount into `(amount_usd, amount_vnd, normalized_currency)`."""
    if isinstance(amount, bool) or not isinstance(amount, (int, float)):
        raise ValueError("amount must be numeric")
    try:
        amt = float(amount)
    except OverflowError as exc:
        raise ValueError("amount_out_of_range") from exc
    if not math.isfinite(amt) or amt <= 0:
        raise ValueError("amount must be a positive finite number")

    rate_vnd = (
        vnd_per_usd
        if (
            not isinstance(vnd_per_usd, bool)
            and isinstance(vnd_per_usd, (int, float))
            and math.isfinite(vnd_per_usd)
            and vnd_per_usd >= 1.0
        )
        else DEFAULT_VND_PER_USD
    )
    curr = sanitize_text(currency or "USD").strip().upper() or "USD"

    if curr == "VND":
        if amt > MAX_AMOUNT_VND:
            raise ValueError("amount_out_of_range")
        amount_vnd = int(round(amt))
        if amount_vnd <= 0:
            raise ValueError("amount_too_small")
        amount_usd = round(amount_vnd / rate_vnd, 2)
        if not math.isfinite(amount_usd) or amount_usd > MAX_AMOUNT_USD:
            raise ValueError("amount_out_of_range")
        if amount_usd <= 0:
            raise ValueError("amount_too_small")
        return amount_usd, amount_vnd, "VND"

    if curr not in FX_TO_USD:
        raise ValueError(f"unsupported_currency:{curr}")

    fx = FX_TO_USD[curr]
    raw_usd = amt * fx
    if not math.isfinite(raw_usd) or raw_usd > MAX_AMOUNT_USD:
        raise ValueError("amount_out_of_range")
    amount_usd = round(raw_usd, 2)
    if amount_usd <= 0:
        raise ValueError("amount_too_small")
    raw_vnd = amount_usd * rate_vnd
    if not math.isfinite(raw_vnd) or raw_vnd > MAX_AMOUNT_VND:
        raise ValueError("amount_out_of_range")
    amount_vnd = int(round(raw_vnd))
    if amount_vnd <= 0:
        raise ValueError("amount_too_small")
    return amount_usd, amount_vnd, curr


def _parse_positive_number(raw_val: Any) -> float:
    if raw_val is None or isinstance(raw_val, bool):
        raise ValueError("invalid_amount")
    try:
        if isinstance(raw_val, (int, float)):
            num = float(raw_val)
        elif isinstance(raw_val, str):
            cleaned = raw_val.strip().replace(",", "")
            if not cleaned:
                raise ValueError("invalid_amount")
            num = float(cleaned)
        else:
            raise ValueError("invalid_amount")
    except OverflowError as exc:
        raise ValueError("amount_out_of_range") from exc
    if not math.isfinite(num) or num <= 0:
        raise ValueError("invalid_amount")
    return num


def _parse_non_negative_number(raw_val: Any, default: float = 0.0) -> float:
    if raw_val is None or raw_val == "":
        return default
    if isinstance(raw_val, bool) or not isinstance(raw_val, (int, float, str)):
        raise ValueError("numeric field must be numeric")
    try:
        if isinstance(raw_val, str):
            cleaned = raw_val.strip().replace(",", "")
            if not cleaned:
                return default
            num = float(cleaned)
        else:
            num = float(raw_val)
    except OverflowError as exc:
        raise ValueError("numeric field out of range") from exc
    if not math.isfinite(num) or num < 0:
        raise ValueError("numeric field must be non-negative and finite")
    if num > MAX_KPI_VALUE:
        raise ValueError("numeric field out of range")
    return num


def _parse_non_negative_int(raw_val: Any, default: int = 0) -> int:
    val = _parse_non_negative_number(raw_val, float(default))
    return int(round(val))


def _parse_bool(raw_val: Any, default: bool = False) -> bool:
    if raw_val is None or raw_val == "":
        return default
    if isinstance(raw_val, bool):
        return raw_val
    if isinstance(raw_val, int):
        return raw_val != 0
    if isinstance(raw_val, float):
        if not math.isfinite(raw_val):
            raise ValueError("boolean field must be finite")
        return raw_val != 0.0
    if isinstance(raw_val, str):
        low = raw_val.strip().lower()
        if low in {"true", "1", "yes", "y", "on"}:
            return True
        if low in {"false", "0", "no", "n", "off"}:
            return False
        raise ValueError(f"invalid_boolean:{sanitize_text(raw_val)}")
    raise ValueError("boolean field must be boolean, number, or string")


def parse_kofi_webhook_detailed(
    raw_body: bytes, expected_token: str
) -> tuple[dict[str, Any] | None, int, str]:
    """Validate and parse a Ko-fi form-encoded (`data=<json>`) or direct JSON webhook payload."""
    if not expected_token:
        return None, int(HTTPStatus.SERVICE_UNAVAILABLE), "kofi_webhook_not_configured"
    if not raw_body or not raw_body.strip():
        return None, int(HTTPStatus.BAD_REQUEST), "empty_kofi_payload"
    try:
        text = raw_body.decode("utf-8")
    except UnicodeDecodeError:
        return None, int(HTTPStatus.BAD_REQUEST), "invalid_utf8"

    stripped = text.lstrip()
    if stripped.startswith("{") or stripped.startswith("["):
        try:
            payload = json.loads(stripped)
        except (json.JSONDecodeError, ValueError, RecursionError):
            return None, int(HTTPStatus.BAD_REQUEST), "invalid_json"
    else:
        parsed_qs = urllib.parse.parse_qs(text, keep_blank_values=True)
        if "data" not in parsed_qs or not parsed_qs["data"] or not parsed_qs["data"][0].strip():
            return None, int(HTTPStatus.BAD_REQUEST), "missing_data_field"
        try:
            payload = json.loads(parsed_qs["data"][0])
        except (json.JSONDecodeError, ValueError, RecursionError):
            return None, int(HTTPStatus.BAD_REQUEST), "invalid_json"

    if not isinstance(payload, dict):
        return None, int(HTTPStatus.BAD_REQUEST), "json_body_must_be_object"

    token = str(payload.get("verification_token") or "")
    if not token or not _safe_compare_digest(token, expected_token):
        return None, int(HTTPStatus.UNAUTHORIZED), "invalid_kofi_token"
    return sanitize_surrogates(payload), int(HTTPStatus.OK), ""


def parse_kofi_webhook(raw_body: bytes, expected_token: str) -> dict[str, Any] | None:
    """Backward-compatible wrapper returning parsed Ko-fi payload on HTTP 200 else None."""
    payload, status, _ = parse_kofi_webhook_detailed(raw_body, expected_token)
    return payload if status == HTTPStatus.OK else None


def extract_kofi_product_slug(payload: dict[str, Any]) -> tuple[str, str]:
    """Resolve `(product_slug, item_summary)` inspecting Ko-fi `shop_items`, `tier_name`, `message`, and `type`."""
    shop_items = payload.get("shop_items")
    summary_parts: list[str] = []
    if isinstance(shop_items, list) and shop_items:
        first_fallback = ""
        for item in shop_items:
            if not isinstance(item, dict):
                continue
            var_name = str(item.get("variation_name") or "").strip()
            prod_name = str(item.get("product_name") or "").strip()
            link_code = str(item.get("direct_link_code") or "").strip()
            qty = item.get("quantity", 1)
            label = var_name or prod_name or link_code
            if label:
                piece = f"{label} x{qty}"
                if link_code and link_code != label:
                    piece += f" [{link_code}]"
                summary_parts.append(piece)

            for candidate in (var_name, prod_name, link_code):
                resolved = resolve_product_slug_from_text(candidate)
                if resolved:
                    return resolved, "; ".join(summary_parts)

            if not first_fallback:
                if var_name:
                    first_fallback = re.sub(r"[^a-z0-9\-]+", "-", var_name.lower()).strip("-")
                elif prod_name:
                    first_fallback = re.sub(r"[^a-z0-9\-]+", "-", prod_name.lower()).strip("-")
                elif link_code:
                    first_fallback = f"kofi:{link_code}"
        if first_fallback:
            return first_fallback, "; ".join(summary_parts)

    tier_name = str(payload.get("tier_name") or "").strip()
    if tier_name:
        resolved = resolve_product_slug_from_text(tier_name)
        return (resolved or tier_name), "; ".join(summary_parts)

    message = str(payload.get("message") or "").strip()
    if message:
        resolved = resolve_product_slug_from_text(message)
        if resolved:
            return resolved, "; ".join(summary_parts)

    kofi_type = str(payload.get("type") or "").strip().lower()
    if kofi_type:
        norm_type = re.sub(r"[^a-z0-9]+", "_", kofi_type).strip("_")
        if norm_type:
            return f"kofi_{norm_type}", "; ".join(summary_parts)

    return "kofi_shop", "; ".join(summary_parts)


def verify_payhip_signature(
    raw_body: bytes,
    payload: dict[str, Any],
    header_sig: str,
    secret: str,
) -> bool:
    """Verify Payhip webhook signature via official `sha256(api_key)` or `HMAC-SHA256(secret, raw_body)`."""
    if not secret:
        return False
    secret_bytes = secret.encode("utf-8", errors="surrogatepass")
    expected_sha256 = hashlib.sha256(secret_bytes).hexdigest().lower()
    expected_hmac = hmac.new(secret_bytes, raw_body, hashlib.sha256).hexdigest().lower()

    body_sig = str(payload.get("signature") or "").strip().lower()
    if body_sig.startswith("sha256="):
        body_sig = body_sig[7:].strip()

    hdr_sig = (header_sig or "").strip().lower()
    if hdr_sig.startswith("sha256="):
        hdr_sig = hdr_sig[7:].strip()

    if body_sig and (
        _safe_compare_digest(body_sig, expected_sha256)
        or _safe_compare_digest(body_sig, expected_hmac)
    ):
        return True
    if hdr_sig and (
        _safe_compare_digest(hdr_sig, expected_hmac)
        or _safe_compare_digest(hdr_sig, expected_sha256)
    ):
        return True
    return False


def parse_payhip_amount(payload: dict[str, Any], currency: str) -> float:
    """Parse Payhip `price` (cents int per official spec, float, or string) or `amount` into major units."""
    curr = (currency or "USD").strip().upper() or "USD"
    is_zero_decimal = curr in ZERO_DECIMAL_CURRENCIES

    if "price" in payload and payload["price"] is not None:
        raw = payload["price"]
        if isinstance(raw, bool):
            raise ValueError("invalid_amount")
        try:
            if isinstance(raw, int):
                val = float(raw) if is_zero_decimal else raw / 100.0
            elif isinstance(raw, float):
                val = raw
            elif isinstance(raw, str):
                s = raw.strip().replace(",", "")
                if not s:
                    raise ValueError("invalid_amount")
                if "." in s:
                    val = float(s)
                elif re.fullmatch(r"\d+", s):
                    int_val = int(s)
                    val = float(int_val) if is_zero_decimal else int_val / 100.0
                else:
                    val = float(s)
            else:
                raise ValueError("invalid_amount")
        except OverflowError as exc:
            raise ValueError("amount_out_of_range") from exc
        if not math.isfinite(val) or val <= 0:
            raise ValueError("invalid_amount")
        return val

    if "amount" in payload and payload["amount"] is not None:
        return _parse_positive_number(payload["amount"])

    raise ValueError("invalid_amount")


def extract_payhip_product_slug(payload: dict[str, Any]) -> tuple[str, str]:
    """Resolve canonical product slug from Payhip `items` array or top-level fields."""
    items = payload.get("items")
    item_notes: list[str] = []
    if isinstance(items, list) and items:
        fallback_slug = ""
        for item in items:
            if not isinstance(item, dict):
                continue
            pname = str(item.get("product_name") or "").strip()
            pkey = str(item.get("product_key") or item.get("product_id") or "").strip()
            qty = item.get("quantity", 1)
            if pname or pkey:
                item_notes.append(f"{pname or pkey} x{qty}")
            for candidate in (pname, pkey, str(item.get("product_permalink") or "")):
                resolved = resolve_product_slug_from_text(candidate)
                if resolved:
                    return resolved, "; ".join(item_notes)
            if not fallback_slug:
                if pname:
                    fallback_slug = re.sub(r"[^a-z0-9\-]+", "-", pname.lower()).strip("-")
                elif pkey:
                    fallback_slug = f"payhip:{pkey}"
        if fallback_slug:
            return fallback_slug, "; ".join(item_notes)

    for key in ("product_name", "product_key", "plan_name"):
        val = str(payload.get(key) or "").strip()
        if val:
            resolved = resolve_product_slug_from_text(val)
            if resolved:
                return resolved, val
            slug = re.sub(r"[^a-z0-9\-]+", "-", val.lower()).strip("-")
            if slug:
                return (f"payhip:{val}" if key == "product_key" else slug), val

    return "payhip_sale", "; ".join(item_notes)


def verify_sepay_token(headers: Any, expected_token: str) -> bool:
    """Verify SePay webhook auth (`Authorization: Apikey <token>` or `X-Sepay-Token`)."""
    if not expected_token:
        return False
    auth_header = str(headers.get("Authorization") or "").strip()
    provided = ""
    if auth_header:
        parts = auth_header.split(None, 1)
        if len(parts) == 2 and parts[0].lower() == "apikey":
            provided = parts[1].strip()
    if not provided:
        provided = str(headers.get("X-Sepay-Token") or "").strip()
    return bool(provided) and _safe_compare_digest(provided, expected_token)


def render_dashboard_html(settings: Settings, storage: StudioStorage) -> str:
    storage.ensure_default_hypotheses()
    rev = storage.get_revenue_summary(
        settings.revenue_goal_usd, goal_deadline=settings.goal_deadline
    )
    deadline = compute_deadline_status(settings.goal_deadline)
    approvals = storage.list_approvals(limit=30)
    runs = storage.list_runs(limit=10)
    hypotheses = storage.list_hypotheses(limit=20)
    decisions = storage.list_pivot_decisions(limit=12)

    offer_options = "".join(
        f'<option value="{html.escape(item["slug"])}">{html.escape(item["title"])} ({item["suggested_price_vnd"]:,}đ)</option>'
        for item in CATALOG_SEEDS
    )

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

    hyp_rows = ""
    for hyp in hypotheses:
        kpi = hyp.get("latest_kpi") or {}
        dec = hyp.get("latest_decision") or {}
        verdict = dec.get("verdict") or "—"
        hyp_rows += (
            f"<tr>"
            f"<td><b>{html.escape(hyp['hypothesis_id'])}</b><br/><small>{html.escape(hyp['track'])}</small></td>"
            f"<td>{html.escape(hyp['title'])}</td>"
            f"<td><span class='badge badge-pending'>{html.escape(hyp['status'])}</span></td>"
            f"<td>visits={int(kpi.get('visits') or 0)} · intents={int(kpi.get('checkout_intents') or 0)} · "
            f"inq={int(kpi.get('inquiries') or 0)} · orders={int(kpi.get('paid_orders') or 0)}</td>"
            f"<td><b>{html.escape(str(verdict))}</b></td>"
            f"</tr>"
        )

    decision_rows = "".join(
        f"<tr><td><b>{html.escape(d['hypothesis_id'])}</b></td>"
        f"<td><b>{html.escape(d['verdict'])}</b></td>"
        f"<td>{html.escape(d['reason'])}</td>"
        f"<td>{html.escape(d['recommended_action'])}</td>"
        f"<td>{html.escape(d['decided_at'])}</td></tr>"
        for d in decisions
    ) or '<tr><td colspan="5" style="color:#64748b">Chưa có bản đánh giá pivot nào. Nhấn nút Đánh giá 48h.</td></tr>'

    runs_rows = "".join(
        f"<tr><td>#{r['id']}</td><td>{html.escape(r['status'])}</td>"
        f"<td>{html.escape(r.get('product_slug') or '—')}</td>"
        f"<td>{html.escape(r['provider'])}</td><td>{html.escape(r['started_at'])}</td></tr>"
        for r in runs
    )

    tx_rows = "".join(
        f"<tr><td>{html.escape(t['source'])}</td><td>{html.escape(t['product_slug'])}</td>"
        f"<td>${t['amount_usd']:.2f}</td><td>{t['amount_vnd']:,} ₫</td>"
        f"<td>{'Đã xác thực' if t['verified'] else 'Chưa xác thực'}</td></tr>"
        for t in rev["recent_transactions"]
    ) or '<tr><td colspan="5" style="color:#64748b">Chưa có giao dịch thực tế nào (0 VNĐ / $0.00).</td></tr>'

    # Security invariant: NEVER interpolate settings.dashboard_token value into HTML!
    auth_input_html = (
        '<div style="margin-top:10px">'
        '<label for="dashToken" class="meta">Dashboard API Token (bắt buộc cho thao tác ghi): </label>'
        '<input id="dashToken" type="password" placeholder="Nhập AIS_DASHBOARD_TOKEN" autocomplete="off" />'
        "</div>"
        if settings.dashboard_token
        else ""
    )

    days_label = (
        f"Hết hạn ({deadline['goal_deadline']})"
        if deadline["deadline_passed"]
        else f"Còn {deadline['days_remaining']} ngày (đến {deadline['goal_deadline']})"
    )

    return sanitize_text(
        f"""<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Agent Income Studio — Bảng điều khiển</title>
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; margin: 0; background: #f1f5f9; color: #0f172a; }}
    .wrap {{ max-width: 1060px; margin: 20px auto; padding: 0 16px 40px; }}
    .card {{ background: #fff; border: 1px solid #e2e8f0; border-radius: 14px; padding: 20px; margin-bottom: 16px; }}
    h1 {{ margin: 0 0 6px; font-size: 22px; }}
    h2 {{ margin: 0 0 12px; font-size: 16px; }}
    .progress {{ height: 14px; background: #e2e8f0; border-radius: 999px; overflow: hidden; margin: 10px 0; }}
    .progress-bar {{ height: 100%; background: #4f46e5; width: {rev['progress_pct']}%; }}
    .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(175px, 1fr)); gap: 12px; }}
    .kpi {{ background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 10px; padding: 12px; }}
    .kpi small {{ color: #64748b; display: block; }}
    .kpi strong {{ font-size: 19px; }}
    .item-card {{ border: 1px solid #e2e8f0; border-radius: 10px; padding: 12px; margin-bottom: 10px; }}
    .row {{ display: flex; justify-content: space-between; align-items: center; gap: 8px; flex-wrap: wrap; }}
    .meta {{ font-size: 12px; color: #64748b; margin: 4px 0 8px; }}
    pre {{ background: #f8fafc; padding: 10px; border-radius: 8px; overflow-x: auto; font-size: 12px; }}
    .actions {{ display: flex; gap: 8px; margin-top: 8px; flex-wrap: wrap; }}
    button {{ padding: 7px 12px; border-radius: 8px; border: 1px solid #cbd5e1; background: #fff; cursor: pointer; font-weight: 600; }}
    button.primary {{ background: #4f46e5; color: #fff; border-color: #4f46e5; }}
    button.danger {{ color: #dc2626; border-color: #fecaca; }}
    .badge {{ padding: 2px 8px; border-radius: 999px; font-size: 11px; font-weight: 700; }}
    .badge-pending {{ background: #fef3c7; color: #92400e; }}
    .badge-ok {{ background: #dcfce7; color: #166534; }}
    .badge-rej {{ background: #fee2e2; color: #991b1b; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
    th, td {{ text-align: left; padding: 8px; border-bottom: 1px solid #e2e8f0; vertical-align: top; }}
    input, select {{ padding: 8px; border: 1px solid #cbd5e1; border-radius: 8px; }}
  </style>
</head>
<body>
  <div class="wrap">
    <div class="card">
      <div class="row">
        <div>
          <h1>Agent Income Studio</h1>
          <div class="meta">Human-in-the-loop Multi-Agent Orchestrator · Provider: <b>{html.escape(settings.llm_provider)}</b> · {html.escape(days_label)}</div>
        </div>
        <div class="actions">
          <button onclick="evaluatePivots()">Đánh giá Pivot 48h</button>
          <button class="primary" onclick="triggerRun()">Chạy 1 chu kỳ Agent mới</button>
        </div>
      </div>
      {auth_input_html}
      <div class="progress"><div class="progress-bar"></div></div>
      <div class="grid">
        <div class="kpi"><small>Doanh thu ĐÃ XÁC THỰC</small><strong>${rev['verified_usd']:.2f} / ${rev['goal_usd']:.2f}</strong></div>
        <div class="kpi"><small>Chưa xác thực (nhập tay)</small><strong>${rev['unverified_usd']:.2f}</strong></div>
        <div class="kpi"><small>VNĐ đã xác thực</small><strong>{rev['verified_vnd']:,} ₫</strong></div>
        <div class="kpi"><small>Tiến độ mục tiêu (Verified)</small><strong>{rev['progress_pct']}%</strong></div>
        <div class="kpi"><small>Hạn chót Sprint</small><strong>{html.escape(deadline['goal_deadline'])}</strong></div>
      </div>
    </div>

    <div class="card">
      <div class="row">
        <h2>Giả thuyết thị trường &amp; Quyết định Pivot 48h (H1–H4)</h2>
      </div>
      <table>
        <thead><tr><th>Mã / Track</th><th>Giả thuyết</th><th>Trạng thái</th><th>KPI gần nhất</th><th>Verdict</th></tr></thead>
        <tbody>{hyp_rows}</tbody>
      </table>
      <form id="kpiForm" class="row" style="margin-top:12px" onsubmit="submitKpi(event)">
        <select id="kpiHyp"><option value="H1">H1</option><option value="H2">H2</option><option value="H3">H3</option><option value="H4">H4</option></select>
        <input id="kpiVisits" type="number" min="0" placeholder="Visits" value="0" />
        <input id="kpiIntents" type="number" min="0" placeholder="Checkout intents" value="0" />
        <input id="kpiInquiries" type="number" min="0" placeholder="Inquiries" value="0" />
        <input id="kpiOrders" type="number" min="0" placeholder="Paid orders" value="0" />
        <button type="submit">Cập nhật KPI</button>
      </form>
      <table style="margin-top:12px">
        <thead><tr><th>ID</th><th>Verdict</th><th>Lý do</th><th>Hành động đề xuất</th><th>UTC</th></tr></thead>
        <tbody>{decision_rows}</tbody>
      </table>
    </div>

    <div class="card">
      <h2>Hàng chờ duyệt (Human-in-the-Loop)</h2>
      {''.join(approval_cards) or '<p class="meta">Chưa có mục chờ duyệt. Nhấn nút phía trên để Agent trưởng chạy 1 chu kỳ.</p>'}
    </div>

    <div class="card">
      <h2>Ghi nhận giao dịch VietQR / Chuyển khoản thực tế</h2>
      <form id="saleForm" class="row" onsubmit="recordSale(event)">
        <input id="saleProduct" list="canonicalOffers" placeholder="Mã sản phẩm (VD: combo-tong-ket-2026)" value="billcraft-pro" required />
        <datalist id="canonicalOffers">{offer_options}</datalist>
        <input id="saleVnd" type="number" placeholder="Số tiền VNĐ (VD: 99000)" value="99000" required />
        <input id="saleNote" placeholder="Ghi chú (VD: MB Bank CK)" />
        <button class="primary" type="submit">Ghi nhận đơn</button>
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
    const VND_PER_USD = {settings.vnd_per_usd};
    function authHeaders() {{
      const headers = {{ 'Content-Type': 'application/json' }};
      const el = document.getElementById('dashToken');
      if (el && el.value.trim()) {{
        headers['X-Dashboard-Token'] = el.value.trim();
      }}
      return headers;
    }}
    async function setApproval(id, status) {{
      await fetch('/api/approvals/' + id, {{
        method: 'POST',
        headers: authHeaders(),
        body: JSON.stringify({{ status }})
      }});
      location.reload();
    }}
    async function triggerRun() {{
      await fetch('/api/run', {{
        method: 'POST',
        headers: authHeaders(),
        body: JSON.stringify({{ force: false }})
      }});
      location.reload();
    }}
    async function evaluatePivots() {{
      await fetch('/api/pivots/evaluate', {{
        method: 'POST',
        headers: authHeaders(),
        body: '{{}}'
      }});
      location.reload();
    }}
    async function submitKpi(e) {{
      e.preventDefault();
      await fetch('/api/hypotheses/kpi', {{
        method: 'POST',
        headers: authHeaders(),
        body: JSON.stringify({{
          hypothesis_id: document.getElementById('kpiHyp').value,
          visits: parseInt(document.getElementById('kpiVisits').value, 10) || 0,
          checkout_intents: parseInt(document.getElementById('kpiIntents').value, 10) || 0,
          inquiries: parseInt(document.getElementById('kpiInquiries').value, 10) || 0,
          paid_orders: parseInt(document.getElementById('kpiOrders').value, 10) || 0
        }})
      }});
      location.reload();
    }}
    async function recordSale(e) {{
      e.preventDefault();
      const vnd = parseInt(document.getElementById('saleVnd').value, 10) || 0;
      const usd = +(vnd / VND_PER_USD).toFixed(2);
      await fetch('/api/revenue', {{
        method: 'POST',
        headers: authHeaders(),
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
    )


def create_dashboard_server(
    settings: Settings, storage: StudioStorage, lead: LeadOrchestratorAgent
) -> ThreadingHTTPServer:
    """Create a ThreadingHTTPServer serving the approval dashboard & Ko-fi/Payhip/SePay webhooks."""

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:
            return  # Keep server output clean

        def _send_json(
            self,
            code: int,
            payload: dict[str, Any],
            extra_headers: dict[str, str] | None = None,
        ) -> None:
            body = sanitize_text(
                json.dumps(payload, ensure_ascii=False, allow_nan=False)
            ).encode("utf-8", errors="replace")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            if extra_headers:
                for hk, hv in extra_headers.items():
                    self.send_header(hk, hv)
            self.end_headers()
            self.wfile.write(body)

        def _read_raw_body(self) -> tuple[bytes | None, int, str]:
            raw_len = self.headers.get("Content-Length", "0")
            try:
                length = int(raw_len or "0")
            except ValueError:
                return None, int(HTTPStatus.BAD_REQUEST), "invalid_content_length"
            if length < 0:
                return None, int(HTTPStatus.BAD_REQUEST), "invalid_content_length"
            if length > MAX_BODY_BYTES:
                return None, int(HTTPStatus.REQUEST_ENTITY_TOO_LARGE), "payload_too_large"
            return self.rfile.read(length), int(HTTPStatus.OK), ""

        def _read_json_body(
            self, raw: bytes, *, allow_empty: bool = False, sanitize: bool = True
        ) -> tuple[dict[str, Any] | None, str | None]:
            if not raw or not raw.strip():
                return ({}, None) if allow_empty else (None, "empty_json_body")
            try:
                parsed = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError, ValueError, RecursionError):
                return None, "invalid_json"
            if not isinstance(parsed, dict):
                return None, "json_body_must_be_object"
            if sanitize:
                parsed = sanitize_surrogates(parsed)
            return parsed, None

        def _check_dashboard_auth(self) -> bool:
            expected = settings.dashboard_token
            if not expected:
                return True
            auth = str(self.headers.get("Authorization") or "").strip()
            provided = ""
            if auth.lower().startswith("bearer "):
                provided = auth[7:].strip()
            if not provided:
                provided = str(self.headers.get("X-Dashboard-Token") or "").strip()
            return bool(provided) and _safe_compare_digest(provided, expected)

        def _require_dashboard_auth(self) -> bool:
            if self._check_dashboard_auth():
                return True
            self._send_json(
                HTTPStatus.UNAUTHORIZED,
                {"error": "unauthorized"},
                extra_headers={"WWW-Authenticate": "Bearer"},
            )
            return False

        def do_GET(self) -> None:
            try:
                path = urllib.parse.urlsplit(self.path).path
                if path == "/":
                    page = sanitize_text(render_dashboard_html(settings, storage)).encode(
                        "utf-8", errors="replace"
                    )
                    self.send_response(HTTPStatus.OK)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Content-Length", str(len(page)))
                    self.end_headers()
                    self.wfile.write(page)
                    return

                if path == "/api/status":
                    storage.ensure_default_hypotheses()
                    rev = storage.get_revenue_summary(
                        settings.revenue_goal_usd, goal_deadline=settings.goal_deadline
                    )
                    deadline = compute_deadline_status(settings.goal_deadline)
                    self._send_json(
                        HTTPStatus.OK,
                        {
                            "provider": settings.llm_provider,
                            "goal_usd": settings.revenue_goal_usd,
                            "goal_deadline": deadline["goal_deadline"],
                            "days_remaining": deadline["days_remaining"],
                            "deadline_passed": deadline["deadline_passed"],
                            "vnd_per_usd": settings.vnd_per_usd,
                            "revenue": rev,
                            "pending_approvals": len(storage.list_approvals(status="pending")),
                            "hypotheses": storage.list_hypotheses(limit=20),
                            "pivot_decisions": storage.list_pivot_decisions(limit=10),
                            "runs": storage.list_runs(limit=5),
                        },
                    )
                    return

                if path == "/api/hypotheses":
                    storage.ensure_default_hypotheses()
                    self._send_json(HTTPStatus.OK, {"hypotheses": storage.list_hypotheses(limit=50)})
                    return

                if path == "/api/pivots":
                    self._send_json(
                        HTTPStatus.OK, {"pivot_decisions": storage.list_pivot_decisions(limit=30)}
                    )
                    return

                self._send_json(HTTPStatus.NOT_FOUND, {"error": "not_found"})
            except Exception:
                logger.exception("Unhandled error in dashboard GET %s", self.path)
                self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "internal_server_error"})

        def do_POST(self) -> None:
            try:
                path = urllib.parse.urlsplit(self.path).path
                raw, read_status, read_err = self._read_raw_body()
                if raw is None:
                    self._send_json(read_status, {"error": read_err})
                    return

                # --- External Webhooks (exempt from AIS_DASHBOARD_TOKEN; provider-authenticated) ---
                if path == "/webhooks/kofi":
                    self._handle_kofi_webhook(raw)
                    return

                if path == "/webhooks/payhip":
                    self._handle_payhip_webhook(raw)
                    return

                if path == "/webhooks/sepay":
                    self._handle_sepay_webhook(raw)
                    return

                # --- Protected Mutating Dashboard APIs ---
                if path.startswith("/api/"):
                    if not self._require_dashboard_auth():
                        return

                if path == "/api/run":
                    body, err = self._read_json_body(raw, allow_empty=False)
                    if err or body is None:
                        self._send_json(HTTPStatus.BAD_REQUEST, {"error": err or "invalid_json"})
                        return
                    niche = str(body.get("niche") or "")
                    try:
                        force_flag = _parse_bool(body.get("force"), False)
                    except ValueError as exc:
                        self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                        return
                    res = lead.run_cycle(niche_hint=niche, force=force_flag)
                    self._send_json(HTTPStatus.OK, res.to_dict())
                    return

                if path == "/api/revenue":
                    self._handle_manual_revenue(raw)
                    return

                if path == "/api/pivots/evaluate":
                    _, err = self._read_json_body(raw, allow_empty=True)
                    if err:
                        self._send_json(HTTPStatus.BAD_REQUEST, {"error": err})
                        return
                    decisions = lead.evaluate_pivots()
                    self._send_json(
                        HTTPStatus.OK,
                        {"ok": True, "decisions": [d.to_dict() for d in decisions]},
                    )
                    return

                if path == "/api/hypotheses/kpi":
                    self._handle_hypothesis_kpi(raw)
                    return

                if path.startswith("/api/approvals/"):
                    self._handle_approval_update(path, raw)
                    return

                self._send_json(HTTPStatus.NOT_FOUND, {"error": "not_found"})
            except Exception:
                logger.exception("Unhandled error in dashboard POST %s", self.path)
                self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "internal_server_error"})

        def _handle_kofi_webhook(self, raw: bytes) -> None:
            payload, status, err = parse_kofi_webhook_detailed(raw, settings.kofi_verification_token)
            if payload is None:
                self._send_json(status, {"error": err})
                return

            try:
                raw_amt = _parse_positive_number(payload.get("amount"))
                raw_curr = str(payload.get("currency") or "USD").strip().upper() or "USD"
                amount_usd, amount_vnd, norm_curr = convert_currency_to_usd_vnd(
                    raw_amt, raw_curr, settings.vnd_per_usd
                )
            except ValueError as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc) or "invalid_amount"})
                return

            slug, item_summary = extract_kofi_product_slug(payload)
            raw_tx = str(payload.get("kofi_transaction_id") or payload.get("message_id") or "").strip()
            external_tx_id = f"kofi:{raw_tx}" if raw_tx else None

            note_parts = [
                str(payload.get("from_name") or "").strip(),
                item_summary,
            ]
            buyer_note = " | ".join(p for p in note_parts if p)

            row_id = storage.record_revenue(
                source="kofi_webhook",
                product_slug=slug,
                amount_usd=amount_usd,
                amount_vnd=amount_vnd,
                currency=norm_curr,
                external_tx_id=external_tx_id,
                verified=True,
                buyer_note=buyer_note,
            )
            self._send_json(
                HTTPStatus.OK,
                {
                    "ok": True,
                    "recorded_id": row_id,
                    "duplicate": row_id is None,
                    "product_slug": slug,
                    "amount_usd": amount_usd,
                    "amount_vnd": amount_vnd,
                    "currency": norm_curr,
                },
            )

        def _handle_payhip_webhook(self, raw: bytes) -> None:
            if not settings.payhip_webhook_secret:
                self._send_json(
                    HTTPStatus.SERVICE_UNAVAILABLE, {"error": "payhip_webhook_not_configured"}
                )
                return

            payload, err = self._read_json_body(raw, allow_empty=False, sanitize=False)
            if err or payload is None:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": err or "invalid_json"})
                return

            header_sig = str(
                self.headers.get("X-Payhip-Signature")
                or self.headers.get("Payhip-Signature")
                or ""
            )
            if not verify_payhip_signature(raw, payload, header_sig, settings.payhip_webhook_secret):
                self._send_json(HTTPStatus.FORBIDDEN, {"error": "invalid_payhip_signature"})
                return

            payload = sanitize_surrogates(payload)

            event_type = str(payload.get("type") or "paid").strip().lower()
            if event_type not in {"paid", "sale", "subscription.created"}:
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "ok": True,
                        "ignored": True,
                        "event_type": event_type,
                        "recorded_id": None,
                    },
                )
                return

            raw_curr = str(payload.get("currency") or "USD").strip().upper() or "USD"
            try:
                major_amount = parse_payhip_amount(payload, raw_curr)
                amount_usd, amount_vnd, norm_curr = convert_currency_to_usd_vnd(
                    major_amount, raw_curr, settings.vnd_per_usd
                )
            except ValueError as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc) or "invalid_amount"})
                return

            slug, item_summary = extract_payhip_product_slug(payload)
            buyer_email = str(
                payload.get("email")
                or payload.get("buyer_email")
                or payload.get("customer_email")
                or ""
            ).strip()
            raw_tx = str(
                payload.get("id")
                or payload.get("sale_id")
                or payload.get("subscription_id")
                or ""
            ).strip()
            external_tx_id = f"payhip:{raw_tx}" if raw_tx else None

            note_parts = [
                buyer_email,
                item_summary,
            ]
            buyer_note = " | ".join(p for p in note_parts if p)

            row_id = storage.record_revenue(
                source="payhip_webhook",
                product_slug=slug,
                amount_usd=amount_usd,
                amount_vnd=amount_vnd,
                currency=norm_curr,
                external_tx_id=external_tx_id,
                verified=True,
                buyer_note=buyer_note,
            )
            self._send_json(
                HTTPStatus.OK,
                {
                    "ok": True,
                    "recorded_id": row_id,
                    "duplicate": row_id is None,
                    "product_slug": slug,
                    "amount_usd": amount_usd,
                    "amount_vnd": amount_vnd,
                    "currency": norm_curr,
                },
            )

        def _handle_sepay_webhook(self, raw: bytes) -> None:
            if not settings.sepay_webhook_token:
                self._send_json(
                    HTTPStatus.SERVICE_UNAVAILABLE,
                    {"ok": False, "success": False, "error": "sepay_webhook_not_configured"},
                )
                return

            if not verify_sepay_token(self.headers, settings.sepay_webhook_token):
                self._send_json(
                    HTTPStatus.FORBIDDEN,
                    {"ok": False, "success": False, "error": "invalid_sepay_token"},
                )
                return

            payload, err = self._read_json_body(raw, allow_empty=False)
            if err or payload is None:
                self._send_json(
                    HTTPStatus.BAD_REQUEST,
                    {"ok": False, "success": False, "error": err or "invalid_json"},
                )
                return

            transfer_type = str(payload.get("transferType") or "").strip().lower()
            if transfer_type != "in":
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "ok": True,
                        "success": True,
                        "ignored": True,
                        "reason": "non_incoming_transfer",
                        "recorded_id": None,
                    },
                )
                return

            try:
                raw_vnd = _parse_positive_number(payload.get("transferAmount"))
                amount_usd, amount_vnd, _ = convert_currency_to_usd_vnd(
                    raw_vnd, "VND", settings.vnd_per_usd
                )
            except ValueError as exc:
                self._send_json(
                    HTTPStatus.BAD_REQUEST,
                    {"ok": False, "success": False, "error": str(exc) or "invalid_transfer_amount"},
                )
                return

            memo_text = f"{payload.get('content') or ''}\n{payload.get('description') or ''}"
            slug = resolve_product_slug_from_text(memo_text)
            if slug is None:
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "ok": True,
                        "success": True,
                        "ignored": True,
                        "reason": "unmatched_memo",
                        "recorded_id": None,
                    },
                )
                return

            sepay_id = str(payload.get("id") or "").strip()
            ref_code = str(payload.get("referenceCode") or "").strip()
            if sepay_id:
                tx_key: str | None = f"sepay:{sepay_id}"
            elif ref_code:
                tx_key = f"sepay:ref:{ref_code}"
            else:
                tx_key = None

            buyer_note = " | ".join(
                p
                for p in (
                    str(payload.get("gateway") or "").strip(),
                    ref_code,
                    str(payload.get("content") or "").strip()[:120],
                )
                if p
            )

            row_id = storage.record_revenue(
                source="sepay_webhook",
                product_slug=slug,
                amount_usd=amount_usd,
                amount_vnd=amount_vnd,
                currency="VND",
                external_tx_id=tx_key,
                verified=True,
                buyer_note=buyer_note,
            )
            self._send_json(
                HTTPStatus.OK,
                {
                    "ok": True,
                    "success": True,
                    "recorded_id": row_id,
                    "duplicate": row_id is None,
                    "product_slug": slug,
                    "amount_vnd": amount_vnd,
                    "amount_usd": amount_usd,
                },
            )

        def _handle_manual_revenue(self, raw: bytes) -> None:
            body, err = self._read_json_body(raw, allow_empty=False)
            if err or body is None:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": err or "invalid_json"})
                return

            try:
                raw_usd = body.get("amount_usd")
                raw_vnd = body.get("amount_vnd")
                has_usd = raw_usd is not None and raw_usd != ""
                has_vnd = raw_vnd is not None and raw_vnd != ""
                if not has_usd and not has_vnd:
                    raise ValueError("amount_usd or amount_vnd is required")

                rate = (
                    settings.vnd_per_usd
                    if (
                        not isinstance(settings.vnd_per_usd, bool)
                        and isinstance(settings.vnd_per_usd, (int, float))
                        and math.isfinite(settings.vnd_per_usd)
                        and settings.vnd_per_usd >= 1.0
                    )
                    else DEFAULT_VND_PER_USD
                )
                if has_usd:
                    parsed_usd = _parse_positive_number(raw_usd)
                    if parsed_usd > MAX_AMOUNT_USD:
                        raise ValueError("amount_out_of_range")
                    amount_usd = round(parsed_usd, 2)
                    if amount_usd <= 0:
                        raise ValueError("amount_too_small")
                else:
                    amount_usd = 0.0
                if has_vnd:
                    parsed_vnd = _parse_positive_number(raw_vnd)
                    if parsed_vnd > MAX_AMOUNT_VND:
                        raise ValueError("amount_out_of_range")
                    amount_vnd = int(round(parsed_vnd))
                    if amount_vnd <= 0:
                        raise ValueError("amount_too_small")
                else:
                    amount_vnd = 0

                if has_vnd and not has_usd:
                    amount_usd = round(amount_vnd / rate, 2)
                    if not math.isfinite(amount_usd) or amount_usd > MAX_AMOUNT_USD:
                        raise ValueError("amount_out_of_range")
                    if amount_usd <= 0:
                        raise ValueError("amount_too_small")
                elif has_usd and not has_vnd:
                    raw_vnd_calc = amount_usd * rate
                    if not math.isfinite(raw_vnd_calc) or raw_vnd_calc > MAX_AMOUNT_VND:
                        raise ValueError("amount_out_of_range")
                    amount_vnd = int(round(raw_vnd_calc))
                    if amount_vnd <= 0:
                        raise ValueError("amount_too_small")

                product_slug = str(body.get("product_slug") or "billcraft-pro").strip() or "billcraft-pro"
                source = str(body.get("source") or "manual").strip() or "manual"
                currency = str(body.get("currency") or "VND").strip().upper() or "VND"
                ext_tx = str(body.get("external_tx_id") or "").strip() or None
                buyer_note = str(body.get("buyer_note") or "").strip()

                row_id = storage.record_revenue(
                    source=source,
                    product_slug=product_slug,
                    amount_usd=amount_usd,
                    amount_vnd=amount_vnd,
                    currency=currency,
                    external_tx_id=ext_tx,
                    verified=False,
                    buyer_note=buyer_note,
                )
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "ok": True,
                        "id": row_id,
                        "duplicate": row_id is None,
                        "amount_usd": amount_usd,
                        "amount_vnd": amount_vnd,
                    },
                )
            except ValueError as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})

        def _handle_hypothesis_kpi(self, raw: bytes) -> None:
            body, err = self._read_json_body(raw, allow_empty=False)
            if err or body is None:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": err or "invalid_json"})
                return

            hyp_id = str(
                body.get("hypothesis_id") or body.get("hypothesis_code") or ""
            ).strip()
            if not hyp_id:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "hypothesis_id_required"})
                return

            storage.ensure_default_hypotheses()
            if storage.get_hypothesis(hyp_id) is None:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": f"unknown_hypothesis:{hyp_id}"})
                return

            try:
                intents_raw = (
                    body["checkout_intents"]
                    if "checkout_intents" in body
                    else body.get("checkout_clicks", 0)
                )
                rev_usd_raw = (
                    body["verified_revenue_usd"]
                    if "verified_revenue_usd" in body
                    else body.get("revenue_usd", 0.0)
                )
                rev_vnd_raw = (
                    body["verified_revenue_vnd"]
                    if "verified_revenue_vnd" in body
                    else body.get("revenue_vnd", 0)
                )
                kpi = ExperimentKpi(
                    hypothesis_id=hyp_id,
                    visits=_parse_non_negative_int(body.get("visits"), 0),
                    tool_uses=_parse_non_negative_int(body.get("tool_uses"), 0),
                    checkout_intents=_parse_non_negative_int(intents_raw, 0),
                    inquiries=_parse_non_negative_int(body.get("inquiries"), 0),
                    outreach_sent=_parse_non_negative_int(body.get("outreach_sent"), 0),
                    paid_orders=_parse_non_negative_int(body.get("paid_orders"), 0),
                    verified_revenue_vnd=_parse_non_negative_int(rev_vnd_raw, 0),
                    verified_revenue_usd=round(_parse_non_negative_number(rev_usd_raw, 0.0), 2),
                    bounty_matches=_parse_non_negative_int(body.get("bounty_matches"), 0),
                    maintainer_responsive=_parse_bool(body.get("maintainer_responsive"), False),
                    elapsed_hours=_parse_non_negative_number(body.get("elapsed_hours"), 0.0),
                    source=str(body.get("source") or "dashboard").strip() or "dashboard",
                    notes=str(body.get("notes") or "").strip(),
                )
            except ValueError as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                return

            row_id = storage.record_experiment_kpi(kpi)
            self._send_json(
                HTTPStatus.OK,
                {"ok": True, "id": row_id, "hypothesis_id": hyp_id},
            )

        def _handle_approval_update(self, path: str, raw: bytes) -> None:
            suffix = path[len("/api/approvals/") :].strip("/")
            parts = suffix.split("/")
            action_map = {
                "approve": "approved",
                "reject": "rejected",
                "publish": "published",
            }
            if len(parts) == 2 and parts[1] in action_map:
                try:
                    item_id = int(parts[0])
                except ValueError:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "invalid_approval_id"})
                    return
                if item_id < 1 or item_id > SQLITE_MAX_INT:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "invalid_approval_id"})
                    return
                body, err = self._read_json_body(raw, allow_empty=True)
                if err or body is None:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": err or "invalid_json"})
                    return
                new_status = action_map[parts[1]]
                note = str(body.get("note") or "")
            elif len(parts) == 1:
                try:
                    item_id = int(parts[0])
                except ValueError:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "invalid_approval_id"})
                    return
                if item_id < 1 or item_id > SQLITE_MAX_INT:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "invalid_approval_id"})
                    return
                body, err = self._read_json_body(raw, allow_empty=False)
                if err or body is None:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": err or "invalid_json"})
                    return
                new_status = str(body.get("status") or "").strip()
                note = str(body.get("note") or "")
            else:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "not_found"})
                return

            try:
                updated = storage.update_approval_status(item_id, new_status, note)
            except ValueError as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                return
            self._send_json(HTTPStatus.OK, {"ok": updated, "id": item_id, "status": new_status})

    return ThreadingHTTPServer((settings.dashboard_host, settings.dashboard_port), Handler)
