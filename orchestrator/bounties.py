"""Strict opportunistic PayPal BountyHub scanner (`--scan-bounties`).

Filtering contract (F9):
- Fresh issues strictly `< 12 hours` old (`0 <= age_hours < max_age_hours`).
- Strictly `0` open referencing PRs (verified via `gh search prs` + issue reference regex).
- Strictly `< 3` comments (`commentsCount <= 2`).
- Strictly Python / JavaScript / TypeScript repositories (not archived).
- Strictly PayPal-backed BountyHub issues (`bountyhub-bot` / `bountyhub.dev`).
- Explicitly excludes: US-only HHS (`HHS/simpler-grants-gov`), Algora, Opire, and crypto/token bounties.
- Degrades gracefully offline or when `gh` is unavailable (returns valid JSON, exit code 0).
"""

from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
from datetime import datetime, timedelta, timezone
from typing import Any

ALLOWED_LANGUAGES: frozenset[str] = frozenset({"python", "javascript", "typescript"})
EXCLUDED_REPOS: frozenset[str] = frozenset({"hhs/simpler-grants-gov", "scottcjn/rustchain"})
EXCLUDED_OWNERS: frozenset[str] = frozenset({"hhs"})

US_ONLY_RE = re.compile(
    r"\b(?:only\s+u\.?s\.?\s+citizens?|u\.?s\.?\s+citizens?\s+only|"
    r"must\s+be\s+(?:a\s+)?u\.?s\.?\s+citizens?|"
    r"requires?\s+(?:a\s+)?u\.?s\.?\s+citizens?(?:hip)?|"
    r"u\.?s\.?\s+citizenship|"
    r"united\s+states\s+citizens?(?:hip)?|"
    r"united\s+states\s+residents?(?:\s+only)?|"
    r"(?:u\.?s\.?(?:a\.?)?|united\s+states)[-\s]+(?:only|based)|"
    r"resid(?:e|ing)\s+in\s+(?:the\s+)?(?:u\.?s\.?(?:a\.?)?|united\s+states)|"
    r"(?:must\s+be\s+(?:a\s+)?|requires?\s+)?u\.?s\.?\s+residents?(?:\s+only)?|"
    r"w-?9\s+required|simpler-grants-gov)\b",
    re.IGNORECASE,
)

EXCLUDED_PLATFORM_RE = re.compile(
    r"\b(?:algora(?:\.io|-pbc|-io)?|opire(?:\.dev|-bot)?)\b",
    re.IGNORECASE,
)

CRYPTO_TOKEN_RE = re.compile(
    r"\b(?:rtc|usdc|usdt|eth|sol|btc|bnb|matic|avax|arb|dai|weth|wbtc|strk|"
    r"crypto|cryptocurrency|stablecoin|token\s+bounty|tokens?\s+reward|"
    r"erc-?20|spl\s+token|on-?chain|web3|blockchain|smart\s+contract|"
    r"solidity|soroban|rustchain|airdrop|memecoin|nft|defi|metamask|phantom\s+wallet)\b",
    re.IGNORECASE,
)

NON_PAYPAL_RE = re.compile(
    r"\b(?:stripe\s+only|swag\s+only|paid\s+in\s+(?:rtc|usdc|usdt|eth|sol|crypto|tokens?))\b",
    re.IGNORECASE,
)

BOUNTYHUB_MARKER_RE = re.compile(
    r"\b(?:bountyhub|bountyhub\.dev|bountyhub-bot)\b",
    re.IGNORECASE,
)

USD_REWARD_RE = re.compile(r"\$\s*([0-9]+(?:,[0-9]{3})*(?:\.[0-9]{1,2})?)")


def _parse_utc(ts: str) -> datetime | None:
    raw = (ts or "").strip()
    if not raw:
        return None
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def _extract_repo_name(issue: dict[str, Any]) -> str:
    repo = issue.get("repository")
    if isinstance(repo, dict):
        name = str(repo.get("nameWithOwner") or repo.get("full_name") or "").strip()
        if name:
            return name
    if isinstance(repo, str) and repo.strip():
        return repo.strip()
    url = str(issue.get("url") or "")
    m = re.search(r"github\.com/([^/]+/[^/]+)/issues/", url)
    return m.group(1) if m else ""


def _extract_label_names(issue: dict[str, Any]) -> list[str]:
    labels = issue.get("labels")
    if not isinstance(labels, list):
        return []
    out: list[str] = []
    for item in labels:
        if isinstance(item, dict) and item.get("name"):
            out.append(str(item["name"]))
        elif isinstance(item, str) and item.strip():
            out.append(item.strip())
    return out


def pr_references_issue(pr: dict[str, Any], issue_number: int) -> bool:
    """Return True if an open PR title or body explicitly references `#<issue_number>`."""
    text = f"{pr.get('title') or ''}\n{pr.get('body') or ''}"
    pattern = re.compile(
        rf"(?:#|issues/|fixes\s+#?|closes\s+#?|resolves\s+#?){int(issue_number)}\b",
        re.IGNORECASE,
    )
    return bool(pattern.search(text))


def evaluate_bounty_candidate(
    issue: dict[str, Any],
    repo_language: str,
    open_pr_count: int,
    *,
    bounty_comment: str = "",
    repo_archived: bool = False,
    now: datetime | None = None,
    max_age_hours: float = 12.0,
    max_comments: int = 2,
    max_open_prs: int = 0,
) -> tuple[bool, list[str], dict[str, Any]]:
    """Deterministically evaluate a single GitHub issue against strict F9 BountyHub rules."""
    ref_now = now or datetime.now(timezone.utc)
    if ref_now.tzinfo is None:
        ref_now = ref_now.replace(tzinfo=timezone.utc)

    repo_full = _extract_repo_name(issue)
    repo_low = repo_full.lower()
    owner_low = repo_low.split("/", 1)[0] if "/" in repo_low else ""
    raw_number = issue.get("number")
    try:
        if isinstance(raw_number, bool):
            raise ValueError("bool issue number")
        if isinstance(raw_number, float) and not math.isfinite(raw_number):
            raise ValueError("non-finite issue number")
        number = int(raw_number or 0)
    except (TypeError, ValueError, OverflowError):
        number = 0
    title = str(issue.get("title") or "").strip()
    body = str(issue.get("body") or "")
    labels = _extract_label_names(issue)
    state = str(issue.get("state") or "open").strip().lower()
    is_locked = bool(issue.get("isLocked", False))
    raw_comments = issue.get("commentsCount")
    try:
        if isinstance(raw_comments, bool):
            raise ValueError("bool commentsCount")
        if isinstance(raw_comments, dict) and "totalCount" in raw_comments:
            raw_total = raw_comments.get("totalCount")
            if isinstance(raw_total, bool):
                raise ValueError("bool commentsCount.totalCount")
            if isinstance(raw_total, float) and not math.isfinite(raw_total):
                raise ValueError("non-finite commentsCount.totalCount")
            comments_count = int(raw_total or 0)
        else:
            if isinstance(raw_comments, float) and not math.isfinite(raw_comments):
                raise ValueError("non-finite commentsCount")
            comments_count = int(raw_comments or 0)
    except (TypeError, ValueError, OverflowError):
        comments_count = int(max_comments) + 1
    created_at_str = str(issue.get("createdAt") or "").strip()
    created_dt = _parse_utc(created_at_str)
    age_hours = (
        round((ref_now - created_dt).total_seconds() / 3600.0, 2) if created_dt else -1.0
    )

    combined_text = "\n".join([repo_full, title, body, " ".join(labels), bounty_comment])
    reasons: list[str] = []

    if state != "open" or is_locked or repo_archived:
        reasons.append("not_open_or_locked")

    if repo_low in EXCLUDED_REPOS or owner_low in EXCLUDED_OWNERS or US_ONLY_RE.search(combined_text):
        reasons.append("excluded_hhs_us_only")

    if EXCLUDED_PLATFORM_RE.search(combined_text):
        reasons.append("excluded_algora_or_opire")

    if CRYPTO_TOKEN_RE.search(combined_text) or NON_PAYPAL_RE.search(combined_text):
        reasons.append("excluded_crypto_or_non_paypal")

    source_hint = str(issue.get("source") or "").strip().lower()
    if source_hint != "bountyhub" and not BOUNTYHUB_MARKER_RE.search(combined_text):
        reasons.append("not_bountyhub_paypal")

    try:
        max_age_val = float(max_age_hours)
    except (TypeError, ValueError, OverflowError):
        max_age_val = 0.0
    if (
        created_dt is None
        or not math.isfinite(max_age_val)
        or max_age_val <= 0
        or age_hours < 0
        or age_hours >= max_age_val
    ):
        reasons.append("older_than_12h")

    if comments_count > int(max_comments):
        reasons.append("too_many_comments")

    if open_pr_count < 0:
        reasons.append("pr_check_failed")
    elif open_pr_count > int(max_open_prs):
        reasons.append("has_open_prs")

    lang_norm = (repo_language or "").strip().lower()
    if lang_norm not in ALLOWED_LANGUAGES:
        reasons.append("unsupported_language")

    reward_usd: float | None = None
    for reward_src in (bounty_comment, " ".join(labels), title, body):
        for m in USD_REWARD_RE.finditer(reward_src or ""):
            try:
                val = float(m.group(1).replace(",", ""))
            except (ValueError, OverflowError):
                continue
            if math.isfinite(val) and 0 < val <= 1e9:
                reward_usd = val
                break
        if reward_usd is not None:
            break

    record = {
        "repository": repo_full,
        "number": number,
        "title": title,
        "url": str(issue.get("url") or ""),
        "language": repo_language or "",
        "age_hours": age_hours,
        "comments_count": comments_count,
        "open_pr_count": open_pr_count,
        "reward_usd": reward_usd,
        "created_at": created_at_str,
        "labels": labels,
        "platform": "bountyhub_paypal",
    }
    return len(reasons) == 0, reasons, record


class BountyScanner:
    """Read-only GitHub CLI scanner for strict <12h 0-PR PayPal BountyHub issues."""

    def __init__(
        self,
        gh_bin: str | None = None,
        *,
        max_age_hours: float = 12.0,
        max_comments: int = 2,
        max_open_prs: int = 0,
    ) -> None:
        self.gh_bin = (shutil.which("gh") or "") if gh_bin is None else gh_bin
        if isinstance(max_age_hours, bool) or not isinstance(max_age_hours, (int, float)):
            raise ValueError("max_age_hours must be a finite positive number")
        try:
            parsed_age = float(max_age_hours)
        except OverflowError as exc:
            raise ValueError("max_age_hours out of range") from exc
        if not math.isfinite(parsed_age) or parsed_age <= 0 or parsed_age > 87600:
            raise ValueError("max_age_hours must be a finite positive number (<= 87600)")
        self.max_age_hours = parsed_age
        self.max_comments = int(max_comments)
        self.max_open_prs = int(max_open_prs)

    @property
    def available(self) -> bool:
        return bool(self.gh_bin)

    def _run_gh_json(self, args: list[str], timeout: int = 30) -> tuple[bool, Any, str]:
        if not self.available:
            return False, None, "gh CLI not available"
        cmd = [self.gh_bin, *args]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            return False, None, f"{type(exc).__name__}: {exc}"
        if proc.returncode != 0:
            err = (proc.stderr or proc.stdout or f"gh exited {proc.returncode}").strip()
            return False, None, err[:240]
        raw = (proc.stdout or "").strip()
        if not raw:
            return True, [], ""
        try:
            return True, json.loads(raw), ""
        except (json.JSONDecodeError, ValueError, RecursionError) as exc:
            return False, None, f"invalid JSON from gh: {exc}"

    def _resolve_repo_meta(self, repo_full: str) -> tuple[str, bool]:
        ok, data, _ = self._run_gh_json(["api", f"repos/{repo_full}"])
        if not ok or not isinstance(data, dict):
            return "", False
        archived = bool(data.get("archived", False))
        lang = str(data.get("language") or "").strip()
        if lang:
            return lang, archived
        ok_langs, langs_data, _ = self._run_gh_json(["api", f"repos/{repo_full}/languages"])
        if ok_langs and isinstance(langs_data, dict) and langs_data:
            def _lang_bytes(val: Any) -> int:
                if isinstance(val, bool) or not isinstance(val, (int, float)):
                    return 0
                if isinstance(val, float) and not math.isfinite(val):
                    return 0
                try:
                    return int(val)
                except (TypeError, ValueError, OverflowError):
                    return 0

            top_lang = max(
                langs_data.items(),
                key=lambda kv: _lang_bytes(kv[1]),
            )[0]
            return str(top_lang), archived
        return "", archived

    def _count_referencing_open_prs(self, repo_full: str, issue_number: int) -> int:
        ok, data, _ = self._run_gh_json(
            [
                "search",
                "prs",
                "--repo",
                repo_full,
                "--state",
                "open",
                str(issue_number),
                "--limit",
                "10",
                "--json",
                "number,title,body,url,state",
            ]
        )
        if not ok or not isinstance(data, list):
            return -1  # Fail-closed so crowded issues never slip through on API errors
        return sum(1 for pr in data if isinstance(pr, dict) and pr_references_issue(pr, issue_number))

    def _fetch_bountyhub_comment(self, repo_full: str, issue_number: int) -> str:
        ok, data, _ = self._run_gh_json(
            ["api", f"repos/{repo_full}/issues/{issue_number}/comments"]
        )
        if not ok or not isinstance(data, list):
            return ""
        chunks: list[str] = []
        for item in data:
            if not isinstance(item, dict):
                continue
            user = item.get("user") if isinstance(item.get("user"), dict) else {}
            login = str(user.get("login") or "").lower()
            body = str(item.get("body") or "")
            if login == "bountyhub-bot" or "bountyhub" in body.lower():
                chunks.append(body)
        return "\n".join(chunks)

    def scan(self, *, limit: int = 20, now: datetime | None = None) -> dict[str, Any]:
        """Run strict read-only BountyHub scan; degrades gracefully offline with exit-0 JSON."""
        ref_now = now or datetime.now(timezone.utc)
        if ref_now.tzinfo is None:
            ref_now = ref_now.replace(tzinfo=timezone.utc)

        base_filters = {
            "max_age_hours": self.max_age_hours,
            "max_comments": self.max_comments,
            "max_open_prs": self.max_open_prs,
            "languages": sorted(ALLOWED_LANGUAGES),
            "platform": "bountyhub_paypal",
            "excluded": ["hhs_us_only", "algora", "opire", "crypto_tokens"],
        }

        if not self.available:
            return {
                "ok": True,
                "available": False,
                "degraded": True,
                "reason": "gh CLI not available",
                "scanned_at": ref_now.isoformat(timespec="seconds"),
                "filters": base_filters,
                "scanned_count": 0,
                "eligible_count": 0,
                "excluded_count": 0,
                "opportunities": [],
                "excluded_summary": {},
            }

        cutoff = (ref_now - timedelta(hours=self.max_age_hours)).strftime("%Y-%m-%dT%H:%M:%SZ")
        ok, issues, err = self._run_gh_json(
            [
                "search",
                "issues",
                "--state",
                "open",
                "--commenter",
                "bountyhub-bot",
                "--created",
                f">={cutoff}",
                "--sort",
                "created",
                "--order",
                "desc",
                "--limit",
                str(limit),
                "--json",
                "repository,number,title,url,body,commentsCount,createdAt,updatedAt,labels,author,assignees,state,isLocked",
            ]
        )
        if not ok or not isinstance(issues, list):
            return {
                "ok": True,
                "available": False,
                "degraded": True,
                "reason": err or "gh search issues failed",
                "scanned_at": ref_now.isoformat(timespec="seconds"),
                "filters": base_filters,
                "scanned_count": 0,
                "eligible_count": 0,
                "excluded_count": 0,
                "opportunities": [],
                "excluded_summary": {},
            }

        opportunities: list[dict[str, Any]] = []
        excluded_summary: dict[str, int] = {}
        repo_cache: dict[str, tuple[str, bool]] = {}

        for issue in issues:
            if not isinstance(issue, dict):
                continue
            repo_full = _extract_repo_name(issue)
            raw_num = issue.get("number")
            try:
                if isinstance(raw_num, bool):
                    raise ValueError("bool issue number")
                if isinstance(raw_num, float) and not math.isfinite(raw_num):
                    raise ValueError("non-finite issue number")
                issue_num = int(raw_num or 0)
            except (TypeError, ValueError, OverflowError):
                issue_num = 0

            # Fast pre-check before making per-issue API calls
            if not repo_full or issue_num <= 0:
                excluded_summary["invalid_issue"] = excluded_summary.get("invalid_issue", 0) + 1
                continue

            if repo_full not in repo_cache:
                repo_cache[repo_full] = self._resolve_repo_meta(repo_full)
            repo_lang, repo_archived = repo_cache[repo_full]

            open_prs = self._count_referencing_open_prs(repo_full, issue_num)
            bounty_comment = self._fetch_bountyhub_comment(repo_full, issue_num)

            # Issues come strictly from `--commenter bountyhub-bot`, so tag source on a shallow copy
            candidate_issue = dict(issue)
            if not candidate_issue.get("source"):
                candidate_issue["source"] = "bountyhub"

            eligible, reasons, record = evaluate_bounty_candidate(
                candidate_issue,
                repo_language=repo_lang,
                open_pr_count=open_prs,
                bounty_comment=bounty_comment,
                repo_archived=repo_archived,
                now=ref_now,
                max_age_hours=self.max_age_hours,
                max_comments=self.max_comments,
                max_open_prs=self.max_open_prs,
            )
            if eligible:
                opportunities.append(record)
            else:
                for reason in reasons:
                    excluded_summary[reason] = excluded_summary.get(reason, 0) + 1

        scanned_count = len([i for i in issues if isinstance(i, dict)])
        return {
            "ok": True,
            "available": True,
            "degraded": False,
            "reason": "",
            "scanned_at": ref_now.isoformat(timespec="seconds"),
            "filters": base_filters,
            "scanned_count": scanned_count,
            "eligible_count": len(opportunities),
            "excluded_count": scanned_count - len(opportunities),
            "opportunities": opportunities,
            "excluded_summary": excluded_summary,
        }
