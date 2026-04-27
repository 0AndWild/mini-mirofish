import { RotateCcw } from "lucide-react";

type Props = {
  topic: string;
  rounds: number;
  maxAgents: number;
  logCount: number;
  loading: boolean;
  disabled: boolean;
  onTopicChange: (value: string) => void;
  onRoundsChange: (value: number) => void;
  onMaxAgentsChange: (value: number) => void;
  onRun: () => void;
};

export function SimulationControls({
  topic,
  rounds,
  maxAgents,
  logCount,
  loading,
  disabled,
  onTopicChange,
  onRoundsChange,
  onMaxAgentsChange,
  onRun,
}: Props) {
  return (
    <div className="simulation-controls">
      <div className="inline-fields">
        <label className="field">
          <span>Topic</span>
          <input value={topic} onChange={(event) => onTopicChange(event.target.value)} />
        </label>
        <label className="field compact">
          <span>Rounds</span>
          <input
            type="number"
            min={1}
            max={20}
            value={rounds}
            onChange={(event) => onRoundsChange(Number(event.target.value))}
          />
        </label>
        <label className="field compact">
          <span>Agents</span>
          <input
            type="number"
            min={1}
            max={12}
            value={maxAgents}
            onChange={(event) => onMaxAgentsChange(Number(event.target.value))}
          />
        </label>
      </div>
      <div className="run-row">
        <span>{logCount} logs</span>
        <button onClick={onRun} disabled={disabled || loading}>
          <RotateCcw size={16} />
          {loading ? "Running..." : "Re-run Simulation"}
        </button>
      </div>
    </div>
  );
}

