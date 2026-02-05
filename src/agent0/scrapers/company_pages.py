import time
import hashlib
from pathlib import Path

from bs4 import BeautifulSoup

from src.agent0.scrapers.http import fetch_html

def naive_extract_postings(html: str, base_url: str) -> list[dict]:
    """
    Very naive: extracts all <a href> as potential job links.
    We'll tighten per-site later.
    """
    soup = BeautifulSoup(html, "lxml")
    out = []
    for a in soup.select("a[href]"):
        href = a.get("href", "").strip()
        text = " ".join(a.get_text(" ").split())
        if not href or len(text) < 6:
            continue
        # crude job-ish filter
        if any(k in text.lower() for k in ["engineer", "developer", "software", "backend", "platform", "devops", "data"]):
            url = href if href.startswith("http") else base_url.rstrip("/") + "/" + href.lstrip("/")
            out.append({"title": text, "url": url})
    return out

def stable_job_id(company: str, title: str, url: str) -> str:
    h = hashlib.sha256(f"{company}|{title}|{url}".encode("utf-8")).hexdigest()[:16]
    return f"{company.lower().replace(' ','-')}-{h}"

def scrape_company_page(
    company: str,
    careers_url: str,
    sleep_s: float = 1.0,
    timeout_s: int = 20,
    cache_dir: Path | None = None,
    cache_ttl_s: int = 3600,
) -> list[dict]:
    html = fetch_html(
        careers_url,
        timeout_s=timeout_s,
        cache_dir=cache_dir,
        cache_ttl_s=cache_ttl_s,
    )
    postings = naive_extract_postings(html, careers_url)
    time.sleep(sleep_s)
    rows = []
    for p in postings:
        rows.append({
            "job_id": stable_job_id(company, p["title"], p["url"]),
            "company": company,
            "title": p["title"],
            "location": "",
            "source": "company_page",
            "url": p["url"],
            "description": "",
        })
    return rows
