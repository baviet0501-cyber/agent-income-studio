"""Core domain dataclasses for the Multi-Agent Income Orchestrator."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any


def utc_now_iso() -> str:
    """Return an ISO-8601 UTC timestamp."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass
class MarketBrief:
    """Output of the MarketResearchAgent."""

    slug: str
    title: str
    target_audience: str
    pain_point: str
    pain_point_vi: str
    product_format: str
    suggested_price_usd: float
    suggested_price_vnd: int
    recommended_channels: list[str]
    keywords: list[str]
    rationale: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ProductArtifact:
    """Output of the ProductBuilderAgent."""

    slug: str
    bundle_dir: str
    zip_path: str
    files_created: list[str]
    summary: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ListingPackage:
    """Output of the ListingCopyAgent."""

    slug: str
    title_en: str
    title_vi: str
    tagline_en: str
    tagline_vi: str
    description_en: str
    description_vi: str
    price_usd: float
    price_vnd: int
    faq_markdown: str
    listing_file: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class QualityReport:
    """Output of the QualityAuditAgent."""

    passed: bool
    score: int
    checks: list[dict[str, Any]]
    warnings: list[str] = field(default_factory=list)
    recommendations: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class DistributionDraft:
    """A single value-first post waiting for human approval before publishing."""

    channel: str
    language: str
    title: str
    body: str
    call_to_action: str
    requires_human_approval: bool = True

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class CycleResult:
    """Summary of one complete Lead Orchestrator cycle."""

    run_id: int
    status: str
    provider: str
    brief: MarketBrief | None = None
    artifact: ProductArtifact | None = None
    listing: ListingPackage | None = None
    audit: QualityReport | None = None
    drafts: list[DistributionDraft] = field(default_factory=list)
    error: str = ""
    created_at: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "status": self.status,
            "provider": self.provider,
            "brief": self.brief.to_dict() if self.brief else None,
            "artifact": self.artifact.to_dict() if self.artifact else None,
            "listing": self.listing.to_dict() if self.listing else None,
            "audit": self.audit.to_dict() if self.audit else None,
            "drafts": [d.to_dict() for d in self.drafts],
            "error": self.error,
            "created_at": self.created_at,
        }
