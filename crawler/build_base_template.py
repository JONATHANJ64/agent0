from pathlib import Path
import re
from pypdf import PdfReader
from docx import Document
from docx.shared import Pt

RAW_DIR = Path.home() / "application-automation" / "evidence" / "raw"
SRC = RAW_DIR / "Jonathan Johnson Resume BASE-1.pdf"
OUT = RAW_DIR / "base_resume.docx"

PH_SUMMARY  = "[[SUMMARY_BULLETS]]"
PH_PROJECTS = "[[PROJECTS_BULLETS]]"
PH_SKILLS   = "[[SKILLS_BLOCK]]"

SECTION_ORDER = [
  "PROFESSIONAL SUMMARY",
  "WORK EXPERIENCE",
  "PROJECT EXPERIENCE",
  "EDUCATION",
  "TECHNICAL SKILLS",
  "CERTIFICATIONS",
]

def pdf_text(path: Path) -> str:
    r = PdfReader(str(path))
    return "\n".join([(p.extract_text() or "") for p in r.pages])

def clean_lines(text: str):
    out=[]
    for l in text.splitlines():
        l = re.sub(r"\s+", " ", l).strip()
        if l:
            out.append(l)
    return out

def is_section(line: str) -> bool:
    return line.strip().upper() in SECTION_ORDER

def main():
    if not SRC.exists():
        raise SystemExit(f"Missing: {SRC} (put Resume BASE-1.pdf in evidence/raw)")

    lines = clean_lines(pdf_text(SRC))

    # split by section headers (keep first occurrence only)
    sections={}
    current="HEADER"
    seen=set()
    sections[current]=[]
    for l in lines:
        if is_section(l):
            h = l.strip().upper()
            if h in seen:
                # skip duplicate headers and content until next header
                current = f"SKIP_{h}"
                continue
            seen.add(h)
            current = h
            sections.setdefault(current, [])
        else:
            # drop skipped duplicate blocks
            if current.startswith("SKIP_"):
                continue
            sections.setdefault(current, []).append(l)

    doc = Document()
    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(11)

    def add_heading(text):
        p = doc.add_paragraph(text)
        r = p.runs[0]
        r.bold = True
        r.font.size = Pt(12)

    def add_plain(text):
        doc.add_paragraph(text)

    def add_bullet(text):
        p = doc.add_paragraph(text, style="List Bullet")
        if p.runs:
            p.runs[0].font.size = Pt(11)

    # HEADER: keep first 2-3 meaningful lines (name/contact)
    header = sections.get("HEADER", [])
    # best-effort: name line first
    if header:
        add_plain(header[0])
        for l in header[1:3]:
            add_plain(l)
    doc.add_paragraph("")

    # PROFESSIONAL SUMMARY (editable placeholder)
    add_heading("PROFESSIONAL SUMMARY")
    add_bullet(PH_SUMMARY)
    doc.add_paragraph("")

    # WORK EXPERIENCE (locked: copy text as-is)
    add_heading("WORK EXPERIENCE")
    for l in sections.get("WORK EXPERIENCE", []):
        if l.startswith(("●","•","-")):
            add_bullet(re.sub(r"^(●|•|-)\s*", "", l).strip())
        else:
            p = doc.add_paragraph(l)
            if p.runs and ("|" in l or " - " in l):
                p.runs[0].bold = True
    doc.add_paragraph("")

    # PROJECT EXPERIENCE (editable placeholder)
    add_heading("PROJECT EXPERIENCE")
    add_bullet(PH_PROJECTS)
    doc.add_paragraph("")

    # EDUCATION (locked)
    add_heading("EDUCATION")
    for l in sections.get("EDUCATION", []):
        add_plain(l)
    doc.add_paragraph("")

    # TECHNICAL SKILLS (editable placeholder)
    add_heading("TECHNICAL SKILLS")
    add_plain(PH_SKILLS)
    doc.add_paragraph("")

    # CERTIFICATIONS (locked)
    add_heading("CERTIFICATIONS")
    for l in sections.get("CERTIFICATIONS", []):
        add_plain(l)

    doc.save(str(OUT))
    print(f"[OK] wrote clean template: {OUT}")

if __name__ == "__main__":
    main()
