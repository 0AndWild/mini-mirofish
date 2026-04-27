import type {
  AgentProfile,
  DocumentRecord,
  GraphData,
  Health,
  PipelineResponse,
  Report,
  SimulationLog,
} from "./types";

const API_BASE = import.meta.env.VITE_API_BASE ?? "http://127.0.0.1:8011";

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: options?.body instanceof FormData ? undefined : { "Content-Type": "application/json" },
    ...options,
  });

  if (!response.ok) {
    let message = `${response.status} ${response.statusText}`;
    try {
      const error = await response.json();
      message = typeof error.detail === "string" ? error.detail : JSON.stringify(error.detail);
    } catch {
      message = await response.text();
    }
    throw new Error(message);
  }

  if (response.status === 204) {
    return undefined as T;
  }
  return response.json() as Promise<T>;
}

export const api = {
  health: () => request<Health>("/health"),
  createDocument: (filename: string, content: string) =>
    request<DocumentRecord>("/documents", {
      method: "POST",
      body: JSON.stringify({ filename, content }),
    }),
  createDocumentFromUrl: (url: string) =>
    request<DocumentRecord>("/documents/from-url", {
      method: "POST",
      body: JSON.stringify({ url }),
    }),
  uploadDocument: (file: File) => {
    const body = new FormData();
    body.append("file", file);
    return request<DocumentRecord>("/documents/upload", { method: "POST", body });
  },
  listDocuments: () => request<DocumentRecord[]>("/documents"),
  getDocument: (documentId: number) => request<DocumentRecord>(`/documents/${documentId}`),
  deleteDocument: (documentId: number) =>
    request<{ deleted_document: DocumentRecord; deleted_files: string[] }>(`/documents/${documentId}`, {
      method: "DELETE",
    }),
  extractGraph: (documentId: number) =>
    request<GraphData>(`/documents/${documentId}/extract-graph`, { method: "POST" }),
  getGraph: (documentId: number) => request<GraphData>(`/documents/${documentId}/graph`),
  generateAgents: (documentId: number, maxAgents: number) =>
    request<{
      profiles: AgentProfile[];
      errors: { entity: string; error: string }[];
      skipped: { name?: string; reason: string }[];
    }>(
      `/documents/${documentId}/agents/generate`,
      {
        method: "POST",
        body: JSON.stringify({ max_agents: maxAgents }),
      },
    ),
  getAgents: (documentId: number) => request<AgentProfile[]>(`/documents/${documentId}/agents`),
  runSimulation: (documentId: number, topic: string, rounds: number, maxAgents: number) =>
    request<{ logs: SimulationLog[] }>(`/documents/${documentId}/simulate`, {
      method: "POST",
      body: JSON.stringify({ topic, rounds, max_agents: maxAgents }),
    }),
  runSimulationRound: (
    documentId: number,
    topic: string,
    round: number,
    totalRounds: number,
    maxAgents: number,
    reset: boolean,
  ) =>
    request<{ logs: SimulationLog[]; completed_round: number }>(`/documents/${documentId}/simulate/round`, {
      method: "POST",
      body: JSON.stringify({ topic, round, total_rounds: totalRounds, max_agents: maxAgents, reset }),
    }),
  getLogs: (documentId: number) => request<SimulationLog[]>(`/documents/${documentId}/logs`),
  generateReport: (documentId: number, topic: string) =>
    request<Report>(`/documents/${documentId}/report`, {
      method: "POST",
      body: JSON.stringify({ topic }),
    }),
  getLatestReport: (documentId: number) =>
    request<Report | null>(`/documents/${documentId}/report/latest`),
  runPipeline: (filename: string, content: string, topic: string, rounds: number, maxAgents: number) =>
    request<PipelineResponse>("/pipeline", {
      method: "POST",
      body: JSON.stringify({ filename, content, topic, rounds, max_agents: maxAgents }),
    }),
};
