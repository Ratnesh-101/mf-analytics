"""ReportLab (PDF) and python-pptx (PPTX) layout helpers and shared palette."""

from __future__ import annotations

import re
from pathlib import Path
from xml.sax.saxutils import escape

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT, TA_RIGHT
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.lib.utils import ImageReader
from reportlab.platypus import Image, KeepTogether, Paragraph, Table, TableStyle

NAVY_HEX = "#1F2A44"
TEAL_HEX = "#1B9AAA"
LIGHT_BG_HEX = "#F3F5F8"
RED_HEX = "#C0392B"
BORDER_HEX = "#D5DCE4"
TEXT_HEX = "#222222"
MUTED_HEX = "#5A6577"

NAVY_RL = colors.HexColor(NAVY_HEX)
TEAL_RL = colors.HexColor(TEAL_HEX)
LIGHT_BG_RL = colors.HexColor(LIGHT_BG_HEX)
RED_RL = colors.HexColor(RED_HEX)
BORDER_RL = colors.HexColor(BORDER_HEX)
TEXT_RL = colors.HexColor(TEXT_HEX)
MUTED_RL = colors.HexColor(MUTED_HEX)

NAVY_PPT = RGBColor(0x1F, 0x2A, 0x44)
TEAL_PPT = RGBColor(0x1B, 0x9A, 0xAA)
LIGHT_BG_PPT = RGBColor(0xF3, 0xF5, 0xF8)
RED_PPT = RGBColor(0xC0, 0x39, 0x2B)
BORDER_PPT = RGBColor(0xD5, 0xDC, 0xE4)
TEXT_PPT = RGBColor(0x22, 0x22, 0x22)
MUTED_PPT = RGBColor(0x5A, 0x65, 0x77)
WHITE_PPT = RGBColor(0xFF, 0xFF, 0xFF)

_TAG_RE = re.compile(r"<[^>]+>")

_PDF_CHAR_MAP = str.maketrans(
    {
        "\u2014": "-",
        "\u2013": "-",
        "\u2212": "-",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2026": "...",
        "\u2022": "*",
        "\u00a0": " ",
    }
)


def pdf_safe(text: str) -> str:
    """Replace rupee glyph and non-latin-1 characters with ReportLab Helvetica-safe equivalents."""
    s = str(text)
    s = s.replace("\u20b9 ", "INR ").replace("\u20b9", "INR ")
    s = s.translate(_PDF_CHAR_MAP)
    return s.encode("latin-1", errors="replace").decode("latin-1")


def _rl_styles() -> dict[str, ParagraphStyle]:
    """Build ReportLab paragraph styles with keepWithNext headings and non-splitting table cells."""
    base = getSampleStyleSheet()["Normal"]
    title = ParagraphStyle(
        "RptTitle",
        parent=base,
        fontName="Helvetica-Bold",
        fontSize=22,
        leading=27,
        textColor=NAVY_RL,
        alignment=TA_LEFT,
        spaceAfter=8,
    )
    subtitle = ParagraphStyle(
        "RptSubtitle",
        parent=base,
        fontName="Helvetica-Oblique",
        fontSize=12,
        leading=16,
        textColor=TEAL_RL,
        alignment=TA_LEFT,
        spaceAfter=14,
    )
    h1 = ParagraphStyle(
        "RptH1",
        parent=base,
        fontName="Helvetica-Bold",
        fontSize=15,
        leading=19,
        textColor=NAVY_RL,
        alignment=TA_LEFT,
        spaceBefore=12,
        spaceAfter=6,
        keepWithNext=1,
    )
    h2 = ParagraphStyle(
        "RptH2",
        parent=base,
        fontName="Helvetica-Bold",
        fontSize=12,
        leading=15,
        textColor=TEAL_RL,
        alignment=TA_LEFT,
        spaceBefore=8,
        spaceAfter=4,
        keepWithNext=1,
    )
    body = ParagraphStyle(
        "RptBody",
        parent=base,
        fontName="Helvetica",
        fontSize=10,
        leading=14,
        textColor=TEXT_RL,
        alignment=TA_LEFT,
        spaceAfter=5,
    )
    bullet = ParagraphStyle(
        "RptBullet",
        parent=body,
        leftIndent=14,
        firstLineIndent=-10,
        spaceAfter=3,
    )
    caption = ParagraphStyle(
        "RptCaption",
        parent=base,
        fontName="Helvetica-Oblique",
        fontSize=8.5,
        leading=11,
        textColor=MUTED_RL,
        alignment=TA_LEFT,
        spaceBefore=3,
        spaceAfter=9,
    )
    footnote = ParagraphStyle(
        "RptFootnote",
        parent=base,
        fontName="Helvetica-Oblique",
        fontSize=8.5,
        leading=11.5,
        textColor=MUTED_RL,
        alignment=TA_LEFT,
        spaceBefore=6,
        spaceAfter=4,
    )
    cell_l = ParagraphStyle(
        "RptCellL",
        parent=base,
        fontName="Helvetica",
        fontSize=8,
        leading=10,
        textColor=TEXT_RL,
        alignment=TA_LEFT,
        spaceBefore=0,
        spaceAfter=0,
        splitLongWords=1,
    )
    cell_r = ParagraphStyle(
        "RptCellR", parent=cell_l, alignment=TA_RIGHT, splitLongWords=1
    )
    cell_h = ParagraphStyle(
        "RptCellH",
        parent=cell_l,
        fontName="Helvetica-Bold",
        textColor=colors.white,
        splitLongWords=1,
    )
    cell_hr = ParagraphStyle(
        "RptCellHR", parent=cell_h, alignment=TA_RIGHT, splitLongWords=1
    )
    return {
        "title": title,
        "subtitle": subtitle,
        "h1": h1,
        "h2": h2,
        "body": body,
        "bullet": bullet,
        "caption": caption,
        "footnote": footnote,
        "cell_l": cell_l,
        "cell_r": cell_r,
        "cell_h": cell_h,
        "cell_hr": cell_hr,
    }


def _compute_col_widths(
    headers: list[str],
    rows: list[list[str]],
    total_width: float,
    min_col_width: float = 0.95 * cm,
) -> list[float]:
    """Compute column widths proportional to content while preventing mid-word header wraps."""
    n = len(headers)
    if n == 0:
        return []
    weights = []
    for c in range(n):
        texts = [_TAG_RE.sub("", str(headers[c]))]
        texts += [_TAG_RE.sub("", str(row[c])) for row in rows if c < len(row)]
        longest = max(len(t) for t in texts)
        longest_word = max((len(w) for w in texts[0].split()), default=0)
        weights.append(max(longest, 1.3 * longest_word, 1.0))
    widths = [total_width * w / sum(weights) for w in weights]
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
    widths[widths.index(max(widths))] += total_width - sum(widths)
    return widths


def _rl_table(
    headers: list[str],
    rows: list[list[str]],
    col_widths: list[float] | None,
    right_cols: set[int],
    styles: dict,
    total_width: float = 17.2 * cm,
) -> Table:
    """Create a styled ReportLab Table, computing column widths automatically if None."""
    if col_widths is None:
        col_widths = _compute_col_widths(headers, rows, total_width)
    formatted = [
        [
            Paragraph(escape(pdf_safe(str(h))), styles["cell_hr"] if i in right_cols else styles["cell_h"])
            for i, h in enumerate(headers)
        ]
    ]
    for row in rows:
        formatted.append(
            [
                Paragraph(escape(pdf_safe(str(val))), styles["cell_r"] if i in right_cols else styles["cell_l"])
                for i, val in enumerate(row)
            ]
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


def _rl_section(
    heading_text: str, first_flowable, styles: dict, level: str = "h1"
) -> KeepTogether:
    """Keep a section heading together with its first following flowable."""
    return KeepTogether([Paragraph(pdf_safe(heading_text), styles[level]), first_flowable])


def _rl_callout(text: str, styles: dict, border_color=TEAL_RL) -> Table:
    """Render a shaded callout box with a colored left accent border."""
    p = Paragraph(pdf_safe(text), styles["body"])
    tbl = Table([[p]], colWidths=[17.2 * cm])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BG_RL),
                ("LINEBEFORE", (0, 0), (0, -1), 3.0, border_color),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ]
        )
    )
    return tbl


def _rl_image(
    path: Path, max_w: float = 16.0 * cm, max_h: float = 8.5 * cm
) -> Image:
    """Load an image scaled proportionally within max_w x max_h."""
    iw, ih = ImageReader(str(path)).getSize()
    scale = min(max_w / iw, max_h / ih)
    img = Image(str(path), width=iw * scale, height=ih * scale)
    img.hAlign = "CENTER"
    return img


def _bullet(text: str, styles: dict) -> Paragraph:
    """Create a bulleted ReportLab Paragraph."""
    return Paragraph(f"&bull;&nbsp;{pdf_safe(text)}", styles["bullet"])


def _add_slide_header(slide, title_text: str, slide_w: int) -> None:
    """Add a slide title and teal accent bar, scaling font size slightly for long titles."""
    tb = slide.shapes.add_textbox(
        Inches(0.55), Inches(0.24), slide_w - Inches(1.1), Inches(0.78)
    )
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = title_text
    p.font.name = "Calibri"
    p.font.size = Pt(24 if len(title_text) > 64 else 27)
    p.font.bold = True
    p.font.color.rgb = NAVY_PPT

    bar = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE,
        Inches(0.55),
        Inches(1.06),
        slide_w - Inches(1.1),
        Inches(0.04),
    )
    bar.fill.solid()
    bar.fill.fore_color.rgb = TEAL_PPT
    bar.line.fill.background()


def _clip_bullet(text: str, max_chars: int = 135) -> str:
    clean = " ".join(str(text).split())
    return clean if len(clean) <= max_chars else clean[: max_chars - 3].rstrip() + "..."


def _set_native_bullet(paragraph) -> None:
    """Turn a paragraph into a real PowerPoint bullet with a hanging indent."""
    ppr = paragraph._p.get_or_add_pPr()
    ppr.set("marL", "285750")
    ppr.set("indent", "-285750")
    font = ppr.makeelement(qn("a:buFont"), {"typeface": "Arial"})
    char = ppr.makeelement(qn("a:buChar"), {"char": "\u2022"})
    ppr.append(font)
    ppr.append(char)


def _add_bullets(
    slide,
    bullets: list[str],
    left: float,
    top: float,
    width: float,
    height: float,
    font_size: int = 16,
    max_bullets: int | None = None,
    max_chars: int = 140,
) -> None:
    """Add wrapped bullet points to a slide, clipping count/length to avoid overflow."""
    items = bullets[:max_bullets] if max_bullets is not None else bullets
    tb = slide.shapes.add_textbox(
        Inches(left), Inches(top), Inches(width), Inches(height)
    )
    tf = tb.text_frame
    tf.word_wrap = True
    for i, text in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = _clip_bullet(text, max_chars)
        _set_native_bullet(p)
        p.font.name = "Calibri"
        p.font.size = Pt(font_size)
        p.font.color.rgb = TEXT_PPT
        p.space_after = Pt(8)


def _add_picture_fit(
    slide, img_path: Path, left: float, top: float, max_w: float, max_h: float
) -> None:
    """Insert an image centered and aspect-fitted inside the target bounding box."""
    iw, ih = ImageReader(str(img_path)).getSize()
    scale = min(max_w / iw, max_h / ih)
    w_in = iw * scale
    h_in = ih * scale
    x_in = left + (max_w - w_in) / 2.0
    y_in = top + (max_h - h_in) / 2.0
    slide.shapes.add_picture(
        str(img_path), Inches(x_in), Inches(y_in), Inches(w_in), Inches(h_in)
    )


def _add_ppt_table(
    slide,
    headers: list[str],
    rows: list[list[str]],
    left: float,
    top: float,
    width: float,
    col_fractions: list[float] | None = None,
    row_height: float = 0.42,
    right_cols: set[int] | None = None,
    font_pt: int = 12,
) -> float:
    """Add a styled PPTX table and return its bottom y coordinate in inches."""
    if right_cols is None:
        right_cols = set()
    n_rows = len(rows) + 1
    total_height = row_height * n_rows
    if not headers:
        return float(top + total_height)
    tbl = slide.shapes.add_table(
        n_rows,
        len(headers),
        Inches(left),
        Inches(top),
        Inches(width),
        Inches(total_height),
    ).table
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


def _set_notes(slide, text: str) -> None:
    """Set speaker notes text on a slide."""
    slide.notes_slide.notes_text_frame.text = text


def _validate_slide_bounds(prs: Presentation) -> None:
    """Assert that every shape on every slide fits within slide dimensions."""
    sw = prs.slide_width
    sh = prs.slide_height
    for s_idx, slide in enumerate(prs.slides, start=1):
        for sh_idx, shape in enumerate(slide.shapes, start=1):
            assert shape.left >= 0, f"Slide {s_idx} shape {sh_idx} left < 0"
            assert shape.top >= 0, f"Slide {s_idx} shape {sh_idx} top < 0"
            assert (
                shape.left + shape.width <= sw
            ), f"Slide {s_idx} shape {sh_idx} exceeds slide width"
            assert (
                shape.top + shape.height <= sh
            ), f"Slide {s_idx} shape {sh_idx} exceeds slide height"
