import time
import hashlib
import requests
from bs4 import BeautifulSoup

def fetch_html(url: str, timeout_s: int = 20) -> str:
    headers = {
        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) Agent0/0.1",
        "Accept": "text/html,application/xhtml+xml",
    }
    r = requests.get(url, headers=headers, timeout=timeout_s)
    r.raise_for_status()
    return r.text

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

def scrape_company_page(company: str, careers_url: str, sleep_s: float = 1.0) -> list[dict]:
    html = fetch_html(careers_url)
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
