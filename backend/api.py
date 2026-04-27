from pathlib import Path
from typing import Dict, List, Optional

import requests
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from backend import storage
from backend.agents import generate_agent_profiles
from backend.config import settings
from backend.extractor import extract_graph_from_document
from backend.news_fetcher import create_curated_news_document
from backend.pipeline import run_full_pipeline
from backend.report import generate_report
from backend.schemas import (
    AgentGenerateRequest,
    DocumentCreate,
    DocumentFromUrl,
    PipelineRequest,
    ReportRequest,
    SimulationRequest,
    SimulationRoundRequest,
)
from backend.simulator import run_simulation, run_simulation_round


app = FastAPI(title="mini-mirofish")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup() -> None:
    storage.init_db()
    Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)


def _handle_error(exc: Exception) -> HTTPException:
    if isinstance(exc, KeyError):
        return HTTPException(status_code=404, detail=str(exc))
    if isinstance(exc, ValueError):
        return HTTPException(status_code=400, detail=str(exc))
    if isinstance(exc, RuntimeError):
        return HTTPException(status_code=502, detail=str(exc))
    return HTTPException(status_code=500, detail=str(exc))


@app.get("/")
def root() -> dict:
    return {"name": "mini-mirofish", "status": "ok"}


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "db_path": settings.db_path,
        "llm_provider": "lm_studio",
        "lm_studio_base_url": settings.lm_studio_base_url,
        "lm_studio_model": settings.lm_studio_model,
    }


@app.post("/documents")
def create_document(payload: DocumentCreate) -> dict:
    try:
        document_id = storage.create_document(payload.filename, payload.content)
        return storage.get_document(document_id)
    except Exception as exc:
        raise _handle_error(exc) from exc


@app.post("/documents/from-url")
def create_document_from_url(payload: DocumentFromUrl) -> dict:
    try:
        article = create_curated_news_document(payload.url)
        document_id = storage.create_document(article["filename"], article["content"])
        document = storage.get_document(document_id)
        document["source_url"] = article["url"]
        document["local_path"] = article["local_path"]
        return document
    except requests.HTTPError as exc:
        status = exc.response.status_code if exc.response is not None else 502
        detail = f"뉴스 페이지를 가져오지 못했습니다: HTTP {status}"
        raise HTTPException(status_code=502, detail=detail) from exc
    except requests.RequestException as exc:
        raise HTTPException(status_code=502, detail=f"뉴스 페이지 요청에 실패했습니다: {exc}") from exc
    except Exception as exc:
        raise _handle_error(exc) from exc


@app.post("/documents/upload")
async def upload_document(file: UploadFile = File(...)) -> dict:
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in {".txt", ".md", ".markdown"}:
        raise HTTPException(status_code=400, detail="TXT, MD, Markdown 파일만 지원합니다.")

    raw = await file.read()
    content = raw.decode("utf-8")
    upload_path = Path(settings.upload_dir) / (file.filename or "upload.txt")
    upload_path.parent.mkdir(parents=True, exist_ok=True)
    upload_path.write_text(content, encoding="utf-8")
    document_id = storage.create_document(file.filename or "upload.txt", content)
    return storage.get_document(document_id)


@app.get("/documents")
def documents() -> List[Dict]:
    return storage.list_documents()


@app.get("/documents/{document_id}")
def document(document_id: int) -> dict:
    try:
        return storage.get_document(document_id)
    except Exception as exc:
        raise _handle_error(exc) from exc


@app.delete("/documents/{document_id}")
def delete_document(document_id: int) -> dict:
    try:
        return storage.delete_document(document_id)
    except Exception as exc:
        raise _handle_error(exc) from exc


@app.post("/documents/{document_id}/extract-graph")
def extract_graph(document_id: int) -> dict:
    try:
        return extract_graph_from_document(document_id)
    except Exception as exc:
        raise _handle_error(exc) from exc


@app.get("/documents/{document_id}/graph")
def graph(document_id: int) -> dict:
    try:
        return storage.get_graph(document_id)
    except Exception as exc:
        raise _handle_error(exc) from exc


@app.get("/documents/{document_id}/entities")
def entities(document_id: int) -> List[Dict]:
    try:
        return storage.get_entities(document_id)
    except Exception as exc:
        raise _handle_error(exc) from exc


@app.get("/documents/{document_id}/relations")
def relations(document_id: int) -> List[Dict]:
    try:
        return storage.get_relations(document_id)
    except Exception as exc:
        raise _handle_error(exc) from exc


@app.get("/documents/{document_id}/entities/{entity_name}/relations")
def entity_relations(document_id: int, entity_name: str) -> List[Dict]:
    try:
        return storage.get_entity_relations(document_id, entity_name)
    except Exception as exc:
        raise _handle_error(exc) from exc


@app.post("/documents/{document_id}/agents/generate")
def agents_generate(document_id: int, payload: AgentGenerateRequest) -> dict:
    try:
        return generate_agent_profiles(document_id, payload.max_agents)
    except Exception as exc:
        raise _handle_error(exc) from exc


@app.get("/documents/{document_id}/agents")
def agents(document_id: int) -> List[Dict]:
    try:
        return storage.get_agent_profiles(document_id)
    except Exception as exc:
        raise _handle_error(exc) from exc


@app.post("/documents/{document_id}/simulate")
def simulate(document_id: int, payload: SimulationRequest) -> dict:
    try:
        return run_simulation(document_id, payload.topic, payload.rounds, payload.max_agents)
    except Exception as exc:
        raise _handle_error(exc) from exc


@app.post("/documents/{document_id}/simulate/round")
def simulate_round(document_id: int, payload: SimulationRoundRequest) -> dict:
    try:
        return run_simulation_round(
            document_id=document_id,
            topic=payload.topic,
            round_number=payload.round,
            total_rounds=payload.total_rounds,
            max_agents=payload.max_agents,
            reset=payload.reset,
        )
    except Exception as exc:
        raise _handle_error(exc) from exc


@app.get("/documents/{document_id}/logs")
def logs(document_id: int) -> List[Dict]:
    try:
        return storage.get_simulation_logs(document_id)
    except Exception as exc:
        raise _handle_error(exc) from exc


@app.post("/documents/{document_id}/report")
def report_create(document_id: int, payload: ReportRequest) -> dict:
    try:
        return generate_report(document_id, payload.topic)
    except Exception as exc:
        raise _handle_error(exc) from exc


@app.get("/documents/{document_id}/report/latest")
def report_latest(document_id: int) -> Optional[Dict]:
    try:
        return storage.get_latest_report(document_id)
    except Exception as exc:
        raise _handle_error(exc) from exc


@app.post("/pipeline")
def pipeline(payload: PipelineRequest) -> dict:
    try:
        return run_full_pipeline(
            filename=payload.filename,
            content=payload.content,
            topic=payload.topic,
            rounds=payload.rounds,
            max_agents=payload.max_agents,
        )
    except Exception as exc:
        raise _handle_error(exc) from exc
