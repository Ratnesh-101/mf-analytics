```python
import re

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT, TA_RIGHT
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import KeepTogether, Paragraph, Table, TableStyle

from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

_TAG_RE = re.compile(r"<[^>]+>")


def _rl_styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()["Normal"]
    title = ParagraphStyle(
        "RptTitle", parent=base, fontName="Helvetica-Bold", fontSize=20, leading=24,
        textColor=NAVY_RL, alignment=TA_LEFT, spaceAfter=6)
    subtitle = ParagraphStyle(
        "RptSubtitle", parent=base, fontName="Helvetica-Oblique", fontSize=11, leading=14,
        textColor=MUTED_RL, alignment=TA_LEFT, spaceAfter=12)
    h1 = ParagraphStyle(
        "RptH1", parent=base, fontName="Helvetica-Bold", fontSize=15, leading=18,
        textColor=NAVY_RL, alignment=TA_LEFT, spaceBefore=10, spaceAfter=6, keepWithNext=1)
    h2 = ParagraphStyle(
        "RptH2", parent=base, fontName="Helvetica-Bold", fontSize=12, leading=15,
        textColor=TEAL_RL, alignment=TA_LEFT, spaceBefore=8, spaceAfter=4, keepWithNext=1)
    body = ParagraphStyle(
        "RptBody", parent=base, fontName="Helvetica", fontSize=9.5, leading=13,
        textColor=TEXT_RL, alignment=TA_LEFT, spaceAfter=5)
    bullet = ParagraphStyle(
        "RptBullet", parent=body, leftIndent=14, bulletIndent=4, spaceAfter=3)
    caption = ParagraphStyle(
        "RptCaption", parent=base, fontName="Helvetica-Oblique", fontSize=8, leading=10,
        textColor=MUTED_RL, alignment=TA_LEFT, spaceBefore=3, spaceAfter=10)
    cell_l = ParagraphStyle(
        "RptCellL", parent=base, fontName="Helvetica", fontSize=8.5, leading=10.5,
        textColor=TEXT_RL, alignment=TA_LEFT, spaceBefore=0, spaceAfter=0, splitLongWords=0)
    cell_r = ParagraphStyle(
        "RptCellR", parent=cell_l, alignment=TA_RIGHT, splitLongWords=0)
    cell_h = ParagraphStyle(
        "RptCellH", parent=cell_l, fontName="Helvetica-Bold", textColor=colors.white,
        splitLongWords=0)
    cell_hr = ParagraphStyle(
        "RptCellHR", parent=cell_h, alignment=TA_RIGHT, splitLongWords=0)
    return {
        "title": title, "subtitle": subtitle, "h1": h1, "h2": h2, "body": body,
        "bullet": bullet, "caption": caption, "cell_l": cell_l, "cell_r": cell_r,
        "cell_h": cell_h, "cell_hr": cell_hr,
    }


def _compute_col_widths(headers: list[str], rows: list[list[str]], total_width: float,
                        min_col_width: float = 0.95 * cm) -> list[float]:
    n = len(headers)
    if n == 0:
        return []
    weights = []
    for c in range(n):
        texts = [_TAG_RE.sub("", str(headers[c]))]
        texts += [_TAG_RE.sub("", str(row[c])) for row in rows if c < len(row)]
        longest = max(len(t) for t in texts)
        # boost the header's longest single word so it never wraps mid-word
        longest_word = max((len(w) for w in texts[0].split()), default=0)
        weights.append(max(longest, 1.3 * longest_word, 1.0))
    widths = [total_width * w / sum(weights) for w in weights]
    # pin columns below the minimum, share remaining slack by weight
    for _ in range(n):
        under = [i for i in range(n) if widths[i] < min_col_width]
        if not under:
            break
        for i in under:
            widths[i] = min_col_width
        free = [i for i in range(n) if widths[i] > min_col_width]
        free_weight = sum(weights[i] for i in free)
        if not free or free_weight <= 0:
            break
        avail = total_width - min_col_width * (n - len(free))
        for i in free:
            widths[i] = avail * weights[i] / free_weight
    # absorb floating-point drift in the widest column
    widths[widths.index(max(widths))] += total_width - sum(widths)
    return widths


def _rl_table(headers: list[str], rows: list[list[str]], col_widths: list[float] | None,
              right_cols: set[int], styles: dict, total_width: float = 17.2 * cm) -> Table:
    if col_widths is None:
        col_widths = _compute_col_widths(headers, rows, total_width)
    formatted = [
        [Paragraph(h, styles["cell_hr"] if i in right_cols else styles["cell_h"])
         for i, h in enumerate(headers)]
    ]
    for row in rows:
        formatted.append(
            [Paragraph(str(val), styles["cell_r"] if i in right_cols else styles["cell_l"])
             for i, val in enumerate(row)]
        )
    cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), NAVY_RL),
        ("LINEBELOW", (0, 0), (-1, 0), 1.0, TEAL_RL),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ]
    if rows:
        cmds.append(("LINEBELOW", (0, 1), (-1, -1), 0.4, BORDER_RL))
        for r in range(2, len(rows) + 1, 2):
            cmds.append(("BACKGROUND", (0, r), (-1, r), LIGHT_BG_RL))
    tbl = Table(formatted, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(TableStyle(cmds))
    return tbl


def _rl_section(heading_text: str, first_flowable, styles: dict,
                level: str = "h1") -> KeepTogether:
    return KeepTogether([Paragraph(heading_text, styles[level]), first_flowable])


def _add_ppt_table(slide, headers: list[str], rows: list[list[str]], left: float,
                   top: float, width: float, col_fractions: list[float] | None = None,
                   row_height: float = 0.42, right_cols: set[int] | None = None,
                   font_pt: int = 12) -> float:
    if right_cols is None:
        right_cols = set()
    n_rows = len(rows) + 1
    total_height = row_height * n_rows
    if not headers:
        return float(top + total_height)
    tbl = slide.shapes.add_table(
        n_rows, len(headers), Inches(left), Inches(top), Inches(width),
        Inches(total_height)).table
    for r in range(n_rows):
        tbl.rows[r].height = Inches(row_height)
    fracs = None
    if col_fractions is not None and len(col_fractions) == len(headers):
        fsum = sum(col_fractions)
        if fsum > 0:
            fracs = [f / fsum for f in col_fractions]
    if fracs is None:
        fracs = [1.0 / len(headers)] * len(headers)
    for c, frac in enumerate(fracs):
        tbl.columns[c].width = Inches(width * frac)
    for c, h in enumerate(headers):
        cell = tbl.cell(0, c)
        cell.fill.solid()
        cell.fill.fore_color.rgb = NAVY_PPT
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        para = cell.text_frame.paragraphs[0]
        para.alignment = PP_ALIGN.RIGHT if c in right_cols else PP_ALIGN.LEFT
        run = para.add_run()
        run.text = str(h)
        run.font.bold = True
        run.font.size = Pt(font_pt)
        run.font.name = "Calibri"
        run.font.color.rgb = WHITE_PPT
    for r, row in enumerate(rows, start=1):
        for c in range(len(headers)):
            cell = tbl.cell(r, c)
            cell.fill.solid()
            cell.fill.fore_color.rgb = LIGHT_BG_PPT if r % 2 == 0 else WHITE_PPT
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            para = cell.text_frame.paragraphs[0]
            para.alignment = PP_ALIGN.RIGHT if c in right_cols else PP_ALIGN.LEFT
            run = para.add_run()
            run.text = str(row[c]) if c < len(row) else ""
            run.font.size = Pt(font_pt)
            run.font.name = "Calibri"
            run.font.color.rgb = TEXT_PPT
    return float(top + total_height)
```

- Expects the host color constants (`NAVY_RL/TEAL_RL/LIGHT_BG_RL/BORDER_RL/TEXT_RL/MUTED_RL`, `NAVY_PPT/LIGHT_BG_PPT/TEXT_PPT/WHITE_PPT`) to already exist; the repeated module imports are idempotent.
- Column weights = max stripped text length, with a 1.3× boost on the header's longest word; the min-width water-fill pins narrow columns, shares slack by weight, and patches fp drift onto the widest column so widths sum exactly.
- `keepWithNext` on h1/h2 plus `_rl_section`'s `KeepTogether` means a heading never strands at a page bottom while its first flowable moves to the next page.
- `_add_ppt_table` returns the table's bottom y (inches), so subsequent bullets/callouts can be stacked without overlap; explicit fills/fonts override the default PPTX table theme.
