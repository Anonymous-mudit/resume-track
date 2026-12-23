"""Industry-standard, ATS-friendly resume templates and PDF extraction cleaner.

Templates modeled after widely used public resume layouts:
- classic_serif   : Classic Academic / Jake's Resume (LaTeX serif, right-aligned dates, 3-col skills)
- harvard_ats     : Harvard OCS Classic (clean centered serif, maximum ATS compatibility)
- modern_slate    : Modern Tech Sans (clean left-aligned navy/slate executive typography)
- minimal_compact : Compact One-Page Developer (tighter margins for single-page density)
"""

import re
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

TEMPLATES = {
    "classic_serif": {
        "name": "Classic LaTeX (Jake's Resume)",
        "source": "Based on Jake's Resume / classic academic LaTeX",
        "desc": "Centered serif name, bold rules, right-aligned dates, italic subtitles, 3-column skills grid.",
        "accent": "#111111",
    },
    "harvard_ats": {
        "name": "Harvard OCS Classic",
        "source": "Based on Harvard Career Services template",
        "desc": "Clean centered serif layout with generous whitespace and strict ATS parser readability.",
        "accent": "#1e293b",
    },
    "modern_slate": {
        "name": "Modern Tech Sans",
        "source": "Clean modern software engineering layout",
        "desc": "Left-aligned Obsidian Navy header, Slate Sapphire section rules, crisp Helvetica typography.",
        "accent": "#1f3a5f",
    },
    "minimal_compact": {
        "name": "Compact One-Page",
        "source": "Compact developer one-page layout",
        "desc": "Tighter margins and balanced spacing designed to fit rich projects on one crisp page.",
        "accent": "#0f172a",
    },
}

KNOWN_HEADINGS = {
    "PROFILE SUMMARY", "SUMMARY", "PROFESSIONAL SUMMARY", "CAREER SUMMARY", "OBJECTIVE",
    "EDUCATION", "ACADEMIC BACKGROUND", "SKILLS", "TECHNICAL SKILLS", "SOFT SKILLS",
    "CORE COMPETENCIES", "PROJECTS", "ACADEMIC PROJECTS", "PERSONAL PROJECTS", "KEY PROJECTS",
    "EXPERIENCE", "WORK EXPERIENCE", "INTERNSHIPS", "INTERNSHIP", "CERTIFICATIONS",
    "CERTIFICATION", "CERTIFICATES", "ACHIEVEMENTS", "AWARDS", "HONORS", "HONORS & AWARDS",
    "PUBLICATIONS", "EXTRACURRICULAR", "EXTRACURRICULAR ACTIVITIES", "LEADERSHIP",
    "LANGUAGES", "INTERESTS", "HOBBIES", "REFERENCES", "VOLUNTEER EXPERIENCE",
}

DATE_RE = re.compile(
    r"^(?:(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?\s+)?\d{4}"
    r"(?:\s*[–\-—to]+\s*(?:Present|Current|(?:(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?\s+)?\d{4}))?$",
    re.I,
)

ACCENT_FIXES = [
    ("caf´e", "café"), ("Caf´e", "Café"), ("r´esum´e", "résumé"),
    ("´e", "é"), ("´a", "á"), ("´i", "í"), ("´o", "ó"), ("´u", "ú"),
    ("–", "–"), ("—", "—"),
]


def _clean_glyphs(line):
    """Strip broken FontAwesome/LaTeX icon glyphs produced by PDF text extractors."""
    for bad, good in ACCENT_FIXES:
        line = line.replace(bad, good)
    # Remove control characters and private-use area icons
    line = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\ue000-\uf8ff]", "", line)
    # Remove LaTeX FontAwesome artifact symbols before phone / email / links
    line = re.sub(r"^[Ó°‡•·▪■□◆◇►▸\s]*", "", line) if not line.lstrip().startswith(("•", "-", "–", "*")) else line
    line = re.sub(r"^[Ó°‡]+\s*", "", line)
    # Remove single-letter icon artifact before email addresses (e.g. "R name@gmail.com")
    line = re.sub(r"^[A-Z]\s+(?=[\w.+-]+@[\w.-]+\.\w+)", "", line)
    # Remove single-letter icon artifact before phone numbers
    line = re.sub(r"^[^\d+]{1,2}\s+(?=\+?\d[\d\s\-()]{7,})", "", line)
    # Remove external-link glyph artifact like "Project Name W | Python, SQL"
    line = re.sub(r"\s+[W§¶†‡¤°]\s*\|", " |", line)
    # Clean trailing lone hyphen artifacts like "Pursuing -"
    line = re.sub(r"\s+-\s*$", "", line)
    # Normalize multiple spaces
    line = re.sub(r"\s{2,}", " ", line).strip()
    return line


def _is_heading(line):
    norm = re.sub(r"[:\s]+$", "", line.strip()).upper()
    return norm in KNOWN_HEADINGS


def _is_contact_item(line):
    low = line.lower().strip()
    if "@" in line and "." in line and len(line) < 90:
        return True
    if re.fullmatch(r"\+?\d[\d\s\-()]{7,18}", line.strip()):
        return True
    if low in ("linkedin", "github", "portfolio", "website", "gitlab", "leetcode"):
        return True
    if low.startswith(("http://", "https://", "www.", "linkedin.com", "github.com")):
        return True
    return False


def _is_bullet(line):
    return bool(re.match(r"^[•·▪◦●\-*]\s+", line.strip()))


def _strip_bullet(line):
    return re.sub(r"^[•·▪◦●\-*]\s+", "", line.strip())


def extract_clean_resume(raw_text, pdf_bytes=None):
    """Turn raw PyMuPDF text into a clean, structured draft identical in content to the uploaded PDF."""
    if not raw_text or not raw_text.strip():
        return ""

    raw_lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
    cleaned = []
    for ln in raw_lines:
        is_b = _is_bullet(ln)
        c = _clean_glyphs(_strip_bullet(ln) if is_b else ln)
        if not c:
            continue
        cleaned.append(("- " + c) if is_b else c)

    if not cleaned:
        return raw_text.strip()

    out = []
    idx = 0
    # 1. Header block (Name + optional location + contact row before first heading)
    first_heading = next((i for i, l in enumerate(cleaned) if _is_heading(l.lstrip("- "))), len(cleaned))
    if first_heading > 0:
        name = cleaned[0].lstrip("- ")
        out.append(f"# {name}")
        location_parts = []
        contact_parts = []
        for ln in cleaned[1:first_heading]:
            val = ln.lstrip("- ")
            if _is_contact_item(val):
                contact_parts.append(val)
            else:
                location_parts.append(val)
        if location_parts:
            out.append(" | ".join(location_parts))
        if contact_parts:
            out.append("contact: " + " | ".join(contact_parts))
        idx = first_heading

    # 2. Body sections — preserve exact text, pairing titles+dates and joining wrapped lines
    current_section = ""
    while idx < len(cleaned):
        ln = cleaned[idx]
        plain = ln.lstrip("- ").strip()

        if _is_heading(plain):
            current_section = re.sub(r"[:\s]+$", "", plain).upper()
            out.append("")
            out.append(f"# {current_section}")
            idx += 1
            continue

        # Handle bullets (join wrapped continuation lines cleanly)
        if ln.startswith("- "):
            bullet = plain
            while idx + 1 < len(cleaned):
                nxt = cleaned[idx + 1]
                nxt_plain = nxt.lstrip("- ").strip()
                if nxt.startswith("- ") or _is_heading(nxt_plain) or DATE_RE.match(nxt_plain):
                    break
                if ":" in nxt_plain and current_section in ("TECHNICAL SKILLS", "SKILLS"):
                    break
                # Stop joining if next line looks like a brand new project/school entry followed by a date
                if idx + 2 < len(cleaned) and DATE_RE.match(cleaned[idx + 2].lstrip("- ").strip()):
                    break
                bullet += " " + nxt_plain
                idx += 1
            out.append(f"- {bullet}")
            idx += 1
            continue

        # Pair "Title" + next line "2024 – 2027" => "Title || 2024 – 2027"
        if idx + 1 < len(cleaned) and DATE_RE.match(cleaned[idx + 1].strip()):
            date_str = cleaned[idx + 1].strip()
            out.append(f"{plain} || {date_str}")
            idx += 2
            # Also pair italic subtitle + location in Education section
            if current_section == "EDUCATION" and idx + 1 < len(cleaned):
                sub = cleaned[idx]
                loc = cleaned[idx + 1]
                if (
                    not sub.startswith("- ")
                    and not loc.startswith("- ")
                    and not _is_heading(sub)
                    and not _is_heading(loc)
                    and len(loc) <= 40
                    and (idx + 2 >= len(cleaned) or not DATE_RE.match(cleaned[idx + 2].strip()))
                ):
                    out.append(f"_{sub}_ || _{loc}_")
                    idx += 2
            continue

        # Handle key: value lines (TECHNICAL SKILLS)
        if re.match(r"^[A-Za-z][A-Za-z &/]{1,28}:\s+.+", plain):
            out.append(plain)
            idx += 1
            continue

        # Regular paragraph line (join wrapped lines in summary)
        if current_section in ("PROFILE SUMMARY", "SUMMARY", "PROFESSIONAL SUMMARY", "CAREER SUMMARY", "OBJECTIVE"):
            para = plain
            while idx + 1 < len(cleaned):
                nxt = cleaned[idx + 1]
                if nxt.startswith("- ") or _is_heading(nxt):
                    break
                para += " " + nxt
                idx += 1
            out.append(para)
            idx += 1
            continue

        out.append(plain)
        idx += 1

    return "\n".join(out).strip()


def _inline_markup(text):
    """Safely escape text for ReportLab and apply light _italic_ or **bold** markers."""
    s = escape(text)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"(?<!\w)_(.+?)_(?!\w)", r"<i>\1</i>", s)
    return s


def _split_pair(line):
    """Split 'Left || Right' into (left, right) for aligned entry headers."""
    if "||" in line:
        left, right = line.split("||", 1)
        return left.strip(), right.strip()
    return line.strip(), None


def _build_entry_table(left_html, right_html, left_style, right_style, avail_w):
    t = Table(
        [[Paragraph(left_html, left_style), Paragraph(right_html, right_style)]],
        colWidths=[avail_w * 0.78, avail_w * 0.22],
    )
    t.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 1.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0.5),
    ]))
    return t


def _build_skills_grid(items, bullet_style, avail_w, cols=3):
    rows = []
    chunk = []
    for item in items:
        chunk.append(Paragraph("&bull;&nbsp;&nbsp;" + _inline_markup(item), bullet_style))
        if len(chunk) == cols:
            rows.append(chunk)
            chunk = []
    if chunk:
        while len(chunk) < cols:
            chunk.append(Paragraph("", bullet_style))
        rows.append(chunk)
    t = Table(rows, colWidths=[avail_w / cols] * cols)
    t.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 1),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
    ]))
    return t


def render_resume_pdf(content, path, template="classic_serif"):
    """Generate a publication-grade ATS PDF from structured resume text using the chosen template."""
    if template not in TEMPLATES:
        template = "classic_serif"

    if template == "modern_slate":
        font_r, font_b, font_i = "Helvetica", "Helvetica-Bold", "Helvetica-Oblique"
        name_color = colors.HexColor("#111622")
        accent = colors.HexColor("#1f3a5f")
        ink = colors.HexColor("#1f2937")
        muted = colors.HexColor("#4b5563")
        name_align = TA_LEFT
        name_size = 20
        body_size = 9.0
        leading = 12.6
        margin_x, margin_y = 0.55 * inch, 0.48 * inch
        rule_thick = 1.0
        section_space = 9
    elif template == "harvard_ats":
        font_r, font_b, font_i = "Times-Roman", "Times-Bold", "Times-Italic"
        name_color = colors.HexColor("#000000")
        accent = colors.HexColor("#000000")
        ink = colors.HexColor("#111111")
        muted = colors.HexColor("#333333")
        name_align = TA_CENTER
        name_size = 19
        body_size = 9.6
        leading = 13.0
        margin_x, margin_y = 0.65 * inch, 0.55 * inch
        rule_thick = 0.7
        section_space = 10
    elif template == "minimal_compact":
        font_r, font_b, font_i = "Helvetica", "Helvetica-Bold", "Helvetica-Oblique"
        name_color = colors.HexColor("#0f172a")
        accent = colors.HexColor("#0f172a")
        ink = colors.HexColor("#1e293b")
        muted = colors.HexColor("#475569")
        name_align = TA_LEFT
        name_size = 17
        body_size = 8.4
        leading = 11.4
        margin_x, margin_y = 0.45 * inch, 0.38 * inch
        rule_thick = 0.75
        section_space = 6
    else:  # classic_serif — Jake's Resume / LaTeX style (matches Mudit's PDF)
        font_r, font_b, font_i = "Times-Roman", "Times-Bold", "Times-Italic"
        name_color = colors.HexColor("#000000")
        accent = colors.HexColor("#000000")
        ink = colors.HexColor("#111111")
        muted = colors.HexColor("#222222")
        name_align = TA_CENTER
        name_size = 21
        body_size = 9.2
        leading = 12.2
        margin_x, margin_y = 0.52 * inch, 0.42 * inch
        rule_thick = 0.65
        section_space = 8

    page_w, _ = letter
    avail_w = page_w - 2 * margin_x

    st_name = ParagraphStyle("Name", fontName=font_b, fontSize=name_size, leading=name_size + 3, alignment=name_align, textColor=name_color, spaceAfter=1.5)
    st_sub = ParagraphStyle("Sub", fontName=font_r, fontSize=body_size, leading=leading, alignment=name_align, textColor=muted, spaceAfter=1.5)
    st_sec = ParagraphStyle("Sec", fontName=font_b, fontSize=body_size + 0.8, leading=leading + 1, alignment=TA_LEFT, textColor=accent, spaceBefore=section_space, spaceAfter=1.5)
    st_body = ParagraphStyle("Body", fontName=font_r, fontSize=body_size, leading=leading, alignment=TA_LEFT, textColor=ink, spaceAfter=2)
    st_para = ParagraphStyle("Para", fontName=font_r, fontSize=body_size, leading=leading, alignment=TA_JUSTIFY, textColor=ink, spaceAfter=2.5)
    st_entry = ParagraphStyle("Entry", fontName=font_b, fontSize=body_size + 0.2, leading=leading, alignment=TA_LEFT, textColor=ink)
    st_entry_r = ParagraphStyle("EntryR", fontName=font_b, fontSize=body_size, leading=leading, alignment=TA_RIGHT, textColor=ink)
    st_italic = ParagraphStyle("Ital", fontName=font_i, fontSize=body_size, leading=leading - 0.5, alignment=TA_LEFT, textColor=muted)
    st_italic_r = ParagraphStyle("ItalR", fontName=font_i, fontSize=body_size, leading=leading - 0.5, alignment=TA_RIGHT, textColor=muted)
    st_bullet = ParagraphStyle("Bullet", fontName=font_r, fontSize=body_size, leading=leading - 0.2, leftIndent=14, firstLineIndent=-8, spaceAfter=1.2, textColor=ink)
    st_grid = ParagraphStyle("Grid", fontName=font_r, fontSize=body_size, leading=leading - 0.3, textColor=ink)

    lines = [ln.rstrip() for ln in (content or "").splitlines()]
    flow = []
    header_done = False
    current_section = ""
    i = 0

    while i < len(lines):
        raw = lines[i].strip()
        if not raw:
            i += 1
            continue

        # Top name heading
        if raw.startswith("# ") and not header_done:
            title_text = raw[2:].strip()
            flow.append(Paragraph(escape(title_text), st_name))
            header_done = True
            # Consume location & contact lines immediately below the name
            i += 1
            while i < len(lines):
                nxt = lines[i].strip()
                if not nxt:
                    i += 1
                    continue
                if nxt.startswith("# "):
                    break
                if nxt.lower().startswith("contact:"):
                    contact_str = nxt.split(":", 1)[1].strip()
                    flow.append(Paragraph(escape(contact_str), st_sub))
                    i += 1
                elif not _is_heading(nxt) and len(nxt) < 100 and not nxt.startswith("- "):
                    flow.append(Paragraph(escape(nxt), st_sub))
                    i += 1
                else:
                    break
            flow.append(Spacer(1, 3))
            continue

        # Section heading
        if raw.startswith("# "):
            sec_title = raw[2:].strip()
            current_section = sec_title.upper()
            flow.append(Paragraph(escape(current_section), st_sec))
            flow.append(HRFlowable(width="100%", thickness=rule_thick, color=accent, spaceBefore=0, spaceAfter=3.5))
            i += 1
            continue

        # Multi-column SKILLS grid when 4+ short bullets appear inside # SKILLS
        if raw.startswith("- ") and current_section == "SKILLS":
            skill_items = []
            j = i
            while j < len(lines) and lines[j].strip().startswith("- "):
                item = lines[j].strip()[2:].strip()
                skill_items.append(item)
                j += 1
            if len(skill_items) >= 4 and all(len(x) <= 28 for x in skill_items):
                cols = 3 if len(skill_items) >= 6 else 2
                flow.append(_build_skills_grid(skill_items, st_grid, avail_w, cols=cols))
                i = j
                continue

        # Bullet item
        if raw.startswith(("- ", "• ", "* ")):
            item = raw[2:].strip()
            flow.append(Paragraph("&bull;&nbsp;&nbsp;" + _inline_markup(item), st_bullet))
            i += 1
            continue

        # Paired entry line: "Title || Date" or "_Subtitle_ || _Location_"
        if "||" in raw:
            left, right = _split_pair(raw)
            is_italic_pair = left.startswith("_") and left.endswith("_")
            if is_italic_pair:
                l_html = _inline_markup(left)
                r_html = _inline_markup(right or "")
                flow.append(_build_entry_table(l_html, r_html, st_italic, st_italic_r, avail_w))
                if current_section == "EDUCATION":
                    flow.append(Spacer(1, 4))
            elif "|" in left and current_section in ("PROJECTS", "ACADEMIC PROJECTS", "PERSONAL PROJECTS", "KEY PROJECTS"):
                if flow and isinstance(flow[-1], Paragraph) and flow[-1].style == st_bullet:
                    flow.append(Spacer(1, 5))
                proj_title, stack = left.split("|", 1)
                l_html = f"<b><u>{escape(proj_title.strip())}</u></b> &nbsp;|&nbsp; {escape(stack.strip())}"
                r_html = f"<b>{escape(right or '')}</b>"
                flow.append(_build_entry_table(l_html, r_html, st_body, st_entry_r, avail_w))
            else:
                if flow and isinstance(flow[-1], Paragraph) and flow[-1].style == st_bullet:
                    flow.append(Spacer(1, 4))
                flow.append(_build_entry_table(_inline_markup(left), _inline_markup(right or ""), st_entry, st_entry_r, avail_w))
            i += 1
            continue

        # Key: Value line (TECHNICAL SKILLS)
        kv = re.match(r"^([A-Za-z][A-Za-z &/]{1,28}):\s+(.+)$", raw)
        if kv and current_section in ("TECHNICAL SKILLS", "SKILLS", "LANGUAGES"):
            flow.append(Paragraph(f"<b>{escape(kv.group(1))}:</b> {escape(kv.group(2))}", st_body))
            i += 1
            continue

        # Profile summary justified paragraph
        if current_section in ("PROFILE SUMMARY", "SUMMARY", "PROFESSIONAL SUMMARY", "CAREER SUMMARY", "OBJECTIVE"):
            flow.append(Paragraph(_inline_markup(raw), st_para))
            i += 1
            continue

        # Default body line
        flow.append(Paragraph(_inline_markup(raw), st_body))
        i += 1

    if not flow:
        flow.append(Paragraph("Resume", st_body))

    doc = SimpleDocTemplate(
        str(path), pagesize=letter,
        leftMargin=margin_x, rightMargin=margin_x,
        topMargin=margin_y, bottomMargin=margin_y,
        title="Resume",
    )
    doc.build(flow)
