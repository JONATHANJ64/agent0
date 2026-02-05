# Agent 0 Technical Design Document

## Objective

Build **Agent 0**, a local, agentic system that:

- Continuously discovers relevant job postings
- Structures and tracks them locally
- Generates tailored resumes and cover letters using evidence-based RAG
- Automates or assists application submission
- Minimizes human time per application to **5–10 minutes**
- Runs **locally**, **cheap/free**, privacy-first

Primary user: **Jonathan (single-user system)**  
Secondary goal: extensible to multi-user later

---

## Architecture

```
[ Job Sources ]
      ↓
[ Scraper / Fetchers ]
      ↓
[ Normalizer ]
      ↓
[ Local Data Store ]
      ↓
[ Agent 0 Orchestrator ]
      ↓
 ┌───────────────┬────────────────┬─────────────────┐
 │ Resume Engine │ Cover Engine   │ Apply / Notify  │
 └───────────────┴────────────────┴─────────────────┘
      ↓
[ Final LLM Judge ]
      ↓
[ Human Review / Action ]
```

---

## Phases (1–4)

### Phase 1 — Foundation

- Repo structure
- CSV schemas
- Evidence bank
- CLI viewer

### Phase 2 — Scraping

- One source first (Indeed)
- Normalize pipeline
- Rate limiting

### Phase 3 — LLM Integration

- Resume generation
- Cover generation
- Judge

### Phase 4 — Notifications + Review Loop

---

## Success Criteria

- Applications/day
- Human time/application
- Interview callbacks
- Resume reuse ratio
