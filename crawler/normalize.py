import json, re, hashlib
from pathlib import Path
from typing import Any, Dict, List, Optional
from datetime import datetime

RAW_DIR = Path("jobs_raw")
OUT_DIR = Path("jobs_normalized")
OUT_DIR.mkdir(parents=True, exist_ok=True)

def fingerprint(company: str, title: str, location: str, apply_url: str) -> str:
    base = f"{company}|{title}|{location}|{apply_url}".lower().strip()
    return hashlib.sha256(base.encode("utf-8")).hexdigest()[:20]

def strip_html(s: Optional[str]) -> str:
    if not s:
        return ""
    s = re.sub(r"<script[\s\S]*?</script>", " ", s, flags=re.I)
    s = re.sub(r"<style[\s\S]*?</style>", " ", s, flags=re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s

def norm_greenhouse(job: Dict[str, Any], meta: Dict[str, Any]) -> Dict[str, Any]:
    company = job.get("company_slug") or "unknown"
    title = job.get("title") or ""
    location = job.get("location") or ""
    apply_url = job.get("absolute_url") or ""
    content = job.get("content")

    # Greenhouse can return content as dict OR pre-rendered HTML string
    if isinstance(content, dict):
        desc = strip_html(content.get("description"))
        req = strip_html(content.get("requirements"))
    elif isinstance(content, str):
        # if it's one HTML blob, treat it as description
        desc = strip_html(content)
        req = ""
    else:
        desc = ""
        req = ""

    normalized = {
        "job_uid": fingerprint(company, title, location, apply_url),
        "source": "company_careers",
        "ats_kind": "greenhouse",
        "company": company,
        "title": title,
        "location": location,
        "employment_type": "",
        "seniority": "",
        "description": desc,
        "requirements_text": req,
        "responsibilities": [],
        "must_haves": [],
        "nice_to_haves": [],
        "tech_stack": [],
        "apply_url": apply_url,
        "external_id": str(job.get("id") or ""),
        "captured_at": meta.get("captured_at"),
        "raw_meta": meta,
    }
    return normalized

def norm_lever(job: Dict[str, Any], meta: Dict[str, Any]) -> Dict[str, Any]:
    company = job.get("company_slug") or "unknown"
    title = job.get("title") or ""
    location = job.get("location") or ""
    apply_url = job.get("applyUrl") or job.get("hostedUrl") or ""
    desc = strip_html(job.get("description"))
    # Lever sometimes has lists containing requirements/responsibilities
    lists = job.get("lists") or []
    list_texts = []
    for l in lists:
        header = l.get("text") or ""
        parts = []
        for c in (l.get("content") or []):
            if isinstance(c, dict):
                part.append(strip_html(c.get("text")))
            elif isinstance(c, str):
                parts.append(strip_html(c))
            content = " ".join([p for p in parts if p])
        list_texts.append(f"{header}: {content}".strip(": "))
    req = " ".join(list_texts).strip()

    normalized = {
        "job_uid": fingerprint(company, title, location, apply_url),
        "source": "company_careers",
        "ats_kind": "lever",
        "company": company,
        "title": title,
        "location": location,
        "employment_type": job.get("commitment") or "",
        "seniority": "",
        "description": desc,
        "requirements_text": req,
        "responsibilities": [],
        "must_haves": [],
        "nice_to_haves": [],
        "tech_stack": [],
        "apply_url": apply_url,
        "external_id": str(job.get("id") or ""),
        "captured_at": meta.get("captured_at"),
        "raw_meta": meta,
    }
    return normalized

def normalize_snapshot(path: Path) -> List[Dict[str, Any]]:
    snap = json.loads(path.read_text(encoding="utf-8"))
    meta = snap.get("meta", {})
    jobs = snap.get("jobs", [])
    out: List[Dict[str, Any]] = []
    for j in jobs:
        kind = (j.get("source_kind") or meta.get("ats_kind") or "").lower()
        if kind == "greenhouse":
            out.append(norm_greenhouse(j, meta))
        elif kind == "lever":
            out.append(norm_lever(j, meta))
        else:
            # skip unknown for now
            continue
    return out

def main():
    # Load all snapshots (newest-first is fine, but we dedupe globally)
    snapshots = sorted(RAW_DIR.glob("*.json"))
    all_jobs: List[Dict[str, Any]] = []
    for p in snapshots:
        all_jobs.extend(normalize_snapshot(p))

    # Deduplicate by job_uid
    dedup: Dict[str, Dict[str, Any]] = {}
    for j in all_jobs:
        dedup[j["job_uid"]] = j

    normalized = list(dedup.values())

    ts = datetime.utcnow().strftime("%Y-%m-%dT%H-%M-%SZ")
    out_path = OUT_DIR / f"normalized__{ts}.json"
    out_path.write_text(json.dumps({"count": len(normalized), "jobs": normalized}, indent=2), encoding="utf-8")

    print(f"[OK] normalized jobs: {len(normalized)}")
    print(f"[OK] wrote: {out_path}")

if __name__ == "__main__":
    main()

