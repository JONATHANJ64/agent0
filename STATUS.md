# Status vs DESIGN.md Phases

**Done**
- No phases fully complete yet.

**In Progress**
- Phase 1 — Foundation: Repo structure exists (`data/`, `evidence/`, `resumes/`, `cover_letters/`, `logs/`), CSV schema helpers in `src/agent0/storage/jobs_csv.py`, and a basic CLI viewer in `src/agent0/cli.py`. Evidence bank files exist but are still placeholder content.
- Phase 2 — Scraping: Greenhouse and generic company-page scrapers exist in `src/agent0/scrapers/`, plus ingest/normalize pipeline in `src/agent0/pipeline/ingest.py` and `src/agent0/normalizer.py`. Missing Indeed source, explicit cadence, robust rate limiting/caching, and pre-LLM filtering per design doc.

**Not Started**
- Phase 3 — LLM Integration: No prompt files or resume/cover/judge generation pipeline yet.
- Phase 4 — Notifications + Review Loop: No notification channel or review workflow yet.

---

## Next 5 PR-Sized Steps (with verification commands)

1. Add a CLI `init-data` command that creates all CSVs with headers (`jobs_raw.csv`, `jobs_normalized.csv`, `applications.csv`, `followups.csv`, `status_history.csv`).
   - Verify: `python -m src.agent0.cli init-data && for f in data/*.csv; do head -n 1 "$f"; done`

2. Implement pre-LLM filtering in `normalize_raw_to_normalized` for location, role keywords, and experience level as defined in DESIGN.md.
   - Verify: `pytest -q tests/test_normalizer_filters.py`

3. Stop dropping raw rows without `job_id` by computing a deterministic id from company + title + location when missing.
   - Verify: `pytest -q tests/test_ingest_pipeline.py -k job_id`

4. Add CLI options for basic throttling on scrapers (`--sleep` and `--timeout`) and pass through to Greenhouse and company-page fetchers.
   - Verify: `python -m src.agent0.cli ingest-greenhouse --help | rg -n "sleep|timeout"`

5. Create versioned prompt files in `prompts/` (`resume_prompt_v1.txt`, `cover_prompt_v1.txt`, `judge_prompt_v1.txt`) as Phase 3 scaffolding.
   - Verify: `ls prompts && rg -n "prompt" prompts/*.txt`
