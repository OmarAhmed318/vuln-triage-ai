import os

import streamlit as st
import pandas as pd
from kaggle_client import KaggleClient

st.set_page_config(page_title="Vuln Triage — AI Vulnerability Assistant", layout="wide", page_icon="🛰️")

# ----------------------------------------------------------------------------
# Design system: dark security-console aesthetic.
# Monospace for data (CVE IDs, scores) to read like terminal/SOC tooling,
# a cool signal-blue accent for interactive chrome (kept separate from the
# semantic severity colors so the two never compete), warm amber reserved
# only for "critical" so it still means something when it appears.
# ----------------------------------------------------------------------------
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;700&family=Inter:wght@400;500;600;700&display=swap');

:root {
    --bg: #0B0E14;
    --surface: #131826;
    --surface-2: #1A2133;
    --border: #262E42;
    --text: #E6E9F2;
    --text-dim: #8B93A8;
    --accent: #5EC6EA;
    --accent-dim: #2F5A6B;
    --critical: #F5484D;
    --high: #F5A623;
    --medium: #E3D444;
    --low: #4ADE80;
}

.stApp { background-color: var(--bg); }
body, .stMarkdown, p, span, label, div { font-family: 'Inter', sans-serif; color: var(--text); }
code, .mono { font-family: 'JetBrains Mono', monospace; }

h1 { font-family: 'JetBrains Mono', monospace; font-weight: 700; letter-spacing: -0.5px; }
h1::before { content: "// "; color: var(--accent); }

h2, h3 { font-family: 'Inter', sans-serif; font-weight: 600; }

/* Sidebar */
section[data-testid="stSidebar"] { background-color: var(--surface); border-right: 1px solid var(--border); }

/* Buttons */
.stButton>button {
    background-color: var(--accent-dim);
    color: var(--accent);
    border: 1px solid var(--accent);
    border-radius: 4px;
    font-family: 'JetBrains Mono', monospace;
    font-weight: 500;
    letter-spacing: 0.3px;
}
.stButton>button:hover { background-color: var(--accent); color: var(--bg); }

/* Tabs */
button[data-baseweb="tab"] { font-family: 'JetBrains Mono', monospace; font-size: 0.9rem; }

/* Text inputs */
input, textarea { font-family: 'JetBrains Mono', monospace !important; }

/* Divider look */
hr { border-color: var(--border); }

.severity-chip {
    display: inline-block;
    font-family: 'JetBrains Mono', monospace;
    font-weight: 700;
    font-size: 0.8rem;
    letter-spacing: 1px;
    padding: 3px 10px;
    border-radius: 3px;
    text-transform: uppercase;
}
.sev-critical { background: rgba(245,72,77,0.15); color: var(--critical); border: 1px solid var(--critical); }
.sev-high { background: rgba(245,166,35,0.15); color: var(--high); border: 1px solid var(--high); }
.sev-medium { background: rgba(227,212,68,0.15); color: var(--medium); border: 1px solid var(--medium); }
.sev-low { background: rgba(74,222,128,0.15); color: var(--low); border: 1px solid var(--low); }

.result-card {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 6px;
    padding: 20px 24px;
    margin-top: 12px;
}
.cve-id { font-family: 'JetBrains Mono', monospace; font-size: 1.4rem; font-weight: 700; }

.rank-row {
    font-family: 'JetBrains Mono', monospace;
    background: var(--surface);
    border: 1px solid var(--border);
    border-left: 3px solid var(--accent);
    border-radius: 4px;
    padding: 10px 16px;
    margin-bottom: 6px;
}
.rank-index { color: var(--accent); font-weight: 700; margin-right: 10px; }

.section-label {
    font-family: 'JetBrains Mono', monospace;
    color: var(--text-dim);
    font-size: 0.75rem;
    letter-spacing: 1.5px;
    text-transform: uppercase;
    margin-bottom: 4px;
}
</style>
""", unsafe_allow_html=True)

SEVERITY_CLASS = {"critical": "sev-critical", "high": "sev-high", "medium": "sev-medium", "low": "sev-low"}

st.markdown("# vuln-triage")
st.markdown(
    '<p style="color:#8B93A8; margin-top:-12px;">RAG + fine-tuned LLM, reasoning over CVSS and EPSS together — '
    'so backlog triage isn\'t just a CVSS sort.</p>',
    unsafe_allow_html=True,
)


@st.cache_data
def load_cve_dataset():
    try:
        return pd.read_csv("cves_with_epss.csv")
    except FileNotFoundError:
        return None


df_cves = load_cve_dataset()

# ---------------- Sidebar ----------------
with st.sidebar:
    st.markdown('<p class="section-label">Connection</p>', unsafe_allow_html=True)
    kaggle_url = st.text_input(
        "Kaggle API URL (ngrok)",
        value=os.environ.get("VULN_API_URL", ""),
        placeholder="https://your-subdomain.ngrok-free.dev",
        help="Paste the ngrok URL printed by the Kaggle notebook.",
        label_visibility="collapsed",
    )
    api_key = st.text_input(
        "API key",
        value=os.environ.get("VULN_API_KEY", ""),
        type="password",
        placeholder="API key (VULN_API_KEY secret)",
        label_visibility="collapsed",
    )
    if not kaggle_url or not api_key:
        st.info("Enter the API URL and key to connect.")
        st.stop()
    client = KaggleClient(kaggle_url, api_key)

    if st.button("Test connection", use_container_width=True):
        with st.spinner("Checking..."):
            if client.health_check():
                st.success("Connected")
            else:
                st.error("Unreachable — check the URL, or confirm the Kaggle notebook is running.")

    st.markdown("---")
    st.markdown('<p class="section-label">Dataset</p>', unsafe_allow_html=True)
    if df_cves is not None:
        st.markdown(f'<span class="mono">{len(df_cves)} CVEs loaded locally</span>', unsafe_allow_html=True)
    else:
        st.markdown('<span style="color:#F5A623;">cves_with_epss.csv not found — manual entry only</span>', unsafe_allow_html=True)

tab1, tab2 = st.tabs(["ASSESS", "PRIORITIZE"])

# ---------------- Tab 1: Assess ----------------
with tab1:
    st.markdown('<p class="section-label">Target</p>', unsafe_allow_html=True)

    mode_options = ["Free text", "Pick from dataset"] if df_cves is not None else ["Free text"]
    input_mode = st.radio("Input mode", mode_options, horizontal=True, label_visibility="collapsed")

    query = None
    if input_mode == "Free text":
        query = st.text_input("Query", placeholder="e.g. Apache Struts remote code execution", label_visibility="collapsed")
    else:
        options = df_cves["cve_id"] + "  —  " + df_cves["description"].str.slice(0, 70) + "..."
        selected = st.selectbox("Select a CVE", options, label_visibility="collapsed")
        query = selected.split("  —  ")[0]

    if st.button("Run assessment", type="primary"):
        if not query:
            st.warning("Enter or select a vulnerability first.")
        else:
            with st.spinner("Retrieving CVE context and generating assessment..."):
                try:
                    result = client.assess_vulnerability(query)
                except Exception as e:
                    st.error(f"Request failed — {e}")
                    result = None

            if result is not None:
                if result.get("success"):
                    data = result["result"]
                    sev = data["severity"].lower()
                    chip_class = SEVERITY_CLASS.get(sev, "sev-medium")

                    st.markdown(f"""
                    <div class="result-card">
                        <span class="cve-id">{data['cve_id']}</span>
                        &nbsp;&nbsp;<span class="severity-chip {chip_class}">{sev}</span>
                        <div style="margin-top:16px;">
                            <p class="section-label">Affected component</p>
                            <p>{data['affected_component']}</p>
                        </div>
                        <div style="margin-top:12px;">
                            <p class="section-label">Exploitability</p>
                            <p>{data['exploitability_summary']}</p>
                        </div>
                        <div style="margin-top:12px;">
                            <p class="section-label">Business risk</p>
                            <p>{data['business_risk_summary']}</p>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)

                    st.markdown('<p class="section-label" style="margin-top:20px;">Remediation</p>', unsafe_allow_html=True)
                    for step in data["remediation_steps"]:
                        st.markdown(f"- {step}")

                    with st.expander("Raw JSON"):
                        st.json(data)
                else:
                    st.error(f"Model output didn't match the expected schema: {result.get('error')}")
                    with st.expander("Raw model output"):
                        st.code(result.get("raw_output", "N/A"))

# ---------------- Tab 2: Prioritize ----------------
with tab2:
    st.markdown('<p class="section-label">Candidates (pick or enter at least 2)</p>', unsafe_allow_html=True)

    mode_options2 = ["Type CVE IDs", "Pick from dataset"] if df_cves is not None else ["Type CVE IDs"]
    input_mode2 = st.radio("Rank input mode", mode_options2, horizontal=True, label_visibility="collapsed", key="rank_mode")

    cve_list = []
    if input_mode2 == "Type CVE IDs":
        cve_ids_input = st.text_area("CVE IDs", placeholder="CVE-2021-44228\nCVE-2018-3721\n...", label_visibility="collapsed")
        cve_list = [c.strip() for c in cve_ids_input.split("\n") if c.strip()]
    else:
        options = df_cves["cve_id"] + "  —  " + df_cves["description"].str.slice(0, 55) + "..."
        selected_multi = st.multiselect("Select CVEs", options, label_visibility="collapsed")
        cve_list = [s.split("  —  ")[0] for s in selected_multi]

    if st.button("Run prioritization", type="primary"):
        if len(cve_list) < 2:
            st.warning("Select or enter at least 2 CVE IDs to compare.")
        else:
            if df_cves is not None:
                known_ids = set(df_cves["cve_id"])
                unknown = [c for c in cve_list if c not in known_ids]
                if unknown:
                    st.info(f"Not in local dataset, will be skipped: {', '.join(unknown)}")

            with st.spinner("Weighing CVSS against EPSS across all candidates..."):
                try:
                    result = client.rank_vulnerabilities(cve_list)
                except Exception as e:
                    st.error(f"Request failed — {e}")
                    result = None

            if result is not None:
                if result.get("success"):
                    data = result["result"]
                    st.markdown('<p class="section-label" style="margin-top:16px;">Priority order — highest first</p>', unsafe_allow_html=True)
                    for i, cve_id in enumerate(data["ranked_cve_ids"], 1):
                        st.markdown(f'<div class="rank-row"><span class="rank-index">{i:02d}</span>{cve_id}</div>', unsafe_allow_html=True)

                    st.markdown('<p class="section-label" style="margin-top:20px;">Reasoning</p>', unsafe_allow_html=True)
                    st.write(data["reasoning"])

                    with st.expander("Raw JSON"):
                        st.json(data)
                else:
                    st.error(f"Failed: {result.get('error')}")