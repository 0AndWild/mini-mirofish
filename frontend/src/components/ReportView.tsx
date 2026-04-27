import { Copy, ScrollText } from "lucide-react";
import rehypeRaw from "rehype-raw";
import remarkGfm from "remark-gfm";
import ReactMarkdown from "react-markdown";

import type { Report } from "../types";

type Props = {
  report: Report | null;
  disabled: boolean;
  loading: boolean;
  onGenerate: () => void;
};

export function ReportView({ report, disabled, loading, onGenerate }: Props) {
  return (
    <div className="report-view">
      <div className="report-toolbar">
        <div>
          <span className="kicker">Markdown report</span>
          <h3>{report?.topic ?? "Report"}</h3>
        </div>
        <div className="toolbar-actions">
          {report?.report ? (
            <button onClick={() => navigator.clipboard.writeText(report.report)}>
              <Copy size={16} />
              Copy
            </button>
          ) : null}
          <button onClick={onGenerate} disabled={disabled || loading}>
            <ScrollText size={16} />
            {loading ? "Generating..." : "Generate"}
          </button>
        </div>
      </div>
      {report?.report ? (
        <div className="markdown-body">
          <ReactMarkdown
            remarkPlugins={[remarkGfm]}
            rehypePlugins={[rehypeRaw]}
            components={{
              table: ({ children }) => (
                <div className="markdown-table-scroll">
                  <table>{children}</table>
                </div>
              ),
            }}
          >
            {report.report}
          </ReactMarkdown>
        </div>
      ) : (
        <div className="empty-state">
          <h3>Report</h3>
          <p>시뮬레이션 후 Generate Report를 실행하면 최종 Markdown 리포트가 표시됩니다.</p>
        </div>
      )}
    </div>
  );
}
