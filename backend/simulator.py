import json

from pydantic import ValidationError

from backend import storage
from backend.agents import generate_agent_profiles, get_context_entities
from backend.llm import call_local_llm_json
from backend.name_rules import PROPER_NOUN_RULES, collect_latin_proper_nouns, merge_protected_names, protected_names_block
from backend.schemas import AgentAction


ALLOWED_ACTIONS = {"post", "reply", "share", "criticize", "support", "question", "clarify"}


def run_simulation(document_id: int, topic: str, rounds: int = 5, max_agents: int = 8) -> dict:
    _ensure_profiles(document_id, max_agents=max_agents)
    storage.clear_simulation_logs(document_id)
    for round_number in range(1, rounds + 1):
        _run_single_round(document_id, topic, round_number, max_agents, rounds)
    return {"logs": storage.get_simulation_logs(document_id)}


def run_simulation_round(
    document_id: int,
    topic: str,
    round_number: int,
    total_rounds: int = 5,
    max_agents: int = 8,
    reset: bool = False,
) -> dict:
    if round_number < 1:
        raise ValueError("round는 1 이상이어야 합니다.")

    _ensure_profiles(document_id, max_agents=max_agents)
    if reset:
        storage.clear_simulation_logs(document_id)
    _run_single_round(document_id, topic, round_number, max_agents, total_rounds)
    return {"logs": storage.get_simulation_logs(document_id), "completed_round": round_number}


def _ensure_profiles(document_id: int, max_agents: int = 8) -> None:
    profiles = storage.get_agent_profiles(document_id)
    if not profiles:
        generated = generate_agent_profiles(document_id, max_agents=max_agents)
        profiles = generated["profiles"]

    if not profiles:
        raise ValueError("시뮬레이션을 실행할 에이전트 프로필이 없습니다.")


def _run_single_round(
    document_id: int,
    topic: str,
    round_number: int,
    max_agents: int,
    total_rounds: int,
) -> None:
    document = storage.get_document(document_id)
    graph = storage.get_graph(document_id)
    profiles = storage.get_agent_profiles(document_id)
    active_profiles = profiles[:max_agents]
    round_focus = _round_focus(topic, round_number, total_rounds)
    context_entities = get_context_entities(
        document_id,
        agent_names=[profile["name"] for profile in active_profiles],
    )
    protected_names = _protected_names(active_profiles, context_entities, graph, document["content"])
    for profile in active_profiles:
        recent_logs = storage.get_simulation_logs(document_id)[-15:]
        prompt = f"""
너는 사회 시뮬레이션 속 에이전트다.

시뮬레이션 주제:
{topic}

이번 라운드 포커스:
{json.dumps(round_focus, ensure_ascii=False, indent=2)}

너의 프로필:
{json.dumps(profile, ensure_ascii=False, indent=2)}

주요 배경 요소:
{json.dumps(context_entities, ensure_ascii=False, indent=2)}

{protected_names_block(protected_names)}

최근 시뮬레이션 로그:
{json.dumps(_compact_recent_logs(recent_logs), ensure_ascii=False, indent=2)}

이번 라운드에서 너의 다음 행동을 하나 생성하라.

조건:
- 짧은 소셜미디어 게시글처럼 작성한다.
- 다른 에이전트의 주장에 반응해도 된다.
- 반드시 이번 라운드 포커스에 맞는 새 관점, 새 근거, 새 다음 행동을 포함한다.
- 최근 시뮬레이션 로그와 같은 문장, 같은 결론, 같은 말투를 반복하지 않는다.
- 이전 라운드에서 이미 말한 내용을 다시 말해야 한다면 새로운 이유나 반응을 덧붙인다.
- 너의 프로필에 맞는 입장에서만 말하고, 다른 에이전트의 조직/역할을 자신의 것처럼 말하지 않는다.
- 주요 배경 요소는 직접 발화하는 에이전트가 아니라, 발화의 대상/원인/쟁점/리스크/기회로만 활용한다.
- {PROPER_NOUN_RULES}
- action은 post, reply, share, criticize, support, question, clarify 중 하나다.
- content는 입력 자료나 에이전트 프로필이 영어이거나 다른 언어여도 반드시 자연스러운 한국어로 작성한다.
- content는 1~3문장으로 작성한다.
- 반드시 JSON object만 출력한다.
- markdown, code fence, 설명문은 출력하지 마라.

출력 형식:
{{
  "action": "...",
  "content": "..."
}}
""".strip()
        try:
            parsed = call_local_llm_json(prompt, temperature=0.45)
            action = AgentAction.model_validate(parsed)
            action_name = action.action if action.action in ALLOWED_ACTIONS else "post"
            content = action.content
        except (ValueError, ValidationError, RuntimeError) as exc:
            action_name = "clarify"
            content = f"응답 생성에 실패했습니다: {exc}"

        storage.save_simulation_log(
            document_id=document_id,
            round=round_number,
            agent_name=profile["name"],
            action=action_name,
            content=content,
        )


def _round_focus(topic: str, round_number: int, total_rounds: int) -> dict:
    total = max(1, total_rounds)
    current = max(1, min(round_number, total))
    progress = current / total

    if current == 1:
        stage = "초기 입장 형성"
        objective = "자신의 이해관계와 우선순위를 밝히고, 주제에 대한 첫 입장을 제시한다."
        required_move = "핵심 우려 또는 기대를 하나만 선명하게 제시한다."
    elif current == total:
        stage = "마무리 전망과 다음 행동"
        objective = "지금까지의 충돌을 바탕으로 다음 행동, 조건부 타협, 남은 리스크를 제시한다."
        required_move = "앞선 라운드와 다른 구체적 후속 행동이나 판단 기준을 말한다."
    elif progress <= 0.4:
        stage = "상호 반응과 반박"
        objective = "다른 에이전트의 초기 입장 중 하나에 반응하고, 동의 또는 반박 근거를 제시한다."
        required_move = "최근 발화 하나를 선택해 새로운 근거나 질문으로 대응한다."
    elif progress <= 0.75:
        stage = "쟁점 심화와 이해관계 조정"
        objective = "갈등의 비용, 책임, 위험, 기회를 더 구체화하고 자신의 요구 조건을 조정한다."
        required_move = "배경 요소 중 하나를 근거로 조건, 우선순위, 리스크를 구체화한다."
    else:
        stage = "수렴 또는 갈등 고착"
        objective = "타협 가능성과 갈등이 남는 지점을 구분하고, 현실적인 다음 단계를 제안한다."
        required_move = "수용 가능한 조건 또는 끝까지 양보하기 어려운 선을 제시한다."

    return {
        "round": current,
        "total_rounds": total,
        "stage": stage,
        "topic_variation": f"{topic} - {stage}",
        "objective": objective,
        "required_move": required_move,
    }


def _compact_recent_logs(logs):
    compacted = []
    for log in logs[-8:]:
        content = str(log.get("content") or "")
        if len(content) > 140:
            content = content[:137].rstrip() + "..."
        compacted.append(
            {
                "round": log.get("round"),
                "agent_name": log.get("agent_name"),
                "action": log.get("action"),
                "content_summary": content,
            }
        )
    return compacted


def _protected_names(profiles, context_entities, graph, document_content):
    names = []
    for profile in profiles:
        name = profile.get("name")
        if name:
            names.append(name)
    for entity in context_entities:
        name = entity.get("name")
        if name:
            names.append(name)
    for entity in graph.get("entities", []):
        name = entity.get("name")
        if name:
            names.append(name)
    return merge_protected_names(names, collect_latin_proper_nouns(document_content))
