from dataclasses import dataclass, field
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
                entity_id=f"{sop.sop_id}_{equipment.get('id', 'EQ')}",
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
                entity_id=f"{sop.sop_id}_PARAM_{param.get('name', 'P').replace(' ', '_')}",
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
