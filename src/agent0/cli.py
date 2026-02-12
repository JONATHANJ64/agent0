import csv
import json
import time
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Set
from src.agent0.scrapers.greenhouse import scrape_greenhouse_board
from src.agent0.scrapers.company_pages import scrape_company_page
from src.agent0.scrapers.indeed import scrape_indeed_search
from src.agent0.normalizer import normalize_raw_to_normalized
from src.agent0.generation import build_prompt, write_draft
from src.agent0.pipeline.ingest import ingest_jsonl_to_csv

import typer

app = typer.Typer(no_args_is_help=True)

# Paths
BASE_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = BASE_DIR / "data"
EVIDENCE_DIR = BASE_DIR / "evidence"
PROMPTS_DIR = BASE_DIR / "prompts"
JOBS_PATH = DATA_DIR / "jobs_normalized.csv"
RAW_PATH = DATA_DIR / "jobs_raw.csv"
RAW_FIELDS = ["job_id","company","title","location","source","url","description","fetched_at"]
RAW_PATH = DATA_DIR / "jobs_raw.csv"
GREENHOUSE_JSONL_PATH = DATA_DIR / "greenhouse_jobs.jsonl"
INDEED_JSONL_PATH = DATA_DIR / "indeed_jobs.jsonl"
CACHE_DIR = DATA_DIR / "http_cache"
RESUMES_DIR = BASE_DIR / "resumes"
COVERS_DIR = BASE_DIR / "cover_letters"
LOGS_DIR = BASE_DIR / "logs"


# CSV schema
FIELDS = [
    "job_id",
    "company",
    "title",
    "location",
    "source",
    "url",
    "description",
    "detected_role",
    "confidence_score",
    "status",
    "created_at",
]

# -----------------------
# Helpers
# -----------------------

def _ensure_parent(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)

def _read_jobs() -> List[Dict[str, str]]:
    if not JOBS_PATH.exists():
        return []
    with JOBS_PATH.open("r", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))

def _append_jobs(rows: List[Dict[str, str]]) -> None:
    _ensure_parent(JOBS_PATH)
    exists = JOBS_PATH.exists()
    with JOBS_PATH.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        if not exists:
            writer.writeheader()
        writer.writerows(rows)

def _existing_job_ids() -> Set[str]:
    return {r["job_id"] for r in _read_jobs() if r.get("job_id")}

def _append_raw(rows: List[Dict[str, str]]) -> None:
    _ensure_parent(RAW_PATH)
    exists = RAW_PATH.exists()
    with RAW_PATH.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=RAW_FIELDS)
        if not exists:
            writer.writeheader()
        writer.writerows(rows)


def _find_job(job_id: str) -> Dict[str, str]:
    for r in _read_jobs():
        if r.get("job_id") == job_id:
            return r
    return {}

def _write_jsonl(path: Path, rows: List[Dict[str, str]]) -> None:
    _ensure_parent(path)
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=True) + "\n")

# -----------------------
# Commands
# -----------------------
@app.command("normalize")
def normalize():
    """Normalize jobs_raw.csv -> jobs_normalized.csv (dedupe + filter)."""
    report = normalize_raw_to_normalized(RAW_PATH, JOBS_PATH)
    print("Normalize report:")
    for k, v in report.items():
        print(f"{k}: {v}")


@app.command("ingest-greenhouse")
def ingest_greenhouse(
    company: str,
    token: str,
    timeout: int = 25,
    sleep: float = 1.0,
    cache_ttl: int = 3600,
    cache: bool = True,
):
    """Scrape a Greenhouse board (boards.greenhouse.io/<token>) into jobs_raw.csv."""
    fetched_at = datetime.now().isoformat(timespec="seconds")
    rows = scrape_greenhouse_board(
        company,
        token,
        timeout_s=timeout,
        sleep_s=sleep,
        cache_dir=CACHE_DIR if cache else None,
        cache_ttl_s=cache_ttl,
    )
    for r in rows:
        r["fetched_at"] = fetched_at
    _append_raw(rows)
    print(f"Appended {len(rows)} rows to {RAW_PATH}")

@app.command("ingest-greenhouse-jsonl")
def ingest_greenhouse_jsonl(
    company: str,
    token: str,
    out: str = str(GREENHOUSE_JSONL_PATH),
    timeout: int = 25,
    sleep: float = 1.0,
    cache_ttl: int = 3600,
    cache: bool = True,
):
    """Scrape a Greenhouse board and write JSONL output to data/."""
    fetched_at = datetime.now().isoformat(timespec="seconds")
    rows = scrape_greenhouse_board(
        company,
        token,
        timeout_s=timeout,
        sleep_s=sleep,
        cache_dir=CACHE_DIR if cache else None,
        cache_ttl_s=cache_ttl,
    )
    for r in rows:
        r["fetched_at"] = fetched_at
    out_path = Path(out)
    _write_jsonl(out_path, rows)
    print(f"Wrote {len(rows)} rows to {out_path}")

@app.command("ingest-indeed")
def ingest_indeed(
    company: str,
    url: str,
    timeout: int = 25,
    sleep: float = 1.0,
    cache_ttl: int = 3600,
    cache: bool = True,
):
    """Scrape an Indeed search URL and append results to jobs_raw.csv."""
    fetched_at = datetime.now().isoformat(timespec="seconds")
    rows = scrape_indeed_search(
        company_hint=company,
        search_url=url,
        timeout_s=timeout,
        sleep_s=sleep,
        cache_dir=CACHE_DIR if cache else None,
        cache_ttl_s=cache_ttl,
    )
    for r in rows:
        r["fetched_at"] = fetched_at
    _append_raw(rows)
    print(f"Appended {len(rows)} rows to {RAW_PATH}")


@app.command("ingest-indeed-jsonl")
def ingest_indeed_jsonl(
    company: str,
    url: str,
    out: str = str(INDEED_JSONL_PATH),
    timeout: int = 25,
    sleep: float = 1.0,
    cache_ttl: int = 3600,
    cache: bool = True,
):
    """Scrape an Indeed search URL and write JSONL output to data/."""
    fetched_at = datetime.now().isoformat(timespec="seconds")
    rows = scrape_indeed_search(
        company_hint=company,
        search_url=url,
        timeout_s=timeout,
        sleep_s=sleep,
        cache_dir=CACHE_DIR if cache else None,
        cache_ttl_s=cache_ttl,
    )
    for r in rows:
        r["fetched_at"] = fetched_at
    out_path = Path(out)
    _write_jsonl(out_path, rows)
    print(f"Wrote {len(rows)} rows to {out_path}")


@app.command("ingest-jsonl-to-csv")
def ingest_jsonl_to_csv_cmd(
    jsonl_path: str,
    source: str = "greenhouse",
    company: str = "",
):
    """Ingest jobs from JSONL into data/jobs_normalized.csv with delta upsert."""
    report = ingest_jsonl_to_csv(
        jsonl_path=Path(jsonl_path),
        normalized_csv_path=JOBS_PATH,
        source=source,
        company=company,
        raw_csv_path=RAW_PATH,
    )
    print("Ingest report:")
    for k in ["input_rows", "added", "updated", "unchanged", "total"]:
        print(f"{k}: {report[k]}")


@app.command("ingest-company")
def ingest_company(
    company: str,
    url: str,
    timeout: int = 20,
    sleep: float = 1.0,
    cache_ttl: int = 3600,
    cache: bool = True,
):
    """Scrape a company careers page and append results to jobs_raw.csv."""
    fetched_at = datetime.now().isoformat(timespec="seconds")
    rows = scrape_company_page(
        company,
        url,
        timeout_s=timeout,
        sleep_s=sleep,
        cache_dir=CACHE_DIR if cache else None,
        cache_ttl_s=cache_ttl,
    )
    for r in rows:
        r["fetched_at"] = fetched_at
    _append_raw(rows)
    print(f"Appended {len(rows)} rows to {RAW_PATH}")


@app.command("run-loop")
def run_loop(
    greenhouse_company: str = "",
    greenhouse_token: str = "",
    indeed_company: str = "",
    indeed_url: str = "",
    interval: int = 300,
    once: bool = False,
    timeout: int = 25,
    sleep: float = 1.0,
    cache_ttl: int = 3600,
    cache: bool = True,
):
    """Run a scrape + normalize loop every N seconds."""
    if not greenhouse_token and not indeed_url:
        print("No sources provided. Use --greenhouse-token and/or --indeed-url.")
        raise typer.Exit(code=1)

    while True:
        if greenhouse_token:
            rows = scrape_greenhouse_board(
                greenhouse_company or "Greenhouse",
                greenhouse_token,
                timeout_s=timeout,
                sleep_s=sleep,
                cache_dir=CACHE_DIR if cache else None,
                cache_ttl_s=cache_ttl,
            )
            fetched_at = datetime.now().isoformat(timespec="seconds")
            for r in rows:
                r["fetched_at"] = fetched_at
            _append_raw(rows)
            print(f"Greenhouse: appended {len(rows)} rows.")

        if indeed_url:
            rows = scrape_indeed_search(
                company_hint=indeed_company or "Indeed",
                search_url=indeed_url,
                timeout_s=timeout,
                sleep_s=sleep,
                cache_dir=CACHE_DIR if cache else None,
                cache_ttl_s=cache_ttl,
            )
            fetched_at = datetime.now().isoformat(timespec="seconds")
            for r in rows:
                r["fetched_at"] = fetched_at
            _append_raw(rows)
            print(f"Indeed: appended {len(rows)} rows.")

        report = normalize_raw_to_normalized(RAW_PATH, JOBS_PATH)
        print("Normalize report:")
        for k, v in report.items():
            print(f"{k}: {v}")

        if once:
            break

        time.sleep(max(interval, 1))


@app.command("prepare-resume")
def prepare_resume(job_id: str, prompt_version: str = "v1") -> None:
    """Build a resume prompt and write a draft file for a job."""
    job = _find_job(job_id)
    if not job:
        print(f"Job not found: {job_id}")
        raise typer.Exit(code=1)

    job_text = "\n".join(
        [
            f"Company: {job.get('company','')}",
            f"Title: {job.get('title','')}",
            f"Location: {job.get('location','')}",
            f"URL: {job.get('url','')}",
            f"Description: {job.get('description','')}",
        ]
    )

    prompt_path = PROMPTS_DIR / f"resume_prompt_{prompt_version}.txt"
    bundle = build_prompt(job_text, prompt_path, EVIDENCE_DIR)

    out_path = RESUMES_DIR / f"{job_id}_{prompt_version}.txt"
    header = f"Resume draft for {job_id}"
    write_draft(out_path, header, bundle)
    print(f"Wrote resume draft to {out_path}")


@app.command("prepare-cover")
def prepare_cover(job_id: str, prompt_version: str = "v1") -> None:
    """Build a cover prompt and write a draft file for a job."""
    job = _find_job(job_id)
    if not job:
        print(f"Job not found: {job_id}")
        raise typer.Exit(code=1)

    job_text = "\n".join(
        [
            f"Company: {job.get('company','')}",
            f"Title: {job.get('title','')}",
            f"Location: {job.get('location','')}",
            f"URL: {job.get('url','')}",
            f"Description: {job.get('description','')}",
        ]
    )

    prompt_path = PROMPTS_DIR / f"cover_prompt_{prompt_version}.txt"
    bundle = build_prompt(job_text, prompt_path, EVIDENCE_DIR)

    out_path = COVERS_DIR / f"{job_id}_{prompt_version}.txt"
    header = f"Cover draft for {job_id}"
    write_draft(out_path, header, bundle)
    print(f"Wrote cover draft to {out_path}")


@app.command("judge")
def judge(job_id: str, prompt_version: str = "v1") -> None:
    """Create a judge prompt scaffold for a job."""
    job = _find_job(job_id)
    if not job:
        print(f"Job not found: {job_id}")
        raise typer.Exit(code=1)

    resume_path = RESUMES_DIR / f"{job_id}_{prompt_version}.txt"
    cover_path = COVERS_DIR / f"{job_id}_{prompt_version}.txt"

    job_text = "\n".join(
        [
            f"Company: {job.get('company','')}",
            f"Title: {job.get('title','')}",
            f"Location: {job.get('location','')}",
            f"URL: {job.get('url','')}",
            f"Description: {job.get('description','')}",
        ]
    )

    prompt_path = PROMPTS_DIR / f"judge_prompt_{prompt_version}.txt"
    template = prompt_path.read_text(encoding="utf-8")
    resume_text = resume_path.read_text(encoding="utf-8") if resume_path.exists() else ""
    cover_text = cover_path.read_text(encoding="utf-8") if cover_path.exists() else ""
    prompt = (
        template.replace("{JOB_POSTING}", job_text)
        .replace("{RESUME_DRAFT}", resume_text)
        .replace("{COVER_DRAFT}", cover_text)
    )

    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = LOGS_DIR / f"judge_{job_id}_{prompt_version}.txt"
    out_path.write_text(prompt, encoding="utf-8")
    print(f"Wrote judge prompt to {out_path}")

@app.command()
def stats() -> None:
    """Show counts by job status."""
    rows = _read_jobs()
    counts: Dict[str, int] = {}

    for r in rows:
        status = r.get("status", "unknown")
        counts[status] = counts.get(status, 0) + 1

    print("Agent0 Job Stats")
    for k in sorted(counts.keys()):
        print(f"{k}: {counts[k]}")
    print(f"Total jobs: {len(rows)}")

# IMPORTANT: do not name this function "list" (shadows built-in list)
@app.command("list")
def list_jobs(status: str = "new") -> None:
    """List jobs by status."""
    rows = [r for r in _read_jobs() if r.get("status") == status]

    for r in rows:
        print(
            f"{r.get('job_id','')} | "
            f"{r.get('company','')} | "
            f"{r.get('title','')} | "
            f"{r.get('location','')}"
        )

    print(f"Showing {len(rows)} rows")


@app.command("list-jobs")
def list_jobs_view(status: str = "new", limit: int = 20) -> None:
    """List normalized jobs by status."""
    rows = [r for r in _read_jobs() if r.get("status") == status][: max(limit, 0)]
    for r in rows:
        print(
            f"{r.get('job_id','')} | "
            f"{r.get('company','')} | "
            f"{r.get('title','')} | "
            f"{r.get('location','')} | "
            f"{r.get('status','')}"
        )
    print(f"Showing {len(rows)} rows")

@app.command("add-dummy")
def add_dummy(count: int = 3, force: bool = False) -> None:
    """Add deterministic dummy jobs for testing."""
    now = datetime.now()
    ts = int(now.timestamp())
    created_at = now.isoformat(timespec="seconds")

    existing = _existing_job_ids() if not force else set()
    rows: List[Dict[str, str]] = []

    for i in range(count):
        job_id = f"dummy-{ts}-{i}"
        if job_id in existing and not force:
            continue

        rows.append({
            "job_id": job_id,
            "company": "TestCo",
            "title": "Backend Engineer",
            "location": "Remote (CA)",
            "source": "dummy",
            "url": f"https://example.com/{job_id}",
            "description": "Dummy job for pipeline testing.",
            "detected_role": "backend",
            "confidence_score": "0.99",
            "status": "new",
            "created_at": created_at,
        })

    if not rows:
        print("No new dummy jobs added (deduped). Use --force to append.")
        return

    _append_jobs(rows)
    print(f"Added {len(rows)} dummy jobs to {JOBS_PATH}")

@app.command()
def view(job_id: str, full: bool = False) -> None:
    """View a single job by job_id."""
    for r in _read_jobs():
        if r.get("job_id") == job_id:
            for k in [
                "job_id",
                "company",
                "title",
                "location",
                "source",
                "status",
                "created_at",
                "url",
            ]:
                print(f"{k}: {r.get(k, '')}")

            print("\nDescription:")
            desc = r.get("description", "")
            print(desc if full else desc[:600])
            return

    print(f"Job not found: {job_id}")

# -----------------------

if __name__ == "__main__":
    app()
