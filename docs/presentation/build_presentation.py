"""Build the updated LIFEKEY code-implementation seminar presentation.

Rebuilds docs/LIFEKEY-Presentation.pptx (16:9) from verified facts about the
current app: 21 routers, 42 tables, 8 migrations, 39 pages, 101 tests,
RapidOCR / faster-whisper small / NLLB-200 local engines, and the emergency
QR + PIN / signed-in professional / offline card flows.

Usage:
    .\.venv\Scripts\python.exe docs\presentation\build_presentation.py
    .\.venv\Scripts\python.exe docs\presentation\build_presentation.py --out path.pptx
"""
from __future__ import annotations

import argparse
from pathlib import Path

from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
DEFAULT_OUT = ROOT / "docs" / "LIFEKEY-Presentation.pptx"

# ---------------------------------------------------------------------------
# Design tokens (match the LIFEKEY lavender / indigo palette + old deck)
# ---------------------------------------------------------------------------
W, H = 13.333, 7.5
ML, CW = 0.55, 12.23
FONT = "Calibri"
MONO = "Consolas"

PURPLE = "8B5CF6"
VIOLET = "6D45D9"
DEEP = "1E1B4B"
DARK = "1F2937"
BODY = "334155"
GREY = "475569"
MUTED = "64748B"
TEAL = "0D9488"
TEAL_BRIGHT = "14B8A6"
AMBER = "B45309"
ROSE = "BE123C"

SOFT_PURPLE = "F5F3FF"
SOFT_LAV = "F8F7FD"
BORDER = "E6E1F7"
LAV_BORDER = "DDD6FE"
SOFT_TEAL = "F0FDFA"
TEAL_BORDER = "99F6E4"
SOFT_AMBER = "FFFBEB"
AMBER_BORDER = "FDE68A"
SOFT_ROSE = "FFF1F2"
ROSE_BORDER = "FECDD3"
LINE = "E5E7EB"


def C(hexstr: str) -> RGBColor:
    return RGBColor.from_string(hexstr)


# ---------------------------------------------------------------------------
# Low-level helpers
# ---------------------------------------------------------------------------
def _no_line(shape) -> None:
    shape.line.fill.background()


def _flat(shape) -> None:
    try:
        shape.shadow.inherit = False
    except Exception:
        pass


def rect(slide, x, y, w, h, fill, line=None, shape=MSO_SHAPE.RECTANGLE, radius=None, line_w=0.75):
    shp = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if radius is not None and shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        try:
            shp.adjustments[0] = radius
        except Exception:
            pass
    shp.fill.solid()
    shp.fill.fore_color.rgb = C(fill)
    if line:
        shp.line.color.rgb = C(line)
        shp.line.width = Pt(line_w)
    else:
        _no_line(shp)
    _flat(shp)
    tf = shp.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = Inches(0.06)
    tf.margin_top = tf.margin_bottom = Inches(0.03)
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    return shp


def _set_bullet(p, char="•", color=None, marL=0.22, indent=-0.22):
    pPr = p._p.get_or_add_pPr()
    pPr.set("marL", str(int(Inches(marL))))
    pPr.set("indent", str(int(Inches(indent))))
    buClr = etree.SubElement(pPr, qn("a:buClr"))
    srgb = etree.SubElement(buClr, qn("a:srgbClr"))
    srgb.set("val", color or TEAL)
    buFont = etree.SubElement(pPr, qn("a:buFont"))
    buFont.set("typeface", "Arial")
    buChar = etree.SubElement(pPr, qn("a:buChar"))
    buChar.set("char", char)


def _spacing(p, before, after, line):
    if before:
        p.space_before = Pt(before)
    if after:
        p.space_after = Pt(after)
    if line:
        p.line_spacing = line


def _fill_tf(
    tf,
    paras,
    size=14,
    color=DARK,
    bold=False,
    font=FONT,
    align=PP_ALIGN.LEFT,
    line_spacing=1.0,
    space_after=0,
    bullet=None,
    bullet_color=None,
):
    """paras: str | list of (str | dict{runs, ...})."""
    if isinstance(paras, (str, dict)):
        paras = [paras]
    for i, item in enumerate(paras):
        if isinstance(item, str):
            item = {"runs": item}
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        _spacing(
            p,
            item.get("space_before", 0),
            item.get("space_after", space_after),
            item.get("line_spacing", line_spacing),
        )
        p.alignment = item.get("align", align)
        b = item.get("bullet", bullet)
        if b:
            _set_bullet(
                p,
                char=b,
                color=item.get("bullet_color", bullet_color or TEAL_BRIGHT),
                marL=item.get("marL", 0.22),
                indent=item.get("indent", -0.22),
            )
        runs = item.get("runs", "")
        if isinstance(runs, str):
            runs = [(runs, {})]
        p_size = item.get("size", size)
        p_color = item.get("color", color)
        p_bold = item.get("bold", bold)
        p_font = item.get("font", font)
        # PowerPoint 2007/2010 can break wrapped long paragraphs containing
        # " · " word-by-word. Use a bullet separator instead for long body text.
        total_len = sum(len(t) for t, _ in runs)
        normalise = total_len > 45 and all(ropts.get("font", p_font) != MONO for _, ropts in runs)
        for text, ropts in runs:
            if normalise:
                text = text.replace("  ·  ", "  •  ").replace(" · ", " • ")
            r = p.add_run()
            r.text = text
            f = r.font
            f.name = ropts.get("font", p_font)
            f.size = Pt(ropts.get("size", p_size))
            f.bold = ropts.get("bold", p_bold)
            f.italic = ropts.get("italic", False)
            f.color.rgb = C(ropts.get("color", p_color))


def textbox(
    slide,
    x,
    y,
    w,
    h,
    paras,
    size=14,
    color=DARK,
    bold=False,
    font=FONT,
    align=PP_ALIGN.LEFT,
    anchor=MSO_ANCHOR.TOP,
    line_spacing=1.0,
    space_after=0,
    bullet=None,
    bullet_color=None,
    margins=(0.0, 0.0, 0.0, 0.0),
    wrap=True,
):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = wrap
    tf.auto_size = MSO_AUTO_SIZE.NONE
    tf.margin_left, tf.margin_right, tf.margin_top, tf.margin_bottom = [Inches(m) for m in margins]
    tf.vertical_anchor = anchor
    _fill_tf(
        tf,
        paras,
        size=size,
        color=color,
        bold=bold,
        font=font,
        align=align,
        line_spacing=line_spacing,
        space_after=space_after,
        bullet=bullet,
        bullet_color=bullet_color,
    )
    return tb


def card(
    slide,
    x,
    y,
    w,
    h,
    paras,
    fill=SOFT_LAV,
    line=BORDER,
    radius=0.09,
    margins=(0.16, 0.15, 0.11, 0.09),
    size=10.4,
    color=BODY,
    anchor=MSO_ANCHOR.TOP,
    align=PP_ALIGN.LEFT,
    line_spacing=0.98,
    space_after=2,
    bullet=None,
    line_w=0.75,
):
    shp = rect(slide, x, y, w, h, fill, line, MSO_SHAPE.ROUNDED_RECTANGLE, radius, line_w)
    tf = shp.text_frame
    tf.margin_left, tf.margin_right, tf.margin_top, tf.margin_bottom = [Inches(m) for m in margins]
    tf.vertical_anchor = anchor
    tf.word_wrap = True
    _fill_tf(
        tf,
        paras,
        size=size,
        color=color,
        align=align,
        line_spacing=line_spacing,
        space_after=space_after,
        bullet=bullet,
    )
    return shp


def badge(slide, x, y, w, h, text, fill, color="FFFFFF", size=9.2, bold=True, radius=0.3, line=None):
    shp = rect(slide, x, y, w, h, fill, line, MSO_SHAPE.ROUNDED_RECTANGLE, radius)
    tf = shp.text_frame
    tf.margin_left = tf.margin_right = Inches(0.04)
    tf.margin_top = tf.margin_bottom = Inches(0.0)
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    _fill_tf(tf, [{"runs": text, "align": PP_ALIGN.CENTER}], size=size, color=color, bold=bold, line_spacing=0.9)
    return shp


def header(slide, title, subtitle=None):
    textbox(slide, ML, 0.28, CW, 0.64, title, size=26, bold=True, color=PURPLE, anchor=MSO_ANCHOR.MIDDLE)
    rect(slide, ML, 0.98, 1.75, 0.065, TEAL_BRIGHT)
    if subtitle:
        textbox(slide, ML, 1.07, CW, 0.32, subtitle, size=11.5, color=GREY)


def footer(slide, idx, total):
    rect(slide, ML, 7.075, CW, 0.012, LINE)
    textbox(
        slide,
        ML,
        7.12,
        10.2,
        0.24,
        "LIFEKEY · Code Implementation Seminar · Synthetic demo data only · Not medical advice",
        size=8.3,
        color=MUTED,
    )
    textbox(
        slide,
        ML + CW - 1.4,
        7.12,
        1.4,
        0.24,
        f"{idx:02d} / {total:02d}",
        size=8.3,
        bold=True,
        color=PURPLE,
        align=PP_ALIGN.RIGHT,
    )


def add_table(
    slide,
    x,
    y,
    col_widths,
    rows,
    row_h=0.4,
    header_h=0.4,
    font_size=10.3,
    header_size=10.8,
    first_col_bold=True,
    center_cols=(),
    total_row=False,
    margins=(0.11, 0.08, 0.02, 0.02),
):
    nrows, ncols = len(rows), len(col_widths)
    width = sum(col_widths)
    height = header_h + row_h * (nrows - 1)
    shape = slide.shapes.add_table(nrows, ncols, Inches(x), Inches(y), Inches(width), Inches(height))
    tbl = shape.table
    tbl.first_row = False
    tbl.horz_banding = False
    # clean "No Style, No Grid" table style so our fills are all that show
    tblPr = shape._element.graphic.graphicData.tbl.tblPr
    for el in tblPr.findall(qn("a:tableStyleId")):
        tblPr.remove(el)
    style_el = etree.SubElement(tblPr, qn("a:tableStyleId"))
    style_el.text = "{2D5ABB26-0587-4C30-8999-92F81FD0307C}"
    for i, w in enumerate(col_widths):
        tbl.columns[i].width = Inches(w)
    for r, row in enumerate(rows):
        tbl.rows[r].height = Inches(header_h if r == 0 else row_h)
        is_header = r == 0
        is_total = total_row and r == nrows - 1
        for c, val in enumerate(row):
            cell = tbl.cell(r, c)
            cell.fill.solid()
            if is_header:
                bg = VIOLET
            elif is_total:
                bg = "EDE9FE"
            else:
                bg = SOFT_LAV if r % 2 == 0 else "FFFFFF"
            cell.fill.fore_color.rgb = C(bg)
            cell.margin_left = Inches(margins[0])
            cell.margin_right = Inches(margins[1])
            cell.margin_top = Inches(margins[2])
            cell.margin_bottom = Inches(margins[3])
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            tf = cell.text_frame
            tf.word_wrap = True
            tf.clear()
            p = tf.paragraphs[0]
            if c in center_cols:
                p.alignment = PP_ALIGN.CENTER
            if is_header:
                col, b, sz = "FFFFFF", True, header_size
            elif is_total:
                col, b, sz = DEEP, True, font_size
            elif c == 0 and first_col_bold:
                col, b, sz = DEEP, True, font_size
            else:
                col, b, sz = DARK, False, font_size
            _fill_tf(tf, [{"runs": str(val), "size": sz, "bold": b, "color": col, "line_spacing": 0.95}])
    return shape


# ---------------------------------------------------------------------------
# Slides
# ---------------------------------------------------------------------------
def slide_cover(prs):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    rect(s, 0.6, 0.42, 1.35, 0.07, TEAL_BRIGHT)
    textbox(s, 0.6, 0.56, 12.1, 0.42, "Sreenidhi Institute of Science and Technology", size=22, bold=True, color=PURPLE)
    textbox(s, 0.6, 0.99, 12.1, 0.32, "Department of Computer Science and Engineering", size=15.5, color=GREY)
    textbox(s, 0.6, 1.52, 12.1, 0.32, "A Major Project Code Implementation Seminar on", size=14.5, color=GREY)
    textbox(
        s,
        0.6,
        2.0,
        12.1,
        1.25,
        "LIFEKEY: AI-POWERED LIFELONG MEDICAL MEMORY & MULTILINGUAL CONSULTATION PLATFORM",
        size=29,
        bold=True,
        color=DEEP,
        line_spacing=1.0,
    )
    textbox(
        s,
        0.6,
        3.33,
        12.1,
        0.32,
        "Patient-owned medical memory · Real offline AI · Consent-enforced sharing · QR + PIN emergency access",
        size=13,
        color=GREY,
    )
    rect(s, 0.6, 3.78, 12.13, 0.013, LAV_BORDER)
    textbox(s, 0.6, 3.95, 6.0, 0.32, "Batch No: ____", size=13.5, color=GREY)
    for col_x, col_label in ((0.6, "Student 1"), (6.68, "Student 2"), (0.6, "Student 3"), (6.68, "Student 4")):
        pass
    textbox(s, 0.6, 4.44, 5.8, 0.32, "Student 1      ______________________", size=13, color=DARK)
    textbox(s, 6.68, 4.44, 5.8, 0.32, "Student 2      ______________________", size=13, color=DARK)
    textbox(s, 0.6, 4.92, 5.8, 0.32, "Student 3      ______________________", size=13, color=DARK)
    textbox(s, 6.68, 4.92, 5.8, 0.32, "Student 4      ______________________", size=13, color=DARK)
    for gx, glabel in ((0.6, "Internal Guide"), (4.68, "Project Coordinator"), (8.76, "Head of the Department")):
        textbox(
            s,
            gx,
            5.72,
            3.8,
            0.62,
            [
                {"runs": glabel, "size": 11.5, "color": GREY, "space_after": 1},
                {"runs": "______________", "size": 11.5, "color": GREY},
            ],
            line_spacing=1.0,
        )
    card(
        s,
        0.6,
        6.72,
        12.13,
        0.46,
        "All bundled data is synthetic · Not a medical device · Not HIPAA / GDPR / DPDP certified · Release 1297b5a · December 2026",
        fill=SOFT_PURPLE,
        line=LAV_BORDER,
        radius=0.25,
        size=10,
        color=VIOLET,
        align=PP_ALIGN.CENTER,
        anchor=MSO_ANCHOR.MIDDLE,
        margins=(0.1, 0.1, 0.02, 0.02),
        line_spacing=1.0,
    )


def slide_contents(prs, idx, total):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    header(s, "CONTENTS", "From problem to code, live screens, testing and honest limits.")
    items = [
        ("Abstract & Key Words", "What LIFEKEY is, in one page + the vocabulary", "3-4"),
        ("Introduction", "Context, problem, the big idea and boundaries", "5"),
        ("Existing System", "EHRs, storage apps, OCR tools, chatbots, comparison", "6-8"),
        ("Proposed System", "Architecture, eight key modules, six roles & access", "9-11"),
        ("AI Models & Engines", "Three real local models used as-is; no training", "12"),
        ("Emergency Access", "QR/code + PIN, signed-in professionals, offline card", "13"),
        ("Code Implementation", "Structure, backend, frontend, data, request flows", "14-18"),
        ("Demo Data & Accounts", "Synthetic seed, six logins, emergency demo values", "19"),
        ("Output Screens", "Map of 39 screens + nine-step live walkthrough", "20-21"),
        ("Quality & Testing", "101 backend tests, frontend checks, live checks", "22"),
        ("Honest Limits", "Real vs mocked vs not done; production checklist", "23"),
        ("References & Demo", "Libraries, models, standards, project links", "24-25"),
    ]
    for i, (title, desc, rng) in enumerate(items):
        col, row = i % 2, i // 2
        x = 0.55 + col * 6.20
        y = 1.55 + row * 0.87
        w, h = 6.03, 0.78
        card(s, x, y, w, h, "", fill=SOFT_LAV, line="EAE6F8", radius=0.12)
        badge(s, x + 0.14, y + 0.17, 0.44, 0.44, f"{i + 1:02d}", PURPLE, size=10.5, radius=0.22)
        textbox(
            s,
            x + 0.72,
            y + 0.09,
            w - 1.75,
            0.25,
            title,
            size=12.2,
            bold=True,
            color=DEEP,
        )
        textbox(s, x + 0.72, y + 0.36, w - 1.75, 0.32, desc, size=9.0, color=GREY)
        textbox(s, x + w - 1.0, y + 0.16, 0.84, 0.24, rng, size=9.2, bold=True, color=PURPLE, align=PP_ALIGN.RIGHT)
    footer(s, idx, total)


def slide_abstract(prs, idx, total):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    header(
        s,
        "ABSTRACT",
        "LIFEKEY in one page: patient-owned medical memory that is real, careful and honest about its limits.",
    )
    items = [
        (
            "What it is: ",
            "a patient-owned, AI-powered lifelong medical memory platform that collects, reads, organises, validates and connects records from hospitals, labs, doctors, prescriptions and consultations.",
        ),
        (
            "Full-stack build: ",
            "Next.js 14 + React + TypeScript + Tailwind front end (39 pages); FastAPI + SQLAlchemy 2 + Alembic backend (21 routers, 42 tables); PostgreSQL in production and SQLite locally.",
        ),
        (
            "Real document pipeline: ",
            "magic-byte validation → PDF text (pypdf) or OCR (RapidOCR + pypdfium2) → rule-based classification and extraction with evidence → human confirm or reject → verified memory.",
        ),
        (
            "Real offline AI, used as-is: ",
            "RapidOCR for scans, faster-whisper \u201csmall\u201d for speech and Meta NLLB-200 distilled 600M for translation across 200 languages. LIFEKEY trains no model.",
        ),
        (
            "Grounded answers: ",
            "patient-scoped RAG over the top 6 passages with citations, \u201cnot documented\u201d replies and correction notes; the default is extractive and uses no generative model.",
        ),
        (
            "Integrity & provenance: ",
            "duplicate, unit, date and contradiction checks feed a resolution queue; every fact links back to its source document, page and phrase, and originals are never overwritten.",
        ),
        (
            "Security enforced on the server: ",
            "RBAC + fine-grained patient consent + audit on every request; bcrypt (cost 12), JWT access 12 h + rotating refresh 7 days; emergency PIN lockout and 15-minute revocable sessions.",
        ),
        (
            "Honest boundaries: ",
            "all demo data is synthetic; ABDM is a clearly labelled sandbox mock; not a medical device; not HIPAA / GDPR / DPDP certified; not a replacement for clinicians or human interpreters.",
        ),
    ]
    paras = []
    for lead, rest in items:
        paras.append(
            {
                "runs": [(lead, {"bold": True, "color": DEEP}), (rest, {"color": DARK})],
                "space_after": 6.8,
                "line_spacing": 0.98,
            }
        )
    textbox(s, 0.55, 1.62, CW, 5.2, paras, size=14.0, bullet="•", bullet_color=TEAL_BRIGHT)
    footer(s, idx, total)


def slide_keywords(prs, idx, total):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    header(s, "KEY WORDS", "The vocabulary of the project, mapped to where each idea appears in LIFEKEY.")
    words = [
        ("Medical Memory", "a person's lifelong health record, kept useful across visits and providers."),
        ("Lifelong Health Record", "one timeline across hospitals, labs, prescriptions and languages."),
        ("Provenance", "every fact links to its source phrase, page, document and dates."),
        ("Medical Knowledge Graph", "typed events and links stored in ordinary relational tables."),
        ("Integrity & Conflict Resolution", "flags duplicates, contradictions, unit gaps and date problems."),
        ("Smart Scan & OCR", "validate, read, classify and extract with human confirmation."),
        ("Grounded RAG", "answers built from retrieved evidence with citations, never guesswork."),
        ("Multilingual Consultation", "speak in your language; confirmed summaries in 13 languages."),
        ("Consent & Sharing", "per-person, per-topic, record-level, expiring permissions with revoke."),
        ("Role-Based Access Control", "six roles, checked on the server on every request."),
        ("Emergency QR + PIN Break-glass", "safe, time-limited access when the patient cannot speak."),
        ("Offline AI Engines", "RapidOCR, faster-whisper and NLLB-200 running on the local CPU."),
        ("FHIR R4-style Export", "JSON, CSV, FHIR-shaped JSON and PDF exports on demand."),
        ("ABDM Sandbox Mock", "a labelled synthetic connector; real ABDM is not connected."),
        ("FastAPI + Next.js 14", "Python REST / WebSocket backend and TypeScript web app."),
        ("PostgreSQL / SQLite", "production database with a zero-setup local default."),
    ]
    for i, (title, desc) in enumerate(words):
        col, row = i // 8, i % 8
        x = 0.55 + col * 6.20
        y = 1.55 + row * 0.65
        rect(s, x, y + 0.06, 0.055, 0.45, TEAL_BRIGHT)
        textbox(s, x + 0.16, y + 0.02, 5.8, 0.25, title, size=11.8, bold=True, color=DEEP)
        textbox(s, x + 0.16, y + 0.28, 5.82, 0.26, desc, size=9.4, color=GREY)
    footer(s, idx, total)


def slide_intro(prs, idx, total):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    header(s, "INTRODUCTION", "Why medical memory is broken today, and the idea behind LIFEKEY.")
    top = [
        ("01 · CONTEXT", "Fragmented history", "A person's medical story is spread across hospitals, labs, paper, photos and languages. Patients rarely hold one reliable copy of their own record."),
        ("02 · PROBLEM", "Records you cannot trust", "Notes are incomplete or contradictory, sources are unclear, uploads are manual, and generic AI can invent facts. Sharing and emergency access are all-or-nothing and unaudited."),
        ("03 · IDEA", "Patient-owned memory", "One lifelong record where every fact is tied to its original source, AI helps only where it can be verified, and the patient decides who sees what."),
    ]
    for i, (tag, title, body) in enumerate(top):
        x = 0.55 + i * 4.13
        card(s, x, 1.55, 3.97, 2.36, "", fill="FFFFFF", line=BORDER, radius=0.07)
        badge(s, x + 0.16, 1.7, 1.62, 0.25, tag, SOFT_PURPLE, color=VIOLET, size=8.6, radius=0.3, line=LAV_BORDER)
        textbox(s, x + 0.16, 2.06, 3.65, 0.32, title, size=14.2, bold=True, color=DEEP)
        textbox(s, x + 0.16, 2.46, 3.65, 1.3, body, size=10.8, color=BODY, line_spacing=1.0)
    bottom = [
        ("What we built", "A working full-stack app: 39 screens, 21 API routers, 42 database tables, 8 migrations, real offline OCR / speech / translation, consent-enforced sharing, audited emergency access and 101 passing backend tests.", TEAL),
        ("What it is not", "Not a diagnostic tool, not a replacement for doctors or human interpreters, not certified for clinical use, not connected to live ABDM, and not trained on any medical dataset.", ROSE),
    ]
    for i, (title, body, accent) in enumerate(bottom):
        x = 0.55 + i * 6.20
        card(s, x, 4.1, 6.03, 2.02, "", fill=SOFT_LAV, line="E6E1F7", radius=0.07)
        rect(s, x + 0.16, 4.27, 0.06, 0.28, accent)
        textbox(s, x + 0.3, 4.25, 5.5, 0.3, title, size=13.0, bold=True, color=DEEP)
        textbox(s, x + 0.16, 4.64, 5.7, 1.35, body, size=10.9, color=BODY, line_spacing=1.0)
    card(
        s,
        0.55,
        6.3,
        CW,
        0.52,
        "Guiding rule:  \u201cnot documented\u201d is not the same as \u201cdoes not exist\u201d  ·  nothing is marked verified unless a human or provider verified it  ·  no diagnosis",
        fill=SOFT_PURPLE,
        line=LAV_BORDER,
        radius=0.2,
        size=10.4,
        color=DEEP,
        align=PP_ALIGN.CENTER,
        anchor=MSO_ANCHOR.MIDDLE,
        margins=(0.1, 0.1, 0.02, 0.02),
        line_spacing=1.0,
    )
    footer(s, idx, total)


def slide_existing(prs, idx, total):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    header(s, "EXISTING SYSTEM", "How records, OCR tools, chatbots and emergency access work without LIFEKEY.")
    items = [
        ("EHR", "Traditional EHR / EMR", "Hospital-centric and siloed. The patient has a limited view of their own history and little control over who sees it.", VIOLET),
        ("STORAGE", "Document-storage apps", "Upload and view only. No structure, no validation, no cross-provider timeline and no source trail.", TEAL),
        ("OCR", "OCR-only tools", "Pull raw text from scans but do not understand medicines, doses or lab values — and have no review step.", AMBER),
        ("CHATBOT", "Generic AI chatbots", "Answer without grounding in the patient's records; risk hallucination, give no citations and drift into diagnosis.", ROSE),
        ("EMERGENCY", "Emergency access today", "A paper card or nothing. No time limit, no audit trail, no patient notification and no way to revoke access.", GREY),
    ]
    for i, (tag, title, body, color) in enumerate(items):
        x = 0.55 + i * 2.47
        card(s, x, 1.55, 2.34, 3.6, "", fill="FFFFFF", line=BORDER, radius=0.09)
        badge(s, x + 0.16, 1.72, 1.12, 0.25, tag, color, size=8.2, radius=0.3)
        textbox(s, x + 0.16, 2.1, 2.02, 0.62, title, size=12.8, bold=True, color=DEEP, line_spacing=0.95)
        textbox(s, x + 0.16, 2.78, 2.02, 2.2, body, size=10.5, color=BODY, line_spacing=1.0)
    card(
        s,
        0.55,
        5.55,
        CW,
        0.86,
        [
            {
                "runs": [
                    ("The gap:  ", {"bold": True, "color": ROSE, "size": 11.2}),
                    (
                        "no lifelong cross-source memory · no integrity checks · no consent-enforced sharing · no multilingual access · no trustworthy evidence trail.",
                        {"color": DEEP, "size": 10.8},
                    ),
                ]
            }
        ],
        fill=SOFT_ROSE,
        line=ROSE_BORDER,
        radius=0.12,
        anchor=MSO_ANCHOR.MIDDLE,
        margins=(0.22, 0.2, 0.05, 0.05),
        line_spacing=1.0,
    )
    footer(s, idx, total)


def slide_limitations(prs, idx, total):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    header(s, "EXISTING SYSTEM — LIMITATIONS", "Eight recurring failure points that shaped every design choice in LIFEKEY.")
    items = [
        ("Fragmented history", "Records live in separate hospitals and apps; history is lost or re-entered manually at every visit."),
        ("Gaps mistaken for facts", "\u201cNot documented\u201d is treated as \u201cdoes not exist\u201d; missing evidence silently becomes a negative finding."),
        ("All-or-nothing sharing", "No per-person scope, expiry or revoke, and no receipts showing who looked at what and when."),
        ("No integrity checks", "Duplicate records, conflicting lab values, unit mismatches and inconsistent dates go unnoticed."),
        ("Language barriers", "Patients who think in another language depend on rushed, ad-hoc translation during short consultations."),
        ("Unsafe emergency access", "Opaque or missing access with no time limit, no logging, no notification and no control for the patient."),
        ("Ungrounded AI", "Generic models give confident answers that cannot be traced to a source and may be unsafe around medical facts."),
        ("No portable record", "Data stays locked in; exports are rare and there is no interoperable shape such as FHIR."),
    ]
    for i, (title, body) in enumerate(items):
        col, row = i % 2, i // 2
        x = 0.55 + col * 6.20
        y = 1.55 + row * 1.24
        card(s, x, y, 6.03, 1.12, "", fill=SOFT_LAV, line="E6E1F7", radius=0.1)
        badge(s, x + 0.15, y + 0.15, 0.36, 0.36, str(i + 1), SOFT_PURPLE, color=VIOLET, size=10.5, radius=0.5, line=LAV_BORDER)
        textbox(s, x + 0.64, y + 0.11, 5.25, 0.26, title, size=12.0, bold=True, color=DEEP)
        textbox(s, x + 0.64, y + 0.39, 5.25, 0.66, body, size=10.0, color=BODY, line_spacing=0.98)
    footer(s, idx, total)


def slide_comparison(prs, idx, total):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    header(s, "EXISTING SYSTEM vs LIFEKEY", "What changes when memory is patient-owned, evidence-linked and consent-enforced.")
    rows = [
        ["Aspect", "Typical existing tools", "LIFEKEY"],
        ["Ownership", "Hospital-centric, siloed", "Patient-owned; every fact links to its original source"],
        ["Capture", "Manual upload and re-entry", "Smart Scan → OCR → extraction → human confirm"],
        ["AI answers", "Ungrounded; may hallucinate", "Grounded RAG + citations + explicit \u201cnot documented\u201d"],
        ["Integrity", "None", "Integrity engine + conflict resolution queue"],
        ["Sharing", "Basic or none", "Per-person, per-topic, expiring consent + revocable links"],
        ["Emergency", "Paper card or nothing", "QR / code + PIN, signed-in pro, card; 15-min audited sessions"],
        ["Languages", "English only", "8 UI languages; offline Whisper + NLLB-200 translation"],
        ["Security", "Varies; often UI-only", "Server-side RBAC + consent + audit on every request"],
        ["Portability", "Locked in", "JSON, CSV, FHIR R4-style and PDF exports"],
        ["Honesty", "Often implied", "Synthetic data; labelled ABDM mock; clear limits"],
    ]
    add_table(s, 0.55, 1.55, [1.95, 4.1, 6.18], rows, row_h=0.4, header_h=0.4, font_size=10.2, header_size=10.6)
    textbox(
        s,
        0.55,
        6.22,
        CW,
        0.32,
        "Design summary only — the honest limits and mocks are listed on slide 23.",
        size=9.6,
        color=MUTED,
    )
    footer(s, idx, total)


def slide_architecture(prs, idx, total):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    header(s, "PROPOSED SYSTEM — ARCHITECTURE", "Five layers, one rule: every request is checked on the server, every time.")
    layers = [
        (
            "UI",
            "7C3AED",
            "Browser app — Next.js 14 + React 18 + TypeScript + Tailwind",
            "39 pages by role · 8 interface languages with Urdu RTL · accessibility: larger text, high contrast, reduced motion, read-aloud, plain language.",
        ),
        (
            "API",
            "4F46E5",
            "FastAPI server — REST + WebSocket; every request checked here",
            "21 routers (~149 endpoints) · JWT auth · RBAC + resource ownership + consent + audit enforced in backend dependencies before any data is returned.",
        ),
        (
            "CORE",
            "0D9488",
            "Domain services — the rules of the medical memory",
            "Memory & knowledge graph · integrity engine · provenance · consent & sharing · emergency (PIN, sessions, identity lookup) · consultation & Memory Mode · Ask AI / RAG · briefs · completeness · notifications · exports.",
        ),
        (
            "ENGINES",
            "B45309",
            "Real local engines first, then honest fallbacks",
            "RapidOCR + pypdf / pypdfium2 · faster-whisper small · NLLB-200 600M · 256-slot hashing embeddings · grounded extractive RAG · rule-based classification & extraction. Missing engine → \u201cunavailable\u201d, never invented output.",
        ),
        (
            "DATA",
            "475569",
            "Storage, integrations & interoperability",
            "42 tables (SQLite locally, PostgreSQL in production) · 8 Alembic migrations · originals kept in local storage · JSON / CSV / FHIR R4-style / PDF exports · ABDM sandbox mock · demo lab & email import · SMTP or outbox.",
        ),
    ]
    for i, (tag, color, title, body) in enumerate(layers):
        y = 1.55 + i * 1.04
        card(s, 0.55, y, 8.05, 0.94, "", fill="F9F8FE", line="E3DDF6", radius=0.1)
        badge(s, 0.67, y + 0.14, 1.28, 0.66, tag, color, size=9.4, radius=0.16)
        textbox(s, 2.1, y + 0.08, 6.35, 0.26, title, size=11.7, bold=True, color=DEEP)
        textbox(s, 2.1, y + 0.35, 6.35, 0.55, body, size=9.5, color=BODY, line_spacing=0.95)
    card(s, 8.8, 1.55, 3.98, 5.1, "", fill=SOFT_PURPLE, line=LAV_BORDER, radius=0.07)
    textbox(s, 8.98, 1.72, 3.62, 0.5, "Three rules that shape the build", size=13.0, bold=True, color=VIOLET, line_spacing=0.98)
    rules = [
        ("Server-side control", "Hiding a button is never security. Every request re-checks role, ownership and consent."),
        ("Evidence over invention", "Every fact keeps its source phrase and page. \u201cNot documented\u201d is a valid answer."),
        ("Honest capability states", "real_local → configured → demo → unavailable, shown live at /api/v1/system/capabilities."),
    ]
    for i, (t, b) in enumerate(rules):
        y = 2.45 + i * 1.32
        rect(s, 8.98, y + 0.04, 0.06, 0.24, TEAL_BRIGHT)
        textbox(s, 9.12, y, 3.45, 0.26, t, size=11.2, bold=True, color=DEEP)
        textbox(s, 9.12, y + 0.29, 3.45, 0.95, b, size=9.8, color=BODY, line_spacing=1.0)
    footer(s, idx, total)


def slide_modules(prs, idx, total):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    header(s, "PROPOSED SYSTEM — KEY MODULES", "Eight building blocks that turn uploaded records into trustworthy, shareable medical memory.")
    modules = [
        ("Lifelong memory & knowledge graph", "Typed medical events, conditions, medications, labs and knowledge-graph edges live in relational tables — no separate graph database is required."),
        ("Medical Memory Integrity Engine", "Flags duplicates, conflicting lab values, unit mismatches, inconsistent or missing dates, unreadable facts and contradictions in a resolution queue."),
        ("Provenance & verification", "Each fact records source document, page / phrase, dates, who supplied it, who verified it and confidence; originals are never overwritten."),
        ("Smart Scan document pipeline", "Checks extension, MIME type, size (25 MB) and magic bytes; reads digital PDFs, OCRs scans, classifies, extracts candidates and waits for human confirm / reject."),
        ("Grounded Ask AI (RAG)", "Retrieves the top 6 patient-scoped passages and answers with citations; flags missing evidence, keeps correction notes and never diagnoses."),
        ("Multilingual consultation & Memory Mode", "Dual consent, 13 languages, live transcript, translation with uncertain romanised input flagged; plain summary in the patient's language + English enters memory only after confirmation."),
        ("Consent, sharing, family & caregivers", "The patient grants per person, per topic, optional records and expiry; links can expire or be revoked; family and caregiver portals show only the shared slice."),
        ("Emergency access & exports", "QR / code + PIN break-glass, signed-in professionals, identity-only lookup and a printable card; JSON, CSV, FHIR R4-style and PDF exports plus a logged deletion request."),
    ]
    for i, (title, body) in enumerate(modules):
        col, row = i % 2, i // 2
        x = 0.55 + col * 6.20
        y = 1.55 + row * 1.28
        card(s, x, y, 6.03, 1.16, "", fill=SOFT_LAV, line="E6E1F7", radius=0.09)
        rect(s, x, y + 0.18, 0.06, 0.8, TEAL_BRIGHT if i % 2 == 0 else PURPLE)
        textbox(s, x + 0.18, y + 0.1, 5.7, 0.26, title, size=12.0, bold=True, color=DEEP)
        textbox(s, x + 0.18, y + 0.38, 5.7, 0.72, body, size=9.8, color=BODY, line_spacing=0.97)
    footer(s, idx, total)


def slide_roles(prs, idx, total):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    header(s, "PROPOSED SYSTEM — SIX ROLES, ONE ACCESS MODEL", "Role-based access control + patient consent + audit are enforced in the backend on every request.")
    rows = [
        ["Role", "Demo login", "What this role can see and do"],
        ["Patient", "patient@lifekey.demo", "Own records, Smart Scan, Ask AI, consultations, consents, emergency QR / PIN, exports"],
        ["Doctor", "doctor@lifekey.demo", "Only patients with active consent; history, brief, notes, prescriptions, Quick Share"],
        ["Family member", "family@lifekey.demo", "Linked patients only; consented slice (demo: timeline, medications, appointments, allergies)"],
        ["Caregiver", "caregiver@lifekey.demo", "Linked patients only; consented slice (demo: medications and appointments)"],
        ["Emergency professional", "emergency@lifekey.demo", "15-minute restricted emergency profile after a reasoned, audited request"],
        ["Administrator", "admin@lifekey.demo", "Users, verification, system health and security events; no automatic medical access"],
    ]
    add_table(s, 0.55, 1.55, [1.85, 2.4, 7.98], rows, row_h=0.56, header_h=0.4, font_size=10.4, header_size=10.6)
    calls = [
        ("Try the demo:", " password LifekeyDemo123! for all six accounts · emergency demo PIN 4826.", SOFT_TEAL, TEAL_BORDER, TEAL),
        ("Gateway rule:", " a signed-in user with the wrong role is sent to their own home — never to someone else's medical data.", SOFT_PURPLE, LAV_BORDER, VIOLET),
    ]
    for i, (lead, rest, bg, bd, accent) in enumerate(calls):
        x = 0.55 + i * 6.20
        card(
            s,
            x,
            5.82,
            6.03,
            0.88,
            [{"runs": [(lead, {"bold": True, "color": accent, "size": 10.6}), (rest, {"color": DEEP, "size": 10.3})]}],
            fill=bg,
            line=bd,
            radius=0.12,
            anchor=MSO_ANCHOR.MIDDLE,
            margins=(0.18, 0.16, 0.05, 0.05),
            line_spacing=1.0,
        )
    footer(s, idx, total)


def slide_ai(prs, idx, total):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    header(s, "AI MODELS & LOCAL ENGINES — USED AS-IS, NOT TRAINED", "Three real pretrained neural networks, one hashing embedder, and deliberate rules — no model training.")
    models = [
        (
            "RapidOCR (ONNX)",
            "PP-OCR family · reads printed text from photos and scanned PDF pages",
            "Detection + recognition models are bundled in the Python package — CPU only, offline after one install. Weaker on messy handwriting, dim photos and some Indic scripts; an optional EasyOCR adapter exists.",
        ),
        (
            "Whisper \u201csmall\u201d via faster-whisper",
            "OpenAI speech model on the CTranslate2 engine · turns recorded or dictated speech into text",
            "Default of tiny / base / small / medium / large-v3 (configurable). About 244M parameters, ~0.5 GB, 8-bit CPU inference. Noisy rooms, overlapping speakers and drug names can reduce accuracy; output is a draft for human correction.",
        ),
        (
            "Meta NLLB-200 distilled 600M",
            "facebook/nllb-200-distilled-600M · PyTorch + Transformers · translation across 200 languages",
            "About 600M parameters, ~2.4 GB weights; loaded in the background at startup and offline after the first download. Romanised Indian-language input is flagged uncertain rather than guessed; a human interpreter remains the safe fallback.",
        ),
    ]
    for i, (title, sub, body) in enumerate(models):
        x = 0.55 + i * 4.13
        card(s, x, 1.55, 3.97, 2.42, "", fill="FFFFFF", line=BORDER, radius=0.07)
        badge(s, x + 0.16, 1.7, 1.55, 0.24, f"NEURAL MODEL {i + 1}", SOFT_PURPLE, color=VIOLET, size=8.2, radius=0.3, line=LAV_BORDER)
        textbox(s, x + 0.16, 2.0, 3.65, 0.28, title, size=12.8, bold=True, color=DEEP)
        textbox(s, x + 0.16, 2.3, 3.65, 0.36, sub, size=9.1, color=VIOLET, line_spacing=0.95)
        textbox(s, x + 0.16, 2.7, 3.65, 1.22, body, size=9.6, color=BODY, line_spacing=0.97, anchor=MSO_ANCHOR.MIDDLE)
    bottom = [
        ("Grounded RAG (default)", "Answer assembled from the top 6 patient-scoped passages with citations; no generative model. Optional OpenAI, Anthropic or local Ollama."),
        ("Embeddings & retrieval", "Each word hashes into one of 256 slots and is normalised, combined with keyword matching — deterministic, instant, never absent. Optional OpenAI embeddings."),
        ("Rules, not AI", "Document classification, fact extraction, integrity checks, plain-language summary templates and browser speech synthesis are explainable code."),
        ("When an engine is missing", "No OCR → image-only files wait for review, no invented text. No speech → typing works. No translation → original text labelled unavailable."),
    ]
    for i, (title, body) in enumerate(bottom):
        col, row = i % 2, i // 2
        x = 0.55 + col * 6.20
        y = 4.12 + row * 1.03
        card(s, x, y, 6.03, 0.94, "", fill=SOFT_LAV, line="E6E1F7", radius=0.1)
        textbox(s, x + 0.16, y + 0.08, 5.7, 0.24, title, size=10.8, bold=True, color=DEEP)
        textbox(s, x + 0.16, y + 0.33, 5.72, 0.58, body, size=9.2, color=BODY, line_spacing=0.95)
    card(
        s,
        0.55,
        6.25,
        CW,
        0.5,
        "LIFEKEY trains and fine-tunes no model · no training dataset · three pretrained neural networks used as-is · the rest is rules and plain code",
        fill=SOFT_PURPLE,
        line=LAV_BORDER,
        radius=0.2,
        size=10.2,
        color=DEEP,
        align=PP_ALIGN.CENTER,
        anchor=MSO_ANCHOR.MIDDLE,
        margins=(0.1, 0.1, 0.02, 0.02),
        line_spacing=1.0,
    )
    footer(s, idx, total)


def slide_emergency(prs, idx, total):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    header(
        s,
        "EMERGENCY ACCESS — SAFE WHEN THE PATIENT CANNOT SPEAK",
        "Three ways in, all time-limited, restricted, audited and revocable by the patient.",
    )
    routes = [
        (
            "ROUTE 1 · NO ACCOUNT",
            "QR / patient code + PIN",
            "Responder enters the QR link or the patient code printed on the card, plus the patient's emergency PIN, name, reason and attestation. The QR or code alone is never enough. Five wrong PINs → 15-minute lockout; every attempt is audited.",
        ),
        (
            "ROUTE 2 · SIGNED-IN PROFESSIONAL",
            "Sign in or \u201cFind the patient\u201d",
            "Emergency, doctor or admin signs in; scans or pastes the QR / patient code, or searches by registered phone (10+ digits), patient code, or full name + date of birth. Search returns identity only and is audited in the patient's history; access still needs a reason. Patient, family and caregiver accounts are refused with no data shown.",
        ),
        (
            "ROUTE 3 · OFFLINE CARD",
            "Printable emergency card",
            "The patient downloads a PDF card from /app/emergency carrying only the minimum-necessary emergency information and the patient code — never the PIN. It works with no app or internet when the QR cannot be scanned.",
        ),
    ]
    for i, (tag, title, body) in enumerate(routes):
        x = 0.55 + i * 4.13
        card(s, x, 1.55, 3.97, 2.42, "", fill="FFFFFF", line=BORDER, radius=0.07)
        badge(s, x + 0.16, 1.7, 1.95, 0.24, tag, SOFT_PURPLE, color=VIOLET, size=8.0, radius=0.3, line=LAV_BORDER)
        textbox(s, x + 0.16, 2.02, 3.65, 0.28, title, size=13.0, bold=True, color=DEEP)
        textbox(s, x + 0.16, 2.36, 3.65, 1.52, body, size=9.5, color=BODY, line_spacing=0.96, anchor=MSO_ANCHOR.MIDDLE)
    guards = [
        ("15-minute sessions", "Restricted emergency profile only; the patient is notified; revocable at any time; access method recorded."),
        ("Every attempt logged", "PIN stored bcrypt-hashed, never echoed or printed; audits cover PIN failures, lockouts, lookups and views."),
        ("When LIFEKEY cannot help", "No QR, card, code, PIN or account → the gate tells the responder to call local emergency services."),
    ]
    for i, (title, body) in enumerate(guards):
        x = 0.55 + i * 4.13
        card(s, x, 4.12, 3.97, 1.28, "", fill=SOFT_LAV, line="E6E1F7", radius=0.09)
        textbox(s, x + 0.16, 4.22, 3.65, 0.24, title, size=10.8, bold=True, color=DEEP)
        textbox(s, x + 0.16, 4.48, 3.65, 0.84, body, size=9.4, color=BODY, line_spacing=0.96, anchor=MSO_ANCHOR.MIDDLE)
    card(s, 0.55, 5.55, CW, 0.95, "", fill=SOFT_AMBER, line=AMBER_BORDER, radius=0.1)
    textbox(s, 0.73, 5.63, 11.8, 0.24, "Demo emergency values (synthetic seed)", size=10.5, bold=True, color=AMBER)
    textbox(
        s,
        0.73,
        5.9,
        11.85,
        0.26,
        "Patient code LK-6C321B9E60 · PIN 4826 · phone +91-9000000000 · DOB 1985-04-12 · gate /emergency · public card /emergency/card",
        size=9.8,
        color=DARK,
    )
    textbox(
        s,
        0.73,
        6.17,
        11.85,
        0.24,
        "QR token (current seed): ZgHJjubJePxM5OnwvXqvDRhGHlr5-BaICJZRWIqB8_U — a fresh seed generates a new token",
        size=9.2,
        color=GREY,
    )
    footer(s, idx, total)


def slide_structure(prs, idx, total):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    header(s, "CODE IMPLEMENTATION — PROJECT STRUCTURE", "A monorepo with a typed Next.js frontend, a FastAPI backend and real local AI adapters.")
    tree = [
        "LIFEKEY/",
        "├─ frontend/       Next.js 14 App Router · React 18 · TS · Tailwind",
        "│  ├─ app/         39 pages: public 9 · patient 19 · doctor 6 · +5",
        "│  ├─ components/  AppShell · RequireAuth · accessible ui.tsx",
        "│  └─ lib/         api.ts (~100 calls) · auth · i18n (8 langs) · a11y",
        "├─ backend/        Python 3.11 · FastAPI · SQLAlchemy 2 · WebSocket",
        "│  └─ app/",
        "│     ├─ api/routers/          21 routers (~149 endpoints incl. WS)",
        "│     ├─ services/             memory · integrity · provenance · emergency",
        "│     ├─ document_processing/  validate → OCR/text → classify → extract",
        "│     ├─ ai/                   grounded RAG · hashing embeddings · providers",
        "│     ├─ speech/               faster-whisper small + NLLB-200 adapters",
        "│     └─ integrations/         ABDM sandbox mock · lab/email import · FHIR",
        "├─ migrations/     8 Alembic revisions (head: emergency_pin)",
        "├─ tests/          101 pytest tests across 15 files",
        "├─ scripts/        start · setup-local-ai · migrate · seed · tests · zip",
        "└─ docker-compose.yml · Dockerfile · docs/ (guide, security, deploy)",
    ]
    card(s, 0.55, 1.55, 7.55, 5.12, "", fill=DEEP, line="312E81", radius=0.05)
    paras = []
    for i, line in enumerate(tree):
        paras.append(
            {
                "runs": line,
                "color": "FDE68A" if i == 0 else "E2E8F0",
                "bold": i == 0,
                "size": 10.7 if i == 0 else 10.2,
                "space_after": 2.0,
                "line_spacing": 1.0,
            }
        )
    textbox(s, 0.73, 1.7, 7.2, 4.85, paras, font=MONO)
    stats = [
        ("21", "API routers (~149 endpoints incl. WS)"),
        ("42", "database tables in 6 families"),
        ("8", "Alembic migrations (head: emergency_pin)"),
        ("39", "pages across 6 role areas"),
        ("101", "backend tests across 15 files"),
        ("8 · 13", "UI languages · backend translation languages"),
    ]
    for i, (num, cap) in enumerate(stats):
        col, row = i % 2, i // 2
        x = 8.3 + col * 2.31
        y = 1.55 + row * 1.21
        card(s, x, y, 2.17, 1.06, "", fill=SOFT_LAV, line="E6E1F7", radius=0.1)
        textbox(s, x + 0.14, y + 0.12, 1.9, 0.38, num, size=20, bold=True, color=PURPLE, line_spacing=0.9)
        textbox(s, x + 0.14, y + 0.54, 1.9, 0.46, cap, size=8.6, color=GREY, line_spacing=0.95)
    card(s, 8.3, 5.22, 4.48, 1.45, "", fill=SOFT_PURPLE, line=LAV_BORDER, radius=0.1)
    textbox(s, 8.46, 5.31, 4.15, 0.24, "Run it", size=10.8, bold=True, color=VIOLET)
    textbox(
        s,
        8.46,
        5.57,
        4.18,
        0.98,
        [
            {"runs": ".\\scripts\\start.ps1 → http://localhost:3000", "size": 9.2, "color": DARK, "space_after": 2},
            {"runs": "API docs: http://localhost:8000/docs", "size": 9.2, "color": DARK, "space_after": 2},
            {"runs": "Live status: GET /api/v1/system/capabilities", "size": 9.2, "color": DARK},
        ],
        line_spacing=0.98,
    )
    footer(s, idx, total)


def slide_backend(prs, idx, total):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    header(s, "CODE IMPLEMENTATION — BACKEND & PIPELINE", "FastAPI routers, domain services and a document pipeline that never invents a medical fact.")
    blocks = [
        (
            "API surface — 21 routers, ~149 endpoints",
            "auth · patients · doctors · family · caregivers · documents · memory · integrity · provenance · timeline · conditions · medications · allergies · labs · consultations · AI · emergency · consents · sharing · notifications · audit / access history · exports · admin · integrations · system capabilities. REST + WebSocket.",
        ),
        (
            "Document pipeline — from photo to verified fact",
            "validate_upload (extension, MIME, 25 MB limit, magic bytes) → pypdf text or pypdfium2 + RapidOCR → rule-based classifier → pattern extractor keeping evidence phrase + page → memory candidates → integrity scan → human confirm / reject / reprocess / delete.",
        ),
        (
            "Domain services — one job each",
            "Memory & knowledge graph · integrity engine + conflict resolution · provenance · consent, sharing links, family & caregiver invitations · emergency PIN, sessions & identity lookup · consultation + Memory Mode · Ask AI / RAG · briefs · completeness · notifications · export · audit · admin CLI · synthetic seed.",
        ),
        (
            "AI module — grounded by default, honest when absent",
            "AI_PROVIDER=local → extractive answer from retrieved passages with citations. Optional OpenAI, Anthropic or Ollama-style endpoint. 256-slot MD5 hashing embeddings. Four capability states: real_local · configured · demo · unavailable. Missing engine → feature says unavailable; nothing is invented.",
        ),
    ]
    for i, (title, body) in enumerate(blocks):
        col, row = i % 2, i // 2
        x = 0.55 + col * 6.20
        y = 1.55 + row * 2.4
        card(s, x, y, 6.03, 2.28, "", fill=SOFT_LAV, line="E6E1F7", radius=0.07)
        rect(s, x, y + 0.17, 0.06, 0.28, TEAL_BRIGHT if i in (0, 2) else PURPLE)
        textbox(s, x + 0.17, y + 0.13, 5.7, 0.28, title, size=12.2, bold=True, color=DEEP)
        textbox(s, x + 0.17, y + 0.47, 5.72, 1.72, body, size=10.3, color=BODY, line_spacing=1.0)
    card(
        s,
        0.55,
        6.35,
        CW,
        0.48,
        "One rule: authorisation runs in backend dependencies before a router body executes — hiding a UI button is never the control.",
        fill=SOFT_PURPLE,
        line=LAV_BORDER,
        radius=0.2,
        size=10.3,
        color=DEEP,
        align=PP_ALIGN.CENTER,
        anchor=MSO_ANCHOR.MIDDLE,
        margins=(0.1, 0.1, 0.02, 0.02),
        line_spacing=1.0,
    )
    footer(s, idx, total)


def slide_frontend(prs, idx, total):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    header(s, "CODE IMPLEMENTATION — FRONTEND & 39 SCREENS", "Role-specific apps built from shared accessible components, in eight interface languages.")
    left = [
        ("lib/api.ts", " single doorway: ~100 typed request functions, one friendly error type, token storage, authenticated file downloads."),
        ("lib/auth.tsx", " login / register / logout / refresh (\u201cwho am I\u201d) and the role → home-page rule."),
        ("RequireAuth", " checks login and role; the wrong role is sent to its own home, never to another patient's data."),
        ("AppShell", " header, role navigation, 8-language switcher, accessibility menu, sign-out; collapses on small screens."),
        ("ui.tsx", " accessible Button, Card, Badge, Field, Spinner, EmptyState, Disclaimer, PageHeader and verification colours."),
        ("lib/i18n.tsx", " English, Telugu, Hindi, Urdu (RTL), Tamil, Kannada, Malayalam, Bengali. lib/a11y.tsx adds larger text, high contrast, reduced motion, read-aloud and plain language."),
    ]
    card(s, 0.55, 1.55, 6.03, 3.95, "", fill=SOFT_LAV, line="E6E1F7", radius=0.07)
    textbox(s, 0.72, 1.67, 5.7, 0.28, "Frontend building blocks (lib/ + components/)", size=12.0, bold=True, color=DEEP)
    paras = []
    for lead, rest in left:
        paras.append(
            {
                "runs": [(lead, {"bold": True, "color": VIOLET}), (rest, {"color": BODY})],
                "size": 9.3,
                "bullet": "•",
                "space_after": 3.2,
                "line_spacing": 0.96,
            }
        )
    textbox(s, 0.72, 2.02, 5.72, 3.4, paras)
    card(s, 6.75, 1.55, 6.03, 3.95, "", fill=SOFT_LAV, line="E6E1F7", radius=0.07)
    textbox(s, 6.92, 1.67, 5.7, 0.28, "Pages by area — 39 screens in total", size=12.0, bold=True, color=DEEP)
    right = [
        ("Public · 9", " landing with disclaimer, login (one-click demo fill), register, forgot / reset password, legal (3), /emergency gate."),
        ("Patient · 19", " dashboard, profile, identity & QR, timeline, memory insights, documents, Smart Scan, Ask AI, consultation, emergency settings, sharing, family, conflicts, completeness, briefs, notifications, audit, export, settings."),
        ("Doctor · 6", " home, consented patients, patient detail, notes, prescriptions, Quick Share."),
        ("Family · 1", " /family — linked patients only, granted slice.  Caregiver · 1 — /caregiver: medicines and appointments."),
        ("Admin · 3", " overview, users & verification, security events."),
    ]
    paras = []
    for lead, rest in right:
        paras.append(
            {
                "runs": [(lead + " —", {"bold": True, "color": VIOLET}), (rest, {"color": BODY})],
                "size": 9.3,
                "bullet": "•",
                "space_after": 3.2,
                "line_spacing": 0.96,
            }
        )
    textbox(s, 6.92, 2.02, 5.72, 3.4, paras)
    card(
        s,
        0.55,
        5.66,
        CW,
        0.92,
        [
            {
                "runs": [
                    ("Checks:  ", {"bold": True, "color": TEAL, "size": 10.5}),
                    (
                        "npx --no-install tsc --noEmit passes · npm run build succeeds · readable upload results, document details and plain-language consultation summaries replace raw JSON; QR image download + copy; friendly integration status.",
                        {"color": DEEP, "size": 10.2},
                    ),
                ]
            }
        ],
        fill=SOFT_TEAL,
        line=TEAL_BORDER,
        radius=0.12,
        anchor=MSO_ANCHOR.MIDDLE,
        margins=(0.2, 0.18, 0.05, 0.05),
        line_spacing=1.0,
    )
    footer(s, idx, total)


def slide_data_security(prs, idx, total):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    header(s, "CODE IMPLEMENTATION — DATA MODEL & SECURITY", "42 normalised tables, 8 migrations and server-side controls with clearly stated gaps.")
    card(s, 0.55, 1.55, 5.85, 4.55, "", fill=SOFT_LAV, line="E6E1F7", radius=0.07)
    textbox(s, 0.72, 1.67, 5.5, 0.28, "42 tables in 6 families · 8 migrations", size=12.0, bold=True, color=DEEP)
    families = [
        ("Accounts & identity · 8", "roles, users, refresh tokens, password resets, patient & doctor profiles, medical identities, QR identities."),
        ("Consent, sharing & relationships · 6", "consents, permissions, sharing links, family, caregiver, emergency access sessions."),
        ("Documents & evidence · 3", "medical documents, extracted facts, provenance."),
        ("Clinical memory · 11", "events, conditions, allergies, medications, prescriptions, lab tests, lab results, episodes, appointments, knowledge-graph edges, locations."),
        ("Consultation & AI · 7", "consultations, transcripts, translations, summaries, AI conversations, AI messages, context briefs."),
        ("Integrity, audit & operations · 7", "conflicts, resolutions, notifications, audit events, integration config, ABDM sandbox consents, care tasks."),
    ]
    paras = []
    for lead, rest in families:
        paras.append(
            {
                "runs": [(lead + " — ", {"bold": True, "color": VIOLET}), (rest, {"color": BODY})],
                "size": 9.7,
                "bullet": "•",
                "space_after": 4.2,
                "line_spacing": 0.97,
            }
        )
    textbox(s, 0.72, 2.02, 5.52, 3.95, paras)
    card(s, 6.6, 1.55, 6.18, 4.55, "", fill="FFFFFF", line=BORDER, radius=0.07)
    rect(s, 6.6, 1.72, 0.06, 0.28, TEAL_BRIGHT)
    textbox(s, 6.77, 1.68, 5.85, 0.28, "Security controls implemented today", size=12.0, bold=True, color=DEEP)
    sec = [
        ("Passwords & PINs", " bcrypt cost 12; emergency PIN bcrypt-hashed and never echoed; reset tokens hashed, single-use and expiring."),
        ("Sessions", " JWT access tokens 12 h (720 min) + rotating refresh tokens 7 days stored as hashes, revoked on logout."),
        ("Authorization", " role + ownership + consent scope, record limits, expiry and revocation re-checked on every request; admin gets no automatic medical access."),
        ("Emergency", " 5 wrong PINs → 15-minute lockout; restricted 15-minute sessions; patient notified; revocable; identity-only lookups audited."),
        ("Uploads & storage", " extension, MIME, size (25 MB) and magic-byte checks; random stored names; originals kept; optional at-rest encryption key."),
        ("Audit & alerts", " append-only audit events, access history, in-app notifications, receipts and rate limits."),
    ]
    paras = []
    for lead, rest in sec:
        paras.append(
            {
                "runs": [(lead + " —", {"bold": True, "color": VIOLET}), (rest, {"color": BODY})],
                "size": 9.9,
                "bullet": "•",
                "space_after": 4.8,
                "line_spacing": 0.97,
            }
        )
    textbox(s, 6.75, 2.04, 5.88, 3.95, paras)
    card(
        s,
        0.55,
        6.22,
        CW,
        0.58,
        [
            {
                "runs": [
                    ("Not yet done (honest):  ", {"bold": True, "color": ROSE, "size": 10.2}),
                    (
                        "MFA · email verification · automated purge of deletion requests (logged only) · at-rest encryption is off in the current dev environment · external security audit.",
                        {"color": DEEP, "size": 9.9},
                    ),
                ]
            }
        ],
        fill=SOFT_ROSE,
        line=ROSE_BORDER,
        radius=0.14,
        anchor=MSO_ANCHOR.MIDDLE,
        margins=(0.2, 0.18, 0.04, 0.04),
        line_spacing=1.0,
    )
    footer(s, idx, total)


def slide_flows(prs, idx, total):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    header(s, "CODE IMPLEMENTATION — HOW A REQUEST FLOWS", "Seven critical paths, reduced to the checks and calls that keep medical facts safe.")
    flows = [
        ("Auth", "bcrypt cost 12 · JWT access 720 min + rotating refresh 7 days · refresh and reset tokens stored as hashes · no hardcoded secrets or keys."),
        ("Access check", "has_patient_access(db, principal, patient_id, scope, resource_id) runs before data is read → 403 if role, ownership or consent fails."),
        ("Smart Scan", "validate_upload → process_document: pypdf text or pypdfium2 + RapidOCR → rule classifier → extractor with evidence phrase + page → human confirm / reject."),
        ("Integrity", "Duplicate, conflicting value, unit mismatch, inconsistent date and contradiction checks → conflict queue; both sources preserved in conflict snapshots."),
        ("Ask AI", "retrieve(patient_id, question, top_k=6) → grounded answer with citations → \u201cnot documented\u201d if evidence is missing → correction note; never a diagnosis."),
        ("Emergency", "verify_pin (bcrypt + 5-attempt lockout) → create 15-minute restricted session → audit + notify patient → the patient can revoke at any moment."),
        ("Consultation", "Dual consent → transcribe (faster-whisper) or type → translate (NLLB-200; romanised input flagged uncertain) → plain summary in patient's language + English → enters memory only after confirmation."),
    ]
    for i, (label, body) in enumerate(flows):
        y = 1.55 + i * 0.75
        card(s, 0.55, y, CW, 0.68, "", fill="F9F8FE", line="E6E1F7", radius=0.12)
        badge(s, 0.68, y + 0.11, 1.5, 0.46, label, "EDE9FE", color=DEEP, size=9.8, radius=0.22, line=LAV_BORDER)
        textbox(s, 2.34, y + 0.05, 10.25, 0.58, body, size=9.6, color=BODY, anchor=MSO_ANCHOR.MIDDLE, line_spacing=0.96)
    footer(s, idx, total)


def slide_demo_data(prs, idx, total):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    header(s, "SYNTHETIC DEMO DATA & ACCOUNTS", "Everything in the demo database is fictional and created by one idempotent seed script.")
    textbox(s, 0.55, 1.55, 6.0, 0.3, "Demo accounts — password LifekeyDemo123!", size=12.2, bold=True, color=VIOLET)
    rows = [
        ["Role", "Email", "Person in the demo"],
        ["Patient", "patient@lifekey.demo", "Ananya Sharma (fictional)"],
        ["Doctor", "doctor@lifekey.demo", "Dr. Rajesh Kumar (verified)"],
        ["Family member", "family@lifekey.demo", "Rohan Sharma (brother)"],
        ["Caregiver", "caregiver@lifekey.demo", "Meera Nair"],
        ["Emergency professional", "emergency@lifekey.demo", "Emergency Responder"],
        ["Administrator", "admin@lifekey.demo", "Demo Administrator"],
    ]
    add_table(
        s,
        0.55,
        1.95,
        [1.55, 2.3, 2.15],
        rows,
        row_h=0.45,
        header_h=0.36,
        font_size=9.2,
        header_size=9.4,
        margins=(0.09, 0.06, 0.02, 0.02),
    )
    card(s, 0.55, 5.42, 6.0, 0.95, "", fill=SOFT_AMBER, line=AMBER_BORDER, radius=0.1)
    textbox(s, 0.72, 5.5, 5.7, 0.24, "Emergency demo values — synthetic seed", size=10.4, bold=True, color=AMBER)
    textbox(
        s,
        0.72,
        5.77,
        5.72,
        0.55,
        "Patient code LK-6C321B9E60 · PIN 4826 · phone +91-9000000000 · DOB 1985-04-12 · gate /emergency · card /emergency/card",
        size=8.9,
        color=DARK,
        line_spacing=0.96,
    )
    card(s, 6.7, 1.55, 6.08, 4.82, "", fill=SOFT_LAV, line="E6E1F7", radius=0.07)
    textbox(s, 6.87, 1.68, 5.75, 0.28, "What the synthetic seed creates", size=12.2, bold=True, color=DEEP)
    items = [
        "One fictional patient: Ananya Sharma, DOB 1985-04-12, blood group O+, phone +91-9000000000, Hyderabad; allergy: penicillin.",
        "Conditions: hypertension (2018) and type-2 diabetes (2020). Medications: metformin 500 mg twice daily and amlodipine 5 mg once daily. 6 timeline events.",
        "Labs: HbA1c 6.2 (2023-06-01) and 5.9 (2024-06-10) — plus a seeded open conflict (5.9 vs 6.1) so the resolution queue can be tried.",
        "Documents: 3 synthetic PDFs generated with reportlab and pushed through the real document / extraction pipeline; original files are kept.",
        "Consents: doctor * (full clinical) · family: timeline, medications, appointments, allergies · caregiver: medications, appointments. 2 locations.",
        "No real patient data; the seed is idempotent; a fresh seed generates a new QR token.",
    ]
    paras = [{"runs": b, "size": 10.0, "color": BODY, "bullet": "•", "space_after": 5.0, "line_spacing": 0.97} for b in items]
    textbox(s, 6.87, 2.04, 5.76, 3.3, paras)
    textbox(
        s,
        6.87,
        5.55,
        5.76,
        0.66,
        [
            {"runs": [("Seed command:  ", {"bold": True, "color": VIOLET}), (".\\scripts\\seed.ps1  or  python -m app.services.seed_cli", {"color": BODY})], "size": 9.4, "space_after": 2},
            {"runs": [("Guide:  ", {"bold": True, "color": VIOLET}), ("docs/LIFEKEY-Project-Guide.pdf — section 7 lists every seeded record.", {"color": BODY})], "size": 9.4},
        ],
        line_spacing=0.98,
    )
    footer(s, idx, total)


def slide_screens(prs, idx, total):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    header(s, "OUTPUT SCREENS — LIVE APP AT localhost:3000", "39 pages across six areas, from the public landing page to role portals and the emergency gate.")
    areas = [
        ("Public · 9 screens", "Landing with honest disclaimer · Login (one-click demo account fill) · Register · Forgot / reset password · Legal, privacy, terms · /emergency public gate (no-account | professional tabs)."),
        ("Patient · 19 screens", "Dashboard · Profile · Identity & QR (PNG download) · Timeline · Memory insights · Documents · Smart Scan · Ask AI · Consultation · Emergency settings · Sharing · Family · Conflicts · Completeness · Briefs · Notifications · Audit · Export & deletion · Settings."),
        ("Doctor · 6 screens", "Home · Patients (active consents only) · Patient detail (allergies, medicines, timeline, documents, brief) · Notes · Prescriptions · Quick Share into the patient's memory."),
        ("Family · 1 screen", "/family — linked patients only, with only the granted slice: timeline, medicines, appointments and allergies."),
        ("Caregiver · 1 screen", "/caregiver — assigned patients only, focused on medicines and appointments."),
        ("Administrator · 3 screens", "Overview (system health, config, integrations) · Users (activate / deactivate, verify pending doctors and professionals) · Security (failed logins, denied emergency access, revocations, deletion requests)."),
    ]
    for i, (title, body) in enumerate(areas):
        col, row = i % 3, i // 3
        x = 0.55 + col * 4.13
        y = 1.55 + row * 2.42
        card(s, x, y, 3.97, 2.3, "", fill=SOFT_LAV, line="E6E1F7", radius=0.07)
        badge(s, x + 0.16, y + 0.14, 1.65, 0.24, title.split(" · ")[0].upper(), SOFT_PURPLE, color=VIOLET, size=8.2, radius=0.3, line=LAV_BORDER)
        textbox(s, x + 0.16, y + 0.44, 3.65, 0.28, title, size=12.6, bold=True, color=DEEP)
        textbox(s, x + 0.16, y + 0.78, 3.65, 1.42, body, size=9.7, color=BODY, line_spacing=0.98)
    footer(s, idx, total)


def slide_walkthrough(prs, idx, total):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    header(s, "OUTPUT SCREENS — DEMO WALKTHROUGH", "Nine steps to see the whole platform working with the built-in synthetic patient.")
    steps = [
        ("Patient sign-in → Identity & QR", "View the QR image, copy the link / patient code and download the QR as PNG."),
        ("Emergency settings", "Set or change the PIN, download the printable card and review active emergency sessions."),
        ("Smart Scan", "Upload a PDF or photo → review extracted facts with their evidence → confirm or reject."),
        ("Timeline & Conflicts", "See provenance-linked events, then resolve the seeded HbA1c conflict (5.9 vs 6.1)."),
        ("Ask AI", "Ask \u201cWhat medications are recorded?\u201d for a grounded answer with citations; ask about something absent to see \u201cnot documented\u201d."),
        ("Consultation", "Choose languages, consent, speak or type; confirm a plain summary in the patient's language plus English."),
        ("Sharing & doctor portal", "Grant or revoke consents; sign in as doctor@lifekey.demo to read the brief, add a note or prescription and use Quick Share."),
        ("Emergency gate", "Try no-account break-glass with LK-6C321B9E60 + PIN 4826, or sign in as emergency@lifekey.demo and use \u201cFind the patient\u201d."),
        ("Audit & export", "Review access history and notifications; export JSON, CSV, FHIR R4-style JSON or PDF."),
    ]
    for i, (title, body) in enumerate(steps):
        col = 0 if i < 5 else 1
        row = i if i < 5 else i - 5
        x = 0.55 + col * 6.20
        y = 1.55 + row * 1.03
        card(s, x, y, 6.03, 0.96, "", fill=SOFT_LAV, line="E6E1F7", radius=0.1)
        badge(s, x + 0.14, y + 0.15, 0.36, 0.36, str(i + 1), PURPLE, size=10.5, radius=0.5)
        textbox(s, x + 0.62, y + 0.08, 5.25, 0.24, title, size=11.2, bold=True, color=DEEP)
        textbox(s, x + 0.62, y + 0.33, 5.28, 0.62, body, size=9.3, color=BODY, line_spacing=0.95)
    card(s, 6.75, 5.75, 6.03, 0.84, "", fill=SOFT_PURPLE, line=LAV_BORDER, radius=0.12)
    textbox(
        s,
        6.92,
        5.84,
        5.7,
        0.68,
        [
            {"runs": [("Tip:  ", {"bold": True, "color": VIOLET}), ("Settings → \u201cWhat actually works here\u201d shows the live capability report for OCR, speech, translation, email and ABDM.", {"color": DEEP})], "size": 9.5},
        ],
        anchor=MSO_ANCHOR.MIDDLE,
        line_spacing=0.98,
    )
    footer(s, idx, total)


def slide_testing(prs, idx, total):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    header(s, "QUALITY & TESTING — 101 BACKEND TESTS PASSING", "Automated checks cover AI, documents, integrity, consent / RBAC, auth, emergency flows and security.")
    textbox(s, 0.55, 1.55, 6.0, 0.3, "Backend — 15 test files, 101 tests", size=12.2, bold=True, color=VIOLET)
    rows = [
        ["Test file", "Tests", "Test file", "Tests"],
        ["ai_rag", "12", "emergency", "7"],
        ["local_engines", "13", "emergency_fallbacks", "5"],
        ["documents", "11", "emergency_pin", "4"],
        ["memory_integrity", "9", "refresh_tokens", "4"],
        ["consent_rbac", "9", "production_registration", "3"],
        ["auth", "9", "summary_plain", "3"],
        ["new_features", "8", "password_reset", "2"],
        ["", "", "security_storage_encryption", "2"],
        ["Total", "101", "15 files", ""],
    ]
    add_table(
        s,
        0.55,
        1.94,
        [2.05, 0.65, 2.55, 0.75],
        rows,
        row_h=0.335,
        header_h=0.36,
        font_size=9.4,
        header_size=9.5,
        first_col_bold=False,
        center_cols=(1, 3),
        total_row=True,
        margins=(0.09, 0.06, 0.01, 0.01),
    )
    card(s, 6.9, 1.55, 5.88, 3.84, "", fill=SOFT_LAV, line="E6E1F7", radius=0.07)
    rect(s, 6.9, 1.72, 0.06, 0.28, TEAL_BRIGHT)
    textbox(s, 7.07, 1.68, 5.55, 0.28, "What else is checked", size=12.2, bold=True, color=DEEP)
    checks = [
        "Frontend: npx --no-install tsc --noEmit passes and npm run build succeeds.",
        "Live browser checks: all six roles, emergency gate routes, QR PNG download, OCR upload, transcription, translation and exports.",
        "Test runner: .\\scripts\\run-tests.ps1 or .venv\\Scripts\\python.exe -m pytest tests -q against an isolated temporary database.",
        "Security coverage: password reset, refresh-token rotation, production registration gates, storage encryption, emergency PIN lockout, break-glass fallbacks and QR regeneration.",
    ]
    paras = [{"runs": b, "size": 10.6, "color": BODY, "bullet": "•", "space_after": 9.0, "line_spacing": 0.97} for b in checks]
    textbox(s, 7.07, 2.05, 5.55, 3.2, paras)
    card(
        s,
        0.55,
        5.58,
        CW,
        0.86,
        [
            {
                "runs": [
                    ("Automated checks:  ", {"bold": True, "color": TEAL, "size": 10.6}),
                    ("101 backend tests passing across 15 files · 0 failed · frontend type-check and production build green.", {"color": DEEP, "size": 10.3}),
                ]
            }
        ],
        fill=SOFT_TEAL,
        line=TEAL_BORDER,
        radius=0.12,
        anchor=MSO_ANCHOR.MIDDLE,
        margins=(0.22, 0.2, 0.05, 0.05),
        line_spacing=1.0,
    )
    footer(s, idx, total)


def slide_limits(prs, idx, total):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    header(s, "HONEST SCOPE, LIMITS & ROADMAP", "What is genuinely real today, what is deliberately mocked, and what production would still need.")
    cols = [
        (
            "REAL TODAY",
            "Real today",
            TEAL,
            SOFT_TEAL,
            TEAL_BORDER,
            [
                "Real local OCR (RapidOCR + pypdfium2), speech (faster-whisper small) and translation (NLLB-200).",
                "Real document pipeline, provenance, integrity queue and conflict resolution.",
                "Real grounded retrieval with citations and \u201cnot documented\u201d answers.",
                "Server-enforced RBAC + consent + audit; PIN lockout and emergency sessions; 101 tests.",
            ],
        ),
        (
            "SYNTHETIC OR MOCKED",
            "Synthetic or mocked",
            AMBER,
            SOFT_AMBER,
            AMBER_BORDER,
            [
                "All records, documents and people are synthetic — no real patient data.",
                "ABDM / ABHA is a clearly labelled sandbox mock (ABDM_PROVIDER=sandbox_mock).",
                "Lab, email-import and portal-file connectors are demo connectors; email delivery defaults to outbox.",
                "Deletion request is recorded and audited — there is no automated purge yet.",
            ],
        ),
        (
            "NOT CLAIMED",
            "Not claimed",
            ROSE,
            SOFT_ROSE,
            ROSE_BORDER,
            [
                "Not a medical device; no clinical validation.",
                "Not HIPAA, GDPR or DPDP certified.",
                "No live ABDM connection; no model training or fine-tuning.",
                "Not a substitute for clinicians or human interpreters; some secondary screens still show raw fields / JSON.",
            ],
        ),
    ]
    for i, (tag, title, accent, bg, bd, bullets) in enumerate(cols):
        x = 0.55 + i * 4.13
        card(s, x, 1.55, 3.97, 3.55, "", fill=bg, line=bd, radius=0.07)
        badge(s, x + 0.16, 1.7, 1.75, 0.24, tag, accent, size=8.0, radius=0.3)
        textbox(s, x + 0.16, 2.02, 3.65, 0.28, title, size=13.2, bold=True, color=DEEP)
        paras = [{"runs": b, "size": 10.2, "color": BODY, "bullet": "•", "bullet_color": accent, "space_after": 6.0, "line_spacing": 0.97} for b in bullets]
        textbox(s, x + 0.16, 2.38, 3.66, 2.6, paras)
    card(s, 0.55, 5.28, CW, 1.42, "", fill="FFFFFF", line=BORDER, radius=0.07)
    rect(s, 0.55, 5.45, 0.06, 0.28, VIOLET)
    textbox(s, 0.72, 5.4, 11.8, 0.28, "Before real patients — production checklist", size=11.8, bold=True, color=DEEP)
    textbox(
        s,
        0.72,
        5.74,
        11.85,
        0.9,
        "PostgreSQL + backups / DR • HTTPS/TLS + secret manager • restricted registration + admin verification + MFA / email verification • at-rest encryption enabled + automated deletion purge • SMTP, monitoring, incident response • DPIA + legal review + clinical safety review + external security audit • real ABDM registration, callbacks, consent artefacts and FHIR encryption.",
        size=9.9,
        color=BODY,
        line_spacing=0.98,
    )
    footer(s, idx, total)


def slide_references(prs, idx, total):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    header(s, "REFERENCES", "Libraries, models, standards and project documents behind LIFEKEY.")
    left = [
        ("FastAPI", " — fastapi.tiangolo.com"),
        ("SQLAlchemy 2 · Alembic", " — sqlalchemy.org · alembic.sqlalchemy.org"),
        ("Next.js 14 · React 18 · TypeScript · Tailwind CSS", " — nextjs.org · react.dev · typescriptlang.org · tailwindcss.com"),
        ("PostgreSQL · SQLite", " — postgresql.org · sqlite.org"),
        ("RapidOCR (PP-OCR family, ONNX)", " — github.com/RapidAI/RapidOCR"),
        ("pypdf · pypdfium2", " — PDF text extraction and page rendering"),
        ("HL7 FHIR R4", " — hl7.org/fhir/R4"),
        ("OWASP Top 10 / ASVS (reference practice)", " — owasp.org"),
    ]
    right = [
        ("OpenAI Whisper (Radford et al., 2022)", " — arxiv.org/abs/2212.04356"),
        ("faster-whisper on CTranslate2", " — github.com/SYSTRAN/faster-whisper"),
        ("Meta NLLB-200 (Team et al., 2022)", " — arxiv.org/abs/2207.04672"),
        ("facebook/nllb-200-distilled-600M", " — huggingface.co/facebook/nllb-200-distilled-600M"),
        ("Ayushman Bharat Digital Mission", " — abdm.gov.in"),
        ("Digital Personal Data Protection Act, 2023", " — meity.gov.in"),
        ("LIFEKEY repository", " — github.com/Mehaboobsania/LifeKey"),
        ("LIFEKEY plain-language guide (37 pages)", " — docs/LIFEKEY-Project-Guide.pdf"),
    ]
    for i, (title, refs) in enumerate((("Libraries & standards", left), ("Models, policy & project", right))):
        x = 0.55 + i * 6.20
        card(s, x, 1.55, 6.03, 4.75, "", fill=SOFT_LAV, line="E6E1F7", radius=0.07)
        rect(s, x, 1.72, 0.06, 0.28, TEAL_BRIGHT if i == 0 else PURPLE)
        textbox(s, x + 0.18, 1.68, 5.6, 0.28, title, size=12.4, bold=True, color=DEEP)
        paras = []
        for lead, rest in refs:
            paras.append(
                {
                    "runs": [(lead, {"bold": True, "color": DEEP}), (rest, {"color": GREY})],
                    "size": 10.8,
                    "bullet": "•",
                    "space_after": 13.0,
                    "line_spacing": 0.98,
                }
            )
        textbox(s, x + 0.18, 2.1, 5.68, 4.1, paras)
    footer(s, idx, total)


def slide_thanks(prs, idx, total):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    header(s, "THANK YOU — LET'S RUN IT", "Everything in this deck is in the repository and runs locally on synthetic data.")
    card(s, 0.55, 1.55, 6.25, 2.8, "", fill=DEEP, line="312E81", radius=0.07)
    code = [
        "cd LIFEKEY",
        "",
        ".\\scripts\\start.ps1           # set up & launch the app",
        ".\\scripts\\setup-local-ai.ps1  # optional local AI engines",
        ".\\scripts\\run-tests.ps1       # 101 backend tests",
        "",
        "http://localhost:3000          # web app",
        "http://localhost:8000/docs     # API reference",
    ]
    paras = [{"runs": line, "color": "E2E8F0", "size": 10.0, "space_after": 2.5, "line_spacing": 1.0} for line in code]
    textbox(s, 0.75, 1.65, 5.9, 2.6, paras, font=MONO, anchor=MSO_ANCHOR.MIDDLE)
    card(s, 7.0, 1.55, 5.78, 2.8, "", fill=SOFT_LAV, line="E6E1F7", radius=0.07)
    rect(s, 7.0, 1.72, 0.06, 0.28, TEAL_BRIGHT)
    textbox(s, 7.17, 1.68, 5.45, 0.28, "Try these first", size=12.4, bold=True, color=DEEP)
    tips = [
        "Sign in as patient@lifekey.demo / LifekeyDemo123!",
        "Open Identity & QR, Emergency, Smart Scan, Ask AI and Consultation.",
        "Open /emergency and try patient code LK-6C321B9E60 + PIN 4826.",
        "Sign in as emergency@lifekey.demo and use \u201cFind the patient\u201d.",
        "Check Settings → \u201cWhat actually works here\u201d (or GET /api/v1/system/capabilities).",
    ]
    paras = [{"runs": b, "size": 10.0, "color": BODY, "bullet": "•", "space_after": 5.0, "line_spacing": 0.98} for b in tips]
    textbox(s, 7.17, 2.06, 5.45, 2.18, paras, anchor=MSO_ANCHOR.MIDDLE)
    textbox(s, 0.55, 4.8, CW, 0.62, "THANK YOU — QUESTIONS & LIVE DEMO", size=25, bold=True, color=PURPLE, align=PP_ALIGN.CENTER)
    textbox(
        s,
        0.55,
        5.53,
        CW,
        0.32,
        "Repository: github.com/Mehaboobsania/LifeKey  ·  37-page plain-language guide: docs/LIFEKEY-Project-Guide.pdf",
        size=10.6,
        color=GREY,
        align=PP_ALIGN.CENTER,
    )
    card(
        s,
        0.55,
        6.42,
        CW,
        0.46,
        "Synthetic demo data only · Not medical advice · Not a certified medical device · Release 1297b5a · December 2026",
        fill=SOFT_PURPLE,
        line=LAV_BORDER,
        radius=0.22,
        size=9.6,
        color=VIOLET,
        align=PP_ALIGN.CENTER,
        anchor=MSO_ANCHOR.MIDDLE,
        margins=(0.1, 0.1, 0.02, 0.02),
        line_spacing=1.0,
    )
    footer(s, idx, total)


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------
def build(out: Path) -> Path:
    prs = Presentation()
    prs.slide_width = Inches(W)
    prs.slide_height = Inches(H)

    slide_cover(prs)
    total = 25
    slide_contents(prs, 2, total)
    slide_abstract(prs, 3, total)
    slide_keywords(prs, 4, total)
    slide_intro(prs, 5, total)
    slide_existing(prs, 6, total)
    slide_limitations(prs, 7, total)
    slide_comparison(prs, 8, total)
    slide_architecture(prs, 9, total)
    slide_modules(prs, 10, total)
    slide_roles(prs, 11, total)
    slide_ai(prs, 12, total)
    slide_emergency(prs, 13, total)
    slide_structure(prs, 14, total)
    slide_backend(prs, 15, total)
    slide_frontend(prs, 16, total)
    slide_data_security(prs, 17, total)
    slide_flows(prs, 18, total)
    slide_demo_data(prs, 19, total)
    slide_screens(prs, 20, total)
    slide_walkthrough(prs, 21, total)
    slide_testing(prs, 22, total)
    slide_limits(prs, 23, total)
    slide_references(prs, 24, total)
    slide_thanks(prs, 25, total)

    cp = prs.core_properties
    cp.title = "LIFEKEY — AI-Powered Lifelong Medical Memory & Multilingual Consultation Platform"
    cp.subject = "Major Project Code Implementation Seminar"
    cp.author = "LIFEKEY project"
    cp.keywords = "LIFEKEY, medical memory, FastAPI, Next.js, RapidOCR, Whisper, NLLB-200, RAG, emergency access"
    cp.comments = "Synthetic demo data only. Not medical advice. Not a certified medical device."

    out.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(out))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    args = ap.parse_args()
    out = Path(args.out).resolve()
    build(out)
    from pptx import Presentation as P

    n = len(P(str(out)).slides)
    print(f"Wrote {out} ({out.stat().st_size:,} bytes, {n} slides)")


if __name__ == "__main__":
    main()
