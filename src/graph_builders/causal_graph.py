import anthropic
import json
import re
from dataclasses import dataclass
from src.ingestion.sop_loader import SOPDocument
from src.config import config


@dataclass
class CausalNode:
    node_id: str
    node_type: str
    description: str
    sop_id: str
    severity: str = "normal"


@dataclass
class CausalEdge:
    from_id: str
    to_id: str
    relationship: str
    condition: str = ""
    sop_id: str = ""


class CausalGraphBuilder:
    """Expert 2: Maps cause-effect chains and condition-dependent relevance."""

    def __init__(self, driver=None):
        self.driver = driver
        self.client = anthropic.Anthropic(api_key=config.anthropic_api_key)
        self._nodes: dict = {}
        self._edges: list = []

    def build_from_sop(self, sop: SOPDocument) -> dict:
        causal_data = self._extract_causal_relationships(sop)
        nodes_created = 0
        edges_created = 0

        for item in causal_data.get("causal_chains", []):
            cause_id = f"{sop.sop_id}_CAUSE_{nodes_created}"
            effect_id = f"{sop.sop_id}_EFFECT_{nodes_created}"
            proc_id = f"{sop.sop_id}_PROC"

            self._nodes[cause_id] = CausalNode(node_id=cause_id, node_type="condition",
                description=item.get("cause", ""), sop_id=sop.sop_id, severity=item.get("severity", "normal"))
            self._nodes[effect_id] = CausalNode(node_id=effect_id, node_type="outcome",
                description=item.get("effect", ""), sop_id=sop.sop_id, severity=item.get("severity", "normal"))

            if proc_id not in self._nodes:
                self._nodes[proc_id] = CausalNode(node_id=proc_id, node_type="action",
                    description=sop.title, sop_id=sop.sop_id)

            self._edges.append(CausalEdge(from_id=cause_id, to_id=effect_id, relationship="CAUSES",
                condition=item.get("condition", ""), sop_id=sop.sop_id))
            self._edges.append(CausalEdge(from_id=effect_id, to_id=proc_id, relationship="TRIGGERS", sop_id=sop.sop_id))
            nodes_created += 2
            edges_created += 2

        if self.driver:
            self._persist_to_neo4j()

        return {"sop_id": sop.sop_id, "causal_nodes": nodes_created, "causal_edges": edges_created}

    def query(self, query_text: str, sop_ids: list = None) -> list:
        results = []
        query_lower = query_text.lower()
        for node_id, node in self._nodes.items():
            if sop_ids and node.sop_id not in sop_ids:
                continue
            if any(word in node.description.lower() for word in query_lower.split() if len(word) > 3):
                connected = []
                for edge in self._edges:
                    if edge.from_id == node_id:
                        target = self._nodes.get(edge.to_id)
                        if target:
                            connected.append({"relationship": edge.relationship, "node": target.description, "type": target.node_type})
                results.append({"node": node.description, "type": node.node_type, "sop_id": node.sop_id,
                    "severity": node.severity, "connected_to": connected[:3], "relevance_type": "causal_match"})
        return results[:8]

    def _extract_causal_relationships(self, sop: SOPDocument) -> dict:
        text = f"Title: {sop.title}\nPurpose: {sop.purpose}\nWarnings: {'; '.join(sop.safety_warnings[:3])}"
        prompt = f"""Analyze this industrial SOP and extract causal relationships.

{text}

Return JSON:
{{
  "causal_chains": [
    {{"cause": "specific condition", "effect": "what happens", "condition": "when this applies", "severity": "normal|warning|critical"}}
  ]
}}

Extract 3-5 chains. Return only valid JSON."""
        try:
            response = self.client.messages.create(
                model=config.fast_model, max_tokens=800,
                messages=[{"role": "user", "content": prompt}]
            )
            raw = re.sub(r"```json\s*|```\s*", "", response.content[0].text.strip())
            return json.loads(raw)
        except Exception:
            return {"causal_chains": []}

    def _persist_to_neo4j(self):
        if not self.driver:
            return
        with self.driver.session() as session:
            for node in self._nodes.values():
                session.run(
                    "MERGE (n:CausalNode {node_id: $node_id}) SET n.description = $desc, n.node_type = $type, n.sop_id = $sop_id",
                    node_id=node.node_id, desc=node.description, type=node.node_type, sop_id=node.sop_id
                )
