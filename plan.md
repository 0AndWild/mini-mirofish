# mini-mirofish-local-ui 개발 계획서

이 문서는 Codex가 바로 읽고 작업을 진행할 수 있도록 작성한 구현 계획서다.

목표는 MiroFish의 아이디어를 단순화하여 **로컬 LLM 기반 풀스택 MVP**를 만드는 것이다. MCP는 사용하지 않는다. 백엔드는 FastAPI, 저장소는 SQLite, LLM은 Ollama 로컬 모델, 프론트엔드는 React/Vite/TypeScript를 사용한다.

---

## 1. 프로젝트 목표

사용자가 웹 UI에서 TXT 또는 Markdown 문서를 업로드하거나 직접 입력하고, 시뮬레이션 주제를 입력하면 다음 파이프라인을 실행한다.

1. 로컬 LLM이 문서에서 엔티티와 관계를 추출한다.
2. 추출된 엔티티/관계를 SQLite DB에 저장한다.
3. 프론트엔드에서 지식그래프를 시각화한다.
4. 엔티티를 기반으로 에이전트 프로필을 생성한다.
5. 프론트엔드에서 생성된 에이전트 프로필 카드를 보여준다.
6. 여러 에이전트가 주제에 대해 여러 라운드 동안 상호작용한다.
7. 프론트엔드에서 시뮬레이션 로그를 라운드별/에이전트별로 보여준다.
8. 마지막에 결과 리포트를 Markdown으로 생성하고 UI에 표시한다.

---

## 2. 중요 제약

- MCP는 사용하지 않는다.
- OpenAI, Anthropic, Gemini 같은 외부 AI API Key는 사용하지 않는다.
- 기본 LLM은 Ollama 로컬 모델이다.
- 모델명은 환경변수로 변경 가능해야 한다.
- 기본 모델 예시는 `qwen3:8b`로 둔다.
- 사용자는 `gemma`, `qwen`, `llama`, `mistral` 등 Ollama에 설치된 모델명으로 바꿀 수 있어야 한다.
- Zep Cloud는 사용하지 않는다.
- Zep 지식그래프 대신 SQLite 기반 로컬 그래프 구조를 구현한다.
- OASIS/CAMEL 같은 대형 시뮬레이션 프레임워크는 사용하지 않는다.
- TXT, MD, Markdown 문서만 우선 지원한다.
- PDF는 이번 MVP에서 제외한다.
- 프론트엔드는 React + Vite + TypeScript로 만든다.
- 그래프 시각화는 `react-force-graph-2d` 또는 `vis-network` 중 구현이 쉬운 쪽을 선택한다.
- 시뮬레이션 UI는 MVP에서는 polling 또는 실행 완료 후 일괄 표시 방식으로 충분하다.
- 코드는 작고 명확하게 작성한다.
- 로컬에서 바로 실행 가능해야 한다.

---

## 3. 프로젝트 이름

```text
mini-mirofish-local-ui
```

---

## 4. 추천 프로젝트 구조

```text
mini-mirofish-local-ui/
  backend/
    __init__.py
    config.py
    llm.py
    schemas.py
    storage.py
    extractor.py
    agents.py
    simulator.py
    report.py
    pipeline.py
    api.py
  frontend/
    package.json
    index.html
    vite.config.ts
    tsconfig.json
    src/
      main.tsx
      App.tsx
      api.ts
      types.ts
      styles.css
      components/
        DocumentPanel.tsx
        GraphView.tsx
        AgentProfiles.tsx
        SimulationControls.tsx
        SimulationLog.tsx
        ReportView.tsx
        StatusBadge.tsx
  data/
    graph.db
    uploads/
  examples/
    sample_policy.md
    sample_requests.http
  scripts/
    init_db.py
    run_backend.sh
    run_frontend.sh
  README.md
  requirements.txt
  package.json
```

루트 `package.json`은 백엔드와 프론트엔드를 같이 실행할 수 있게 만든다.

---

## 5. 전체 아키텍처

```text
[Browser UI: React/Vite]
        |
        | HTTP API
        v
[FastAPI Backend]
        |
        +--> [Local LLM: Ollama]
        |
        +--> [SQLite Graph DB]
        |
        +--> [Document Storage: data/uploads]
        |
        +--> [Simple Multi-Agent Simulation Loop]
        |
        +--> [Markdown Report Generator]
```

---

# 백엔드 요구사항

## 6. 설정 파일

`backend/config.py`를 만든다.

```python
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    db_path: str = "data/graph.db"
    upload_dir: str = "data/uploads"

    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen3:8b"

    max_document_chars: int = 20000
    default_rounds: int = 5
    default_max_agents: int = 8
    llm_timeout_seconds: int = 180

    class Config:
        env_prefix = "MINI_MIROFISH_"


settings = Settings()
```

사용자는 이렇게 모델을 바꿀 수 있어야 한다.

```bash
export MINI_MIROFISH_OLLAMA_MODEL="gemma3:4b"
```

모델명은 코드에 하드코딩하지 말고 항상 설정값을 사용한다.

---

## 7. Ollama 호출

`backend/llm.py`를 만든다.

필수 함수:

```python
def call_local_llm(
    prompt: str,
    model: str | None = None,
    temperature: float = 0.2,
) -> str:
    ...
```

JSON helper:

```python
def call_local_llm_json(
    prompt: str,
    model: str | None = None,
    temperature: float = 0.1,
) -> dict:
    ...
```

요구사항:

- Ollama endpoint는 `{settings.ollama_base_url}/api/generate`를 사용한다.
- 요청은 `stream=False`로 보낸다.
- timeout을 적용한다.
- JSON 파싱 실패 시 code fence 제거, 첫 번째 JSON object 추출을 시도한다.
- 그래도 실패하면 raw response 일부를 포함한 명확한 에러를 반환한다.
- Ollama 서버가 꺼져 있으면 다음과 같이 친절한 에러 메시지를 제공한다.

```text
Ollama 서버에 연결할 수 없습니다. 먼저 `ollama serve`가 실행 중인지 확인하세요.
```

---

## 8. Pydantic 스키마

`backend/schemas.py`를 만든다.

```python
from pydantic import BaseModel, Field


class Entity(BaseModel):
    name: str
    type: str
    description: str | None = None


class Relation(BaseModel):
    source: str
    relation: str
    target: str
    evidence: str | None = None


class ExtractedGraph(BaseModel):
    entities: list[Entity] = Field(default_factory=list)
    relations: list[Relation] = Field(default_factory=list)


class AgentProfile(BaseModel):
    name: str
    persona: str
    goals: list[str] = Field(default_factory=list)
    stance: str
    speaking_style: str
    likely_actions: list[str] = Field(default_factory=list)


class AgentAction(BaseModel):
    action: str
    content: str


class DocumentCreate(BaseModel):
    filename: str
    content: str


class AgentGenerateRequest(BaseModel):
    max_agents: int = 8


class SimulationRequest(BaseModel):
    topic: str
    rounds: int = 5
    max_agents: int = 8


class ReportRequest(BaseModel):
    topic: str


class PipelineRequest(BaseModel):
    filename: str
    content: str
    topic: str
    rounds: int = 5
    max_agents: int = 8
```

---

## 9. SQLite 저장소

`backend/storage.py`를 만든다.

필요 테이블:

```sql
CREATE TABLE IF NOT EXISTS documents (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  filename TEXT NOT NULL,
  content TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS entities (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  document_id INTEGER NOT NULL,
  name TEXT NOT NULL,
  type TEXT NOT NULL,
  description TEXT,
  FOREIGN KEY(document_id) REFERENCES documents(id)
);

CREATE TABLE IF NOT EXISTS relations (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  document_id INTEGER NOT NULL,
  source TEXT NOT NULL,
  relation TEXT NOT NULL,
  target TEXT NOT NULL,
  evidence TEXT,
  FOREIGN KEY(document_id) REFERENCES documents(id)
);

CREATE TABLE IF NOT EXISTS agent_profiles (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  document_id INTEGER NOT NULL,
  entity_name TEXT NOT NULL,
  persona TEXT,
  goals TEXT,
  stance TEXT,
  speaking_style TEXT,
  likely_actions TEXT,
  FOREIGN KEY(document_id) REFERENCES documents(id)
);

CREATE TABLE IF NOT EXISTS simulation_logs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  document_id INTEGER NOT NULL,
  round INTEGER NOT NULL,
  agent_name TEXT NOT NULL,
  action TEXT NOT NULL,
  content TEXT NOT NULL,
  created_at TEXT NOT NULL,
  FOREIGN KEY(document_id) REFERENCES documents(id)
);

CREATE TABLE IF NOT EXISTS reports (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  document_id INTEGER NOT NULL,
  topic TEXT NOT NULL,
  report TEXT NOT NULL,
  created_at TEXT NOT NULL,
  FOREIGN KEY(document_id) REFERENCES documents(id)
);
```

필수 함수:

```python
init_db() -> None

create_document(filename: str, content: str) -> int
get_document(document_id: int) -> dict
list_documents() -> list[dict]

clear_graph(document_id: int) -> None
add_entities(document_id: int, entities: list[dict]) -> None
add_relations(document_id: int, relations: list[dict]) -> None
get_entities(document_id: int) -> list[dict]
get_relations(document_id: int) -> list[dict]
get_entity_relations(document_id: int, entity_name: str) -> list[dict]
get_graph(document_id: int) -> dict

clear_agent_profiles(document_id: int) -> None
save_agent_profiles(document_id: int, profiles: list[dict]) -> None
get_agent_profiles(document_id: int) -> list[dict]

clear_simulation_logs(document_id: int) -> None
save_simulation_log(document_id: int, round: int, agent_name: str, action: str, content: str) -> None
get_simulation_logs(document_id: int) -> list[dict]

save_report(document_id: int, topic: str, report: str) -> int
get_latest_report(document_id: int) -> dict | None
```

주의사항:

- 모든 DB 연결은 context manager로 닫는다.
- `goals`, `likely_actions` 같은 list 필드는 `json.dumps(..., ensure_ascii=False)`로 저장한다.
- 불러올 때는 `json.loads`로 복원한다.
- 없는 `document_id` 조회 시 명확한 예외를 낸다.
- 중복 실행을 위해 clear 함수들을 제공한다.

---

## 10. 엔티티/관계 추출

`backend/extractor.py`를 만든다.

함수:

```python
def extract_graph_from_document(document_id: int) -> dict:
    ...
```

동작:

1. storage에서 문서를 조회한다.
2. LLM prompt를 생성한다.
3. `call_local_llm_json()`을 호출한다.
4. `ExtractedGraph`로 Pydantic 검증한다.
5. 기존 graph를 삭제한다.
6. entities, relations를 저장한다.
7. 저장된 graph를 반환한다.

프롬프트:

```text
다음 문서에서 사회 시뮬레이션에 필요한 엔티티와 관계를 추출해라.

조건:
- 엔티티는 사람, 기관, 회사, 정부기관, 시민단체, 미디어, 정책, 사건, 집단 중심으로 추출한다.
- 추상적인 키워드보다 실제 행위자와 사건을 우선한다.
- 관계는 source, relation, target, evidence 형태로 만든다.
- relation은 대문자 SNAKE_CASE로 작성한다.
- 같은 엔티티는 중복하지 않는다.
- 반드시 JSON object만 출력한다.
- markdown, code fence, 설명문은 출력하지 마라.

출력 형식:
{
  "entities": [
    {
      "name": "...",
      "type": "...",
      "description": "..."
    }
  ],
  "relations": [
    {
      "source": "...",
      "relation": "...",
      "target": "...",
      "evidence": "..."
    }
  ]
}

문서:
{document}
```

---

## 11. 에이전트 프로필 생성

`backend/agents.py`를 만든다.

함수:

```python
def generate_agent_profiles(document_id: int, max_agents: int = 8) -> dict:
    ...
```

반환:

```json
{
  "profiles": [],
  "errors": []
}
```

동작:

1. graph를 조회한다.
2. entities 중 최대 `max_agents`개를 선택한다.
3. 각 entity별 relation context를 구성한다.
4. LLM으로 AgentProfile JSON을 생성한다.
5. Pydantic 검증을 수행한다.
6. 성공한 profile은 DB에 저장한다.
7. 실패한 entity는 전체 실패로 만들지 말고 `errors`에 담는다.

프롬프트:

```text
다음 엔티티와 관계를 바탕으로 소셜 시뮬레이션용 에이전트 프로필을 만들어라.

엔티티:
{entity}

연결 관계:
{relations}

조건:
- 이 에이전트가 어떤 입장과 목표를 가질지 추론한다.
- 너무 과장하지 말고 문서 근거에 맞게 작성한다.
- goals와 likely_actions는 문자열 배열이다.
- 반드시 JSON object만 출력한다.
- markdown, code fence, 설명문은 출력하지 마라.

출력 형식:
{
  "name": "...",
  "persona": "...",
  "goals": ["..."],
  "stance": "...",
  "speaking_style": "...",
  "likely_actions": ["..."]
}
```

---

## 12. 시뮬레이션 실행

`backend/simulator.py`를 만든다.

함수:

```python
def run_simulation(document_id: int, topic: str, rounds: int = 5, max_agents: int = 8) -> dict:
    ...
```

동작:

1. `agent_profiles`를 조회한다.
2. 없으면 자동으로 `generate_agent_profiles()`를 실행한다.
3. 기존 `simulation_logs`를 삭제한다.
4. `rounds`만큼 반복한다.
5. 각 round마다 각 agent가 한 번 행동한다.
6. 최근 로그 10~20개만 context로 제공한다.
7. `AgentAction` JSON을 생성한다.
8. 로그를 DB에 저장한다.
9. 전체 logs를 반환한다.

허용 action:

```text
post
reply
share
criticize
support
question
clarify
```

프롬프트:

```text
너는 사회 시뮬레이션 속 에이전트다.

시뮬레이션 주제:
{topic}

너의 프로필:
{agent_profile}

최근 시뮬레이션 로그:
{recent_logs}

이번 라운드에서 너의 다음 행동을 하나 생성하라.

조건:
- 짧은 소셜미디어 게시글처럼 작성한다.
- 다른 에이전트의 주장에 반응해도 된다.
- action은 post, reply, share, criticize, support, question, clarify 중 하나다.
- content는 1~3문장으로 작성한다.
- 반드시 JSON object만 출력한다.
- markdown, code fence, 설명문은 출력하지 마라.

출력 형식:
{
  "action": "...",
  "content": "..."
}
```

---

## 13. 리포트 생성

`backend/report.py`를 만든다.

함수:

```python
def generate_report(document_id: int, topic: str) -> dict:
    ...
```

동작:

1. 문서를 조회한다.
2. graph를 조회한다.
3. agent profiles를 조회한다.
4. simulation logs를 조회한다.
5. LLM으로 Markdown 리포트를 생성한다.
6. reports 테이블에 저장한다.
7. `report_id`와 report markdown을 반환한다.

프롬프트:

```text
다음 자료를 바탕으로 시뮬레이션 리포트를 Markdown으로 작성해라.

주제:
{topic}

문서 요약 대상 원문:
{document_excerpt}

그래프:
{graph}

에이전트 프로필:
{agents}

시뮬레이션 로그:
{logs}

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
- 한국어로 작성한다.
```

---

## 14. 전체 파이프라인

`backend/pipeline.py`를 만든다.

```python
def run_full_pipeline(
    filename: str,
    content: str,
    topic: str,
    rounds: int = 5,
    max_agents: int = 8,
) -> dict:
    ...
```

동작:

1. document 저장
2. graph 추출
3. agent profile 생성
4. simulation 실행
5. report 생성
6. 모든 결과 반환

반환 예시:

```json
{
  "document_id": 1,
  "graph": {
    "entities": [],
    "relations": []
  },
  "agents": [],
  "simulation": {
    "logs": []
  },
  "report": {
    "report_id": 1,
    "topic": "...",
    "report": "..."
  }
}
```

---

## 15. FastAPI API

`backend/api.py`를 만든다.

앱 시작 시 `init_db()`를 호출한다.

CORS를 설정해서 `http://localhost:5173` 프론트엔드에서 접근 가능하게 한다.

Endpoints:

```text
GET /
GET /health

POST /documents
POST /documents/upload
GET /documents
GET /documents/{document_id}

POST /documents/{document_id}/extract-graph
GET /documents/{document_id}/graph
GET /documents/{document_id}/entities
GET /documents/{document_id}/relations
GET /documents/{document_id}/entities/{entity_name}/relations

POST /documents/{document_id}/agents/generate
GET /documents/{document_id}/agents

POST /documents/{document_id}/simulate
GET /documents/{document_id}/logs

POST /documents/{document_id}/report
GET /documents/{document_id}/report/latest

POST /pipeline
```

`GET /health` 반환 예시:

```json
{
  "status": "ok",
  "db_path": "data/graph.db",
  "ollama_base_url": "http://localhost:11434",
  "ollama_model": "qwen3:8b"
}
```

---

# 프론트엔드 요구사항

## 16. 기술 스택

프론트엔드는 다음으로 만든다.

```text
React
Vite
TypeScript
CSS Modules 또는 단순 CSS
react-force-graph-2d 또는 vis-network
react-markdown
lucide-react
```

추천 의존성:

```text
@vitejs/plugin-react
typescript
react
react-dom
react-force-graph-2d
react-markdown
lucide-react
```

UI는 과하게 복잡하지 않게 만든다. 다크톤 배경 + 카드 기반 레이아웃이면 좋다.

---

## 17. 프론트엔드 화면 구성

`App.tsx`는 다음 섹션을 한 화면에 보여준다.

```text
[상단 헤더]
- mini-mirofish-local-ui
- backend health status
- current Ollama model

[왼쪽 패널]
- 문서 업로드 또는 텍스트 입력
- 시뮬레이션 주제 입력
- rounds 입력
- max agents 입력
- Run Full Pipeline 버튼
- 단계별 실행 버튼:
  1. Register Document
  2. Extract Graph
  3. Generate Agents
  4. Run Simulation
  5. Generate Report

[메인 영역]
- Knowledge Graph 탭
- Agent Profiles 탭
- Simulation 탭
- Report 탭
```

---

## 18. DocumentPanel

`frontend/src/components/DocumentPanel.tsx`

기능:

- 파일 업로드
- 텍스트 직접 입력
- filename 입력
- topic 입력
- rounds 입력
- max agents 입력
- Run Full Pipeline 버튼
- 단계별 실행 버튼
- 현재 document_id 표시
- loading state 표시
- 에러 메시지 표시

---

## 19. GraphView

`frontend/src/components/GraphView.tsx`

기능:

- 백엔드 graph API 결과를 force graph로 시각화한다.
- entities는 node로 표시한다.
- relations는 edge로 표시한다.
- node label은 entity name이다.
- node subtitle은 type이다.
- edge label은 relation이다.
- node 클릭 시 오른쪽 또는 아래에 entity detail을 표시한다.
- edge 클릭 또는 hover 시 evidence를 표시한다.

백엔드 데이터:

```json
{
  "entities": [
    {
      "name": "정부",
      "type": "Organization",
      "description": "..."
    }
  ],
  "relations": [
    {
      "source": "정부",
      "relation": "ANNOUNCED",
      "target": "AI 규제안",
      "evidence": "..."
    }
  ]
}
```

프론트 변환:

```ts
{
  nodes: [
    {
      id: "정부",
      name: "정부",
      type: "Organization",
      description: "..."
    }
  ],
  links: [
    {
      source: "정부",
      target: "AI 규제안",
      label: "ANNOUNCED",
      evidence: "..."
    }
  ]
}
```

MVP에서는 그래프 레이아웃이 완벽하지 않아도 된다.

---

## 20. AgentProfiles

`frontend/src/components/AgentProfiles.tsx`

기능:

- agent profile을 카드 형태로 표시한다.
- 카드 내용:
  - name
  - persona
  - stance
  - goals chips
  - speaking_style
  - likely_actions chips
- 검색 또는 필터는 선택 사항이다.
- 에이전트가 없으면 “Generate Agents” 안내를 표시한다.

---

## 21. SimulationControls

`frontend/src/components/SimulationControls.tsx`

기능:

- topic, rounds, max agents 표시/수정
- Run Simulation 버튼
- Clear/re-run 안내
- 현재 로그 수 표시
- loading state 표시

---

## 22. SimulationLog

`frontend/src/components/SimulationLog.tsx`

기능:

- simulation logs를 round별로 그룹핑해서 표시한다.
- 각 로그는 timeline/card 형태로 표시한다.
- 표시 항목:
  - round
  - agent_name
  - action badge
  - content
  - created_at
- action별 badge 스타일을 다르게 적용한다.
- 최신 로그가 아래에 쌓이게 하거나, 라운드별 accordion처럼 표시한다.
- MVP에서는 run 완료 후 한 번에 표시해도 된다.
- 가능하면 simulation 실행 중 2초마다 `/logs`를 polling하도록 구현한다.

---

## 23. ReportView

`frontend/src/components/ReportView.tsx`

기능:

- Markdown 리포트를 `react-markdown`으로 렌더링한다.
- report가 없으면 “Generate Report” 안내를 표시한다.
- report 생성 버튼을 제공한다.
- copy 버튼은 선택 사항이다.

---

## 24. StatusBadge

`frontend/src/components/StatusBadge.tsx`

기능:

- backend health 상태 표시
- Ollama model 표시
- loading/error 상태를 간단히 표시

---

## 25. API Client

`frontend/src/api.ts`를 만든다.

기본 URL:

```ts
const API_BASE = import.meta.env.VITE_API_BASE ?? "http://localhost:8000";
```

필수 함수:

```ts
health()
createDocument(filename: string, content: string)
uploadDocument(file: File)
listDocuments()
getDocument(documentId: number)
extractGraph(documentId: number)
getGraph(documentId: number)
generateAgents(documentId: number, maxAgents: number)
getAgents(documentId: number)
runSimulation(documentId: number, topic: string, rounds: number, maxAgents: number)
getLogs(documentId: number)
generateReport(documentId: number, topic: string)
getLatestReport(documentId: number)
runPipeline(filename: string, content: string, topic: string, rounds: number, maxAgents: number)
```

---

## 26. TypeScript 타입

`frontend/src/types.ts`를 만든다.

```ts
export type Entity = {
  name: string;
  type: string;
  description?: string;
};

export type Relation = {
  source: string;
  relation: string;
  target: string;
  evidence?: string;
};

export type GraphData = {
  entities: Entity[];
  relations: Relation[];
};

export type AgentProfile = {
  name: string;
  persona: string;
  goals: string[];
  stance: string;
  speaking_style: string;
  likely_actions: string[];
};

export type SimulationLog = {
  id?: number;
  round: number;
  agent_name: string;
  action: string;
  content: string;
  created_at?: string;
};

export type Report = {
  id?: number;
  topic: string;
  report: string;
};
```

---

## 27. UI 스타일

`frontend/src/styles.css`

요구사항:

- 깔끔한 다크 UI
- 카드 기반 레이아웃
- 왼쪽 컨트롤 패널 + 오른쪽 결과 패널
- 모바일에서는 세로 배치
- 버튼 loading 상태
- 에러 alert
- action badge
- agent card
- graph container는 최소 높이 500px

색상은 자유롭게 정하되 눈이 편하게 만든다.

---

# 실행 스크립트

## 28. 백엔드 스크립트

`scripts/init_db.py`

```python
from backend.storage import init_db

if __name__ == "__main__":
    init_db()
    print("Database initialized.")
```

`scripts/run_backend.sh`

```bash
#!/usr/bin/env bash
set -e
uvicorn backend.api:app --reload
```

---

## 29. 프론트엔드 스크립트

`scripts/run_frontend.sh`

```bash
#!/usr/bin/env bash
set -e
cd frontend
npm install
npm run dev
```

---

## 30. 루트 package.json

루트에 `package.json`을 만들어서 동시에 실행 가능하게 한다.

```json
{
  "scripts": {
    "dev": "concurrently \"uvicorn backend.api:app --reload\" \"npm --prefix frontend run dev\"",
    "frontend": "npm --prefix frontend run dev",
    "backend": "uvicorn backend.api:app --reload"
  },
  "devDependencies": {
    "concurrently": "^9.0.0"
  }
}
```

---

## 31. requirements.txt

```text
fastapi
uvicorn[standard]
pydantic
pydantic-settings
requests
python-multipart
```

---

## 32. frontend/package.json

```json
{
  "scripts": {
    "dev": "vite",
    "build": "tsc -b && vite build",
    "preview": "vite preview"
  },
  "dependencies": {
    "@vitejs/plugin-react": "latest",
    "react": "latest",
    "react-dom": "latest",
    "react-force-graph-2d": "latest",
    "react-markdown": "latest",
    "lucide-react": "latest"
  },
  "devDependencies": {
    "typescript": "latest",
    "vite": "latest"
  }
}
```

---

# 샘플 및 테스트

## 33. 샘플 문서

`examples/sample_policy.md`

```markdown
# AI 규제안 발표

정부는 새로운 AI 규제안을 발표했다. 이 규제안은 고위험 AI 시스템에 대한 사전 심사와 개인정보 보호 의무 강화를 포함한다.

스타트업 협회는 규제안이 초기 기업의 혁신을 저해할 수 있다고 비판했다. 협회는 비용 부담과 출시 지연을 주요 우려로 제기했다.

시민단체는 규제안을 환영했다. 시민단체는 AI 서비스가 개인정보와 차별 문제를 야기할 수 있으므로 강한 감독이 필요하다고 주장했다.

대형 플랫폼 기업은 공식 입장을 유보했지만, 업계 협의체를 통해 세부 기준 완화를 요청할 가능성이 있다.

언론사는 이번 규제안을 산업 경쟁력과 시민 안전 사이의 충돌로 보도하고 있다.
```

---

## 34. sample_requests.http

`examples/sample_requests.http`

```http
### Health
GET http://localhost:8000/health

### Run full pipeline
POST http://localhost:8000/pipeline
Content-Type: application/json

{
  "filename": "sample_policy.md",
  "content": "# AI 규제안 발표\n\n정부는 새로운 AI 규제안을 발표했다. 이 규제안은 고위험 AI 시스템에 대한 사전 심사와 개인정보 보호 의무 강화를 포함한다.\n\n스타트업 협회는 규제안이 초기 기업의 혁신을 저해할 수 있다고 비판했다. 협회는 비용 부담과 출시 지연을 주요 우려로 제기했다.\n\n시민단체는 규제안을 환영했다. 시민단체는 AI 서비스가 개인정보와 차별 문제를 야기할 수 있으므로 강한 감독이 필요하다고 주장했다.\n\n대형 플랫폼 기업은 공식 입장을 유보했지만, 업계 협의체를 통해 세부 기준 완화를 요청할 가능성이 있다.\n\n언론사는 이번 규제안을 산업 경쟁력과 시민 안전 사이의 충돌로 보도하고 있다.",
  "topic": "AI 규제안에 대한 여론 변화",
  "rounds": 3,
  "max_agents": 5
}
```

---

# README 작성 요구사항

## 35. README에 포함할 내용

README에는 다음 내용을 포함한다.

### 프로젝트 개요

이 프로젝트는 MiroFish의 아이디어를 단순화한 로컬 풀스택 MVP다.

| MiroFish | mini-mirofish-local-ui |
|---|---|
| Zep Cloud | SQLite |
| OASIS/CAMEL | 직접 만든 라운드 루프 |
| 외부 LLM API 가능 | Ollama 로컬 LLM |
| Vue 프론트엔드 | React/Vite 프론트엔드 |
| 대규모 멀티에이전트 | 소수 에이전트 MVP |

### 설치

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cd frontend
npm install
cd ..
npm install
```

### Ollama 준비

```bash
ollama serve
ollama pull qwen3:8b
```

다른 모델 사용 예:

```bash
ollama pull gemma3:4b
export MINI_MIROFISH_OLLAMA_MODEL="gemma3:4b"
```

### DB 초기화

```bash
python scripts/init_db.py
```

### 실행

백엔드:

```bash
uvicorn backend.api:app --reload
```

프론트엔드:

```bash
npm --prefix frontend run dev
```

또는 동시 실행:

```bash
npm run dev
```

접속:

```text
http://localhost:5173
```

Swagger:

```text
http://localhost:8000/docs
```

### 사용 흐름

1. 웹 UI 접속
2. 샘플 문서 붙여넣기 또는 파일 업로드
3. topic 입력
4. Run Full Pipeline 클릭
5. Knowledge Graph 탭에서 그래프 확인
6. Agent Profiles 탭에서 에이전트 확인
7. Simulation 탭에서 라운드별 상호작용 확인
8. Report 탭에서 최종 리포트 확인

### 한계점

- 로컬 모델 성능에 따라 JSON 출력 품질이 달라질 수 있다.
- 긴 문서는 청크 처리 없이 20,000자 제한을 둔다.
- SQLite 그래프는 실제 Zep/Graphiti 같은 temporal knowledge graph가 아니다.
- 시뮬레이션은 OASIS 같은 정교한 환경이 아니라 간단한 라운드 루프다.
- PDF는 지원하지 않는다.
- 시뮬레이션은 완전 실시간 스트리밍이 아니라 run 완료 후 표시 또는 polling 방식이다.

---

# 개발 우선순위

## 36. 구현 순서

1. 백엔드 DB와 API
2. Ollama 연결
3. 문서 → 그래프 추출
4. 그래프 조회 API
5. React 프론트 기본 레이아웃
6. Knowledge Graph 시각화
7. 에이전트 프로필 생성 및 카드 UI
8. 시뮬레이션 실행 및 로그 UI
9. 리포트 생성 및 Markdown UI
10. 전체 pipeline 버튼

---

# 최종 산출물

## 37. 반드시 동작해야 하는 명령

```bash
python scripts/init_db.py
uvicorn backend.api:app --reload
npm --prefix frontend run dev
```

브라우저 접속 주소:

```text
http://localhost:5173
```

## 38. UI에서 가능해야 하는 작업

- 문서 입력/업로드
- topic 입력
- 전체 파이프라인 실행
- 지식그래프 시각화
- 에이전트 프로필 카드 표시
- 라운드별 시뮬레이션 로그 표시
- Markdown 리포트 표시

---

## 39. 최종 지시

처음부터 완벽한 대규모 시스템을 만들지 말고, 로컬에서 바로 실행 가능한 풀스택 MVP를 우선 완성해라.

특히 프론트엔드는 단순한 테스트 페이지가 아니라, 지식그래프·에이전트 프로필·시뮬레이션 로그·리포트를 각각 보기 좋게 확인할 수 있는 데모 UI로 만들어라.
