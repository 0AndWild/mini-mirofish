export type Entity = {
  name: string;
  type: string;
  description?: string;
};

export type Relation = {
  source: string;
  relation: string;
  target: string;
  evidence?: string;
};

export type GraphData = {
  entities: Entity[];
  relations: Relation[];
};

export type AgentProfile = {
  name: string;
  persona: string;
  goals: string[];
  stance: string;
  speaking_style: string;
  likely_actions: string[];
};

export type SimulationLog = {
  id?: number;
  round: number;
  agent_name: string;
  action: string;
  content: string;
  created_at?: string;
};

export type Report = {
  id?: number;
  report_id?: number;
  topic: string;
  report: string;
};

export type Health = {
  status: string;
  db_path: string;
  llm_provider: string;
  lm_studio_base_url: string;
  lm_studio_model: string;
};

export type DocumentRecord = {
  id: number;
  filename: string;
  content: string;
  created_at: string;
};

export type PipelineResponse = {
  document_id: number;
  graph: GraphData;
  agents: AgentProfile[];
  agent_errors?: { entity: string; error: string }[];
  agent_skipped?: { name?: string; reason: string }[];
  simulation: { logs: SimulationLog[] };
  report: Report;
};
