import re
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
        tokens = re.split(r"[\s\-_/]+", text.lower())
        return [t for t in tokens if len(t) > 2 or re.match(r"[a-z]{1,2}-\d+", t)]
