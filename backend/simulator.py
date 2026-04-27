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
    context_entities = get_context_entities(
        document_id,
        agent_names=[profile["name"] for profile in active_profiles],
    )
    protected_names = _protected_names(active_profiles, context_entities, graph, document["content"])
    round_logs = storage.get_simulation_logs(document_id)[-15:]
    round_focus = _generate_round_focus(
        topic=topic,
        round_number=round_number,
        total_rounds=total_rounds,
        document_content=document["content"],
        graph=graph,
        profiles=active_profiles,
        context_entities=context_entities,
        recent_logs=round_logs,
        protected_names=protected_names,
    )
    for profile in active_profiles:
        all_logs = storage.get_simulation_logs(document_id)
        previous_round_logs = [log for log in all_logs if log.get("round") != round_number]
        current_round_logs = [log for log in all_logs if log.get("round") == round_number]
        interaction_instruction = _interaction_instruction(profile, active_profiles, current_round_logs)
        prompt = f"""
너는 사회 시뮬레이션 속 에이전트다. 이 시뮬레이션은 독립 게시글 모음이 아니라 에이전트들이 서로 의견을 주고받는 대화다.

시뮬레이션 주제:
{topic}

현재 발화자:
{profile["name"]}

이번 라운드 포커스:
{json.dumps(round_focus, ensure_ascii=False, indent=2)}

너의 프로필:
{json.dumps(profile, ensure_ascii=False, indent=2)}

주요 배경 요소:
{json.dumps(context_entities, ensure_ascii=False, indent=2)}

참여 에이전트:
{json.dumps(_participant_brief(active_profiles), ensure_ascii=False, indent=2)}

{protected_names_block(protected_names)}

지난 라운드 흐름:
{json.dumps(_compact_recent_logs(previous_round_logs), ensure_ascii=False, indent=2)}

현재 라운드에서 이미 나온 발화:
{json.dumps(_compact_recent_logs(current_round_logs), ensure_ascii=False, indent=2)}

상호작용 지시:
{interaction_instruction}

이번 라운드에서 너의 다음 발화를 하나 생성하라.

조건:
- 짧은 대화형 소셜미디어 발화처럼 작성한다.
- 너는 현재 발화자다. 진행자, 인터뷰어, 해설자처럼 말하지 않는다.
- 자기 자신에게 질문하지 않는다.
- 자기 이름을 content에 쓰지 않는다. 자신의 입장은 "저는" 또는 조직이면 "우리는" 관점으로 말한다.
- 현재 라운드에 앞선 발화가 있으면 반드시 그중 한 agent의 주장, 질문, 전제, 우려 중 하나에 직접 반응한다.
- 현재 라운드의 첫 발화라면 먼저 자신의 입장과 근거를 말한다. 필요할 때만 다른 agent 한 명에게 질문, 요구, 반박 가능 지점 중 하나를 던진다.
- 발화 안에서 가능하면 반응 대상 agent 이름을 정확히 언급한다.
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


def _generate_round_focus(
    topic,
    round_number,
    total_rounds,
    document_content,
    graph,
    profiles,
    context_entities,
    recent_logs,
    protected_names,
):
    total = max(1, total_rounds)
    current = max(1, min(round_number, total))
    graph_brief = {
        "entities": graph.get("entities", [])[:12],
        "relations": graph.get("relations", [])[:16],
    }
    profile_brief = [
        {
            "name": profile.get("name"),
            "stance": profile.get("stance"),
            "goals": profile.get("goals", [])[:3],
        }
        for profile in profiles
    ]
    prompt = f"""
현재 문서와 시뮬레이션 상태를 보고 이번 라운드의 동적 목표를 정해라.
고정된 라운드 템플릿이나 미리 정한 단계명을 사용하지 말고, 입력 자료의 실제 갈등과 최근 대화 흐름에서 자연스럽게 다음 논점을 도출한다.

시뮬레이션 주제:
{topic}

라운드:
{current} / {total}

문서 일부:
{document_content[:3000]}

그래프 요약:
{json.dumps(graph_brief, ensure_ascii=False, indent=2)}

에이전트 요약:
{json.dumps(profile_brief, ensure_ascii=False, indent=2)}

주요 배경 요소:
{json.dumps(context_entities, ensure_ascii=False, indent=2)}

최근 시뮬레이션 로그:
{json.dumps(_compact_recent_logs(recent_logs), ensure_ascii=False, indent=2)}

{protected_names_block(protected_names)}

조건:
- {PROPER_NOUN_RULES}
- 이전 라운드에서 반복된 표현이나 결론을 피하도록 이번 라운드의 초점을 잡는다.
- 모든 에이전트가 같은 말을 하지 않도록, 각자 다른 이해관계로 반응할 여지가 있는 논점을 고른다.
- stage는 이 문서에 특화된 짧은 한국어 이름으로 작성한다.
- topic_variation은 원래 주제를 유지하되 이번 라운드에서 볼 구체적 하위 쟁점으로 작성한다.
- objective는 이번 라운드에서 대화가 무엇을 밝혀야 하는지 한 문장으로 작성한다.
- required_move는 각 에이전트가 반드시 새롭게 해야 할 발화 움직임을 한 문장으로 작성한다.
- avoid_repeating에는 최근 로그에서 반복하면 안 되는 표현/논지를 1~3개 넣는다.
- 반드시 JSON object만 출력한다.

출력 형식:
{{
  "round": {current},
  "total_rounds": {total},
  "stage": "...",
  "topic_variation": "...",
  "objective": "...",
  "required_move": "...",
  "avoid_repeating": ["..."]
}}
""".strip()

    try:
        parsed = call_local_llm_json(prompt, temperature=0.2)
    except (ValueError, RuntimeError):
        return _fallback_round_focus(topic, current, total, graph, context_entities, recent_logs)

    return _normalize_round_focus(parsed, topic, current, total)


def _normalize_round_focus(value, topic, round_number, total_rounds):
    if not isinstance(value, dict):
        return _fallback_round_focus(topic, round_number, total_rounds, {"relations": []}, [], [])
    stage = str(value.get("stage") or "").strip()
    topic_variation = str(value.get("topic_variation") or "").strip()
    objective = str(value.get("objective") or "").strip()
    required_move = str(value.get("required_move") or "").strip()
    avoid_repeating = value.get("avoid_repeating") or []
    if not isinstance(avoid_repeating, list):
        avoid_repeating = [str(avoid_repeating)]
    return {
        "round": round_number,
        "total_rounds": total_rounds,
        "stage": stage or f"{topic} 관련 쟁점 재구성",
        "topic_variation": topic_variation or topic,
        "objective": objective or "현재 문서와 최근 발화를 바탕으로 새로운 쟁점을 구체화한다.",
        "required_move": required_move or "이전 발화를 반복하지 말고 새 근거 또는 새 반응을 제시한다.",
        "avoid_repeating": [str(item) for item in avoid_repeating[:3] if str(item).strip()],
    }


def _fallback_round_focus(topic, round_number, total_rounds, graph, context_entities, recent_logs):
    relation = next(iter(graph.get("relations", [])), {})
    context = next(iter(context_entities), {})
    relation_label = relation.get("relation") or "문서의 핵심 관계"
    context_name = context.get("name") or relation.get("target") or "주요 배경 요소"
    repeated = [
        log.get("content_summary")
        for log in _compact_recent_logs(recent_logs)[-3:]
        if log.get("content_summary")
    ]
    return {
        "round": round_number,
        "total_rounds": total_rounds,
        "stage": f"{context_name} 중심의 쟁점 전환",
        "topic_variation": f"{topic}에서 {context_name}와 {relation_label}의 영향",
        "objective": f"{context_name}가 각 에이전트의 이해관계와 판단에 어떤 변화를 만드는지 구체화한다.",
        "required_move": "이전 발화를 반복하지 말고 새 근거, 새 질문, 새 조건 중 하나를 제시한다.",
        "avoid_repeating": repeated[:3],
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


def _participant_brief(profiles):
    return [
        {
            "name": profile.get("name"),
            "stance": profile.get("stance"),
            "goals": profile.get("goals", [])[:2],
        }
        for profile in profiles
    ]


def _interaction_instruction(profile, profiles, current_round_logs):
    name = profile.get("name")
    other_agents = [other.get("name") for other in profiles if other.get("name") and other.get("name") != name]
    if current_round_logs:
        latest = current_round_logs[-1]
        latest_agent = latest.get("agent_name")
        latest_content = str(latest.get("content") or "")
        if len(latest_content) > 180:
            latest_content = latest_content[:177].rstrip() + "..."
        return (
            f"방금 {latest_agent}의 발화에 직접 응답한다. "
            f"핵심 발화: {latest_content} "
            "동의, 반박, 질문, 조건 제시 중 하나를 선택해 대화를 앞으로 진행한다."
        )
    if other_agents:
        return (
            f"이번 라운드의 첫 발화다. 진행자처럼 질문만 하지 말고, {name}의 입장에서 먼저 주장과 근거를 말한다. "
            f"필요하면 마지막 문장에서만 {', '.join(other_agents[:3])} 중 한 명에게 구체적인 쟁점이나 질문을 던진다. "
            f"절대 {name}에게 질문하지 않는다."
        )
    return "이번 라운드의 첫 발화다. 자신의 입장에서 핵심 쟁점을 제기하되 다음 행동이나 판단 기준을 포함한다."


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
