# Project Plan (Technical Design Document)

## 0. Objective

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

## 1. High-Level Architecture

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

## 2. Job Scraping & Aggregation

### 2.1 Sources

#### Tier 1 (Primary)

- LinkedIn
- Indeed
- Dice

#### Tier 2 (Company Career Pages)

- Amazon
- Google
- Meta
- Microsoft
- Apple
- Netflix
- Stripe
- Databricks
- Snowflake
- OpenAI (optional)
- Any company with:
  - Software / Infra / Platform roles
  - SoCal presence (SD ↔ LA)

### 2.2 Access Strategy

|Source|Method|Notes|
|---|---|---|
|LinkedIn|HTML scrape|No public API; rate-limited|
|Indeed|HTML scrape|Safer than LinkedIn|
|Dice|HTML scrape / RSS|Easier|
|Company sites|Direct HTML|Most reliable|

**Key constraint:**

- No official APIs → scraping required
- Must throttle + cache aggressively

### 2.3 Scraping Cadence

- **Every 5 minutes**
- Delta-based:
  - Only ingest new postings
  - Hash `(company + title + location)`

### 2.4 Filtering Criteria (Pre-LLM)

Hard filters before LLM touches anything:

- Location:
  - San Diego
  - Los Angeles
  - Hybrid / Remote (CA)
- Role keywords:
  - Software Engineer
  - Backend
  - Platform
  - Infrastructure
  - DevOps
  - Cloud
  - Data / Analytics
- Experience:
  - IC
  - Mid–Senior (L4–L5 equivalent)

---

## 3. Data Storage & Management

### 3.1 Storage Model

**Local-first, filesystem-based**

```
agent0/
 ├── data/
 │   ├── jobs_raw.csv
 │   ├── jobs_normalized.csv
 │   ├── applications.csv
 │   ├── followups.csv
 │   └── status_history.csv
 ├── evidence/
 │   ├── backend.md
 │   ├── infra.md
 │   ├── devops.md
 │   ├── data.md
 │   └── leadership.md
 ├── resumes/
 ├── cover_letters/
 └── logs/
```

### 3.2 CSV Schema (Core)

#### jobs_normalized.csv

|Field|Description|
|---|---|
|job_id|deterministic hash|
|company||
|title||
|location||
|source||
|url||
|description||
|detected_role||
|confidence_score||
|status|new / reviewed / applied / rejected|
|created_at||

#### applications.csv

|Field|
|---|
|job_id|
|resume_version|
|cover_version|
|applied_at|
|method|
|notes|

### 3.3 Why CSV (initially)

- Human-readable
- Git-trackable
- Easy CLI tooling
- Can upgrade to SQLite later with zero logic change

---

## 4. Agent 0 Core Orchestration

### 4.1 Agent Responsibilities

Agent 0 is **not a single prompt**. It is a **controller**.

Responsibilities:

1. Poll job sources
2. Normalize + score jobs
3. Decide pipeline eligibility
4. Trigger downstream tasks
5. Request human action when required

### 4.2 Implementation

- **Language:** Python
- **Pattern:** Task graph / pipeline
- **State:** CSV + filesystem
- **Execution:** Cron / loop

---

## 5. Resume & Cover Letter Automation

### 5.1 Evidence Bank (Critical)

Static, hand-curated files:

- backend.md
- infra.md
- devops.md
- data.md
- leadership.md

Each contains:

- Bullet-point evidence
- Metrics
- Technologies
- Keywords

This is **immutable input**.  
LLM never invents experience.

### 5.2 RAG Flow

1. Parse job description
2. Classify role type(s)
3. Retrieve relevant evidence chunks
4. Rewrite ONLY using retrieved evidence
5. Enforce ATS-safe formatting

### 5.3 Prompt Strategy

- **Prompts are versioned**
- Stored as files
- No dynamic mutation

Example:

```
resume_prompt_v1.txt
cover_prompt_v1.txt
judge_prompt_v1.txt
```

---

## 6. Application Submission

### 6.1 Automation Capability

|Scenario|Action|
|---|---|
|Simple form|Auto-submit|
|External ATS|Likely manual|
|LinkedIn Easy Apply|Partial automation|

Reality:

- **Human-in-the-loop is required**
- Automation assists, does not lie or bypass ToS

### 6.2 Human Review Flow

When manual action required:

- Agent 0 sends notification
- Includes:
  - Job link
  - Generated resume
  - Generated cover
  - Reason it passed pipeline

Target review time: **≤ 10 minutes**

---

## 7. Notification System

### 7.1 Initial Version (Free)

- Terminal output
- CLI dashboard
- Optional:
  - Email via SMTP
  - Push via Pushover / ntfy

### 7.2 Message Trigger Conditions

- “Ready for review”
- “Applied successfully”
- “Follow-up due”

---

## 8. Final LLM Judge (Quality Gate)

Purpose:

- Prevent garbage applications
- Ensure alignment + clarity

Judge evaluates:

- Resume-job alignment
- Keyword coverage
- Risk flags (overreach, mismatch)

Judge outputs:

- PASS
- PASS_WITH_NOTES
- REJECT

No auto-apply without PASS.

---

## 9. Models & Cost

### 9.1 Models (Free / Local)

Primary:

- LLaMA / Mistral class model (via Ollama)

Optional:

- Small classifier model for job tagging

### 9.2 Cost

- $0 infra
- $0 inference (local)
- Optional paid APIs later

---

## 10. Execution Phases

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

## 11. Success Metrics

- Applications/day
- Human time/application
- Interview callbacks
- Resume reuse ratio

---

## 12. Next Steps (Immediate)

1. Confirm **scraping legality tolerance**
2. Pick **first job source**
3. Lock **CSV schemas**
4. Define **evidence bank format**
5. Choose **local LLM runtime**

---

## 13. Completion Checklist (From Here)

- [ ] Confirm scraping legality tolerance
- [ ] Pick first job source
- [ ] Lock CSV schemas
- [ ] Define evidence bank format
- [ ] Choose local LLM runtime
- [ ] Phase 1 complete
- [ ] Phase 2 complete
- [ ] Phase 3 complete
- [ ] Phase 4 complete
