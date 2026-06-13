import os

base = r'D:\Consulting\projects\soprag-steel'

# config.py
with open(os.path.join(base, 'src', 'config.py'), 'w', encoding='utf-8') as f:
    f.write('''import os
from dotenv import load_dotenv
from pydantic import BaseModel

load_dotenv()

class Config(BaseModel):
    anthropic_api_key: str = os.getenv("ANTHROPIC_API_KEY", "")
    neo4j_uri: str = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    neo4j_username: str = os.getenv("NEO4J_USERNAME", "neo4j")
    neo4j_password: str = os.getenv("NEO4J_PASSWORD", "")
    ollama_base_url: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    ollama_model: str = os.getenv("OLLAMA_MODEL", "phi4-mini")
    chroma_persist_dir: str = os.getenv("CHROMA_PERSIST_DIR", "./data/chroma_db")
    log_level: str = os.getenv("LOG_LEVEL", "INFO")
    environment: str = os.getenv("ENVIRONMENT", "development")
    max_sops_per_query: int = int(os.getenv("MAX_SOPS_PER_QUERY", "5"))
    top_k_retrieval: int = int(os.getenv("TOP_K_RETRIEVAL", "3"))
    primary_model: str = "claude-sonnet-4-6"
    fast_model: str = "claude-haiku-4-5-20251001"
    class Config:
        env_file = ".env"

config = Config()

def validate_config():
    issues = []
    warnings = []
    if not config.anthropic_api_key:
        issues.append("ANTHROPIC_API_KEY is not set")
    if not config.neo4j_password:
        warnings.append("NEO4J_PASSWORD not set - Neo4j features disabled")
    return {"valid": len(issues) == 0, "issues": issues, "warnings": warnings}
''')
print("Created: src/config.py")

# src/__init__.py
with open(os.path.join(base, 'src', '__init__.py'), 'w', encoding='utf-8') as f:
    f.write('# SOPRAG-Steel by Debendra Ray\n')
print("Created: src/__init__.py")

print("Batch 1 done.")
