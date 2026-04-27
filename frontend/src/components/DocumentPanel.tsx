import { FileUp, History, Layers, Link, Play, Plus, RefreshCw, Save, ScrollText, Trash2, Users, Waypoints } from "lucide-react";

import { PipelineProgress, type PipelineStage } from "./AllView";
import type { DocumentRecord } from "../types";

type Props = {
  filename: string;
  content: string;
  inputMode: "text" | "file" | "url";
  newsUrl: string;
  topic: string;
  rounds: number;
  maxAgents: number;
  documentId: number | null;
  currentStage: PipelineStage;
  completedStages: PipelineStage[];
  loading: string | null;
  error: string | null;
  onFilenameChange: (value: string) => void;
  onContentChange: (value: string) => void;
  onInputModeChange: (value: "text" | "file" | "url") => void;
  onNewsUrlChange: (value: string) => void;
  onTopicChange: (value: string) => void;
  onRoundsChange: (value: number) => void;
  onMaxAgentsChange: (value: number) => void;
  onFileUpload: (file: File) => void;
  onCreateDocument: () => void;
  onExtractGraph: () => void;
  onGenerateAgents: () => void;
  onRunSimulation: () => void;
  onGenerateReport: () => void;
  onRunPipeline: () => void;
  onNew: () => void;
};

type HistoryProps = {
  documents: DocumentRecord[];
  documentId: number | null;
  loading: string | null;
  onRefreshDocuments: () => void;
  onLoadDocument: (documentId: number) => void;
  onDeleteDocument: (documentId: number) => void;
};

export function DocumentPanel({
  filename,
  content,
  inputMode,
  newsUrl,
  topic,
  rounds,
  maxAgents,
  documentId,
  currentStage,
  completedStages,
  loading,
  error,
  onFilenameChange,
  onContentChange,
  onInputModeChange,
  onNewsUrlChange,
  onTopicChange,
  onRoundsChange,
  onMaxAgentsChange,
  onFileUpload,
  onCreateDocument,
  onExtractGraph,
  onGenerateAgents,
  onRunSimulation,
  onGenerateReport,
  onRunPipeline,
  onNew,
}: Props) {
  return (
    <aside className="control-panel seed-panel">
      <div className="panel-heading split-heading">
        <div>
          <span className="kicker">Seed material</span>
          <h2>문서와 시뮬레이션 조건</h2>
        </div>
        <button className="new-button" onClick={onNew} disabled={Boolean(loading)} type="button">
          <Plus size={15} />
          New
        </button>
      </div>

      {error ? <div className="alert">{error}</div> : null}

      <div className="mode-switch" role="tablist" aria-label="Document input mode">
        <button
          className={inputMode === "text" ? "active" : ""}
          onClick={() => onInputModeChange("text")}
          type="button"
        >
          Text
        </button>
        <button
          className={inputMode === "file" ? "active" : ""}
          onClick={() => onInputModeChange("file")}
          type="button"
        >
          File
        </button>
        <button
          className={inputMode === "url" ? "active" : ""}
          onClick={() => onInputModeChange("url")}
          type="button"
        >
          URL
        </button>
      </div>

      {inputMode === "text" ? (
        <>
          <label className="field">
            <span>Document title</span>
            <input
              value={filename}
              onChange={(event) => onFilenameChange(event.target.value)}
              placeholder="예: news-ai-regulation.md"
            />
          </label>

          <label className="field">
            <span>Document content</span>
            <textarea
              value={content}
              onChange={(event) => onContentChange(event.target.value)}
              rows={12}
              placeholder="뉴스 본문이나 Markdown을 붙여넣으세요."
            />
          </label>
        </>
      ) : inputMode === "file" ? (
        <>
          <label className="field file-field">
            <span>Upload TXT/MD</span>
            <input
              type="file"
              accept=".txt,.md,.markdown,text/plain,text/markdown"
              onChange={(event) => {
                const file = event.target.files?.[0];
                if (file) onFileUpload(file);
              }}
            />
          </label>
          <div className="selected-file">
            <span>Selected file</span>
            <strong>{filename || "none"}</strong>
            <small>{content ? `${content.length.toLocaleString()} characters loaded` : "TXT, MD, Markdown 파일을 선택하세요."}</small>
          </div>
        </>
      ) : (
        <>
          <label className="field">
            <span>News URL</span>
            <input
              value={newsUrl}
              onChange={(event) => onNewsUrlChange(event.target.value)}
              placeholder="https://example.com/news/article"
            />
          </label>
          <div className="selected-file">
            <span>URL mode</span>
            <strong>{newsUrl || "none"}</strong>
            <small>Register를 누르면 링크에서 본문을 추출하고 LLM으로 정리한 뒤 파일로 저장합니다.</small>
          </div>
        </>
      )}

      <label className="field">
        <span>Topic</span>
        <input
          value={topic}
          onChange={(event) => onTopicChange(event.target.value)}
          placeholder="예: AI 규제안에 대한 여론 변화"
        />
      </label>

      <div className="numeric-grid">
        <label className="field">
          <span>Rounds</span>
          <input
            type="number"
            min={1}
            max={20}
            value={rounds}
            onChange={(event) => onRoundsChange(Number(event.target.value))}
          />
        </label>
        <label className="field">
          <span className="field-label-with-help">
            Max agents
            <span className="help-tip" tabIndex={0} aria-label="영향력 있는 발화 주체만 최대 이 수만큼 생성됩니다.">
              !
              <span className="help-bubble" role="tooltip">
                영향력 있는 발화 주체만 최대 이 수만큼 생성됩니다.
              </span>
            </span>
          </span>
          <input
            type="number"
            min={1}
            max={12}
            value={maxAgents}
            onChange={(event) => onMaxAgentsChange(Number(event.target.value))}
          />
        </label>
      </div>

      <div className="document-id">
        <span>Current document</span>
        <strong>{documentId ?? "none"}</strong>
      </div>

      <button className="primary-button" onClick={onRunPipeline} disabled={Boolean(loading)}>
        <Play size={18} />
        {loading === "pipeline" ? "Running..." : "Run Full Pipeline"}
      </button>

      <PipelineProgress currentStage={currentStage} completedStages={completedStages} />

      <div className="step-grid">
        <button onClick={onCreateDocument} disabled={Boolean(loading)}>
          <Save size={16} />
          Register
        </button>
        <button onClick={onExtractGraph} disabled={Boolean(loading) || !documentId}>
          <Waypoints size={16} />
          Graph
        </button>
        <button onClick={onGenerateAgents} disabled={Boolean(loading) || !documentId}>
          <Users size={16} />
          Agents
        </button>
        <button onClick={onRunSimulation} disabled={Boolean(loading) || !documentId}>
          <Layers size={16} />
          Simulate
        </button>
        <button onClick={onGenerateReport} disabled={Boolean(loading) || !documentId}>
          <ScrollText size={16} />
          Report
        </button>
      </div>

      <div className="hint-row">
        {inputMode === "url" ? <Link size={16} /> : <FileUp size={16} />}
        <span>
          {inputMode === "url"
            ? "일부 뉴스 사이트는 로그인, 유료벽, 봇 차단 때문에 본문 추출이 실패할 수 있습니다."
            : "LM Studio Local Server가 실행 중이어야 LLM 단계가 진행됩니다."}
        </span>
      </div>
    </aside>
  );
}

export function HistoryPanel({
  documents,
  documentId,
  loading,
  onRefreshDocuments,
  onLoadDocument,
  onDeleteDocument,
}: HistoryProps) {
  return (
    <aside className="control-panel history-panel">
        <div className="history-header">
          <div>
            <span className="kicker">Saved runs</span>
            <h3>이전 기록</h3>
          </div>
          <button
            className="icon-button"
            onClick={onRefreshDocuments}
            disabled={Boolean(loading)}
            title="Refresh saved runs"
          >
            <RefreshCw size={15} />
          </button>
        </div>
        {documents.length ? (
          <div className="history-list">
            {documents.slice(0, 8).map((document) => (
              <div className={document.id === documentId ? "history-row active" : "history-row"} key={document.id}>
                <button
                  className="history-item"
                  onClick={() => onLoadDocument(document.id)}
                  disabled={Boolean(loading)}
                >
                  <History size={15} />
                  <span>
                    <strong>#{document.id} {document.filename}</strong>
                    <small>{formatDate(document.created_at)}</small>
                  </span>
                </button>
                <button
                  className="history-delete"
                  onClick={() => onDeleteDocument(document.id)}
                  disabled={Boolean(loading)}
                  title="Delete saved run"
                  type="button"
                >
                  <Trash2 size={15} />
                </button>
              </div>
            ))}
          </div>
        ) : (
          <p className="history-empty">아직 저장된 실행 기록이 없습니다.</p>
        )}
    </aside>
  );
}

function formatDate(value: string) {
  if (!value) return "";
  return new Date(value).toLocaleString();
}
