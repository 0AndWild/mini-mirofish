import json
from typing import Dict, List, Tuple

from pydantic import ValidationError

from backend import storage
from backend.config import settings
from backend.llm import call_local_llm_json
from backend.name_rules import PROPER_NOUN_RULES, collect_latin_proper_nouns, merge_protected_names, protected_names_block
from backend.schemas import AgentProfile

AGENT_TYPE_KEYWORDS = (
    "사람",
    "인물",
    "개인",
    "person",
    "people",
    "individual",
    "human",
    "executive",
    "ceo",
    "cto",
    "cfo",
    "founder",
    "co-founder",
    "minister",
    "official",
    "spokesperson",
    "analyst",
    "researcher",
    "expert",
    "professor",
    "lawyer",
    "representative",
    "leader",
    "국가",
    "정부",
    "정부기관",
    "기관",
    "조직",
    "단체",
    "시민단체",
    "회사",
    "기업",
    "협회",
    "노조",
    "정당",
    "의회",
    "부처",
    "군",
    "미디어",
    "언론",
    "기자",
    "특파원",
    "칼럼니스트",
    "앵커",
    "전문가",
    "연구소",
    "대학",
    "투자자",
    "country",
    "government",
    "agency",
    "organization",
    "organisation",
    "company",
    "corporation",
    "association",
    "union",
    "party",
    "congress",
    "parliament",
    "ministry",
    "department",
    "military",
    "media",
    "press",
    "reporter",
    "journalist",
    "correspondent",
    "columnist",
    "anchor",
    "university",
    "investor",
)

CONTEXT_TYPE_KEYWORDS = (
    "정책",
    "법안",
    "규제",
    "사건",
    "이벤트",
    "기술",
    "제품",
    "서비스",
    "장소",
    "지리",
    "지역",
    "해협",
    "시장",
    "가격",
    "공급망",
    "문서",
    "기사",
    "개념",
)

CONTEXT_NAME_KEYWORDS = (
    "AI",
    "인공지능",
    "규제안",
    "법안",
    "정책",
    "전쟁",
    "해협",
    "시장",
    "가격",
    "공급망",
    "파업",
    "회복",
)

AUTHOR_META_KEYWORDS = (
    "작성자",
    "저자",
    "보도한 인물",
    "기사 작성",
    "기사 저자",
    "뉴스 작성",
    "뉴스 저자",
    "바이라인",
    "article author",
    "article writer",
    "news author",
    "news writer",
    "author",
    "byline",
)

ACTIVE_RELATION_KEYWORDS = (
    "ANNOUNCE",
    "ARGUE",
    "ASK",
    "ATTACK",
    "BLOCK",
    "CALL",
    "CLAIM",
    "COMPETE",
    "CRITICIZE",
    "DECIDE",
    "DEMAND",
    "DEPLOY",
    "EXPORT",
    "FILE",
    "INVEST",
    "ANALYZE",
    "EVALUATE",
    "EXPLAIN",
    "OPPOSE",
    "ORGANIZE",
    "PUBLISH",
    "QUOTE",
    "REQUEST",
    "RESPOND",
    "REPORT",
    "SAY",
    "SAID",
    "STATE",
    "STRIKE",
    "SUPPORT",
    "TELL",
    "WARN",
    "WELCOME",
)


def generate_agent_profiles(document_id: int, max_agents: int = 8) -> dict:
    graph = storage.get_graph(document_id)
    candidates, skipped = select_agent_candidates(graph, max_agents=max_agents)
    graph_names = [entity.get("name") for entity in graph.get("entities", [])]
    profiles: List[Dict] = []
    errors: List[Dict] = []

    storage.clear_agent_profiles(document_id)

    for entity in candidates:
        relations = storage.get_entity_relations(document_id, entity["name"])
        protected_names = merge_protected_names(
            graph_names,
            collect_latin_proper_nouns(json.dumps(entity, ensure_ascii=False)),
            collect_latin_proper_nouns(json.dumps(relations, ensure_ascii=False)),
        )
        prompt = f"""
다음 엔티티와 관계를 바탕으로 소셜 시뮬레이션용 에이전트 프로필을 만들어라.

엔티티:
{json.dumps(entity, ensure_ascii=False, indent=2)}

연결 관계:
{json.dumps(relations, ensure_ascii=False, indent=2)}

조건:
- 이 에이전트가 어떤 입장과 목표를 가질지 추론한다.
- 너무 과장하지 말고 문서 근거에 맞게 작성한다.
- 이 엔티티가 직접 발화하거나 행동하는 사회적 주체라는 전제에서만 작성한다.
- name은 반드시 입력 엔티티의 name 값을 그대로 복사한다. 번역, 음역, 축약, 문자 변환을 하지 않는다.
- persona, goals, stance, speaking_style, likely_actions는 한국어로 작성한다.
- {PROPER_NOUN_RULES}
- goals와 likely_actions는 문자열 배열이다.
- 반드시 JSON object만 출력한다.
- markdown, code fence, 설명문은 출력하지 마라.

{protected_names_block(protected_names)}

출력 형식:
{{
  "name": "...",
  "persona": "...",
  "goals": ["..."],
  "stance": "...",
  "speaking_style": "...",
  "likely_actions": ["..."]
}}
""".strip()
        try:
            parsed = call_local_llm_json(prompt)
            profile = AgentProfile.model_validate(parsed).model_dump()
            profile["name"] = entity["name"]
            profiles.append(profile)
        except (ValueError, ValidationError, RuntimeError) as exc:
            errors.append({"entity": entity["name"], "error": str(exc)})

    if profiles:
        storage.save_agent_profiles(document_id, profiles)

    return {"profiles": storage.get_agent_profiles(document_id), "errors": errors, "skipped": skipped}


def select_agent_candidates(graph: Dict, max_agents: int = 8) -> Tuple[List[Dict], List[Dict]]:
    limit = max(1, min(max_agents, settings.default_max_agents * 3))
    scored_candidates = []
    skipped = []

    for entity in graph.get("entities", []):
        score, reason = _agent_candidate_score(entity, graph.get("relations", []))
        if score <= 0:
            skipped.append({"name": entity.get("name"), "reason": reason})
            continue
        scored_candidates.append((score, entity))

    scored_candidates.sort(key=lambda item: (-item[0], str(item[1].get("name") or "")))
    return [entity for _, entity in scored_candidates[:limit]], skipped


def get_context_entities(document_id: int, agent_names: List[str], limit: int = 8) -> List[Dict]:
    graph = storage.get_graph(document_id)
    agent_name_set = set(agent_names)
    scored_contexts = []

    for entity in graph.get("entities", []):
        name = entity.get("name")
        if not name or name in agent_name_set:
            continue
        relations = _relations_for_entity(name, graph.get("relations", []))
        if not relations:
            continue
        score = len(relations)
        if _looks_like_context_entity(entity):
            score += 3
        scored_contexts.append(
            (
                -score,
                str(name),
                {
                    "name": name,
                    "type": entity.get("type"),
                    "description": entity.get("description"),
                    "relations": relations[:5],
                },
            )
        )

    scored_contexts.sort()
    return [context for _, _, context in scored_contexts[:limit]]


def _agent_candidate_score(entity: Dict, relations: List[Dict]) -> Tuple[int, str]:
    name = str(entity.get("name") or "").strip()
    entity_type = str(entity.get("type") or "").strip()
    description = str(entity.get("description") or "").strip()
    searchable = f"{name} {entity_type} {description}"

    if not name:
        return 0, "이름 없음"
    if _contains_any(searchable, AUTHOR_META_KEYWORDS):
        return 0, "기사 작성자/기자 메타데이터"
    if _looks_like_context_entity(entity):
        return 0, "중요 배경 요소"
    if not _contains_any(searchable, AGENT_TYPE_KEYWORDS):
        return 0, "발화 주체로 보기 어려운 타입"

    entity_relations = _relations_for_entity(name, relations)
    if not entity_relations and not _is_person_like(entity):
        return 0, "관계 없음"

    score = len(entity_relations)
    if _is_person_like(entity):
        score += 4
    for relation in entity_relations:
        relation_name = str(relation.get("relation") or "").upper()
        if relation.get("source") == name:
            score += 2
        if _contains_any(relation_name, ACTIVE_RELATION_KEYWORDS):
            score += 3
    return score, "agent"


def _is_person_like(entity: Dict) -> bool:
    searchable = f"{entity.get('name') or ''} {entity.get('type') or ''} {entity.get('description') or ''}"
    return _contains_any(
        searchable,
        (
            "사람",
            "인물",
            "개인",
            "person",
            "individual",
            "executive",
            "ceo",
            "cto",
            "cfo",
            "founder",
            "minister",
            "official",
            "spokesperson",
            "analyst",
            "researcher",
            "expert",
            "professor",
            "lawyer",
            "representative",
            "leader",
            "기자",
            "특파원",
            "칼럼니스트",
            "앵커",
            "reporter",
            "journalist",
            "correspondent",
            "columnist",
            "anchor",
        ),
    )


def _looks_like_context_entity(entity: Dict) -> bool:
    name = str(entity.get("name") or "")
    entity_type = str(entity.get("type") or "")
    searchable = f"{name} {entity_type}"
    if _contains_any(entity_type, CONTEXT_TYPE_KEYWORDS):
        return True
    return _contains_any(name, CONTEXT_NAME_KEYWORDS) and not _contains_any(searchable, AGENT_TYPE_KEYWORDS)


def _relations_for_entity(name: str, relations: List[Dict]) -> List[Dict]:
    return [
        relation
        for relation in relations
        if relation.get("source") == name or relation.get("target") == name
    ]


def _contains_any(text: str, keywords: Tuple[str, ...]) -> bool:
    lowered = text.lower()
    return any(keyword.lower() in lowered for keyword in keywords)
