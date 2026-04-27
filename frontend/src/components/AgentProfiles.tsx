import { UserRound } from "lucide-react";

import type { AgentProfile } from "../types";

type Props = {
  agents: AgentProfile[];
};

export function AgentProfiles({ agents }: Props) {
  if (!agents.length) {
    return (
      <div className="empty-state">
        <h3>Agent Profiles</h3>
        <p>그래프 추출 후 Generate Agents를 실행하면 엔티티 기반 에이전트가 생성됩니다.</p>
      </div>
    );
  }

  return (
    <div className="agent-grid">
      {agents.map((agent) => (
        <article className="agent-card" key={agent.name}>
          <div className="agent-title">
            <UserRound size={18} />
            <h3>{agent.name}</h3>
          </div>
          <p className="persona">{agent.persona}</p>
          <dl>
            <dt>Stance</dt>
            <dd>{agent.stance}</dd>
            <dt>Speaking style</dt>
            <dd>{agent.speaking_style}</dd>
          </dl>
          <ChipList title="Goals" items={agent.goals} />
          <ChipList title="Likely actions" items={agent.likely_actions} />
        </article>
      ))}
    </div>
  );
}

function ChipList({ title, items }: { title: string; items: string[] }) {
  return (
    <div className="chip-section">
      <span>{title}</span>
      <div className="chips">
        {items.map((item) => (
          <small key={item}>{item}</small>
        ))}
      </div>
    </div>
  );
}

