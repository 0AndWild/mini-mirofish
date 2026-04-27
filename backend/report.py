import json

from backend import storage
from backend.config import settings
from backend.llm import call_local_llm
from backend.name_rules import PROPER_NOUN_RULES, collect_latin_proper_nouns, merge_protected_names, protected_names_block


def generate_report(document_id: int, topic: str) -> dict:
    document = storage.get_document(document_id)
    graph = storage.get_graph(document_id)
    agents = storage.get_agent_profiles(document_id)
    logs = storage.get_simulation_logs(document_id)
    document_excerpt = document["content"][: settings.max_document_chars]
    protected_names = merge_protected_names(
        [entity.get("name") for entity in graph.get("entities", [])],
        [agent.get("name") for agent in agents],
        [log.get("agent_name") for log in logs],
        collect_latin_proper_nouns(document["content"]),
    )

    prompt = f"""
다음 자료를 바탕으로 시뮬레이션 리포트를 Markdown으로 작성해라.

주제:
{topic}

문서 요약 대상 원문:
{document_excerpt}

그래프:
{json.dumps(graph, ensure_ascii=False, indent=2)}

에이전트 프로필:
{json.dumps(agents, ensure_ascii=False, indent=2)}

시뮬레이션 로그:
{json.dumps(logs, ensure_ascii=False, indent=2)}

{protected_names_block(protected_names)}

리포트 형식:

# 시뮬레이션 리포트

## 1. 주요 갈등축
## 2. 핵심 에이전트
## 3. 여론 변화 흐름
## 4. 영향력 있는 발화
## 5. 가능한 미래 시나리오
## 6. 불확실성
## 7. 한계점

조건:
- 시뮬레이션 로그에 근거해서 작성한다.
- 확실하지 않은 내용은 추정이라고 표시한다.
- 과장하지 않는다.
- 입력 원문, 그래프, 에이전트 프로필, 시뮬레이션 로그가 영어이거나 다른 언어여도 전체 리포트는 한국어로 작성한다.
- 제목, 표, 목록, 요약 문장도 모두 한국어로 작성한다.
- {PROPER_NOUN_RULES}
- 표를 사용할 때는 GitHub Flavored Markdown 표 문법을 정확히 사용한다.
- 표의 셀 안에는 <br> HTML 태그를 쓰지 말고 짧은 문장이나 목록으로 분리한다.
""".strip()

    markdown = call_local_llm(prompt, temperature=0.25)
    report_id = storage.save_report(document_id, topic, markdown)
    return {"report_id": report_id, "topic": topic, "report": markdown}
