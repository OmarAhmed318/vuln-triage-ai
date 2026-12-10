# Demo Guide — AI Vulnerability Management Assistant

Use this as your script for a live demo or to sanity-check that everything is wired up correctly. All example inputs below have been tested against the actual pipeline and are known to produce good, illustrative output.

---

## Before you start (pre-flight checklist)

1. **Kaggle notebook is running**, and you've executed all cells through the FastAPI + ngrok startup cell.
2. **Copy the current ngrok URL** printed by that cell (it looks like `https://xxxxx.ngrok-free.dev`) — this changes every time the notebook session restarts, so always grab a fresh one before demoing.
3. In the app sidebar, **paste that URL** into the "Kaggle API URL" field, enter your `VULN_API_KEY`, and click **Test Connection**. You should see a green "Connected" confirmation before doing anything else. If it fails, the most common cause is a stale URL — go back to Kaggle and confirm the server cell is still running.

---

## Part 1 — Assess tab

### What to type
In the "Free text" field, enter:

```
Apache Struts remote code execution
```

### What you should see
- CVE ID: `CVE-2005-3745` (or a closely related Struts CVE — retrieval is semantic, so the exact match can vary slightly run to run)
- A severity chip (high or medium)
- An exploitability summary referencing an EPSS score/percentile
- Affected component: Apache Struts
- 2-3 remediation steps

### Other good test queries
| Query | What it demonstrates |
|---|---|
| `SQL injection in stored procedures` | Retrieval finds a different vulnerability class (CVE-2002-0645) |
| `CVE-2018-3721` | Direct CVE ID lookup (lodash prototype pollution) |
| `cross-site scripting in a JQuery plugin` | Shows RAG matching on meaning, not exact keywords |

If you loaded `cves_with_epss.csv` locally, you can also switch to **"Pick from dataset"** and select any CVE from the dropdown instead of typing — useful for a live demo since you can visibly show the real CVE list you built.

---

## Part 2 — Prioritize tab

This is the tab that best demonstrates the actual point of the project (EPSS-aware reasoning, not just CVSS sorting), so it's worth leading with this one if you only have time to show one thing.

### What to type
Switch to **"Type CVE IDs"** and paste exactly these five:

```
CVE-1999-0319
CVE-2015-1775
CVE-2000-0764
CVE-2007-5712
CVE-2011-2087
```

### Why this set is a good demo
- `CVE-1999-0319` has the **highest CVSS** (7.2) in the group, but a **low EPSS** (0.004, ~32nd percentile) — theoretically severe, but not actually being exploited much in practice.
- `CVE-2015-1775` has a **lower CVSS** (5.5) but the **highest EPSS** (0.03, ~86th percentile) — less theoretically severe, but meaningfully more likely to be exploited in the wild.

A naive CVSS-only sort would rank CVE-1999-0319 first. **This is the exact scenario the assistant is built to catch** — the reasoning should explicitly call out that EPSS disagrees with CVSS for this pair, and factor that into the ranking. This is your strongest single piece of evidence that the tool adds real value over a spreadsheet sort.

### What you should see
- All 5 CVE IDs present in the ranked list (none dropped)
- Reasoning text that explicitly compares at least two CVEs where CVSS and EPSS disagree
- A visible tension between the two lodash/Apache Struts CVEs vs the SSRF/DoS ones

---

## Talking points while demoing (for your presentation)

- "This assistant doesn't just sort by CVSS — it reasons over CVSS **and** EPSS together, the same way a security analyst manually cross-references NVD and FIRST.org today, except automatically."
- "Every response is validated against a Pydantic schema — the model can't return malformed or incomplete data, it either matches the schema or the app tells you clearly that it didn't."
- "The underlying model was fine-tuned specifically to make structured output more reliable — we measured a 66.7% → 100% improvement in valid-output rate on a held-out test set before and after fine-tuning."

---

## Troubleshooting during a live demo

| Symptom | Likely cause | Fix |
|---|---|---|
| "Unreachable" on Test Connection | Kaggle session ended, or URL is stale | Go to Kaggle, confirm the server cell output is still live, copy the current URL again |
| Request hangs for a long time (>60s) | Normal — cold-start generation can take 15-30s per request; if it's much longer, the Kaggle GPU may be under load | Wait, or check Kaggle notebook for errors in the server logs |
| `401 Client Error: Unauthorized` | API key in the sidebar doesn't match the `VULN_API_KEY` Kaggle secret | Re-enter the key exactly as saved in Kaggle Secrets |
| "Model output didn't match the expected schema" | Rare, but can happen — the raw output expander shows exactly what the model returned so you can inspect why parsing failed | This is actually good to show live if it happens — it demonstrates the schema validation working as a safety net, not silently returning bad data |
| CVE picker dropdown missing | `cves_with_epss.csv` isn't in the same folder as `app.py` | Make sure you run `streamlit run app.py` from the repo root, where the CSV lives |
