import json
from pathlib import Path
import psycopg

DB = "postgresql://appauto:appauto@localhost:5432/appauto"

def main():
    # pick newest normalized file
    norm_dir = Path("jobs_normalized")
    latest = sorted(norm_dir.glob("normalized__*.json"))[-1]
    payload = json.loads(latest.read_text(encoding="utf-8"))
    jobs = payload["jobs"]

    with psycopg.connect(DB) as conn:
        with conn.cursor() as cur:
            upsert_sql = """
            INSERT INTO jobs (
              job_uid, ats_kind, company, title, location, employment_type, seniority,
              description, requirements_text, apply_url, external_id, captured_at, raw_meta,
              last_seen
            )
            VALUES (
              %(job_uid)s, %(ats_kind)s, %(company)s, %(title)s, %(location)s, %(employment_type)s, %(seniority)s,
              %(description)s, %(requirements_text)s, %(apply_url)s, %(external_id)s, %(captured_at)s, %(raw_meta)s::jsonb,
              now()
            )
            ON CONFLICT (job_uid) DO UPDATE SET
              ats_kind = EXCLUDED.ats_kind,
              company = EXCLUDED.company,
              title = EXCLUDED.title,
              location = EXCLUDED.location,
              employment_type = EXCLUDED.employment_type,
              seniority = EXCLUDED.seniority,
              description = EXCLUDED.description,
              requirements_text = EXCLUDED.requirements_text,
              apply_url = EXCLUDED.apply_url,
              external_id = EXCLUDED.external_id,
              captured_at = EXCLUDED.captured_at,
              raw_meta = EXCLUDED.raw_meta,
              last_seen = now();
            """
            for j in jobs:
                cur.execute(upsert_sql, {
                    **j,
                    "raw_meta": json.dumps(j.get("raw_meta") or {})
                })
        conn.commit()

    print(f"[OK] loaded {len(jobs)} jobs from {latest.name}")

if __name__ == "__main__":
    main()
