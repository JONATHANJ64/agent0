import hashlib
import re
import time
from pathlib import Path
from typing import Optional

from bs4 import BeautifulSoup

from src.agent0.scrapers.http import fetch_html


def stable_job_id(company: str, title: str, url: str) -> str:
    h = hashlib.sha256(f"{company}|{title}|{url}".encode("utf-8")).hexdigest()[:16]
    return f"{company.lower().replace(' ', '-')}-{h}"


def _clean_text(value: Optional[str]) -> str:
    if not value:
        return ""
    return " ".join(value.split())


def parse_indeed_search_html(company_hint: str, html: str, base_url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    rows: list[dict] = []

    # Indeed job links often include /viewjob or jk=<id>
    anchors = soup.select("a[href]")
    for a in anchors:
        href = (a.get("href") or "").strip()
        if not href:
            continue

        if "/viewjob" not in href and "jk=" not in href:
            continue

        url = href if href.startswith("http") else base_url.rstrip("/") + "/" + href.lstrip("/")
        title = _clean_text(a.get_text(" "))

        # Company / location often live nearby
        company = ""
        location = ""
        card = a.find_parent()
        if card:
            comp_el = card.select_one(".companyName") or card.select_one("[data-company-name]")
            if comp_el:
                company = _clean_text(comp_el.get_text(" "))
            loc_el = card.select_one(".companyLocation") or card.select_one("[data-company-location]")
            if loc_el:
                location = _clean_text(loc_el.get_text(" "))

        # Fallbacks
        if not company:
            company = company_hint

        if not title or len(title) < 2:
            continue

        rows.append(
            {
                "job_id": stable_job_id(company, title, url),
                "company": company,
                "title": title,
                "location": location,
                "source": "indeed",
                "url": url,
                "description": "",
            }
        )

    # Deduplicate by url
    seen = set()
    uniq = []
    for r in rows:
        if r["url"] in seen:
            continue
        seen.add(r["url"])
        uniq.append(r)

    return uniq


def scrape_indeed_search(
    company_hint: str,
    search_url: str,
    timeout_s: int = 25,
    sleep_s: float = 1.0,
    cache_dir: Path | None = None,
    cache_ttl_s: int = 3600,
) -> list[dict]:
    html = fetch_html(
        search_url,
        timeout_s=timeout_s,
        cache_dir=cache_dir,
        cache_ttl_s=cache_ttl_s,
    )
    if sleep_s:
        time.sleep(sleep_s)
    return parse_indeed_search_html(company_hint=company_hint, html=html, base_url=search_url)
