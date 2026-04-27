import json
from typing import Dict, List

from pydantic import ValidationError

from backend import storage
from backend.config import settings
from backend.llm import call_local_llm_json
from backend.schemas import AgentProfile


def generate_agent_profiles(document_id: int, max_agents: int = 8) -> dict:
    graph = storage.get_graph(document_id)
    entities = graph["entities"][: max(1, min(max_agents, settings.default_max_agents * 3))]
    profiles: List[Dict] = []
    errors: List[Dict] = []

    storage.clear_agent_profiles(document_id)

    for entity in entities[:max_agents]:
        relations = storage.get_entity_relations(document_id, entity["name"])
        prompt = f"""
다음 엔티티와 관계를 바탕으로 소셜 시뮬레이션용 에이전트 프로필을 만들어라.

엔티티:
{json.dumps(entity, ensure_ascii=False, indent=2)}

연결 관계:
{json.dumps(relations, ensure_ascii=False, indent=2)}

조건:
- 이 에이전트가 어떤 입장과 목표를 가질지 추론한다.
- 너무 과장하지 말고 문서 근거에 맞게 작성한다.
- name은 반드시 입력 엔티티의 name 값을 그대로 복사한다. 번역, 음역, 축약, 문자 변환을 하지 않는다.
- persona, goals, stance, speaking_style, likely_actions는 한국어로 작성한다.
- 사람, 회사, 제품, 기관, 서비스, 장소 같은 고유명사가 영어/라틴 문자이면 원문 그대로 유지한다.
- 일본어 가나(ひらがな/カタカナ) 또는 중국식 한자를 절대 쓰지 않는다.
- goals와 likely_actions는 문자열 배열이다.
- 반드시 JSON object만 출력한다.
- markdown, code fence, 설명문은 출력하지 마라.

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
            profiles.append(profile)
        except (ValueError, ValidationError, RuntimeError) as exc:
            errors.append({"entity": entity["name"], "error": str(exc)})

    if profiles:
        storage.save_agent_profiles(document_id, profiles)

    return {"profiles": storage.get_agent_profiles(document_id), "errors": errors}
