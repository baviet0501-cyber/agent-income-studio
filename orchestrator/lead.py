"""Lead Orchestrator Agent coordinating all 5 worker agents with guardrails and persistence."""

from __future__ import annotations

from datetime import date, datetime

from .agents import (
    DistributionDraftAgent,
    ListingCopyAgent,
    MarketResearchAgent,
    ProductBuilderAgent,
    QualityAuditAgent,
    evaluate_pivots as run_pivot_evaluation,
)
from .config import Settings
from .llm import LLMClient, TelegramNotifier
from .models import CycleResult, PivotDecision
from .storage import StudioStorage


class LeadOrchestratorAgent:
    """Agent trưởng điều phối toàn bộ quy trình tạo sản phẩm số & hàng chờ duyệt."""

    name = "LeadOrchestratorAgent"

    def __init__(self, settings: Settings, storage: StudioStorage) -> None:
        self.settings = settings
        self.storage = storage
        self.llm = LLMClient(settings)
        self.notifier = TelegramNotifier(settings)

        self.research_agent = MarketResearchAgent(
            self.llm, storage=self.storage, settings=self.settings
        )
        self.builder_agent = ProductBuilderAgent(settings)
        self.copy_agent = ListingCopyAgent(self.llm, settings=settings)
        self.audit_agent = QualityAuditAgent()
        self.distribution_agent = DistributionDraftAgent(self.llm, settings=settings)

    def evaluate_pivots(self, now_utc: datetime | None = None) -> list[PivotDecision]:
        """Evaluate all tracked market hypotheses against deterministic 48h pivot triggers."""
        return run_pivot_evaluation(self.storage, now_utc=now_utc)

    def run_cycle(
        self,
        niche_hint: str = "",
        force: bool = False,
        as_of_date: date | None = None,
    ) -> CycleResult:
        """Execute one end-to-end orchestration cycle across all 5 sub-agents.

        Respects verified-only revenue goal gating, sprint deadline enforcement,
        and daily budget caps (unless force=True).
        """
        rev = self.storage.get_revenue_summary(
            self.settings.revenue_goal_usd,
            goal_deadline=self.settings.goal_deadline,
            as_of_date=as_of_date,
        )
        if rev["goal_reached"] and not force:
            run_id = self.storage.create_run(self.settings.llm_provider)
            msg = (
                f"Mục tiêu doanh thu đã xác thực ${self.settings.revenue_goal_usd:.2f} đã đạt "
                f"(verified=${rev['verified_usd']:.2f}, total=${rev['total_usd']:.2f}). "
                "Bỏ qua chu kỳ tự động."
            )
            self.storage.log_agent_event(run_id, self.name, "goal_check", "skipped", msg)
            self.storage.finish_run(run_id, status="goal_already_reached", summary=rev)
            return CycleResult(
                run_id=run_id,
                status="goal_already_reached",
                provider=self.settings.llm_provider,
            )

        if rev["deadline_passed"] and not force:
            run_id = self.storage.create_run(self.settings.llm_provider)
            msg = (
                f"Đã quá hạn mục tiêu {rev['goal_deadline']} "
                f"(verified=${rev['verified_usd']:.2f} / ${self.settings.revenue_goal_usd:.2f}). "
                "Dừng chu kỳ tự động theo cấu hình."
            )
            self.storage.log_agent_event(run_id, self.name, "deadline_check", "skipped", msg)
            self.storage.finish_run(
                run_id, status="deadline_passed", summary=rev, error_message=msg
            )
            return CycleResult(
                run_id=run_id,
                status="deadline_passed",
                provider=self.settings.llm_provider,
                error=msg,
            )

        runs_today = self.storage.count_runs_today()
        if runs_today >= self.settings.max_runs_per_day and not force:
            run_id = self.storage.create_run(self.settings.llm_provider)
            msg = (
                f"Đã chạm giới hạn an toàn {self.settings.max_runs_per_day} chu kỳ/ngày "
                "(bảo vệ quota API). Dùng --force để chạy thêm."
            )
            self.storage.log_agent_event(run_id, self.name, "budget_guard", "skipped", msg)
            self.storage.finish_run(run_id, status="rate_limited", error_message=msg)
            return CycleResult(
                run_id=run_id,
                status="rate_limited",
                provider=self.settings.llm_provider,
                error=msg,
            )

        run_id = self.storage.create_run(self.settings.llm_provider)
        self.llm.reset_run_budget()
        cycle_index = max(0, run_id - 1)

        try:
            # Step 1: Market Research
            self.storage.log_agent_event(
                run_id,
                self.research_agent.name,
                "research",
                "started",
                f"hint={niche_hint or 'auto'}",
            )
            brief = self.research_agent.run(niche_hint=niche_hint, cycle_index=cycle_index)
            self.storage.log_agent_event(
                run_id,
                self.research_agent.name,
                "research",
                "completed",
                f"Selected {brief.slug} (score={brief.score}, track={brief.track})",
            )

            # Step 2: Build & Package Product
            self.storage.log_agent_event(
                run_id, self.builder_agent.name, "build", "started", f"Packaging {brief.slug}"
            )
            artifact = self.builder_agent.run(brief)
            self.storage.log_agent_event(
                run_id, self.builder_agent.name, "build", "completed", artifact.summary
            )

            # Step 3: Bilingual Listing Copy
            self.storage.log_agent_event(
                run_id,
                self.copy_agent.name,
                "copywriting",
                "started",
                f"Drafting listing for {brief.slug}",
            )
            listing = self.copy_agent.run(brief, artifact)
            self.storage.log_agent_event(
                run_id, self.copy_agent.name, "copywriting", "completed", listing.listing_file
            )

            # Step 4: Quality & Policy Audit
            self.storage.log_agent_event(
                run_id,
                self.audit_agent.name,
                "qa_audit",
                "started",
                "Running deep deterministic QA checks",
            )
            audit = self.audit_agent.run(artifact, listing, brief=brief)
            self.storage.log_agent_event(
                run_id,
                self.audit_agent.name,
                "qa_audit",
                "completed" if audit.passed else "warning",
                f"QA score={audit.score}/100 passed={audit.passed}",
            )

            # Step 5: Human-Approved Distribution Drafts
            self.storage.log_agent_event(
                run_id, self.distribution_agent.name, "drafting", "started", "Preparing launch drafts"
            )
            drafts = self.distribution_agent.run(brief, listing)
            self.storage.log_agent_event(
                run_id,
                self.distribution_agent.name,
                "drafting",
                "completed",
                f"Prepared {len(drafts)} drafts queued for human approval",
            )

            # Queue product release & social drafts for 1-click owner approval
            self.storage.enqueue_approval(
                run_id=run_id,
                item_type="product_release",
                channel=self.settings.primary_channel,
                title=f"Đăng bán sản phẩm: {brief.title}",
                payload={
                    "slug": brief.slug,
                    "offer_type": brief.offer_type,
                    "vietqr_memo": brief.vietqr_memo,
                    "zip_path": artifact.zip_path,
                    "bundle_dir": artifact.bundle_dir,
                    "listing_file": listing.listing_file,
                    "price_usd": brief.suggested_price_usd,
                    "price_vnd": brief.suggested_price_vnd,
                    "qa_score": audit.score,
                    "qa_passed": audit.passed,
                    "qa_warnings": audit.warnings,
                },
            )
            for draft in drafts:
                self.storage.enqueue_approval(
                    run_id=run_id,
                    item_type="distribution_post",
                    channel=draft.channel,
                    title=draft.title,
                    payload=draft.to_dict(),
                )

            result = CycleResult(
                run_id=run_id,
                status="completed_awaiting_human_approval",
                provider=self.settings.llm_provider,
                brief=brief,
                artifact=artifact,
                listing=listing,
                audit=audit,
                drafts=drafts,
            )
            self.storage.finish_run(
                run_id=run_id,
                status=result.status,
                product_slug=brief.slug,
                summary=result.to_dict(),
            )

            if self.notifier.enabled:
                self.notifier.send(
                    f"[Agent Income Studio] Run #{run_id} hoàn tất!\n"
                    f"Sản phẩm: {brief.title}\n"
                    f"Điểm QA: {audit.score}/100 (passed={audit.passed})\n"
                    f"File ZIP: {artifact.zip_path}\n"
                    f"Doanh thu xác thực: ${rev['verified_usd']:.2f} / ${self.settings.revenue_goal_usd:.2f} "
                    f"(Hạn: {self.settings.goal_deadline})\n"
                    f"Mở Dashboard để duyệt đăng bán & copy bài đăng."
                )

            return result

        except Exception as exc:
            err = f"{type(exc).__name__}: {exc}"
            self.storage.log_agent_event(run_id, self.name, "error", "failed", err)
            self.storage.finish_run(run_id, status="failed", error_message=err)
            return CycleResult(
                run_id=run_id,
                status="failed",
                provider=self.settings.llm_provider,
                error=err,
            )
