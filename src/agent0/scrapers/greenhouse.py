import hashlib
import re
import requests
from bs4 import BeautifulSoup

def stable_job_id(company: str, title: str, url: str) -> str:
    h = hashlib.sha256(f"{company}|{title}|{url}".encode("utf-8")).hexdigest()[:16]
    return f"{company.lower().replace(' ', '-')}-{h}"

def scrape_greenhouse_board(company: str, board_token: str, timeout_s: int = 25) -> list[dict]:
    """
    Supports:
      - https://boards.greenhouse.io/<token>
      - https://job-boards.greenhouse.io/<token>
    """
    headers = {
        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) Agent0/0.1",
        "Accept": "text/html,application/xhtml+xml",
    }

    board_urls = [
        f"https://boards.greenhouse.io/{board_token}",
        f"https://job-boards.greenhouse.io/{board_token}",
    ]

    html = None
    base = None
    last_exc = None

    for url in board_urls:
        try:
            r = requests.get(url, headers=headers, timeout=timeout_s)
            r.raise_for_status()
            html = r.text
            base = url
            break
        except Exception as e:
            last_exc = e

    if html is None:
        raise last_exc

    soup = BeautifulSoup(html, "lxml")
    rows = []

    # Match /jobs/<digits> with optional query params
    job_path_re = re.compile(r"/jobs/\d+")

    for a in soup.select("a[href]"):
        href = (a.get("href") or "").strip()
        title = " ".join(a.get_text(" ").split())

        if not href or not title or len(title) < 6:
            continue

        # Absolute URL case
        if href.startswith("http"):
            if "/jobs/" not in href:
                continue
            full = href
        else:
            # Relative URL case
            if not job_path_re.search(href):
                continue

            if base.startswith("https://job-boards.greenhouse.io"):
                full = "https://job-boards.greenhouse.io" + href
            else:
                full = "https://boards.greenhouse.io" + href

        rows.append({
            "job_id": stable_job_id(company, title, full),
            "company": company,
            "title": title,
            "location": "",
            "source": "greenhouse",
            "url": full,
            "description": "",
        })

    # De-dupe by URL
    seen = set()
    uniq = []
    for r in rows:
        if r["url"] in seen:
            continue
        seen.add(r["url"])
        uniq.append(r)

    return uniq
