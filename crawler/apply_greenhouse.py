import asyncio, re
from pathlib import Path
from datetime import datetime
import psycopg
from playwright.async_api import async_playwright, TimeoutError as PWTimeout
from playwright._impl._errors import TargetClosedError
import os

from datetime import datetime

def _debug_dump(page, company: str, job_uid: str, tag: str):
    try:
        outdir = Path.home() / "application-automation" / "debug" / company / job_uid
        outdir.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d-%H%M%S")
        page.screenshot(path=str(outdir / f"{tag}__{ts}.png"), full_page=True)
        (outdir / f"{tag}__{ts}.html").write_text(page.content(), encoding="utf-8")
    except Exception:
        pass


DB = "postgresql://appauto:appauto@localhost:5432/appauto"
PACKETS = Path.home() / "application-automation" / "packets"

SLACK_BOT_TOKEN = os.getenv("SLACK_BOT_TOKEN", "")
SLACK_CHANNEL = os.getenv("SLACK_CHANNEL", "")

def notify_slack(text: str):
    if not SLACK_BOT_TOKEN or not SLACK_CHANNEL:
        return
    try:
        requests.post(
            "https://slack.com/api/chat.postMessage",
            headers={
                "Authorization": f"Bearer {SLACK_BOT_TOKEN}",
                "Content-Type": "application/json"
            },
            json={"channel": SLACK_CHANNEL, "text": text},
            timeout=10
        )
    except Exception:
        pass



HEADLESS = False
DRY_RUN = True          # <-- set False to actually submit
PAUSE_MS = 15000        # inspection time in dry-run

PROFILE = {
  "first_name": "Jonathan",
  "last_name": "Johnson",
  "email": "johnson.jonathan.work@gmail.com",
  "phone": "9512196379",
  "location": "Los Angeles, CA",
  "linkedin": "https://www.linkedin.com/in/jonathan-johnson-66bb90249/",
  "github": "https://github.com/JONATHANJ64",
  "portfolio": "https://jonathan-johnson-portfolio.vercel.app/",
}


def ensure_applications_table():
    with psycopg.connect(DB) as conn:
        with conn.cursor() as cur:
            cur.execute("""
              CREATE TABLE IF NOT EXISTS applications (
                id SERIAL PRIMARY KEY,
                job_uid TEXT NOT NULL REFERENCES jobs(job_uid) ON DELETE CASCADE,
                company TEXT NOT NULL,
                apply_url TEXT,
                status TEXT NOT NULL,
                notes TEXT,
                created_at TIMESTAMPTZ DEFAULT now(),
                updated_at TIMESTAMPTZ DEFAULT now(),
                UNIQUE(job_uid)
              );
              CREATE INDEX IF NOT EXISTS applications_status_idx ON applications(status);
            """)
        conn.commit()

def get_jobs(limit=3):
    rows = []
    with psycopg.connect(DB) as conn:
        with conn.cursor() as cur:
            cur.execute("""
              SELECT job_uid, company, apply_url, label
              FROM v_apply_queue_packet_ready
              LIMIT 200
            """)
            candidates = cur.fetchall()

    for job_uid, company, apply_url, label in candidates:
        company_dir = (company or "unknown").replace("/", "_")
        resume = PACKETS / company_dir / job_uid / "resume.docx"
        if resume.exists():
            rows.append((job_uid, company, apply_url, label))
        if len(rows) >= limit:
            break
    return rows


def already_applied(job_uid: str) -> bool:
    with psycopg.connect(DB) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM applications WHERE job_uid=%s AND status IN ('READY','SUBMITTED','NEEDS_MANUAL');", (job_uid,))
            return cur.fetchone() is not None

def log_status(job_uid, company, apply_url, status, notes=""):
    with psycopg.connect(DB) as conn:
        with conn.cursor() as cur:
            cur.execute("""
              INSERT INTO applications(job_uid, company, apply_url, status, notes, updated_at)
              VALUES (%s,%s,%s,%s,%s, now())
              ON CONFLICT (job_uid) DO UPDATE SET
                status=EXCLUDED.status,
                notes=EXCLUDED.notes,
                updated_at=now();
            """, (job_uid, company, apply_url, status, notes))
        conn.commit()

    notify_slack(f"[{status}] {company} {job_uid}\n{apply_url}\n{notes}")

    notify_slack(f"[{status}] {company} {job_uid}\n{apply_url}\n{notes}")

    notify_slack(f"[{status}] {company} {job_uid}\n{apply_url}\n{notes}")

async def fill_if_present(page, selector, value):
    loc = page.locator(selector)
    if await loc.count() == 0:
        return False
    try:
        await loc.first.fill(value)
        return True
    except Exception:
        return False

async def try_fill_common_fields(page):
    filled = 0
    # Common Greenhouse field names/ids
    filled += await fill_if_present(page, 'input[name*="first_name" i], input[id*="first_name" i]', PROFILE["first_name"])
    filled += await fill_if_present(page, 'input[name*="last_name" i], input[id*="last_name" i]', PROFILE["last_name"])
    filled += await fill_if_present(page, 'input[name="email"], input[id*="email" i]', PROFILE["email"])
    filled += await fill_if_present(page, 'input[name*="phone" i], input[id*="phone" i]', PROFILE["phone"])
    # URLs sometimes go in "website" fields
    await fill_if_present(page, 'input[name*="linkedin" i], input[id*="linkedin" i]', PROFILE["linkedin"])
    await fill_if_present(page, 'input[name*="github" i], input[id*="github" i]', PROFILE["github"])
    await fill_if_present(page, 'input[name*="portfolio" i], input[id*="portfolio" i], input[name*="website" i], input[id*="website" i]', PROFILE["portfolio"])
    return filled

async def upload_resume(page, resume_path: Path):
    file_inputs = page.locator('input[type="file"]')
    n = await file_inputs.count()
    if n == 0:
        return False
    for i in range(n):
        try:
            await file_inputs.nth(i).set_input_files(str(resume_path))
            return True
        except Exception:
            continue
    return False

async def click_submit(page):
    # Typical submit buttons
    btn = page.locator('button:has-text("Submit") , input[type="submit"], button:has-text("Apply")')
    if await btn.count() == 0:
        return False
    try:
        await btn.first.click()
        return True
    except Exception:
        return False

async def apply_one(job_uid, company, apply_url, label):
    company_dir = (company or "unknown").replace("/", "_")
    packet_dir = PACKETS / company_dir / job_uid
    resume = packet_dir / "resume.docx"

    if already_applied(job_uid):
        print(f"[SKIP] already applied/logged: {company} {job_uid}")
        return

    if not resume.exists():
        log_status(job_uid, company, apply_url, "FAILED", f"Missing resume: {resume}")
        print(f"[FAIL] missing resume: {resume}")
        return

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=HEADLESS)
        page = await browser.new_page()
        await page.goto(apply_url, wait_until="domcontentloaded")

        ok_up = await upload_resume(page, resume)
        if not ok_up:
            log_status(job_uid, company, apply_url, "NEEDS_MANUAL", "No file upload input found")
            print("[NEEDS_MANUAL] no upload input found")
            await browser.close()
            return

        await try_fill_common_fields(page)

        if label != 'MATCH':  # STRETCH (and anything else) stays dry-run
            log_status(job_uid, company, apply_url, "READY", f"{label}: {label}: Uploaded + attempted autofill (dry-run, not submitted)")
            print(f"[READY] {company} {job_uid} (dry-run) uploaded + autofill attempted")
            await page.wait_for_timeout(PAUSE_MS)
            await browser.close()
            return

        # submit mode (MATCH only)
        submitted = await click_submit(page)
        if not submitted:
            log_status(job_uid, company, apply_url, "NEEDS_MANUAL", "Could not find/click submit")
            print("[NEEDS_MANUAL] submit button not found")
            await browser.close()
            return

        # wait for confirmation-ish
        try:
            await page.wait_for_timeout(4000)
            body = (await page.content()).lower()
            if "thank you" in body or "application submitted" in body:
                log_status(job_uid, company, apply_url, "SUBMITTED", "Submitted successfully")
                print(f"[SUBMITTED] {company} {job_uid}")
            else:
                log_status(job_uid, company, apply_url, "NEEDS_MANUAL", "Submitted click attempted; verify confirmation")
                print(f"[NEEDS_MANUAL] clicked submit; verify confirmation for {company} {job_uid}")
        except PWTimeout:
            log_status(job_uid, company, apply_url, "NEEDS_MANUAL", "Timeout after submit; verify")
        finally:
            await browser.close()

async def main():
    ensure_applications_table()

    jobs = get_jobs(limit=1)
    for job_uid, company, apply_url, label in jobs:
        # Mode B: auto-submit for MATCH only
        await apply_one(job_uid, company, apply_url, label)

if __name__ == "__main__":
    asyncio.run(main())


SLACK_BOT_TOKEN = os.getenv("SLACK_BOT_TOKEN", "")
SLACK_CHANNEL = os.getenv("SLACK_CHANNEL", "")

def notify_slack(text: str):
    if not SLACK_BOT_TOKEN or not SLACK_CHANNEL:
        return
    try:
        requests.post(
            "https://slack.com/api/chat.postMessage",
            headers={
                "Authorization": f"Bearer {SLACK_BOT_TOKEN}",
                "Content-Type": "application/json"
            },
            json={
                "channel": SLACK_CHANNEL,
                "text": text
            },
            timeout=10
        )
    except Exception:
        pass

def save_debug_artifacts(page, job_uid: str, company: str, tag: str):
    try:
        outdir = Path.home() / "application-automation" / "debug" / company / job_uid
        outdir.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d-%H%M%S")
        page.screenshot(path=str(outdir / f"{tag}__{ts}.png"), full_page=True)
        (outdir / f"{tag}__{ts}.html").write_text(page.content(), encoding="utf-8")
    except Exception:
        pass
