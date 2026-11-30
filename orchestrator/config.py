"""Configuration management for Multi-Agent Income Studio."""

from __future__ import annotations

import math
import os
import re
import urllib.parse
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_REVENUE_GOAL_USD = 100.0
DEFAULT_GOAL_DEADLINE = "2026-12-05"
DEFAULT_VND_PER_USD = 25850.0
DEFAULT_GEMINI_MODEL = "gemini-3-flash-preview"
DEFAULT_SITE_BASE_URL = "https://baviet0501-cyber.github.io/agent-income-studio/"
DEFAULT_GITHUB_REPO = "baviet0501-cyber/agent-income-studio"

_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
_BAD_URL_CHARS_RE = re.compile(r'[\s<>"\'`\\\x00-\x1f\x7f]')
_ENV_LINE_RE = re.compile(r"^(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$")
_PLACEHOLDER_URL_VALUES = frozenset(
    {"TODO", "TBD", "COMING SOON", "NONE", "NULL", "N/A", "PLACEHOLDER"}
)


def sanitize_http_url(raw: str) -> str:
    """Validate and return a safe http(s) URL, or empty string if invalid/placeholder/hostile.

    Maintains 100% behavioral parity with `scripts/build_storefront.py:_sanitize_http_url`.
    """
    if not isinstance(raw, str):
        return ""
    candidate = raw.strip()
    if not candidate or candidate.startswith("#"):
        return ""
    if candidate.upper() in _PLACEHOLDER_URL_VALUES:
        return ""
    if _BAD_URL_CHARS_RE.search(candidate):
        return ""
    try:
        parsed = urllib.parse.urlsplit(candidate)
    except ValueError:
        return ""
    if parsed.scheme.lower() not in ("http", "https"):
        return ""
    if not parsed.netloc or "@" in parsed.netloc:
        return ""
    try:
        port = parsed.port
    except ValueError:
        return ""
    if port is not None and port == 0:
        return ""
    host = parsed.hostname
    if not host or host.startswith(".") or host.endswith(".") or ".." in host:
        return ""
    if _BAD_URL_CHARS_RE.search(host):
        return ""
    return candidate


_sanitize_http_url = sanitize_http_url


def sanitize_base_url(raw: str, default: str = DEFAULT_SITE_BASE_URL) -> str:
    """Sanitize SITE_BASE_URL, rejecting query strings, fragments, and malformed hosts."""
    sanitized = sanitize_http_url(raw)
    if not sanitized:
        return default.rstrip("/") + "/"
    parsed = urllib.parse.urlsplit(sanitized)
    if parsed.query or parsed.fragment or "?" in sanitized or "#" in sanitized:
        return default.rstrip("/") + "/"
    return sanitized.rstrip("/") + "/"


def sanitize_email(raw: str, default: str = "") -> str:
    """Validate and return a safe email address, or ``default`` if invalid/hostile.

    Maintains 100% behavioral parity with ``scripts/build_storefront.py:_sanitize_email``.
    """
    if not isinstance(raw, str):
        return default
    candidate = raw.strip()
    if not candidate or _BAD_URL_CHARS_RE.search(candidate):
        return default
    if _EMAIL_RE.fullmatch(candidate):
        return candidate
    return default


_sanitize_email = sanitize_email


def normalize_vietqr_account_name(raw: str) -> str:
    """Normalize optional VietQR account holder name identically to scripts/build_storefront.py."""
    if not isinstance(raw, str):
        return ""
    return re.sub(r"[\r\n\t]+", " ", raw).strip()


def _parse_dotenv_value(raw: str) -> str:
    """Parse a single .env value identically to scripts/build_storefront.py:_parse_dotenv_value."""
    val = raw.strip()
    if not val:
        return ""
    if val[0] == '"':
        out: list[str] = []
        i = 1
        n = len(val)
        while i < n:
            ch = val[i]
            if ch == "\\" and i + 1 < n:
                nxt = val[i + 1]
                escapes = {"n": "\n", "r": "\r", "t": "\t", '"': '"', "\\": "\\"}
                out.append(escapes.get(nxt, nxt))
                i += 2
                continue
            if ch == '"':
                break
            out.append(ch)
            i += 1
        return "".join(out)
    if val[0] == "'":
        end_idx = val.find("'", 1)
        if end_idx == -1:
            return val[1:]
        return val[1:end_idx]
    if val.startswith("#"):
        return ""
    # Unquoted: strip inline `# comment` only when preceded by whitespace.
    parts = re.split(r"\s+#", val, maxsplit=1)
    return parts[0].strip()


def parse_dotenv(dotenv_path: Path | str) -> dict[str, str]:
    """Parse a .env file cleanly with last-line-wins semantics without mutating ``os.environ``."""
    path = Path(dotenv_path)
    if not path.is_file():
        return {}
    result: dict[str, str] = {}
    try:
        text = path.read_text(encoding="utf-8-sig", errors="replace")
    except (OSError, UnicodeDecodeError):
        return {}
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        match = _ENV_LINE_RE.match(stripped)
        if not match:
            continue
        key, raw_val = match.group(1), match.group(2)
        result[key] = _parse_dotenv_value(raw_val)
    return result


_ENV_ALIAS_GROUPS: tuple[tuple[str, ...], ...] = (
    ("PAYHIP_STORE_URL", "PAYHIP_URL"),
    ("KOFI_PAGE_URL", "KOFI_URL", "KOFI_PRODUCT_URL"),
)


def _load_dotenv(dotenv_path: Path) -> None:
    """Load KEY=VALUE pairs from a .env file without external packages.

    Maintains 100% syntax and last-line-wins parity with `scripts/build_storefront.py:parse_dotenv`.
    Enforces cross-layer alias-group shadowing: if process `os.environ` already sets
    any key in an alias group (even to blank `""` or an invalid override), peer alias
    keys from `.env` are skipped so they neither resurrect disabled rails nor pollute
    `os.environ` for downstream `build_storefront(env=dict(os.environ))` calls.
    """
    if not dotenv_path.is_file():
        return
    existing_env_keys = set(os.environ.keys())
    shadowed_alias_keys: set[str] = set()
    for group in _ENV_ALIAS_GROUPS:
        if any(k in existing_env_keys for k in group):
            shadowed_alias_keys.update(group)

    parsed = parse_dotenv(dotenv_path)
    for key, value in parsed.items():
        if key in existing_env_keys or key in shadowed_alias_keys:
            continue
        os.environ[key] = value


def _first_env(*names: str, default: str = "") -> str:
    """Return the first non-empty stripped environment variable among `names`."""
    for name in names:
        val = os.getenv(name, "").strip()
        if val:
            return val
    return default


def _float_env(
    name: str,
    default: float,
    *,
    positive_only: bool = False,
    min_value: float | None = None,
) -> float:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        parsed = float(raw)
    except ValueError:
        return default
    if not math.isfinite(parsed):
        return default
    if positive_only and parsed <= 0:
        return default
    if min_value is not None and parsed < min_value:
        return default
    return parsed


def _int_env(name: str, default: int, *, min_value: int | None = None) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        parsed = int(raw)
    except ValueError:
        return default
    if min_value is not None and parsed < min_value:
        return default
    return parsed


def compute_deadline_status(
    goal_deadline: str = DEFAULT_GOAL_DEADLINE,
    today: date | None = None,
) -> dict[str, Any]:
    """Compute remaining sprint days and deadline-passed flag.

    Semantics: `goal_deadline` (default `2026-12-05`) is inclusive as the final active day
    (`days_remaining=0, deadline_passed=False`); the following day (`2026-12-06` onward)
    reports `days_remaining=0, deadline_passed=True`.
    """
    raw = (goal_deadline or "").strip()
    if not raw:
        return {
            "goal_deadline": "",
            "days_remaining": None,
            "deadline_passed": False,
        }

    current = today or datetime.now(timezone.utc).date()
    try:
        target = date.fromisoformat(raw)
    except ValueError:
        target = date.fromisoformat(DEFAULT_GOAL_DEADLINE)

    delta = (target - current).days
    return {
        "goal_deadline": target.isoformat(),
        "days_remaining": max(0, delta),
        "deadline_passed": current > target,
    }


@dataclass(frozen=True)
class Settings:
    """Runtime settings loaded from environment variables."""

    root_dir: Path
    data_dir: Path
    db_path: Path
    output_dir: Path

    # LLM configuration (defaults to offline template mode if no API key is set)
    llm_provider: str
    gemini_api_key: str
    gemini_model: str
    openai_api_key: str
    openai_base_url: str
    openai_model: str

    # Revenue goal & payout channel config
    revenue_goal_usd: float
    primary_channel: str

    # Guardrails & budget limits
    max_runs_per_day: int
    max_llm_calls_per_run: int
    cycle_interval_seconds: int

    # Optional notifications & verified webhooks
    telegram_bot_token: str
    telegram_chat_id: str
    kofi_verification_token: str
    payhip_webhook_secret: str
    dashboard_host: str
    dashboard_port: int

    # Appended M1 sprint, payment rail, integration & auth fields (ALL optional with defaults)
    goal_deadline: str = DEFAULT_GOAL_DEADLINE
    vnd_per_usd: float = DEFAULT_VND_PER_USD
    vietqr_bank_id: str = ""
    vietqr_account_no: str = ""
    vietqr_account_name: str = ""  # Guardrail: strictly empty/optional default
    owner_contact: str = ""
    owner_zalo: str = ""
    owner_email: str = ""
    payhip_store_url: str = ""
    kofi_page_url: str = ""
    site_base_url: str = DEFAULT_SITE_BASE_URL
    sepay_webhook_token: str = ""
    dashboard_token: str = ""
    gdrive_folder_id: str = ""
    github_repo: str = DEFAULT_GITHUB_REPO
    live_signals_enabled: bool = False

    @classmethod
    def load(cls, root_dir: Path | None = None) -> "Settings":
        root = (root_dir or Path(__file__).resolve().parent.parent).resolve()
        _load_dotenv(root / ".env")

        data_dir = Path(os.getenv("AIS_DATA_DIR", "").strip() or str(root / "data")).resolve()
        output_dir = Path(os.getenv("AIS_OUTPUT_DIR", "").strip() or str(root / "dist")).resolve()
        db_path = Path(
            os.getenv("AIS_DB_PATH", "").strip() or str(data_dir / "studio.db")
        ).resolve()

        gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
        openai_key = os.getenv("OPENAI_API_KEY", "").strip()
        explicit_provider = os.getenv("AIS_LLM_PROVIDER", "").strip().lower()

        if explicit_provider:
            provider = explicit_provider
        elif gemini_key:
            provider = "gemini"
        elif openai_key:
            provider = "openai"
        else:
            provider = "offline"

        live_signals_raw = os.getenv("AIS_LIVE_SIGNALS", "1").strip().lower()
        live_signals_enabled = live_signals_raw not in {"0", "false", "no", "off"}

        return cls(
            root_dir=root,
            data_dir=data_dir,
            db_path=db_path,
            output_dir=output_dir,
            llm_provider=provider,
            gemini_api_key=gemini_key,
            gemini_model=os.getenv("GEMINI_MODEL", "").strip() or DEFAULT_GEMINI_MODEL,
            openai_api_key=openai_key,
            openai_base_url=(
                os.getenv("OPENAI_BASE_URL", "").strip() or "https://api.openai.com/v1"
            ),
            openai_model=os.getenv("OPENAI_MODEL", "").strip() or "gpt-4o-mini",
            revenue_goal_usd=_float_env(
                "AIS_REVENUE_GOAL_USD",
                DEFAULT_REVENUE_GOAL_USD,
                positive_only=True,
                min_value=0.01,
            ),
            primary_channel=os.getenv("AIS_PRIMARY_CHANNEL", "").strip() or "kofi_vietqr",
            max_runs_per_day=_int_env("AIS_MAX_RUNS_PER_DAY", 4, min_value=1),
            max_llm_calls_per_run=_int_env("AIS_MAX_LLM_CALLS_PER_RUN", 8, min_value=0),
            cycle_interval_seconds=_int_env(
                "AIS_CYCLE_INTERVAL_SECONDS", 21600, min_value=60
            ),
            telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN", "").strip(),
            telegram_chat_id=os.getenv("TELEGRAM_CHAT_ID", "").strip(),
            kofi_verification_token=os.getenv("KOFI_VERIFICATION_TOKEN", "").strip(),
            payhip_webhook_secret=os.getenv("PAYHIP_WEBHOOK_SECRET", "").strip(),
            dashboard_host=os.getenv("AIS_DASHBOARD_HOST", "").strip() or "127.0.0.1",
            dashboard_port=_int_env("AIS_DASHBOARD_PORT", 8765, min_value=0),
            goal_deadline=os.getenv("AIS_GOAL_DEADLINE", "").strip() or DEFAULT_GOAL_DEADLINE,
            vnd_per_usd=_float_env(
                "AIS_VND_PER_USD",
                DEFAULT_VND_PER_USD,
                positive_only=True,
                min_value=1.0,
            ),
            vietqr_bank_id=os.getenv("VIETQR_BANK_ID", "").strip(),
            vietqr_account_no=os.getenv("VIETQR_ACCOUNT_NO", "").strip(),
            vietqr_account_name=normalize_vietqr_account_name(
                os.getenv("VIETQR_ACCOUNT_NAME", "")
            ),
            owner_contact=re.sub(r"[\r\n\t]+", " ", os.getenv("OWNER_CONTACT", "")).strip(),
            owner_zalo=os.getenv("OWNER_ZALO", "").strip(),
            owner_email=sanitize_email(os.getenv("OWNER_EMAIL", ""), default=""),
            payhip_store_url=sanitize_http_url(_first_env("PAYHIP_STORE_URL", "PAYHIP_URL")),
            kofi_page_url=sanitize_http_url(
                _first_env("KOFI_PAGE_URL", "KOFI_URL", "KOFI_PRODUCT_URL")
            ),
            site_base_url=sanitize_base_url(
                os.getenv("SITE_BASE_URL", ""), DEFAULT_SITE_BASE_URL
            ),
            sepay_webhook_token=os.getenv("SEPAY_WEBHOOK_TOKEN", "").strip(),
            dashboard_token=os.getenv("AIS_DASHBOARD_TOKEN", "").strip(),
            gdrive_folder_id=os.getenv("GDRIVE_FOLDER_ID", "").strip(),
            github_repo=os.getenv("AIS_GITHUB_REPO", "").strip() or DEFAULT_GITHUB_REPO,
            live_signals_enabled=live_signals_enabled,
        )
