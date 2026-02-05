# Agent0

## Phase 2.1 (Step 1) - Greenhouse JSONL fetch

Fetch and parse a Greenhouse board into `data/` as JSONL:

```bash
python scripts/fetch_greenhouse_jsonl.py --company Stripe --token stripe --out data/greenhouse_stripe.jsonl
```

Or with Typer CLI:

```bash
python -m src.agent0.cli ingest-greenhouse-jsonl Stripe stripe --out data/greenhouse_jobs.jsonl
```

Run tests:

```bash
python -m unittest discover -s tests -p "test_*.py"
```

## Phase 2.2 - Local CSV ingestion (delta-based)

`data/jobs_normalized.csv` schema:

- `job_id, company, title, location, source, url, description, detected_role, confidence_score, status, created_at`

`job_id` strategy:

- Prefer hashing `url` when available (most stable identifier from boards)
- Fallback to hash of `company + title + location`

Ingest scraped JSONL into normalized CSV:

```bash
python -m src.agent0.cli ingest-jsonl-to-csv data/greenhouse_stripe.jsonl --source greenhouse --company Stripe
```

List new jobs:

```bash
python -m src.agent0.cli list-jobs --status new --limit 20
```
