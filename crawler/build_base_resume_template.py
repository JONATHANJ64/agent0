from pathlib import Path
import re
from pypdf import PdfReader
from docx import Document
from docx.shared import Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH

SRC = Path.home() / "application-automation" / "evidence" / "raw" / "Jonathan Johnson Resume BASE-1.pdf"
OUT = Path.home() / "application-automation" / "evidence" / "raw" / "base_resume.docx"

SECTION_ORDER = [
  "PROFESSIONAL SUMMARY",
  "WORK EXPERIENCE",
  "PROJECT EXPERIENCE",
  "EDUCATION",
  "TECHNICAL SKILLS",
  "CERTIFICATIONS"
]

def pdf_text(path: Path) -> str:
    r = PdfReader(str(path))
    return "\n".join([(p.extract_text() or "") for p in r.pages])

def clean_lines(text: str):
    lines = []
    for l in text.splitlines():
        l = re.sub(r"\s+", " ", l).strip()
        if l:
            lines.append(l)
    return lines

def is_section(line: str) -> bool:
    return line.strip().upper() in SECTION_ORDER

def main():
    if not SRC.exists():
        raise SystemExit(f"Missing source PDF: {SRC}")

    lines = clean_lines(pdf_text(SRC))

    # split into sections by exact uppercase headers
    sections = {}
    current = "HEADER"
    sections[current] = []
    for l in lines:
        if is_section(l):
            current = l.strip().upper()
            sections.setdefault(current, [])
        else:
            sections.setdefault(current, []).append(l)

    doc = Document()
    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(11)

    # HEADER (match your expected first lines)
    header = sections.get("HEADER", [])
    # First two lines often: name line + contact line(s)
    for i, l in enumerate(header[:3]):
        p = doc.add_paragraph(l)
        if i == 0:
            p.runs[0].bold = True
            p.runs[0].font.size = Pt(14)
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT

    def add_heading(h):
        p = doc.add_paragraph(h)
        run = p.runs[0]
        run.bold = True
        run.font.size = Pt(12)

    def add_bullet(text):
        p = doc.add_paragraph(text, style="List Bullet")
        p.runs[0].font.size = Pt(11)

    def add_plain(text):
        p = doc.add_paragraph(text)
        if p.runs:
            p.runs[0].font.size = Pt(11)

    # PROFESSIONAL SUMMARY: keep heading, replace content with placeholder zone
    add_heading("PROFESSIONAL SUMMARY")
    add_bullet("[[SUMMARY_BULLETS]]")
    doc.add_paragraph("")

    # WORK EXPERIENCE: copy as-is from PDF (locked)
    add_heading("WORK EXPERIENCE")
    for l in sections.get("WORK EXPERIENCE", []):
        if l.startswith(("●","•","-")):
            add_bullet(re.sub(r"^(●|•|-)\s*", "", l).strip())
        else:
            # keep job header lines plain; if it contains dates/location, bold it lightly
            p = doc.add_paragraph(l)
            if p.runs:
                p.runs[0].font.size = Pt(11)
                if "|" in l or " - " in l:
                    p.runs[0].bold = True
    doc.add_paragraph("")

    # PROJECT EXPERIENCE: placeholder zone (editable)
    add_heading("PROJECT EXPERIENCE")
    add_bullet("[[PROJECTS_BULLETS]]")
    doc.add_paragraph("")

    # EDUCATION: copy as-is (locked)
    add_heading("EDUCATION")
    for l in sections.get("EDUCATION", []):
        add_plain(l)
    doc.add_paragraph("")

    # TECHNICAL SKILLS: placeholder block (editable ordering)
    add_heading("TECHNICAL SKILLS")
    add_plain("[[SKILLS_BLOCK]]")
    doc.add_paragraph("")

    # CERTIFICATIONS: copy as-is (locked)
    add_heading("CERTIFICATIONS")
    for l in sections.get("CERTIFICATIONS", []):
        add_plain(l)

    doc.save(str(OUT))
    print(f"[OK] wrote template: {OUT}")

if __name__ == "__main__":
    main()
