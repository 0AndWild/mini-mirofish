from backend import storage
from backend.agents import generate_agent_profiles
from backend.extractor import extract_graph_from_document
from backend.report import generate_report
from backend.simulator import run_simulation


def run_full_pipeline(
    filename: str,
    content: str,
    topic: str,
    rounds: int = 5,
    max_agents: int = 8,
) -> dict:
    document_id = storage.create_document(filename, content)
    graph = extract_graph_from_document(document_id)
    agents = generate_agent_profiles(document_id, max_agents=max_agents)
    simulation = run_simulation(
        document_id,
        topic=topic,
        rounds=rounds,
        max_agents=max_agents,
    )
    report = generate_report(document_id, topic)
    return {
        "document_id": document_id,
        "graph": graph,
        "agents": agents["profiles"],
        "agent_errors": agents["errors"],
        "agent_skipped": agents.get("skipped", []),
        "simulation": simulation,
        "report": report,
    }
