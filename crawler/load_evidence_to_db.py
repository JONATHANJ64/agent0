import json, hashlib
from pathlib import Path
import psycopg

DB = "postgresql://appauto:appauto@localhost:5432/appauto"
JSONL = Path.home() / "application-automation" / "evidence" / "extracted" / "evidence_items.jsonl"

def fp(rec: dict) -> str:
    s = "|".join([
        rec.get("kind",""),
        rec.get("title","") or "",
        rec.get("content","") or "",
        rec.get("source_ref","") or "",
        rec.get("source_url","") or "",
    ]).strip().lower()
    return hashlib.sha256(s.encode("utf-8")).hexdigest()[:20]

def main():
    if not JSONL.exists():
        raise SystemExit(f"Missing: {JSONL}")

    rows = []
    with JSONL.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            rec["_fp"] = fp(rec)
            rows.append(rec)

    with psycopg.connect(DB) as conn:
        with conn.cursor() as cur:
            # add a fingerprint column once (for dedupe)
            cur.execute("ALTER TABLE evidence_items ADD COLUMN IF NOT EXISTS fp TEXT;")
            cur.execute("CREATE UNIQUE INDEX IF NOT EXISTS evidence_fp_uniq ON evidence_items(fp);")

            ins = """
            INSERT INTO evidence_items (kind, title, content, tags, source_ref, fp)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (fp) DO NOTHING;
            """
            for r in rows:
                cur.execute(ins, (
                    r.get("kind"),
                    r.get("title"),
                    r.get("content"),
                    r.get("tags") or [],
                    r.get("source_ref") or (r.get("source_url") or ""),
                    r.get("_fp"),
                ))
        conn.commit()

    print(f"[OK] processed {len(rows)} jsonl records")

if __name__ == "__main__":
    main()
