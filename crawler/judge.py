import re, json
from collections import Counter
import psycopg

DB = "postgresql://appauto:appauto@localhost:5432/appauto"

# Tight, SWE-relevant keyword set (v1). Expand later.
KEYWORDS = {
  "aws","ec2","lambda","dynamodb","s3","sqs","eventbridge","cloudwatch","iam",
  "kubernetes","k8s","docker","terraform",
  "python","java","go","typescript","javascript",
  "postgres","mysql","redis",
  "kafka","spark","airflow","etl",
  "microservices","distributed","scalability","reliability","observability","metrics","monitoring",
  "ci_cd","jenkins","github","gitlab",
  "sre","oncall","incident","paging",
  "security","auth","oauth","tls",
  "ml","inference","llm"
}

STOP = set("""
a an the and or but if then else for to of in on with without from by as at into over under
this that these those is are was were be been being you we they i my our your
""".split())

def norm_token(t: str) -> str:
  t = t.lower()
  t = t.replace("ci/cd","ci_cd").replace("ci-cd","ci_cd")
  t = t.replace("k8s","kubernetes")
  t = re.sub(r"[^a-z0-9_]+", "", t)
  return t

def tokens(text: str) -> set[str]:
  if not text:
    return set()
  raw = re.split(r"\s+", text.lower())
  out = set()
  for r in raw:
    r = norm_token(r)
    if not r or r in STOP or len(r) <= 2:
      continue
    out.add(r)
  return out

def extract_keywords(text: str) -> set[str]:
  tks = tokens(text)
  # include only our controlled vocab + a few common multiword patterns
  keep = set([t for t in tks if t in KEYWORDS])
  # simple phrase signals
  low = (text or "").lower()
  if "site reliability" in low: keep.add("sre")
  if "distributed system" in low or "distributed systems" in low: keep.add("distributed")
  if "microservice" in low: keep.add("microservices")
  return keep

KIND_WEIGHT = {
  "resume_bullet": 1.25,
  "github_repo": 1.15,
  "portfolio_project": 1.15,
  "document": 0.60
}

def score_job(job_kw: set[str], ev_kw: set[str]) -> int:

  # overlap-based score (0..100-ish)
  overlap = len(job_kw & ev_kw)
  if not job_kw:
    return 0
  cov = overlap / max(1, len(job_kw))
  # scale coverage, reward overlap count
  return int(min(100, (cov * 70) + (overlap * 6)))

def label_from(score: int) -> str:
  if score >= 75: return "MATCH"
  if score >= 55: return "STRETCH"
  return "NO_MATCH"

def main(limit: int = 200):
  with psycopg.connect(DB) as conn:
    with conn.cursor() as cur:
      # Pull jobs to judge
      cur.execute("""
        SELECT job_uid, company, title, location, description, requirements_text
        FROM v_jobs_apply_first
        ORDER BY score DESC, last_seen DESC
        LIMIT %s
      """, (limit,))
      jobs = cur.fetchall()

      # Pull evidence
      cur.execute("SELECT id, kind, title, content, COALESCE(tags, ARRAY[]::text[]) FROM evidence_items;")
      evidence = cur.fetchall()

    # Precompute evidence keywords
    ev_index = []
    for (eid, kind, title, content, tags) in evidence:
      text = " ".join([content or "", " ".join(tags or [])])
      evkw = extract_keywords(text)
      ev_index.append((eid, kind, title, content, evkw))

    upserts = 0
    with psycopg.connect(DB) as conn:
      with conn.cursor() as cur:
        for (job_uid, company, title, location, desc, req) in jobs:
          job_text = f"{title or ''}\n{desc or ''}\n{req or ''}"
          jobkw = extract_keywords(job_text)

          scored = []
          for (eid, kind, etitle, econtent, evkw) in ev_index:
            s = score_job(jobkw, evkw)
            if s > 0:
              w = KIND_WEIGHT.get(kind, 1.0)
              scored.append((int(s * w), eid))
          scored.sort(reverse=True)

          top = scored[:5]
          top_ids = [eid for (_, eid) in top]

          fit_score = top[0][0] if top else 0
          label = label_from(fit_score)

          # Reasons/gaps
          evkw_union = set()
          for (_, eid) in top:
            evkw_union |= next(evkw for (xid,_,_,_,evkw) in ev_index if xid == eid)
          overlap = sorted(list(jobkw & evkw_union))
          missing = sorted(list(jobkw - evkw_union))

          reasons = {
            "job_keywords": sorted(list(jobkw)),
            "matched_keywords": overlap[:25],
            "evidence_overlap_count": len(overlap),
          }
          gaps = {
            "missing_keywords": missing[:25],
            "missing_count": len(missing),
          }

          cur.execute("""
            INSERT INTO judgements (job_uid, score, label, top_evidence_ids, reasons, gaps, updated_at)
            VALUES (%s, %s, %s, %s, %s::jsonb, %s::jsonb, now())
            ON CONFLICT (job_uid) DO UPDATE SET
              score = EXCLUDED.score,
              label = EXCLUDED.label,
              top_evidence_ids = EXCLUDED.top_evidence_ids,
              reasons = EXCLUDED.reasons,
              gaps = EXCLUDED.gaps,
              updated_at = now();
          """, (job_uid, fit_score, label, top_ids, json.dumps(reasons), json.dumps(gaps)))
          upserts += 1
      conn.commit()

  print(f"[OK] judged {upserts} jobs (limit={limit})")
  print("[OK] try: SELECT label, count(*) FROM judgements GROUP BY 1;")

if __name__ == "__main__":
  main(limit=250)
