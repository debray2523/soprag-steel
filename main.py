import argparse
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.config import config, validate_config
from src.ingestion.sop_generator import SOPGenerator, STEEL_PLANT_SOP_TOPICS
from src.retrieval.soprag_retriever import SOPRAGRetriever


def print_banner():
    print("\n" + "="*60)
    print("  SOPRAG-Steel: Graph-Expert RAG for Industrial SOPs")
    print("  Implementation of arxiv:2602.01858")
    print("  Author: Debendra Ray | github.com/debray2523")
    print("="*60 + "\n")


def print_result(result: dict):
    print("\n" + "-"*60)
    print(f"QUERY: {result['query']}")
    print(f"TYPE: {result['intent']['type'].upper()} | URGENCY: {result['intent']['urgency'].upper()} | CONFIDENCE: {result['confidence']}")
    print(f"EXPERTS: {chr(44).join(result['graph_experts_used']) or 'None'}")
    print(f"TIME: {result['processing_time_ms']}ms")
    print("-"*60)
    print("\nANSWER:")
    print(result["answer"])
    if result["source_sops"]:
        print(f"\nSOURCE SOPs: {chr(44).join(result['source_sops'])}")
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
        print("\nSet your API keys in the .env file.")
        sys.exit(1)

    for w in validation.get("warnings", []):
        print(f"Warning: {w}")
    print("Configuration valid\n")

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

    print(f"\nSystem ready: {load_result['total_sops']} SOPs | {load_result['entity_nodes']} entity nodes | {load_result['flow_steps']} flow steps")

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

    print("\nSOPRAG-Steel validation complete.")
    print("Run: streamlit run ui/app.py for the full demo\n")


if __name__ == "__main__":
    main()
