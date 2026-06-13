# 🏭 SOPRAG-Steel

## Graph-Expert RAG for Steel Plant Standard Operating Procedures

[![Python](https://img.shields.io/badge/Python-3.12+-blue.svg)](https://python.org)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Paper](https://img.shields.io/badge/Paper-arxiv%3A2602.01858-red.svg)](https://arxiv.org/abs/2602.01858)
[![Claude](https://img.shields.io/badge/LLM-Claude%20Sonnet%204.6-orange.svg)](https://anthropic.com)

> Production-ready implementation of SOPRAG (Nanyang Technological University, 2026) applied to Steel Plant maintenance and safety procedures.

---

## The Problem This Solves

When a blast furnace operator sees Alarm AL-201: Cooling Water Pressure Low, they need the right procedure immediately. Standard RAG systems fail here:

| Problem | Standard RAG | SOPRAG-Steel |
|---------|-------------|--------------|
| Context Destruction | Chunking severs step-condition links | Entity Graph preserves equipment relationships |
| Same Symptom Different Procedure | Semantic search misses causal logic | Causal Graph understands cause-effect chains |
| Needs Executable Steps | Produces text summaries | Flow Graph delivers ordered actionable steps |

Standard RAG response:
"The cooling water system should be monitored for pressure anomalies. When pressure drops, appropriate maintenance procedures should be followed..."

SOPRAG-Steel response:
"IMMEDIATE ACTIONS REQUIRED:
Step 1: Acknowledge alarm AL-201 at control panel. WARNING: Do NOT delay acknowledgement.
Step 2: Verify pressure reading on local gauges AND DCS. WARNING: Confirm this is NOT an instrument fault.
Step 3: Notify shift supervisor immediately and initiate emergency response..."

---

## Architecture
### Three Graph Experts

| Expert | What It Models | Best For |
|--------|---------------|----------|
| Entity Graph | Equipment, instruments, alarms, parameters | Which equipment? What are the specs? |
| Causal Graph | Cause-effect chains, fault cascades | What causes this? What triggers this alarm? |
| Flow Graph | Sequential steps, decision branches | What are the steps? What comes after step 3? |

---

## Quick Start

```bash
git clone https://github.com/debray2523/soprag-steel.git
cd soprag-steel
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.template .env
# Edit .env: add your ANTHROPIC_API_KEY
python main.py
streamlit run ui/app.py
```

---

## Steel Plant SOPs Included

| SOP Code | Procedure | Department | Category |
|----------|-----------|------------|----------|
| ESD-001 | Blast Furnace Emergency Shutdown | Iron Making | Emergency |
| CW-002 | Cooling Water Pressure Loss Response | Utilities | Emergency |
| LRF-003 | Ladle Refining Temperature Control | Steel Making | Operational |
| CC-004 | Continuous Caster Breakout Prevention | Casting | Safety |
| EAF-005 | Electric Arc Furnace Electrode Regulation | Steel Making | Operational |
| OHC-006 | Overhead Crane Safety Inspection | Materials Handling | Safety |
| PM-007 | Hot Rolling Mill Roll Change | Rolling Mills | Maintenance |
| WTP-008 | Water Treatment Chemical Dosing | Utilities | Operational |

---

## Project Structure
---

## Results vs Standard RAG

| Metric | Standard RAG | SOPRAG-Steel |
|--------|-------------|--------------|
| Step sequence preservation | Frequently broken | Always preserved |
| Safety warning placement | Often misplaced | Correct step position |
| Equipment ID accuracy | Sometimes lost | Always present |
| Conditional branch handling | Ignored | Decision points preserved |
| Emergency response quality | Generic summary | Executable specific steps |

---

## Configuration
---

## Paper Reference

SOPRAG: Multi-view Graph Experts Retrieval for Industrial Standard Operating Procedures
Lin, L., Zhu, Z., Zhang, T., and Wen, Y.
Nanyang Technological University, Singapore
arxiv:2602.01858, February 2026

---

## Author

Debendra Ray

- DBA (AI/ML) — SSBM Geneva
- PMP | ITIL Expert
- 26+ years enterprise AI/technology experience
- Former DGM Platform Services and Digital Transformation, mjunction services limited (Tata Steel JV)

Published AI Frameworks: RAPID-AI | GRAPH-E | AGENT-G | ADOPT-AI

GitHub: https://github.com/debray2523
SSRN: https://ssrn.com
Zenodo: https://zenodo.org

---

## License

MIT License - free to use, modify, and distribute with attribution.

Built with care for the industrial AI community.
