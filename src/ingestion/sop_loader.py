import os
import json
import re
from dataclasses import dataclass, field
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

    def load_from_text(self, text, sop_id, source_file=""):
        print(f"  Processing SOP: {sop_id}...")
        structured = self._extract_structure_with_claude(text, sop_id)
        structured.raw_text = text
        structured.source_file = source_file
        structured.procedure_card = self._build_procedure_card(structured)
        return structured

    def _extract_structure_with_claude(self, text, sop_id):
        prompt = (
            "Extract key information from this Steel Plant SOP. Return ONLY compact JSON.\n\n"
            "JSON structure (keep values SHORT - max 20 words each):\n"
            '{"title":"","procedure_code":"","department":"","revision":"1.0",'
            '"purpose":"","scope":"",'
            '"prerequisites":["item1","item2"],'
            '"steps":[{"step_id":"STEP-001","sequence":1,"description":"","action":"",'
            '"conditions":[],"warnings":[],"equipment_refs":[],"next_steps":[],"branch_conditions":{}}],'
            '"safety_warnings":["warning1"],'
            '"equipment_list":[{"id":"V-101","name":"","type":"valve","location":""}],'
            '"parameters":[{"name":"","normal_range":"","alarm_low":"","alarm_high":""}],'
            '"emergency_actions":["action1"]}\n\n'
            "RULES:\n"
            "- Maximum 8 steps\n"
            "- Keep all text values under 20 words\n"
            "- Return ONLY the JSON object, nothing else\n\n"
            "SOP TEXT:\n" + text[:2000]
        )

        try:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=2000,
                messages=[{"role": "user", "content": prompt}]
            )
            raw = response.content[0].text.strip()
            raw = re.sub(r"```json\s*", "", raw)
            raw = re.sub(r"```\s*", "", raw)
            # Find JSON boundaries
            start = raw.find("{")
            end = raw.rfind("}") + 1
            if start >= 0 and end > start:
                raw = raw[start:end]
            data = json.loads(raw)
            return self._dict_to_sop(data, sop_id)
        except Exception as e:
            print(f"  Warning: extraction error for {sop_id}: {e}")
            return self._create_fallback_sop(text, sop_id)

    def _dict_to_sop(self, data, sop_id):
        steps = []
        for s in data.get("steps", []):
            step = ProcedureStep(
                step_id=s.get("step_id", "STEP-" + str(len(steps)+1).zfill(3)),
                sequence=s.get("sequence", len(steps) + 1),
                description=s.get("description", ""),
                action=s.get("action", ""),
                conditions=s.get("conditions", []),
                warnings=s.get("warnings", []),
                equipment_refs=s.get("equipment_refs", []),
                next_steps=s.get("next_steps", []),
                branch_conditions=s.get("branch_conditions", {})
            )
            steps.append(step)
        return SOPDocument(
            sop_id=sop_id,
            title=data.get("title", "SOP " + sop_id),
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

    def _build_procedure_card(self, sop):
        equipment_ids = [e.get("id", "") for e in sop.equipment_list]
        keywords = set()
        text = sop.title + " " + sop.purpose + " " + sop.scope
        for word in text.lower().split():
            clean = re.sub(r"[^a-z0-9-]", "", word)
            if len(clean) > 3:
                keywords.add(clean)
        return {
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
        }

    def _create_fallback_sop(self, text, sop_id):
        return SOPDocument(
            sop_id=sop_id,
            title="SOP " + sop_id,
            procedure_code=sop_id,
            department="Operations",
            raw_text=text,
            procedure_card={"sop_id": sop_id, "title": "SOP " + sop_id, "keywords": []}
        )