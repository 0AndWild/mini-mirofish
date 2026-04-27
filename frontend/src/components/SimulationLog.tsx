import type { SimulationLog as SimulationLogType } from "../types";

type Props = {
  logs: SimulationLogType[];
};

export function SimulationLog({ logs }: Props) {
  if (!logs.length) {
    return (
      <div className="empty-state">
        <h3>Simulation Log</h3>
        <p>Run Simulation을 실행하면 라운드별 상호작용 로그가 쌓입니다.</p>
      </div>
    );
  }

  const grouped = logs.reduce<Record<number, SimulationLogType[]>>((acc, log) => {
    acc[log.round] = acc[log.round] ?? [];
    acc[log.round].push(log);
    return acc;
  }, {});

  return (
    <div className="chat-scroll">
      <div className="chat-timeline">
      {Object.entries(grouped).map(([round, roundLogs]) => (
        <section className="chat-round" key={round}>
          <h3>Round {round}</h3>
          {roundLogs.map((log) => (
            <article className="chat-message" key={`${log.round}-${log.id}-${log.agent_name}`}>
              <div className="chat-avatar">{initials(log.agent_name)}</div>
              <div className="chat-bubble">
                <div className="chat-meta">
                  <strong>{log.agent_name}</strong>
                  <span className={`action-badge action-${log.action}`}>{log.action}</span>
                  <time>{log.created_at ? new Date(log.created_at).toLocaleString() : ""}</time>
                </div>
                <p>{log.content}</p>
              </div>
            </article>
          ))}
        </section>
      ))}
      </div>
    </div>
  );
}

function initials(name: string) {
  return name.trim().slice(0, 2).toUpperCase();
}
