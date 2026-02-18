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

HEADINGS = [
  "PROFESSIONAL SUMMARY",
  "WORK EXPERIENCE",
  "PROJECT EXPERIENCE",
  "EDUCATION",
  "TECHNICAL SKILLS",
  "CERTIFICATIONS",
]

HEAD_RE = re.compile(r"^(PROFESSIONAL SUMMARY|WORK EXPERIENCE|PROJECT EXPERIENCE|EDUCATION|TECHNICAL SKILLS|CERTIFICATIONS)\b\s*(.*)$")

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

def main():
    if not SRC.exists():
        raise SystemExit(f"Missing: {SRC}")

    lines = clean_lines(pdf_text(SRC))

    # split by headings even when heading+content are on same line
    sections = {"HEADER": []}
    current = "HEADER"
    seen = set()

    for l in lines:
        m = HEAD_RE.match(l.upper())
        if m:
            h = m.group(1)
            rest = (m.group(2) or "").strip()
            if h in seen:
                # ignore duplicate header blocks
                current = f"SKIP_{h}"
                continue
            seen.add(h)
            current = h
            sections.setdefault(current, [])
            if rest:
                # keep remainder as first content line
                sections[current].append(rest)
            continue

        if current.startswith("SKIP_"):
            continue
        sections.setdefault(current, []).append(l)

    # remove embedded heading lines accidentally captured inside bodies
    heading_set = set(HEADINGS)
    for k in list(sections.keys()):
        if k.startswith("SKIP_"): 
            sections.pop(k, None)
            continue
        sections[k] = [x for x in sections[k] if x.strip().upper() not in heading_set]

    # header cleanup: drop any line that starts with a heading token (prevents stray "PROFESSIONAL SUMMARY ..." in header)
    cleaned_header = []
    for x in sections.get("HEADER", []):
        xu = x.strip().upper()
        if any(xu.startswith(h) for h in HEADINGS):
            continue
        cleaned_header.append(x)
    sections["HEADER"] = cleaned_header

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
        doc.add_paragraph(text, style="List Bullet")

    # HEADER (keep name + contact lines only: first 2–3 lines)
    header = sections.get("HEADER", [])
    for l in header[:3]:
        add_plain(l)
    doc.add_paragraph("")

    # Summary placeholder
    add_heading("PROFESSIONAL SUMMARY")
    add_bullet(PH_SUMMARY)
    doc.add_paragraph("")

    # Work Experience locked (copied)
    add_heading("WORK EXPERIENCE")
    for l in sections.get("WORK EXPERIENCE", []):
        if l.startswith(("●","•","-")):
            add_bullet(re.sub(r"^(●|•|-)\s*", "", l).strip())
        else:
            p = doc.add_paragraph(l)
            if p.runs and ("|" in l or " - " in l):
                p.runs[0].bold = True
    doc.add_paragraph("")

    # Projects placeholder only (do NOT copy PDF projects here to keep edits stable)
    add_heading("PROJECT EXPERIENCE")
    add_bullet(PH_PROJECTS)
    doc.add_paragraph("")

    # Education locked (copied)
    add_heading("EDUCATION")
    for l in sections.get("EDUCATION", []):
        add_plain(l)
    doc.add_paragraph("")

    # Skills placeholder only
    add_heading("TECHNICAL SKILLS")
    add_plain(PH_SKILLS)
    doc.add_paragraph("")

    # Certifications locked (copied)
    add_heading("CERTIFICATIONS")
    for l in sections.get("CERTIFICATIONS", []):
        add_plain(l)

    doc.save(str(OUT))
    print(f"[OK] wrote clean template v2: {OUT}")

if __name__ == "__main__":
    main()
