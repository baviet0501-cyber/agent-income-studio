#!/usr/bin/env python3
"""Deterministic batch release packager for Agent Income Studio digital products.

Generates verified, reproducible release ZIP archives with exact bijective
`<slug>/manifest.json` files and SHA-256 checksums for all 3 standalone Pro apps
plus the flagship `combo-tong-ket-2026` bundle.

Zero external Python dependencies (Python 3.12 stdlib only).
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
from typing import Any
import zipfile


REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_VERSION = "2.0.0"

STANDALONE_SLUGS = (
    "billcraft-pro",
    "freelance-scope-shield-kit",
    "smallshop-profit-margin-calc",
)
COMBO_SLUG = "combo-tong-ket-2026"
CANONICAL_SLUGS = STANDALONE_SLUGS + (COMBO_SLUG,)

EXCLUDED_FILENAMES = frozenset({
    "sales_page_vietqr.html",
    "generate_workbooks.py",
    "manifest.json",
    ".DS_Store",
    "Thumbs.db",
    ".gitkeep",
    ".env",
    ".env.local",
})
EXCLUDED_SUFFIXES = frozenset({".pyc", ".pyo", ".tmp", ".swp", ".bak"})
EXCLUDED_DIRS = frozenset({"__pycache__", ".git", ".pytest_cache", ".agents"})

REQUIRED_STANDALONE_FILES = ("index.html", "USER_GUIDE.md")
REQUIRED_COMBO_FILES = (
    "So_S1a_S2a_HKD_TT152_2025.xlsx",
    "Shopee_TikTok_2026_Va_Ke_Hoach_Tet_2027.xlsx",
    "apps-script/AutoInvoiceAndDriveDelivery.gs",
    "apps-script/SETUP_GUIDE_APPS_SCRIPT.md",
    "CUSTOM_SETUP_BRIEF.md",
    "USER_GUIDE.md",
)


def _is_excluded(rel_path: Path) -> bool:
    if any(part in EXCLUDED_DIRS for part in rel_path.parts[:-1]):
        return True
    name = rel_path.name
    if name in EXCLUDED_FILENAMES:
        return True
    if rel_path.suffix.lower() in EXCLUDED_SUFFIXES:
        return True
    return False


def _iter_product_files(product_root: Path) -> list[tuple[Path, Path]]:
    """Return sorted (relative_path, abs_path) pairs for all non-excluded files."""
    if not product_root.is_dir():
        raise FileNotFoundError(f"Product directory not found: {product_root}")
    collected: list[tuple[Path, Path]] = []
    for path in product_root.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(product_root)
        if _is_excluded(rel):
            continue
        collected.append((rel, path))
    collected.sort(key=lambda item: item[0].as_posix())
    return collected


def _resolve_env(env: dict[str, str] | None, key: str, default: str = "") -> str:
    if env is not None and key in env and env[key] is not None:
        val = str(env[key]).strip()
        if val:
            return val
    os_val = os.environ.get(key, "").strip()
    return os_val if os_val else default


def _parse_zip_timestamp(built_at: str) -> tuple[int, int, int, int, int, int]:
    fallback = (2026, 11, 29, 0, 0, 0)
    try:
        iso = str(built_at or "").strip()
        if iso.endswith(("Z", "z")):
            iso = iso[:-1] + "+00:00"
        dt = datetime.fromisoformat(iso)
        if dt.tzinfo is not None:
            try:
                dt = dt.astimezone(timezone.utc)
            except OverflowError:
                return (2107, 12, 31, 23, 59, 59) if dt.year >= 2107 else (1980, 1, 1, 0, 0, 0)
        year = min(2107, max(1980, dt.year))
        day = dt.day
        if dt.month == 2 and day == 29 and not (year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)):
            day = 28
        return (year, dt.month, day, dt.hour, dt.minute, dt.second)
    except (ValueError, OverflowError):
        return fallback


def _write_deterministic_zip(
    slug: str,
    version: str,
    built_at: str,
    zip_path: Path,
    entries: list[tuple[str, Path]],
) -> dict[str, Any]:
    """Assemble a deterministic ZIP archive with exact `<slug>/manifest.json`."""
    seen: set[str] = set()
    for arcname, _ in entries:
        if arcname in seen:
            raise ValueError(f"Duplicate archive member path detected: {arcname}")
        seen.add(arcname)

    manifest_arcname = f"{slug}/manifest.json"
    if manifest_arcname in seen:
        raise ValueError(f"Archive entries must not manually include {manifest_arcname}")

    sorted_entries = sorted(entries, key=lambda pair: pair[0])
    zip_date_time = _parse_zip_timestamp(built_at)
    zip_path.parent.mkdir(parents=True, exist_ok=True)

    manifest_files: list[dict[str, Any]] = []
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for arcname, src_path in sorted_entries:
            raw = src_path.read_bytes()
            file_sha = hashlib.sha256(raw).hexdigest()
            manifest_files.append({
                "path": arcname,
                "sha256": file_sha,
                "size_bytes": len(raw),
            })
            zi = zipfile.ZipInfo(filename=arcname, date_time=zip_date_time)
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = 0o644 << 16
            zf.writestr(zi, raw)

        manifest_payload = {
            "slug": slug,
            "version": version,
            "built_at": built_at,
            "files": manifest_files,
        }
        manifest_bytes = (json.dumps(manifest_payload, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        m_zi = zipfile.ZipInfo(filename=manifest_arcname, date_time=zip_date_time)
        m_zi.compress_type = zipfile.ZIP_DEFLATED
        m_zi.external_attr = 0o644 << 16
        zf.writestr(m_zi, manifest_bytes)

    zip_bytes = zip_path.read_bytes()
    return {
        "slug": slug,
        "version": version,
        "zip_path": str(zip_path),
        "sha256": hashlib.sha256(zip_bytes).hexdigest(),
        "size_bytes": len(zip_bytes),
        "files": manifest_files,
    }


def _collect_standalone_entries(products_dir: Path, slug: str) -> list[tuple[str, Path]]:
    prod_root = products_dir / slug
    for req in REQUIRED_STANDALONE_FILES:
        if not (prod_root / req).is_file():
            raise FileNotFoundError(f"Required asset missing for '{slug}': {prod_root / req}")
    files = _iter_product_files(prod_root)
    return [(f"{slug}/{rel.as_posix()}", abs_path) for rel, abs_path in files]


def _collect_combo_entries(products_dir: Path) -> list[tuple[str, Path]]:
    combo_root = products_dir / COMBO_SLUG
    for req in REQUIRED_COMBO_FILES:
        if not (combo_root / req).is_file():
            raise FileNotFoundError(f"Required asset missing for '{COMBO_SLUG}': {combo_root / req}")

    entries: list[tuple[str, Path]] = []

    # 1. Combo-native files (.xlsx placed cleanly under workbooks/, everything else at combo root)
    for rel, abs_path in _iter_product_files(combo_root):
        if len(rel.parts) == 1 and rel.suffix.lower() == ".xlsx":
            arcname = f"{COMBO_SLUG}/workbooks/{rel.name}"
        else:
            arcname = f"{COMBO_SLUG}/{rel.as_posix()}"
        entries.append((arcname, abs_path))

    # 2. Bundle all 3 standalone Pro apps under apps/<app-slug>/ (zero path collisions)
    for app_slug in STANDALONE_SLUGS:
        app_root = products_dir / app_slug
        for req in REQUIRED_STANDALONE_FILES:
            if not (app_root / req).is_file():
                raise FileNotFoundError(f"Required app asset missing for combo bundle '{app_slug}': {app_root / req}")
        for rel, abs_path in _iter_product_files(app_root):
            arcname = f"{COMBO_SLUG}/apps/{app_slug}/{rel.as_posix()}"
            entries.append((arcname, abs_path))

    return entries


def build_all_releases(
    products_dir: Path,
    dist_dir: Path,
    env: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    """Build all 4 canonical release ZIP packages deterministically into `dist_dir`."""
    products_path = Path(products_dir)
    dist_path = Path(dist_dir)
    dist_path.mkdir(parents=True, exist_ok=True)

    version = _resolve_env(env, "AIS_RELEASE_VERSION", DEFAULT_VERSION)
    built_at = _resolve_env(
        env,
        "AIS_BUILD_TIMESTAMP",
        datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    )

    results: list[dict[str, Any]] = []
    for slug in STANDALONE_SLUGS:
        entries = _collect_standalone_entries(products_path, slug)
        zip_path = dist_path / f"{slug}-release.zip"
        results.append(_write_deterministic_zip(slug, version, built_at, zip_path, entries))

    combo_entries = _collect_combo_entries(products_path)
    combo_zip = dist_path / f"{COMBO_SLUG}-release.zip"
    results.append(_write_deterministic_zip(COMBO_SLUG, version, built_at, combo_zip, combo_entries))

    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build deterministic verified release ZIPs for Agent Income Studio products."
    )
    parser.add_argument(
        "--products-dir",
        type=Path,
        default=REPO_ROOT / "products",
        help="Path to curated products directory (default: products/).",
    )
    parser.add_argument(
        "--dist-dir",
        type=Path,
        default=REPO_ROOT / "dist",
        help="Output directory for generated *-release.zip files (default: dist/).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON array of built release metadata.",
    )
    args = parser.parse_args(argv)

    results = build_all_releases(args.products_dir, args.dist_dir)
    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        for item in results:
            print(
                f"{item['slug']:30s} v{item['version']}  "
                f"files={len(item['files']):2d}  "
                f"size={item['size_bytes']:7d}B  "
                f"sha256={item['sha256'][:16]}..."
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
