import { Activity, CircleAlert, Cpu } from "lucide-react";

import type { Health } from "../types";

type Props = {
  health: Health | null;
  error?: string | null;
};

export function StatusBadge({ health, error }: Props) {
  if (error) {
    return (
      <div className="status status-error">
        <CircleAlert size={16} />
        <span>Backend offline</span>
      </div>
    );
  }

  return (
    <div className="status">
      <Activity size={16} />
      <span>{health?.status ?? "checking"}</span>
      <span className="status-divider" />
      <Cpu size={16} />
      <span>{health?.lm_studio_model ?? "model unknown"}</span>
    </div>
  );
}
