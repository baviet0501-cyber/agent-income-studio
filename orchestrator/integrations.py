"""Optional official plugin integrations (Google Drive backup & Gmail read-only/drafts).

Safety guarantees:
- Never sends unsolicited emails (uses `gmail mutate create-draft` only).
- Never widens Drive sharing permissions automatically (uploads remain private).
- Parses incoming MB Bank credit alerts strictly read-only and deduplicates by message ID.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .storage import StudioStorage


MB_CREDIT_PATTERN = re.compile(
    r"(?:GD:|So tien:|Số tiền:|\+)\s*\+?([\d.,]+)\s*(?:VND|VNĐ|đ)",
    re.IGNORECASE,
)


@dataclass
class BankCreditAlert:
    message_id: str
    amount_vnd: int
    amount_usd: float
    product_slug: str
    snippet: str


def parse_mb_bank_credit_text(
    message_id: str, text: str, vnd_per_usd: float = 25400.0
) -> BankCreditAlert | None:
    """Extract an incoming MB Bank VND credit matching our product memo tags."""
    if not text:
        return None
    upper = text.upper()
    slug = ""
    if "BILLCRAFT" in upper:
        slug = "billcraft-pro"
    elif "SCOPESHIE" in upper or "SCOPE" in upper:
        slug = "freelance-scope-shield-kit"
    elif "SHOPMARGIN" in upper or "SMALLSHOP" in upper:
        slug = "smallshop-profit-margin-calc"
    else:
        return None

    match = MB_CREDIT_PATTERN.search(text)
    if not match:
        return None

    digits = re.sub(r"[^\d]", "", match.group(1))
    if not digits:
        return None
    amount_vnd = int(digits)
    if amount_vnd <= 0:
        return None

    return BankCreditAlert(
        message_id=message_id,
        amount_vnd=amount_vnd,
        amount_usd=round(amount_vnd / vnd_per_usd, 2),
        product_slug=slug,
        snippet=text.strip()[:160],
    )


class GoogleDriveSync:
    """Uploads packaged digital product artifacts privately via the official `gdrive` CLI."""

    def __init__(self, gdrive_bin: str | None = None) -> None:
        self.gdrive_bin = gdrive_bin or shutil.which("gdrive") or ""

    @property
    def available(self) -> bool:
        return bool(self.gdrive_bin)

    def upload_file(self, local_path: Path, parent_folder_id: str) -> tuple[bool, str]:
        if not self.available:
            return False, "gdrive CLI not available"
        if not local_path.exists():
            return False, f"File not found: {local_path}"
        cmd = [
            self.gdrive_bin,
            "mutate",
            "upload",
            str(local_path),
            "--parent",
            parent_folder_id,
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120, check=False)
        output = (proc.stdout or proc.stderr or "").strip()
        return proc.returncode == 0, output


class GmailOperations:
    """Safe Gmail integration: read-only MB Bank alert scan + owner-only draft creation."""

    def __init__(self, gmail_bin: str | None = None) -> None:
        self.gmail_bin = gmail_bin or shutil.which("gmail") or ""

    @property
    def available(self) -> bool:
        return bool(self.gmail_bin)

    def create_draft(self, to_email: str, subject: str, markdown_body: str) -> tuple[bool, str]:
        """Create a Markdown draft without sending (safe in unattended mode)."""
        if not self.available:
            return False, "gmail CLI not available"
        cmd = [
            self.gmail_bin,
            "mutate",
            "create-draft",
            "--to",
            to_email,
            "--subject",
            subject,
            "--md",
            "--body",
            markdown_body,
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60, check=False)
        output = (proc.stdout or proc.stderr or "").strip()
        return proc.returncode == 0, output

    def sync_mb_bank_receipts(self, storage: StudioStorage, max_messages: int = 10) -> list[dict[str, Any]]:
        """Read-only search of Gmail for MB Bank incoming transfer notices for our products."""
        if not self.available:
            return []
        cmd = [
            self.gmail_bin,
            "readonly",
            "search",
            '(MBBank OR "MB Bank") (BILLCRAFT OR SCOPESHIE OR SMALLSHOP OR SHOPMARGIN)',
            "--max",
            str(max_messages),
            "--json",
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60, check=False)
        if proc.returncode != 0 or not proc.stdout.strip():
            return []

        recorded: list[dict[str, Any]] = []
        try:
            items = json.loads(proc.stdout)
        except json.JSONDecodeError:
            return []

        if isinstance(items, dict):
            items = items.get("messages") or items.get("items") or []

        for item in items:
            if not isinstance(item, dict):
                continue
            msg_id = str(item.get("id") or "")
            text = f"{item.get('subject', '')}\n{item.get('snippet', '')}"
            alert = parse_mb_bank_credit_text(msg_id, text)
            if not alert:
                continue
            row_id = storage.record_revenue(
                source="gmail_mb_bank_alert",
                product_slug=alert.product_slug,
                amount_usd=alert.amount_usd,
                amount_vnd=alert.amount_vnd,
                currency="VND",
                external_tx_id=f"gmail:{alert.message_id}",
                verified=True,
                buyer_note=alert.snippet,
            )
            if row_id is not None:
                recorded.append(
                    {
                        "id": row_id,
                        "product_slug": alert.product_slug,
                        "amount_vnd": alert.amount_vnd,
                        "amount_usd": alert.amount_usd,
                    }
                )
        return recorded
