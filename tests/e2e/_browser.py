"""Shared headless Chromium/Chrome Playwright manager for opaque-box E2E tests.

Design invariants:
- Browser launches ONCE per Python process (cached singleton with ``atexit`` cleanup)
  so dozens of browser tests execute in seconds.
- Automatically tries default Playwright Chromium first and falls back to
  ``/usr/bin/google-chrome`` / ``shutil.which("google-chrome")`` / ``chromium``.
- Every test opens an isolated ``browser.new_context()`` with clean ``localStorage``
  and strict 100% offline route blocking (``http://**/*`` and ``https://**/*`` aborted
  unless ``allow_loopback=True``, which permits only ``127.0.0.1``/``localhost``).
- Zero coupling to private DOM IDs or JS symbol names: locates inputs and actions
  semantically via accessible labels, roles, placeholders, and bilingual VI/EN regexes.
"""

from __future__ import annotations

import atexit
import hashlib
import re
import shutil
import struct
import urllib.parse
import zlib
from collections import Counter
from pathlib import Path
from typing import Any

_PW_INSTANCE: Any = None
_BROWSER_INSTANCE: Any = None


def _shutdown_browser() -> None:
    global _PW_INSTANCE, _BROWSER_INSTANCE
    try:
        if _BROWSER_INSTANCE is not None:
            _BROWSER_INSTANCE.close()
    except Exception:
        pass
    try:
        if _PW_INSTANCE is not None:
            _PW_INSTANCE.stop()
    except Exception:
        pass
    _BROWSER_INSTANCE = None
    _PW_INSTANCE = None


def get_browser() -> Any:
    """Return a cached headless Chromium/Chrome Playwright Browser instance."""
    global _PW_INSTANCE, _BROWSER_INSTANCE
    if _BROWSER_INSTANCE is not None:
        return _BROWSER_INSTANCE

    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise AssertionError(
            f"[Browser Harness] playwright is required for live HTML/JS E2E tests: {exc}"
        ) from exc

    pw = sync_playwright().start()
    launch_errors: list[str] = []
    browser = None

    # 1. Try default Playwright-managed Chromium first
    try:
        browser = pw.chromium.launch(headless=True, args=["--no-sandbox"])
    except Exception as exc:
        launch_errors.append(f"default chromium: {exc}")

    # 2. Automatic fallback to system Google Chrome / Chromium
    if browser is None:
        candidates = [
            "/usr/bin/google-chrome",
            shutil.which("google-chrome") or "",
            shutil.which("chromium") or "",
            shutil.which("chromium-browser") or "",
        ]
        seen: set[str] = set()
        for exe in candidates:
            if not exe or exe in seen or not Path(exe).exists():
                continue
            seen.add(exe)
            try:
                browser = pw.chromium.launch(
                    executable_path=exe,
                    headless=True,
                    args=["--no-sandbox"],
                )
                break
            except Exception as exc:
                launch_errors.append(f"{exe}: {exc}")

    if browser is None:
        pw.stop()
        raise AssertionError(
            "[Browser Harness] Failed to launch headless Chromium/Chrome:\n"
            + "\n".join(launch_errors)
        )

    _PW_INSTANCE = pw
    _BROWSER_INSTANCE = browser
    atexit.register(_shutdown_browser)
    return _BROWSER_INSTANCE


class OfflineBrowserSession:
    """Isolated per-test browser context enforcing offline mode and collecting JS errors."""

    def __init__(
        self,
        *,
        viewport: tuple[int, int] = (1280, 900),
        allow_loopback: bool = False,
        accept_downloads: bool = True,
        init_script: str | None = None,
    ) -> None:
        self.viewport = {"width": viewport[0], "height": viewport[1]}
        self.allow_loopback = allow_loopback
        self.accept_downloads = accept_downloads
        self.init_script = init_script
        self.context: Any = None
        self.page: Any = None
        self.page_errors: list[str] = []
        self.console_errors: list[str] = []
        self.blocked_urls: list[str] = []

    def __enter__(self) -> "OfflineBrowserSession":
        browser = get_browser()
        self.context = browser.new_context(
            viewport=self.viewport,
            accept_downloads=self.accept_downloads,
        )
        if self.init_script:
            self.context.add_init_script(self.init_script)

        def _route_guard(route: Any) -> None:
            url = route.request.url
            host = urllib.parse.urlsplit(url).hostname
            if self.allow_loopback and host in ("127.0.0.1", "localhost"):
                route.continue_()
            else:
                self.blocked_urls.append(url)
                route.abort()

        self.context.route("http://**/*", _route_guard)
        self.context.route("https://**/*", _route_guard)

        self.page = self.context.new_page()
        self.page.set_default_timeout(3000)
        self.page.on("pageerror", lambda err: self.page_errors.append(str(err)))

        def _on_console(msg: Any) -> None:
            if msg.type == "error":
                txt = msg.text or ""
                # Expected when offline route aborts external img.vietqr.io or fonts
                if "ERR_FAILED" in txt or "Failed to load resource" in txt:
                    return
                self.console_errors.append(txt)

        self.page.on("console", _on_console)
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        if self.context is not None:
            try:
                self.context.close()
            except Exception:
                pass
            self.context = None
            self.page = None

    def open_file(self, html_path: Path, wait_ms: int = 150) -> Any:
        if not html_path.exists():
            raise AssertionError(f"HTML file does not exist: {html_path}")
        self.page.goto(html_path.resolve().as_uri(), wait_until="load", timeout=15000)
        if wait_ms > 0:
            self.page.wait_for_timeout(wait_ms)
        return self.page

    def open_url(self, url: str, wait_ms: int = 150) -> Any:
        self.page.goto(url, wait_until="load", timeout=15000)
        if wait_ms > 0:
            self.page.wait_for_timeout(wait_ms)
        return self.page

    def assert_no_page_errors(self, context: str = "") -> None:
        if self.page_errors:
            raise AssertionError(
                f"{context} Uncaught JS pageerror(s): {self.page_errors}"
            )
        if self.console_errors:
            raise AssertionError(
                f"{context} Unexpected console.error(s): {self.console_errors}"
            )


# ---------------------------------------------------------------------------
# Semantic Bilingual Locators (Zero Private ID / Symbol Coupling)
# ---------------------------------------------------------------------------


_FIND_INPUT_JS = r"""
([patterns, index, allowHidden, numericOnly, excludeSelect]) => {
  const regexes = patterns.map((p) => new RegExp(p, "i"));
  const skipTypes = new Set(["hidden", "checkbox", "radio", "button", "submit", "reset", "file", "image"]);
  const isVisible = (el) => {
    if (allowHidden) return true;
    const style = window.getComputedStyle(el);
    if (style.display === "none" || style.visibility === "hidden") return false;
    const rect = el.getBoundingClientRect();
    return rect.width > 0 && rect.height > 0;
  };
  const getMetaText = (el) => {
    const parts = [];
    if (el.id) {
      parts.push(el.id);
      const lbl = document.querySelector(`label[for="${CSS.escape(el.id)}"]`);
      if (lbl) parts.push(lbl.textContent || "");
    }
    const wrapLabel = el.closest("label");
    if (wrapLabel) parts.push(wrapLabel.textContent || "");
    if (el.getAttribute("aria-label")) parts.push(el.getAttribute("aria-label"));
    if (el.getAttribute("placeholder")) parts.push(el.getAttribute("placeholder"));
    if (el.getAttribute("title")) parts.push(el.getAttribute("title"));
    if (el.getAttribute("name")) parts.push(el.getAttribute("name"));
    const prev = el.previousElementSibling;
    if (prev && ["LABEL", "SPAN", "DIV", "P", "STRONG", "SMALL"].includes(prev.tagName)) {
      parts.push(prev.textContent || "");
    }
    const parent = el.parentElement;
    if (parent) {
      if (parent.querySelectorAll("input, select, textarea").length === 1) {
        const lblInParent = parent.querySelector("label");
        if (lblInParent) parts.push(lblInParent.textContent || "");
      }
      const td = el.closest("td");
      if (td) {
        if (td.previousElementSibling) {
          parts.push(td.previousElementSibling.textContent || "");
        }
        const table = td.closest("table");
        if (table && td.cellIndex >= 0) {
          const ths = table.querySelectorAll("thead th, tr:first-child th");
          if (ths[td.cellIndex]) {
            parts.push(ths[td.cellIndex].textContent || "");
          }
        }
      }
    }
    return parts.join(" ").replace(/\s+/g, " ").trim();
  };

  const selector = numericOnly
    ? "input"
    : (excludeSelect ? "input, textarea" : "input, select, textarea");
  const elems = Array.from(document.querySelectorAll(selector));
  const matched = [];
  for (const el of elems) {
    if (el.disabled || el.readOnly) continue;
    const t = (el.type || "").toLowerCase();
    if (el.tagName === "INPUT" && skipTypes.has(t)) continue;
    if (!isVisible(el)) continue;
    const txt = getMetaText(el);
    if (regexes.some((rx) => rx.test(txt))) {
      matched.push(el);
    }
  }
  if (matched.length <= index) return null;
  const target = matched[index];
  const token = "ais_e2e_target_" + Math.random().toString(36).slice(2, 10);
  target.setAttribute("data-ais-e2e-loc", token);
  return `[data-ais-e2e-loc="${token}"]`;
}
"""


def find_input(
    page: Any,
    label_patterns: list[str] | tuple[str, ...],
    *,
    index: int = 0,
    allow_hidden: bool = False,
    numeric_only: bool = False,
    exclude_select: bool = False,
) -> Any | None:
    """Semantically locate a visible form input/select/textarea using bilingual regexes."""
    sel = page.evaluate(
        _FIND_INPUT_JS,
        [list(label_patterns), index, allow_hidden, numeric_only, exclude_select],
    )
    if not sel:
        return None
    return page.locator(sel).first


def set_input_value(
    page: Any,
    label_patterns: list[str] | tuple[str, ...],
    value: str | int | float,
    *,
    index: int = 0,
    req_tag: str = "",
    numeric_only: bool = False,
    exclude_select: bool = False,
    required: bool = False,
) -> bool:
    """Locate an input/select semantically and set its value with input+change events."""
    loc = find_input(
        page,
        label_patterns,
        index=index,
        numeric_only=numeric_only,
        exclude_select=exclude_select,
    )
    if loc is None:
        if required:
            raise AssertionError(
                f"{req_tag} Required input matching {list(label_patterns)!r} (index={index}) not found"
            )
        return False
    tag = loc.evaluate("el => el.tagName.toLowerCase()")
    if tag == "select":
        val_str = str(value)
        try:
            loc.select_option(value=val_str, timeout=2000)
        except Exception:
            try:
                loc.select_option(label=re.compile(re.escape(val_str), re.I), timeout=2000)
            except Exception:
                if required:
                    raise AssertionError(
                        f"{req_tag} Required <select> matching {list(label_patterns)!r} has no option {val_str!r}"
                    )
                return False
    else:
        try:
            loc.fill(str(value), timeout=2000)
        except Exception:
            # Fallback for non-standard inputs (e.g. range)
            loc.evaluate(
                """(el, v) => {
                    el.value = v;
                    el.dispatchEvent(new Event('input', {bubbles: true}));
                    el.dispatchEvent(new Event('change', {bubbles: true}));
                }""",
                str(value),
            )
            return True
        loc.dispatch_event("input")
        loc.dispatch_event("change")
    return True


_CLICK_ACTION_JS = r"""
([patterns, dialogOnly]) => {
  const regexes = patterns.map((p) => new RegExp(p, "i"));
  const isVisible = (el) => {
    const style = window.getComputedStyle(el);
    if (style.display === "none" || style.visibility === "hidden" || parseFloat(style.opacity) === 0) return false;
    const rect = el.getBoundingClientRect();
    return rect.width > 0 && rect.height > 0;
  };
  const openDialogs = Array.from(
    document.querySelectorAll("[role='dialog'], [aria-modal='true'], dialog[open]")
  ).filter(isVisible);
  const scopes = dialogOnly
    ? openDialogs
    : (openDialogs.length > 0 ? [...openDialogs, document] : [document]);

  for (const root of scopes) {
    const candidates = Array.from(
      root.querySelectorAll("button, [role='button'], [role='tab'], a, input[type='button'], input[type='submit']")
    );
    for (const el of candidates) {
      if (!isVisible(el) || el.disabled) continue;
      const txt = (
        (el.textContent || "") + " " +
        (el.getAttribute("aria-label") || "") + " " +
        (el.getAttribute("title") || "") + " " +
        (el.getAttribute("value") || "")
      ).replace(/\s+/g, " ").trim();
      if (regexes.some((rx) => rx.test(txt))) {
        const token = "ais_e2e_btn_" + Math.random().toString(36).slice(2, 10);
        el.setAttribute("data-ais-e2e-btn", token);
        return {kind: "click", sel: `[data-ais-e2e-btn="${token}"]`};
      }
    }
  }
  if (dialogOnly) return null;
  // Fallback: semantic <select> dropdown (e.g. language or theme switcher)
  for (const selEl of document.querySelectorAll("select")) {
    if (!isVisible(selEl) || selEl.disabled) continue;
    const meta = (
      (selEl.id || "") + " " +
      (selEl.name || "") + " " +
      (selEl.getAttribute("aria-label") || "") + " " +
      (selEl.getAttribute("title") || "")
    );
    const opts = Array.from(selEl.options);
    // 1. Direct option text/value match (pick a DIFFERENT option than currently selected if possible)
    const matchingOpts = opts.filter((o) => regexes.some((rx) => rx.test((o.textContent || "") + " " + (o.value || ""))));
    if (matchingOpts.length > 0) {
      const targetOpt = matchingOpts.find((o) => o.value !== selEl.value) || matchingOpts[0];
      const token = "ais_e2e_sel_" + Math.random().toString(36).slice(2, 10);
      selEl.setAttribute("data-ais-e2e-sel", token);
      return {kind: "select", sel: `[data-ais-e2e-sel="${token}"]`, value: targetOpt.value};
    }
    // 2. Select metadata matches (e.g., id/aria-label='theme' or 'lang') -> cycle to next option
    if (opts.length >= 2 && regexes.some((rx) => rx.test(meta))) {
      const nextIdx = (selEl.selectedIndex + 1) % opts.length;
      const token = "ais_e2e_sel_" + Math.random().toString(36).slice(2, 10);
      selEl.setAttribute("data-ais-e2e-sel", token);
      return {kind: "select", sel: `[data-ais-e2e-sel="${token}"]`, value: opts[nextIdx].value};
    }
  }
  return null;
}
"""


def click_action(
    page: Any,
    text_patterns: list[str] | tuple[str, ...],
    *,
    required: bool = False,
    req_tag: str = "",
) -> bool:
    """Semantically locate and trigger a visible button/tab/link OR matching <select> option."""
    res = page.evaluate(_CLICK_ACTION_JS, [list(text_patterns), False])
    if not res:
        if required:
            raise AssertionError(
                f"{req_tag} Required interactive control matching {list(text_patterns)!r} not found"
            )
        return False
    loc = page.locator(res["sel"]).first
    if res["kind"] == "select":
        loc.select_option(value=res["value"], timeout=2000)
        loc.dispatch_event("change")
    else:
        loc.click(timeout=2000)
    page.wait_for_timeout(80)
    return True


def click_dialog_action(
    page: Any,
    text_patterns: list[str] | tuple[str, ...],
    *,
    required: bool = False,
    req_tag: str = "",
) -> bool:
    """Trigger a matching visible button strictly inside an open accessible [role='dialog'] / [aria-modal='true']."""
    res = page.evaluate(_CLICK_ACTION_JS, [list(text_patterns), True])
    if not res:
        if required:
            raise AssertionError(
                f"{req_tag} Required modal dialog button matching {list(text_patterns)!r} not found"
            )
        return False
    page.locator(res["sel"]).first.click(timeout=2000)
    page.wait_for_timeout(80)
    return True


def trigger_download(
    page: Any,
    text_patterns: list[str] | tuple[str, ...],
    *,
    encoding: str = "utf-8",
    req_tag: str = "",
    timeout_ms: int = 3000,
) -> tuple[Path, str]:
    """Trigger a download via semantic button match, raising AssertionError on missing button or download timeout."""
    try:
        with page.expect_download(timeout=timeout_ms) as dl:
            clicked = click_action(page, text_patterns)
            if not clicked:
                raise AssertionError(f"{req_tag} Missing export/download button matching {text_patterns}")
    except AssertionError:
        raise
    except Exception as exc:
        raise AssertionError(
            f"{req_tag} Clicking download control {text_patterns} did not trigger a file download within {timeout_ms}ms: {exc}"
        ) from exc
    dl_path = Path(dl.value.path())
    return dl_path, dl_path.read_text(encoding=encoding)


# ---------------------------------------------------------------------------
# Locale-Aware Numeric / ROAS Parsers & Offline QR / Overflow Verifiers
# ---------------------------------------------------------------------------


def parse_vnd_numbers(text: str) -> list[int]:
    """Extract integer VND numbers from VI (1.234.567) or EN (1,234,567) text, supporting Unicode minus."""
    results: list[int] = []
    # Match optional sign (+, -, Unicode minus \u2212) + grouped thousands or plain integers;
    # block decimal-fraction leakage (e.g. '1.5%' or '4.17x') and percentages.
    for m in re.finditer(
        r"(?<![A-Za-z0-9_.,])([+\-\u2212]?\s*(?:\d{1,3}(?:[.,]\d{3})+|\d+))(?![0-9]|[.,]\d|\s*%)",
        text,
    ):
        raw = m.group(1).replace(" ", "")
        sign = -1 if raw.startswith(("-", "\u2212")) else 1
        digits = re.sub(r"[^\d]", "", raw)
        if digits:
            results.append(sign * int(digits))
    return results


def has_vnd_near(text: str, expected: int, tolerance: int = 2) -> bool:
    """Return True if any parsed VND integer in ``text`` is within ``±tolerance`` of ``expected``."""
    nums = parse_vnd_numbers(text)
    return any(abs(n - expected) <= tolerance for n in nums)


def parse_roas_values(text: str) -> list[float]:
    """Extract ROAS numeric values (e.g. '4.17x', '4,17x', '4x', 'ROAS: 3.633') from rendered text."""
    out: list[float] = []
    for m in re.finditer(r"(\d+(?:[.,]\d{1,3})?)\s*x\b", text, re.IGNORECASE):
        out.append(float(m.group(1).replace(",", ".")))
    for m in re.finditer(r"roas[^0-9\n]{0,25}(\d+(?:[.,]\d{1,3})?)", text, re.IGNORECASE):
        out.append(float(m.group(1).replace(",", ".")))
    return out


_CHECK_QR_JS = r"""
() => {
  const isVisible = (el) => {
    const s = window.getComputedStyle(el);
    if (s.display === "none" || s.visibility === "hidden" || parseFloat(s.opacity) === 0) return false;
    const r = el.getBoundingClientRect();
    return r.width >= 100 && r.height >= 100;
  };
  for (const c of document.querySelectorAll("canvas")) {
    if (!isVisible(c)) continue;
    try {
      const ctx = c.getContext("2d");
      const img = ctx.getImageData(0, 0, c.width, c.height).data;
      let dark = 0, light = 0;
      for (let i = 0; i < img.length; i += 4) {
        const avg = (img[i] + img[i+1] + img[i+2]) / 3;
        if (img[i+3] > 10 && avg < 128) dark++;
        else light++;
      }
      if (dark > 20 && light > 20) {
        const r = c.getBoundingClientRect();
        return {kind: "canvas", width: r.width, height: r.height, raw_fp: c.toDataURL() + ":" + dark};
      }
    } catch (e) {}
  }
  for (const svg of document.querySelectorAll("svg")) {
    if (!isVisible(svg)) continue;
    const shapes = svg.querySelectorAll("rect, path, polygon").length;
    let compoundMoves = 0;
    let totalPathLen = 0;
    for (const p of svg.querySelectorAll("path")) {
      const d = p.getAttribute("d") || "";
      totalPathLen += d.length;
      const ms = d.match(/[Mm]/g);
      if (ms) compoundMoves += ms.length;
    }
    const isCompoundQr = compoundMoves >= 20 && totalPathLen >= 200;
    if (shapes >= 20 || isCompoundQr) {
      const r = svg.getBoundingClientRect();
      return {
        kind: "svg",
        width: r.width,
        height: r.height,
        shapes,
        compound_moves: compoundMoves,
        raw_fp: svg.innerHTML,
      };
    }
  }
  for (const img of document.querySelectorAll("img")) {
    if (!isVisible(img)) continue;
    const src = img.getAttribute("src") || "";
    if (src.startsWith("data:image/") && img.naturalWidth >= 80 && img.naturalHeight >= 80) {
      const r = img.getBoundingClientRect();
      return {kind: "data-img", width: r.width, height: r.height, raw_fp: src};
    }
  }
  return null;
}
"""


def check_offline_qr_rendered(page: Any) -> dict[str, Any] | None:
    """Verify an offline QR code is visibly rendered (>=100x100) and return a full-content SHA256 fingerprint."""
    res = page.evaluate(_CHECK_QR_JS)
    if not res:
        return None
    raw_fp = str(res.pop("raw_fp", ""))
    res["fingerprint"] = hashlib.sha256(raw_fp.encode("utf-8")).hexdigest()
    return res


def assert_no_horizontal_overflow(
    page: Any,
    *,
    viewport: tuple[int, int] = (375, 812),
    tolerance_px: int = 2,
    context: str = "",
) -> None:
    page.set_viewport_size({"width": viewport[0], "height": viewport[1]})
    page.wait_for_timeout(80)
    dims = page.evaluate(
        "() => ({scrollWidth: document.documentElement.scrollWidth, innerWidth: window.innerWidth})"
    )
    if dims["scrollWidth"] > dims["innerWidth"] + tolerance_px:
        raise AssertionError(
            f"{context} Horizontal overflow at {viewport[0]}x{viewport[1]}: "
            f"scrollWidth={dims['scrollWidth']} > innerWidth={dims['innerWidth']}+{tolerance_px}"
        )


def make_tiny_png_file(path: Path) -> Path:
    """Write a valid 1x1 RGB PNG file for logo upload tests."""
    sig = b"\x89PNG\r\n\x1a\n"

    def _chunk(ctype: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(ctype + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", crc)

    ihdr = _chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
    raw_scanline = b"\x00\x22\x66\xaa"
    idat = _chunk(b"IDAT", zlib.compress(raw_scanline))
    iend = _chunk(b"IEND", b"")
    path.write_bytes(sig + ihdr + idat + iend)
    return path


def diff_rendered_lines(before: str, after: str) -> tuple[str, str]:
    """Return ``(removed_text, added_text)`` via multiset line diff of stripped non-empty lines.

    Using a multiset (``Counter``) instead of a plain ``set`` guarantees that:
    - Unchanged static legends, ``<option>`` labels, and table headers cancel out (count ``k - k = 0``).
    - A dynamic KPI line that changes even when its bare text repeats elsewhere on the page
      still shows up cleanly in ``removed_text`` / ``added_text``.
    """
    before_lines = [ln.strip() for ln in before.splitlines() if ln.strip()]
    after_lines = [ln.strip() for ln in after.splitlines() if ln.strip()]
    removed = list((Counter(before_lines) - Counter(after_lines)).elements())
    added = list((Counter(after_lines) - Counter(before_lines)).elements())
    return "\n".join(removed), "\n".join(added)


_EXTRACT_LEAF_BLOCKS_JS = r"""
([pattern, valuePattern, minLen, maxLen, excludeSel]) => {
  const rx = new RegExp(pattern, "iu");
  const valRx = valuePattern ? new RegExp(valuePattern, "iu") : null;
  const isVisible = (el) => {
    const s = window.getComputedStyle(el);
    if (s.display === "none" || s.visibility === "hidden" || parseFloat(s.opacity) === 0) return false;
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0;
  };
  const candidates = [];
  for (const el of document.querySelectorAll("div, td, tr, p, li, span, article, section")) {
    if (excludeSel && (el.matches(excludeSel) || el.closest(excludeSel) || el.querySelector(excludeSel))) continue;
    if (!isVisible(el)) continue;
    const txt = (el.innerText || "").replace(/\s+/g, " ").trim();
    if (txt.length < minLen || txt.length > maxLen) continue;
    if (!rx.test(txt)) continue;
    if (valRx && !valRx.test(txt)) continue;
    candidates.push({el, txt});
  }
  // Keep only innermost (leaf-most) matching elements so ancestor grid wrappers never leak sibling KPIs
  const leaves = candidates.filter(
    (c) => !candidates.some((other) => other.el !== c.el && c.el.contains(other.el))
  );
  return leaves.map((c) => c.txt);
}
"""


def extract_leaf_blocks(
    page: Any,
    label_pattern: str,
    *,
    value_pattern: str = "",
    min_len: int = 4,
    max_len: int = 120,
    exclude_selectors: str = "table, form, select, h1, h2, h3, h4, h5, h6",
) -> list[str]:
    """Opaque-box extractor returning visible leaf-most KPI card/row texts matching ``label_pattern`` (+ optional ``value_pattern``)."""
    return page.evaluate(
        _EXTRACT_LEAF_BLOCKS_JS,
        [label_pattern, value_pattern, min_len, max_len, exclude_selectors],
    )

