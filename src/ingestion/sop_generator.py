import anthropic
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

    def generate_single(self, topic):
        print(f"  Generating: {topic['title']}...")
        raw_text = self._generate_sop_text(topic)
        return self.loader.load_from_text(raw_text, topic["id"])

    def generate_all(self, topics=None):
        if topics is None:
            topics = STEEL_PLANT_SOP_TOPICS
        sops = []
        print(f"Generating {len(topics)} Steel Plant SOPs...")
        for topic in topics:
            try:
                sop = self.generate_single(topic)
                sops.append(sop)
            except Exception as e:
                print(f"  Error generating {topic['id']}: {e}")
        print(f"Successfully generated {len(sops)} SOPs")
        return sops

    def _generate_sop_text(self, topic):
        category_context = {
            "emergency": "Emergency response procedure. Include alarm codes, time-critical steps, safety warnings.",
            "operational": "Routine operational procedure. Include normal parameters, monitoring checkpoints.",
            "safety": "Safety-critical procedure. Include lockout-tagout, PPE, permit requirements.",
            "maintenance": "Planned maintenance procedure. Include isolation, inspection, return-to-service steps."
        }

        prompt = (
            "Generate a realistic Steel Plant Standard Operating Procedure.\n\n"
            "Title: " + topic["title"] + "\n"
            "SOP Code: " + topic["id"] + "\n"
            "Department: " + topic["department"] + "\n"
            "Context: " + category_context.get(topic["category"], "") + "\n\n"
            "Format exactly as follows:\n\n"
            "SOP CODE: " + topic["id"] + "\n"
            "TITLE: " + topic["title"] + "\n"
            "DEPARTMENT: " + topic["department"] + "\n"
            "REVISION: 2.1\n\n"
            "1. PURPOSE\n"
            "Write 2-3 sentences explaining the purpose.\n\n"
            "2. SCOPE\n"
            "Write 1-2 sentences on scope.\n\n"
            "3. PREREQUISITES\n"
            "- List 3-4 prerequisites\n\n"
            "4. EQUIPMENT\n"
            "- V-101: Cooling Water Inlet Valve, ball valve, Unit 3\n"
            "- P-201: Main Circulation Pump, centrifugal, Pump House B\n"
            "- T-301: Cooling Tower, crossflow type, North Yard\n"
            "- PI-401: Pressure Indicator, range 0-10 bar, Panel Room\n"
            "Add 4-6 items with realistic IDs.\n\n"
            "5. PARAMETERS\n"
            "- System Pressure: Normal 3-5 bar, Alarm Low: 2 bar, Alarm High: 6 bar\n"
            "- Water Temperature: Normal 25-35 C, Alarm High: 45 C\n"
            "Add 2-3 parameters.\n\n"
            "6. PROCEDURE\n"
            "Step 1: [Action] [specific detail]\n"
            "  Conditions: [when this applies]\n"
            "  Warning: CAUTION - [safety note if applicable]\n"
            "  Equipment: V-101, P-201\n\n"
            "Write 8-12 steps total. Include at least 2 steps with warnings.\n"
            "Include at least 1 conditional branch: If [condition]: Go to Step X\n\n"
            "7. SAFETY WARNINGS\n"
            "- WARNING: [Critical safety warning 1]\n"
            "- WARNING: [Critical safety warning 2]\n"
            "- CAUTION: [Safety warning 3]\n\n"
            "8. EMERGENCY ACTIONS\n"
            "- [Emergency action 1]\n"
            "- [Emergency action 2]\n\n"
            "Use realistic alarm codes (AL-xxx), equipment IDs (V-xxx, P-xxx, T-xxx, PI-xxx), "
            "and parameter values in bar and Celsius.\n"
            "Make it technically accurate for a steel manufacturing environment."
        )

        response = self.client.messages.create(
            model=config.primary_model,
            max_tokens=3000,
            messages=[{"role": "user", "content": prompt}]
        )
        return response.content[0].text