import json
import re
from typing import List

from backend import storage
from backend.config import settings
from backend.llm import call_local_llm_json
from backend.schemas import ExtractedGraph

DISALLOWED_CJK_RE = re.compile(
    r"[\u3040-\u30ff\u31f0-\u31ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uff66-\uff9f]"
)


def extract_graph_from_document(document_id: int) -> dict:
    document = storage.get_document(document_id)
    content = document["content"][: settings.extraction_document_chars]
    prompt = _build_extraction_prompt(content)

    parsed = call_local_llm_json(prompt, temperature=0.0)
    graph = ExtractedGraph.model_validate(parsed)
    graph_data = _normalize_graph_data(graph.model_dump())

    invalid_values = _find_disallowed_cjk_values(graph_data)
    if invalid_values:
        repaired = call_local_llm_json(
            _build_cjk_repair_prompt(content, graph_data, invalid_values),
            temperature=0.0,
        )
        graph = ExtractedGraph.model_validate(repaired)
        graph_data = _normalize_graph_data(graph.model_dump())
        invalid_values = _find_disallowed_cjk_values(graph_data)
        if invalid_values:
            invalid_preview = ", ".join(invalid_values[:5])
            raise ValueError(
                "그래프 추출 결과에 일본어 가나 또는 중국식 한자가 섞여 있습니다. "
                f"문제가 된 값: {invalid_preview}. "
                "LM Studio 모델을 non-reasoning instruct 모델로 바꾸거나 다시 실행하세요."
            )

    if not graph_data["entities"]:
        raise ValueError(
            "그래프 추출 결과가 비어 있습니다. "
            "LM Studio가 빈 JSON을 반환했거나 최종 JSON 생성을 완료하지 못했습니다. "
            "Context Length를 늘리거나 non-reasoning instruct 모델로 다시 시도하세요."
        )

    storage.clear_graph(document_id)
    storage.add_entities(document_id, graph_data["entities"])
    storage.add_relations(document_id, graph_data["relations"])
    return storage.get_graph(document_id)


def _build_extraction_prompt(content: str) -> str:
    return f"""
뉴스 문서에서 지식 그래프용 엔티티와 관계를 추출한다.
반드시 아래 JSON object 하나만 출력한다. 설명, 분석, markdown 금지.

규칙:
- entities 최대 12개, relations 최대 16개.
- 실제 행위자와 사건만 우선한다.
- 사람, 회사, 제품, 기관, 서비스, 장소 같은 고유명사가 원문에 영어/라틴 문자로 나오면 절대 음역하지 말고 원문 그대로 사용한다.
- 한국어로 작성하는 일반 명사는 반드시 한글만 사용한다.
- name/type/description/evidence에 일본어 가나(ひらがな/カタカナ) 또는 중국식 한자를 절대 쓰지 않는다.
- 예: "John Ternus"는 "John Ternus"로 유지한다. "존 테르ヌス"처럼 섞어 쓰지 않는다.
- 예: "AI 규제안"은 "AI 규제안"으로 쓴다. "AI 규制安"처럼 쓰지 않는다.
- relation은 영어 대문자 SNAKE_CASE.
- evidence는 짧은 한국어 한 문장.

JSON 형식:
{{
  "entities": [
    {{"name": "...", "type": "...", "description": "..."}}
  ],
  "relations": [
    {{"source": "...", "relation": "...", "target": "...", "evidence": "..."}}
  ]
}}

문서:
{content}
""".strip()


def _build_cjk_repair_prompt(content: str, graph_data: dict, invalid_values: List[str]) -> str:
    return f"""
아래 JSON 지식 그래프를 수정한다.
반드시 JSON object 하나만 출력한다. 설명, 분석, markdown 금지.

수정 규칙:
- 일본어 가나(ひらがな/カタカナ)와 중국식 한자를 모두 제거한다.
- 영어/라틴 문자 고유명사는 원문 그대로 복원한다.
- 한국어 일반 명사는 한글로만 고친다.
- source/target은 entities의 name과 정확히 일치해야 한다.
- relation은 영어 대문자 SNAKE_CASE를 유지한다.
- 엔티티와 관계의 의미는 유지한다.

문제가 된 값:
{json.dumps(invalid_values, ensure_ascii=False)}

원본 문서 참고:
{content}

수정할 JSON:
{json.dumps(graph_data, ensure_ascii=False, indent=2)}
""".strip()


def _normalize_graph_data(graph_data: dict) -> dict:
    entities = []
    seen_entities = set()
    for entity in graph_data.get("entities", []):
        name = str(entity.get("name") or "").strip()
        if not name or name in seen_entities:
            continue
        seen_entities.add(name)
        entities.append(
            {
                "name": name,
                "type": str(entity.get("type") or "미분류").strip() or "미분류",
                "description": str(entity.get("description") or "").strip() or None,
            }
        )

    relations = []
    seen_relations = set()
    for relation in graph_data.get("relations", []):
        source = str(relation.get("source") or "").strip()
        target = str(relation.get("target") or "").strip()
        relation_name = str(relation.get("relation") or "").strip()
        if not source or not target or not relation_name:
            continue

        key = (source, relation_name, target)
        if key in seen_relations:
            continue
        seen_relations.add(key)
        relations.append(
            {
                "source": source,
                "relation": relation_name,
                "target": target,
                "evidence": str(relation.get("evidence") or "").strip() or None,
            }
        )

        for endpoint in (source, target):
            if endpoint not in seen_entities:
                seen_entities.add(endpoint)
                entities.append(
                    {
                        "name": endpoint,
                        "type": "미분류",
                        "description": "관계에서 참조되어 자동 추가된 엔티티입니다.",
                    }
                )

    return {"entities": entities, "relations": relations}


def _find_disallowed_cjk_values(graph_data: dict) -> List[str]:
    values = []
    for entity in graph_data.get("entities", []):
        values.extend(
            _flag_if_disallowed(
                entity.get(field)
                for field in ("name", "type", "description")
            )
        )
    for relation in graph_data.get("relations", []):
        values.extend(
            _flag_if_disallowed(
                relation.get(field)
                for field in ("source", "target", "evidence")
            )
        )

    seen = set()
    unique_values = []
    for value in values:
        if value in seen:
            continue
        seen.add(value)
        unique_values.append(value)
    return unique_values


def _flag_if_disallowed(values) -> List[str]:
    return [
        str(value).strip()
        for value in values
        if value and DISALLOWED_CJK_RE.search(str(value))
    ]
