"""Shared opaque-box E2E test harness for Agent Income Studio (100% Python stdlib + node --check).

Provides:
- Canonical catalog & guardrail constants from PROJECT.md §1 & ORIGINAL_REQUEST.md.
- ``IsolatedStudioEnv`` with per-test temp directories, ``.env`` leak prevention,
  and safety-tripwired ``fake_bin/{gmail,gdrive,gh}`` shims (plus removal of
  ``/opt/antigravity/bin`` from ``PATH`` so live authenticated CLIs can NEVER execute).
- CLI runner & requirement-tagged JSON parser.
- Ephemeral servers: ``LoopbackHTTPStub``, ``StaticSiteServer``, ``DashboardServerProcess``.
- Opaque-box validators for HTML, JS (``node --check``), relative links, PNG binary headers,
  VietQR URLs, release ZIPs + ``manifest.json`` SHA256s, and repo non-mutation snapshots.
"""

from __future__ import annotations

import contextlib
import functools
import hashlib
import html.parser
import http.server
import importlib
import json
import os
import posixpath
import re
import shutil
import socket
import stat
import struct
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import zipfile
import zlib
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# Canonical Constants (PROJECT.md §1 & ORIGINAL_REQUEST.md)
# ---------------------------------------------------------------------------

REPO_ROOT = Path(__file__).resolve().parent.parent.parent

DEFAULT_VND_PER_USD = 25850.0
GOAL_USD = 100.0
GOAL_DEADLINE = "2026-12-05"

DEFAULT_BANK_ID = "MB"
DEFAULT_ACCOUNT_NO = "0343814123"
DEFAULT_ZALO = "0343814123"
DEFAULT_EMAIL = "baviet0502@gmail.com"
DEFAULT_SITE_BASE_URL = "https://baviet0501-cyber.github.io/agent-income-studio/"

FORBIDDEN_UNVERIFIED_HOLDER_NAMES: tuple[str, ...] = (
    "nguyen duy",
    "viet pham",
    "pham viet",
    "duy nguyen",
)

DEAD_HREFS: tuple[str, ...] = (
    "",
    "#",
    "none",
    "null",
    "undefined",
    "javascript:void(0)",
    "javascript:;",
)


def is_dead_href(href: str | None) -> bool:
    """Return True if an anchor href is empty, bare '#', placeholder, or any javascript:* pseudo-URL."""
    norm = (href or "").strip().lower()
    if norm in DEAD_HREFS:
        return True
    compact = re.sub(r"[\s\x00-\x1f]+", "", norm)
    return compact.startswith("javascript:")


SUPPORTED_GEMINI_MODEL_RE = re.compile(
    r"^gemini-(2\.[05]|3(\.0)?)-(flash|pro)(-[a-z0-9.]+)*$"
)


def normalize_ascii_lower(text: str) -> str:
    """Fold Unicode diacritics (NFKD + Vietnamese đ/Đ) and lowercase for guardrail matching."""
    folded = text.replace("đ", "d").replace("Đ", "D")
    nfkd = unicodedata.normalize("NFKD", folded)
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch)).lower()


def contains_forbidden_holder_name(text: str) -> str | None:
    """Return the first forbidden unverified MB Bank holder name found (diacritic-insensitive), else None."""
    norm = normalize_ascii_lower(text)
    for bad in FORBIDDEN_UNVERIFIED_HOLDER_NAMES:
        if bad in norm:
            return bad
    return None

CANONICAL_OFFERS: dict[str, dict[str, Any]] = {
    "billcraft-pro": {
        "name": "BillCraft Pro v2.0",
        "price_vnd": 99000,
        "approx_usd": 3.83,
        "memo": "AIS BILLCRAFT",
        "deposit_vnd": None,
        "release_zip": "billcraft-pro-release.zip",
    },
    "freelance-scope-shield-kit": {
        "name": "Freelance Scope Shield Pro",
        "price_vnd": 99000,
        "approx_usd": 3.83,
        "memo": "AIS SCOPESHIELD",
        "deposit_vnd": None,
        "release_zip": "freelance-scope-shield-kit-release.zip",
    },
    "smallshop-profit-margin-calc": {
        "name": "ShopMargin & HKD Tax Pro 2026",
        "price_vnd": 99000,
        "approx_usd": 3.83,
        "memo": "AIS SHOPMARGIN",
        "deposit_vnd": None,
        "release_zip": "smallshop-profit-margin-calc-release.zip",
    },
    "combo-tong-ket-2026": {
        "name": "Combo Tổng Kết 2026 & Tết 2027",
        "price_vnd": 249000,
        "approx_usd": 9.63,
        "memo": "AIS COMBO2026",
        "deposit_vnd": None,
        "release_zip": "combo-tong-ket-2026-release.zip",
    },
    "setup-may-do-24h": {
        "name": "Gói Setup May Đo 24h (Standard)",
        "price_vnd": 590000,
        "approx_usd": 22.82,
        "memo": "AIS SETUP590",
        "deposit_vnd": 295000,
        "release_zip": None,
    },
    "setup-automation-24h": {
        "name": "Gói Setup Full Automation 24h (Pro)",
        "price_vnd": 890000,
        "approx_usd": 34.43,
        "memo": "AIS SETUP890",
        "deposit_vnd": 445000,
        "release_zip": None,
    },
}

DOWNLOADABLE_SLUGS: tuple[str, ...] = (
    "billcraft-pro",
    "freelance-scope-shield-kit",
    "smallshop-profit-margin-calc",
    "combo-tong-ket-2026",
)

LEGACY_MEMO_MAP: dict[str, str] = {
    "BILLCRAFT": "billcraft-pro",
    "SCOPESHIE": "freelance-scope-shield-kit",
    "SCOPE": "freelance-scope-shield-kit",
    "SHOPMARGIN": "smallshop-profit-margin-calc",
    "SMALLSHOP": "smallshop-profit-margin-calc",
}

REQUIRED_STOREFRONT_FILES: tuple[str, ...] = (
    "index.html",
    "tools/shopee-hkd-2026.html",
    "tools/billcraft-lite.html",
    "tools/scope-estimator.html",
    "og-preview.png",
    "favicon.svg",
    "robots.txt",
    "sitemap.xml",
    ".nojekyll",
)

# Exhaustive list of secret / optional env keys forced to "" in clean_env() to block .env leaks.
SECRET_AND_OPTIONAL_ENV_KEYS: tuple[str, ...] = (
    "GEMINI_API_KEY",
    "GEMINI_MODEL",
    "OPENAI_API_KEY",
    "OPENAI_BASE_URL",
    "OPENAI_MODEL",
    "AIS_LLM_PROVIDER",
    "TELEGRAM_BOT_TOKEN",
    "TELEGRAM_CHAT_ID",
    "KOFI_VERIFICATION_TOKEN",
    "PAYHIP_WEBHOOK_SECRET",
    "PAYHIP_API_KEY",
    "SEPAY_API_KEY",
    "SEPAY_WEBHOOK_SECRET",
    "SEPAY_WEBHOOK_TOKEN",
    "AIS_DASHBOARD_TOKEN",
    "DASHBOARD_TOKEN",
    "VIETQR_ACCOUNT_NAME",
    "VIETQR_BANK_ID",
    "VIETQR_ACCOUNT_NO",
    "OWNER_ZALO",
    "OWNER_EMAIL",
    "OWNER_CONTACT",
    "PAYHIP_STORE_URL",
    "PAYHIP_URL",
    "KOFI_PAGE_URL",
    "KOFI_URL",
    "KOFI_PRODUCT_URL",
    "SITE_BASE_URL",
    "AIS_VND_PER_USD",
    "AIS_REVENUE_GOAL_USD",
    "AIS_GOAL_DEADLINE",
    "AIS_PRIMARY_CHANNEL",
    "AIS_MAX_RUNS_PER_DAY",
    "AIS_MAX_LLM_CALLS_PER_RUN",
    "AIS_CYCLE_INTERVAL_SECONDS",
    "AIS_DASHBOARD_HOST",
    "AIS_DASHBOARD_PORT",
    "AIS_GITHUB_REPO",
    "AIS_LIVE_SIGNALS",
    "GOOGLE_DRIVE_FOLDER_ID",
    "GDRIVE_FOLDER_ID",
    "GITHUB_TOKEN",
    "GH_TOKEN",
)


# ---------------------------------------------------------------------------
# Fake CLI Shims (Safety Tripwire against live gmail / gdrive / gh)
# ---------------------------------------------------------------------------

_FAKE_GMAIL_SHIM = """#!{python}
import json, os, sys

log_path = os.environ.get("AIS_FAKE_BIN_LOG", "")
argv = sys.argv[1:]
if log_path:
    with open(log_path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({{"bin": "gmail", "argv": argv}}) + "\\n")

# Extract positional command tokens (skip values of value-taking flags)
_val_flags = {{"--to", "--cc", "--bcc", "--subject", "--body", "--query", "--max", "--format", "--output", "--attach", "--label", "-q"}}
positional = []
_skip_next = False
for _tok in argv:
    if _skip_next:
        _skip_next = False
        continue
    _low = _tok.lower()
    if _low in _val_flags:
        _skip_next = True
        continue
    if _low.startswith("-"):
        continue
    positional.append(_low)

# Hard tripwire: live or automated send/reply/forward/delete/trash is FORBIDDEN in E2E (mutate OR bare)
_forbidden_verbs = {{
    "send", "send-draft", "send-with-attachment",
    "reply", "reply-all", "forward",
    "delete", "delete-draft", "delete-label", "delete-reaction", "trash",
}}
if any(tok in _forbidden_verbs for tok in positional):
    sys.stderr.write(f"TRIPWIRE_BLOCKED: gmail forbidden action {{argv!r}} is forbidden in E2E\\n")
    sys.exit(99)

if os.environ.get("FAKE_GMAIL_EXIT_CODE"):
    rc = int(os.environ["FAKE_GMAIL_EXIT_CODE"])
    if rc != 0:
        sys.stderr.write(os.environ.get("FAKE_GMAIL_STDERR", "fake gmail error") + "\\n")
        sys.exit(rc)

if "readonly" in positional and "search" in positional:
    sys.stdout.write(os.environ.get("FAKE_GMAIL_SEARCH_JSON", "[]"))
    sys.exit(0)

if "readonly" in positional and "read" in positional:
    raw_map = os.environ.get("FAKE_GMAIL_GET_MAP_JSON", "")
    if "--max" not in argv and raw_map:
        mapping = json.loads(raw_map)
        for arg in argv:
            if arg in mapping:
                sys.stdout.write(json.dumps(mapping[arg]))
                sys.exit(0)
    sys.stdout.write(os.environ.get("FAKE_GMAIL_SEARCH_JSON", "[]"))
    sys.exit(0)

if "readonly" in positional and "get" in positional:
    raw_map = os.environ.get("FAKE_GMAIL_GET_MAP_JSON", "")
    if raw_map:
        mapping = json.loads(raw_map)
        for arg in argv:
            if arg in mapping:
                sys.stdout.write(json.dumps(mapping[arg]))
                sys.exit(0)
    sys.stdout.write(os.environ.get("FAKE_GMAIL_GET_JSON", "{{}}"))
    sys.exit(0)

if "mutate" in positional and "create-draft" in positional:
    sys.stdout.write(json.dumps({{"id": "fake-draft-001", "status": "draft_created"}}))
    sys.exit(0)

sys.stdout.write(json.dumps({{"ok": True, "argv": argv}}))
sys.exit(0)
"""

_FAKE_GDRIVE_SHIM = """#!{python}
import json, os, sys

log_path = os.environ.get("AIS_FAKE_BIN_LOG", "")
argv = sys.argv[1:]
if log_path:
    with open(log_path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({{"bin": "gdrive", "argv": argv}}) + "\\n")

_lower_tokens = [a.lower() for a in argv]
_mutating_tokens = {{
    "mutate", "upload", "delete", "share", "permissions",
    "update", "create", "move", "copy", "rename",
}}
if os.environ.get("FAKE_GDRIVE_ALLOW_MUTATE") != "1":
    if any(tok in _mutating_tokens for tok in _lower_tokens):
        sys.stderr.write(f"TRIPWIRE_BLOCKED: gdrive mutating command {{argv!r}} is forbidden in E2E\\n")
        sys.exit(99)

if os.environ.get("FAKE_GDRIVE_FAIL") == "1":
    sys.stderr.write("fake gdrive failure\\n")
    sys.exit(1)

if "mutate" in _lower_tokens and any(t in _lower_tokens for t in ("upload", "update")):
    sys.stdout.write(json.dumps({{"id": "fake-drive-file-001", "status": "uploaded"}}))
    sys.exit(0)

sys.stdout.write(json.dumps({{"files": [], "argv": argv}}))
sys.exit(0)
"""

_FAKE_GH_SHIM = """#!{python}
import json, os, re, sys

log_path = os.environ.get("AIS_FAKE_BIN_LOG", "")
argv = sys.argv[1:]
if log_path:
    with open(log_path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({{"bin": "gh", "argv": argv}}) + "\\n")

# Hard tripwire: scan ALL argv tokens regardless of leading flags (e.g. --repo a/b release create)
_mutating_methods = {{"POST", "PUT", "PATCH", "DELETE"}}
_val_flags = {{
    "-r", "--repo", "--hostname", "--jq", "--template", "--limit", "--state",
    "--commenter", "--created", "--sort", "--order", "--json", "-h", "--header",
    "-q", "-t", "-l",
}}
positional = []
_skip_next = False
_is_api = any(a.lower() == "api" for a in argv)

for idx, tok in enumerate(argv):
    low = tok.lower()
    up = tok.upper()
    # Check gh api mutating flags anywhere in argv
    if _is_api:
        if low in ("-x", "--method") and idx + 1 < len(argv):
            if argv[idx + 1].upper() in _mutating_methods:
                sys.stderr.write("TRIPWIRE_BLOCKED: mutating gh api -X/--method is forbidden in E2E\\n")
                sys.exit(99)
        if up.startswith("-X") and len(up) > 2 and up[2:].lstrip("=") in _mutating_methods:
            sys.stderr.write(f"TRIPWIRE_BLOCKED: mutating gh api {{tok}} is forbidden in E2E\\n")
            sys.exit(99)
        if low.startswith("--method=") and low.split("=", 1)[1].upper() in _mutating_methods:
            sys.stderr.write(f"TRIPWIRE_BLOCKED: mutating gh api {{tok}} is forbidden in E2E\\n")
            sys.exit(99)
        if (
            tok in ("-f", "-F", "--field", "--raw-field", "--input")
            or tok.startswith(("--field=", "--raw-field=", "--input="))
            or (len(tok) > 2 and tok[:2] in ("-f", "-F"))
        ):
            sys.stderr.write(f"TRIPWIRE_BLOCKED: mutating gh api payload flag {{tok}} is forbidden in E2E\\n")
            sys.exit(99)

    if _skip_next:
        _skip_next = False
        continue
    if low in _val_flags or low in ("-x", "--method"):
        _skip_next = True
        continue
    if tok.startswith("-"):
        continue
    positional.append(low)

_mutating_verbs = {{
    "create", "edit", "delete", "merge", "close", "reopen",
    "comment", "review", "fork", "push", "upload",
}}
_mutating_pairs = {{
    ("workflow", "run"),
    ("workflow", "enable"),
    ("workflow", "disable"),
    ("secret", "set"),
    ("secret", "remove"),
    ("variable", "set"),
    ("variable", "remove"),
    ("config", "set"),
    ("ssh-key", "add"),
    ("gpg-key", "add"),
    ("repo", "archive"),
    ("repo", "unarchive"),
    ("repo", "rename"),
    ("run", "cancel"),
    ("run", "rerun"),
    ("auth", "login"),
    ("auth", "logout"),
}}
_pos_set = set(positional)
if any(tok in _mutating_verbs for tok in positional) or any(
    a in _pos_set and b in _pos_set for a, b in _mutating_pairs
):
    sys.stderr.write(f"TRIPWIRE_BLOCKED: mutating gh command {{argv!r}} is forbidden in E2E\\n")
    sys.exit(99)

exit_code = int(os.environ.get("FAKE_GH_EXIT_CODE", "0") or "0")
if exit_code != 0:
    sys.stderr.write(os.environ.get("FAKE_GH_STDERR", "gh offline error") + "\\n")
    sys.exit(exit_code)

raw_json = os.environ.get("FAKE_GH_JSON", "[]")
try:
    issues_data = json.loads(raw_json)
except Exception:
    issues_data = []
issues_list = issues_data if isinstance(issues_data, list) else []

def _issue_repo(it):
    repo = it.get("repository")
    if isinstance(repo, dict):
        return str(repo.get("nameWithOwner") or repo.get("full_name") or "").strip()
    if isinstance(repo, str):
        return repo.strip()
    m = re.search(r"github\\.com/([^/]+/[^/]+)/issues/", str(it.get("url") or ""))
    return m.group(1) if m else ""

def _issue_lang(it):
    repo = it.get("repository")
    if isinstance(repo, dict):
        pl = repo.get("primaryLanguage")
        if isinstance(pl, dict) and pl.get("name"):
            return str(pl["name"])
        if repo.get("language"):
            return str(repo["language"])
    return str(it.get("language") or "")

# Subcommand 1: gh search issues ...
if "search" in positional and "issues" in positional:
    sys.stdout.write(raw_json)
    sys.exit(0)

# Subcommand 2: gh search prs ...
if "search" in positional and "prs" in positional:
    repo_filter = ""
    for i, a in enumerate(argv):
        if a in ("--repo", "-R") and i + 1 < len(argv):
            repo_filter = argv[i + 1].strip().lower()
    issue_num = None
    for tok in positional:
        if tok.isdigit():
            issue_num = int(tok)
            break
    matched_prs = []
    for it in issues_list:
        if not isinstance(it, dict):
            continue
        if repo_filter and _issue_repo(it).lower() != repo_filter:
            continue
        if issue_num is not None and int(it.get("number") or 0) != issue_num:
            continue
        num = int(it.get("number") or 0)
        prs = it.get("pullRequests")
        linked = it.get("linkedPullRequests")
        if isinstance(prs, list) and prs:
            for pr in prs:
                if isinstance(pr, dict):
                    pr_obj = dict(pr)
                    title = str(pr_obj.get("title") or "")
                    body = str(pr_obj.get("body") or "")
                    if f"#{{num}}" not in title and f"#{{num}}" not in body:
                        pr_obj["title"] = (title + f" Fixes #{{num}}").strip()
                    pr_obj.setdefault("state", "open")
                    matched_prs.append(pr_obj)
        elif isinstance(linked, list) and linked:
            for idx_p, pr in enumerate(linked, 1):
                pr_obj = dict(pr) if isinstance(pr, dict) else {{"number": 800 + idx_p}}
                pr_obj.setdefault("title", f"Fixes #{{num}}")
                pr_obj.setdefault("body", f"Closes #{{num}}")
                pr_obj.setdefault("state", "open")
                matched_prs.append(pr_obj)
        elif isinstance(linked, int) and linked > 0:
            for idx_p in range(linked):
                matched_prs.append({{"number": 900 + idx_p, "title": f"Fixes #{{num}}", "body": f"Closes #{{num}}", "state": "open"}})
    sys.stdout.write(json.dumps(matched_prs))
    sys.exit(0)

# Subcommand 3: gh api ...
if "api" in positional:
    api_idx = positional.index("api")
    endpoint = positional[api_idx + 1].lstrip("/") if api_idx + 1 < len(positional) else ""
    # 3a. repos/<owner>/<repo>/issues/<n>/comments
    m_cmt = re.match(r"^repos/([^/]+/[^/]+)/issues/(\\d+)/comments$", endpoint)
    if m_cmt:
        ep_repo, ep_num = m_cmt.group(1).lower(), int(m_cmt.group(2))
        comments_out = []
        for it in issues_list:
            if isinstance(it, dict) and _issue_repo(it).lower() == ep_repo and int(it.get("number") or 0) == ep_num:
                raw_cmts = it.get("comments")
                if isinstance(raw_cmts, list):
                    comments_out = raw_cmts
                break
        sys.stdout.write(json.dumps(comments_out))
        sys.exit(0)
    # 3b. repos/<owner>/<repo>/languages
    m_langs = re.match(r"^repos/([^/]+/[^/]+)/languages$", endpoint)
    if m_langs:
        ep_repo = m_langs.group(1).lower()
        lang_val = ""
        for it in issues_list:
            if isinstance(it, dict) and _issue_repo(it).lower() == ep_repo:
                lang_val = _issue_lang(it)
                if lang_val:
                    break
        sys.stdout.write(json.dumps({{lang_val: 10000}} if lang_val else {{}}))
        sys.exit(0)
    # 3c. repos/<owner>/<repo>
    m_repo = re.match(r"^repos/([^/]+/[^/]+)$", endpoint)
    if m_repo:
        ep_repo = m_repo.group(1).lower()
        lang_val = ""
        archived = False
        full_name = m_repo.group(1)
        for it in issues_list:
            if isinstance(it, dict) and _issue_repo(it).lower() == ep_repo:
                full_name = _issue_repo(it) or full_name
                lang_val = _issue_lang(it)
                repo_obj = it.get("repository")
                if isinstance(repo_obj, dict):
                    archived = bool(repo_obj.get("archived", False))
                break
        sys.stdout.write(json.dumps({{"full_name": full_name, "language": lang_val, "archived": archived}}))
        sys.exit(0)

sys.stdout.write(raw_json)
sys.exit(0)
"""


_SAFE_HOST_UTILS: tuple[str, ...] = (
    "python3",
    "python",
    "node",
    "git",
    "sh",
    "bash",
    "env",
    "dirname",
    "basename",
    "cat",
    "ls",
    "head",
    "tail",
    "grep",
    "sed",
    "awk",
    "tr",
    "cut",
    "sort",
    "uniq",
    "wc",
    "mktemp",
    "rm",
    "cp",
    "mv",
    "mkdir",
    "chmod",
    "true",
    "false",
    "uname",
    "which",
)

_BLOCKED_LIVE_BINS: frozenset[str] = frozenset({"gmail", "gdrive", "gh"})


def _strip_live_plugin_bins(path_str: str) -> str:
    """Remove /opt/antigravity/bin from PATH so live authenticated CLIs can NEVER run."""
    parts = [
        p
        for p in path_str.split(os.pathsep)
        if p and os.path.normpath(p) != "/opt/antigravity/bin"
    ]
    return os.pathsep.join(parts)


class IsolatedStudioEnv:
    """Per-test sandbox with isolated data/dist/docs/home, ``.env`` leak blocking, and sanitized PATH."""

    def __init__(self, prefix: str = "ais_e2e_") -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix=prefix)
        self.root = Path(self._tmp.name)
        self.data_dir = self.root / "data"
        self.dist_dir = self.root / "dist"
        self.docs_dir = self.root / "docs"
        self.home_dir = self.root / "home"
        self.db_path = self.data_dir / "studio.db"
        self.fake_bin = self.root / "fake_bin"
        self.safe_bin = self.root / "safe_bin"
        self.calls_log = self.root / "calls.jsonl"

        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.dist_dir.mkdir(parents=True, exist_ok=True)
        self.docs_dir.mkdir(parents=True, exist_ok=True)
        self.home_dir.mkdir(parents=True, exist_ok=True)
        self.fake_bin.mkdir(parents=True, exist_ok=True)
        self.safe_bin.mkdir(parents=True, exist_ok=True)
        self._install_shims()
        self._populate_safe_bin()

    def _install_shims(self) -> None:
        py = sys.executable
        for name, template in (
            ("gmail", _FAKE_GMAIL_SHIM),
            ("gdrive", _FAKE_GDRIVE_SHIM),
            ("gh", _FAKE_GH_SHIM),
        ):
            shim_path = self.fake_bin / name
            shim_path.write_text(template.format(python=py), encoding="utf-8")
            shim_path.chmod(shim_path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    def _populate_safe_bin(self) -> None:
        """Symlink ONLY safe non-plugin host utilities so /usr/bin/gh & /opt/antigravity/bin/* are unreachable."""
        host_path = _strip_live_plugin_bins(
            os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin")
        )
        util_names = list(_SAFE_HOST_UTILS)
        py_name = Path(sys.executable).name
        if py_name and py_name not in util_names and py_name not in _BLOCKED_LIVE_BINS:
            util_names.append(py_name)
        for name in util_names:
            if name in _BLOCKED_LIVE_BINS:
                continue
            target = shutil.which(name, path=host_path)
            if not target:
                continue
            resolved = os.path.normpath(target)
            if resolved.startswith("/opt/antigravity/bin"):
                continue
            dst = self.safe_bin / name
            if not dst.exists():
                try:
                    dst.symlink_to(resolved)
                except OSError:
                    pass

    def clean_env(
        self,
        overrides: dict[str, str] | None = None,
        *,
        include_fake_bin: bool = True,
        exclude_bins: tuple[str, ...] = (),
        omit_keys: tuple[str, ...] = (),
    ) -> dict[str, str]:
        """Build an isolated env dict blocking ``.env`` secrets, host ~/.config/gh, and live plugin CLIs."""
        env: dict[str, str] = {}
        for k in ("LANG", "LC_ALL", "TMPDIR", "USER", "SYSTEMROOT"):
            if k in os.environ:
                env[k] = os.environ[k]
        env["HOME"] = str(self.home_dir)
        env["GH_CONFIG_DIR"] = ""

        if include_fake_bin:
            if exclude_bins:
                sub_bin = self.root / f"fake_bin_no_{'_'.join(sorted(exclude_bins))}"
                sub_bin.mkdir(exist_ok=True)
                for name in ("gmail", "gdrive", "gh"):
                    if name not in exclude_bins:
                        dst = sub_bin / name
                        if not dst.exists():
                            shutil.copy2(self.fake_bin / name, dst)
                env["PATH"] = f"{sub_bin}{os.pathsep}{self.safe_bin}"
            else:
                env["PATH"] = f"{self.fake_bin}{os.pathsep}{self.safe_bin}"
        else:
            env["PATH"] = str(self.safe_bin)

        # Explicitly set every secret & optional key to "" so .env cannot leak into Settings.load()
        for key in SECRET_AND_OPTIONAL_ENV_KEYS:
            if key not in omit_keys:
                env[key] = ""

        # Disable live external HTTP signal probes by default in offline E2E runs
        if "AIS_LIVE_SIGNALS" not in omit_keys:
            env["AIS_LIVE_SIGNALS"] = "0"

        env["AIS_DATA_DIR"] = str(self.data_dir)
        env["AIS_OUTPUT_DIR"] = str(self.dist_dir)
        env["AIS_DB_PATH"] = str(self.db_path)
        env["AIS_FAKE_BIN_LOG"] = str(self.calls_log)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env["PYTHONUTF8"] = "1"
        env["PYTHONPATH"] = str(REPO_ROOT)

        if overrides:
            for k, v in overrides.items():
                if v is None:
                    env.pop(k, None)
                else:
                    env[k] = str(v)
        return env

    def read_cli_calls(self) -> list[dict[str, Any]]:
        if not self.calls_log.exists():
            return []
        out: list[dict[str, Any]] = []
        for line in self.calls_log.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                out.append(json.loads(line))
        return out

    def clear_cli_calls(self) -> None:
        if self.calls_log.exists():
            self.calls_log.unlink()

    def run_cli(
        self,
        args: list[str],
        env_overrides: dict[str, str] | None = None,
        *,
        timeout: int = 30,
        include_fake_bin: bool = True,
        exclude_bins: tuple[str, ...] = (),
        omit_keys: tuple[str, ...] = (),
        script: Path | None = None,
    ) -> subprocess.CompletedProcess[str]:
        target = script or (REPO_ROOT / "main.py")
        env = self.clean_env(
            overrides=env_overrides,
            include_fake_bin=include_fake_bin,
            exclude_bins=exclude_bins,
            omit_keys=omit_keys,
        )
        return subprocess.run(
            [sys.executable, str(target), *args],
            cwd=str(REPO_ROOT),
            env=env,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )

    def cleanup(self) -> None:
        self._tmp.cleanup()

    def __enter__(self) -> "IsolatedStudioEnv":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.cleanup()


# ---------------------------------------------------------------------------
# Process / Env / Contract Helpers
# ---------------------------------------------------------------------------


@contextlib.contextmanager
def env_override_context(env_map: dict[str, str]):
    """Temporarily replace ``os.environ`` keys for in-process contract calls."""
    saved = dict(os.environ)
    try:
        os.environ.clear()
        os.environ.update(env_map)
        yield
    finally:
        os.environ.clear()
        os.environ.update(saved)


def run_cli(
    args: list[str],
    env: dict[str, str] | None = None,
    timeout: int = 30,
    script: Path | None = None,
) -> subprocess.CompletedProcess[str]:
    target = script or (REPO_ROOT / "main.py")
    return subprocess.run(
        [sys.executable, str(target), *args],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def parse_json_stdout(proc: subprocess.CompletedProcess[str], context: str = "") -> Any:
    """Parse JSON from CLI stdout, raising a crisp requirement-tagged AssertionError."""
    raw = (proc.stdout or "").strip()
    if proc.returncode != 0:
        raise AssertionError(
            f"{context} CLI exited with code {proc.returncode}.\n"
            f"cmd={proc.args}\n"
            f"stdout={(raw[:500])}\n"
            f"stderr={(proc.stderr or '')[:500]}"
        )
    if not raw:
        raise AssertionError(
            f"{context} CLI returned empty stdout (expected JSON).\n"
            f"cmd={proc.args}\nstderr={(proc.stderr or '')[:500]}"
        )
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise AssertionError(
            f"{context} CLI stdout is not valid JSON: {exc}\n"
            f"cmd={proc.args}\nstdout={raw[:500]}\nstderr={(proc.stderr or '')[:300]}"
        ) from exc


def assert_file_exists(path: Path, req_tag: str) -> Path:
    if not path.exists():
        raise AssertionError(f"{req_tag} Required file/path missing: {path}")
    return path


def import_contract_symbol(module_name: str, attr_name: str, req_tag: str) -> Any:
    """Import a contracted public symbol, converting ImportError/AttributeError to AssertionError."""
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))
    try:
        mod = importlib.import_module(module_name)
    except Exception as exc:
        raise AssertionError(
            f"{req_tag} Cannot import contracted module {module_name!r}: {type(exc).__name__}: {exc}"
        ) from exc
    if not hasattr(mod, attr_name):
        raise AssertionError(
            f"{req_tag} Module {module_name!r} does not expose contracted symbol {attr_name!r}"
        )
    return getattr(mod, attr_name)


def extract_status_metrics(payload: dict[str, Any]) -> dict[str, Any]:
    """Opaque-box extractor normalizing top-level or nested ``revenue`` status JSON fields."""
    if not isinstance(payload, dict):
        raise AssertionError(f"Expected JSON object from status endpoint, got {type(payload).__name__}")
    rev = payload.get("revenue") if isinstance(payload.get("revenue"), dict) else {}

    def _pick(*keys: str, default: Any = None) -> Any:
        for k in keys:
            if k in rev and rev[k] is not None:
                return rev[k]
            if k in payload and payload[k] is not None:
                return payload[k]
        return default

    verified_usd = _pick("verified_usd", "verified_revenue_usd", "verified_total_usd")
    unverified_usd = _pick(
        "unverified_usd", "unverified_revenue_usd", "manual_usd", "unverified_total_usd"
    )
    total_usd = _pick("total_usd", "total_revenue_usd")
    if unverified_usd is None and verified_usd is not None and total_usd is not None:
        unverified_usd = round(float(total_usd) - float(verified_usd), 4)

    goal_usd = _pick("goal_usd", "revenue_goal_usd", "target_usd")
    goal_reached = _pick("goal_reached", "verified_goal_reached", "completed", "is_goal_reached")
    deadline = _pick("deadline", "goal_deadline", "sprint_deadline")
    days_remaining = _pick("days_remaining", "days_left")
    pending_approvals = _pick("pending_approvals", "pending_approval_count")
    hypotheses = _pick("active_hypotheses", "hypotheses")

    return {
        "verified_usd": float(verified_usd) if verified_usd is not None else None,
        "unverified_usd": float(unverified_usd) if unverified_usd is not None else None,
        "total_usd": float(total_usd) if total_usd is not None else None,
        "goal_usd": float(goal_usd) if goal_usd is not None else None,
        "goal_reached": bool(goal_reached) if goal_reached is not None else None,
        "deadline": str(deadline) if deadline is not None else None,
        "days_remaining": int(days_remaining) if days_remaining is not None else None,
        "pending_approvals": pending_approvals,
        "hypotheses": hypotheses,
        "raw": payload,
    }


def payhip_signature(secret: str) -> str:
    """Official Payhip webhook signature = SHA256(API key / webhook secret)."""
    return hashlib.sha256(secret.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# Ephemeral Servers & HTTP Client
# ---------------------------------------------------------------------------


def find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def http_request(
    url: str,
    method: str = "GET",
    body: bytes | str | None = None,
    headers: dict[str, str] | None = None,
    timeout: float = 10.0,
) -> tuple[int, dict[str, str], bytes]:
    """Perform an HTTP request returning ``(status, lower_headers, body_bytes)`` without raising on 4xx/5xx."""
    data: bytes | None
    if body is None:
        data = None
    elif isinstance(body, str):
        data = body.encode("utf-8")
    else:
        data = body
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            hdrs = {k.lower(): v for k, v in resp.headers.items()}
            return resp.status, hdrs, resp.read()
    except urllib.error.HTTPError as exc:
        hdrs = {k.lower(): v for k, v in exc.headers.items()} if exc.headers else {}
        return exc.code, hdrs, exc.read()


class LoopbackHTTPStub:
    """Programmable local HTTP stub server on ``127.0.0.1:0`` for LLMClient tests."""

    def __init__(self, responses: list[tuple[int, bytes | str, str]] | None = None) -> None:
        self._lock = threading.Lock()
        self.responses: list[tuple[int, bytes, str]] = []
        self.recorded_requests: list[dict[str, Any]] = []
        self._server: http.server.ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        if responses:
            for status, body, ctype in responses:
                self.enqueue(status, body, ctype)

    def enqueue(self, status: int, body: bytes | str, content_type: str = "application/json") -> None:
        raw = body.encode("utf-8") if isinstance(body, str) else body
        with self._lock:
            self.responses.append((status, raw, content_type))

    @property
    def base_url(self) -> str:
        assert self._server is not None
        host, port = self._server.server_address[:2]
        return f"http://{host}:{port}"

    def start(self) -> "LoopbackHTTPStub":
        stub = self

        class _Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: Any) -> None:
                return

            def _handle(self) -> None:
                length = int(self.headers.get("Content-Length", "0") or "0")
                raw_body = self.rfile.read(length) if length > 0 else b""
                with stub._lock:
                    stub.recorded_requests.append(
                        {
                            "method": self.command,
                            "path": self.path,
                            "headers": {k.lower(): v for k, v in self.headers.items()},
                            "body": raw_body.decode("utf-8", errors="replace"),
                        }
                    )
                    if stub.responses:
                        status, payload, ctype = stub.responses.pop(0)
                    else:
                        status, payload, ctype = 200, b"{}", "application/json"
                self.send_response(status)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            do_GET = _handle
            do_POST = _handle
            do_PUT = _handle

        self._server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        return self

    def stop(self) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._server = None
        if self._thread is not None:
            self._thread.join(timeout=3)
            self._thread = None

    def __enter__(self) -> "LoopbackHTTPStub":
        return self.start()

    def __exit__(self, exc_type, exc, tb) -> None:
        self.stop()


class StaticSiteServer:
    """Read-only quiet ``ThreadingHTTPServer`` serving a static directory on ``127.0.0.1:0``."""

    def __init__(self, directory: Path) -> None:
        self.directory = Path(directory).resolve()
        self._server: http.server.ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    @property
    def base_url(self) -> str:
        assert self._server is not None
        host, port = self._server.server_address[:2]
        return f"http://{host}:{port}"

    def start(self) -> "StaticSiteServer":
        class _QuietHandler(http.server.SimpleHTTPRequestHandler):
            def log_message(self, format: str, *args: Any) -> None:
                return

        handler = functools.partial(_QuietHandler, directory=str(self.directory))
        self._server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        return self

    def stop(self) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._server = None
        if self._thread is not None:
            self._thread.join(timeout=3)
            self._thread = None

    def __enter__(self) -> "StaticSiteServer":
        return self.start()

    def __exit__(self, exc_type, exc, tb) -> None:
        self.stop()


class DashboardServerProcess:
    """Subprocess wrapper for ``python3 main.py --dashboard --port <ephemeral>``."""

    def __init__(self, env: dict[str, str], startup_timeout: float = 5.0) -> None:
        self.port = find_free_port()
        self.env = dict(env)
        self.env["AIS_DASHBOARD_HOST"] = "127.0.0.1"
        self.env["AIS_DASHBOARD_PORT"] = str(self.port)
        self.startup_timeout = startup_timeout
        self.proc: subprocess.Popen[str] | None = None

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def start(self) -> "DashboardServerProcess":
        cmd = [sys.executable, str(REPO_ROOT / "main.py"), "--dashboard", "--port", str(self.port)]
        self.proc = subprocess.Popen(
            cmd,
            cwd=str(REPO_ROOT),
            env=self.env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        deadline = time.monotonic() + self.startup_timeout
        while time.monotonic() < deadline:
            if self.proc.poll() is not None:
                out, err = self.proc.communicate(timeout=2)
                raise AssertionError(
                    f"[F8/Contract §4] `main.py --dashboard --port {self.port}` exited early "
                    f"(rc={self.proc.returncode}).\nstdout={out[:400]}\nstderr={err[:400]}"
                )
            try:
                with socket.create_connection(("127.0.0.1", self.port), timeout=0.15):
                    return self
            except OSError:
                time.sleep(0.05)
        self.stop()
        raise AssertionError(
            f"[F8] Dashboard did not become reachable on 127.0.0.1:{self.port} within {self.startup_timeout}s"
        )

    def stop(self) -> None:
        if self.proc is not None:
            if self.proc.poll() is None:
                self.proc.terminate()
                try:
                    self.proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    self.proc.kill()
                    self.proc.wait(timeout=2)
            if self.proc.stdout:
                self.proc.stdout.close()
            if self.proc.stderr:
                self.proc.stderr.close()
            self.proc = None

    def __enter__(self) -> "DashboardServerProcess":
        return self.start()

    def __exit__(self, exc_type, exc, tb) -> None:
        self.stop()


# ---------------------------------------------------------------------------
# HTML / JS / Link / PNG / VietQR / ZIP / Repo Snapshot Validators
# ---------------------------------------------------------------------------


class HTMLDocParser(html.parser.HTMLParser):
    """Opaque-box HTML parser extracting links, media, meta, scripts, styles, inputs & text."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: list[dict[str, str]] = []
        self.images: list[dict[str, str]] = []
        self.metas: list[dict[str, str]] = []
        self.link_tags: list[dict[str, str]] = []
        self.scripts: list[dict[str, Any]] = []
        self.styles: list[str] = []
        self.inputs: list[dict[str, str]] = []
        self.buttons: list[dict[str, Any]] = []
        self.svg_count: int = 0
        self.title: str = ""
        self.text_parts: list[str] = []

        self._in_title = False
        self._in_script = False
        self._in_style = False
        self._in_button = False
        self._cur_script: dict[str, Any] | None = None
        self._cur_script_chunks: list[str] = []
        self._cur_style_chunks: list[str] = []
        self._cur_button: dict[str, Any] | None = None
        self._cur_button_chunks: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        attr_map = {k.lower(): ("" if v is None else v) for k, v in attrs}
        if t == "a":
            self.links.append(attr_map)
        elif t == "img":
            self.images.append(attr_map)
        elif t == "meta":
            self.metas.append(attr_map)
        elif t == "link":
            self.link_tags.append(attr_map)
        elif t == "svg":
            self.svg_count += 1
        elif t in ("input", "select", "textarea"):
            attr_map["_tag"] = t
            self.inputs.append(attr_map)
        elif t == "title":
            self._in_title = True
        elif t == "script":
            self._in_script = True
            self._cur_script = {"attrs": attr_map, "type": attr_map.get("type", "").strip().lower(), "src": attr_map.get("src", "")}
            self._cur_script_chunks = []
        elif t == "style":
            self._in_style = True
            self._cur_style_chunks = []
        elif t == "button":
            self._in_button = True
            self._cur_button = {"attrs": attr_map}
            self._cur_button_chunks = []

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t == "title":
            self._in_title = False
        elif t == "script" and self._in_script:
            self._in_script = False
            if self._cur_script is not None:
                self._cur_script["content"] = "".join(self._cur_script_chunks)
                self.scripts.append(self._cur_script)
            self._cur_script = None
            self._cur_script_chunks = []
        elif t == "style" and self._in_style:
            self._in_style = False
            self.styles.append("".join(self._cur_style_chunks))
            self._cur_style_chunks = []
        elif t == "button" and self._in_button:
            self._in_button = False
            if self._cur_button is not None:
                self._cur_button["text"] = "".join(self._cur_button_chunks).strip()
                self.buttons.append(self._cur_button)
            self._cur_button = None
            self._cur_button_chunks = []

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title += data
        if self._in_script:
            self._cur_script_chunks.append(data)
        elif self._in_style:
            self._cur_style_chunks.append(data)
        else:
            if self._in_button:
                self._cur_button_chunks.append(data)
            self.text_parts.append(data)

    @property
    def visible_text(self) -> str:
        return " ".join(" ".join(self.text_parts).split())

    @property
    def all_css(self) -> str:
        return "\n".join(self.styles)

    def json_ld_blocks(self) -> list[str]:
        return [
            s["content"].strip()
            for s in self.scripts
            if s.get("type") == "application/ld+json" and s.get("content", "").strip()
        ]

    def executable_inline_scripts(self) -> list[str]:
        js_types = ("", "text/javascript", "application/javascript", "module")
        return [
            s["content"]
            for s in self.scripts
            if not s.get("src") and s.get("type", "") in js_types and s.get("content", "").strip()
        ]


def parse_html_doc(html_text: str) -> HTMLDocParser:
    parser = HTMLDocParser()
    parser.feed(html_text)
    parser.close()
    return parser


def check_js_syntax(js_code: str, label: str = "<script>") -> None:
    """Validate JS/Apps Script syntax using ``node --check``."""
    node_bin = shutil.which("node")
    if not node_bin:
        raise AssertionError(f"node binary not found for JS syntax check of {label}")
    with tempfile.NamedTemporaryFile(mode="w", suffix=".js", encoding="utf-8", delete=False) as tf:
        tf.write(js_code)
        tmp_path = Path(tf.name)
    try:
        proc = subprocess.run(
            [node_bin, "--check", str(tmp_path)],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        if proc.returncode != 0:
            raise AssertionError(
                f"JS syntax error in {label} (node --check rc={proc.returncode}):\n"
                f"{(proc.stderr or proc.stdout)[:600]}"
            )
    finally:
        tmp_path.unlink(missing_ok=True)


def validate_all_inline_scripts(html_text: str, label: str = "document.html") -> int:
    """Extract and syntax-check all executable inline ``<script>`` blocks in HTML."""
    doc = parse_html_doc(html_text)
    scripts = doc.executable_inline_scripts()
    for idx, code in enumerate(scripts):
        check_js_syntax(code, label=f"{label}#script[{idx}]")
    return len(scripts)


def find_broken_relative_links(html_path: Path, root_dir: Path) -> list[str]:
    """Check all relative ``href``/``src`` attributes in ``html_path`` resolve inside ``root_dir``."""
    html_text = html_path.read_text(encoding="utf-8")
    doc = parse_html_doc(html_text)
    broken: list[str] = []

    candidates: list[tuple[str, str]] = []
    for a in doc.links:
        if "href" in a:
            candidates.append(("a[href]", a["href"]))
    for img in doc.images:
        if "src" in img:
            candidates.append(("img[src]", img["src"]))
    for lt in doc.link_tags:
        if "href" in lt:
            candidates.append(("link[href]", lt["href"]))
    for sc in doc.scripts:
        if sc.get("src"):
            candidates.append(("script[src]", sc["src"]))

    skip_prefixes = ("http://", "https://", "mailto:", "tel:", "data:", "javascript:", "blob:")
    root_resolved = root_dir.resolve()

    for tag_desc, raw_ref in candidates:
        ref = raw_ref.strip()
        if not ref or ref.startswith("#"):
            continue
        if ref.lower().startswith(skip_prefixes):
            continue
        path_only = urllib.parse.urlsplit(ref).path
        if not path_only:
            continue
        if path_only.startswith("/"):
            target = (root_resolved / path_only.lstrip("/")).resolve()
        else:
            target = (html_path.parent / path_only).resolve()
        if not target.exists():
            broken.append(f"{html_path.name} {tag_desc}={raw_ref!r} -> missing {target}")
    return broken


def parse_png_header(png_bytes: bytes) -> dict[str, Any]:
    """Binary-parse PNG magic, IHDR (length=13, CRC32, width, height), IDAT & IEND."""
    if len(png_bytes) < 33:
        raise AssertionError(f"[F19] PNG too small ({len(png_bytes)} bytes)")
    magic = b"\x89PNG\r\n\x1a\n"
    if png_bytes[:8] != magic:
        raise AssertionError(f"[F19] Invalid PNG magic header: {png_bytes[:8]!r}")

    offset = 8
    chunks: list[str] = []
    ihdr_info: dict[str, Any] = {}
    while offset + 8 <= len(png_bytes):
        length = struct.unpack(">I", png_bytes[offset : offset + 4])[0]
        ctype = png_bytes[offset + 4 : offset + 8]
        data_start = offset + 8
        data_end = data_start + length
        crc_end = data_end + 4
        if crc_end > len(png_bytes):
            raise AssertionError(f"[F19] Truncated PNG chunk {ctype!r} at offset {offset}")
        chunk_data = png_bytes[data_start:data_end]
        stored_crc = struct.unpack(">I", png_bytes[data_end:crc_end])[0]
        computed_crc = zlib.crc32(ctype + chunk_data) & 0xFFFFFFFF
        if stored_crc != computed_crc:
            raise AssertionError(
                f"[F19] PNG CRC32 mismatch on chunk {ctype!r}: stored={stored_crc:#x}, calc={computed_crc:#x}"
            )
        cname = ctype.decode("ascii", errors="replace")
        chunks.append(cname)
        if cname == "IHDR":
            if length != 13:
                raise AssertionError(f"[F19] Invalid IHDR length {length} (expected 13)")
            width, height, bit_depth, color_type = struct.unpack(">IIBB", chunk_data[:10])
            ihdr_info = {
                "width": width,
                "height": height,
                "bit_depth": bit_depth,
                "color_type": color_type,
                "ihdr_crc_valid": True,
            }
        offset = crc_end
        if cname == "IEND":
            break

    if not ihdr_info or not chunks or chunks[0] != "IHDR":
        raise AssertionError(f"[F19] Missing or misplaced IHDR chunk in PNG (chunks={chunks[:5]})")
    if "IDAT" not in chunks:
        raise AssertionError(f"[F19] Missing IDAT image data chunk in PNG (chunks={chunks})")
    if "IEND" not in chunks:
        raise AssertionError(f"[F19] Missing IEND trailer chunk in PNG (chunks={chunks})")
    return {
        **ihdr_info,
        "chunks": chunks,
        "has_idat": True,
        "has_iend": True,
        "byte_size": len(png_bytes),
    }


def extract_vietqr_urls(text: str) -> list[str]:
    """Extract all img.vietqr.io URLs from HTML or script text (handles HTML entities)."""
    unescaped = html.unescape(text)
    return re.findall(r"https?://img\.vietqr\.io/image/[^\s\"'<>`\\]+", unescaped)


def inspect_release_zip(
    zip_path: Path,
    req_tag: str = "[F15/Contract §2]",
    *,
    strict_manifest_keys: bool = True,
) -> dict[str, Any]:
    """Verify ZIP integrity, ``manifest.json`` keys, SHA256/sizes, no duplicates, and excluded files."""
    if not zip_path.exists():
        raise AssertionError(f"{req_tag} Release ZIP missing: {zip_path}")
    if not zipfile.is_zipfile(zip_path):
        raise AssertionError(f"{req_tag} Not a valid ZIP archive: {zip_path}")

    with zipfile.ZipFile(zip_path, "r") as zf:
        bad = zf.testzip()
        if bad is not None:
            raise AssertionError(f"{req_tag} Corrupt entry {bad!r} in {zip_path.name}")
        members = [m for m in zf.namelist() if not m.endswith("/")]
        manifest_candidates = [
            m
            for m in members
            if posixpath.basename(m) == "manifest.json" and m.count("/") <= 1
        ]
        if len(manifest_candidates) != 1:
            raise AssertionError(
                f"{req_tag} Expected exactly 1 manifest.json (root or <slug>/manifest.json) in {zip_path.name}, "
                f"found {manifest_candidates}"
            )
        manifest_arcname = manifest_candidates[0]
        manifest_prefix = posixpath.dirname(manifest_arcname)

        if any(posixpath.basename(m) == "sales_page_vietqr.html" for m in members):
            raise AssertionError(
                f"{req_tag} Excluded file sales_page_vietqr.html found inside {zip_path.name}"
            )

        manifest_raw = zf.read(manifest_arcname).decode("utf-8")
        try:
            manifest = json.loads(manifest_raw)
        except json.JSONDecodeError as exc:
            raise AssertionError(f"{req_tag} Invalid JSON in {manifest_arcname} ({zip_path.name}): {exc}") from exc

        expected_keys = {"slug", "version", "built_at", "files"}
        actual_keys = set(manifest.keys())
        if strict_manifest_keys:
            if actual_keys != expected_keys:
                raise AssertionError(
                    f"{req_tag} manifest.json top-level keys mismatch in {zip_path.name}: "
                    f"expected={sorted(expected_keys)}, actual={sorted(actual_keys)}"
                )
        else:
            missing_keys = expected_keys - actual_keys
            if missing_keys:
                raise AssertionError(
                    f"{req_tag} manifest.json missing required keys in {zip_path.name}: "
                    f"missing={sorted(missing_keys)}, actual={sorted(actual_keys)}"
                )

        # Accept `files` as list-of-dicts OR path-keyed dict; strictly reject duplicate paths!
        files_field = manifest["files"]
        normalized_files: dict[str, dict[str, Any]] = {}
        if isinstance(files_field, list):
            for entry in files_field:
                if not isinstance(entry, dict):
                    raise AssertionError(
                        f"{req_tag} manifest.json files item must be dict in {zip_path.name}: {entry!r}"
                    )
                fname = entry.get("path") or entry.get("name") or entry.get("file")
                if not fname:
                    raise AssertionError(
                        f"{req_tag} manifest.json files entry missing path/name in {zip_path.name}: {entry!r}"
                    )
                fname_str = str(fname)
                if fname_str in normalized_files:
                    raise AssertionError(
                        f"{req_tag} Duplicate manifest.json files entry {fname_str!r} in {zip_path.name}"
                    )
                normalized_files[fname_str] = entry
        elif isinstance(files_field, dict):
            for fname, entry in files_field.items():
                if not isinstance(entry, dict):
                    raise AssertionError(
                        f"{req_tag} manifest.json files[{fname!r}] must be dict in {zip_path.name}"
                    )
                fname_str = str(fname)
                if fname_str in normalized_files:
                    raise AssertionError(
                        f"{req_tag} Duplicate manifest.json files entry {fname_str!r} in {zip_path.name}"
                    )
                normalized_files[fname_str] = entry
        else:
            raise AssertionError(
                f"{req_tag} manifest.json files must be list or dict in {zip_path.name}, "
                f"got {type(files_field).__name__}"
            )

        non_manifest_members = sorted(m for m in members if m != manifest_arcname)
        non_manifest_set = set(non_manifest_members)

        # Resolve manifest paths (exact arcname OR relative to manifest_prefix)
        resolved_entries: dict[str, dict[str, Any]] = {}
        for raw_fname, entry in normalized_files.items():
            if posixpath.basename(raw_fname) == "sales_page_vietqr.html":
                raise AssertionError(
                    f"{req_tag} Excluded sales_page_vietqr.html listed in manifest.json ({zip_path.name})"
                )
            if raw_fname in non_manifest_set:
                arc_path = raw_fname
            elif manifest_prefix and posixpath.join(manifest_prefix, raw_fname.lstrip("/")) in non_manifest_set:
                arc_path = posixpath.join(manifest_prefix, raw_fname.lstrip("/"))
            else:
                arc_path = (
                    posixpath.join(manifest_prefix, raw_fname.lstrip("/"))
                    if manifest_prefix and not raw_fname.startswith(manifest_prefix + "/")
                    else raw_fname
                )
            if arc_path in resolved_entries:
                raise AssertionError(
                    f"{req_tag} Duplicate resolved manifest.json entry {arc_path!r} in {zip_path.name}"
                )
            resolved_entries[arc_path] = entry

        manifest_paths = sorted(resolved_entries.keys())
        if manifest_paths != non_manifest_members:
            raise AssertionError(
                f"{req_tag} manifest.json files mismatch actual ZIP members in {zip_path.name}:\n"
                f"manifest={manifest_paths}\nzip={non_manifest_members}"
            )

        for rel_path in non_manifest_members:
            data = zf.read(rel_path)
            entry = resolved_entries[rel_path]
            actual_sha = hashlib.sha256(data).hexdigest()
            actual_size = len(data)
            if entry.get("sha256") != actual_sha:
                raise AssertionError(
                    f"{req_tag} SHA256 mismatch for {rel_path} in {zip_path.name}: "
                    f"manifest={entry.get('sha256')!r}, actual={actual_sha!r}"
                )
            if entry.get("size_bytes") != actual_size:
                raise AssertionError(
                    f"{req_tag} size_bytes mismatch for {rel_path} in {zip_path.name}: "
                    f"manifest={entry.get('size_bytes')!r}, actual={actual_size}"
                )

    zip_bytes = zip_path.read_bytes()
    return {
        "zip_path": zip_path,
        "zip_sha256": hashlib.sha256(zip_bytes).hexdigest(),
        "zip_size_bytes": len(zip_bytes),
        "manifest_arcname": manifest_arcname,
        "manifest": manifest,
        "files": resolved_entries,
        "members": non_manifest_members,
    }


def snapshot_repo_dirs(dirs: tuple[str, ...] = ("data", "dist", "docs")) -> dict[str, list[tuple[str, int, int]]]:
    """Take a lightweight file inventory snapshot of repo dirs to prove zero mutation."""
    snap: dict[str, list[tuple[str, int, int]]] = {}
    for rel in dirs:
        base = REPO_ROOT / rel
        if not base.exists():
            snap[rel] = []
            continue
        entries: list[tuple[str, int, int]] = []
        for p in sorted(base.rglob("*")):
            if p.is_file():
                st = p.stat()
                entries.append((str(p.relative_to(base)), st.st_size, int(st.st_mtime_ns)))
        snap[rel] = entries
    return snap


def assert_repo_dirs_unchanged(
    before: dict[str, list[tuple[str, int, int]]],
    dirs: tuple[str, ...] = ("data", "dist", "docs"),
    context: str = "",
) -> None:
    after = snapshot_repo_dirs(dirs)
    if after != before:
        raise AssertionError(
            f"{context} Test unexpectedly mutated repository directories {dirs}!\n"
            f"before={before}\nafter={after}"
        )


def has_tax_disclaimer(text: str) -> bool:
    """Check presence of mandatory reference-only Vietnam 2026 tax disclaimer (PROJECT.md §5).

    Requires BOTH an official Vietnam tax authority reference (``thuedientu.gdt.gov.vn`` or
    word-boundary ``eTax``) AND an explicit reference/non-advice/estimation disclaimer phrase
    (rejecting bare service/ad copy such as ``Dịch vụ đại lý thuế eTax Mobile``).
    """
    lower = text.lower()
    has_authority = bool(re.search(r"thuedientu\.gdt\.gov\.vn|\betax\b", lower))
    has_non_advice = any(
        kw in lower
        for kw in (
            "tham khảo",
            "tham khao",
            "không thay thế",
            "khong thay the",
            "không phải tư vấn",
            "khong phai tu van",
            "không phải lời khuyên",
            "khong phai loi khuyen",
            "reference only",
            "reference tool",
            "reference estimate",
            "reference estimation",
            "for reference",
            "not legal",
            "not tax advice",
            "not tax or legal",
            "ước tính",
            "uoc tinh",
        )
    )
    return has_authority and has_non_advice


def contains_vnd_amount(text: str, amount: int) -> bool:
    """Match an integer VND value formatted with comma, dot, space, or no separator."""
    s_plain = str(amount)
    s_comma = f"{amount:,}"
    s_dot = s_comma.replace(",", ".")
    return s_comma in text or s_dot in text or s_plain in text
