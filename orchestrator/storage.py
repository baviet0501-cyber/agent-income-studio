"""SQLite persistence layer for runs, agent logs, approval queue, and verified revenue."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .models import utc_now_iso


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
                """
            )

    def create_run(self, provider: str) -> int:
        with self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO runs (started_at, status, provider) VALUES (?, 'running', ?)",
                (utc_now_iso(), provider),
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
                    status,
                    product_slug,
                    json.dumps(summary or {}, ensure_ascii=False),
                    error_message,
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
                (run_id, agent_name, step, status, detail, utc_now_iso()),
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
                    item_type,
                    channel,
                    title,
                    json.dumps(payload, ensure_ascii=False),
                    now,
                    now,
                ),
            )
            return int(cur.lastrowid)

    def update_approval_status(
        self, item_id: int, status: str, reviewer_note: str = ""
    ) -> bool:
        if status not in {"pending", "approved", "rejected", "published"}:
            raise ValueError(f"Unsupported approval status: {status}")
        with self._connect() as conn:
            cur = conn.execute(
                """
                UPDATE approval_items
                SET status = ?, reviewer_note = ?, updated_at = ?
                WHERE id = ?
                """,
                (status, reviewer_note, utc_now_iso(), item_id),
            )
            return cur.rowcount > 0

    def list_approvals(self, status: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
        with self._connect() as conn:
            if status:
                rows = conn.execute(
                    "SELECT * FROM approval_items WHERE status = ? ORDER BY id DESC LIMIT ?",
                    (status, limit),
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
        if amount_usd < 0:
            raise ValueError("amount_usd cannot be negative")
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
                        source,
                        external_tx_id,
                        product_slug,
                        round(float(amount_usd), 2),
                        int(amount_vnd),
                        currency,
                        1 if verified else 0,
                        buyer_note,
                        utc_now_iso(),
                    ),
                )
                return int(cur.lastrowid)
            except sqlite3.IntegrityError:
                return None

    def get_revenue_summary(self, goal_usd: float = 10.0) -> dict[str, Any]:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT
                    COALESCE(SUM(amount_usd), 0.0) AS total_usd,
                    COALESCE(SUM(CASE WHEN verified = 1 THEN amount_usd ELSE 0.0 END), 0.0) AS verified_usd,
                    COALESCE(SUM(amount_vnd), 0) AS total_vnd,
                    COUNT(*) AS tx_count
                FROM revenue_ledger
                """
            ).fetchone()
            recent = conn.execute(
                "SELECT * FROM revenue_ledger ORDER BY id DESC LIMIT 20"
            ).fetchall()
        total_usd = round(float(row["total_usd"]), 2) if row else 0.0
        verified_usd = round(float(row["verified_usd"]), 2) if row else 0.0
        pct = min(100.0, round((total_usd / goal_usd) * 100.0, 1)) if goal_usd > 0 else 0.0
        return {
            "goal_usd": goal_usd,
            "total_usd": total_usd,
            "verified_usd": verified_usd,
            "total_vnd": int(row["total_vnd"]) if row else 0,
            "tx_count": int(row["tx_count"]) if row else 0,
            "progress_pct": pct,
            "goal_reached": total_usd >= goal_usd,
            "recent_transactions": [dict(r) for r in recent],
        }
