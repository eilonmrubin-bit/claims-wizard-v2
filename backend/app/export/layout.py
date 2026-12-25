"""Layout building blocks for the Excel appendix: styles, table sheet, context."""

import calendar
import math
import re
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Callable


from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.hyperlink import Hyperlink
from openpyxl.worksheet.properties import PageSetupProperties

from app.export.legal_text import legal_text

# ---------------------------------------------------------------------------
# Style
# ---------------------------------------------------------------------------

FONT_NAME = "David"
F_BODY = Font(name=FONT_NAME, size=12)
F_BOLD = Font(name=FONT_NAME, size=12, bold=True)
F_TITLE = Font(name=FONT_NAME, size=16, bold=True)
F_SUB = Font(name=FONT_NAME, size=13, bold=True)
F_NOTE = Font(name=FONT_NAME, size=11, italic=True, color="555555")
F_HEAD = Font(name=FONT_NAME, size=12, bold=True)
F_LINK = Font(name=FONT_NAME, size=12, color="1F3864", underline="single")

FILL_HEAD = PatternFill("solid", fgColor="E7E6E6")   # light graphite
FILL_TOTAL = PatternFill("solid", fgColor="F2EBD9")  # pale gold
FILL_FINAL = PatternFill("solid", fgColor="E6D7AE")  # gold
FILL_OUT = PatternFill("solid", fgColor="F5F5F5")    # row outside limitation window
FILL_MISSING = PatternFill("solid", fgColor="FFFF00")  # detail not filled in the form (as in the claim)

THIN = Side(style="thin", color="7F7F7F")
HAIR = Side(style="hair", color="A6A6A6")
MED = Side(style="medium", color="404040")
B_CELL = Border(left=HAIR, right=HAIR, top=HAIR, bottom=HAIR)
B_HEAD = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
B_TOTAL = Border(left=THIN, right=THIN, top=MED, bottom=MED)

A_RIGHT = Alignment(horizontal="right", vertical="center", wrap_text=True, readingOrder=2)
A_CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True, readingOrder=2)
A_NUM = Alignment(horizontal="center", vertical="center")

FMT_MONEY = '#,##0.00'
FMT_NUM2 = '#,##0.00'
FMT_INT = '#,##0'
FMT_PCT = '0.00%'
FMT_PCT0 = '0%'
FMT_FRAC = '0.0000'  # a share of a year as a decimal (user, 12.12.2026)
FMT_DATE = 'dd.mm.yyyy'
FMT_MONTH = '[$-40D]mmmm yyyy'

TERMINATION = {"fired": "פוטר", "resigned_as_fired": "התפטר בדין מפוטר", "resigned": "התפטר", "other_stop": "הפסקת העבודה"}
INDUSTRY = {"general": "כללי", "construction": "בניין", "cleaning": "ניקיון", "agriculture": "חקלאות", "metal": "מתכת, חשמל ואלקטרוניקה", "wood": "עץ (עד 20 עובדים)", "wood_large": "עץ (מעל 20 עובדים)", "garages": "מוסכים", "gardening": "גננות ונוי", "halls": "אולמות וגני אירועים", "metal_large": "מתכת (מעל 20 עובדים)"}
RECREATION_VALUE_2026 = date(2026, 7, 1)  # the day value that LEGAL_TEXT's recreation rule [value] cites
# right_id -> topic in docs/legal/LEGAL_TEXT.md
RIGHT_TOPIC = {"salary_completion": "salary", "meal_allowance": "meal_allowance"}


# Rules a sheet states next to the figure they explain, and only when they apply; not in the line of sources
_STATED_IN_THE_SHEET = {("severance", "last_wage"), ("severance", "wage_cut"), ("recreation", "due"), ("recreation", "due_monthly"),
                        ("severance", "s14"), *((t, "supplements") for t in ("overtime", "severance", "pension"))}


def legal_line(topic: str, industry: str | None, skip: set[str] = frozenset()) -> str | None:
    """'הזכות מחושבת מכוח: <sources>.' for a topic and industry; None when the map has none.
    skip: the general rules that nothing in the claim period used."""
    t = legal_text().topics.get(topic)
    if not t:
        return None
    extra = t["byIndustry"].get(industry or "general") or []
    keys = {x["key"] for x in extra}
    items = [x for x in t["general"] if x["key"] not in keys and x["key"] not in skip
             and (topic, x["key"]) not in _STATED_IN_THE_SHEET] + extra
    # Sections of the same statute or order are listed together: "סעיפים 2(א), 16(א) לחוק ..."
    laws: dict[str, list[str]] = {}
    for x in items:
        for part in x["source"].split("; "):
            m = re.match(r"^(?:סעיף|סעיפים) (.+?) ל((?:חוק|צו|תקנות|הסכם).+)$", part) or \
                re.match(r"^(תקנה .+?) ל((?:תקנות).+)$", part)
            law, sec = (m.group(2), m.group(1)) if m else (part, None)
            secs = laws.setdefault(law, [])
            if sec and sec not in secs:
                secs.append(sec)
    out = []
    for law, secs in laws.items():
        if not secs:
            out.append(law)
        else:
            many = len(secs) > 1 or " ו-" in secs[0] or "–" in secs[0]
            word = "" if secs[0].startswith("תקנה") else ("סעיפים " if many else "סעיף ")
            out.append(f"{word}{', '.join(secs)} ל{law}")
    return f"הזכות מחושבת מכוח: {'; '.join(out)}." if out else None


def unused_rules(rid: str, ctx: "Ctx") -> set[str]:
    """The general rules of a right that no claimed row used: the youth hours of an adult, and the
    recreation day's value from 1.7.2026 in a claim that ends before it."""
    def claimed(month) -> bool:
        return ctx.keep_expired or ctx.frac(*month_bounds(month)) > 0
    if rid == "overtime":
        young = any(is_youth_shift(sh) and claimed(shift_month(sh)) for sh in ctx.s.get("shifts") or [])
        return set() if young else {"youth"}
    if rid == "recreation":
        years = (ctx.s["rights_results"].get("recreation") or {}).get("years") or []
        late = any(d(sg["segment_end"]) >= RECREATION_VALUE_2026 for y in years for sg in y["segments"])
        return set() if late else {"value"}
    return set()


def legal_rule(topic: str, key: str) -> str | None:
    """'<rule> (<source>).' of one general rule in docs/legal/LEGAL_TEXT.md."""
    for x in (legal_text().topics.get(topic) or {}).get("general") or []:
        if x["key"] == key:
            return f"{x['rule'].rstrip('.')} ({x['source']})."
    return None


# The extension order a table comes from (user, 12.12.2026: name the industry, or the general order)
_ORDER_INDUSTRY = {"construction": "הבנייה", "cleaning": "הניקיון", "agriculture": "החקלאות",
                   "metal": "המתכת, החשמל והאלקטרוניקה", "wood": "העץ (עד 20 עובדים)",
                   "wood_large": "העץ (מעל 20 עובדים)", "metal_large": "המתכת (מעל 20 עובדים)", "garages": "המוסכים", "gardening": "הגננות והנוי",
                   "halls": "האולמות וגני האירועים"}


def order_name(industry: str | None) -> str:
    ind = _ORDER_INDUSTRY.get(industry or "general")
    return f"צו ההרחבה בענף {ind}" if ind else "צו ההרחבה הכללי"


WEEKDAY_HE = {"Sunday": "ראשון", "Monday": "שני", "Tuesday": "שלישי", "Wednesday": "רביעי",
              "Thursday": "חמישי", "Friday": "שישי", "Saturday": "שבת"}


def d(s: Any) -> date | None:
    if s is None or s == "":
        return None
    if isinstance(s, date):
        return s
    return date.fromisoformat(str(s)[:10])


def fmt_d(x: date | None) -> str:
    return x.strftime("%d.%m.%Y") if x else ""


# Only when the claim period has shifts before the 18th birthday
OT_YOUTH_LINE = ("עד שמלאו לעובד 18 שנה: שעות נוספות הן השעות שמעבר ל-8 שעות ביום, ל-7 שעות בערב מנוחה או ערב חג "
                 "ול-40 שעות בשבוע, לפי סעיף 20 לחוק עבודת הנוער, התשי\"ג-1953.")


def is_youth_shift(sh: dict) -> bool:
    """A shift before the worker's 18th birthday (overtime/SKILL.md §Under 18)."""
    return "under 18" in str(sh.get("threshold_reason") or "")


def shift_month(sh: dict) -> tuple[int, int]:
    """The month a shift is counted in (Shift.month); a file saved before the field: its assigned day's."""
    if sh.get("assigned_month"):
        return tuple(sh["assigned_month"])
    day = sh.get("assigned_day") or sh["date"]
    return int(day[:4]), int(day[5:7])


def month_bounds(ym) -> tuple[date, date]:
    y, m = int(ym[0]), int(ym[1])
    return date(y, m, 1), date(y, m, calendar.monthrange(y, m)[1])


# ---------------------------------------------------------------------------
# Generic table sheet
# ---------------------------------------------------------------------------

@dataclass
class Col:
    key: str
    label: str
    width: float
    fmt: str | None = None
    total: bool = False          # SUM in totals row
    param: Any = None            # value in the parameter row (e.g. a multiplier)
    param_fmt: str | None = None


FRAC = "frac"        # a row's share of the claim period (not a column: see RightSheet.table)
_FRAC_MARK = "\x00FRAC\x00"
_AMOUNT_MARK = "\x00AMOUNT\x00"


@dataclass
class SheetResult:
    name: str
    title: str
    full_cell: str               # total before limitation
    claimable_cell: str          # total after limitation
    deduction_cell: str
    final_cell: str
    checks: list[str] = field(default_factory=list)


class RightSheet:
    TABLE_TOP = 7

    def __init__(self, wb: Workbook, name: str, title: str, ctx: "Ctx", prefix: str | None = None):
        self.prefix = prefix or ctx.prefix
        # An appendix sheet is titled by its letter, as the claim cites it (user, 12.12.2026)
        letter = ctx.appendix_letter if self.prefix == ctx.prefix else None
        self.label = f"נספח {letter}" if letter else self.prefix
        self.ws = wb.create_sheet(name)
        self.name = name
        self.title = title
        self.ctx = ctx
        self.ws.sheet_view.rightToLeft = True
        self.ws.sheet_view.showGridLines = False
        self.notes: list[str] = []
        self.cols: list[Col] = []
        self.L: dict[str, str] = {}
        self.row = 1
        self.first_data = None
        self.last_data = None
        self.skipped = 0
        # a file may keep and shade them (drop_expired = False)
        self.drop_expired = not ctx.keep_expired
        self._values: dict[int, dict[str, Any]] = {}
        self.virtual_amount = False  # see table()
        self.extra_cols = 0        # columns of a table to the left of the main one (left_table)

    # -- header block ---------------------------------------------------------
    def header(self, method: list[str], limitation: str | None):
        """Title and parties on top; the explanation ("כללי חישוב זכות") is kept and placed beside
        the table, to its left, in finish() (user, 12.12.2026: above the table it pushed the table
        out of view and the frozen header rows hid it)."""
        ws = self.ws
        # The appendix sheet is titled by its letter, as the claim cites it (user, 12.12.2026)
        head = f"{self.label} – {self.title}"
        ws.cell(1, 1, head).font = F_TITLE
        parties_cell(ws.cell(2, 1), self.ctx.case_line)
        lines = list(method)
        # The law or order the right is calculated under (user, 12.12.2026)
        rid = self.ctx.current_right
        law = legal_line(RIGHT_TOPIC.get(rid, rid), self.ctx.inp.get("industry"), unused_rules(rid, self.ctx)) if rid else None
        if law:
            lines.append(law)
        # Vacation: the limitation rule and its source too (user, 12.12.2026; verified in Nevo 11.12)
        if rid == "vacation":
            lim_src = legal_rule("limitation", "vacation")
            if lim_src:
                lines.append(lim_src)
        if limitation:
            lines.append(limitation)
        self.explain = lines
        # Every right links to the full salary calculation; the link selects the column it uses
        self.salary_link = None
        if self.ctx.salary_links:
            from .salary_sheet import COMPONENT, COMPONENT_NAME
            comp = COMPONENT.get(self.name, "")
            what = f": {COMPONENT_NAME[comp]}" if comp else ""
            self.salary_link = (f"תחשיב השכר המלא{what} – גיליון \"תחשיב שכר\"", self.ctx.salary_links[comp])
        self.row = 4
        if not self.EXPLAIN_SIDE:
            r = 3
            if self.ctx.rules_heading:
                ws.cell(r, 1, "כללי חישוב זכות").font = F_BOLD
                r += 1
            self._explain_rows = []
            for line in lines:
                ws.cell(r, 1, line).font = F_BODY
                self._explain_rows.append(r)
                r += 1
            if self.salary_link:
                label, loc = self.salary_link
                c = ws.cell(r, 1, label)
                c.hyperlink = Hyperlink(ref=c.coordinate, location=loc)
                c.font = F_LINK
                r += 1
            self.explain, self.salary_link = [], None
            self.row = r + 1

    # The explanation: above the table (prints on the fewest pages), not frozen, so it scrolls away
    # and only the table's header row stays (user, 12.12.2026); or beside the table, to its left
    EXPLAIN_SIDE = False
    EXPLAIN_WIDTH = 64

    def _place_explanation(self) -> int:
        """The explanation block left of the table (and of a side table): a heading, one merged
        cell holding all the lines, and the salary link. Answers the number of columns it takes."""
        lines = getattr(self, "explain", None)
        if not lines and not getattr(self, "salary_link", None):
            return 0
        ws = self.ws
        col = len(self.cols) + self.extra_cols + 2
        ws.column_dimensions[get_column_letter(col - 1)].width = 3
        ws.column_dimensions[get_column_letter(col)].width = self.EXPLAIN_WIDTH
        r = self.header_rows[0]
        if self.ctx.rules_heading:
            h = ws.cell(r, col, "כללי חישוב זכות")
            h.font = F_HEAD
            h.fill = FILL_HEAD
            h.border = B_HEAD
            h.alignment = A_CENTER
            r = self.header_rows[1] + 1
        if lines:
            text = "\n\n".join(lines)
            n_lines = sum(max(1, math.ceil(len(x) * 1.15 / self.EXPLAIN_WIDTH)) for x in lines) + len(lines) - 1
            # rows of at least 15pt each; a text line takes ~16pt
            rows = max(1, math.ceil(n_lines * 16 / 15) + 1)
            ws.merge_cells(start_row=r, start_column=col, end_row=r + rows - 1, end_column=col)
            c = ws.cell(r, col, text)
            c.font = F_BODY
            c.alignment = Alignment(horizontal="right", vertical="top", wrap_text=True, readingOrder=2)
            c.border = B_CELL
            r += rows
        if self.salary_link:
            label, loc = self.salary_link
            c = ws.cell(r, col, label)
            c.hyperlink = Hyperlink(ref=c.coordinate, location=loc)
            c.font = F_LINK
            c.alignment = A_RIGHT
            r += 1
        self.explain_end = r
        return 2

    def table(self, cols: list[Col]):
        ws = self.ws
        # No "share of the claim period" column (user 11.12: not relevant). A row's share is still
        # in its claim formula, as a number (see add); a row wholly in the period shows the amount.
        cols = [c for c in cols if c.key != FRAC]
        # Court appendix: nothing time-barred is shown, not even in totals (user, 11.12.2026). The
        # full amount is not a column: the "claim" column (amount × share of the claim period)
        # takes its place and label, and its formula holds the amount's own formula.
        keys = [c.key for c in cols]
        self.virtual_amount = self.drop_expired and "amount" in keys and "claim" in keys
        if self.virtual_amount:
            label = next(c.label for c in cols if c.key == "amount")
            cols = [c for c in cols if c.key != "amount"]
            cols = [Col(c.key, label, c.width, c.fmt, c.total, c.param, c.param_fmt) if c.key == "claim" else c
                    for c in cols]
        self.cols = cols
        self.L = {c.key: get_column_letter(i + 1) for i, c in enumerate(cols)}
        last_col = get_column_letter(len(cols))
        # merge header text lines across table width
        width = sum(c.width or 10 for c in cols)
        for r in range(1, self.row - 1):
            if ws.cell(r, 1).value is None:
                continue
            ws.merge_cells(f"A{r}:{last_col}{r}")
            # Excel wraps by screen font widths; printed text is a little wider and its line starts
            # were cut at the right edge (user, 12.12.2026): an indent keeps a margin
            ws.cell(r, 1).alignment = A_RIGHT if r < 3 else Alignment(
                horizontal="right", vertical="center", wrap_text=True, readingOrder=2, indent=1)
            # A long line wraps: grow the row so it is not cut off
            text = str(ws.cell(r, 1).value or "")
            lines = max(1, math.ceil(len(text) * 1.25 / max(width - 4, 1)))
            ws.row_dimensions[r].height = 27 if r == 1 else max(21, 16 * lines + 4)
        hr = self.row
        has_params = any(c.param is not None for c in cols)
        for i, c in enumerate(cols, start=1):
            cell = ws.cell(hr, i, c.label)
            cell.font = F_HEAD
            cell.fill = FILL_HEAD
            cell.border = B_HEAD
            cell.alignment = A_CENTER
            ws.column_dimensions[get_column_letter(i)].width = c.width
            if has_params:
                p = ws.cell(hr + 1, i, c.param)
                p.font = F_HEAD
                p.fill = FILL_HEAD
                p.border = B_HEAD
                p.alignment = A_CENTER
                if c.param_fmt:
                    p.number_format = c.param_fmt
        ws.row_dimensions[hr].height = 45
        self.header_rows = (hr, hr + (1 if has_params else 0))
        self.param_row = hr + 1 if has_params else None
        self.row = self.header_rows[1] + 1
        self.first_data = self.row
        # Freezing the rows above the table would keep the explanation on screen and hide the
        # table: frozen only when the explanation is beside it
        if self.EXPLAIN_SIDE:
            ws.freeze_panes = f"A{self.row}"

    def P(self, key: str) -> str:
        """Absolute reference to a column's parameter cell."""
        return f"{self.L[key]}${self.param_row}"

    def add(self, values: dict[str, Any], shade: bool = False):
        """values: key -> value, or callable(row, L) -> formula string.

        shade=True marks a row wholly outside the limitation window: it is left out of
        the appendix (user decision 10.12: time-barred periods are not shown at all).
        """
        if shade and self.drop_expired:
            self.skipped += 1
            return
        r = self.row
        self._values[r] = values
        self._write_row(r, values)
        ws = self.ws
        for i, c in enumerate(self.cols, start=1):
            cell = ws.cell(r, i)
            v = cell.value
            cell.font = F_BODY
            cell.border = B_CELL
            if isinstance(v, str) and not v.startswith("="):
                cell.alignment = A_RIGHT
            else:
                cell.alignment = A_NUM
            if c.fmt:
                cell.number_format = c.fmt
            if shade:
                cell.fill = FILL_OUT
        ws.row_dimensions[r].height = 18.5
        self.last_data = r
        self.row += 1

    def _write_row(self, r: int, values: dict[str, Any]):
        """Write a row's values; formulas get the row's share of the claim period as a number."""
        fr = values.get(FRAC)
        L = {**self.L, FRAC: _FRAC_MARK}
        if self.virtual_amount:
            L["amount"] = _AMOUNT_MARK

        def render(v):
            if callable(v):
                v = v(r, L)
                if isinstance(v, str) and _FRAC_MARK in v:
                    share = "" if fr is None or float(fr) == 1.0 else f"*{float(fr)!r}"
                    v = v.replace(f"*{_FRAC_MARK}{r}", share)
                    assert _FRAC_MARK not in v, v
            return v

        amount = None
        if self.virtual_amount:
            a = render(values.get("amount"))
            amount = a[1:] if isinstance(a, str) and a.startswith("=") else repr(float(a or 0))
        for i, c in enumerate(self.cols, start=1):
            v = render(values.get(c.key))
            if amount is not None and isinstance(v, str) and _AMOUNT_MARK in v:
                v = v.replace(f"{_AMOUNT_MARK}{r}", f"({amount})")
                # "=(x)" reads better as "=x"
                if v == f"=({amount})":
                    v = f"={amount}"
                assert _AMOUNT_MARK not in v, v
            self.ws.cell(r, i).value = v

    def set_frac(self, r: int, fr: float):
        """Change a written row's share of the claim period."""
        values = dict(self._values[r])
        values[FRAC] = fr
        self._values[r] = values
        self._write_row(r, values)

    def totals(self, label_key: str, label: str = "סה\"כ"):
        ws = self.ws
        r = self.row
        for i, c in enumerate(self.cols, start=1):
            cell = ws.cell(r, i)
            cell.font = F_BOLD
            cell.fill = FILL_TOTAL
            cell.border = B_TOTAL
            cell.alignment = A_NUM
            if c.key == label_key:
                cell.value = label
                cell.alignment = A_RIGHT
            elif c.total and self.first_data and self.last_data:
                cell.value = f"=SUM({self.L[c.key]}{self.first_data}:{self.L[c.key]}{self.last_data})"
                if c.fmt:
                    cell.number_format = c.fmt
        self.total_row = r
        self.row += 2

    def tcell(self, key: str) -> str:
        if key == "amount" and self.virtual_amount:
            key = "claim"
        return f"{self.L[key]}{self.total_row}"

    def summary_block(self, full_ref: str, claimable_ref: str, deduction: float,
                      deduction_label: str = "בניכוי הפרשות/תשלומי המעסיק") -> SheetResult:
        """Bottom block: full → limitation → deduction → claim. Placed in the last two columns."""
        ws = self.ws
        n = len(self.cols)
        lab_col, val_col = max(1, n - 3), n
        lab_l = get_column_letter(lab_col)
        val_l = get_column_letter(val_col)
        if self.drop_expired:  # court appendix: the claim period only (user, 11.12.2026)
            rows = [
                ("סכום לפני ניכויים", f"={claimable_ref}", F_BODY, None),
                (deduction_label, -float(deduction) if deduction else 0, F_BODY, None),
                ("סכום לתביעה", None, F_BOLD, FILL_FINAL),
            ]
        else:
            rows = [
                ("סכום מחושב (לפני התיישנות)", f"={full_ref}", F_BODY, None),
                ("בניכוי סכום שהתיישן", f"=-({full_ref}-{claimable_ref})", F_BODY, None),
                (deduction_label, -float(deduction) if deduction else 0, F_BODY, None),
                ("סכום לתביעה", None, F_BOLD, FILL_FINAL),
            ]
        start = self.row
        for i, (label, val, font, fill) in enumerate(rows):
            r = start + i
            ws.merge_cells(f"{lab_l}{r}:{get_column_letter(val_col - 1)}{r}")
            lc = ws.cell(r, lab_col, label)
            lc.font = font
            lc.alignment = A_RIGHT
            if val is None:  # as in the app: a deduction larger than the right leaves 0, not a debt
                val = f"=MAX(0,SUM({val_l}{start}:{val_l}{r - 1}))"
            vc = ws.cell(r, val_col, val)
            vc.font = font
            vc.number_format = FMT_MONEY
            vc.alignment = A_NUM
            for cc in range(lab_col, val_col + 1):
                ws.cell(r, cc).border = B_HEAD if fill is None else B_TOTAL
                if fill:
                    ws.cell(r, cc).fill = fill
        self.row = start + len(rows) + 1
        q = f"'{self.name}'!"
        if self.drop_expired:
            return SheetResult(
                name=self.name, title=self.title,
                full_cell=f"{q}${val_l}${start}",
                claimable_cell=f"{q}${val_l}${start}",
                deduction_cell=f"{q}${val_l}${start + 1}",
                final_cell=f"{q}${val_l}${start + 2}",
            )
        return SheetResult(
            name=self.name, title=self.title,
            full_cell=f"{q}${val_l}${start}",
            claimable_cell=f"{q}${val_l}${start}+{q}${val_l}${start + 1}",
            deduction_cell=f"{q}${val_l}${start + 2}",
            final_cell=f"{q}${val_l}${start + 3}",
        )

    def left_table(self, title: str, heads: tuple[str, ...], rows: list[tuple]) -> list[list[str]]:
        """A small table to the left of the main table (RTL: the next columns after a gap), from
        the main table's header row, e.g. the days by seniority (user, 11.12.2026). Answers the
        absolute reference of every value cell: refs[row][k] for rows[row][k + 1]."""
        ws = self.ws
        c0 = len(self.cols) + 2
        r = self.header_rows[0]
        # The title names the law or order the values come from: it wraps over the table's width
        t = ws.cell(r - 1, c0, title)
        t.font = F_BOLD
        t.alignment = Alignment(horizontal="right", vertical="bottom", wrap_text=True, readingOrder=2)
        if len(heads) > 1:
            ws.merge_cells(start_row=r - 1, start_column=c0, end_row=r - 1, end_column=c0 + len(heads) - 1)
        width = 12 + 11 * (len(heads) - 1)
        lines = max(1, math.ceil(len(title) * 1.15 / width))
        cur = ws.row_dimensions[r - 1].height or 15
        ws.row_dimensions[r - 1].height = max(cur, 15 * lines + 4)
        refs: list[list[str]] = []
        for i, row in enumerate([heads] + rows):
            head = i == 0
            line = []
            for k, val in enumerate(row):
                c = ws.cell(r, c0 + k, val)
                c.font = F_HEAD if head else F_BODY
                c.border = B_HEAD if head else B_CELL
                c.alignment = A_CENTER
                if head:
                    c.fill = FILL_HEAD
                elif k:
                    line.append(f"${get_column_letter(c0 + k)}${r}")
            if not head:
                refs.append(line)
            r += 1
        for k in range(len(heads)):
            ws.column_dimensions[get_column_letter(c0 + k)].width = 11 if k else 12
        ws.column_dimensions[get_column_letter(c0 - 1)].width = 3
        self.extra_cols = len(heads) + 1
        return refs


    def note(self, text: str):
        n = len(self.cols)
        r = self.row
        self.ws.merge_cells(f"A{r}:{get_column_letter(n)}{r}")
        c = self.ws.cell(r, 1, text)
        as_text(c)
        c.font = F_NOTE
        c.alignment = A_RIGHT
        # Height by the wrapped line count, so a long note is never cut off (Excel does not auto-fit merged cells)
        width = sum((self.ws.column_dimensions[get_column_letter(i)].width or 10) for i in range(1, n + 1))
        lines = max(1, math.ceil(len(text) * 1.15 / max(width, 1)))
        self.ws.row_dimensions[r].height = max(18, 15 * lines + 4)
        self.row += 1

    def finish(self, landscape: bool | None = None):
        ws = self.ws
        n = len(self.cols)
        extra = self.extra_cols + self._place_explanation()
        ws.print_title_rows = f"{self.header_rows[0]}:{self.header_rows[1]}"
        last_row = max(self.row, getattr(self, "explain_end", 0))
        ws.print_area = f"A1:{get_column_letter(n + extra)}{last_row}"
        setup_print(ws, True if extra > self.extra_cols else
                    (landscape if landscape is not None else n + extra > 8), self.ctx, self.title, self.prefix,
                    self.label if self.label != self.prefix else None)


def as_text(cell) -> None:
    """Keep a typed text (a name, a note) as text: openpyxl makes any string that starts with "="
    a formula, so a client name like "=HYPERLINK(...)" would run in Excel."""
    if isinstance(cell.value, str) and cell.value.startswith("="):
        cell.data_type = "s"


def parties_cell(cell, text: str) -> None:
    """The "X נ' Y" line: yellow while a name is still a placeholder ("[שם הנתבע]"), as in the claim."""
    cell.value = text
    as_text(cell)
    cell.font = F_SUB
    if "[" in text:
        cell.fill = FILL_MISSING


def setup_print(ws, landscape: bool, ctx: "Ctx", title: str, prefix: str = "נספח חישובים",
                letter_label: str | None = None):
    """A4 print setup. A sheet the claim cites by letter carries that label alone ("נספח א'"),
    bold, in the top-left corner of every page (user, 16.12.2026); other sheets "<prefix> – <title>"."""
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    # Every sheet prints portrait, fitted to the page width (user chose 12.12.2026 between all
    # portrait and all landscape: fewest pages). `landscape` is kept for callers but ignored.
    ws.page_setup.orientation = "portrait"
    ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.print_options.horizontalCentered = True
    # Printing all sheets at once, each sheet still counts its own pages from 1
    ws.page_setup.firstPageNumber = 1
    ws.page_setup.useFirstPageNumber = True
    ws.page_margins.left = ws.page_margins.right = 0.4
    ws.page_margins.top = 0.6
    ws.page_margins.bottom = 0.6
    ws.page_margins.header = ws.page_margins.footer = 0.25
    for hf in (ws.oddHeader, ws.evenHeader):
        hf.right.text = ctx.case_line
        hf.right.font = FONT_NAME
        hf.right.size = 9
        if letter_label:
            # RLM keeps the geresh after the letter ("נספח א'") in a header Excel lays out LTR
            hf.left.text = letter_label + "\u200f"
            hf.left.font = f"{FONT_NAME},Bold"
            hf.left.size = 14
        else:
            hf.left.text = f"{prefix} – {title}"
            hf.left.font = FONT_NAME
            hf.left.size = 9
    for hf in (ws.oddFooter, ws.evenFooter):
        # The page within the sheet: printing all sheets at once, a total would count the whole file
        hf.center.text = "&P"
        hf.center.font = FONT_NAME
        hf.center.size = 9


# ---------------------------------------------------------------------------
# Context
# ---------------------------------------------------------------------------

class Ctx:
    def __init__(self, ssot: dict, prefix: str = "נספח חישובים",
                 keep_expired: bool = False):
        self.s = ssot
        self.prefix = prefix              # title of every sheet: "נספח חישובים – שעות נוספות"
        self.keep_expired = keep_expired  # show time-barred rows (shaded) instead of leaving them out
        self.current_right: str | None = None  # right being built (its legal source line)
        self.appendix_letter: str | None = None  # the claim cites the sheet by it (12.12.2026)
        self.rules_heading = True         # "כללי חישוב זכות" above each sheet's explanation
        self.salary_links: dict[str, str] = {}  # component -> range in "תחשיב שכר" (salary_sheet)
        self.extra_docs: list = []        # other normative sources of the case (אש"ל: תקשי"ר), numbered with the gross-up's
        self.sources_sheet: str | None = None  # the sources tab, once built
        self.inp = ssot["input"]
        pd = self.inp.get("personal_details") or {}
        self.female = (self.inp.get("claim_document") or {}).get("plaintiff_gender") == "female"
        dd = self.inp.get("defendant_details") or {}
        # A name not filled is the claim's placeholder (yellow in the summary sheet)
        self.worker = " ".join(x.strip() for x in [pd.get("first_name"), pd.get("last_name")]
                               if x and x.strip()) or "[שם התובע]"
        self.defendant = (dd.get("name") or "").strip() or "[שם הנתבע]"
        # Further defendants (sued jointly and severally): "X נ' Y ואח'"
        more = any(isinstance(x, dict) and ((x.get("name") or "").strip() or (x.get("id_number") or "").strip())
                   for x in self.inp.get("additional_defendants") or [])
        self.case_line = f"{self.worker} נ' {self.defendant}" + (" ואח'" if more else "")
        # No filing date entered: limitation used the calculation date (timeline_data)
        tl = (ssot.get("limitation_results") or {}).get("timeline_data") or {}
        self.filing = d(self.inp.get("filing_date") or tl.get("filing_date"))
        lim = ssot.get("limitation_results") or {}
        self.windows = {w["type_id"]: w for w in lim.get("windows", [])}
        self.per_right_lim = lim.get("per_right", {})
        self.month_fractions = {
            t: {tuple(x["month"]): float(x["fraction"]) for x in rows}
            for t, rows in (lim.get("month_fractions") or {}).items()
        }
        self.summary = {p["right_id"]: p for p in ssot["claim_summary"]["per_right"]}
        self.pmr_w = self._pmr_weights()
        # Split periods are divided by employed days only, as in the pipeline
        self.employed = [(d(ep["start"]), d(ep["end"])) for ep in self.inp.get("employment_periods") or []]

    def _pmr_weights(self) -> dict:
        """Share of each PMR in its month (same rule as app/utils/pmr_weights.py)."""
        pmrs = self.s.get("period_month_records") or []
        month_hours = {tuple(m["month"]): m["total_regular_hours"] for m in self.s.get("month_aggregates") or []}
        by_month: dict = {}
        for p in pmrs:
            by_month.setdefault(tuple(p["month"]), []).append(p)
        w = {}
        for ym, ps in by_month.items():
            if len(ps) == 1:
                w[(ps[0]["effective_period_id"], ym)] = 1.0
                continue
            total = month_hours.get(ym) or sum(p["total_regular_hours"] or 0 for p in ps)
            for p in ps:
                w[(p["effective_period_id"], ym)] = ((p["total_regular_hours"] or 0) / total) if total else 1 / len(ps)
        return w

    def win_start(self, type_id: str) -> date | None:
        w = self.windows.get(type_id)
        return d(w["effective_window_start"]) if w else None

    def frac(self, start: date, end: date, type_id: str = "general") -> float:
        """A calendar month's part in the claim period, as the limitation phase computed it
        (ssot/SKILL.md layer 6, month_fractions). A work year's part is on the year
        (claimable_fraction) and a period's on its layer-8 block: the export never filters by
        the window itself."""
        if type_id == "none":
            return 1.0
        if not (start.day == 1 and (start.year, start.month) == (end.year, end.month)
                and end.day == calendar.monthrange(end.year, end.month)[1]):
            raise ValueError(f"not a calendar month: {start}..{end}")
        if type_id not in self.month_fractions:
            return 1.0  # no window of this type: nothing is time-barred
        return self.month_fractions[type_id].get((start.year, start.month), 0.0)

    def _due_note(self, w: dict, right: str) -> str:
        """Why the first month (recreation: year) is whole: the date it was due (limitation/SKILL.md)."""
        eff = d(w["effective_window_start"])
        if right == "holidays" or not any(s and s < eff <= e for s, e in self.employed if e):
            return ""
        if right == "recreation":
            keys = {"due" if y.get("payment_due") else "due_monthly" for y in self.s["rights_results"]["recreation"]["years"]}
            return "".join(f" {legal_rule('recreation', k)}" for k in sorted(keys))
        return f" {legal_rule('limitation', 'month_due')}" if eff.day > 1 else ""

    def lim_line(self, type_id: str, right: str = "") -> str | None:
        if type_id == "none":
            return None  # what does not apply is not written (user, 11.12.2026)
        w = self.windows.get(type_id)
        if not w:
            return None
        base = d(w["base_window_start"])
        eff = d(w["effective_window_start"])
        if type_id == "vacation":
            # The vacation window ends with the employment, not on the filing date (pipeline.py)
            last = max((e for _, e in self.employed if e), default=None)
            end = min(x for x in (last, self.filing) if x) if (last or self.filing) else None
            if end and eff and eff > end:
                # Filed more than three years after the employment ended: nothing is claimable
                return f"{w['type_name']}: התביעה לחופשה התיישנה, כי הוגשה יותר משלוש שנים לאחר סיום העבודה."
            until = "סיום העבודה" if last and end == last else "יום הגשת התביעה"
            txt = f"תקופת התביעה ({w['type_name']}): מיום {fmt_d(eff)} ועד {until} {fmt_d(end)}"
        else:
            txt = f"תקופת התביעה ({w['type_name']}): מיום {fmt_d(eff)} ועד יום הגשת התביעה {fmt_d(self.filing)}"
        fr = w.get("freeze_periods_applied") or []
        if fr and eff != base:
            # the freeze that applied, without the period there would have been without it
            names = ", ".join(f"{f['name']} ({f['days']} ימים)" for f in fr)
            txt += f", כולל {names}"
        return f"{txt}.{self._due_note(w, right) if type_id == 'general' else ''}"

    def deduction(self, right_id: str) -> float:
        return float(self.summary.get(right_id, {}).get("deduction_amount") or 0)


def lim_col(type_id: str) -> list[Col]:
    if type_id == "none":
        return []
    return [Col("claim", "לתביעה (₪)", 14, FMT_MONEY, total=True)]


def claim_formula(amount_key: str):
    return lambda r, L: f"={L[amount_key]}{r}*{L['frac']}{r}"


def group_consecutive(items: list[dict], key: Callable[[dict], tuple]) -> list[list[dict]]:
    """Group consecutive months (sorted) that share the same key."""
    groups: list[list[dict]] = []
    prev_ym = None
    for it in items:
        ym = tuple(it["month"])
        k = key(it)
        contiguous = prev_ym is not None and (
            (ym[0] == prev_ym[0] and ym[1] == prev_ym[1] + 1)
            or (ym[0] == prev_ym[0] + 1 and ym[1] == 1 and prev_ym[1] == 12))
        if groups and contiguous and key(groups[-1][-1]) == k:
            groups[-1].append(it)
        else:
            groups.append([it])
        prev_ym = ym
    return groups


def _monthly_grouped_sheet(wb, ctx, *, right_id, name, title, method, items, lim_type,
                           value_cols: list[Col], key, amount_formula, row_values, full_of,
                           extra_rows: Callable | None = None, landscape=None, due: Callable | None = None):
    """due: False for a month in which nothing is due (the waiting period): it gets no row."""
    rs = RightSheet(wb, name, title, ctx)
    rs.header(method, ctx.lim_line(lim_type))
    cols = [Col("from", "מחודש", 15, FMT_MONTH), Col("to", "עד חודש", 15, FMT_MONTH),
            Col("n", "חודשים", 8, FMT_INT, total=True)] + value_cols + \
           [Col("amount", "סכום (₪)", 14, FMT_MONEY, total=True)] + lim_col(lim_type)
    rs.table(cols)
    full = claim = 0.0
    items = sorted((it for it in items if due is None or due(it)), key=lambda x: tuple(x["month"]))
    fr_of = lambda it: ctx.frac(*month_bounds(it["month"]), lim_type)
    for grp in group_consecutive(items, lambda it: key(it) + (fr_of(it),)):
        fr = fr_of(grp[0])
        row = {"from": month_bounds(grp[0]["month"])[0], "to": month_bounds(grp[-1]["month"])[0],
               "n": len(grp), "amount": amount_formula, "frac": fr, "claim": claim_formula("amount")}
        row.update(row_values(grp[0]))
        rs.add(row, shade=fr == 0)
        g_full = sum(full_of(it) for it in grp)
        full += g_full
        claim += g_full * fr
    rs.totals("from")
    return rs, full, claim


# =============================================================================
# Overtime columns: the tier (125%) apart from what is claimed for it
# =============================================================================

OT_CLAIM_PARAM = "שיעור נתבע:"
OT_GLOBAL_LINE = ("שעה נוספת שהשכר הגלובלי לא שילם עליה כלל נתבעת במלוא ערכה ועוד התוספת (למשל 125%), "
                  "ולא בתוספת בלבד (25%).")


def ot_full_hour(rate: float, claim: float) -> bool:
    """Global pay: the whole hour is claimed (125%), not the premium only (25%)."""
    return claim >= rate - 1e-9


def ot_column_label(in_rest: bool, rate: float, claim: float, any_full: bool) -> str:
    """"שעות 125%"; when the sheet has global pay, also what is claimed for them."""
    label = f"שעות {round(rate * 100)}%" + (" במנוחה השבועית" if in_rest else "")
    if any_full:
        label += " – השעה והתוספת" if ot_full_hour(rate, claim) else " – התוספת בלבד"
    return label
