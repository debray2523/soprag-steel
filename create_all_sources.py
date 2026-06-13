import os

base = r'D:\Consulting\projects\soprag-steel'

def write_file(relative_path, content):
    full_path = os.path.join(base, relative_path.replace('/', os.sep))
    os.makedirs(os.path.dirname(full_path), exist_ok=True)
    with open(full_path, 'w', encoding='utf-8') as f:
        f.write(content)
    print(f'Created: {relative_path}')

# ── src/ingestion/sop_loader.py ──────────────────────────────────────────────
write_file('src/ingestion/sop_loader.py', '''import os
import json
import re
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional
import anthropic
from src.config import config


@dataclass
class ProcedureStep:
    step_id: str
    sequence: int
    description: str
    action: str
    conditions: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    equipment_refs: list = field(default_factory=list)
    next_steps: list = field(default_factory=list)
    branch_conditions: dict = field(default_factory=dict)


@dataclass
class SOPDocument:
    sop_id: str
    title: str
    procedure_code: str
    department: str
    revision: str = "1.0"
    purpose: str = ""
    scope: str = ""
    prerequisites: list = field(default_factory=list)
    steps: list = field(default_factory=list)
    safety_warnings: list = field(default_factory=list)
    equipment_list: list = field(default_factory=list)
    parameters: list = field(default_factory=list)
    emergency_actions: list = field(default_factory=list)
    procedure_card: dict = field(default_factory=dict)
    raw_text: str = ""
    source_file: str = ""


class SOPLoader:
    """Loads and structures Steel Plant SOP documents using Claude."""

    def __init__(self):
        self.client = anthropic.Anthropic(api_key=config.anthropic_api_key)
        self.model = config.primary_model

    def load_from_text(self, text: str, sop_id: str, source_file: str = "") -> SOPDocument:
        print(f"  Processing SOP: {sop_id}...")
        structured = self._extract_structure_with_claude(text, sop_id)
        structured.raw_text = text
        structured.source_file = source_file
        structured.procedure_card = self._build_procedure_card(structured)
        return structured

    def _extract_structure_with_claude(self, text: str, sop_id: str) -> SOPDocument:
        extraction_prompt = f"""You are an industrial SOP analyst. Extract structured information from this Steel Plant SOP.

Return ONLY valid JSON:
{{
  "title": "Full procedure title",
  "procedure_code": "SOP code like ESD-001",
  "department": "Department name",
  "revision": "1.0",
  "purpose": "One sentence purpose",
  "scope": "Scope statement",
  "prerequisites": ["Prerequisite 1"],
  "steps": [
    {{
      "step_id": "STEP-001",
      "sequence": 1,
      "description": "Full step description",
      "action": "Action verb phrase",
      "conditions": ["Condition if any"],
      "warnings": ["WARNING: text"],
      "equipment_refs": ["V-101"],
      "next_steps": ["STEP-002"],
      "branch_conditions": {{}}
    }}
  ],
  "safety_warnings": ["Safety warning"],
  "equipment_list": [{{"id": "V-101", "name": "Valve name", "type": "valve", "location": "Unit 1"}}],
  "parameters": [{{"name": "Pressure", "normal_range": "3-5 bar", "alarm_low": "2 bar", "alarm_high": "6 bar"}}],
  "emergency_actions": ["Emergency action"]
}}

SOP Text:
{text[:4000]}

Return only JSON, no markdown.
"""
        try:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=4000,
                messages=[{{"role": "user", "content": extraction_prompt}}]
            )
            raw = response.content[0].text.strip()
            raw = re.sub(r"```json\\s*", "", raw)
            raw = re.sub(r"```\\s*", "", raw)
            data = json.loads(raw)
            return self._dict_to_sop(data, sop_id)
        except Exception as e:
            print(f"  Warning: extraction error for {{sop_id}}: {{e}}")
            return self._create_fallback_sop(text, sop_id)

    def _dict_to_sop(self, data: dict, sop_id: str) -> SOPDocument:
        steps = []
        for s in data.get("steps", []):
            step = ProcedureStep(
                step_id=s.get("step_id", f"STEP-{{len(steps)+1:03d}}"),
                sequence=s.get("sequence", len(steps) + 1),
                description=s.get("description", ""),
                action=s.get("action", ""),
                conditions=s.get("conditions", []),
                warnings=s.get("warnings", []),
                equipment_refs=s.get("equipment_refs", []),
                next_steps=s.get("next_steps", []),
                branch_conditions=s.get("branch_conditions", {{}})
            )
            steps.append(step)
        return SOPDocument(
            sop_id=sop_id,
            title=data.get("title", f"SOP {{sop_id}}"),
            procedure_code=data.get("procedure_code", sop_id),
            department=data.get("department", "Operations"),
            revision=data.get("revision", "1.0"),
            purpose=data.get("purpose", ""),
            scope=data.get("scope", ""),
            prerequisites=data.get("prerequisites", []),
            steps=steps,
            safety_warnings=data.get("safety_warnings", []),
            equipment_list=data.get("equipment_list", []),
            parameters=data.get("parameters", []),
            emergency_actions=data.get("emergency_actions", [])
        )

    def _build_procedure_card(self, sop: SOPDocument) -> dict:
        equipment_ids = [e.get("id", "") for e in sop.equipment_list]
        keywords = set()
        for word in f"{{sop.title}} {{sop.purpose}} {{sop.scope}}".lower().split():
            clean = re.sub(r"[^a-z0-9-]", "", word)
            if len(clean) > 3:
                keywords.add(clean)
        return {{
            "sop_id": sop.sop_id,
            "procedure_code": sop.procedure_code,
            "title": sop.title,
            "department": sop.department,
            "purpose": sop.purpose,
            "equipment_ids": equipment_ids,
            "step_count": len(sop.steps),
            "has_emergency_actions": len(sop.emergency_actions) > 0,
            "safety_critical": len(sop.safety_warnings) > 2,
            "keywords": list(keywords)[:50]
        }}

    def _create_fallback_sop(self, text: str, sop_id: str) -> SOPDocument:
        return SOPDocument(
            sop_id=sop_id,
            title=f"SOP {{sop_id}}",
            procedure_code=sop_id,
            department="Operations",
            raw_text=text,
            procedure_card={{"sop_id": sop_id, "title": f"SOP {{sop_id}}", "keywords": []}}
        )
''')

# ── src/ingestion/sop_generator.py ──────────────────────────────────────────
write_file('src/ingestion/sop_generator.py', '''import anthropic
from src.config import config
from src.ingestion.sop_loader import SOPLoader, SOPDocument

STEEL_PLANT_SOP_TOPICS = [
    {"id": "ESD-001", "title": "Blast Furnace Emergency Shutdown Procedure", "department": "Iron Making", "category": "emergency"},
    {"id": "CW-002", "title": "Cooling Water System Pressure Loss Response", "department": "Utilities", "category": "emergency"},
    {"id": "LRF-003", "title": "Ladle Refining Furnace Temperature Control Procedure", "department": "Steel Making", "category": "operational"},
    {"id": "CC-004", "title": "Continuous Caster Breakout Prevention Protocol", "department": "Casting", "category": "safety"},
    {"id": "EAF-005", "title": "Electric Arc Furnace Electrode Regulation Procedure", "department": "Steel Making", "category": "operational"},
    {"id": "OHC-006", "title": "Overhead Crane Safety Inspection and Operation", "department": "Materials Handling", "category": "safety"},
    {"id": "PM-007", "title": "Hot Rolling Mill Roll Change Procedure", "department": "Rolling Mills", "category": "maintenance"},
    {"id": "WTP-008", "title": "Water Treatment Plant Chemical Dosing SOP", "department": "Utilities", "category": "operational"},
]

class SOPGenerator:
    """Generates realistic Steel Plant SOPs using Claude for testing."""

    def __init__(self):
        self.client = anthropic.Anthropic(api_key=config.anthropic_api_key)
        self.loader = SOPLoader()

    def generate_single(self, topic: dict) -> SOPDocument:
        print(f"  Generating: {topic[\'title\']}...")
        raw_text = self._generate_sop_text(topic)
        return self.loader.load_from_text(raw_text, topic["id"])

    def generate_all(self, topics: list = None) -> list:
        if topics is None:
            topics = STEEL_PLANT_SOP_TOPICS
        sops = []
        print(f"Generating {len(topics)} Steel Plant SOPs...")
        for topic in topics:
            try:
                sop = self.generate_single(topic)
                sops.append(sop)
            except Exception as e:
                print(f"  Error generating {topic[\'id\']}: {e}")
        print(f"Successfully generated {len(sops)} SOPs")
        return sops

    def _generate_sop_text(self, topic: dict) -> str:
        category_context = {
            "emergency": "Emergency response procedure. Include alarm codes, time-critical steps, safety warnings.",
            "operational": "Routine operational procedure. Include normal parameters, monitoring checkpoints.",
            "safety": "Safety-critical procedure. Include lockout-tagout, PPE, permit requirements.",
            "maintenance": "Planned maintenance procedure. Include isolation, inspection, return-to-service steps."
        }
        prompt = f"""Generate a realistic Steel Plant Standard Operating Procedure.

Title: {topic[\'title\']}
SOP Code: {topic[\'id\']}
Department: {topic[\'department\']}
Context: {category_context.get(topic[\'category\'], \'\')}

Format:
SOP CODE: {topic[\'id\']}
TITLE: {topic[\'title\']}
DEPARTMENT: {topic[\'department\']}
REVISION: 2.1

1. PURPOSE
[2-3 sentences]

2. SCOPE
[1-2 sentences]

3. PREREQUISITES
- [3-4 prerequisites]

4. EQUIPMENT
- [Equipment ID]: [Name and spec] (use IDs like V-101, P-201, T-301)

5. PARAMETERS
- [Parameter]: Normal [X-Y unit], Alarm Low: [val], Alarm High: [val]

6. PROCEDURE
Step 1: [Action] [specific detail]
  Conditions: [when]
  Warning: [if applicable]
  Equipment: [IDs]
[8-12 steps with 2 conditional branches using: "If [condition]: Go to Step X"]

7. SAFETY WARNINGS
[3-4 critical warnings]

8. EMERGENCY ACTIONS
[2-3 emergency actions]

Use realistic alarm codes (AL-xxx), equipment IDs, parameter values in bar/Celsius.
"""
        response = self.client.messages.create(
            model=config.primary_model,
            max_tokens=3000,
            messages=[{"role": "user", "content": prompt}]
        )
        return response.content[0].text
''')

# ── src/graph_builders/entity_graph.py ──────────────────────────────────────
write_file('src/graph_builders/entity_graph.py', '''from dataclasses import dataclass, field
from src.ingestion.sop_loader import SOPDocument


@dataclass
class EntityNode:
    entity_id: str
    name: str
    entity_type: str
    sop_id: str
    properties: dict


@dataclass
class EntityRelationship:
    from_id: str
    to_id: str
    relationship_type: str
    properties: dict


class EntityGraphBuilder:
    """Expert 1: Maps equipment, instruments, alarms, parameters and relationships."""

    def __init__(self, driver=None):
        self.driver = driver
        self._nodes: dict = {}
        self._relationships: list = []

    def build_from_sop(self, sop: SOPDocument) -> dict:
        nodes_created = 0
        rels_created = 0

        for equipment in sop.equipment_list:
            node = EntityNode(
                entity_id=f"{sop.sop_id}_{equipment.get(\'id\', \'EQ\')}",
                name=equipment.get("name", "Unknown"),
                entity_type="equipment",
                sop_id=sop.sop_id,
                properties={
                    "equipment_id": equipment.get("id", ""),
                    "equipment_type": equipment.get("type", ""),
                    "location": equipment.get("location", ""),
                    "sop_procedure_code": sop.procedure_code,
                    "sop_title": sop.title
                }
            )
            self._nodes[node.entity_id] = node
            nodes_created += 1

        for param in sop.parameters:
            node = EntityNode(
                entity_id=f"{sop.sop_id}_PARAM_{param.get(\'name\', \'P\').replace(\' \', \'_\')}",
                name=param.get("name", "Unknown Parameter"),
                entity_type="parameter",
                sop_id=sop.sop_id,
                properties={
                    "normal_range": param.get("normal_range", ""),
                    "alarm_low": param.get("alarm_low", ""),
                    "alarm_high": param.get("alarm_high", ""),
                    "sop_procedure_code": sop.procedure_code
                }
            )
            self._nodes[node.entity_id] = node
            nodes_created += 1

        sop_node = EntityNode(
            entity_id=f"SOP_{sop.sop_id}",
            name=sop.title,
            entity_type="sop",
            sop_id=sop.sop_id,
            properties={
                "procedure_code": sop.procedure_code,
                "department": sop.department,
                "purpose": sop.purpose,
                "step_count": len(sop.steps)
            }
        )
        self._nodes[sop_node.entity_id] = sop_node
        nodes_created += 1

        if self.driver:
            self._persist_to_neo4j()

        return {"sop_id": sop.sop_id, "nodes_created": nodes_created, "relationships_created": rels_created}

    def query(self, query_text: str, sop_ids: list = None) -> list:
        results = []
        query_lower = query_text.lower()
        for node_id, node in self._nodes.items():
            if sop_ids and node.sop_id not in sop_ids:
                continue
            searchable = f"{node.name} {node.entity_type} {str(node.properties)}".lower()
            if any(word in searchable for word in query_lower.split() if len(word) > 2):
                results.append({
                    "entity_id": node.entity_id,
                    "name": node.name,
                    "type": node.entity_type,
                    "sop_id": node.sop_id,
                    "properties": node.properties,
                    "relevance_type": "entity_match"
                })
        return results[:10]

    def _persist_to_neo4j(self):
        if not self.driver:
            return
        with self.driver.session() as session:
            for node in self._nodes.values():
                session.run(
                    "MERGE (n:Entity {entity_id: $entity_id}) SET n.name = $name, n.entity_type = $entity_type, n.sop_id = $sop_id",
                    entity_id=node.entity_id, name=node.name, entity_type=node.entity_type, sop_id=node.sop_id
                )
''')

# ── src/graph_builders/causal_graph.py ──────────────────────────────────────
write_file('src/graph_builders/causal_graph.py', '''import anthropic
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
        text = f"Title: {sop.title}\\nPurpose: {sop.purpose}\\nWarnings: {\'; \'.join(sop.safety_warnings[:3])}"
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
            raw = re.sub(r"```json\\s*|```\\s*", "", response.content[0].text.strip())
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
''')

# ── src/graph_builders/flow_graph.py ────────────────────────────────────────
write_file('src/graph_builders/flow_graph.py', '''from dataclasses import dataclass, field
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
''')

# ── src/retrieval/procedure_card_index.py ───────────────────────────────────
write_file('src/retrieval/procedure_card_index.py', '''import re
from dataclasses import dataclass, field
from src.ingestion.sop_loader import SOPDocument


@dataclass
class ProcedureCard:
    sop_id: str
    procedure_code: str
    title: str
    department: str
    purpose: str
    equipment_ids: list
    alarm_codes: list
    keywords: list
    step_count: int
    has_emergency_actions: bool
    safety_critical: bool


class ProcedureCardIndex:
    """Sparse activation layer: narrows 500+ SOPs to 3-5 candidates before graph search."""

    def __init__(self):
        self._cards: dict = {}

    def add_sop(self, sop: SOPDocument) -> None:
        card_data = sop.procedure_card
        self._cards[sop.sop_id] = ProcedureCard(
            sop_id=sop.sop_id, procedure_code=sop.procedure_code,
            title=sop.title, department=sop.department, purpose=sop.purpose,
            equipment_ids=card_data.get("equipment_ids", []),
            alarm_codes=card_data.get("alarm_codes", []),
            keywords=card_data.get("keywords", []),
            step_count=card_data.get("step_count", len(sop.steps)),
            has_emergency_actions=card_data.get("has_emergency_actions", False),
            safety_critical=card_data.get("safety_critical", False)
        )

    def find_candidates(self, query: str, top_k: int = 5, department_filter: str = None) -> list:
        query_terms = self._tokenize(query)
        scores = []
        for sop_id, card in self._cards.items():
            if department_filter and department_filter.lower() not in card.department.lower():
                continue
            score = self._score_card(card, query_terms, query)
            if score > 0:
                scores.append((sop_id, score))
        scores.sort(key=lambda x: x[1], reverse=True)
        return scores[:top_k]

    def get_all_sop_ids(self) -> list:
        return list(self._cards.keys())

    def get_card(self, sop_id: str):
        return self._cards.get(sop_id)

    def get_summary(self) -> dict:
        depts = set(c.department for c in self._cards.values())
        return {
            "total_sops": len(self._cards),
            "departments": list(depts),
            "emergency_sops": sum(1 for c in self._cards.values() if c.has_emergency_actions),
            "safety_critical_sops": sum(1 for c in self._cards.values() if c.safety_critical)
        }

    def _score_card(self, card, query_terms: list, original_query: str) -> float:
        score = 0.0
        title_overlap = len(set(query_terms) & set(self._tokenize(card.title)))
        score += title_overlap * 3.0
        purpose_overlap = len(set(query_terms) & set(self._tokenize(card.purpose)))
        score += purpose_overlap * 2.0
        for eq_id in card.equipment_ids:
            if eq_id.lower() in original_query.lower():
                score += 4.0
        for alarm in card.alarm_codes:
            if alarm.lower() in original_query.lower():
                score += 4.0
        keyword_overlap = len(set(query_terms) & set(card.keywords))
        score += keyword_overlap * 1.0
        emergency_terms = ["emergency", "alarm", "failure", "shutdown", "fault", "critical", "urgent", "stop"]
        if any(t in original_query.lower() for t in emergency_terms):
            if card.has_emergency_actions:
                score += 2.0
            if card.safety_critical:
                score += 1.5
        return score

    def _tokenize(self, text: str) -> list:
        tokens = re.split(r"[\\s\\-_/]+", text.lower())
        return [t for t in tokens if len(t) > 2 or re.match(r"[a-z]{1,2}-\\d+", t)]
''')

print("Batch 2: Graph builders and retrieval components done.")
