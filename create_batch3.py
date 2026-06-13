import os

base = r'D:\Consulting\projects\soprag-steel'

def write_file(relative_path, content):
    full_path = os.path.join(base, relative_path.replace('/', os.sep))
    os.makedirs(os.path.dirname(full_path), exist_ok=True)
    with open(full_path, 'w', encoding='utf-8') as f:
        f.write(content)
    print(f'Created: {relative_path}')

write_file('src/retrieval/soprag_retriever.py', '''import json
import re
import time
import anthropic
from dataclasses import dataclass, field
from src.config import config
from src.retrieval.procedure_card_index import ProcedureCardIndex
from src.graph_builders.entity_graph import EntityGraphBuilder
from src.graph_builders.causal_graph import CausalGraphBuilder
from src.graph_builders.flow_graph import FlowGraphBuilder
from src.ingestion.sop_loader import SOPDocument


@dataclass
class QueryIntent:
    primary_type: str
    confidence: float
    entity_focus: bool
    causal_focus: bool
    flow_focus: bool
    urgency: str
    keywords: list = field(default_factory=list)


class SOPRAGRetriever:
    """
    SOPRAG Multi-View Retrieval Engine for Steel Plant SOPs.
    Implements: Procedure Card Filter -> LLM Router -> Graph Experts -> Fusion -> Answer
    """

    def __init__(self, neo4j_driver=None):
        self.client = anthropic.Anthropic(api_key=config.anthropic_api_key)
        self.procedure_card_index = ProcedureCardIndex()
        self.entity_graph = EntityGraphBuilder(driver=neo4j_driver)
        self.causal_graph = CausalGraphBuilder(driver=neo4j_driver)
        self.flow_graph = FlowGraphBuilder(driver=neo4j_driver)
        self._loaded_sops: dict = {}

    def load_sops(self, sops: list) -> dict:
        print(f"\\nLoading {len(sops)} SOPs into SOPRAG-Steel...")
        print("=" * 50)
        results = {"total_sops": len(sops), "entity_nodes": 0, "causal_nodes": 0, "flow_steps": 0, "failed": []}
        for sop in sops:
            try:
                self.procedure_card_index.add_sop(sop)
                er = self.entity_graph.build_from_sop(sop)
                cr = self.causal_graph.build_from_sop(sop)
                fr = self.flow_graph.build_from_sop(sop)
                results["entity_nodes"] += er.get("nodes_created", 0)
                results["causal_nodes"] += cr.get("causal_nodes", 0)
                results["flow_steps"] += fr.get("steps", 0)
                self._loaded_sops[sop.sop_id] = sop
                print(f"  LOADED: {sop.procedure_code}: {sop.title[:60]}")
            except Exception as e:
                results["failed"].append({"sop_id": sop.sop_id, "error": str(e)})
                print(f"  ERROR: {sop.sop_id}: {e}")
        print("=" * 50)
        print(f"Loaded: {len(self._loaded_sops)} SOPs | Entity: {results[\'entity_nodes\']} | Flow: {results[\'flow_steps\']}")
        return results

    def query(self, query_text: str, department: str = None) -> dict:
        start_time = time.time()
        print(f"\\nProcessing: \'{query_text[:80]}\'")

        intent = self._classify_intent(query_text)
        print(f"  Intent: {intent.primary_type} | Urgency: {intent.urgency}")

        candidates = self.procedure_card_index.find_candidates(query_text, top_k=config.max_sops_per_query, department_filter=department)
        if not candidates:
            candidates = [(sid, 0.5) for sid in self.procedure_card_index.get_all_sop_ids()]
        candidate_ids = [c[0] for c in candidates[:5]]
        print(f"  Candidates: {candidate_ids}")

        entity_results, causal_results, flow_results, experts_used = [], [], [], []

        if intent.entity_focus or intent.primary_type in ["entity", "complex"]:
            entity_results = self.entity_graph.query(query_text, sop_ids=candidate_ids)
            if entity_results: experts_used.append("Entity Graph")

        if intent.causal_focus or intent.primary_type in ["diagnostic", "complex"]:
            causal_results = self.causal_graph.query(query_text, sop_ids=candidate_ids)
            if causal_results: experts_used.append("Causal Graph")

        if intent.flow_focus or intent.primary_type in ["procedural", "complex"]:
            flow_results = self.flow_graph.query(query_text, sop_ids=candidate_ids)
            if flow_results: experts_used.append("Flow Graph")

        if not any([entity_results, causal_results, flow_results]):
            entity_results = self.entity_graph.query(query_text)
            causal_results = self.causal_graph.query(query_text)
            flow_results = self.flow_graph.query(query_text)
            experts_used = ["Entity Graph", "Causal Graph", "Flow Graph"]

        print(f"  Experts: {chr(44).join(experts_used) if experts_used else \'All\'}")
        answer, source_sops = self._generate_response(query_text, intent, entity_results, causal_results, flow_results, candidate_ids)
        processing_time = int((time.time() - start_time) * 1000)
        confidence = "High" if (len(entity_results)+len(causal_results)+len(flow_results)) >= 5 and flow_results else "Medium" if (len(entity_results)+len(causal_results)+len(flow_results)) >= 2 else "Low"
        print(f"  Done in {processing_time}ms | Confidence: {confidence}")

        return {
            "query": query_text,
            "answer": answer,
            "source_sops": source_sops,
            "intent": {"type": intent.primary_type, "urgency": intent.urgency, "experts_activated": experts_used},
            "candidates": candidate_ids,
            "confidence": confidence,
            "processing_time_ms": processing_time,
            "graph_experts_used": experts_used,
            "retrieval_counts": {"entity": len(entity_results), "causal": len(causal_results), "flow": len(flow_results)}
        }

    def _classify_intent(self, query: str) -> QueryIntent:
        prompt = f"""Classify this industrial maintenance query. Return ONLY JSON:
{{
  "primary_type": "procedural|diagnostic|entity|complex",
  "confidence": 0.8,
  "entity_focus": false,
  "causal_focus": false,
  "flow_focus": true,
  "urgency": "normal|urgent|emergency"
}}

Query: "{query}"
Rules: procedural=steps/how-to, diagnostic=causes/why, entity=equipment/specs, complex=multiple types.
Emergency if: alarm/failure/shutdown/fault/critical in query."""

        try:
            response = self.client.messages.create(
                model=config.fast_model, max_tokens=200,
                messages=[{"role": "user", "content": prompt}]
            )
            raw = re.sub(r"```json\\s*|```\\s*", "", response.content[0].text.strip())
            data = json.loads(raw)
            return QueryIntent(
                primary_type=data.get("primary_type", "complex"),
                confidence=float(data.get("confidence", 0.7)),
                entity_focus=data.get("entity_focus", False),
                causal_focus=data.get("causal_focus", False),
                flow_focus=data.get("flow_focus", True),
                urgency=data.get("urgency", "normal")
            )
        except Exception:
            return QueryIntent(primary_type="complex", confidence=0.5, entity_focus=True, causal_focus=True, flow_focus=True, urgency="normal")

    def _generate_response(self, query, intent, entity_results, causal_results, flow_results, candidate_ids):
        context_parts = []

        if flow_results:
            context_parts.append("=== PROCEDURE FLOW (Sequential Steps) ===")
            for flow in flow_results[:2]:
                context_parts.append(f"SOP: {flow.get(\'sop_id\', \'\')}")
                for step in flow.get("steps", [])[:15]:
                    line = f"Step {step.get(\'step_number\',\'\')}: {step.get(\'description\',\'\')}"
                    if step.get("is_critical"): line = f"CRITICAL - {line}"
                    if step.get("conditions"): line += f" [Conditions: {\'; \'.join(step[\'conditions\'])}]"
                    if step.get("warnings"): line += f" [WARNING: {\'; \'.join(step[\'warnings\'])}]"
                    context_parts.append(line)

        if causal_results:
            context_parts.append("\\n=== CAUSAL KNOWLEDGE ===")
            for c in causal_results[:3]:
                context_parts.append(f"Condition: {c.get(\'node\',\'\')}")
                for conn in c.get("connected_to", [])[:2]:
                    context_parts.append(f"  {conn.get(\'relationship\',\'->\')} {conn.get(\'node\',\'\')}")

        if entity_results:
            context_parts.append("\\n=== ENTITY KNOWLEDGE ===")
            for e in entity_results[:5]:
                props = e.get("properties", {})
                if e.get("type") == "equipment":
                    context_parts.append(f"Equipment: {e.get(\'name\',\'\')} | ID: {props.get(\'equipment_id\',\'\')} | Location: {props.get(\'location\',\'\')}")
                elif e.get("type") == "parameter":
                    context_parts.append(f"Parameter: {e.get(\'name\',\'\')} | Range: {props.get(\'normal_range\',\'\')} | Alarm: {props.get(\'alarm_low\',\'\')}")

        context = "\\n".join(context_parts) if context_parts else "No specific procedure found."
        urgency_prefix = "IMMEDIATE ACTIONS REQUIRED:\\n\\n" if intent.urgency == "emergency" else ""
        format_map = {
            "procedural": "Provide numbered step-by-step instructions. Include WARNINGS before critical steps.",
            "diagnostic": "Explain root cause chain, then provide corrective procedure steps.",
            "entity": "Provide equipment specifications, then reference the governing SOP.",
            "complex": "Explain situation and cause, then provide numbered corrective steps with safety warnings."
        }

        prompt = f"""You are SOPRAG-Steel, an AI assistant for Steel Plant operations.

OPERATOR QUERY: {query}

RETRIEVED KNOWLEDGE:
{context}

INSTRUCTIONS:
{urgency_prefix}{format_map.get(intent.primary_type, "Provide clear actionable guidance.")}

Rules:
1. Use ONLY the retrieved knowledge above
2. Preserve exact step sequences - do NOT reorder
3. Include ALL safety warnings at correct positions
4. Reference equipment by exact IDs (V-101, P-201)
5. End with: SOURCE: [list SOP codes used]
6. If data insufficient: say INSUFFICIENT DATA - consult full SOP document
"""
        try:
            response = self.client.messages.create(
                model=config.primary_model, max_tokens=2000,
                messages=[{"role": "user", "content": prompt}]
            )
            answer = response.content[0].text
            source_sops = list(set(candidate_ids + [f.get("sop_id", "") for f in flow_results]))
            return answer, [s for s in source_sops if s]
        except Exception as e:
            return f"Error generating response: {e}", []

    def get_system_status(self) -> dict:
        return {
            "loaded_sops": len(self._loaded_sops),
            "index_summary": self.procedure_card_index.get_summary(),
            "neo4j_connected": self.entity_graph.driver is not None,
            "model": config.primary_model
        }
''')

write_file('main.py', '''import argparse
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.config import config, validate_config
from src.ingestion.sop_generator import SOPGenerator, STEEL_PLANT_SOP_TOPICS
from src.retrieval.soprag_retriever import SOPRAGRetriever


def print_banner():
    print("\\n" + "="*60)
    print("  SOPRAG-Steel: Graph-Expert RAG for Industrial SOPs")
    print("  Implementation of arxiv:2602.01858")
    print("  Author: Debendra Ray | github.com/debray2523")
    print("="*60 + "\\n")


def print_result(result: dict):
    print("\\n" + "-"*60)
    print(f"QUERY: {result[\'query\']}")
    print(f"TYPE: {result[\'intent\'][\'type\'].upper()} | URGENCY: {result[\'intent\'][\'urgency\'].upper()} | CONFIDENCE: {result[\'confidence\']}")
    print(f"EXPERTS: {chr(44).join(result[\'graph_experts_used\']) or \'None\'}")
    print(f"TIME: {result[\'processing_time_ms\']}ms")
    print("-"*60)
    print("\\nANSWER:")
    print(result["answer"])
    if result["source_sops"]:
        print(f"\\nSOURCE SOPs: {chr(44).join(result[\'source_sops\'])}")
    print("-"*60)


def main():
    parser = argparse.ArgumentParser(description="SOPRAG-Steel CLI")
    parser.add_argument("--sops", type=int, default=3, help="Number of SOPs to generate (2-8)")
    parser.add_argument("--query", type=str, default=None, help="Custom query")
    parser.add_argument("--all-queries", action="store_true", help="Run all sample queries")
    args = parser.parse_args()

    print_banner()

    validation = validate_config()
    if not validation["valid"]:
        print("Configuration errors:")
        for issue in validation["issues"]:
            print(f"  - {issue}")
        print("\\nSet your API keys in the .env file.")
        sys.exit(1)

    for w in validation.get("warnings", []):
        print(f"Warning: {w}")
    print("Configuration valid\\n")

    num_sops = min(max(args.sops, 2), 8)
    topics = STEEL_PLANT_SOP_TOPICS[:num_sops]

    print(f"Generating {num_sops} Steel Plant SOPs...")
    generator = SOPGenerator()
    sops = generator.generate_all(topics=topics)

    if not sops:
        print("Failed to generate SOPs. Check your API key.")
        sys.exit(1)

    retriever = SOPRAGRetriever()
    load_result = retriever.load_sops(sops)

    print(f"\\nSystem ready: {load_result[\'total_sops\']} SOPs | {load_result[\'entity_nodes\']} entity nodes | {load_result[\'flow_steps\']} flow steps")

    sample_queries = [
        "What is the emergency procedure when cooling water pressure drops below 2 bar?",
        "What causes high temperature alarm in the blast furnace?",
        "What equipment is required for the ladle refining procedure?",
    ]

    if args.query:
        result = retriever.query(args.query)
        print_result(result)
    elif args.all_queries:
        for q in sample_queries:
            try:
                result = retriever.query(q)
                print_result(result)
            except Exception as e:
                print(f"Error: {e}")
    else:
        result = retriever.query(sample_queries[0])
        print_result(result)

    print("\\nSOPRAG-Steel validation complete.")
    print("Run: streamlit run ui/app.py for the full demo\\n")


if __name__ == "__main__":
    main()
''')

print("\nBatch 3 complete: retriever + main.py created.")