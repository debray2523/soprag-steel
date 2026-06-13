from dataclasses import dataclass, field
from src.ingestion.sop_loader import SOPDocument


@dataclass
class FlowNode:
    node_id: str
    node_type: str
    step_id: str
    sequence: int
    description: str
    action: str
    sop_id: str
    conditions: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    equipment_refs: list = field(default_factory=list)
    is_critical: bool = False


@dataclass
class FlowEdge:
    from_id: str
    to_id: str
    edge_type: str
    condition: str = ""
    sop_id: str = ""


class FlowGraphBuilder:
    """Expert 3: Maps sequential procedure flow and decision branches."""

    def __init__(self, driver=None):
        self.driver = driver
        self._nodes: dict = {}
        self._edges: list = []
        self._sop_sequences: dict = {}

    def build_from_sop(self, sop: SOPDocument) -> dict:
        if not sop.steps:
            return {"sop_id": sop.sop_id, "steps": 0, "edges": 0}

        nodes_created = 0
        sop_nodes = []

        start_id = f"{sop.sop_id}_START"
        start_node = FlowNode(node_id=start_id, node_type="start", step_id="START", sequence=0,
            description=f"Begin: {sop.title}", action="Initiate", sop_id=sop.sop_id, conditions=sop.prerequisites)
        self._nodes[start_id] = start_node
        sop_nodes.append(start_node)
        nodes_created += 1

        step_nodes = []
        for step in sorted(sop.steps, key=lambda s: s.sequence):
            node_id = f"{sop.sop_id}_{step.step_id}"
            is_critical = any(kw in step.description.lower() for kw in ["emergency", "immediately", "critical", "danger", "stop"])
            node = FlowNode(node_id=node_id, node_type="decision" if step.branch_conditions else "step",
                step_id=step.step_id, sequence=step.sequence, description=step.description,
                action=step.action, sop_id=sop.sop_id, conditions=step.conditions,
                warnings=step.warnings, equipment_refs=step.equipment_refs, is_critical=is_critical)
            self._nodes[node_id] = node
            step_nodes.append(node)
            sop_nodes.append(node)
            nodes_created += 1

        end_id = f"{sop.sop_id}_END"
        end_node = FlowNode(node_id=end_id, node_type="end", step_id="END",
            sequence=len(sop.steps)+1, description=f"Complete: {sop.title}",
            action="Verify and document", sop_id=sop.sop_id)
        self._nodes[end_id] = end_node
        sop_nodes.append(end_node)
        nodes_created += 1

        self._sop_sequences[sop.sop_id] = sorted(sop_nodes, key=lambda n: n.sequence)

        all_ids = [start_id] + [n.node_id for n in step_nodes] + [end_id]
        edges_created = 0
        for i in range(len(all_ids) - 1):
            self._edges.append(FlowEdge(from_id=all_ids[i], to_id=all_ids[i+1], edge_type="sequential", sop_id=sop.sop_id))
            edges_created += 1

        for step in sop.steps:
            from_id = f"{sop.sop_id}_{step.step_id}"
            for condition, target_step in step.branch_conditions.items():
                target_id = f"{sop.sop_id}_{target_step}"
                if target_id in self._nodes:
                    self._edges.append(FlowEdge(from_id=from_id, to_id=target_id, edge_type="conditional", condition=condition, sop_id=sop.sop_id))
                    edges_created += 1

        if self.driver:
            self._persist_to_neo4j()

        return {"sop_id": sop.sop_id, "steps": nodes_created, "edges": edges_created}

    def get_sequential_steps(self, sop_id: str) -> list:
        if sop_id not in self._sop_sequences:
            return []
        steps = []
        for node in self._sop_sequences[sop_id]:
            if node.node_type not in ["start", "end"]:
                steps.append({
                    "step_number": node.sequence, "step_id": node.step_id,
                    "description": node.description, "action": node.action,
                    "conditions": node.conditions, "warnings": node.warnings,
                    "equipment": node.equipment_refs,
                    "is_decision_point": node.node_type == "decision",
                    "is_critical": node.is_critical
                })
        return sorted(steps, key=lambda s: s["step_number"])

    def query(self, query_text: str, sop_ids: list = None) -> list:
        query_lower = query_text.lower()
        matched_sops = set()
        for node_id, node in self._nodes.items():
            if sop_ids and node.sop_id not in sop_ids:
                continue
            if node.node_type in ["start", "end"]:
                continue
            searchable = f"{node.description} {node.action} {chr(32).join(node.conditions)}".lower()
            if any(word in searchable for word in query_lower.split() if len(word) > 3):
                matched_sops.add(node.sop_id)

        results = []
        for sop_id in list(matched_sops)[:3]:
            steps = self.get_sequential_steps(sop_id)
            if steps:
                results.append({"sop_id": sop_id, "steps": steps, "total_steps": len(steps), "relevance_type": "flow_match"})
        return results

    def _persist_to_neo4j(self):
        if not self.driver:
            return
        with self.driver.session() as session:
            for node in self._nodes.values():
                session.run(
                    "MERGE (n:FlowNode {node_id: $node_id}) SET n.description = $desc, n.sequence = $seq, n.sop_id = $sop_id",
                    node_id=node.node_id, desc=node.description, seq=node.sequence, sop_id=node.sop_id
                )
