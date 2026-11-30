"""Official plugin integrations (Google Drive backup & Gmail read-only/drafts order sync).

Safety guarantees:
- Never sends unsolicited emails (defaults to `gmail mutate create-draft`; `send` requires explicit opt-in
  AND a verified non-bank buyer email address).
- Never widens Drive sharing permissions automatically (uploads & in-place updates remain private).
- Parses incoming MB Bank credit alerts strictly incoming-only (rejecting debits & bare unsigned amounts)
  and deduplicates by external transaction ID.
"""

from __future__ import annotations

import base64
import html
import json
import math
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .agents import CANONICAL_OFFERS, normalize_match_text, resolve_product_slug_from_text
from .config import DEFAULT_VND_PER_USD
from .storage import StudioStorage

# Split bank transaction header from user transfer memo so buyer wording (e.g., "THANH TOAN AIS COMBO2026")
# never falsely triggers outgoing debit rejection on a genuine "+249,000 VND" incoming credit.
MEMO_SPLIT_RE = re.compile(
    r"\b(?:(?:n[ộo]i\s*dung|nd)(?:\s+(?:ck|gd|chuy[ểe]n\s*(?:kho[ảa]n|ti[ềe]n)|giao\s*d[ịi]ch|thanh\s*to[áa]n))?|"
    r"di[ễe]n\s*gi[ảa]i|ghi\s*ch[úu]|l[ờo]i\s*nh[ắa]n|memo|remark|description)\b\s*[:\-]",
    re.IGNORECASE,
)

# Outgoing/debit wording in bank transaction header
MB_STRICT_DEBIT_HEADER_RE = re.compile(
    r"(?:ghi\s*n[ợo]|tr[ừu]\s*ti[ềe]n|b[ịi]\s*tr[ừu]|"
    r"chuy[ểe]n\s*(?:kho[ảa]n\s*|ti[ềe]n\s*)?[đd]i|"
    r"r[úu]t\s*ti[ềe]n|\bdebit(?:ed)?\b|\boutgoing\b|\brefund(?:ed)?\b|\boutbound\b)",
    re.IGNORECASE,
)

# Horizontal whitespace only (spaces, tabs, NBSP, Unicode horizontal spaces).
# Strictly NEVER crosses \n, \r, \v, \f, control separators, NEL, or Unicode line/paragraph breaks.
_HSPACE = r"[^\S\r\n\v\f\x1c-\x1f\x85\u2028\u2029]"

# Static balance status qualifiers (Vietnamese & English post-modifiers)
_MB_BAL_STATUS = (
    rf"(?:hi[ệe]n{_HSPACE}*t[ạa]i"
    rf"|kh[ảa]{_HSPACE}*d[ụu]ng"
    rf"|sau(?:{_HSPACE}+khi)?{_HSPACE}+(?:gd|giao{_HSPACE}*d[ịi]ch)"
    rf"|cu[ốo]i(?:{_HSPACE}+(?:ng[àa]y|k[ỳy]))?"
    rf"|m[ớo]i"
    rf"|[đd][ầa]u(?:{_HSPACE}+(?:ng[àa]y|k[ỳy]))?"
    rf"|th[ựưu]c{_HSPACE}*t[ếe]"
    rf"|t[ạa]m{_HSPACE}*t[íi]nh"
    rf"|after{_HSPACE}+(?:tx|txn|transaction))"
)

# Account identifier clause (optional preposition + TK/STK/TKTT/tài khoản/account + optional number/mask)
_MB_BAL_ACCOUNT = (
    rf"(?:\({_HSPACE}*)?"
    rf"(?:(?:c[ủu]a|of|cho|for){_HSPACE}+)?"
    rf"(?:s[ốo]{_HSPACE}*tk|stk|tktt|tk(?:{_HSPACE}+tt)?|"
    rf"t[àa]i{_HSPACE}*kho[ảa]n(?:{_HSPACE}+thanh{_HSPACE}*to[áa]n)?|account|acct)"
    rf"(?:{_HSPACE}+(?:s[ốo]|no\.?|number))?"
    rf"(?:(?:{_HSPACE}+#?|{_HSPACE}*:{_HSPACE}*#?)[A-Za-z0-9*._-]{{2,23}}[A-Za-z0-9*_-]|[0-9*._-]{{2,23}}[0-9*_-])?"
    rf"(?:{_HSPACE}*\))?"
)

# ReDoS-safe amount tail: each optional punctuation token owns its own leading horizontal whitespace,
# so consecutive unbounded whitespace quantifiers can NEVER collide (O(N) linear time).
_MB_BAL_AMOUNT = (
    rf"(?:{_HSPACE}*[:=])?(?:{_HSPACE}*[+-])?{_HSPACE}*"
    rf"(?:\d{{1,3}}(?:[.,]\d{{3}})+|\d+){_HSPACE}*(?:VND|VNĐ|đ)(?![A-Za-z0-9])"
)

# Balance segments (SD: / So du: / So du hien tai TK <acct>: / Current balance of account <acct>:)
# must be stripped from header before matching credit amounts, while strictly preserving
# single-line transaction-delta phrases ("biến động số dư" / "thay đổi số dư") and NEVER crossing newlines.
MB_BALANCE_SEGMENT_RE = re.compile(
    rf"\b(?:"
    rf"(?P<delta>(?:bi[ếe]n{_HSPACE}+[đd][ộo]ng|thay{_HSPACE}+[đd][ổo]i){_HSPACE}+"
    rf"(?:sd|s[ốo]{_HSPACE}*d[ưu])(?:{_HSPACE}+{_MB_BAL_ACCOUNT})?)"
    rf"|"
    rf"(?:sd|s[ốo]{_HSPACE}*d[ưu]|(?:(?:current|available|ending|closing|opening|new|actual|account){_HSPACE}+)?balance)"
    rf"(?:{_HSPACE}+{_MB_BAL_STATUS}){{0,2}}"
    rf"(?:{_HSPACE}+{_MB_BAL_ACCOUNT})?"
    rf"(?:{_HSPACE}+{_MB_BAL_STATUS}){{0,2}}"
    rf"){_MB_BAL_AMOUNT}",
    re.IGNORECASE,
)


def _strip_mb_balance_segments(header_part: str) -> str:
    """Strip static balance segments from transaction header without breaking delta phrases or splicing tokens."""
    return MB_BALANCE_SEGMENT_RE.sub(
        lambda m: m.group(0) if m.group("delta") else " | ",
        header_part,
    )

# Negative signed amount in header/body
MB_DEBIT_AMOUNT_RE = re.compile(
    r"(?:(?:GD|PS|S[ốo]\s*ti[ềe]n|Bi[ếe]n\s*[đd][ộo]ng)\s*[:=]?\s*|(?<![A-Za-z0-9]))"
    r"-\s*(\d{1,3}(?:[.,]\d{3})+|\d+)\s*(?:VND|VNĐ|đ)(?![A-Za-z0-9])",
    re.IGNORECASE,
)

# Primary incoming credit: explicit '+' signed amount
MB_SIGNED_CREDIT_RE = re.compile(
    r"(?:(?:GD|PS|S[ốo]\s*ti[ềe]n|Bi[ếe]n\s*[đd][ộo]ng)\s*[:=]?\s*|(?<![A-Za-z0-9]))"
    r"\+\s*(\d{1,3}(?:[.,]\d{3})+|\d+)\s*(?:VND|VNĐ|đ)(?![A-Za-z0-9])",
    re.IGNORECASE,
)

# Secondary incoming credit: explicit incoming credit phrase + amount (only when no '-' debit exists)
MB_PHRASE_CREDIT_RE = re.compile(
    r"(?:ghi\s*c[óo]|c[ộo]ng\s*ti[ềe]n|nh[ậa]n\s*ti[ềe]n|ti[ềe]n\s*v[àa]o|credit(?:ed)?)"
    r"\s*(?:t[àa]i\s+kho[ảa]n|s[ốo]\s+ti[ềe]n)?\s*[:=]?\s*\+?\s*"
    r"(\d{1,3}(?:[.,]\d{3})+|\d+)\s*(?:VND|VNĐ|đ)(?![A-Za-z0-9])",
    re.IGNORECASE,
)

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
EXCLUDED_EMAIL_DOMAINS = frozenset(
    {
        "mbbank.com.vn",
        "mb.com.vn",
        "vietqr.io",
        "sepay.vn",
        "noreply.github.com",
        "github.com",
    }
)
EXCLUDED_EMAIL_LOCAL_PREFIXES = ("noreply", "no-reply", "donotreply", "do-not-reply", "alert", "notification")

MB_GMAIL_SEARCH_QUERY = (
    '(MBBank OR "MB Bank" OR mbbank.com.vn) '
    '("AIS BILLCRAFT" OR "AIS SCOPESHIELD" OR "AIS SHOPMARGIN" OR "AIS COMBO2026" '
    'OR "AIS SETUP590" OR "AIS SETUP890" OR BILLCRAFT OR SCOPESHIELD OR SCOPESHIE '
    'OR SHOPMARGIN OR SMALLSHOP OR COMBO2026 OR SETUP590 OR SETUP890)'
)


@dataclass
class BankCreditAlert:
    message_id: str
    amount_vnd: int
    amount_usd: float
    product_slug: str
    snippet: str
    buyer_email: str = ""


def _decode_base64url(data: str) -> str:
    raw = (data or "").strip()
    if not raw:
        return ""
    padded = raw + "=" * (-len(raw) % 4)
    try:
        return base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8", errors="replace")
    except Exception:
        return ""


def _strip_html(raw_html: str) -> str:
    no_script = re.sub(r"<(?:script|style)\b[^>]*>.*?</(?:script|style)>", " ", raw_html, flags=re.I | re.S)
    text = re.sub(r"<[^>]+>", " ", no_script)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def _extract_mime_bodies(payload: dict[str, Any]) -> tuple[list[str], list[str]]:
    """Recursively collect (text/plain chunks, text/html chunks) from Gmail API v1 payload."""
    plain_chunks: list[str] = []
    html_chunks: list[str] = []

    mime_type = str(payload.get("mimeType") or "").lower()
    body = payload.get("body")
    if isinstance(body, dict) and body.get("data"):
        decoded = _decode_base64url(str(body.get("data") or ""))
        if decoded:
            if mime_type == "text/html":
                html_chunks.append(_strip_html(decoded))
            else:
                plain_chunks.append(decoded)

    parts = payload.get("parts")
    if isinstance(parts, list):
        for part in parts:
            if isinstance(part, dict):
                sub_plain, sub_html = _extract_mime_bodies(part)
                plain_chunks.extend(sub_plain)
                html_chunks.extend(sub_html)

    return plain_chunks, html_chunks


def extract_gmail_message_text(msg: dict[str, Any]) -> dict[str, str]:
    """Normalize both live `gmail` CLI Gmail API v1 JSON and flat mock dicts into text fields."""
    msg_id = str(msg.get("id") or msg.get("ID") or "").strip()
    thread_id = str(msg.get("threadId") or msg.get("thread_id") or "").strip()
    snippet = str(msg.get("snippet") or msg.get("Snippet") or "").strip()
    subject = str(msg.get("subject") or msg.get("Subject") or "").strip()
    sender = str(msg.get("from") or msg.get("From") or msg.get("sender") or "").strip()
    body = str(msg.get("body") or msg.get("Body") or "").strip()

    payload = msg.get("payload")
    if isinstance(payload, dict):
        headers = payload.get("headers")
        if isinstance(headers, list):
            for hdr in headers:
                if not isinstance(hdr, dict):
                    continue
                name = str(hdr.get("name") or "").strip().lower()
                val = str(hdr.get("value") or "").strip()
                if name == "subject" and not subject:
                    subject = val
                elif name == "from" and not sender:
                    sender = val

        plain_chunks, html_chunks = _extract_mime_bodies(payload)
        decoded_body = "\n".join(plain_chunks).strip() or "\n".join(html_chunks).strip()
        if decoded_body:
            body = decoded_body

    parts = [p for p in (subject, body or snippet) if p]
    if snippet and snippet not in (body or ""):
        parts.append(snippet)
    full_text = "\n".join(parts).strip()

    return {
        "id": msg_id,
        "thread_id": thread_id,
        "subject": subject,
        "sender": sender,
        "snippet": snippet or full_text[:160],
        "body": body,
        "full_text": full_text,
    }


def extract_buyer_email(text: str, owner_email: str = "") -> str:
    """Extract a real buyer email from transfer text while strictly excluding bank/system senders."""
    owner_low = (owner_email or "").strip().lower()
    for match in EMAIL_RE.findall(text or ""):
        addr = match.strip().lower()
        if not addr or "@" not in addr:
            continue
        local, domain = addr.split("@", 1)
        if owner_low and addr == owner_low:
            continue
        if domain in EXCLUDED_EMAIL_DOMAINS or any(domain.endswith("." + d) for d in EXCLUDED_EMAIL_DOMAINS):
            continue
        if any(local.startswith(prefix) for prefix in EXCLUDED_EMAIL_LOCAL_PREFIXES):
            continue
        return addr
    return ""


def parse_mb_bank_credit_text(
    message_id: str,
    text: str,
    vnd_per_usd: float = DEFAULT_VND_PER_USD,
    owner_email: str = "",
) -> BankCreditAlert | None:
    """Extract a strict incoming-only MB Bank VND credit matching canonical or legacy product memos."""
    if not text or not isinstance(text, str):
        return None
    normalized_text = normalize_match_text(text)
    if not normalized_text:
        return None

    split_parts = MEMO_SPLIT_RE.split(normalized_text, maxsplit=1)
    header_part = split_parts[0]
    memo_part = split_parts[1] if len(split_parts) > 1 else ""

    # Match product slug against memo_part first (if non-empty), then full text
    slug = (
        resolve_product_slug_from_text(memo_part) if memo_part.strip() else None
    ) or resolve_product_slug_from_text(normalized_text)
    if not slug:
        return None

    # Step 1: Reject explicit debit keywords in transaction header OR negative signed debit amounts anywhere
    if MB_STRICT_DEBIT_HEADER_RE.search(header_part):
        return None
    if MB_DEBIT_AMOUNT_RE.search(header_part) or MB_DEBIT_AMOUNT_RE.search(normalized_text):
        return None

    # Strip static balance segments (SD: / So du hien tai TK ...:) from header before extracting credit amount
    header_tx = _strip_mb_balance_segments(header_part)

    # Step 2: Primary match — explicit '+' signed incoming credit STRICTLY in transaction header
    match = MB_SIGNED_CREDIT_RE.search(header_tx)

    # Step 3: Secondary match — explicit incoming credit phrase STRICTLY in transaction header
    if not match:
        match = MB_PHRASE_CREDIT_RE.search(header_tx)

    # Step 4: Reject bare unsigned / ambiguous amounts (NEVER parse amounts out of buyer memo_part)
    if not match:
        return None

    digits = re.sub(r"[^\d]", "", match.group(1)).lstrip("0")
    if not digits or len(digits) > 14:
        return None
    amount_vnd = int(digits)
    if amount_vnd <= 0 or amount_vnd > 10**14:
        return None

    rate = (
        vnd_per_usd
        if (
            not isinstance(vnd_per_usd, bool)
            and isinstance(vnd_per_usd, (int, float))
            and math.isfinite(vnd_per_usd)
            and vnd_per_usd >= 1.0
        )
        else DEFAULT_VND_PER_USD
    )
    amount_usd = round(amount_vnd / rate, 2)
    if not math.isfinite(amount_usd) or amount_usd <= 0:
        return None
    buyer_email = extract_buyer_email(memo_part or normalized_text, owner_email=owner_email)

    return BankCreditAlert(
        message_id=message_id,
        amount_vnd=amount_vnd,
        amount_usd=amount_usd,
        product_slug=slug,
        snippet=normalized_text.strip()[:160],
        buyer_email=buyer_email,
    )


class GoogleDriveSync:
    """Syncs packaged digital product artifacts privately via the official `gdrive` CLI."""

    def __init__(self, gdrive_bin: str | None = None) -> None:
        self.gdrive_bin = (shutil.which("gdrive") or "") if gdrive_bin is None else gdrive_bin

    @property
    def available(self) -> bool:
        return bool(self.gdrive_bin)

    def list_folder(self, folder_id: str) -> tuple[bool, list[dict[str, Any]], str]:
        """List files inside a private Drive folder via `gdrive readonly ls <folder_id> --json`."""
        if not self.available:
            return False, [], "gdrive CLI not available"
        if not folder_id or not folder_id.strip():
            return False, [], "folder_id is required"
        cmd = [self.gdrive_bin, "readonly", "ls", folder_id.strip(), "--json"]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            return False, [], f"{type(exc).__name__}: {exc}"
        if proc.returncode != 0:
            return False, [], (proc.stderr or proc.stdout or "gdrive ls failed").strip()
        raw = (proc.stdout or "").strip()
        if not raw:
            return True, [], ""
        try:
            parsed = json.loads(raw)
        except (json.JSONDecodeError, ValueError, RecursionError) as exc:
            return False, [], f"invalid JSON from gdrive ls: {exc}"
        if isinstance(parsed, dict):
            parsed = parsed.get("files") or parsed.get("items") or []
        if not isinstance(parsed, list):
            return False, [], "unexpected gdrive ls response shape"
        return True, [item for item in parsed if isinstance(item, dict)], ""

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
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            return False, f"{type(exc).__name__}: {exc}"
        output = (proc.stdout or proc.stderr or "").strip()
        return proc.returncode == 0, output

    def update_file(self, file_id: str, local_path: Path) -> tuple[bool, str]:
        """Update an existing Drive file in-place (`gdrive mutate update <file_id> <path>`)."""
        if not self.available:
            return False, "gdrive CLI not available"
        if not local_path.exists():
            return False, f"File not found: {local_path}"
        cmd = [self.gdrive_bin, "mutate", "update", file_id, str(local_path)]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            return False, f"{type(exc).__name__}: {exc}"
        output = (proc.stdout or proc.stderr or "").strip()
        return proc.returncode == 0, output

    def sync_artifacts(
        self,
        dist_dir: Path,
        folder_id: str,
        *,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        """Sync `*-release.zip` and `*.xlsx` files from `dist_dir` into a private Drive folder."""
        resolved_dir = Path(dist_dir)
        candidates: list[Path] = []
        if resolved_dir.exists():
            seen: set[Path] = set()
            for pattern in ("*-release.zip", "*.xlsx"):
                for p in sorted(resolved_dir.rglob(pattern)):
                    if p.is_file() and p not in seen:
                        seen.add(p)
                        candidates.append(p)
            candidates.sort(key=lambda p: p.name)

        if not folder_id or not folder_id.strip():
            return {
                "ok": False,
                "available": self.available,
                "dry_run": dry_run,
                "folder_id": "",
                "reason": "GDRIVE_FOLDER_ID not configured (pass --folder-id or set env var)",
                "files_found": [str(p) for p in candidates],
                "actions": [],
            }

        if not self.available:
            return {
                "ok": True,
                "available": False,
                "degraded": True,
                "dry_run": dry_run,
                "folder_id": folder_id,
                "reason": "gdrive CLI not available",
                "files_found": [str(p) for p in candidates],
                "actions": [],
            }

        if not candidates:
            return {
                "ok": True,
                "available": True,
                "degraded": False,
                "dry_run": dry_run,
                "folder_id": folder_id,
                "reason": f"No *-release.zip or *.xlsx artifacts found in {resolved_dir}",
                "files_found": [],
                "actions": [],
            }

        ls_ok, remote_items, ls_err = self.list_folder(folder_id)
        existing_map: dict[str, str] = {}
        if ls_ok:
            for item in remote_items:
                name = str(item.get("name") or "").strip()
                fid = str(item.get("id") or "").strip()
                if name and fid:
                    existing_map[name] = fid

        actions: list[dict[str, Any]] = []
        all_ok = True
        for path in candidates:
            existing_id = existing_map.get(path.name)
            if dry_run:
                actions.append(
                    {
                        "file": path.name,
                        "path": str(path),
                        "action": "would_update" if existing_id else "would_upload",
                        "file_id": existing_id or "",
                        "ok": True,
                    }
                )
                continue

            if existing_id:
                ok, out = self.update_file(existing_id, path)
                action_name = "updated"
            else:
                ok, out = self.upload_file(path, folder_id)
                action_name = "uploaded"

            if not ok:
                all_ok = False
            actions.append(
                {
                    "file": path.name,
                    "path": str(path),
                    "action": action_name,
                    "file_id": existing_id or "",
                    "ok": ok,
                    "detail": out[:200],
                }
            )

        return {
            "ok": all_ok,
            "available": True,
            "degraded": False,
            "dry_run": dry_run,
            "folder_id": folder_id,
            "list_warning": "" if ls_ok else ls_err,
            "files_found": [str(p) for p in candidates],
            "actions": actions,
        }


class GmailOperations:
    """Safe Gmail integration: read-only MB Bank alert scan + draft-first buyer delivery."""

    def __init__(self, gmail_bin: str | None = None) -> None:
        self.gmail_bin = (shutil.which("gmail") or "") if gmail_bin is None else gmail_bin

    @property
    def available(self) -> bool:
        return bool(self.gmail_bin)

    def fetch_message(self, message_id: str) -> dict[str, Any] | None:
        """Fetch full Gmail message payload via `gmail readonly get <message_id> --json`."""
        if not self.available or not message_id:
            return None
        cmd = [self.gmail_bin, "readonly", "get", message_id, "--json"]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60, check=False)
        except (OSError, subprocess.TimeoutExpired):
            return None
        if proc.returncode != 0 or not (proc.stdout or "").strip():
            return None
        try:
            parsed = json.loads(proc.stdout)
        except (json.JSONDecodeError, ValueError, RecursionError):
            return None
        return parsed if isinstance(parsed, dict) else None

    def search_messages(self, query: str, max_messages: int = 20) -> list[dict[str, Any]]:
        """Hydrate full Gmail messages via `gmail readonly read` with `search`+`get` fallback."""
        if not self.available:
            return []

        # Primary: `gmail readonly read <query> --max <N> --json` (returns hydrated API v1 objects)
        read_cmd = [
            self.gmail_bin,
            "readonly",
            "read",
            query,
            "--max",
            str(max_messages),
            "--json",
        ]
        items: list[Any] | None = None
        try:
            proc = subprocess.run(read_cmd, capture_output=True, text=True, timeout=60, check=False)
            if proc.returncode == 0 and (proc.stdout or "").strip():
                parsed = json.loads(proc.stdout)
                if isinstance(parsed, dict):
                    parsed = parsed.get("messages") or parsed.get("items") or []
                if isinstance(parsed, list):
                    items = parsed
        except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError, ValueError, RecursionError):
            items = None

        # Fallback: `gmail readonly search` + hydrate stub items with `gmail readonly get`
        if items is None:
            search_cmd = [
                self.gmail_bin,
                "readonly",
                "search",
                query,
                "--max",
                str(max_messages),
                "--json",
            ]
            try:
                proc = subprocess.run(
                    search_cmd, capture_output=True, text=True, timeout=60, check=False
                )
            except (OSError, subprocess.TimeoutExpired):
                return []
            if proc.returncode != 0 or not (proc.stdout or "").strip():
                return []
            try:
                parsed = json.loads(proc.stdout)
            except (json.JSONDecodeError, ValueError, RecursionError):
                return []
            if isinstance(parsed, dict):
                parsed = parsed.get("messages") or parsed.get("items") or []
            if not isinstance(parsed, list):
                return []
            items = parsed

        hydrated: list[dict[str, Any]] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            has_content = any(bool(item.get(k)) for k in ("payload", "body", "Body"))
            msg_id = str(item.get("id") or item.get("ID") or "").strip()
            if not has_content and msg_id:
                full = self.fetch_message(msg_id)
                if full:
                    hydrated.append(full)
                    continue
            hydrated.append(item)
        return hydrated

    def create_draft(self, to_email: str, subject: str, markdown_body: str) -> tuple[bool, str]:
        """Create a Markdown draft without sending (safe default in unattended mode)."""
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
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            return False, f"{type(exc).__name__}: {exc}"
        output = (proc.stdout or proc.stderr or "").strip()
        return proc.returncode == 0, output

    def send_email(self, to_email: str, subject: str, markdown_body: str) -> tuple[bool, str]:
        """Send a Markdown email via `gmail mutate send` (ONLY when explicitly requested with --send)."""
        if not self.available:
            return False, "gmail CLI not available"
        cmd = [
            self.gmail_bin,
            "mutate",
            "send",
            "--to",
            to_email,
            "--subject",
            subject,
            "--md",
            "--body",
            markdown_body,
        ]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            return False, f"{type(exc).__name__}: {exc}"
        output = (proc.stdout or proc.stderr or "").strip()
        return proc.returncode == 0, output

    @staticmethod
    def build_delivery_email(
        alert: BankCreditAlert,
        *,
        site_base_url: str = "",
        owner_contact: str = "",
        missing_buyer_email: bool = False,
    ) -> tuple[str, str]:
        offer = CANONICAL_OFFERS.get(alert.product_slug, {})
        offer_title = str(offer.get("title") or alert.product_slug)
        memo = str(offer.get("vietqr_memo") or alert.product_slug.upper())
        vnd_fmt = f"{alert.amount_vnd:,}".replace(",", ".")
        prefix = "[Chờ điền email khách] " if missing_buyer_email else ""
        subject = f"{prefix}[Agent Income Studio] Xác nhận đơn hàng {offer_title} ({vnd_fmt}đ)"
        body_lines = [
            f"Cảm ơn bạn đã chuyển khoản **{vnd_fmt} VNĐ** cho **{offer_title}** (mã `{memo}`, mã tham chiếu Gmail `{alert.message_id}`).",
            "",
            "## Hướng dẫn nhận file & sử dụng",
            f"- Gói sản phẩm: `{alert.product_slug}-release.zip` (đính kèm hoặc chia sẻ link tải từ Google Drive riêng tư).",
            "- Mở file `index.html` trực tiếp trên Chrome, Edge hoặc Safari (chạy 100% offline, không cần đăng nhập).",
            "- Xem file `USER_GUIDE.md` đi kèm để biết hướng dẫn song ngữ chi tiết.",
        ]
        if site_base_url:
            body_lines.append(f"- Trung tâm công cụ miễn phí & tài liệu: {site_base_url}")
        if owner_contact:
            body_lines.append(f"- Hỗ trợ trực tiếp (bảo hành 7 ngày): {owner_contact}")
        if missing_buyer_email:
            body_lines.extend(
                [
                    "",
                    "> **Lưu ý cho chủ shop:** Thông báo biến động số dư MB Bank không chứa email khách hàng. "
                    "Vui lòng điền email người mua (từ Zalo/biên lai) và đính kèm link Google Drive trước khi gửi.",
                ]
            )
        return subject, "\n".join(body_lines)

    def sync_orders(
        self,
        storage: StudioStorage,
        *,
        max_messages: int = 20,
        vnd_per_usd: float = DEFAULT_VND_PER_USD,
        dry_run: bool = False,
        send: bool = False,
        owner_email: str = "",
        site_base_url: str = "",
        owner_contact: str = "",
    ) -> dict[str, Any]:
        """Scan Gmail for incoming MB Bank credit alerts, deduplicate, record verified revenue & draft delivery."""
        if not self.available:
            return {
                "ok": True,
                "available": False,
                "degraded": True,
                "dry_run": dry_run,
                "send_requested": send,
                "scanned": 0,
                "matched": 0,
                "duplicates_skipped": 0,
                "recorded": [],
                "deliveries": [],
                "reason": "gmail CLI not available",
            }

        raw_messages = self.search_messages(MB_GMAIL_SEARCH_QUERY, max_messages=max_messages)
        recorded: list[dict[str, Any]] = []
        deliveries: list[dict[str, Any]] = []
        matched = 0
        duplicates_skipped = 0

        for raw_msg in raw_messages:
            norm = extract_gmail_message_text(raw_msg)
            msg_id = norm["id"]
            if not msg_id:
                continue
            alert = parse_mb_bank_credit_text(
                msg_id,
                norm["full_text"],
                vnd_per_usd=vnd_per_usd,
                owner_email=owner_email,
            )
            if not alert:
                continue
            matched += 1
            external_tx_id = f"gmail:{alert.message_id}"

            if storage.has_revenue_tx(external_tx_id):
                duplicates_skipped += 1
                continue

            buyer_email = alert.buyer_email or extract_buyer_email(
                norm["full_text"], owner_email=owner_email
            )
            if owner_email and buyer_email.strip().lower() == owner_email.strip().lower():
                buyer_email = ""
            missing_buyer = not bool(buyer_email)
            recipient = buyer_email or owner_email
            subject, md_body = self.build_delivery_email(
                alert,
                site_base_url=site_base_url,
                owner_contact=owner_contact,
                missing_buyer_email=missing_buyer,
            )

            if dry_run:
                recorded.append(
                    {
                        "id": None,
                        "external_tx_id": external_tx_id,
                        "product_slug": alert.product_slug,
                        "amount_vnd": alert.amount_vnd,
                        "amount_usd": alert.amount_usd,
                        "would_record": True,
                    }
                )
                planned_action = (
                    "would_send" if (send and buyer_email) else ("would_draft" if recipient else "no_recipient")
                )
                deliveries.append(
                    {
                        "external_tx_id": external_tx_id,
                        "action": planned_action,
                        "to": recipient,
                        "subject": subject,
                    }
                )
                continue

            row_id = storage.record_revenue(
                source="gmail_mb_bank_alert",
                product_slug=alert.product_slug,
                amount_usd=alert.amount_usd,
                amount_vnd=alert.amount_vnd,
                currency="VND",
                external_tx_id=external_tx_id,
                verified=True,
                buyer_note=alert.snippet,
            )
            if row_id is None:
                duplicates_skipped += 1
                continue

            recorded.append(
                {
                    "id": row_id,
                    "external_tx_id": external_tx_id,
                    "product_slug": alert.product_slug,
                    "amount_vnd": alert.amount_vnd,
                    "amount_usd": alert.amount_usd,
                }
            )

            if recipient:
                # Safety invariant: NEVER auto-send unless `send=True` AND a non-bank buyer email exists
                if send and buyer_email:
                    ok, out = self.send_email(buyer_email, subject, md_body)
                    action = "sent"
                else:
                    ok, out = self.create_draft(recipient, subject, md_body)
                    action = "draft_created"
                deliveries.append(
                    {
                        "external_tx_id": external_tx_id,
                        "action": action,
                        "to": recipient,
                        "ok": ok,
                        "detail": out[:200],
                    }
                )

        return {
            "ok": True,
            "available": True,
            "degraded": False,
            "dry_run": dry_run,
            "send_requested": send,
            "scanned": len(raw_messages),
            "matched": matched,
            "duplicates_skipped": duplicates_skipped,
            "recorded": recorded,
            "deliveries": deliveries,
        }

    def sync_mb_bank_receipts(
        self,
        storage: StudioStorage,
        max_messages: int = 10,
        **kwargs: Any,
    ) -> list[dict[str, Any]]:
        """Backward-compatible helper returning newly recorded MB Bank receipts."""
        result = self.sync_orders(storage, max_messages=max_messages, **kwargs)
        return list(result.get("recorded") or [])
