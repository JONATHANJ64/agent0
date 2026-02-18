import json
from pathlib import Path
import psycopg
from docx import Document

DB = "postgresql://appauto:appauto@localhost:5432/appauto"
BASE = Path.home() / "application-automation" / "evidence" / "raw" / "base_resume.docx"
OUT  = Path.home() / "application-automation" / "packets"

# placeholders in the template
PH_SUMMARY  = "[[SUMMARY_BULLETS]]"
PH_PROJECTS = "[[PROJECTS_BULLETS]]"
PH_SKILLS   = "[[SKILLS_BLOCK]]"

# avoid injecting giant document blobs
ALLOWED_EVID_KINDS = {"resume_bullet", "github_repo", "portfolio_project"}

def replace_placeholder_with_bullets(doc: Document, placeholder: str, bullets: list[str]):
    for p in doc.paragraphs:
        if p.text.strip() == placeholder:
            # clear existing runs
            p.text = ""
            if not bullets:
                bullets = ["(auto) No matching bullets found yet — add more evidence items."]
            # first bullet stays in this paragraph
            p.style = "List Bullet"
            p.add_run(bullets[0])
            # remaining bullets inserted as new bullet paragraphs after by duplicating style
            parent = p._p.getparent()
            idx = parent.index(p._p)
            for b in bullets[1:]:
                new_p = p._p.__class__()  # create new paragraph element
                parent.insert(idx + 1, new_p)
                np = doc.paragraphs[0].__class__(new_p, p._parent)  # Paragraph(new_p,...)
                np.style = "List Bullet"
                np.add_run(b)
                idx += 1
            return True
    return False

def replace_placeholder_with_text(doc: Document, placeholder: str, text: str):
    for p in doc.paragraphs:
        if p.text.strip() == placeholder:
            p.text = text
            return True
    return False

def main(limit: int = 5):
    if not BASE.exists():
        raise SystemExit(f"Missing base template: {BASE}")

    OUT.mkdir(parents=True, exist_ok=True)

    with psycopg.connect(DB) as conn:
        with conn.cursor() as cur:
            cur.execute("""
              SELECT job_uid, company, title, location, apply_url, label, fit_score, rank_score, top_evidence_ids, reasons, gaps
              FROM v_jobs_judged_apply
              ORDER BY (label='MATCH') DESC, fit_score DESC, rank_score DESC
              LIMIT %s
            """, (limit,))
            jobs = cur.fetchall()

            cur.execute("SELECT id, kind, content FROM evidence_items;")
            ev = {r[0]: {"kind": r[1], "content": r[2]} for r in cur.fetchall()}

    for (job_uid, company, title, location, apply_url, label, fit_score, rank_score, ev_ids, reasons, gaps) in jobs:
        safe_company = (company or "unknown").replace("/", "_")
        d = OUT / safe_company / job_uid
        d.mkdir(parents=True, exist_ok=True)

        matched = (reasons or {}).get("matched_keywords") if isinstance(reasons, dict) else []
        if not matched: matched = []

        # Build summary bullets (tight + ATS)
        summary_bullets = [
            f"Software Engineer applying for {title} at {company}; focus on backend/platform reliability and automation.",
            f"Experience with: {', '.join(matched[:8])}" if matched else "Experience with AWS, distributed systems, automation, and operational excellence.",
            "Shipped production systems with strong observability, incident response rigor, and measurable efficiency improvements."
        ]

        # Skills block (single line)
        core = ["AWS","Python","Java","Docker","Kubernetes","PostgreSQL","CI/CD","Observability"]
        extra = [k.upper() if k == "aws" else k for k in matched[:12]]
        skills = core + [x for x in extra if x and x not in core]
        skills_block = " • ".join(skills[:18])

        # Projects bullets pulled from evidence ids (filtered by kind, trimmed)
        project_bullets = []
        for eid in (ev_ids or [])[:10]:
            item = ev.get(eid)
            if not item:
                continue
            if item["kind"] not in ALLOWED_EVID_KINDS:
                continue
            t = (item["content"] or "").strip()
            if len(t) > 220:
                t = t[:220].rstrip() + "…"
            project_bullets.append(t)
        project_bullets = project_bullets[:6]

        # Load base and replace placeholders only (format preserved)
        doc = Document(str(BASE))
        ok1 = replace_placeholder_with_bullets(doc, PH_SUMMARY, summary_bullets)
        ok2 = replace_placeholder_with_bullets(doc, PH_PROJECTS, project_bullets)
        ok3 = replace_placeholder_with_text(doc, PH_SKILLS, skills_block)

        if not (ok1 and ok2 and ok3):
            missing = []
            if not ok1: missing.append("SUMMARY")
            if not ok2: missing.append("PROJECTS")
            if not ok3: missing.append("SKILLS")
            raise SystemExit(f"Template missing placeholders: {missing}. Rebuild base_resume.docx with placeholders first.")

        resume_path = d / "resume.docx"
        doc.save(str(resume_path))

        cover = f"""Dear {company} Hiring Team,

I’m applying for the {title} role. My background includes building production software with a focus on reliability, automation, and cloud-native services.

Highlights aligned to this role:
{chr(10).join([f"- {b}" for b in project_bullets[:4]]) if project_bullets else "- (add more bullet evidence to strengthen alignment)"}

I’d welcome the chance to discuss how I can contribute quickly and reliably.

Sincerely,
Jonathan Johnson
"""
        (d / "cover_letter.txt").write_text(cover, encoding="utf-8")

        audit = {
            "job_uid": job_uid,
            "company": company,
            "title": title,
            "location": location,
            "apply_url": apply_url,
            "label": label,
            "fit_score": fit_score,
            "rank_score": rank_score,
            "top_evidence_ids": ev_ids,
            "matched_keywords": matched,
            "missing_keywords": (gaps or {}).get("missing_keywords") if isinstance(gaps, dict) else None,
        }
        (d / "audit.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")

        print(f"[OK] wrote {resume_path}")

if __name__ == "__main__":
    main(limit=5)
