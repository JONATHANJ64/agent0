import re
from pathlib import Path
from typing import List, Tuple, Optional
import psycopg

DB = "postgresql://appauto:appauto@localhost:5432/appauto"
EVID_DIR = Path.home() / "application-automation" / "evidence" / "raw"

def load_docx(path: Path) -> str:
    from docx import Document
    doc = Document(str(path))
    return "\n".join([p.text for p in doc.paragraphs if p.text.strip()])

def load_pdf(path: Path) -> str:
    from pypdf import PdfReader
    reader = PdfReader(str(path))
    parts = []
    for page in reader.pages:
        t = page.extract_text() or ""
        if t.strip():
            parts.append(t)
    return "\n".join(parts)

def read_text(path: Path) -> str:
    if path.suffix.lower() == ".docx":
        return load_docx(path)
    if path.suffix.lower() == ".pdf":
        return load_pdf(path)
    return path.read_text(encoding="utf-8", errors="ignore")

def guess_tags(text: str) -> List[str]:
    t = text.lower()
    tags = set()
    for k in ["aws","ec2","lambda","kubernetes","k8s","docker","python","java","go","typescript","react",
              "postgres","mysql","dynamodb","redis","spark","kafka","airflow","etl","distributed","microservices",
              "terraform","ci/cd","jenkins","gitlab","observability","prometheus","grafana","sre","oncall",
              "security","iam","ml","inference","llm"]:
        if k in t:
            tags.add(k.replace("/","_"))
    return sorted(tags)

def extract_bullets(text: str) -> List[str]:
    # bullets: lines starting with -, •, *, or " - "
    bullets = []
    for line in text.splitlines():
        s = line.strip()
        if re.match(r"^(\-|\•|\*|\u2022)\s+\S+", s):
            bullets.append(re.sub(r"^(\-|\•|\*|\u2022)\s+", "", s).strip())
    # also catch "role bullets" that are wrapped: keep only decent length lines
    return [b for b in bullets if len(b) >= 25]

def upsert_evidence(kind: str, title: Optional[str], content: str, tags: List[str], source_ref: str):
    with psycopg.connect(DB) as conn:
        with conn.cursor() as cur:
            cur.execute("""
              INSERT INTO evidence_items (kind, title, content, tags, source_ref)
              VALUES (%s, %s, %s, %s, %s)
            """, (kind, title, content, tags, source_ref))
        conn.commit()

def main():
    if not EVID_DIR.exists():
        raise SystemExit(f"Evidence folder missing: {EVID_DIR}")

    files = sorted([p for p in EVID_DIR.rglob("*") if p.is_file() and p.suffix.lower() in [".docx",".pdf",".md",".txt"]])
    if not files:
        raise SystemExit(f"No evidence files found in {EVID_DIR} (add resume/doc/projects)")

    inserted = 0
    for f in files:
        text = read_text(f)
        tags = guess_tags(text)
        bullets = extract_bullets(text)

        # If it looks like a resume, store bullets individually
        if "experience" in text.lower() and len(bullets) >= 5:
            for b in bullets:
                upsert_evidence("resume_bullet", None, b, guess_tags(b), str(f))
                inserted += 1
        else:
            # store whole doc as a project/story artifact
            upsert_evidence("document", f.stem, text.strip(), tags, str(f))
            inserted += 1

    print(f"[OK] inserted {inserted} evidence items from {len(files)} files")
    print(f"[OK] evidence dir: {EVID_DIR}")

if __name__ == "__main__":
    main()
