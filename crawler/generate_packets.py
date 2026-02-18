import json, os
from pathlib import Path
import psycopg

DB = "postgresql://appauto:appauto@localhost:5432/appauto"
OUT = Path.home() / "application-automation" / "packets"

def main(limit: int = 5):
    OUT.mkdir(parents=True, exist_ok=True)

    with psycopg.connect(DB) as conn:
        with conn.cursor() as cur:
            cur.execute("""
              SELECT job_uid, company, title, location, apply_url, fit_score, rank_score, top_evidence_ids, reasons, gaps
              FROM v_jobs_judged_apply
              ORDER BY (label='MATCH') DESC, fit_score DESC, rank_score DESC
              LIMIT %s
            """, (limit,))
            jobs = cur.fetchall()

            # pull evidence map
            cur.execute("SELECT id, kind, content, source_ref FROM evidence_items;")
            ev = {r[0]: {"kind": r[1], "content": r[2], "source_ref": r[3]} for r in cur.fetchall()}

    for (job_uid, company, title, location, apply_url, fit_score, rank_score, ev_ids, reasons, gaps) in jobs:
        safe_company = (company or "unknown").replace("/", "_")
        d = OUT / safe_company / job_uid
        d.mkdir(parents=True, exist_ok=True)

        chosen = [ev.get(i) for i in (ev_ids or []) if i in ev]
        bullet_lines = []
        for c in chosen:
            if not c: continue
            # prefer bullets; if document, take a short excerpt
            txt = (c["content"] or "").strip()
            if len(txt) > 240:
                txt = txt[:240].rstrip() + "…"
            bullet_lines.append(f"- {txt}  [{c['kind']} | {c['source_ref']}]")

        resume_txt = f"""Jonathan Johnson
(locked contact/education sections handled in DOCX step; this is text v1)

TARGET ROLE
{title} — {company} ({location})

RELEVANT EVIDENCE (auto-selected)
{os.linesep.join(bullet_lines) if bullet_lines else "- (no evidence selected)"}

KEYWORDS MATCHED
{json.dumps(reasons.get('matched_keywords', []), indent=2)}

KEY GAPS (to address via projects/learning)
{json.dumps(gaps.get('missing_keywords', []), indent=2)}
"""

        cover_txt = f"""Dear {company} Hiring Team,

I’m applying for the {title} role. My background includes software engineering and systems work across AWS-adjacent infrastructure, reliability, and automation. Below are a few proof points aligned to this role:

{os.linesep.join(bullet_lines[:5]) if bullet_lines else "- (proof points to be added)"}

I’m especially interested in this role because it sits at the intersection of practical engineering and high-leverage platform work. I’d welcome the chance to discuss how I can contribute quickly and reliably.

Sincerely,
Jonathan Johnson
"""

        audit = {
            "job_uid": job_uid,
            "company": company,
            "title": title,
            "location": location,
            "apply_url": apply_url,
            "fit_score": fit_score,
            "rank_score": rank_score,
            "top_evidence_ids": ev_ids,
            "matched_keywords": reasons.get("matched_keywords"),
            "missing_keywords": gaps.get("missing_keywords"),
        }

        (d / "resume.txt").write_text(resume_txt, encoding="utf-8")
        (d / "cover_letter.txt").write_text(cover_txt, encoding="utf-8")
        (d / "audit.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")

        print(f"[OK] packet: {d}")

if __name__ == "__main__":
    main(limit=5)
