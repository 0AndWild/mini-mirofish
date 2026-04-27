from pydantic import BaseModel, Field
from typing import List, Optional


class Entity(BaseModel):
    name: str
    type: str
    description: Optional[str] = None


class Relation(BaseModel):
    source: str
    relation: str
    target: str
    evidence: Optional[str] = None


class ExtractedGraph(BaseModel):
    entities: List[Entity] = Field(default_factory=list)
    relations: List[Relation] = Field(default_factory=list)


class AgentProfile(BaseModel):
    name: str
    persona: str
    goals: List[str] = Field(default_factory=list)
    stance: str
    speaking_style: str
    likely_actions: List[str] = Field(default_factory=list)


class AgentAction(BaseModel):
    action: str
    content: str


class DocumentCreate(BaseModel):
    filename: str
    content: str


class DocumentFromUrl(BaseModel):
    url: str


class AgentGenerateRequest(BaseModel):
    max_agents: int = 8


class SimulationRequest(BaseModel):
    topic: str
    rounds: int = 5
    max_agents: int = 8


class SimulationRoundRequest(BaseModel):
    topic: str
    round: int
    total_rounds: int = 5
    max_agents: int = 8
    reset: bool = False


class ReportRequest(BaseModel):
    topic: str


class PipelineRequest(BaseModel):
    filename: str
    content: str
    topic: str
    rounds: int = 5
    max_agents: int = 8
