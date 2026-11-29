"""Configuration management for Multi-Agent Income Studio."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _load_dotenv(dotenv_path: Path) -> None:
    """Load simple KEY=VALUE pairs from a .env file without external packages."""
    if not dotenv_path.exists():
        return
    for raw_line in dotenv_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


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

    @classmethod
    def load(cls, root_dir: Path | None = None) -> "Settings":
        root = (root_dir or Path(__file__).resolve().parent.parent).resolve()
        _load_dotenv(root / ".env")

        data_dir = Path(os.getenv("AIS_DATA_DIR", str(root / "data"))).resolve()
        output_dir = Path(os.getenv("AIS_OUTPUT_DIR", str(root / "dist"))).resolve()
        db_path = Path(os.getenv("AIS_DB_PATH", str(data_dir / "studio.db"))).resolve()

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

        return cls(
            root_dir=root,
            data_dir=data_dir,
            db_path=db_path,
            output_dir=output_dir,
            llm_provider=provider,
            gemini_api_key=gemini_key,
            gemini_model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash").strip(),
            openai_api_key=openai_key,
            openai_base_url=os.getenv(
                "OPENAI_BASE_URL", "https://api.openai.com/v1"
            ).strip(),
            openai_model=os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip(),
            revenue_goal_usd=float(os.getenv("AIS_REVENUE_GOAL_USD", "10.0")),
            primary_channel=os.getenv("AIS_PRIMARY_CHANNEL", "kofi_vietqr").strip(),
            max_runs_per_day=int(os.getenv("AIS_MAX_RUNS_PER_DAY", "4")),
            max_llm_calls_per_run=int(os.getenv("AIS_MAX_LLM_CALLS_PER_RUN", "8")),
            cycle_interval_seconds=int(os.getenv("AIS_CYCLE_INTERVAL_SECONDS", "21600")),
            telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN", "").strip(),
            telegram_chat_id=os.getenv("TELEGRAM_CHAT_ID", "").strip(),
            kofi_verification_token=os.getenv("KOFI_VERIFICATION_TOKEN", "").strip(),
            payhip_webhook_secret=os.getenv("PAYHIP_WEBHOOK_SECRET", "").strip(),
            dashboard_host=os.getenv("AIS_DASHBOARD_HOST", "127.0.0.1").strip(),
            dashboard_port=int(os.getenv("AIS_DASHBOARD_PORT", "8765")),
        )
