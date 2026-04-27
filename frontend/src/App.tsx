import { useEffect, useMemo, useState } from "react";
import { Activity, CheckCircle2, LayoutDashboard, Loader2, Network, ScrollText, UsersRound, Waypoints } from "lucide-react";

import { api } from "./api";
import { AgentProfiles } from "./components/AgentProfiles";
import { AllView, getPipelineStep, pipelineSteps, type PipelineStage } from "./components/AllView";
import { DocumentPanel, HistoryPanel } from "./components/DocumentPanel";
import { GraphView } from "./components/GraphView";
import { ReportView } from "./components/ReportView";
import { SimulationControls } from "./components/SimulationControls";
import { SimulationLog } from "./components/SimulationLog";
import { StatusBadge } from "./components/StatusBadge";
import type { AgentProfile, DocumentRecord, GraphData, Health, Report, SimulationLog as Log } from "./types";

const sampleDocument = `# AI 규제안 발표

정부는 새로운 AI 규제안을 발표했다. 이 규제안은 고위험 AI 시스템에 대한 사전 심사와 개인정보 보호 의무 강화를 포함한다.

스타트업 협회는 규제안이 초기 기업의 혁신을 저해할 수 있다고 비판했다. 협회는 비용 부담과 출시 지연을 주요 우려로 제기했다.

시민단체는 규제안을 환영했다. 시민단체는 AI 서비스가 개인정보와 차별 문제를 야기할 수 있으므로 강한 감독이 필요하다고 주장했다.

대형 플랫폼 기업은 공식 입장을 유보했지만, 업계 협의체를 통해 세부 기준 완화를 요청할 가능성이 있다.

언론사는 이번 규제안을 산업 경쟁력과 시민 안전 사이의 충돌로 보도하고 있다.`;

const emptyGraph: GraphData = { entities: [], relations: [] };
type InputMode = "text" | "file" | "url";

function App() {
  const [health, setHealth] = useState<Health | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);
  const [filename, setFilename] = useState("sample_policy.md");
  const [content, setContent] = useState(sampleDocument);
  const [inputMode, setInputMode] = useState<InputMode>("text");
  const [newsUrl, setNewsUrl] = useState("");
  const [topic, setTopic] = useState("AI 규제안에 대한 여론 변화");
  const [rounds, setRounds] = useState(3);
  const [maxAgents, setMaxAgents] = useState(5);
  const [documentId, setDocumentId] = useState<number | null>(null);
  const [documents, setDocuments] = useState<DocumentRecord[]>([]);
  const [graph, setGraph] = useState<GraphData>(emptyGraph);
  const [agents, setAgents] = useState<AgentProfile[]>([]);
  const [logs, setLogs] = useState<Log[]>([]);
  const [report, setReport] = useState<Report | null>(null);
  const [tab, setTab] = useState<"all" | "graph" | "agents" | "simulation" | "report">("all");
  const [currentStage, setCurrentStage] = useState<PipelineStage>("idle");
  const [completedStages, setCompletedStages] = useState<PipelineStage[]>([]);
  const [loading, setLoading] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .health()
      .then((value) => {
        setHealth(value);
        setHealthError(null);
      })
      .catch((err: Error) => setHealthError(err.message));
  }, []);

  useEffect(() => {
    refreshDocuments(true);
  }, []);

  useEffect(() => {
    if (loading !== "simulation" || !documentId) return;
    const timer = window.setInterval(() => {
      api.getLogs(documentId).then(setLogs).catch(() => undefined);
    }, 2000);
    return () => window.clearInterval(timer);
  }, [documentId, loading]);

  const tabs = useMemo(
    () => [
      {
        id: "all" as const,
        label: "All",
        icon: LayoutDashboard,
        count: completedStages.length,
      },
      { id: "graph" as const, label: "Knowledge Graph", icon: Waypoints, count: graph.entities.length },
      { id: "agents" as const, label: "Agent Profiles", icon: UsersRound, count: agents.length },
      { id: "simulation" as const, label: "Simulation", icon: Network, count: logs.length },
      { id: "report" as const, label: "Report", icon: ScrollText, count: report ? 1 : 0 },
    ],
    [agents.length, completedStages.length, graph.entities.length, logs.length, report],
  );

  async function guarded<T>(name: string, task: () => Promise<T>): Promise<T | null> {
    setLoading(name);
    setError(null);
    try {
      return await task();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
      return null;
    } finally {
      setLoading(null);
    }
  }

  async function refreshDocuments(loadLatest = false) {
    const records = await guarded("history", () => api.listDocuments());
    if (!records) return;
    setDocuments(records);
    if (loadLatest && records.length && !documentId) {
      await loadDocument(records[0].id);
    }
  }

  async function deleteDocument(id: number) {
    const target = documents.find((document) => document.id === id);
    const label = target ? `#${target.id} ${target.filename}` : `#${id}`;
    if (!window.confirm(`${label} 기록과 연결된 데이터를 삭제할까요?`)) return;

    const deleted = await guarded("history", () => api.deleteDocument(id));
    if (!deleted) return;

    setDocuments((previous) => previous.filter((document) => document.id !== id));
    if (documentId === id) {
      startNewRun();
    }
  }

  async function loadDocument(id: number) {
    const loaded = await guarded("history", async () => {
      const [document, graphData, agentData, logData, reportData] = await Promise.all([
        api.getDocument(id),
        api.getGraph(id),
        api.getAgents(id),
        api.getLogs(id),
        api.getLatestReport(id),
      ]);
      return { document, graphData, agentData, logData, reportData };
    });

    if (!loaded) return;
    setDocumentId(loaded.document.id);
    setInputMode("text");
    setNewsUrl("");
    setFilename(loaded.document.filename);
    setContent(loaded.document.content);
    setGraph(loaded.graphData);
    setAgents(loaded.agentData);
    setLogs(loaded.logData);
    setReport(loaded.reportData);
    setCurrentStage("idle");
    setCompletedStages(inferCompletedStages(loaded.graphData, loaded.agentData, loaded.logData, loaded.reportData));
    setTab("all");
  }

  function validateInput() {
    if (inputMode === "url") {
      if (!newsUrl.trim()) throw new Error("뉴스 URL을 입력하세요.");
      if (!topic.trim()) throw new Error("시뮬레이션 topic을 입력하세요.");
      return;
    }
    if (!filename.trim()) throw new Error(inputMode === "file" ? "파일을 선택하세요." : "문서 제목을 입력하세요.");
    if (!content.trim()) throw new Error(inputMode === "file" ? "파일 내용을 읽을 수 없습니다." : "문서 내용을 입력하세요.");
    if (!topic.trim()) throw new Error("시뮬레이션 topic을 입력하세요.");
  }

  async function createDocumentFromInput() {
    validateInput();
    if (inputMode === "url") {
      const doc = await api.createDocumentFromUrl(newsUrl);
      setFilename(doc.filename);
      setContent(doc.content);
      return doc;
    }
    return api.createDocument(filename, content);
  }

  async function createDocument() {
    setCurrentStage("document");
    const doc = await guarded("document", async () => {
      return createDocumentFromInput();
    });
    if (doc) {
      setDocumentId(doc.id);
      setGraph(emptyGraph);
      setAgents([]);
      setLogs([]);
      setReport(null);
      setCompletedStages(["document"]);
      setCurrentStage("idle");
      refreshDocuments();
    } else {
      setCurrentStage("idle");
    }
  }

  async function ensureDocument() {
    if (documentId) return documentId;
    const doc = await guarded("document", async () => {
      return createDocumentFromInput();
    });
    if (!doc) return null;
    setDocumentId(doc.id);
    setCompletedStages(["document"]);
    return doc.id;
  }

  async function extractGraph() {
    const id = await ensureDocument();
    if (!id) return;
    setCurrentStage("graph");
    const data = await guarded("graph", () => api.extractGraph(id));
    if (data) {
      if (!data.entities.length) {
        setError("그래프 추출 결과가 비어 있습니다. LM Studio 설정을 확인한 뒤 다시 실행하세요.");
        setCurrentStage("idle");
        return;
      }
      setGraph(data);
      markCompleted("graph");
      setTab("graph");
    }
    setCurrentStage("idle");
  }

  async function generateAgents() {
    const id = await ensureDocument();
    if (!id) return;
    setCurrentStage("agents");
    const data = await guarded("agents", () => api.generateAgents(id, maxAgents));
    if (data) {
      setAgents(data.profiles);
      markCompleted("agents");
      setTab("agents");
    }
    setCurrentStage("idle");
  }

  async function runSimulation() {
    const id = await ensureDocument();
    if (!id) return;
    setCurrentStage("simulation");
    setLogs([]);
    const data = await guarded("simulation", () => runSimulationRounds(id));
    if (data) {
      setLogs(data.logs);
      markCompleted("simulation");
      setTab("simulation");
    }
    setCurrentStage("idle");
  }

  async function generateReport() {
    const id = await ensureDocument();
    if (!id) return;
    setCurrentStage("report");
    const data = await guarded("report", () => api.generateReport(id, topic));
    if (data) {
      setReport(data);
      markCompleted("report");
      setTab("report");
    }
    setCurrentStage("idle");
  }

  async function runPipeline() {
    const result = await guarded("pipeline", async () => {
      validateInput();
      setTab("all");
      setDocumentId(null);
      setGraph(emptyGraph);
      setAgents([]);
      setLogs([]);
      setReport(null);
      setCompletedStages([]);

      setCurrentStage("document");
      const document = await createDocumentFromInput();
      setDocumentId(document.id);
      setCompletedStages(["document"]);

      setCurrentStage("graph");
      const graphData = await api.extractGraph(document.id);
      setGraph(graphData);
      setCompletedStages(["document", "graph"]);

      setCurrentStage("agents");
      const agentData = await api.generateAgents(document.id, maxAgents);
      setAgents(agentData.profiles);
      setCompletedStages(["document", "graph", "agents"]);

      setCurrentStage("simulation");
      setLogs([]);
      const simulationData = await runSimulationRounds(document.id);
      setLogs(simulationData.logs);
      setCompletedStages(["document", "graph", "agents", "simulation"]);

      setCurrentStage("report");
      const reportData = await api.generateReport(document.id, topic);
      setReport(reportData);
      setCompletedStages(["document", "graph", "agents", "simulation", "report"]);
      setCurrentStage("done");
      return { documentId: document.id };
    });
    if (result) {
      setTab("all");
      refreshDocuments();
    } else {
      setCurrentStage("idle");
    }
  }

  function markCompleted(stage: PipelineStage) {
    setCompletedStages((previous) => (previous.includes(stage) ? previous : [...previous, stage]));
  }

  async function runSimulationRounds(id: number) {
    let latest: { logs: Log[] } = { logs: [] };
    for (let round = 1; round <= rounds; round += 1) {
      const result = await api.runSimulationRound(id, topic, round, rounds, maxAgents, round === 1);
      latest = { logs: result.logs };
      setLogs(result.logs);
      setTab("simulation");
    }
    return latest;
  }

  function uploadFile(file: File) {
    setInputMode("file");
    setFilename(file.name);
    file.text().then(setContent).catch((err: Error) => setError(err.message));
  }

  function changeInputMode(mode: InputMode) {
    setInputMode(mode);
    setDocumentId(null);
    setGraph(emptyGraph);
    setAgents([]);
    setLogs([]);
    setReport(null);
    setCompletedStages([]);
    setCurrentStage("idle");
    setError(null);
    if (mode === "file") {
      setFilename("");
      setContent("");
    } else if (mode === "url") {
      setFilename("");
      setContent("");
    }
  }

  function startNewRun() {
    setFilename("");
    setContent("");
    setInputMode("text");
    setNewsUrl("");
    setTopic("");
    setRounds(3);
    setMaxAgents(5);
    setDocumentId(null);
    setGraph(emptyGraph);
    setAgents([]);
    setLogs([]);
    setReport(null);
    setCompletedStages([]);
    setCurrentStage("idle");
    setLoading(null);
    setError(null);
    setTab("all");
  }

  return (
    <main className="app-shell">
      <header className="topbar">
        <div>
          <h1>mini-mirofish</h1>
        </div>
        <StatusBadge health={health} error={healthError} />
      </header>

      <WorkflowStatusBar
        currentStage={currentStage}
        completedStages={completedStages}
        loading={loading}
        documentId={documentId}
      />

      <div className="workspace">
        <div className="left-rail">
          <DocumentPanel
            filename={filename}
            content={content}
            inputMode={inputMode}
            newsUrl={newsUrl}
            topic={topic}
            rounds={rounds}
            maxAgents={maxAgents}
            documentId={documentId}
            currentStage={currentStage}
            completedStages={completedStages}
            loading={loading}
            error={error}
            onFilenameChange={setFilename}
            onContentChange={setContent}
            onInputModeChange={changeInputMode}
            onNewsUrlChange={setNewsUrl}
            onTopicChange={setTopic}
            onRoundsChange={setRounds}
            onMaxAgentsChange={setMaxAgents}
            onFileUpload={uploadFile}
            onCreateDocument={createDocument}
            onExtractGraph={extractGraph}
            onGenerateAgents={generateAgents}
            onRunSimulation={runSimulation}
            onGenerateReport={generateReport}
            onRunPipeline={runPipeline}
            onNew={startNewRun}
          />
          <HistoryPanel
            documents={documents}
            documentId={documentId}
            loading={loading}
            onRefreshDocuments={() => refreshDocuments()}
            onLoadDocument={loadDocument}
            onDeleteDocument={deleteDocument}
          />
        </div>

        <section className="result-panel">
          <nav className="tabs" aria-label="Result views">
            {tabs.map((item) => {
              const Icon = item.icon;
              return (
                <button
                  key={item.id}
                  className={tab === item.id ? "active" : ""}
                  onClick={() => setTab(item.id)}
                >
                  <Icon size={17} />
                  <span>{item.label}</span>
                  <small>{item.count}</small>
                </button>
              );
            })}
          </nav>

          <div className="tab-surface">
            {tab === "all" ? (
              <AllView
                graph={graph}
                agents={agents}
                logs={logs}
                report={report}
                currentStage={currentStage}
                completedStages={completedStages}
                documentId={documentId}
                loading={loading}
                onGenerateReport={generateReport}
              />
            ) : null}
            {tab === "graph" ? <GraphView graph={graph} /> : null}
            {tab === "agents" ? <AgentProfiles agents={agents} /> : null}
            {tab === "simulation" ? (
              <>
                <SimulationControls
                  topic={topic}
                  rounds={rounds}
                  maxAgents={maxAgents}
                  logCount={logs.length}
                  loading={loading === "simulation"}
                  disabled={!documentId}
                  onTopicChange={setTopic}
                  onRoundsChange={setRounds}
                  onMaxAgentsChange={setMaxAgents}
                  onRun={runSimulation}
                />
                <SimulationLog logs={logs} />
              </>
            ) : null}
            {tab === "report" ? (
              <ReportView
                report={report}
                disabled={!documentId}
                loading={loading === "report"}
                onGenerate={generateReport}
              />
            ) : null}
          </div>
        </section>
      </div>
    </main>
  );
}

function inferCompletedStages(
  graph: GraphData,
  agents: AgentProfile[],
  logs: Log[],
  report: Report | null,
): PipelineStage[] {
  const stages: PipelineStage[] = ["document"];
  if (graph.entities.length || graph.relations.length) stages.push("graph");
  if (agents.length) stages.push("agents");
  if (logs.length) stages.push("simulation");
  if (report) stages.push("report");
  return stages;
}

export default App;

function WorkflowStatusBar({
  currentStage,
  completedStages,
  loading,
  documentId,
}: {
  currentStage: PipelineStage;
  completedStages: PipelineStage[];
  loading: string | null;
  documentId: number | null;
}) {
  const total = pipelineSteps.length;
  const completedCount = currentStage === "done" ? total : pipelineSteps.filter((step) => completedStages.includes(step.id)).length;
  const progress = Math.round((completedCount / total) * 100);
  const activeStep = getPipelineStep(currentStage);
  const isWorking = Boolean(loading) && currentStage !== "idle" && currentStage !== "done";

  let title = "Ready";
  let description = "Seed material을 등록하거나 Run Full Pipeline을 실행하세요.";
  if (currentStage === "done") {
    title = "Pipeline complete";
    description = `${total}/${total} 단계 완료 · 결과를 확인할 수 있습니다.`;
  } else if (isWorking && activeStep) {
    title = `${activeStep.label} 진행 중`;
    description = activeStep.description;
  } else if (loading === "history") {
    title = "이전 기록을 불러오는 중";
    description = "저장된 실행 결과를 DB에서 가져오고 있습니다.";
  } else if (completedCount > 0) {
    title = "다음 단계를 기다리는 중";
    description = `${completedCount}/${total} 단계 완료${documentId ? ` · document #${documentId}` : ""}`;
  }

  return (
    <section className={`workflow-status ${isWorking ? "working" : ""}`}>
      <div className="workflow-status-main">
        <span className="workflow-status-icon">
          {isWorking ? <Loader2 size={18} /> : currentStage === "done" ? <CheckCircle2 size={18} /> : <Activity size={18} />}
        </span>
        <div>
          <span className="kicker">Current work</span>
          <strong>{title}</strong>
          <small>{description}</small>
        </div>
      </div>
      <div className="workflow-meter" aria-label={`Pipeline progress ${progress}%`}>
        <span style={{ width: `${isWorking && activeStep ? Math.max(progress, 8) : progress}%` }} />
      </div>
    </section>
  );
}
