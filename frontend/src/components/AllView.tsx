import { Check, Circle, Loader2 } from "lucide-react";

import { AgentProfiles } from "./AgentProfiles";
import { GraphView } from "./GraphView";
import { ReportView } from "./ReportView";
import { SimulationLog } from "./SimulationLog";
import type { AgentProfile, GraphData, Report, SimulationLog as Log } from "../types";

export type PipelineStage = "idle" | "document" | "graph" | "agents" | "simulation" | "report" | "done";

export const pipelineSteps: { id: PipelineStage; label: string; description: string }[] = [
  { id: "document", label: "Document", description: "문서를 DB에 저장" },
  { id: "graph", label: "Graph", description: "엔티티와 관계 추출" },
  { id: "agents", label: "Agents", description: "에이전트 프로필 생성" },
  { id: "simulation", label: "Simulation", description: "라운드별 대화 실행" },
  { id: "report", label: "Report", description: "Markdown 리포트 생성" },
];

export function getPipelineStep(stage: PipelineStage) {
  return pipelineSteps.find((step) => step.id === stage);
}

type Props = {
  graph: GraphData;
  agents: AgentProfile[];
  logs: Log[];
  report: Report | null;
  currentStage: PipelineStage;
  completedStages: PipelineStage[];
  documentId: number | null;
  loading: string | null;
  onGenerateReport: () => void;
};

export function AllView({
  graph,
  agents,
  logs,
  report,
  currentStage,
  completedStages,
  documentId,
  loading,
  onGenerateReport,
}: Props) {
  return (
    <div className="all-view">
      <PipelineProgress currentStage={currentStage} completedStages={completedStages} />

      <section className="all-section">
        <SectionHeader
          title="Knowledge Graph"
          meta={`${graph.entities.length} entities · ${graph.relations.length} relations`}
        />
        <GraphView graph={graph} />
      </section>

      <section className="all-section">
        <SectionHeader title="Agent Profiles" meta={`${agents.length} agents`} />
        <AgentProfiles agents={agents} />
      </section>

      <section className="all-section">
        <SectionHeader title="Simulation" meta={`${logs.length} messages`} />
        <SimulationLog logs={logs} />
      </section>

      <section className="all-section">
        <ReportView
          report={report}
          disabled={!documentId}
          loading={loading === "report"}
          onGenerate={onGenerateReport}
        />
      </section>
    </div>
  );
}

export function PipelineProgress({
  currentStage,
  completedStages,
}: {
  currentStage: PipelineStage;
  completedStages: PipelineStage[];
}) {
  return (
    <div className="pipeline-progress">
      {pipelineSteps.map((step) => {
        const done = completedStages.includes(step.id) || currentStage === "done";
        const active = currentStage === step.id;
        return (
          <div className={`pipeline-step ${done ? "done" : ""} ${active ? "active" : ""}`} key={step.id}>
            <span className="pipeline-step-icon">
              {done ? <Check size={15} /> : active ? <Loader2 size={15} /> : <Circle size={15} />}
            </span>
            <span>
              <strong>{step.label}</strong>
              <small>{step.description}</small>
            </span>
          </div>
        );
      })}
    </div>
  );
}

function SectionHeader({ title, meta }: { title: string; meta: string }) {
  return (
    <div className="all-section-header">
      <h3>{title}</h3>
      <span>{meta}</span>
    </div>
  );
}
