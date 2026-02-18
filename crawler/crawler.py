import json, re, time, hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, List, Dict, Tuple

import requests
from bs4 import BeautifulSoup
from tenacity import retry, stop_after_attempt, wait_exponential

OUT_DIR = Path("jobs_raw")
LOG_DIR = Path("logs")
OUT_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome Safari"

session = requests.Session()
session.headers.update({"User-Agent": UA})

@dataclass
class DetectedATS:
    kind: str            # greenhouse | lever | ashby | smartrecruiters | workday | unknown
    base: str            # canonical base url we crawl
    meta: Dict[str, str] # extra info (company slug, etc.)

def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()[:16]

@retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=10))
def get(url: str) -> requests.Response:
    r = session.get(url, timeout=30)
    r.raise_for_status()
    return r

def detect_ats(url: str, html: Optional[str] = None) -> DetectedATS:
    u = url.lower()

    # Fast path based on URL patterns
    if "greenhouse.io" in u or "boards.greenhouse.io" in u or "job-boards.greenhouse.io" in u:
        return DetectedATS("greenhouse", url, {})
    if "jobs.lever.co" in u:
        return DetectedATS("lever", url, {})
    if "ashbyhq.com" in u:
        return DetectedATS("ashby", url, {})
    if "smartrecruiters.com" in u:
        return DetectedATS("smartrecruiters", url, {})

    # If it’s a company domain, inspect HTML for embedded ATS hints
    if html:
        if "greenhouse" in html.lower():
            return DetectedATS("greenhouse", url, {})
        if "lever.co" in html.lower():
            return DetectedATS("lever", url, {})
        if "ashby" in html.lower():
            return DetectedATS("ashby", url, {})
        if "myworkdayjobs" in html.lower() or "workday" in html.lower():
            return DetectedATS("workday", url, {})
        if "smartrecruiters" in html.lower():
            return DetectedATS("smartrecruiters", url, {})

    return DetectedATS("unknown", url, {})

def greenhouse_company_slug(url: str) -> Optional[str]:
    # https://job-boards.greenhouse.io/<company>
    # https://boards.greenhouse.io/<company>
    m = re.search(r"greenhouse\.io/([^/?#]+)", url)
    return m.group(1) if m else None

def lever_company_slug(url: str) -> Optional[str]:
    # https://jobs.lever.co/<company>
    m = re.search(r"jobs\.lever\.co/([^/?#]+)", url)
    return m.group(1) if m else None

def fetch_greenhouse_jobs(board_url: str) -> List[Dict]:
    """
    Greenhouse boards often expose JSON here:
      https://boards-api.greenhouse.io/v1/boards/<company>/jobs
    """
    slug = greenhouse_company_slug(board_url)
    if not slug:
        raise ValueError(f"Could not parse Greenhouse slug from {board_url}")

    api = f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true"
    data = get(api).json()
    jobs = data.get("jobs", [])
    out = []
    for j in jobs:
        out.append({
            "source_kind": "greenhouse",
            "company_slug": slug,
            "id": j.get("id"),
            "title": j.get("title"),
            "location": (j.get("location") or {}).get("name"),
            "updated_at": j.get("updated_at"),
            "absolute_url": j.get("absolute_url"),
            "departments": [d.get("name") for d in (j.get("departments") or []) if d.get("name")],
            "content": j.get("content"),
            "raw": j,
        })
    return out

def fetch_lever_jobs(board_url: str) -> List[Dict]:
    """
    Lever exposes a public postings API:
      https://api.lever.co/v0/postings/<company>?mode=json
    """
    slug = lever_company_slug(board_url)
    if not slug:
        raise ValueError(f"Could not parse Lever slug from {board_url}")

    api = f"https://api.lever.co/v0/postings/{slug}?mode=json"
    jobs = get(api).json()
    out = []
    for j in jobs:
        out.append({
            "source_kind": "lever",
            "company_slug": slug,
            "id": j.get("id"),
            "title": j.get("text"),
            "location": (j.get("categories") or {}).get("location"),
            "team": (j.get("categories") or {}).get("team"),
            "commitment": (j.get("categories") or {}).get("commitment"),
            "workplaceType": (j.get("categories") or {}).get("workplaceType"),
            "createdAt": j.get("createdAt"),
            "hostedUrl": j.get("hostedUrl"),
            "applyUrl": j.get("applyUrl"),
            "description": j.get("description"),
            "lists": j.get("lists"),
            "raw": j,
        })
    return out

def save_snapshot(seed: str, ats: DetectedATS, jobs: List[Dict]) -> Path:
    ts = time.strftime("%Y-%m-%dT%H-%M-%S")
    fname = f"{ts}__{ats.kind}__{sha(seed)}.json"
    path = OUT_DIR / fname
    payload = {
        "meta": {
            "seed": seed,
            "ats_kind": ats.kind,
            "captured_at": ts,
            "count": len(jobs),
        },
        "jobs": jobs,
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path

def crawl_seed(seed: str) -> Tuple[str, Optional[Path], Optional[str]]:
    seed = seed.strip()
    if not seed or seed.startswith("#"):
        return seed, None, None

    # If seed is a company domain, fetch HTML to detect ATS
    html = None
    try:
        if "http" in seed and not any(x in seed for x in ["greenhouse.io", "jobs.lever.co", "ashbyhq.com", "smartrecruiters.com"]):
            r = get(seed)
            html = r.text
    except Exception as e:
        # Still attempt direct detection from URL
        html = None

    ats = detect_ats(seed, html)

    if ats.kind == "greenhouse":
        jobs = fetch_greenhouse_jobs(seed)
    elif ats.kind == "lever":
        jobs = fetch_lever_jobs(seed)
    else:
        return seed, None, f"Unsupported ATS (yet): {ats.kind}"

    path = save_snapshot(seed, ats, jobs)
    return seed, path, None

def main():
    seeds_path = Path("seeds.txt")
    seeds = seeds_path.read_text(encoding="utf-8").splitlines()

    errors = []
    for s in seeds:
        seed, path, err = crawl_seed(s)
        if err:
            errors.append((seed, err))
            print(f"[WARN] {seed} -> {err}")
        else:
            print(f"[OK] {seed} -> {path}")

    if errors:
        (LOG_DIR / "errors.json").write_text(json.dumps(errors, indent=2), encoding="utf-8")
        print(f"\nSaved errors to {LOG_DIR / 'errors.json'}")

if __name__ == "__main__":
    main()
