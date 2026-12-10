# AI Vulnerability Management Assistant

An AI assistant that ingests CVE data and dependency-scan-style queries, then helps security teams **understand, prioritize, and remediate** vulnerabilities — combining CVSS severity with real-world exploitation likelihood (EPSS) instead of relying on severity scores alone.

![vuln-triage Streamlit dashboard](docs/app.png)

Built as a final project covering: Transformers, RAG, LangChain, Chains, Output Parsers, Quantization, Fine-Tuning, Ngrok, and Streamlit — plus **EPSS integration** as the required "beyond the labs" addition.

---

## Problem

Security teams routinely face large backlogs of flagged vulnerabilities and typically triage them by CVSS score alone. CVSS measures theoretical severity, not the likelihood a vulnerability is actually being exploited in the wild — so teams often over-invest in low-risk-but-high-CVSS issues while under-prioritizing lower-CVSS vulnerabilities that are being actively exploited. This assistant reasons over **both signals together**, and produces structured, consistent, exportable output rather than free-text summaries.

---

## Architecture

```
┌─────────────────────┐        ┌──────────────────────────────────────┐
│   VS Code / Local    │        │              Kaggle (GPU)             │
│                      │        │                                        │
│  Streamlit UI  ──────┼──HTTP──┼──▶ FastAPI server                       │
│  (app.py)            │  via   │      │                                 │
│                      │  ngrok │      ▼                                 │
│  KaggleClient        │        │  RAG retrieval (Chroma vector store)   │
│  (kaggle_client.py)  │◀───────┼──  → Fine-tuned Mistral-7B (4-bit,      │
│                      │  JSON  │     LoRA adapter)                      │
│                      │        │      → Pydantic-validated JSON output  │
└─────────────────────┘        └──────────────────────────────────────┘
```

**Why this split:** Kaggle provides free GPU access for model inference and fine-tuning; the local/VS Code side only needs to make HTTP calls, so it stays lightweight (no PyTorch/transformers required locally).

---

## Topics covered

| Topic | Where it's used |
|---|---|
| **Transformers** | Base LLM (Mistral-7B-Instruct) for reasoning and generation |
| **RAG** | CVE descriptions embedded (MiniLM) and stored in a Chroma vector store; retrieved at query time to ground responses in real CVE data |
| **LangChain** | Orchestration of prompts, retrieval, and output parsing |
| **Chains** | (1) Summarize/assess a single vulnerability, (2) rank multiple vulnerabilities by priority |
| **Output Parser** | `PydanticOutputParser` enforces a strict schema (`VulnAssessment`, `PriorityRanking`) instead of free text |
| **Quantization** | Model loaded in 4-bit (NF4, double quantization) via `bitsandbytes` — ~4GB footprint for a 7B model, fits comfortably on a T4 |
| **Fine-Tuning** | LoRA adapter (r=16, targeting attention projections) trained on 283 examples to improve structured-output reliability |
| **Ngrok** | Tunnels the Kaggle-hosted FastAPI server to a public URL the local app can call |
| **Streamlit** | Two-tab dashboard: single-vulnerability assessment, and multi-CVE priority ranking |

**New topic beyond the labs — EPSS (Exploit Prediction Scoring System):** a free public API (FIRST.org) giving the probability a CVE will be exploited in the wild within 30 days. Not covered in the course. This is what lets the "priority ranking" chain reason over multiple signals instead of just sorting by CVSS.

---

## Data

- **Source:** NVD (National Vulnerability Database) REST API, queried across 16 keywords spanning multiple vulnerability classes (XSS, RCE, SQLi, deserialization, path traversal, SSRF, auth bypass, buffer overflow, and specific packages like lodash, log4j, struts).
- **Size:** 315 deduplicated CVE records.
- **Enrichment:** EPSS score + percentile merged in for all 315 records (100% match rate).

---

## Fine-tuning results

A baseline evaluation (15 held-out CVEs, base model, no fine-tuning) showed a **66.7% success rate** for producing valid, schema-conformant structured output. The two dominant failure modes were:
1. The model wrapping output in a `"properties"` key (mimicking the JSON-Schema example shown in the prompt) instead of matching the flat target schema.
2. Invalid enum values (e.g. `"severity": "unknown"` instead of one of `critical/high/medium/low`).

After LoRA fine-tuning (3 epochs, 283 training examples, r=16 adapter, ~0.19% of parameters trainable), the same 15-CVE evaluation reached **100% success rate**.

**Limitation (noted honestly):** the evaluation set was drawn from the same distribution as the fine-tuning data, not a fully independent holdout — a larger, disjoint test set would strengthen this claim further. Also, remediation-step outputs are still somewhat templated, a direct result of how the fine-tuning targets were constructed; richer, more varied training targets would likely produce more CVE-specific remediation guidance.

A separate, real bug was also found and fixed during testing: the model occasionally produced two adjacent quoted strings in JSON (`"text1" "text2"`, invalid JSON syntax) inside long `reasoning`/`summary` fields. A regex-based repair step was added to the parsing pipeline to merge these before validation, rather than silently failing.

---

## Project structure

```
vuln-triage-ai/
├── app.py                          # Streamlit UI (assess + prioritize tabs)
├── kaggle_client.py                # HTTP client for the Kaggle/ngrok API
├── cves_with_epss.csv              # 315 NVD CVEs enriched with EPSS
├── requirements.txt                # streamlit, requests, pydantic, pandas
├── DEMO.md                         # tested demo script
└── notebooks/
    └── vuln_triage_kaggle.ipynb    # data pipeline, RAG, quantization,
                                    # fine-tuning, evaluation, FastAPI + ngrok server
```

---

## Running it

**1. Kaggle (GPU side):**
- Import `notebooks/vuln_triage_kaggle.ipynb`, enable a GPU T4 and Internet.
- Under **Add-ons > Secrets**, add and attach `NGROK_AUTH_TOKEN` (your ngrok token) and `VULN_API_KEY` (any long random string).
- Run the notebook top to bottom (data fetch → RAG → model load → fine-tune → FastAPI + ngrok cells). To skip training, set `USE_SAVED_ADAPTER = True` and attach a previously saved adapter as a dataset.
- Copy the printed ngrok URL.

**2. Local / VS Code:**
```bash
git clone https://github.com/OmarAhmed318/vuln-triage-ai.git
cd vuln-triage-ai
pip install -r requirements.txt
streamlit run app.py
```
- Paste the ngrok URL and your `VULN_API_KEY` into the sidebar (or set `VULN_API_URL` / `VULN_API_KEY` as environment variables) and click **Test Connection**.
- Use the **Assess** tab for a single CVE/query, or the **Prioritize** tab with a list of CVE IDs.

**Note:** the Kaggle notebook must stay running for the app to work — the ngrok tunnel dies when the session ends.

---

## API endpoints (FastAPI, served from Kaggle)

| Endpoint | Method | Auth | Purpose |
|---|---|---|---|
| `/health` | GET | none | Confirms the server is reachable |
| `/assess` | POST | Bearer key | `{"query": "..."}` → structured `VulnAssessment` JSON |
| `/rank` | POST | Bearer key | `{"cve_ids": [...]}` → structured `PriorityRanking` JSON |

**Security:** the model-serving endpoints require `Authorization: Bearer <VULN_API_KEY>`, checked in constant time (`secrets.compare_digest`), so a leaked ngrok URL alone can't be used to run the model. The ngrok token and API key live in Kaggle Secrets and are never committed.

---

## Future work

- Expand fine-tuning data to include priority-ranking examples directly (currently only the single-CVE assessment task was fine-tuned; ranking relies on prompt engineering alone).
- Evaluate on a larger, fully independent holdout set of CVEs.
- Add dependency-scan file upload (`pip-audit` / `npm audit` JSON) as a direct input format, rather than manual CVE ID entry.
- Host the model on a persistent endpoint instead of a Kaggle-session-dependent ngrok tunnel.

---

## License

[MIT](LICENSE)
