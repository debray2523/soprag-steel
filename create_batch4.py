import os

base = r'D:\Consulting\projects\soprag-steel'

def write_file(relative_path, content):
    full_path = os.path.join(base, relative_path.replace('/', os.sep))
    os.makedirs(os.path.dirname(full_path), exist_ok=True)
    with open(full_path, 'w', encoding='utf-8') as f:
        f.write(content)
    print(f'Created: {relative_path}')

write_file('ui/app.py', '''import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st
from src.config import config, validate_config
from src.ingestion.sop_generator import SOPGenerator, STEEL_PLANT_SOP_TOPICS
from src.retrieval.soprag_retriever import SOPRAGRetriever

st.set_page_config(page_title="SOPRAG-Steel", page_icon="🏭", layout="wide", initial_sidebar_state="expanded")

st.markdown("""
<style>
.main-header{background:linear-gradient(135deg,#1a1a2e 0%,#16213e 50%,#0f3460 100%);padding:2rem;border-radius:10px;color:white;margin-bottom:2rem;}
.answer-box{background:#f8f9fa;border-left:4px solid #0f3460;padding:1.5rem;border-radius:0 8px 8px 0;white-space:pre-wrap;font-family:monospace;font-size:0.9rem;}
.expert-badge{display:inline-block;padding:2px 10px;border-radius:12px;font-size:12px;font-weight:bold;margin:2px;}
.entity-b{background:#e3f2fd;color:#1565c0;}
.causal-b{background:#fff3e0;color:#e65100;}
.flow-b{background:#e8f5e9;color:#2e7d32;}
</style>
""", unsafe_allow_html=True)

if "retriever" not in st.session_state:
    st.session_state.retriever = None
if "sops_loaded" not in st.session_state:
    st.session_state.sops_loaded = False
if "query_history" not in st.session_state:
    st.session_state.query_history = []

st.markdown("""
<div class="main-header">
<h1>🏭 SOPRAG-Steel</h1>
<h3>Graph-Expert RAG for Steel Plant Standard Operating Procedures</h3>
<p>Implementation of SOPRAG (arxiv:2602.01858) | By <b>Debendra Ray</b> |
<a href="https://github.com/debray2523/soprag-steel" style="color:#64b5f6">GitHub</a></p>
</div>
""", unsafe_allow_html=True)

with st.sidebar:
    st.header("System Control")
    v = validate_config()
    if v["valid"]:
        st.success("Configuration Valid")
    else:
        for i in v["issues"]:
            st.error(f"{i}")

    st.divider()
    st.subheader("SOP Library")
    num_sops = st.slider("SOPs to Generate", 2, 8, 3)

    if st.button("Load SOPs", use_container_width=True, type="primary"):
        with st.spinner(f"Generating {num_sops} SOPs with Claude..."):
            try:
                generator = SOPGenerator()
                retriever = SOPRAGRetriever()
                topics = STEEL_PLANT_SOP_TOPICS[:num_sops]
                sops = generator.generate_all(topics=topics)
                result = retriever.load_sops(sops)
                st.session_state.retriever = retriever
                st.session_state.sops_loaded = True
                st.success(f"Loaded {result[\'total_sops\']} SOPs")
            except Exception as e:
                st.error(f"Error: {e}")

    if st.session_state.sops_loaded and st.session_state.retriever:
        status = st.session_state.retriever.get_system_status()
        idx = status.get("index_summary", {})
        st.metric("SOPs Loaded", status["loaded_sops"])
        st.metric("Departments", len(idx.get("departments", [])))
        st.metric("Emergency SOPs", idx.get("emergency_sops", 0))
        with st.expander("Departments"):
            for d in idx.get("departments", []):
                st.write(f"* {d}")

    st.divider()
    st.caption("Graph Experts Active")
    st.markdown('<span class="expert-badge entity-b">Entity Graph</span>', unsafe_allow_html=True)
    st.markdown('<span class="expert-badge causal-b">Causal Graph</span>', unsafe_allow_html=True)
    st.markdown('<span class="expert-badge flow-b">Flow Graph</span>', unsafe_allow_html=True)
    st.divider()
    st.caption("Based on arxiv:2602.01858 | NTU Singapore 2026")

if not st.session_state.sops_loaded:
    c1, c2, c3 = st.columns(3)
    with c1:
        st.info("**Entity Graph**\\nMaps equipment, alarms, parameters.\\n*Which equipment? What specs?*")
    with c2:
        st.warning("**Causal Graph**\\nMaps cause-effect chains.\\n*What causes this? Why?*")
    with c3:
        st.success("**Flow Graph**\\nMaps sequential steps.\\n*What are the steps? What next?*")
    st.info("Click **Load SOPs** in the sidebar to begin.")
else:
    st.subheader("Operator Query Interface")

    samples = [
        "Emergency procedure when cooling water pressure drops below 2 bar?",
        "Blast furnace alarm AL-201 triggered — immediate actions?",
        "Steps for ladle refining furnace temperature control?",
        "Equipment required for continuous caster breakout prevention?",
        "What causes high pressure alarm in hydraulic system?",
        "Safety requirements for overhead crane operation?",
    ]

    col1, col2 = st.columns([3, 1])
    with col1:
        query = st.text_area("Enter maintenance query:", placeholder="What is the emergency procedure when coolant pressure drops below 2 bar?", height=100)
    with col2:
        st.write("Sample Queries:")
        sel = st.selectbox("Select sample:", ["-- Select --"] + samples, label_visibility="collapsed")
        if sel != "-- Select --":
            query = sel

    dept = st.selectbox("Department filter:", ["All", "Iron Making", "Steel Making", "Casting", "Utilities", "Rolling Mills", "Materials Handling"])

    if st.button("Query SOPRAG", type="primary"):
        if query and query.strip():
            dept_filter = None if dept == "All" else dept
            with st.spinner("Querying graph experts..."):
                try:
                    result = st.session_state.retriever.query(query.strip(), department=dept_filter)
                    st.session_state.query_history.append(result)
                except Exception as e:
                    st.error(f"Query error: {e}")
                    result = None

            if result:
                st.markdown("---")
                m1, m2, m3, m4, m5 = st.columns(5)
                m1.metric("Time", f"{result[\'processing_time_ms\']}ms")
                m2.metric("Confidence", result["confidence"])
                m3.metric("Query Type", result["intent"]["type"].title())
                m4.metric("Urgency", result["intent"]["urgency"].title())
                m5.metric("Candidates", len(result.get("candidates", [])))

                if result["graph_experts_used"]:
                    st.write("**Experts Activated:**")
                    for ex in result["graph_experts_used"]:
                        css = "entity-b" if "Entity" in ex else "causal-b" if "Causal" in ex else "flow-b"
                        st.markdown(f\'<span class="expert-badge {css}">{ex}</span>\', unsafe_allow_html=True)
                    st.write("")

                st.subheader("Structured Response")
                st.markdown(f\'<div class="answer-box">{result["answer"]}</div>\', unsafe_allow_html=True)

                if result["source_sops"]:
                    with st.expander("Source SOPs"):
                        for sid in result["source_sops"]:
                            card = st.session_state.retriever.procedure_card_index.get_card(sid)
                            if card:
                                st.write(f"**{card.procedure_code}**: {card.title}")

                with st.expander("Retrieval Details"):
                    c = result.get("retrieval_counts", {})
                    d1, d2, d3 = st.columns(3)
                    d1.metric("Entity", c.get("entity", 0))
                    d2.metric("Causal", c.get("causal", 0))
                    d3.metric("Flow", c.get("flow", 0))

    if len(st.session_state.query_history) > 1:
        with st.expander(f"Query History ({len(st.session_state.query_history)})"):
            for i, h in enumerate(reversed(st.session_state.query_history[-5:])):
                st.write(f"**Q{len(st.session_state.query_history)-i}:** {h[\'query\'][:100]}...")
                st.write(f"  Type: {h[\'intent\'][\'type\']} | Confidence: {h[\'confidence\']} | Time: {h[\'processing_time_ms\']}ms")
                st.divider()

st.markdown("---")
st.markdown("<div style=\'text-align:center;color:#666;font-size:0.85rem\'>SOPRAG-Steel | arxiv:2602.01858 | Built by Debendra Ray | <a href=\'https://github.com/debray2523/soprag-steel\'>GitHub</a></div>", unsafe_allow_html=True)
''')

write_file('README.md', '''# SOPRAG-Steel

## Graph-Expert RAG for Steel Plant Standard Operating Procedures

[![Python](https://img.shields.io/badge/Python-3.12+-blue.svg)](https://python.org)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Paper](https://img.shields.io/badge/Paper-arxiv%3A2602.01858-red.svg)](https://arxiv.org/abs/2602.01858)
[![Claude](https://img.shields.io/badge/LLM-Claude%20Sonnet%204.6-orange.svg)](https://anthropic.com)

> Production-ready implementation of SOPRAG (Nanyang Technological University, 2026) applied to Steel Plant maintenance and safety procedures.

---

## The Problem

When a blast furnace operator sees **Alarm AL-201: Cooling Water Pressure Low**, standard RAG fails:

| Problem | Standard RAG | SOPRAG-Steel |
|---------|-------------|--------------|
| Context destruction | Chunking severs step-condition links | Entity Graph preserves relationships |
| Same symptom, different procedure | Semantic search misses causal logic | Causal Graph understands cause-effect |
| Needs executable steps | Produces summaries | Flow Graph delivers ordered steps |

**Standard RAG:** *"The cooling water system should be monitored for pressure anomalies..."*

**SOPRAG-Steel:** *"IMMEDIATE ACTIONS: Step 1: Verify alarm AL-201 on Panel P-301. WARNING: Do not continue if pressure < 1.5 bar. Step 2: Switch to Backup Pump P-202B using valve V-104..."*

---

## Architecture