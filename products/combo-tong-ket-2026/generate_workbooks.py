#!/usr/bin/env python3
"""Pure-Python stdlib ECMA-376 OOXML (.xlsx) generator for Combo Tong Ket 2026 & Tet 2027.

Zero external dependencies (Python 3.12 stdlib only). Produces deterministic,
Excel & Google Sheets compliant .xlsx workbooks with genuine formulas and
exact pre-evaluated cached values.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape
import zipfile


FIXED_ZIP_TIME = (2026, 11, 29, 0, 0, 0)

DISCLAIMER_TEXT = (
    "LƯU Ý PHÁP LÝ: Bảng tính này là công cụ ước tính & hỗ trợ ghi sổ tham khảo, "
    "KHÔNG thay thế tư vấn thuế/pháp lý. Luôn đối chiếu và xác nhận hồ sơ kê khai chính thức "
    "tại https://thuedientu.gdt.gov.vn hoặc ứng dụng eTax Mobile. | "
    "LEGAL DISCLAIMER: Reference estimation & bookkeeping tool only, not legal/tax advice. "
    "Confirm official filings on thuedientu.gdt.gov.vn / eTax Mobile."
)

# Style indices matching build_styles_xml()
S_DEFAULT = 0
S_BANNER_INDIGO = 1
S_SUBTITLE = 2
S_TH_INDIGO = 3
S_TEXT = 4
S_TEXT_BOLD = 5
S_INT = 6
S_INT_BOLD = 7
S_PCT = 8
S_PCT_BOLD = 9
S_TOTAL_LABEL = 10
S_TOTAL_INT = 11
S_TOTAL_PCT = 12
S_INPUT_TEXT = 13
S_INPUT_INT = 14
S_INPUT_PCT = 15
S_DISCLAIMER = 16
S_OK_TEXT = 17
S_OK_INT = 18
S_WARN_TEXT = 19
S_WARN_INT = 20
S_SECTION = 21
S_BANNER_TEAL = 22
S_TH_TEAL = 23
S_ROAS = 24
S_CENTER = 25


def excel_round(val: float, digits: int = 0) -> int | float:
    """Round half away from zero to match Microsoft Excel's ROUND(x, digits)."""
    q = Decimal("1") if digits == 0 else Decimal("1").scaleb(-digits)
    d = Decimal(str(val)).quantize(q, rounding=ROUND_HALF_UP)
    return int(d) if digits == 0 else float(d)


def col_letter(col_idx: int) -> str:
    """Convert 1-based column index to Excel column letters (1 -> A, 27 -> AA)."""
    out: list[str] = []
    n = col_idx
    while n > 0:
        n, rem = divmod(n - 1, 26)
        out.append(chr(65 + rem))
    return "".join(reversed(out))


def col_index(letters: str) -> int:
    """Convert Excel column letters to 1-based column index (A -> 1, AA -> 27)."""
    idx = 0
    for ch in letters:
        idx = idx * 26 + (ord(ch.upper()) - 64)
    return idx


def parse_cell_ref(ref: str) -> tuple[int, int]:
    """Parse an A1 cell reference into 1-based (row, col)."""
    i = 0
    while i < len(ref) and ref[i].isalpha():
        i += 1
    return int(ref[i:]), col_index(ref[:i])


def parse_range_ref(ref_range: str) -> tuple[int, int, int, int]:
    """Parse an A1:B2 range into normalized 1-based (r1, c1, r2, c2)."""
    parts = ref_range.split(":")
    r1, c1 = parse_cell_ref(parts[0])
    r2, c2 = parse_cell_ref(parts[1]) if len(parts) > 1 else (r1, c1)
    return min(r1, r2), min(c1, c2), max(r1, r2), max(c1, c2)


def cell_ref(row: int, col: int) -> str:
    return f"{col_letter(col)}{row}"


def xml_attr(val: str) -> str:
    return escape(val, {'"': "&quot;"})


@dataclass
class Cell:
    row: int
    col: int
    value: Any = None
    formula: str | None = None
    style: int = S_TEXT


@dataclass
class SheetBuilder:
    name: str
    col_widths: list[float]
    freeze_row: int = 0
    cells: dict[tuple[int, int], Cell] = field(default_factory=dict)
    row_heights: dict[int, float] = field(default_factory=dict)
    merges: list[str] = field(default_factory=list)

    def set_val(self, row: int, col: int, value: Any, style: int = S_TEXT) -> None:
        self.cells[(row, col)] = Cell(row=row, col=col, value=value, formula=None, style=style)

    def set_formula(self, row: int, col: int, formula: str, cached: Any, style: int = S_INT) -> None:
        clean = formula[1:] if formula.startswith("=") else formula
        self.cells[(row, col)] = Cell(row=row, col=col, value=cached, formula=clean, style=style)

    def set_height(self, row: int, height: float) -> None:
        self.row_heights[row] = height

    def merge(self, ref_range: str) -> None:
        self.merges.append(ref_range)

    def set_banner(self, max_col: int, title: str, subtitle: str, style_banner: int) -> None:
        end_col = col_letter(max_col)
        self.set_val(1, 1, title, style_banner)
        self.merge(f"A1:{end_col}1")
        self.set_height(1, 30)
        self.set_val(2, 1, subtitle, S_SUBTITLE)
        self.merge(f"A2:{end_col}2")
        self.set_height(2, 20)


class SharedStrings:
    def __init__(self) -> None:
        self._index: dict[str, int] = {}
        self._items: list[str] = []
        self.total_count: int = 0

    def add(self, text: str) -> int:
        self.total_count += 1
        idx = self._index.get(text)
        if idx is None:
            idx = len(self._items)
            self._index[text] = idx
            self._items.append(text)
        return idx

    def to_xml(self) -> str:
        parts = [
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
            (
                '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
                f'count="{self.total_count}" uniqueCount="{len(self._items)}">'
            ),
        ]
        for s in self._items:
            parts.append(f'<si><t xml:space="preserve">{escape(s)}</t></si>')
        parts.append("</sst>")
        return "".join(parts)


def build_styles_xml() -> str:
    # ECMA-376 strict child order:
    # numFmts -> fonts -> fills -> borders -> cellStyleXfs -> cellXfs -> cellStyles
    # Mandatory Excel Fill 0 (none) and Fill 1 (gray125); user fills start at index 2.
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<numFmts count="3">'
        '<numFmt numFmtId="164" formatCode="#,##0"/>'
        '<numFmt numFmtId="165" formatCode="0.0%"/>'
        '<numFmt numFmtId="166" formatCode="0.00&quot;x&quot;"/>'
        "</numFmts>"
        '<fonts count="8">'
        '<font><sz val="10"/><color rgb="FF0F172A"/><name val="Calibri"/></font>'                     # 0 default
        '<font><b/><sz val="13"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font>'                # 1 banner
        '<font><i/><sz val="10"/><color rgb="FF475569"/><name val="Calibri"/></font>'                # 2 subtitle
        '<font><b/><sz val="10"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font>'                # 3 table header
        '<font><b/><sz val="10"/><color rgb="FF0F172A"/><name val="Calibri"/></font>'                # 4 bold dark
        '<font><sz val="10"/><color rgb="FF1D4ED8"/><name val="Calibri"/></font>'                    # 5 blue input
        '<font><b/><sz val="10"/><color rgb="FF065F46"/><name val="Calibri"/></font>'                # 6 green ok
        '<font><b/><sz val="10"/><color rgb="FF991B1B"/><name val="Calibri"/></font>'                # 7 red warn
        "</fonts>"
        '<fills count="12">'
        '<fill><patternFill patternType="none"/></fill>'                                             # 0 mandatory none
        '<fill><patternFill patternType="gray125"/></fill>'                                          # 1 mandatory gray125
        '<fill><patternFill patternType="solid"><fgColor rgb="FF1E1B4B"/><bgColor indexed="64"/></patternFill></fill>'  # 2 indigo banner
        '<fill><patternFill patternType="solid"><fgColor rgb="FF312E81"/><bgColor indexed="64"/></patternFill></fill>'  # 3 indigo header
        '<fill><patternFill patternType="solid"><fgColor rgb="FFEEF2FF"/><bgColor indexed="64"/></patternFill></fill>'  # 4 total tint
        '<fill><patternFill patternType="solid"><fgColor rgb="FFFEF3C7"/><bgColor indexed="64"/></patternFill></fill>'  # 5 amber disclaimer
        '<fill><patternFill patternType="solid"><fgColor rgb="FFECFDF5"/><bgColor indexed="64"/></patternFill></fill>'  # 6 green ok
        '<fill><patternFill patternType="solid"><fgColor rgb="FFFEF2F2"/><bgColor indexed="64"/></patternFill></fill>'  # 7 red warn
        '<fill><patternFill patternType="solid"><fgColor rgb="FFF8FAFC"/><bgColor indexed="64"/></patternFill></fill>'  # 8 section/subtitle
        '<fill><patternFill patternType="solid"><fgColor rgb="FFEFF6FF"/><bgColor indexed="64"/></patternFill></fill>'  # 9 blue input
        '<fill><patternFill patternType="solid"><fgColor rgb="FF0F766E"/><bgColor indexed="64"/></patternFill></fill>'  # 10 teal banner
        '<fill><patternFill patternType="solid"><fgColor rgb="FF115E59"/><bgColor indexed="64"/></patternFill></fill>'  # 11 teal header
        "</fills>"
        '<borders count="3">'
        "<border><left/><right/><top/><bottom/><diagonal/></border>"                                 # 0 none
        '<border><left style="thin"><color rgb="FFCBD5E1"/></left>'
        '<right style="thin"><color rgb="FFCBD5E1"/></right>'
        '<top style="thin"><color rgb="FFCBD5E1"/></top>'
        '<bottom style="thin"><color rgb="FFCBD5E1"/></bottom><diagonal/></border>'                  # 1 thin grid
        '<border><left style="thin"><color rgb="FF94A3B8"/></left>'
        '<right style="thin"><color rgb="FF94A3B8"/></right>'
        '<top style="medium"><color rgb="FF334155"/></top>'
        '<bottom style="double"><color rgb="FF334155"/></bottom><diagonal/></border>'                # 2 total border
        "</borders>"
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        '<cellXfs count="26">'
        # 0 S_DEFAULT
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
        # 1 S_BANNER_INDIGO
        '<xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1" applyAlignment="1"><alignment horizontal="left" vertical="center" wrapText="1"/></xf>'
        # 2 S_SUBTITLE
        '<xf numFmtId="0" fontId="2" fillId="8" borderId="0" xfId="0" applyFont="1" applyFill="1" applyAlignment="1"><alignment horizontal="left" vertical="center" wrapText="1"/></xf>'
        # 3 S_TH_INDIGO
        '<xf numFmtId="0" fontId="3" fillId="3" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center" wrapText="1"/></xf>'
        # 4 S_TEXT
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1" applyAlignment="1"><alignment horizontal="left" vertical="center" wrapText="1"/></xf>'
        # 5 S_TEXT_BOLD
        '<xf numFmtId="0" fontId="4" fillId="0" borderId="1" xfId="0" applyFont="1" applyBorder="1" applyAlignment="1"><alignment horizontal="left" vertical="center" wrapText="1"/></xf>'
        # 6 S_INT
        '<xf numFmtId="164" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="center"/></xf>'
        # 7 S_INT_BOLD
        '<xf numFmtId="164" fontId="4" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyFont="1" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="center"/></xf>'
        # 8 S_PCT
        '<xf numFmtId="165" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="center"/></xf>'
        # 9 S_PCT_BOLD
        '<xf numFmtId="165" fontId="4" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyFont="1" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="center"/></xf>'
        # 10 S_TOTAL_LABEL
        '<xf numFmtId="0" fontId="4" fillId="4" borderId="2" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="left" vertical="center"/></xf>'
        # 11 S_TOTAL_INT
        '<xf numFmtId="164" fontId="4" fillId="4" borderId="2" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="center"/></xf>'
        # 12 S_TOTAL_PCT
        '<xf numFmtId="165" fontId="4" fillId="4" borderId="2" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="center"/></xf>'
        # 13 S_INPUT_TEXT
        '<xf numFmtId="0" fontId="5" fillId="9" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="left" vertical="center" wrapText="1"/></xf>'
        # 14 S_INPUT_INT
        '<xf numFmtId="164" fontId="5" fillId="9" borderId="1" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="center"/></xf>'
        # 15 S_INPUT_PCT
        '<xf numFmtId="165" fontId="5" fillId="9" borderId="1" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="center"/></xf>'
        # 16 S_DISCLAIMER
        '<xf numFmtId="0" fontId="4" fillId="5" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="left" vertical="center" wrapText="1"/></xf>'
        # 17 S_OK_TEXT
        '<xf numFmtId="0" fontId="6" fillId="6" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="left" vertical="center" wrapText="1"/></xf>'
        # 18 S_OK_INT
        '<xf numFmtId="164" fontId="6" fillId="6" borderId="1" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="center"/></xf>'
        # 19 S_WARN_TEXT
        '<xf numFmtId="0" fontId="7" fillId="7" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="left" vertical="center" wrapText="1"/></xf>'
        # 20 S_WARN_INT
        '<xf numFmtId="164" fontId="7" fillId="7" borderId="1" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="center"/></xf>'
        # 21 S_SECTION
        '<xf numFmtId="0" fontId="4" fillId="8" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="left" vertical="center"/></xf>'
        # 22 S_BANNER_TEAL
        '<xf numFmtId="0" fontId="1" fillId="10" borderId="0" xfId="0" applyFont="1" applyFill="1" applyAlignment="1"><alignment horizontal="left" vertical="center" wrapText="1"/></xf>'
        # 23 S_TH_TEAL
        '<xf numFmtId="0" fontId="3" fillId="11" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center" wrapText="1"/></xf>'
        # 24 S_ROAS
        '<xf numFmtId="166" fontId="4" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyFont="1" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="center"/></xf>'
        # 25 S_CENTER
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>'
        "</cellXfs>"
        '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
        "</styleSheet>"
    )


def build_sheet_xml(sheet: SheetBuilder, sst: SharedStrings, is_first: bool) -> str:
    max_row = max((r for r, _ in sheet.cells), default=1)
    max_col = max((c for _, c in sheet.cells), default=1)
    max_col = max(max_col, len(sheet.col_widths))

    merged_rows: set[int] = set()
    for mref in sheet.merges:
        r1, _c1, r2, c2 = parse_range_ref(mref)
        if r2 > max_row:
            max_row = r2
        if c2 > max_col:
            max_col = c2
        for mr in range(r1, r2 + 1):
            merged_rows.add(mr)

    if sheet.row_heights:
        max_row = max(max_row, max(sheet.row_heights.keys()))

    dim_ref = f"A1:{col_letter(max_col)}{max_row}"

    parts: list[str] = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">',
        f'<dimension ref="{dim_ref}"/>',
    ]

    # 2. sheetViews
    tab_sel = ' tabSelected="1"' if is_first else ""
    if sheet.freeze_row > 0:
        parts.append(
            f'<sheetViews><sheetView{tab_sel} workbookViewId="0">'
            f'<pane ySplit="{sheet.freeze_row}" topLeftCell="A{sheet.freeze_row + 1}" '
            f'activePane="bottomLeft" state="frozen"/>'
            f"</sheetView></sheetViews>"
        )
    else:
        parts.append(f'<sheetViews><sheetView{tab_sel} workbookViewId="0"/></sheetViews>')

    # 3. sheetFormatPr
    parts.append('<sheetFormatPr defaultRowHeight="20"/>')

    # 4. cols
    parts.append("<cols>")
    for idx, width in enumerate(sheet.col_widths, start=1):
        parts.append(f'<col min="{idx}" max="{idx}" width="{width:.1f}" customWidth="1"/>')
    parts.append("</cols>")

    # 5. sheetData (strictly ascending rows & strictly ascending columns; preserves merged & custom-height rows)
    rows_map: dict[int, list[Cell]] = {}
    for cell in sheet.cells.values():
        rows_map.setdefault(cell.row, []).append(cell)

    all_rows = sorted(set(rows_map.keys()) | set(sheet.row_heights.keys()) | merged_rows)

    parts.append("<sheetData>")
    for r in all_rows:
        ht_attr = ""
        if r in sheet.row_heights:
            ht_attr = f' ht="{sheet.row_heights[r]:.1f}" customHeight="1"'
        row_cells = rows_map.get(r)
        if not row_cells:
            parts.append(f'<row r="{r}"{ht_attr}/>')
            continue
        parts.append(f'<row r="{r}"{ht_attr}>')
        for cell in sorted(row_cells, key=lambda c: c.col):
            ref = cell_ref(cell.row, cell.col)
            if cell.formula is not None:
                f_xml = escape(cell.formula)
                if isinstance(cell.value, str):
                    parts.append(
                        f'<c r="{ref}" s="{cell.style}" t="str">'
                        f"<f>{f_xml}</f><v>{escape(cell.value)}</v></c>"
                    )
                else:
                    num_val = 0 if cell.value is None else cell.value
                    parts.append(
                        f'<c r="{ref}" s="{cell.style}">'
                        f"<f>{f_xml}</f><v>{num_val}</v></c>"
                    )
            else:
                if cell.value is None or cell.value == "":
                    parts.append(f'<c r="{ref}" s="{cell.style}"/>')
                elif isinstance(cell.value, bool):
                    parts.append(f'<c r="{ref}" s="{cell.style}" t="b"><v>{1 if cell.value else 0}</v></c>')
                elif isinstance(cell.value, (int, float)):
                    parts.append(f'<c r="{ref}" s="{cell.style}"><v>{cell.value}</v></c>')
                else:
                    s_idx = sst.add(str(cell.value))
                    parts.append(f'<c r="{ref}" s="{cell.style}" t="s"><v>{s_idx}</v></c>')
        parts.append("</row>")
    parts.append("</sheetData>")

    # 6. mergeCells (optional, strictly after sheetData)
    if sheet.merges:
        parts.append(f'<mergeCells count="{len(sheet.merges)}">')
        for mref in sheet.merges:
            parts.append(f'<mergeCell ref="{mref}"/>')
        parts.append("</mergeCells>")

    # 7. pageMargins & 8. pageSetup (A4 Landscape)
    parts.append('<pageMargins left="0.4" right="0.4" top="0.5" bottom="0.5" header="0.25" footer="0.25"/>')
    parts.append('<pageSetup orientation="landscape" paperSize="9"/>')
    parts.append("</worksheet>")
    return "".join(parts)


def write_xlsx(path: Path, title: str, sheets: list[SheetBuilder]) -> None:
    sst = SharedStrings()
    sheet_xmls = [
        build_sheet_xml(sh, sst, is_first=(idx == 0))
        for idx, sh in enumerate(sheets)
    ]

    content_types_overrides = [
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>',
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>',
        '<Override PartName="/xl/sharedStrings.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"/>',
        '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>',
        '<Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>',
    ]
    for i in range(1, len(sheets) + 1):
        content_types_overrides.append(
            f'<Override PartName="/xl/worksheets/sheet{i}.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        )

    content_types_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        + "".join(content_types_overrides)
        + "</Types>"
    )

    root_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>'
        '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/>'
        "</Relationships>"
    )

    wb_sheets_xml = "".join(
        f'<sheet name="{xml_attr(sh.name)}" sheetId="{i}" r:id="rId{i}"/>'
        for i, sh in enumerate(sheets, start=1)
    )
    workbook_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        "<workbookPr defaultThemeVersion=\"166925\"/>"
        "<bookViews><workbookView xWindow=\"0\" yWindow=\"0\" windowWidth=\"24000\" windowHeight=\"14000\"/></bookViews>"
        f"<sheets>{wb_sheets_xml}</sheets>"
        '<calcPr calcId="191029" fullCalcOnLoad="1"/>'
        "</workbook>"
    )

    wb_rels_parts = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">',
    ]
    for i in range(1, len(sheets) + 1):
        wb_rels_parts.append(
            f'<Relationship Id="rId{i}" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
            f'Target="worksheets/sheet{i}.xml"/>'
        )
    s_rid = len(sheets) + 1
    ss_rid = len(sheets) + 2
    wb_rels_parts.append(
        f'<Relationship Id="rId{s_rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
    )
    wb_rels_parts.append(
        f'<Relationship Id="rId{ss_rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/sharedStrings" Target="sharedStrings.xml"/>'
    )
    wb_rels_parts.append("</Relationships>")
    workbook_rels_xml = "".join(wb_rels_parts)

    core_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/" '
        'xmlns:dcterms="http://purl.org/dc/terms/" '
        'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
        f"<dc:title>{escape(title)}</dc:title>"
        "<dc:creator>Agent Income Studio</dc:creator>"
        "<cp:lastModifiedBy>Agent Income Studio</cp:lastModifiedBy>"
        '<dcterms:created xsi:type="dcterms:W3CDTF">2026-11-29T00:00:00Z</dcterms:created>'
        '<dcterms:modified xsi:type="dcterms:W3CDTF">2026-11-29T00:00:00Z</dcterms:modified>'
        "</cp:coreProperties>"
    )

    app_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties">'
        "<Application>Agent Income Studio OOXML Generator</Application>"
        "</Properties>"
    )

    parts_map: dict[str, bytes] = {
        "[Content_Types].xml": content_types_xml.encode("utf-8"),
        "_rels/.rels": root_rels_xml.encode("utf-8"),
        "docProps/app.xml": app_xml.encode("utf-8"),
        "docProps/core.xml": core_xml.encode("utf-8"),
        "xl/_rels/workbook.xml.rels": workbook_rels_xml.encode("utf-8"),
        "xl/sharedStrings.xml": sst.to_xml().encode("utf-8"),
        "xl/styles.xml": build_styles_xml().encode("utf-8"),
        "xl/workbook.xml": workbook_xml.encode("utf-8"),
    }
    for idx, sxml in enumerate(sheet_xmls, start=1):
        parts_map[f"xl/worksheets/sheet{idx}.xml"] = sxml.encode("utf-8")

    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for arcname in sorted(parts_map.keys()):
            zi = zipfile.ZipInfo(filename=arcname, date_time=FIXED_ZIP_TIME)
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = 0o644 << 16
            zf.writestr(zi, parts_map[arcname])


# =============================================================================
# WORKBOOK 1: So_S1a_S2a_HKD_TT152_2025.xlsx
# =============================================================================

def build_workbook_hkd_2026(out_path: Path) -> Path:
    # --- Sheet 1: Huong_Dan ---
    sh1 = SheetBuilder("Huong_Dan", [26, 32, 22, 24, 24, 26], freeze_row=0)
    sh1.set_banner(
        6,
        "BỘ SỔ KẾ TOÁN HỘ KINH DOANH 2026 (S1a-HKD & S2a-HKD · TT 152/2025/TT-BTC)",
        "Agent Income Studio · Combo Tổng Kết 2026 & Tết 2027 · Tương thích Excel & Google Sheets",
        S_BANNER_INDIGO,
    )
    sh1.set_val(4, 1, DISCLAIMER_TEXT, S_DISCLAIMER)
    sh1.merge("A4:F5")
    sh1.set_height(4, 28)
    sh1.set_height(5, 28)

    sh1.set_val(7, 1, "THÔNG TIN HỘ KINH DOANH (Ô chữ xanh là ô bạn tự nhập)", S_SECTION)
    sh1.merge("A7:F7")
    profile_rows = [
        (8, "Tên Hộ Kinh Doanh:", "[Điền tên Hộ Kinh Doanh của bạn]", "Mã số thuế (MST):", "[Điền MST 10 số]"),
        (9, "Kỳ kế toán:", "Năm 2026 (01/01/2026 – 31/12/2026)", "Hạn thông báo / quyết toán:", "Trước 31/01/2027"),
        (10, "Chủ Hộ Kinh Doanh:", "[Điền họ tên chủ HKD]", "Tài khoản ngân hàng HKD:", "[Ngân hàng · STK · Tên chủ TK]"),
    ]
    for r, l1, v1, l2, v2 in profile_rows:
        sh1.set_val(r, 1, l1, S_TEXT_BOLD)
        sh1.set_val(r, 2, v1, S_INPUT_TEXT)
        sh1.merge(f"B{r}:C{r}")
        sh1.set_val(r, 4, l2, S_TEXT_BOLD)
        sh1.set_val(r, 5, v2, S_INPUT_TEXT)
        sh1.merge(f"E{r}:F{r}")

    sh1.set_val(12, 1, "BẢNG TRA CỨU NGƯỠNG THUẾ HKD NĂM 2026 (NĐ 68/141/2026 · TT 152/2025 · NQ 43/2026)", S_SECTION)
    sh1.merge("A12:F12")
    headers_reg = ["Mức doanh thu năm 2026", "Nghĩa vụ thuế GTGT & TNCN", "Sổ bắt buộc (TT 152/2025)", "Ưu đãi giảm 30% TNCN", "Thuế sàn 1.5% (NĐ 117)", "Ghi chú hành động"]
    for c, h in enumerate(headers_reg, start=1):
        sh1.set_val(13, c, h, S_TH_INDIGO)
    sh1.set_height(13, 24)
    reg_rows = [
        ("<= 1 tỷ VNĐ", "Miễn thuế GTGT & TNCN (NĐ 68/141/2026)", "S1a-HKD", "Miễn thuế", "Được lập hồ sơ hoàn 1.5%", "Thông báo doanh thu trước 31/01/2027"),
        ("> 1 tỷ – <= 3 tỷ VNĐ", "Kê khai theo tỷ lệ doanh thu (hoặc LN)", "S2a-HKD", "CÓ (Giảm 30% TNCN KD)", "Bù trừ / hoàn phần nộp thừa", "Ghi nhận chi tiết từng nhóm ngành"),
        ("> 3 tỷ – <= 10 tỷ VNĐ", "Phương pháp thu nhập tính thuế", "S2b–S2e-HKD", "CÓ (Giảm 30% TNCN KD)", "Bù trừ khi quyết toán", "Lưu đủ hóa đơn đầu vào & chi phí"),
        ("> 10 tỷ VNĐ", "Phương pháp thu nhập tính thuế", "S2b–S2e-HKD", "Không áp dụng (> 10 tỷ)", "Bù trừ khi quyết toán", "Cân nhắc tư vấn kế toán chuyên sâu"),
    ]
    for idx, row_vals in enumerate(reg_rows, start=14):
        sh1.set_height(idx, 24)
        for c, val in enumerate(row_vals, start=1):
            sh1.set_val(idx, c, val, S_OK_TEXT if idx == 14 and c in (2, 3) else S_TEXT)

    sh1.set_val(19, 1, "HƯỚNG DẪN NHANH 4 BƯỚC / 4-STEP QUICK START", S_SECTION)
    sh1.merge("A19:F19")
    steps = [
        (20, "Bước 1 / Step 1", "Nhập doanh thu từng đợt đối soát Shopee, TikTok, Facebook/Zalo, Offline vào sheet S1a_HKD_Mien_Thue (nếu tổng <= 1 tỷ)."),
        (21, "Bước 2 / Step 2", "Nếu tổng doanh thu năm 2026 vượt 1 tỷ VNĐ, nhập sổ doanh thu theo nhóm ngành tại sheet S2a_HKD_Doanh_Thu để tự tính VAT, TNCN và giảm 30%."),
        (22, "Bước 3 / Step 3", "Mở sheet Tong_Hop_1Ty_Hoan_Thue để xem tự động tình trạng Miễn thuế / Phải nộp, số tiền hoàn thuế sàn 1.5% và tham chiếu TNCN 5 bậc 2026."),
        (23, "Bước 4 / Step 4", "Đối chiếu số liệu thực tế với chứng từ khấu trừ của sàn TMĐT và nộp hồ sơ chính thức trên thuedientu.gdt.gov.vn hoặc eTax Mobile."),
    ]
    for r, st, desc in steps:
        sh1.set_val(r, 1, st, S_TEXT_BOLD)
        sh1.set_val(r, 2, desc, S_TEXT)
        sh1.merge(f"B{r}:F{r}")
        sh1.set_height(r, 24)

    sh1.set_val(26, 1, "LIÊN KẾT TỔNG QUAN TỰ ĐỘNG (LIVE DASHBOARD LINKS)", S_SECTION)
    sh1.merge("A26:F26")
    sh1.set_val(27, 1, "Tổng doanh thu Sổ S1a-HKD (VNĐ)", S_TEXT_BOLD)
    sh1.set_formula(27, 2, "S1a_HKD_Mien_Thue!F26", 760000000, S_INT_BOLD)
    sh1.set_val(28, 1, "Tổng doanh thu Sổ S2a-HKD (VNĐ)", S_TEXT_BOLD)
    sh1.set_formula(28, 2, "S2a_HKD_Doanh_Thu!F21", 1850000000, S_INT_BOLD)
    sh1.set_val(29, 1, "Sổ đề xuất theo tổng hợp S1a (TT 152)", S_TEXT_BOLD)
    sh1.set_formula(29, 2, "Tong_Hop_1Ty_Hoan_Thue!C15", "S1a-HKD", S_OK_TEXT)

    # --- Sheet 2: S1a_HKD_Mien_Thue ---
    sh2 = SheetBuilder("S1a_HKD_Mien_Thue", [6, 13, 20, 16, 30, 18, 18, 18, 24], freeze_row=4)
    sh2.set_banner(
        9,
        "SỔ S1a-HKD — SỔ CHI TIẾT DOANH THU BÁN HÀNG HÓA, DỊCH VỤ (MIỄN THUẾ ≤ 1 TỶ · TT 152/2025)",
        "Áp dụng cho HKD có tổng doanh thu năm 2026 <= 1 tỷ VNĐ · Đối chiếu hoàn thuế sàn 1.5% tại thuedientu.gdt.gov.vn / eTax Mobile",
        S_BANNER_INDIGO,
    )
    s1a_headers = [
        "STT", "Ngày chứng từ", "Số chứng từ / Đợt đối soát", "Kênh bán hàng",
        "Diễn giải", "Doanh thu bán hàng (VNĐ)", "Thuế sàn 1.5% đã khấu trừ (VNĐ)",
        "Doanh thu thực nhận (VNĐ)", "Ghi chú"
    ]
    for c, h in enumerate(s1a_headers, start=1):
        sh2.set_val(4, c, h, S_TH_INDIGO)
    sh2.set_height(4, 28)

    s1a_sample = [
        (1, "2026-01-31", "SP-2026-Q1", "Shopee", "Đối soát doanh thu Shopee Quý 1/2026", 85000000, "Sàn khấu trừ 1.5%"),
        (2, "2026-02-28", "TT-2026-Q1", "TikTok", "Đối soát doanh thu TikTok Shop Quý 1/2026", 45000000, "Sàn khấu trừ 1.5%"),
        (3, "2026-03-31", "FB-2026-H1", "Facebook_Zalo", "Bán lẻ qua Fanpage & Zalo nửa đầu năm", 50000000, "Khách chuyển khoản trực tiếp"),
        (4, "2026-04-30", "SP-2026-Q2", "Shopee", "Đối soát doanh thu Shopee Quý 2/2026", 95000000, "Sàn khấu trừ 1.5%"),
        (5, "2026-05-31", "TT-2026-Q2", "TikTok", "Đối soát doanh thu TikTok Shop Quý 2/2026", 55000000, "Sàn khấu trừ 1.5%"),
        (6, "2026-06-30", "OFF-2026-H1", "Offline", "Doanh thu bán tại cửa hàng H1/2026", 30000000, "Biên nhận bán lẻ"),
        (7, "2026-07-31", "SP-2026-Q3", "Shopee", "Đối soát doanh thu Shopee Quý 3/2026", 90000000, "Sàn khấu trừ 1.5%"),
        (8, "2026-08-31", "TT-2026-Q3", "TikTok", "Đối soát doanh thu TikTok Shop Quý 3/2026", 60000000, "Sàn khấu trừ 1.5%"),
        (9, "2026-09-30", "FB-2026-H2", "Facebook_Zalo", "Bán lẻ qua Fanpage & Zalo nửa cuối năm", 50000000, "Đơn COD & CK"),
        (10, "2026-10-31", "SP-2026-Q4", "Shopee", "Đối soát doanh thu Shopee Quý 4 (10.10-11.11)", 110000000, "Sàn khấu trừ 1.5%"),
        (11, "2026-11-25", "TT-2026-Q4", "TikTok", "Đối soát doanh thu TikTok Shop Quý 4", 60000000, "Sàn khấu trừ 1.5%"),
        (12, "2026-11-28", "OFF-2026-H2", "Offline", "Doanh thu bán tại cửa hàng H2/2026", 30000000, "Biên nhận bán lẻ"),
    ]
    s1a_rev_total = 0
    s1a_tax_total = 0
    s1a_net_total = 0
    channel_rev = {"Shopee": 0, "TikTok": 0, "Facebook_Zalo": 0, "Offline": 0}
    channel_tax = {"Shopee": 0, "TikTok": 0, "Facebook_Zalo": 0, "Offline": 0}

    for r in range(5, 26):
        idx = r - 5
        if idx < len(s1a_sample):
            stt, dt, doc, ch, desc, rev, note = s1a_sample[idx]
            tax = int(excel_round(rev * 0.015, 0)) if ch in ("Shopee", "TikTok") else 0
            net = rev - tax
            sh2.set_val(r, 1, stt, S_CENTER)
            sh2.set_val(r, 2, dt, S_INPUT_TEXT)
            sh2.set_val(r, 3, doc, S_INPUT_TEXT)
            sh2.set_val(r, 4, ch, S_INPUT_TEXT)
            sh2.set_val(r, 5, desc, S_INPUT_TEXT)
            sh2.set_val(r, 6, rev, S_INPUT_INT)
            sh2.set_val(r, 9, note, S_INPUT_TEXT)
            channel_rev[ch] += rev
            channel_tax[ch] += tax
        else:
            rev = 0
            tax = 0
            net = 0
            sh2.set_val(r, 1, idx + 1, S_CENTER)
            sh2.set_val(r, 2, "", S_INPUT_TEXT)
            sh2.set_val(r, 3, "", S_INPUT_TEXT)
            sh2.set_val(r, 4, "", S_INPUT_TEXT)
            sh2.set_val(r, 5, "", S_INPUT_TEXT)
            sh2.set_val(r, 6, 0, S_INPUT_INT)
            sh2.set_val(r, 9, "", S_INPUT_TEXT)
        sh2.set_formula(r, 7, f'IF(OR(D{r}="Shopee",D{r}="TikTok"),ROUND(F{r}*0.015,0),0)', tax, S_INT)
        sh2.set_formula(r, 8, f"F{r}-G{r}", net, S_INT)
        s1a_rev_total += rev
        s1a_tax_total += tax
        s1a_net_total += net

    sh2.set_val(26, 1, "TỔNG CỘNG SỔ S1a-HKD", S_TOTAL_LABEL)
    sh2.merge("A26:E26")
    sh2.set_formula(26, 6, "SUM(F5:F25)", s1a_rev_total, S_TOTAL_INT)
    sh2.set_formula(26, 7, "SUM(G5:G25)", s1a_tax_total, S_TOTAL_INT)
    sh2.set_formula(26, 8, "SUM(H5:H25)", s1a_net_total, S_TOTAL_INT)
    sh2.set_val(26, 9, "", S_TOTAL_LABEL)

    sh2.set_val(28, 1, "TỔNG HỢP THEO KÊNH BÁN HÀNG (SUMIF TỰ ĐỘNG)", S_SECTION)
    sh2.merge("A28:E28")
    for c, h in enumerate(["Kênh bán hàng", "Doanh thu (VNĐ)", "Tỷ trọng %", "Thuế sàn 1.5% (VNĐ)"], start=1):
        sh2.set_val(29, c, h, S_TH_INDIGO)
    channels_order = ["Shopee", "TikTok", "Facebook_Zalo", "Offline"]
    for idx, ch in enumerate(channels_order, start=30):
        rv = channel_rev[ch]
        tx = channel_tax[ch]
        share = rv / s1a_rev_total if s1a_rev_total else 0.0
        sh2.set_val(idx, 1, ch, S_TEXT_BOLD)
        sh2.set_formula(idx, 2, f"SUMIF($D$5:$D$25,A{idx},$F$5:$F$25)", rv, S_INT)
        sh2.set_formula(idx, 3, f"IF($F$26>0,B{idx}/$F$26,0)", round(share, 6), S_PCT)
        sh2.set_formula(idx, 4, f"SUMIF($D$5:$D$25,A{idx},$G$5:$G$25)", tx, S_INT)
    sh2.set_val(34, 1, "TỔNG CÁC KÊNH", S_TOTAL_LABEL)
    sh2.set_formula(34, 2, "SUM(B30:B33)", s1a_rev_total, S_TOTAL_INT)
    sh2.set_formula(34, 3, "SUM(C30:C33)", 1.0, S_TOTAL_PCT)
    sh2.set_formula(34, 4, "SUM(D30:D33)", s1a_tax_total, S_TOTAL_INT)

    # --- Sheet 3: S2a_HKD_Doanh_Thu ---
    sh3 = SheetBuilder("S2a_HKD_Doanh_Thu", [6, 13, 16, 15, 20, 18, 16, 16, 18, 18, 20], freeze_row=10)
    sh3.set_banner(
        11,
        "SỔ S2a-HKD — SỔ DOANH THU TÍNH THUẾ GTGT & TNCN (DOANH THU > 1 TỶ · TT 152/2025 & NQ 43/2026)",
        "Ví dụ minh họa HKD doanh thu 1.85 tỷ VNĐ (>1 tỷ, <=10 tỷ): Tự động tính VAT, TNCN gốc, giảm 30% TNCN (NQ 43/2026 & NĐ 398/2026) và bù trừ thuế sàn 1.5%",
        S_BANNER_INDIGO,
    )
    rate_headers = ["Mã nhóm ngành", "Diễn giải ngành nghề", "Thuế suất GTGT", "Thuế suất TNCN", "Tổng tỷ lệ"]
    for c, h in enumerate(rate_headers, start=1):
        sh3.set_val(4, c, h, S_TH_INDIGO)
    sector_table = [
        (5, "Nhom_1_Hang_Hoa", "Phân phối, cung cấp hàng hóa", 0.01, 0.005),
        (6, "Nhom_2_Dich_Vu", "Dịch vụ, tư vấn, thiết kế", 0.05, 0.02),
        (7, "Nhom_3_San_Xuat", "Sản xuất, vận tải, ăn uống", 0.03, 0.015),
        (8, "Nhom_4_Khac", "Hoạt động kinh doanh khác", 0.02, 0.01),
    ]
    rate_map = {code: (vat, pit) for _, code, _, vat, pit in sector_table}
    for r, code, label, vat, pit in sector_table:
        sh3.set_val(r, 1, code, S_TEXT_BOLD)
        sh3.set_val(r, 2, label, S_TEXT)
        sh3.set_val(r, 3, vat, S_INPUT_PCT)
        sh3.set_val(r, 4, pit, S_INPUT_PCT)
        sh3.set_formula(r, 5, f"C{r}+D{r}", round(vat + pit, 4), S_PCT_BOLD)

    s2a_headers = [
        "STT", "Ngày", "Chứng từ", "Kênh", "Mã nhóm ngành", "Doanh thu (VNĐ)",
        "Thuế GTGT (VNĐ)", "Thuế TNCN gốc (VNĐ)", "Giảm 30% TNCN (NQ 43/2026)",
        "Thuế sàn 1.5% đã khấu trừ", "Còn phải nộp / (Nộp thừa)"
    ]
    for c, h in enumerate(s2a_headers, start=1):
        sh3.set_val(10, c, h, S_TH_INDIGO)
    sh3.set_height(10, 28)

    s2a_sample = [
        (1, "2026-03-31", "SP-H1-01", "Shopee", "Nhom_1_Hang_Hoa", 320000000),
        (2, "2026-09-30", "SP-H2-02", "Shopee", "Nhom_1_Hang_Hoa", 380000000),
        (3, "2026-04-30", "TT-H1-01", "TikTok", "Nhom_1_Hang_Hoa", 260000000),
        (4, "2026-10-31", "TT-H2-02", "TikTok", "Nhom_1_Hang_Hoa", 290000000),
        (5, "2026-08-31", "FB-2026", "Facebook_Zalo", "Nhom_1_Hang_Hoa", 240000000),
        (6, "2026-11-15", "OFF-HH", "Offline", "Nhom_1_Hang_Hoa", 160000000),
        (7, "2026-11-20", "OFF-DV", "Offline", "Nhom_2_Dich_Vu", 120000000),
        (8, "2026-11-25", "FB-SX", "Facebook_Zalo", "Nhom_3_San_Xuat", 80000000),
    ]
    s2a_total_rev = sum(x[5] for x in s2a_sample)  # 1,850,000,000
    cut_eligible = 1000000000 < s2a_total_rev <= 10000000000

    s2a_tot_vat = 0
    s2a_tot_pit = 0
    s2a_tot_cut = 0
    s2a_tot_wh = 0
    s2a_tot_rem = 0
    grp_agg = {code: [0, 0, 0, 0] for code in rate_map}

    for r in range(11, 21):
        idx = r - 11
        if idx < len(s2a_sample):
            stt, dt, doc, ch, grp, rev = s2a_sample[idx]
            vat_r, pit_r = rate_map[grp]
            vat = int(excel_round(rev * vat_r, 0))
            pit = int(excel_round(rev * pit_r, 0))
            cut = int(excel_round(pit * 0.3, 0)) if cut_eligible else 0
            wh = int(excel_round(rev * 0.015, 0)) if ch in ("Shopee", "TikTok") else 0
            rem = -wh if s2a_total_rev <= 1000000000 else (vat + pit - cut - wh)
            sh3.set_val(r, 1, stt, S_CENTER)
            sh3.set_val(r, 2, dt, S_INPUT_TEXT)
            sh3.set_val(r, 3, doc, S_INPUT_TEXT)
            sh3.set_val(r, 4, ch, S_INPUT_TEXT)
            sh3.set_val(r, 5, grp, S_INPUT_TEXT)
            sh3.set_val(r, 6, rev, S_INPUT_INT)
            grp_agg[grp][0] += rev
            grp_agg[grp][1] += vat
            grp_agg[grp][2] += pit
            grp_agg[grp][3] += cut
        else:
            rev = vat = pit = cut = wh = rem = 0
            sh3.set_val(r, 1, idx + 1, S_CENTER)
            sh3.set_val(r, 2, "", S_INPUT_TEXT)
            sh3.set_val(r, 3, "", S_INPUT_TEXT)
            sh3.set_val(r, 4, "", S_INPUT_TEXT)
            sh3.set_val(r, 5, "", S_INPUT_TEXT)
            sh3.set_val(r, 6, 0, S_INPUT_INT)

        f_vat = (
            f'ROUND(F{r}*IF(E{r}="Nhom_1_Hang_Hoa",$C$5,'
            f'IF(E{r}="Nhom_2_Dich_Vu",$C$6,'
            f'IF(E{r}="Nhom_3_San_Xuat",$C$7,'
            f'IF(E{r}="Nhom_4_Khac",$C$8,0)))),0)'
        )
        f_pit = (
            f'ROUND(F{r}*IF(E{r}="Nhom_1_Hang_Hoa",$D$5,'
            f'IF(E{r}="Nhom_2_Dich_Vu",$D$6,'
            f'IF(E{r}="Nhom_3_San_Xuat",$D$7,'
            f'IF(E{r}="Nhom_4_Khac",$D$8,0)))),0)'
        )
        sh3.set_formula(r, 7, f_vat, vat, S_INT)
        sh3.set_formula(r, 8, f_pit, pit, S_INT)
        sh3.set_formula(r, 9, f"IF(AND($F$21>1000000000,$F$21<=10000000000),ROUND(H{r}*0.3,0),0)", cut, S_OK_INT if cut > 0 else S_INT)
        sh3.set_formula(r, 10, f'IF(OR(D{r}="Shopee",D{r}="TikTok"),ROUND(F{r}*0.015,0),0)', wh, S_INT)
        sh3.set_formula(r, 11, f"IF($F$21<=1000000000,-J{r},G{r}+H{r}-I{r}-J{r})", rem, S_INT_BOLD)

        s2a_tot_vat += vat
        s2a_tot_pit += pit
        s2a_tot_cut += cut
        s2a_tot_wh += wh
        s2a_tot_rem += rem

    sh3.set_val(21, 1, "TỔNG CỘNG SỔ S2a-HKD", S_TOTAL_LABEL)
    sh3.merge("A21:E21")
    sh3.set_formula(21, 6, "SUM(F11:F20)", s2a_total_rev, S_TOTAL_INT)
    sh3.set_formula(21, 7, "SUM(G11:G20)", s2a_tot_vat, S_TOTAL_INT)
    sh3.set_formula(21, 8, "SUM(H11:H20)", s2a_tot_pit, S_TOTAL_INT)
    sh3.set_formula(21, 9, "SUM(I11:I20)", s2a_tot_cut, S_TOTAL_INT)
    sh3.set_formula(21, 10, "SUM(J11:J20)", s2a_tot_wh, S_TOTAL_INT)
    sh3.set_formula(21, 11, "SUM(K11:K20)", s2a_tot_rem, S_TOTAL_INT)

    sh3.set_val(23, 1, "TỔNG HỢP THEO NHÓM NGÀNH NGHỀ (SUMIF)", S_SECTION)
    sh3.merge("A23:E23")
    for c, h in enumerate(["Mã nhóm ngành", "Doanh thu (VNĐ)", "Thuế GTGT", "Thuế TNCN gốc", "Giảm 30% TNCN"], start=1):
        sh3.set_val(24, c, h, S_TH_INDIGO)
    for idx, code in enumerate(["Nhom_1_Hang_Hoa", "Nhom_2_Dich_Vu", "Nhom_3_San_Xuat", "Nhom_4_Khac"], start=25):
        rev_g, vat_g, pit_g, cut_g = grp_agg[code]
        sh3.set_val(idx, 1, code, S_TEXT_BOLD)
        sh3.set_formula(idx, 2, f"SUMIF($E$11:$E$20,A{idx},$F$11:$F$20)", rev_g, S_INT)
        sh3.set_formula(idx, 3, f"SUMIF($E$11:$E$20,A{idx},$G$11:$G$20)", vat_g, S_INT)
        sh3.set_formula(idx, 4, f"SUMIF($E$11:$E$20,A{idx},$H$11:$H$20)", pit_g, S_INT)
        sh3.set_formula(idx, 5, f"SUMIF($E$11:$E$20,A{idx},$I$11:$I$20)", cut_g, S_INT)
    sh3.set_val(29, 1, "TỔNG CỘNG", S_TOTAL_LABEL)
    sh3.set_formula(29, 2, "SUM(B25:B28)", s2a_total_rev, S_TOTAL_INT)
    sh3.set_formula(29, 3, "SUM(C25:C28)", s2a_tot_vat, S_TOTAL_INT)
    sh3.set_formula(29, 4, "SUM(D25:D28)", s2a_tot_pit, S_TOTAL_INT)
    sh3.set_formula(29, 5, "SUM(E25:E28)", s2a_tot_cut, S_TOTAL_INT)

    # --- Sheet 4: Tong_Hop_1Ty_Hoan_Thue ---
    sh4 = SheetBuilder("Tong_Hop_1Ty_Hoan_Thue", [34, 18, 22, 22, 34], freeze_row=0)
    sh4.set_banner(
        5,
        "TỔNG HỢP NGƯỠNG 1 TỶ, HOÀN THUẾ SÀN 1.5%, GIẢM 30% TNCN & THAM CHIẾU TNCN 5 BẬC 2026",
        "Hạn rà soát & thông báo doanh thu năm 2026: trước 31/01/2027 · Tự động liên kết từ S1a_HKD_Mien_Thue",
        S_BANNER_INDIGO,
    )
    for c, h in enumerate(["Kênh doanh thu năm 2026", "Nguồn liên kết", "Doanh thu (VNĐ)", "Thuế sàn 1.5% đã khấu trừ", "Ghi chú"], start=1):
        sh4.set_val(4, c, h, S_TH_INDIGO)

    link_rows = [
        (5, "Shopee", "S1a_HKD_Mien_Thue!B30", 380000000, True, "Sàn khấu trừ 1.5% theo NĐ 117/2025"),
        (6, "TikTok Shop", "S1a_HKD_Mien_Thue!B31", 220000000, True, "Sàn khấu trừ 1.5% theo NĐ 117/2025"),
        (7, "Facebook / Zalo / Web", "S1a_HKD_Mien_Thue!B32", 100000000, False, "Bán trực tiếp không khấu trừ tại sàn"),
        (8, "Bán lẻ Offline / Khác", "S1a_HKD_Mien_Thue!B33", 60000000, False, "Bán trực tiếp tại cửa hàng"),
    ]
    for r, lbl, fref, rev_val, is_plat, note in link_rows:
        sh4.set_val(r, 1, lbl, S_TEXT_BOLD)
        sh4.set_val(r, 2, fref, S_TEXT)
        sh4.set_formula(r, 3, fref, rev_val, S_INT)
        if is_plat:
            sh4.set_formula(r, 4, f"ROUND(C{r}*0.015,0)", int(excel_round(rev_val * 0.015, 0)), S_INT)
        else:
            sh4.set_val(r, 4, 0, S_INT)
        sh4.set_val(r, 5, note, S_TEXT)

    sh4.set_val(9, 1, "TỔNG DOANH THU ĐA KÊNH NĂM 2026", S_TOTAL_LABEL)
    sh4.set_val(9, 2, "4 kênh", S_TOTAL_LABEL)
    sh4.set_formula(9, 3, "SUM(C5:C8)", 760000000, S_TOTAL_INT)
    sh4.set_formula(9, 4, "SUM(D5:D8)", 9000000, S_TOTAL_INT)
    sh4.set_val(9, 5, "Tự cộng gộp toàn bộ nguồn thu HKD", S_TOTAL_LABEL)

    sh4.set_val(11, 1, "KẾT QUẢ KIỂM TRA NGƯỠNG 1 TỶ & HOÀN THUẾ SÀN 1.5%", S_SECTION)
    sh4.merge("A11:E11")
    sh4.set_val(12, 1, "Ngưỡng miễn thuế HKD năm 2026 (NĐ 68/141/2026)", S_TEXT)
    sh4.set_val(12, 3, 1000000000, S_INT_BOLD)
    sh4.set_val(12, 5, "1 tỷ VNĐ / năm dương lịch", S_TEXT)

    sh4.set_val(13, 1, "Chênh lệch so với ngưỡng 1 tỷ (VNĐ)", S_TEXT)
    sh4.set_formula(13, 3, "C9-C12", -240000000, S_OK_INT)
    sh4.set_val(13, 5, "Âm = dưới ngưỡng 1 tỷ (được miễn)", S_TEXT)

    sh4.set_val(14, 1, "Trạng thái nghĩa vụ thuế HKD 2026", S_TEXT_BOLD)
    sh4.set_formula(14, 3, 'IF(C9<=1000000000,"MIEN THUE GTGT & TNCN (<= 1 ty)","PHAI KE KHAI NOP THUE (> 1 ty)")', "MIEN THUE GTGT & TNCN (<= 1 ty)", S_OK_TEXT)
    sh4.merge("C14:E14")

    sh4.set_val(15, 1, "Mẫu sổ kế toán bắt buộc (TT 152/2025)", S_TEXT_BOLD)
    sh4.set_formula(15, 3, 'IF(C9<=1000000000,"S1a-HKD",IF(C9<=3000000000,"S2a-HKD (hoac S2b-S2e-HKD)","S2b-S2e-HKD"))', "S1a-HKD", S_OK_TEXT)
    sh4.merge("C15:E15")

    sh4.set_val(16, 1, "Tổng doanh thu qua sàn TMĐT (Shopee + TikTok)", S_TEXT)
    sh4.set_formula(16, 3, "C5+C6", 600000000, S_INT)
    sh4.set_val(16, 5, "Cơ sở tính thuế 1.5% đã khấu trừ tại sàn", S_TEXT)

    sh4.set_val(17, 1, "Ước tính số thuế sàn 1.5% ĐƯỢC HOÀN (Điều 12 NĐ 68)", S_TEXT_BOLD)
    sh4.set_formula(17, 3, "IF(C9<=1000000000,ROUND(C16*0.015,0),0)", 9000000, S_OK_INT)
    sh4.set_val(17, 5, "Hoàn toàn bộ 1.5% nếu tổng doanh thu <= 1 tỷ", S_TEXT)

    sh4.set_val(18, 1, "Điều kiện giảm 30% TNCN KD (NQ 43/2026 & NĐ 398/2026)", S_TEXT)
    sh4.set_formula(18, 3, 'IF(AND(C9>1000000000,C9<=10000000000),"CO - Giam 30% TNCN KD",IF(C9<=1000000000,"Mien thue (<= 1 ty)","Khong ap dung (> 10 ty)"))', "Mien thue (<= 1 ty)", S_TEXT_BOLD)
    sh4.merge("C18:E18")

    sh4.set_val(19, 1, "Số tiền TNCN KD ước tính được giảm 30% (nhóm hàng hóa 0.5%)", S_TEXT)
    sh4.set_formula(19, 3, "IF(AND(C9>1000000000,C9<=10000000000),ROUND(C9*0.005*0.3,0),0)", 0, S_INT)
    sh4.set_val(19, 5, "Chỉ tính khi 1 tỷ < Doanh thu <= 10 tỷ", S_TEXT)

    # Block B: 2026 5-Bracket PIT Reference (Luat 109/2025/QH15)
    sh4.set_val(21, 1, "THAM CHIẾU THUẾ TNCN 5 BẬC NĂM 2026 (LUẬT 109/2025/QH15 — TỪ TIỀN LƯƠNG/CÔNG)", S_SECTION)
    sh4.merge("A21:E21")
    sh4.set_val(22, 1, "Thu nhập chịu thuế / tháng (VNĐ) — Ô nhập", S_TEXT)
    sh4.set_val(22, 3, 45000000, S_INPUT_INT)
    sh4.set_val(22, 5, "Nhập thu nhập Gross tháng của bạn", S_TEXT)

    sh4.set_val(23, 1, "Số người phụ thuộc — Ô nhập", S_TEXT)
    sh4.set_val(23, 3, 1, S_INPUT_INT)
    sh4.set_val(23, 5, "Mỗi người phụ thuộc giảm 6.200.000 VNĐ/tháng", S_TEXT)

    sh4.set_val(24, 1, "Bảo hiểm bắt buộc / tháng (VNĐ) — Ô nhập", S_TEXT)
    sh4.set_val(24, 3, 3500000, S_INPUT_INT)
    sh4.set_val(24, 5, "BHXH, BHYT, BHTN người lao động đóng", S_TEXT)

    sh4.set_val(25, 1, "Giảm trừ gia cảnh bản thân (Luật 109/2025)", S_TEXT)
    sh4.set_val(25, 3, 15500000, S_INT)
    sh4.set_val(25, 5, "15.500.000 VNĐ / tháng", S_TEXT)

    sh4.set_val(26, 1, "Tổng giảm trừ người phụ thuộc", S_TEXT)
    sh4.set_formula(26, 3, "C23*6200000", 6200000, S_INT)

    sh4.set_val(27, 1, "Thu nhập tính thuế (TNTT / tháng)", S_TEXT_BOLD)
    sh4.set_formula(27, 3, "MAX(0,C22-C24-C25-C26)", 19800000, S_INT_BOLD)

    pit_formula = (
        "ROUND(MIN(C27,10000000)*0.05"
        "+MAX(0,MIN(C27,30000000)-10000000)*0.1"
        "+MAX(0,MIN(C27,60000000)-30000000)*0.2"
        "+MAX(0,MIN(C27,100000000)-60000000)*0.3"
        "+MAX(0,C27-100000000)*0.35,0)"
    )
    sh4.set_val(28, 1, "Thuế TNCN 5 bậc ước tính / tháng (5%/10%/20%/30%/35%)", S_TOTAL_LABEL)
    sh4.set_formula(28, 3, pit_formula, 1480000, S_TOTAL_INT)
    sh4.set_val(28, 5, "Biểu lũy tiến 5 bậc mới 2026", S_TOTAL_LABEL)

    sh4.set_val(30, 1, DISCLAIMER_TEXT, S_DISCLAIMER)
    sh4.merge("A30:E31")
    sh4.set_height(30, 28)
    sh4.set_height(31, 28)

    write_xlsx(out_path, "So S1a S2a HKD TT152 2025", [sh1, sh2, sh3, sh4])
    return out_path


# =============================================================================
# WORKBOOK 2: Shopee_TikTok_2026_Va_Ke_Hoach_Tet_2027.xlsx
# =============================================================================

def build_workbook_shopee_tet_2027(out_path: Path) -> Path:
    # --- Sheet 1: Tinh_Lai_SKU_2026 ---
    sh1 = SheetBuilder(
        "Tinh_Lai_SKU_2026",
        [10, 26, 10, 13, 12, 13, 10, 10, 10, 11, 11, 12, 10, 12, 10, 13, 14, 14, 14, 11, 10, 11, 15, 22],
        freeze_row=4,
    )
    sh1.set_banner(
        24,
        "TÍNH LÃI THẬT ĐA SKU SHOPEE / TIKTOK SHOP 2026 (PHÍ SÀN 18%–28%+ · HOÀN HÀNG · THUẾ SÀN 1.5% NĐ 117/2025)",
        "Áp dụng đúng công thức lãi kỳ vọng theo đơn đặt: Expected Profit = (1 - r) * Profit_Delivered + r * (-Sunk_Return_Loss) · Ô chữ xanh là ô bạn tự nhập",
        S_BANNER_TEAL,
    )
    sku_headers = [
        "Mã SKU", "Tên sản phẩm", "Sàn", "Giá bán", "Voucher shop", "Giá vốn (COGS)",
        "Phí sàn %", "Affiliate %", "Thuế sàn %", "Phí cố định", "Đóng gói", "Ads/đơn",
        "Hoàn hàng %", "Ship hoàn", "Hàng hỏng %", "DT ròng", "Lãi nếu giao",
        "Lỗ nếu hoàn", "Lãi kỳ vọng/đơn", "BE ROAS", "Biên lãi %", "Đơn/tháng",
        "Lãi kỳ vọng/tháng", "Cảnh báo SKU"
    ]
    for c, h in enumerate(sku_headers, start=1):
        sh1.set_val(4, c, h, S_TH_TEAL)
    sh1.set_height(4, 30)

    skus = [
        # Row 5: Exact Contract #5 Vector 1
        ("SKU-01", "Áo khoác gió 2 lớp Unisex", "Shopee", 299000, 10000, 115000, 0.19, 0.05, 0.015, 3000, 8000, 35000, 0.08, 18000, 0.10, 180),
        # Row 6: Exact Contract #5 Vector 2 (unprofitable due to ads/returns)
        ("SKU-02", "Ốp lưng điện thoại trend (Ads cao)", "TikTok", 159000, 10000, 80000, 0.22, 0.06, 0.015, 3000, 8000, 40000, 0.15, 20000, 0.20, 120),
        # Row 7: Exact Contract #5 Vector 3 (unprofitable before ads -> N/A ROAS)
        ("SKU-03", "Phụ kiện giá rẻ phá giá (Lỗ trước Ads)", "Shopee", 100000, 5000, 75000, 0.20, 0.05, 0.015, 3000, 8000, 15000, 0.10, 15000, 0.20, 50),
        # Rows 8-12: Realistic 2026 / Tet 2027 catalog
        ("SKU-04", "Serum Vitamin C 30ml Chính hãng", "TikTok", 320000, 20000, 110000, 0.185, 0.10, 0.015, 3000, 9000, 35000, 0.06, 18000, 0.15, 220),
        ("SKU-05", "Bình giữ nhiệt Inox 304 900ml", "Shopee", 229000, 10000, 85000, 0.19, 0.03, 0.015, 3000, 8000, 22000, 0.05, 18000, 0.12, 200),
        ("SKU-06", "Set Quà Tết Đinh Mùi 2027 Cao Cấp", "Shopee", 490000, 20000, 210000, 0.21, 0.05, 0.015, 3000, 18000, 45000, 0.04, 22000, 0.10, 160),
        ("SKU-07", "Hộp Mứt & Hạt Dinh Dưỡng Tết 2027", "TikTok", 350000, 15000, 145000, 0.20, 0.08, 0.015, 3000, 15000, 32000, 0.05, 20000, 0.12, 190),
        ("SKU-08", "Combo Đèn Lồng & Decor Tết 2027", "TikTok", 240000, 10000, 92000, 0.195, 0.07, 0.015, 3000, 12000, 24000, 0.07, 18000, 0.15, 140),
    ]

    tot_qty = 0
    tot_mo_profit = 0
    plat_qty = {"Shopee": 0, "TikTok": 0}
    plat_profit = {"Shopee": 0, "TikTok": 0}

    for r in range(5, 16):
        idx = r - 5
        if idx < len(skus):
            code, name, plat, price, vouch, cogs, pfee, aff, tax, fixf, pack, ads, ret, rev_ship, dmg, qty = skus[idx]
            sh1.set_val(r, 1, code, S_INPUT_TEXT)
            sh1.set_val(r, 2, name, S_INPUT_TEXT)
            sh1.set_val(r, 3, plat, S_INPUT_TEXT)
            sh1.set_val(r, 4, price, S_INPUT_INT)
            sh1.set_val(r, 5, vouch, S_INPUT_INT)
            sh1.set_val(r, 6, cogs, S_INPUT_INT)
            sh1.set_val(r, 7, pfee, S_INPUT_PCT)
            sh1.set_val(r, 8, aff, S_INPUT_PCT)
            sh1.set_val(r, 9, tax, S_INPUT_PCT)
            sh1.set_val(r, 10, fixf, S_INPUT_INT)
            sh1.set_val(r, 11, pack, S_INPUT_INT)
            sh1.set_val(r, 12, ads, S_INPUT_INT)
            sh1.set_val(r, 13, ret, S_INPUT_PCT)
            sh1.set_val(r, 14, rev_ship, S_INPUT_INT)
            sh1.set_val(r, 15, dmg, S_INPUT_PCT)
            sh1.set_val(r, 22, qty, S_INPUT_INT)

            net_rev = max(0, price - vouch)
            p_del = net_rev - cogs - (net_rev * (pfee + aff + tax) + fixf) - pack - ads
            p_ret = -(pack + ads + rev_ship + cogs * dmg)
            exp_raw = (1 - ret) * p_del + ret * p_ret
            exp_rnd = int(excel_round(exp_raw, 0))
            before_ads = exp_raw + ads
            if before_ads > 0:
                roas: float | str = float(excel_round(net_rev / max(1.0, before_ads), 2))
            else:
                roas = "N/A"
            margin = exp_rnd / net_rev if net_rev > 0 else 0.0
            mo_prof = int(excel_round(exp_rnd * qty, 0))
            if exp_rnd <= 0:
                status_txt = "LO - TANG GIA/GIAM ADS"
            elif margin < 0.1:
                status_txt = "BIEN MONG (<10%)"
            else:
                status_txt = "ON DINH"

            tot_qty += qty
            tot_mo_profit += mo_prof
            if plat in plat_qty:
                plat_qty[plat] += qty
                plat_profit[plat] += mo_prof
        else:
            price = 0
            net_rev = 0
            p_del = 0.0
            p_ret = 0.0
            exp_rnd = 0
            roas = "N/A"
            margin = 0.0
            qty = 0
            mo_prof = 0
            status_txt = ""
            for col_i, val, st in [
                (1, "", S_INPUT_TEXT), (2, "", S_INPUT_TEXT), (3, "", S_INPUT_TEXT),
                (4, 0, S_INPUT_INT), (5, 0, S_INPUT_INT), (6, 0, S_INPUT_INT),
                (7, 0.0, S_INPUT_PCT), (8, 0.0, S_INPUT_PCT), (9, 0.015, S_INPUT_PCT),
                (10, 0, S_INPUT_INT), (11, 0, S_INPUT_INT), (12, 0, S_INPUT_INT),
                (13, 0.0, S_INPUT_PCT), (14, 0, S_INPUT_INT), (15, 0.0, S_INPUT_PCT),
                (22, 0, S_INPUT_INT),
            ]:
                sh1.set_val(r, col_i, val, st)

        sh1.set_formula(r, 16, f"MAX(0,D{r}-E{r})", net_rev, S_INT)
        sh1.set_formula(r, 17, f"IF(D{r}<=0,0,P{r}-F{r}-(P{r}*(G{r}+H{r}+I{r})+J{r})-K{r}-L{r})", round(p_del, 4), S_INT)
        sh1.set_formula(r, 18, f"IF(D{r}<=0,0,-(K{r}+L{r}+N{r}+F{r}*O{r}))", round(p_ret, 4), S_INT)
        sh1.set_formula(
            r, 19, f"IF(D{r}<=0,0,ROUND((1-M{r})*Q{r}+M{r}*R{r},0))",
            exp_rnd, S_WARN_INT if (price > 0 and exp_rnd <= 0) else S_INT_BOLD
        )
        sh1.set_formula(
            r, 20,
            f'IF(D{r}<=0,"N/A",IF(((1-M{r})*Q{r}+M{r}*R{r}+L{r})>0,ROUND(P{r}/MAX(1,(1-M{r})*Q{r}+M{r}*R{r}+L{r}),2),"N/A"))',
            roas, S_ROAS if isinstance(roas, float) else S_WARN_TEXT
        )
        sh1.set_formula(r, 21, f"IF(P{r}>0,S{r}/P{r},0)", round(margin, 6), S_PCT)
        sh1.set_formula(r, 23, f"ROUND(S{r}*V{r},0)", mo_prof, S_INT_BOLD)
        sh1.set_formula(
            r, 24,
            f'IF(D{r}<=0,"",IF(S{r}<=0,"LO - TANG GIA/GIAM ADS",IF(U{r}<0.1,"BIEN MONG (<10%)","ON DINH")))',
            status_txt, S_WARN_TEXT if status_txt.startswith("LO") else (S_OK_TEXT if status_txt == "ON DINH" else S_TEXT)
        )

    sh1.set_val(16, 1, "TỔNG CỘNG DANH MỤC SKU", S_TOTAL_LABEL)
    sh1.merge("A16:U16")
    sh1.set_formula(16, 22, "SUM(V5:V15)", tot_qty, S_TOTAL_INT)
    sh1.set_formula(16, 23, "SUM(W5:W15)", tot_mo_profit, S_TOTAL_INT)
    sh1.set_val(16, 24, "", S_TOTAL_LABEL)

    sh1.set_val(18, 1, "TỔNG HỢP THEO SÀN TMĐT (SUMIF)", S_SECTION)
    sh1.merge("A18:D18")
    sh1.set_val(19, 1, "Shopee", S_TEXT_BOLD)
    sh1.set_formula(19, 2, 'SUMIF($C$5:$C$15,"Shopee",$V$5:$V$15)', plat_qty["Shopee"], S_INT)
    sh1.set_formula(19, 3, 'SUMIF($C$5:$C$15,"Shopee",$W$5:$W$15)', plat_profit["Shopee"], S_INT_BOLD)
    sh1.set_val(20, 1, "TikTok", S_TEXT_BOLD)
    sh1.set_formula(20, 2, 'SUMIF($C$5:$C$15,"TikTok",$V$5:$V$15)', plat_qty["TikTok"], S_INT)
    sh1.set_formula(20, 3, 'SUMIF($C$5:$C$15,"TikTok",$W$5:$W$15)', plat_profit["TikTok"], S_INT_BOLD)

    sh1.set_val(23, 1, DISCLAIMER_TEXT, S_DISCLAIMER)
    sh1.merge("A23:X24")
    sh1.set_height(23, 24)
    sh1.set_height(24, 24)

    # --- Sheet 2: Doi_Soat_Don_Hang ---
    sh2 = SheetBuilder("Doi_Soat_Don_Hang", [15, 13, 10, 13, 16, 11, 15, 14, 16, 16, 14, 24, 24], freeze_row=4)
    sh2.set_banner(
        13,
        "ĐỐI SOÁT TIỀN VỀ VÍ SÀN SHOPEE / TIKTOK SHOP 2026 (PHÁT HIỆN THIẾU TIỀN & KHIẾU NẠI)",
        "Tự động so sánh Tiền về ví DỰ KIẾN vs THỰC TẾ, tách thuế sàn 1.5% NĐ 117/2025 và cảnh báo đơn thiếu tiền cần mở ticket khiếu nại",
        S_BANNER_TEAL,
    )
    ds_headers = [
        "Mã đơn", "Ngày đặt", "Sàn", "Trạng thái", "Giá trị sau voucher",
        "Phí sàn %", "Thuế 1.5% dự kiến", "Phí cố định/hoàn", "Tiền về ví DỰ KIẾN",
        "Tiền về ví THỰC TẾ", "Chênh lệch", "Kết quả đối soát", "Ghi chú"
    ]
    for c, h in enumerate(ds_headers, start=1):
        sh2.set_val(4, c, h, S_TH_TEAL)
    sh2.set_height(4, 28)

    # 12 realistic orders (9 Hoan_Thanh, 3 Hoan_Hang; 2 shortpaid -15,000 and -12,500 -> total shortfall -27,500)
    orders_raw = [
        ("SP261101A", "2026-11-01", "Shopee", "Hoan_Thanh", 290000, 0.21, 3000, 0, "Khớp ví Shopee"),
        ("SP261102B", "2026-11-02", "Shopee", "Hoan_Thanh", 450000, 0.21, 3000, -15000, "Sàn trừ nhầm phí Freeship Extra"),
        ("TT261103C", "2026-11-03", "TikTok", "Hoan_Thanh", 300000, 0.195, 3000, 0, "Khớp ví TikTok"),
        ("TT261104D", "2026-11-04", "TikTok", "Hoan_Hang", 240000, 0.195, 18000, 0, "Hoàn hàng - trừ ship hoàn"),
        ("SP261105E", "2026-11-05", "Shopee", "Hoan_Thanh", 220000, 0.19, 3000, 0, "Khớp ví Shopee"),
        ("TT261106F", "2026-11-06", "TikTok", "Hoan_Thanh", 350000, 0.20, 3000, -12500, "Thiếu trợ giá voucher sàn - mở ticket"),
        ("SP261107G", "2026-11-07", "Shopee", "Hoan_Hang", 180000, 0.21, 15000, 0, "Khách boom hàng"),
        ("SP261108H", "2026-11-08", "Shopee", "Hoan_Thanh", 490000, 0.21, 3000, 0, "Đơn Set Quà Tết"),
        ("TT261109I", "2026-11-09", "TikTok", "Hoan_Thanh", 320000, 0.185, 3000, 0, "Khớp ví TikTok"),
        ("SP261110J", "2026-11-10", "Shopee", "Hoan_Thanh", 250000, 0.21, 3000, 0, "Khớp ví Shopee"),
        ("TT261111K", "2026-11-11", "TikTok", "Hoan_Hang", 159000, 0.22, 20000, 0, "Đơn hoàn chiến dịch 11.11"),
        ("SP261112L", "2026-11-12", "Shopee", "Hoan_Thanh", 420000, 0.21, 3000, 0, "Khớp ví Shopee"),
    ]

    ds_tot = {"val": 0, "tax": 0, "exp": 0, "act": 0, "diff": 0}
    ds_plat = {
        "Shopee": {"val": 0, "act": 0, "diff": 0, "tax": 0},
        "TikTok": {"val": 0, "act": 0, "diff": 0, "tax": 0},
    }
    dispute_count = 0
    shortfall_sum = 0

    for r in range(5, 21):
        idx = r - 5
        if idx < len(orders_raw):
            oid, dt, plat, st, val, fee_pct, fix_fee, delta_sim, note = orders_raw[idx]
            tax = int(excel_round(val * 0.015, 0)) if st == "Hoan_Thanh" else 0
            exp_net = int(excel_round(val - val * fee_pct - tax - fix_fee, 0)) if st == "Hoan_Thanh" else -fix_fee
            act_net = exp_net + delta_sim
            diff = act_net - exp_net
            res_txt = "KHOP" if diff == 0 else ("THIEU TIEN - KHIEU NAI" if diff < 0 else "DU TIEN - KIEM TRA")
            sh2.set_val(r, 1, oid, S_INPUT_TEXT)
            sh2.set_val(r, 2, dt, S_INPUT_TEXT)
            sh2.set_val(r, 3, plat, S_INPUT_TEXT)
            sh2.set_val(r, 4, st, S_INPUT_TEXT)
            sh2.set_val(r, 5, val, S_INPUT_INT)
            sh2.set_val(r, 6, fee_pct, S_INPUT_PCT)
            sh2.set_val(r, 8, fix_fee, S_INPUT_INT)
            sh2.set_val(r, 10, act_net, S_INPUT_INT)
            sh2.set_val(r, 13, note, S_INPUT_TEXT)

            ds_tot["val"] += val
            ds_tot["tax"] += tax
            ds_tot["exp"] += exp_net
            ds_tot["act"] += act_net
            ds_tot["diff"] += diff
            ds_plat[plat]["val"] += val
            ds_plat[plat]["act"] += act_net
            ds_plat[plat]["diff"] += diff
            ds_plat[plat]["tax"] += tax
            if res_txt == "THIEU TIEN - KHIEU NAI":
                dispute_count += 1
            if diff < 0:
                shortfall_sum += diff
        else:
            tax = exp_net = act_net = diff = 0
            res_txt = ""
            for c, v, st_id in [
                (1, "", S_INPUT_TEXT), (2, "", S_INPUT_TEXT), (3, "", S_INPUT_TEXT),
                (4, "", S_INPUT_TEXT), (5, 0, S_INPUT_INT), (6, 0.0, S_INPUT_PCT),
                (8, 0, S_INPUT_INT), (10, 0, S_INPUT_INT), (13, "", S_INPUT_TEXT),
            ]:
                sh2.set_val(r, c, v, st_id)

        sh2.set_formula(r, 7, f'IF(D{r}="Hoan_Thanh",ROUND(E{r}*0.015,0),0)', tax, S_INT)
        sh2.set_formula(r, 9, f'IF(D{r}="Hoan_Thanh",ROUND(E{r}-E{r}*F{r}-G{r}-H{r},0),IF(D{r}="Hoan_Hang",-H{r},0))', exp_net, S_INT)
        sh2.set_formula(r, 11, f'IF(D{r}="",0,J{r}-I{r})', diff, S_WARN_INT if diff < 0 else S_INT)
        sh2.set_formula(
            r, 12,
            f'IF(D{r}="","",IF(K{r}=0,"KHOP",IF(K{r}<0,"THIEU TIEN - KHIEU NAI","DU TIEN - KIEM TRA")))',
            res_txt, S_WARN_TEXT if res_txt.startswith("THIEU") else (S_OK_TEXT if res_txt == "KHOP" else S_TEXT)
        )

    sh2.set_val(21, 1, "TỔNG CỘNG ĐỐI SOÁT", S_TOTAL_LABEL)
    sh2.merge("A21:D21")
    sh2.set_formula(21, 5, "SUM(E5:E20)", ds_tot["val"], S_TOTAL_INT)
    sh2.set_val(21, 6, "", S_TOTAL_LABEL)
    sh2.set_formula(21, 7, "SUM(G5:G20)", ds_tot["tax"], S_TOTAL_INT)
    sh2.set_val(21, 8, "", S_TOTAL_LABEL)
    sh2.set_formula(21, 9, "SUM(I5:I20)", ds_tot["exp"], S_TOTAL_INT)
    sh2.set_formula(21, 10, "SUM(J5:J20)", ds_tot["act"], S_TOTAL_INT)
    sh2.set_formula(21, 11, "SUM(K5:K20)", ds_tot["diff"], S_TOTAL_INT)
    sh2.set_val(21, 12, "", S_TOTAL_LABEL)
    sh2.set_val(21, 13, "", S_TOTAL_LABEL)

    sh2.set_val(23, 1, "TỔNG HỢP THEO SÀN & CẢNH BÁO KHIẾU NẠI (SUMIF / COUNTIF)", S_SECTION)
    sh2.merge("A23:F23")
    for c, h in enumerate(["Sàn / Chỉ số", "Giá trị đơn (VNĐ)", "Tiền thực về ví", "Chênh lệch", "Thuế 1.5% dự kiến"], start=1):
        sh2.set_val(24, c, h, S_TH_TEAL)
    for row_i, plat in [(25, "Shopee"), (26, "TikTok")]:
        sh2.set_val(row_i, 1, plat, S_TEXT_BOLD)
        sh2.set_formula(row_i, 2, f'SUMIF($C$5:$C$20,"{plat}",$E$5:$E$20)', ds_plat[plat]["val"], S_INT)
        sh2.set_formula(row_i, 3, f'SUMIF($C$5:$C$20,"{plat}",$J$5:$J$20)', ds_plat[plat]["act"], S_INT)
        sh2.set_formula(row_i, 4, f'SUMIF($C$5:$C$20,"{plat}",$K$5:$K$20)', ds_plat[plat]["diff"], S_INT)
        sh2.set_formula(row_i, 5, f'SUMIF($C$5:$C$20,"{plat}",$G$5:$G$20)', ds_plat[plat]["tax"], S_INT)

    sh2.set_val(27, 1, "Số đơn thiếu tiền cần khiếu nại", S_TEXT_BOLD)
    sh2.set_formula(27, 2, 'COUNTIF($L$5:$L$20,"THIEU TIEN - KHIEU NAI")', dispute_count, S_WARN_INT)
    sh2.set_val(28, 1, "Tổng tiền thiếu cần đòi sàn (VNĐ)", S_TEXT_BOLD)
    sh2.set_formula(28, 2, 'SUMIF($K$5:$K$20,"<0",$K$5:$K$20)', shortfall_sum, S_WARN_INT)

    # --- Sheet 3: Ke_Hoach_Von_Tet_2027 ---
    sh3 = SheetBuilder("Ke_Hoach_Von_Tet_2027", [18, 28, 15, 15, 15, 14, 15, 16, 15, 16, 15, 28], freeze_row=8)
    sh3.set_banner(
        12,
        "KẾ HOẠCH NHẬP HÀNG & DÒNG TIỀN 9 TUẦN TẾT ĐINH MÙI 2027 (MÙNG 1: 06/02/2027)",
        "Từ 30/11/2026 đến 31/01/2027 (đúng hạn chốt thông báo doanh thu HKD 2026) · Tự động cảnh báo thiếu hụt tiền mặt",
        S_BANNER_TEAL,
    )
    sh3.set_val(4, 1, "Vốn tiền mặt đầu kỳ (VNĐ):", S_TEXT_BOLD)
    sh3.set_val(4, 2, 60000000, S_INPUT_INT)
    sh3.set_val(4, 4, "Mốc chốt ship liên tỉnh:", S_TEXT_BOLD)
    sh3.set_val(4, 5, "Trước 25/01/2027 (chốt đơn liên tỉnh)", S_TEXT)
    sh3.merge("E4:G4")

    sh3.set_val(5, 1, "Ngưỡng an toàn tối thiểu (VNĐ):", S_TEXT_BOLD)
    sh3.set_val(5, 2, 30000000, S_INPUT_INT)
    sh3.set_val(5, 4, "Mốc chốt thuế HKD 2026:", S_TEXT_BOLD)
    sh3.set_val(5, 5, "Trước 31/01/2027 (hạn thông báo doanh thu HKD 2026)", S_TEXT)
    sh3.merge("E5:G5")

    sh3.set_val(6, 1, "Mùng 1 Tết Đinh Mùi 2027:", S_TEXT_BOLD)
    sh3.set_val(6, 2, "2027-02-06 (Thứ Bảy · Mùng 1 Tết Đinh Mùi)", S_TEXT_BOLD)
    sh3.merge("B6:D6")

    tet_headers = [
        "Tuần", "Giai đoạn Tết", "Tồn quỹ đầu tuần", "Thu bán hàng về ví",
        "Chi nhập hàng Tết", "Chi Ads & KOC", "Chi bao bì & vận hành",
        "Chi cố định / Dự phòng thuế", "Tổng chi tuần", "Tồn quỹ cuối tuần",
        "Dòng tiền ròng", "Cảnh báo dòng tiền"
    ]
    for c, h in enumerate(tet_headers, start=1):
        sh3.set_val(8, c, h, S_TH_TEAL)
    sh3.set_height(8, 28)

    weeks = [
        ("T1 (30/11-06/12)", "Chốt NCC & đặt cọc hàng Tết", 25000000, 45000000, 5000000, 3000000, 4000000),
        ("T2 (07/12-13/12)", "Chiến dịch 12.12 & Nhập lô 1", 55000000, 35000000, 12000000, 6000000, 2000000),
        ("T3 (14/12-20/12)", "Đẩy đơn Giáng sinh / Quà B2B", 65000000, 30000000, 10000000, 6000000, 2000000),
        ("T4 (21/12-27/12)", "Nhập lô 2 & Chốt quà DN", 75000000, 55000000, 14000000, 7000000, 4000000),
        ("T5 (28/12-03/01)", "Chốt sổ HKD 2026 & Sale 1.1", 85000000, 40000000, 15000000, 8000000, 6000000),
        ("T6 (04/01-10/01)", "Tăng tốc Ads cao điểm Tết", 105000000, 45000000, 20000000, 9000000, 2000000),
        ("T7 (11/01-17/01)", "Đỉnh đơn toàn quốc", 135000000, 25000000, 22000000, 12000000, 2000000),
        ("T8 (18/01-24/01)", "Đóng đơn tỉnh & hỏa tốc nội thành", 120000000, 10000000, 15000000, 11000000, 3000000),
        ("T9 (25/01-31/01)", "Xả kho, tất toán & Nộp thông báo HKD 2026", 75000000, 0, 6000000, 8000000, 10000000),
    ]

    cash = 60000000
    safety = 30000000
    endings: list[int] = []
    safe_weeks = 0
    sums = [0, 0, 0, 0, 0, 0, 0]  # in, inv, ads, ops, fix, out, net

    for idx, (wk, phase, rev_in, inv, ads, ops, fix) in enumerate(weeks):
        r = 9 + idx
        open_cash = cash
        out_tot = inv + ads + ops + fix
        end_cash = open_cash + rev_in - out_tot
        net_cf = rev_in - out_tot
        if end_cash < 0:
            alert = "AM QUY - CAN BO SUNG VON"
            a_style = S_WARN_TEXT
        elif end_cash < safety:
            alert = "CANH BAO - DUOI NGUONG AN TOAN"
            a_style = S_WARN_TEXT
        else:
            alert = "AN TOAN"
            a_style = S_OK_TEXT
            safe_weeks += 1

        sh3.set_val(r, 1, wk, S_TEXT_BOLD)
        sh3.set_val(r, 2, phase, S_TEXT)
        sh3.set_formula(r, 3, "B4" if r == 9 else f"J{r - 1}", open_cash, S_INT)
        sh3.set_val(r, 4, rev_in, S_INPUT_INT)
        sh3.set_val(r, 5, inv, S_INPUT_INT)
        sh3.set_val(r, 6, ads, S_INPUT_INT)
        sh3.set_val(r, 7, ops, S_INPUT_INT)
        sh3.set_val(r, 8, fix, S_INPUT_INT)
        sh3.set_formula(r, 9, f"SUM(E{r}:H{r})", out_tot, S_INT)
        sh3.set_formula(r, 10, f"C{r}+D{r}-I{r}", end_cash, S_INT_BOLD)
        sh3.set_formula(r, 11, f"D{r}-I{r}", net_cf, S_INT)
        sh3.set_formula(
            r, 12,
            f'IF(J{r}<0,"AM QUY - CAN BO SUNG VON",IF(J{r}<$B$5,"CANH BAO - DUOI NGUONG AN TOAN","AN TOAN"))',
            alert, a_style
        )

        cash = end_cash
        endings.append(end_cash)
        for j, val in enumerate([rev_in, inv, ads, ops, fix, out_tot, net_cf]):
            sums[j] += val

    sh3.set_val(18, 1, "TỔNG 9 TUẦN TẾT 2027", S_TOTAL_LABEL)
    sh3.merge("A18:C18")
    sh3.set_formula(18, 4, "SUM(D9:D17)", sums[0], S_TOTAL_INT)
    sh3.set_formula(18, 5, "SUM(E9:E17)", sums[1], S_TOTAL_INT)
    sh3.set_formula(18, 6, "SUM(F9:F17)", sums[2], S_TOTAL_INT)
    sh3.set_formula(18, 7, "SUM(G9:G17)", sums[3], S_TOTAL_INT)
    sh3.set_formula(18, 8, "SUM(H9:H17)", sums[4], S_TOTAL_INT)
    sh3.set_formula(18, 9, "SUM(I9:I17)", sums[5], S_TOTAL_INT)
    sh3.set_formula(18, 10, "J17", endings[-1], S_TOTAL_INT)
    sh3.set_formula(18, 11, "SUM(K9:K17)", sums[6], S_TOTAL_INT)
    sh3.set_val(18, 12, "", S_TOTAL_LABEL)

    sh3.set_val(20, 1, "CHỈ SỐ DÒNG TIỀN TẾT 2027 (CASHFLOW KPI)", S_SECTION)
    sh3.merge("A20:D20")
    min_cash = min(endings)
    max_cash = max(endings)
    deficit = abs(min_cash) if min_cash < 0 else 0
    sh3.set_val(21, 1, "Đáy dòng tiền (Tồn quỹ thấp nhất)", S_TEXT_BOLD)
    sh3.set_formula(21, 3, "MIN(J9:J17)", min_cash, S_WARN_INT if min_cash < safety else S_INT_BOLD)
    sh3.set_val(22, 1, "Đỉnh tiền mặt cuối kỳ", S_TEXT_BOLD)
    sh3.set_formula(22, 3, "MAX(J9:J17)", max_cash, S_OK_INT)
    sh3.set_val(23, 1, "Vốn thiếu cần bổ sung tối thiểu", S_TEXT_BOLD)
    sh3.set_formula(23, 3, "IF(MIN(J9:J17)<0,ABS(MIN(J9:J17)),0)", deficit, S_INT_BOLD)
    sh3.set_val(24, 1, "Số tuần đạt trạng thái AN TOAN", S_TEXT_BOLD)
    sh3.set_formula(24, 3, 'COUNTIF(L9:L17,"AN TOAN")', safe_weeks, S_INT_BOLD)

    sh3.set_val(26, 1, DISCLAIMER_TEXT, S_DISCLAIMER)
    sh3.merge("A26:L27")
    sh3.set_height(26, 26)
    sh3.set_height(27, 26)

    write_xlsx(out_path, "Shopee TikTok 2026 va Ke Hoach Tet 2027", [sh1, sh2, sh3])
    return out_path


def generate_all_workbooks(output_dir: Path) -> list[Path]:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    wb1 = build_workbook_hkd_2026(output_dir / "So_S1a_S2a_HKD_TT152_2025.xlsx")
    wb2 = build_workbook_shopee_tet_2027(output_dir / "Shopee_TikTok_2026_Va_Ke_Hoach_Tet_2027.xlsx")
    return [wb1, wb2]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate Combo Tong Ket 2026 & Tet 2027 OOXML .xlsx workbooks.")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path(__file__).resolve().parent,
        help="Directory where the generated .xlsx workbooks will be written.",
    )
    args = parser.parse_args(argv)
    paths = generate_all_workbooks(args.output_dir)
    for p in paths:
        print(f"Generated: {p} ({p.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
