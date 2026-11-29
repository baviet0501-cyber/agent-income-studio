"""Pure-stdlib OOXML (.xlsx) structural, relationship, formula & content verifier.

Uses only ``zipfile`` and ``xml.etree.ElementTree`` (zero openpyxl/lxml).
"""

from __future__ import annotations

import posixpath
import zipfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

EXCEL_ERROR_TOKENS = ("#REF!", "#NAME?", "#DIV/0!", "#VALUE!", "#N/A", "#NUM!")

REQUIRED_OOXML_ENTRIES = (
    "[Content_Types].xml",
    "_rels/.rels",
    "xl/workbook.xml",
    "xl/_rels/workbook.xml.rels",
)


@dataclass(frozen=True)
class XlsxInspection:
    path: Path
    members: tuple[str, ...]
    sheet_names: tuple[str, ...]
    sheet_paths: tuple[str, ...]
    shared_strings: tuple[str, ...]
    formulas: tuple[str, ...]
    cell_texts: tuple[str, ...]
    all_text: str
    error_cells: tuple[str, ...]
    broken_rels: tuple[str, ...]
    oob_shared_string_refs: tuple[str, ...]
    unbalanced_formulas: tuple[str, ...]


def _local_tag(tag: str) -> str:
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def _has_balanced_parens(formula: str) -> bool:
    depth = 0
    in_quote = False
    for ch in formula:
        if ch == '"':
            in_quote = not in_quote
        elif not in_quote:
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth < 0:
                    return False
    return depth == 0 and not in_quote


def _resolve_rel_target(rels_member: str, target: str) -> str:
    if target.startswith("/"):
        return target.lstrip("/")
    # rels_member is e.g. "_rels/.rels" -> base "" or "xl/_rels/workbook.xml.rels" -> base "xl"
    parts = rels_member.split("/")
    if "_rels" in parts:
        idx = parts.index("_rels")
        base = "/".join(parts[:idx])
    else:
        base = posixpath.dirname(rels_member)
    joined = posixpath.join(base, target) if base else target
    return posixpath.normpath(joined).lstrip("/")


def inspect_xlsx(xlsx_path: Path, req_tag: str = "[F14]") -> XlsxInspection:
    """Inspect an OOXML ``.xlsx`` workbook, raising ``AssertionError`` on structural failure."""
    if not xlsx_path.exists():
        raise AssertionError(f"{req_tag} Required workbook missing: {xlsx_path}")
    if not zipfile.is_zipfile(xlsx_path):
        raise AssertionError(f"{req_tag} File is not a valid ZIP/OOXML archive: {xlsx_path}")

    with zipfile.ZipFile(xlsx_path, "r") as zf:
        corrupt = zf.testzip()
        if corrupt is not None:
            raise AssertionError(f"{req_tag} Corrupt ZIP entry {corrupt!r} in {xlsx_path}")

        members = tuple(zf.namelist())
        member_set = set(members)

        for required in REQUIRED_OOXML_ENTRIES:
            if required not in member_set:
                raise AssertionError(
                    f"{req_tag} Missing mandatory OOXML member {required!r} in {xlsx_path.name}; "
                    f"found={sorted(members)[:15]}"
                )

        # Parse EVERY .xml and .rels member to verify strict well-formed XML
        parsed_xml: dict[str, ET.Element] = {}
        for name in members:
            if name.endswith(".xml") or name.endswith(".rels"):
                raw = zf.read(name)
                try:
                    parsed_xml[name] = ET.fromstring(raw)
                except ET.ParseError as exc:
                    raise AssertionError(
                        f"{req_tag} Malformed XML in {xlsx_path.name}:{name}: {exc}"
                    ) from exc

        # Validate relationships resolve to existing ZIP entries
        broken_rels: list[str] = []
        for rels_name, root in parsed_xml.items():
            if not rels_name.endswith(".rels"):
                continue
            for rel in root.iter():
                if _local_tag(rel.tag) != "Relationship":
                    continue
                if rel.attrib.get("TargetMode", "").lower() == "external":
                    continue
                target = rel.attrib.get("Target", "")
                if not target:
                    broken_rels.append(f"{rels_name}:<empty>")
                    continue
                resolved = _resolve_rel_target(rels_name, target)
                if resolved not in member_set:
                    broken_rels.append(f"{rels_name} -> {target} (resolved {resolved})")

        # Parse sharedStrings.xml if present
        shared_strings: list[str] = []
        if "xl/sharedStrings.xml" in parsed_xml:
            ss_root = parsed_xml["xl/sharedStrings.xml"]
            for si in ss_root.iter():
                if _local_tag(si.tag) == "si":
                    parts = [
                        t.text or ""
                        for t in si.iter()
                        if _local_tag(t.tag) == "t"
                    ]
                    shared_strings.append("".join(parts))

        # Parse workbook sheet names
        wb_root = parsed_xml["xl/workbook.xml"]
        sheet_names: list[str] = []
        for elem in wb_root.iter():
            if _local_tag(elem.tag) == "sheet":
                name = elem.attrib.get("name", "")
                if name:
                    sheet_names.append(name)

        sheet_paths = sorted(
            m for m in members if m.startswith("xl/worksheets/") and m.endswith(".xml")
        )
        if not sheet_paths:
            raise AssertionError(
                f"{req_tag} Workbook {xlsx_path.name} has zero worksheet XML files under xl/worksheets/"
            )

        formulas: list[str] = []
        unbalanced_formulas: list[str] = []
        cell_texts: list[str] = []
        error_cells: list[str] = []
        oob_refs: list[str] = []

        for sp in sheet_paths:
            s_root = parsed_xml[sp]
            for cell in s_root.iter():
                if _local_tag(cell.tag) != "c":
                    continue
                ref = cell.attrib.get("r", "?")
                cell_type = cell.attrib.get("t", "")

                for child in cell:
                    ctag = _local_tag(child.tag)
                    if ctag == "f":
                        ftext = (child.text or "").strip()
                        if ftext:
                            formulas.append(ftext)
                            if not _has_balanced_parens(ftext):
                                unbalanced_formulas.append(f"{sp}:{ref}={ftext}")
                            if any(tok in ftext for tok in EXCEL_ERROR_TOKENS):
                                error_cells.append(f"{sp}:{ref}=formula:{ftext}")
                    elif ctag == "v":
                        val = (child.text or "").strip()
                        if cell_type == "s":
                            try:
                                idx = int(val)
                            except ValueError:
                                oob_refs.append(f"{sp}:{ref}=non-int({val!r})")
                            else:
                                if idx < 0 or idx >= len(shared_strings):
                                    oob_refs.append(
                                        f"{sp}:{ref}=idx({idx})>=len({len(shared_strings)})"
                                    )
                                else:
                                    txt = shared_strings[idx]
                                    cell_texts.append(txt)
                                    if any(tok in txt for tok in EXCEL_ERROR_TOKENS):
                                        error_cells.append(f"{sp}:{ref}={txt}")
                        elif cell_type == "e":
                            error_cells.append(f"{sp}:{ref}={val}")
                            cell_texts.append(val)
                        else:
                            if val:
                                cell_texts.append(val)
                                if any(tok in val for tok in EXCEL_ERROR_TOKENS):
                                    error_cells.append(f"{sp}:{ref}={val}")
                    elif ctag == "is":
                        inline_txt = "".join(
                            t.text or "" for t in child.iter() if _local_tag(t.tag) == "t"
                        )
                        if inline_txt:
                            cell_texts.append(inline_txt)
                            if any(tok in inline_txt for tok in EXCEL_ERROR_TOKENS):
                                error_cells.append(f"{sp}:{ref}={inline_txt}")

        all_text = "\n".join(sheet_names + shared_strings + cell_texts)
        return XlsxInspection(
            path=xlsx_path,
            members=members,
            sheet_names=tuple(sheet_names),
            sheet_paths=tuple(sheet_paths),
            shared_strings=tuple(shared_strings),
            formulas=tuple(formulas),
            cell_texts=tuple(cell_texts),
            all_text=all_text,
            error_cells=tuple(error_cells),
            broken_rels=tuple(broken_rels),
            oob_shared_string_refs=tuple(oob_refs),
            unbalanced_formulas=tuple(unbalanced_formulas),
        )
