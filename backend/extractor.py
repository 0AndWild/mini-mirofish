from backend import storage
from backend.config import settings
from backend.llm import call_local_llm_json
from backend.schemas import ExtractedGraph


def extract_graph_from_document(document_id: int) -> dict:
    document = storage.get_document(document_id)
    content = document["content"][: settings.extraction_document_chars]
    prompt = f"""
뉴스 문서에서 지식 그래프용 엔티티와 관계를 추출한다.
반드시 아래 JSON object 하나만 출력한다. 설명, 분석, markdown 금지.

규칙:
- entities 최대 12개, relations 최대 16개.
- 실제 행위자와 사건만 우선한다.
- name/type/description/evidence는 한국어. 단, 고유명사는 원문 유지 가능.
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

    parsed = call_local_llm_json(prompt, temperature=0.0)
    graph = ExtractedGraph.model_validate(parsed)
    graph_data = _normalize_graph_data(graph.model_dump())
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
