"""SQLite persistence layer for runs, agent logs, approval queue, hypotheses, KPIs, pivots & revenue."""

from __future__ import annotations

import json
import math
import re
import sqlite3
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from .config import DEFAULT_GOAL_DEADLINE, DEFAULT_REVENUE_GOAL_USD, compute_deadline_status
from .models import ExperimentKpi, MarketHypothesis, PivotDecision, utc_now_iso

VALID_HYPOTHESIS_STATUSES = frozenset({"active", "scaling", "pivoted", "stopped", "validated"})
VALID_PIVOT_VERDICTS = frozenset({"KEEP", "SCALE", "PIVOT", "STOP", "MONITOR"})
SQLITE_MAX_INT = (1 << 63) - 1
_SURROGATE_RE = re.compile(r"[\ud800-\udfff]")


def sanitize_text(value: str) -> str:
    """Replace lone UTF-16 surrogates (U+D800..U+DFFF) with U+FFFD for strict UTF-8 safety."""
    if not value or value.isascii():
        return value
    return _SURROGATE_RE.sub("\ufffd", value)


def _safe_json_dumps(value: Any) -> str:
    """Serialize JSON with ensure_ascii=False while guaranteeing strict UTF-8 (no lone surrogates)."""
    return sanitize_text(json.dumps(value, ensure_ascii=False))


def sanitize_surrogates(obj: Any) -> Any:
    """Iteratively replace lone UTF-16 surrogates across nested JSON-like containers.

    Uses an explicit heap stack (zero Python call-stack recursion) so deep JSON
    accepted by CPython's C json.loads (1,000-5,000+ levels) never triggers RecursionError.
    """
    if isinstance(obj, str):
        return sanitize_text(obj)
    if not isinstance(obj, (dict, list, tuple)):
        return obj

    is_root_tuple = isinstance(obj, tuple)
    root: Any = {} if isinstance(obj, dict) else []
    stack: list[tuple[Any, Any]] = [(obj, root)]
    tuple_fixups: list[tuple[Any, Any, list[Any]]] = []

    while stack:
        src, dst = stack.pop()
        if isinstance(src, dict):
            for k, v in src.items():
                sk = sanitize_text(k) if isinstance(k, str) else k
                if isinstance(v, str):
                    dst[sk] = sanitize_text(v)
                elif isinstance(v, dict):
                    child: Any = {}
                    dst[sk] = child
                    stack.append((v, child))
                elif isinstance(v, list):
                    child = []
                    dst[sk] = child
                    stack.append((v, child))
                elif isinstance(v, tuple):
                    child = []
                    dst[sk] = child
                    tuple_fixups.append((dst, sk, child))
                    stack.append((v, child))
                else:
                    dst[sk] = v
        else:
            for idx, v in enumerate(src):
                if isinstance(v, str):
                    dst.append(sanitize_text(v))
                elif isinstance(v, dict):
                    child = {}
                    dst.append(child)
                    stack.append((v, child))
                elif isinstance(v, list):
                    child = []
                    dst.append(child)
                    stack.append((v, child))
                elif isinstance(v, tuple):
                    child = []
                    dst.append(child)
                    tuple_fixups.append((dst, idx, child))
                    stack.append((v, child))
                else:
                    dst.append(v)

    for parent, key_or_idx, tmp_list in reversed(tuple_fixups):
        if parent[key_or_idx] is tmp_list:
            parent[key_or_idx] = tuple(tmp_list)

    return tuple(root) if is_root_tuple else root


def _validate_non_negative_int(value: Any, field_name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field_name} must be a non-negative finite integer")
    if isinstance(value, int):
        if value < 0 or value > SQLITE_MAX_INT:
            raise ValueError(f"{field_name} must be between 0 and {SQLITE_MAX_INT}")
        return value
    if not math.isfinite(value) or value < 0 or value > SQLITE_MAX_INT:
        raise ValueError(f"{field_name} must be a non-negative finite integer within SQLite range")
    iv = int(value)
    if iv > SQLITE_MAX_INT:
        raise ValueError(f"{field_name} exceeds SQLite 64-bit integer limit")
    return iv


def _validate_non_negative_float(value: Any, field_name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field_name} must be a non-negative finite number")
    try:
        fv = float(value)
    except OverflowError as exc:
        raise ValueError(f"{field_name} is out of float range") from exc
    if not math.isfinite(fv) or fv < 0:
        raise ValueError(f"{field_name} must be a non-negative finite number")
    return fv


def build_default_hypotheses() -> list[MarketHypothesis]:
    """Return canonical H1-H4 falsifiable sprint hypotheses for the 2026-11-29 -> 2026-12-05 sprint."""
    now = utc_now_iso()
    return [
        MarketHypothesis(
            hypothesis_id="H1",
            track="vn_bundle",
            title="VN Value-First Tools -> 99k Pro Apps & 249k Hero Combo",
            statement=(
                "Free zero-login 2026 Vietnam HKD tax / Shopee-TikTok margin & invoice tools on GitHub Pages "
                "convert visitors into 99k VND single Pro apps and 249k VND Combo Tong Ket 2026 & Tet 2027 "
                "via instant MB Bank VietQR."
            ),
            target_offers=[
                "combo-tong-ket-2026",
                "billcraft-pro",
                "freelance-scope-shield-kit",
                "smallshop-profit-margin-calc",
            ],
            channels=["github_pages_tools", "threads_facebook_vn", "vietqr_mb_bank"],
            status="active",
            test_window_hours=48,
            success_criteria="48h: >=150 visits, >=10 checkout intents, >=2 paid orders (>=498,000 VND verified)",
            pivot_trigger="24h <50 visits OR 48h >=15 checkout intents with 0 paid orders",
            pivot_action=(
                "Switch lead magnet to 2026 5-Bracket PIT / Tet 2027 Quotation Kit or unlock SePay "
                "instant delivery + 60s walkthrough + 149k VND intro test."
            ),
            started_at=now,
            updated_at=now,
        ),
        MarketHypothesis(
            hypothesis_id="H2",
            track="vn_service_24h",
            title="24h Custom Branded Setup Micro-Service (590k / 890k VND)",
            statement=(
                "Vietnamese solo sellers and freelancers who want ready-made branded S1a/S2a-HKD sheets, "
                "VietQR invoices, or Drive/Gmail PDF automation will pay a 50% deposit (295k/445k VND) "
                "for 24h custom setup."
            ),
            target_offers=["setup-may-do-24h", "setup-automation-24h"],
            channels=["vlance_vn", "zalo_direct", "facebook_groups_vn"],
            status="active",
            test_window_hours=48,
            success_criteria="48h: >=3 qualified inquiries and >=1 verified 50% deposit (>=295,000 VND)",
            pivot_trigger="0 inquiries after >=5 targeted outreach attempts OR 48h elapsed",
            pivot_action=(
                "Pivot micro-service offer to 399k VND 24h Excel/Google Sheets Fix or 690k VND "
                "VietQR + SePay Landing Page Setup."
            ),
            started_at=now,
            updated_at=now,
        ),
        MarketHypothesis(
            hypothesis_id="H3",
            track="global_usd",
            title="Global USD Local-First Utility via Payhip / Ko-fi (PayPal)",
            statement=(
                "Global indie freelancers who dislike SaaS invoice subscriptions will purchase offline "
                "single-file EN/VI utilities via Payhip or Ko-fi (PayPal, $0 payout floor)."
            ),
            target_offers=[
                "billcraft-pro",
                "freelance-scope-shield-kit",
                "smallshop-profit-margin-calc",
                "combo-tong-ket-2026",
            ],
            channels=["show_hn", "indiehackers", "reddit_freelance", "payhip_kofi"],
            status="active",
            test_window_hours=36,
            success_criteria="36h: >=200 visits, >=1 paid USD order (>=$15.00 verified)",
            pivot_trigger="36h elapsed with <50 visits OR 0 paid orders OR <$15.00 verified USD",
            pivot_action=(
                "Stop global USD track for the 2026-12-05 sprint and reallocate 100% capacity "
                "to the highest-converting Vietnam track."
            ),
            started_at=now,
            updated_at=now,
        ),
        MarketHypothesis(
            hypothesis_id="H4",
            track="oss_bounty",
            title="Strict <12h Unclaimed PayPal BountyHub Issues",
            statement=(
                "Strictly filtered <12h, 0-PR, <3-comment Python/JS/TS PayPal BountyHub issues "
                "yield fast opportunistic cash without wasting time on crowded or non-PayPal bounties."
            ),
            target_offers=["oss-bounty-paypal"],
            channels=["github_bountyhub"],
            status="active",
            test_window_hours=24,
            success_criteria="24h: >=1 matching <12h 0-PR Python/JS/TS PayPal BountyHub issue with responsive maintainer",
            pivot_trigger="24h elapsed with 0 matching issues OR unresponsive maintainer",
            pivot_action="Hard stop OSS bounty track for the 2026-12-05 sprint; log candidates for post-sprint.",
            started_at=now,
            updated_at=now,
        ),
    ]


class StudioStorage:
    """Thread-safe lightweight SQLite store for Multi-Agent Income Studio."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    started_at TEXT NOT NULL,
                    finished_at TEXT,
                    status TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    product_slug TEXT,
                    summary_json TEXT,
                    error_message TEXT DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS agent_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id INTEGER NOT NULL,
                    agent_name TEXT NOT NULL,
                    step TEXT NOT NULL,
                    status TEXT NOT NULL,
                    detail TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (run_id) REFERENCES runs(id)
                );

                CREATE TABLE IF NOT EXISTS approval_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id INTEGER NOT NULL,
                    item_type TEXT NOT NULL,
                    channel TEXT NOT NULL,
                    title TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending',
                    reviewer_note TEXT DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY (run_id) REFERENCES runs(id)
                );

                CREATE TABLE IF NOT EXISTS revenue_ledger (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source TEXT NOT NULL,
                    external_tx_id TEXT UNIQUE,
                    product_slug TEXT NOT NULL,
                    amount_usd REAL NOT NULL,
                    amount_vnd INTEGER DEFAULT 0,
                    currency TEXT NOT NULL DEFAULT 'USD',
                    verified INTEGER NOT NULL DEFAULT 0,
                    buyer_note TEXT DEFAULT '',
                    recorded_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS market_hypotheses (
                    hypothesis_id TEXT PRIMARY KEY,
                    track TEXT NOT NULL,
                    title TEXT NOT NULL,
                    statement TEXT NOT NULL,
                    target_offers_json TEXT NOT NULL DEFAULT '[]',
                    channels_json TEXT NOT NULL DEFAULT '[]',
                    status TEXT NOT NULL DEFAULT 'active',
                    test_window_hours INTEGER NOT NULL DEFAULT 48,
                    success_criteria TEXT NOT NULL DEFAULT '',
                    pivot_trigger TEXT NOT NULL DEFAULT '',
                    pivot_action TEXT NOT NULL DEFAULT '',
                    started_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS experiment_kpis (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    hypothesis_id TEXT NOT NULL,
                    visits INTEGER NOT NULL DEFAULT 0,
                    tool_uses INTEGER NOT NULL DEFAULT 0,
                    checkout_intents INTEGER NOT NULL DEFAULT 0,
                    inquiries INTEGER NOT NULL DEFAULT 0,
                    outreach_sent INTEGER NOT NULL DEFAULT 0,
                    paid_orders INTEGER NOT NULL DEFAULT 0,
                    verified_revenue_vnd INTEGER NOT NULL DEFAULT 0,
                    verified_revenue_usd REAL NOT NULL DEFAULT 0.0,
                    bounty_matches INTEGER NOT NULL DEFAULT 0,
                    maintainer_responsive INTEGER NOT NULL DEFAULT 0,
                    elapsed_hours REAL NOT NULL DEFAULT 0.0,
                    source TEXT NOT NULL DEFAULT 'manual',
                    notes TEXT NOT NULL DEFAULT '',
                    recorded_at TEXT NOT NULL,
                    FOREIGN KEY (hypothesis_id) REFERENCES market_hypotheses(hypothesis_id)
                );

                CREATE TABLE IF NOT EXISTS pivot_decisions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    hypothesis_id TEXT NOT NULL,
                    verdict TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    recommended_action TEXT NOT NULL,
                    metrics_snapshot_json TEXT NOT NULL DEFAULT '{}',
                    decided_at TEXT NOT NULL,
                    FOREIGN KEY (hypothesis_id) REFERENCES market_hypotheses(hypothesis_id)
                );
                """
            )

    def create_run(self, provider: str) -> int:
        with self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO runs (started_at, status, provider) VALUES (?, 'running', ?)",
                (utc_now_iso(), sanitize_text(provider)),
            )
            return int(cur.lastrowid)

    def finish_run(
        self,
        run_id: int,
        status: str,
        product_slug: str = "",
        summary: dict[str, Any] | None = None,
        error_message: str = "",
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE runs
                SET finished_at = ?, status = ?, product_slug = ?, summary_json = ?, error_message = ?
                WHERE id = ?
                """,
                (
                    utc_now_iso(),
                    sanitize_text(status),
                    sanitize_text(product_slug or ""),
                    _safe_json_dumps(summary or {}),
                    sanitize_text(error_message or ""),
                    run_id,
                ),
            )

    def log_agent_event(
        self, run_id: int, agent_name: str, step: str, status: str, detail: str
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO agent_events (run_id, agent_name, step, status, detail, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    sanitize_text(agent_name),
                    sanitize_text(step),
                    sanitize_text(status),
                    sanitize_text(detail or ""),
                    utc_now_iso(),
                ),
            )

    def count_runs_today(self) -> int:
        today_prefix = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        with self._connect() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM runs WHERE started_at LIKE ?",
                (f"{today_prefix}%",),
            ).fetchone()
            return int(row["cnt"]) if row else 0

    def enqueue_approval(
        self,
        run_id: int,
        item_type: str,
        channel: str,
        title: str,
        payload: dict[str, Any],
    ) -> int:
        now = utc_now_iso()
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO approval_items
                    (run_id, item_type, channel, title, payload_json, status, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, 'pending', ?, ?)
                """,
                (
                    run_id,
                    sanitize_text(item_type),
                    sanitize_text(channel),
                    sanitize_text(title),
                    _safe_json_dumps(payload),
                    now,
                    now,
                ),
            )
            return int(cur.lastrowid)

    def update_approval_status(
        self, item_id: int, status: str, reviewer_note: str = ""
    ) -> bool:
        if isinstance(item_id, bool) or not isinstance(item_id, int) or item_id < 1 or item_id > SQLITE_MAX_INT:
            raise ValueError("invalid_approval_id")
        clean_status = sanitize_text(status)
        if clean_status not in {"pending", "approved", "rejected", "published"}:
            raise ValueError(f"Unsupported approval status: {clean_status}")
        with self._connect() as conn:
            cur = conn.execute(
                """
                UPDATE approval_items
                SET status = ?, reviewer_note = ?, updated_at = ?
                WHERE id = ?
                """,
                (clean_status, sanitize_text(reviewer_note or ""), utc_now_iso(), item_id),
            )
            return cur.rowcount > 0

    def list_approvals(self, status: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
        with self._connect() as conn:
            if status:
                rows = conn.execute(
                    "SELECT * FROM approval_items WHERE status = ? ORDER BY id DESC LIMIT ?",
                    (sanitize_text(status), limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM approval_items ORDER BY id DESC LIMIT ?",
                    (limit,),
                ).fetchall()
        items: list[dict[str, Any]] = []
        for r in rows:
            d = dict(r)
            d["payload"] = json.loads(d.pop("payload_json"))
            items.append(d)
        return items

    def list_runs(self, limit: int = 20) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM runs ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        results: list[dict[str, Any]] = []
        for r in rows:
            d = dict(r)
            raw = d.pop("summary_json") or "{}"
            d["summary"] = json.loads(raw)
            results.append(d)
        return results

    def list_events_for_run(self, run_id: int) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM agent_events WHERE run_id = ? ORDER BY id ASC", (run_id,)
            ).fetchall()
        return [dict(r) for r in rows]

    def has_revenue_tx(self, external_tx_id: str) -> bool:
        """Read-only check whether an external transaction ID has already been recorded."""
        tx_id = sanitize_text(external_tx_id or "").strip()
        if not tx_id:
            return False
        with self._connect() as conn:
            row = conn.execute(
                "SELECT 1 FROM revenue_ledger WHERE external_tx_id = ? LIMIT 1",
                (tx_id,),
            ).fetchone()
            return row is not None

    def record_revenue(
        self,
        source: str,
        product_slug: str,
        amount_usd: float,
        amount_vnd: int = 0,
        currency: str = "USD",
        external_tx_id: str | None = None,
        verified: bool = False,
        buyer_note: str = "",
    ) -> int | None:
        """Record a real sale (from verified webhook or explicit human entry).

        Deduplicates by external_tx_id so webhook retries never double-count.
        """
        amount_usd_val = _validate_non_negative_float(amount_usd, "amount_usd")
        amount_vnd_val = _validate_non_negative_int(amount_vnd, "amount_vnd")
        with self._connect() as conn:
            try:
                cur = conn.execute(
                    """
                    INSERT INTO revenue_ledger
                        (source, external_tx_id, product_slug, amount_usd, amount_vnd,
                         currency, verified, buyer_note, recorded_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        sanitize_text(source),
                        sanitize_text(external_tx_id) if external_tx_id is not None else None,
                        sanitize_text(product_slug),
                        round(amount_usd_val, 2),
                        amount_vnd_val,
                        sanitize_text(currency),
                        1 if verified else 0,
                        sanitize_text(buyer_note or ""),
                        utc_now_iso(),
                    ),
                )
                return int(cur.lastrowid)
            except sqlite3.IntegrityError:
                return None

    def get_revenue_summary(
        self,
        goal_usd: float = DEFAULT_REVENUE_GOAL_USD,
        goal_deadline: str = DEFAULT_GOAL_DEADLINE,
        as_of_date: date | None = None,
    ) -> dict[str, Any]:
        """Compute revenue progress strictly gated on VERIFIED revenue only."""
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT
                    COALESCE(SUM(amount_usd), 0.0) AS total_usd,
                    COALESCE(SUM(CASE WHEN verified = 1 THEN amount_usd ELSE 0.0 END), 0.0) AS verified_usd,
                    COALESCE(SUM(CASE WHEN verified = 0 THEN amount_usd ELSE 0.0 END), 0.0) AS unverified_usd,
                    COALESCE(SUM(amount_vnd), 0) AS total_vnd,
                    COALESCE(SUM(CASE WHEN verified = 1 THEN amount_vnd ELSE 0 END), 0) AS verified_vnd,
                    COUNT(*) AS tx_count,
                    COALESCE(SUM(CASE WHEN verified = 1 THEN 1 ELSE 0 END), 0) AS verified_tx_count
                FROM revenue_ledger
                """
            ).fetchone()
            recent = conn.execute(
                "SELECT * FROM revenue_ledger ORDER BY id DESC LIMIT 20"
            ).fetchall()

        total_usd = round(float(row["total_usd"]), 2) if row else 0.0
        verified_usd = round(float(row["verified_usd"]), 2) if row else 0.0
        unverified_usd = round(float(row["unverified_usd"]), 2) if row else 0.0
        total_vnd = int(row["total_vnd"]) if row else 0
        verified_vnd = int(row["verified_vnd"]) if row else 0
        tx_count = int(row["tx_count"]) if row else 0
        verified_tx_count = int(row["verified_tx_count"]) if row else 0
        if isinstance(goal_usd, bool) or not isinstance(goal_usd, (int, float)):
            safe_goal = DEFAULT_REVENUE_GOAL_USD
        else:
            try:
                parsed_goal = float(goal_usd)
            except OverflowError:
                parsed_goal = DEFAULT_REVENUE_GOAL_USD
            safe_goal = (
                parsed_goal
                if (math.isfinite(parsed_goal) and parsed_goal >= 0)
                else DEFAULT_REVENUE_GOAL_USD
            )

        remaining_usd = round(max(0.0, safe_goal - verified_usd), 2)

        goal_finite_pos = safe_goal > 0
        goal_reached = (verified_usd >= safe_goal) if goal_finite_pos else False
        if goal_finite_pos:
            raw_pct = (verified_usd / safe_goal) * 100.0
            pct = min(100.0, round(raw_pct, 1)) if math.isfinite(raw_pct) else 100.0
        else:
            pct = 0.0
        if not goal_reached and pct >= 100.0:
            pct = 99.9
        deadline_info = compute_deadline_status(goal_deadline, today=as_of_date)

        return {
            "goal_usd": safe_goal,
            "total_usd": total_usd,
            "verified_usd": verified_usd,
            "unverified_usd": unverified_usd,
            "remaining_usd": remaining_usd,
            "total_vnd": total_vnd,
            "verified_vnd": verified_vnd,
            "tx_count": tx_count,
            "verified_tx_count": verified_tx_count,
            "progress_pct": pct,
            "goal_reached": goal_reached,
            "goal_deadline": deadline_info["goal_deadline"],
            "days_remaining": deadline_info["days_remaining"],
            "deadline_passed": deadline_info["deadline_passed"],
            "recent_transactions": [dict(r) for r in recent],
        }

    def get_verified_revenue_for_offers(
        self,
        slugs: list[str],
        track: str | None = None,
    ) -> dict[str, Any]:
        """Aggregate verified orders & revenue from revenue_ledger matching offer slugs.

        When `track` is supplied, isolates payment rails so Vietnam VND orders do not
        contaminate the Global USD track (`H3`) and Payhip/Ko-fi global orders do not
        contaminate Vietnam tracks (`H1`/`H2`).
        """
        clean_slugs = [sanitize_text(s).strip() for s in slugs if s and s.strip()]
        if not clean_slugs:
            return {
                "paid_orders": 0,
                "verified_revenue_vnd": 0,
                "verified_revenue_usd": 0.0,
            }
        placeholders = ",".join("?" for _ in clean_slugs)
        track_norm = sanitize_text(track or "").strip().lower()
        track_clause = ""
        if track_norm in {"vn_bundle", "vn_service_24h"}:
            track_clause = (
                " AND UPPER(currency) = 'VND'"
                " AND LOWER(source) NOT IN ('kofi_webhook', 'payhip_webhook')"
            )
        elif track_norm == "global_usd":
            track_clause = (
                " AND ("
                "LOWER(source) IN ('kofi_webhook', 'payhip_webhook')"
                " OR ("
                "UPPER(currency) != 'VND'"
                " AND LOWER(source) NOT IN ("
                "'vietqr_cli', 'mb_bank_gmail', 'gmail_mb_bank_alert', 'sepay_webhook', 'sepay', 'vietqr_manual'"
                ")"
                ")"
                ")"
            )

        with self._connect() as conn:
            row = conn.execute(
                f"""
                SELECT
                    COUNT(*) AS paid_orders,
                    COALESCE(SUM(amount_vnd), 0) AS verified_revenue_vnd,
                    COALESCE(SUM(amount_usd), 0.0) AS verified_revenue_usd
                FROM revenue_ledger
                WHERE verified = 1 AND product_slug IN ({placeholders}){track_clause}
                """,
                tuple(clean_slugs),
            ).fetchone()
        return {
            "paid_orders": int(row["paid_orders"]) if row else 0,
            "verified_revenue_vnd": int(row["verified_revenue_vnd"]) if row else 0,
            "verified_revenue_usd": round(float(row["verified_revenue_usd"]), 2) if row else 0.0,
        }

    # --- Market Hypotheses, Experiment KPIs & Pivot Decisions (F2) ---

    def upsert_hypothesis(self, hyp: MarketHypothesis) -> None:
        clean_status = sanitize_text(hyp.status)
        if clean_status not in VALID_HYPOTHESIS_STATUSES:
            raise ValueError(f"Unsupported hypothesis status: {clean_status}")
        now = utc_now_iso()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO market_hypotheses (
                    hypothesis_id, track, title, statement,
                    target_offers_json, channels_json, status, test_window_hours,
                    success_criteria, pivot_trigger, pivot_action,
                    started_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(hypothesis_id) DO UPDATE SET
                    track = excluded.track,
                    title = excluded.title,
                    statement = excluded.statement,
                    target_offers_json = excluded.target_offers_json,
                    channels_json = excluded.channels_json,
                    status = excluded.status,
                    test_window_hours = excluded.test_window_hours,
                    success_criteria = excluded.success_criteria,
                    pivot_trigger = excluded.pivot_trigger,
                    pivot_action = excluded.pivot_action,
                    updated_at = excluded.updated_at
                """,
                (
                    sanitize_text(hyp.hypothesis_id),
                    sanitize_text(hyp.track),
                    sanitize_text(hyp.title),
                    sanitize_text(hyp.statement),
                    _safe_json_dumps(hyp.target_offers),
                    _safe_json_dumps(hyp.channels),
                    clean_status,
                    int(hyp.test_window_hours),
                    sanitize_text(hyp.success_criteria),
                    sanitize_text(hyp.pivot_trigger),
                    sanitize_text(hyp.pivot_action),
                    sanitize_text(hyp.started_at or now),
                    sanitize_text(hyp.updated_at or now),
                ),
            )

    def seed_default_hypotheses(self, hypotheses: list[MarketHypothesis]) -> int:
        """Idempotently seed hypotheses using INSERT OR IGNORE."""
        inserted = 0
        with self._connect() as conn:
            for hyp in hypotheses:
                clean_status = sanitize_text(hyp.status)
                if clean_status not in VALID_HYPOTHESIS_STATUSES:
                    raise ValueError(f"Unsupported hypothesis status: {clean_status}")
                now = utc_now_iso()
                cur = conn.execute(
                    """
                    INSERT OR IGNORE INTO market_hypotheses (
                        hypothesis_id, track, title, statement,
                        target_offers_json, channels_json, status, test_window_hours,
                        success_criteria, pivot_trigger, pivot_action,
                        started_at, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        sanitize_text(hyp.hypothesis_id),
                        sanitize_text(hyp.track),
                        sanitize_text(hyp.title),
                        sanitize_text(hyp.statement),
                        _safe_json_dumps(hyp.target_offers),
                        _safe_json_dumps(hyp.channels),
                        clean_status,
                        int(hyp.test_window_hours),
                        sanitize_text(hyp.success_criteria),
                        sanitize_text(hyp.pivot_trigger),
                        sanitize_text(hyp.pivot_action),
                        sanitize_text(hyp.started_at or now),
                        sanitize_text(hyp.updated_at or now),
                    ),
                )
                if cur.rowcount > 0:
                    inserted += 1
        return inserted

    def ensure_default_hypotheses(self) -> int:
        """Ensure canonical H1-H4 hypotheses exist in SQLite."""
        return self.seed_default_hypotheses(build_default_hypotheses())

    def get_hypothesis(self, hypothesis_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM market_hypotheses WHERE hypothesis_id = ?",
                (sanitize_text(hypothesis_id),),
            ).fetchone()
        if not row:
            return None
        return self._hydrate_hypothesis_row(dict(row))

    def update_hypothesis_status(self, hypothesis_id: str, status: str) -> bool:
        clean_status = sanitize_text(status)
        if clean_status not in VALID_HYPOTHESIS_STATUSES:
            raise ValueError(f"Unsupported hypothesis status: {clean_status}")
        with self._connect() as conn:
            cur = conn.execute(
                "UPDATE market_hypotheses SET status = ?, updated_at = ? WHERE hypothesis_id = ?",
                (clean_status, utc_now_iso(), sanitize_text(hypothesis_id)),
            )
            return cur.rowcount > 0

    def _hydrate_hypothesis_row(self, row: dict[str, Any]) -> dict[str, Any]:
        row["target_offers"] = json.loads(row.pop("target_offers_json") or "[]")
        row["channels"] = json.loads(row.pop("channels_json") or "[]")
        row["latest_kpi"] = self.get_latest_kpi(row["hypothesis_id"])
        decisions = self.list_pivot_decisions(hypothesis_id=row["hypothesis_id"], limit=1)
        row["latest_decision"] = decisions[0] if decisions else None
        return row

    def list_hypotheses(
        self, status: str | None = None, limit: int = 50
    ) -> list[dict[str, Any]]:
        with self._connect() as conn:
            if status:
                rows = conn.execute(
                    "SELECT * FROM market_hypotheses WHERE status = ? ORDER BY hypothesis_id ASC LIMIT ?",
                    (sanitize_text(status), limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM market_hypotheses ORDER BY hypothesis_id ASC LIMIT ?",
                    (limit,),
                ).fetchall()
        return [self._hydrate_hypothesis_row(dict(r)) for r in rows]

    def record_experiment_kpi(self, kpi: ExperimentKpi) -> int:
        clean_hyp_id = sanitize_text(kpi.hypothesis_id or "").strip()
        if not clean_hyp_id:
            raise ValueError("hypothesis_id is required")
        visits = _validate_non_negative_int(kpi.visits, "visits")
        tool_uses = _validate_non_negative_int(kpi.tool_uses, "tool_uses")
        checkout_intents = _validate_non_negative_int(kpi.checkout_intents, "checkout_intents")
        inquiries = _validate_non_negative_int(kpi.inquiries, "inquiries")
        outreach_sent = _validate_non_negative_int(kpi.outreach_sent, "outreach_sent")
        paid_orders = _validate_non_negative_int(kpi.paid_orders, "paid_orders")
        verified_revenue_vnd = _validate_non_negative_int(
            kpi.verified_revenue_vnd, "verified_revenue_vnd"
        )
        verified_revenue_usd = round(
            _validate_non_negative_float(kpi.verified_revenue_usd, "verified_revenue_usd"), 2
        )
        bounty_matches = _validate_non_negative_int(kpi.bounty_matches, "bounty_matches")
        elapsed_hours = _validate_non_negative_float(kpi.elapsed_hours, "elapsed_hours")
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO experiment_kpis (
                    hypothesis_id, visits, tool_uses, checkout_intents,
                    inquiries, outreach_sent, paid_orders,
                    verified_revenue_vnd, verified_revenue_usd,
                    bounty_matches, maintainer_responsive, elapsed_hours,
                    source, notes, recorded_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    clean_hyp_id,
                    visits,
                    tool_uses,
                    checkout_intents,
                    inquiries,
                    outreach_sent,
                    paid_orders,
                    verified_revenue_vnd,
                    verified_revenue_usd,
                    bounty_matches,
                    1 if kpi.maintainer_responsive else 0,
                    elapsed_hours,
                    sanitize_text(kpi.source or "manual"),
                    sanitize_text(kpi.notes or ""),
                    sanitize_text(kpi.recorded_at or utc_now_iso()),
                ),
            )
            return int(cur.lastrowid)

    def get_latest_kpi(self, hypothesis_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM experiment_kpis WHERE hypothesis_id = ? ORDER BY id DESC LIMIT 1",
                (sanitize_text(hypothesis_id),),
            ).fetchone()
        if not row:
            return None
        d = dict(row)
        d["maintainer_responsive"] = bool(d["maintainer_responsive"])
        return d

    def list_experiment_kpis(
        self, hypothesis_id: str | None = None, limit: int = 50
    ) -> list[dict[str, Any]]:
        with self._connect() as conn:
            if hypothesis_id:
                rows = conn.execute(
                    "SELECT * FROM experiment_kpis WHERE hypothesis_id = ? ORDER BY id DESC LIMIT ?",
                    (sanitize_text(hypothesis_id), limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM experiment_kpis ORDER BY id DESC LIMIT ?",
                    (limit,),
                ).fetchall()
        results: list[dict[str, Any]] = []
        for r in rows:
            d = dict(r)
            d["maintainer_responsive"] = bool(d["maintainer_responsive"])
            results.append(d)
        return results

    def record_pivot_decision(self, decision: PivotDecision) -> int:
        verdict = sanitize_text(decision.verdict or "").strip().upper()
        if verdict not in VALID_PIVOT_VERDICTS:
            raise ValueError(f"Unsupported pivot verdict: {sanitize_text(decision.verdict or '')}")
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO pivot_decisions (
                    hypothesis_id, verdict, reason, recommended_action,
                    metrics_snapshot_json, decided_at
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    sanitize_text(decision.hypothesis_id),
                    verdict,
                    sanitize_text(decision.reason),
                    sanitize_text(decision.recommended_action),
                    _safe_json_dumps(decision.metrics_snapshot or {}),
                    sanitize_text(decision.decided_at or utc_now_iso()),
                ),
            )
            return int(cur.lastrowid)

    def list_pivot_decisions(
        self, hypothesis_id: str | None = None, limit: int = 20
    ) -> list[dict[str, Any]]:
        with self._connect() as conn:
            if hypothesis_id:
                rows = conn.execute(
                    "SELECT * FROM pivot_decisions WHERE hypothesis_id = ? ORDER BY id DESC LIMIT ?",
                    (sanitize_text(hypothesis_id), limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM pivot_decisions ORDER BY id DESC LIMIT ?",
                    (limit,),
                ).fetchall()
        results: list[dict[str, Any]] = []
        for r in rows:
            d = dict(r)
            raw = d.pop("metrics_snapshot_json") or "{}"
            d["metrics_snapshot"] = json.loads(raw)
            results.append(d)
        return results
