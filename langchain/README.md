# 뉴스 요약 챗봇 (LangChain · LangGraph · Streamlit)

## 개요

뉴스 기사 URL 1개를 채팅으로 입력받아 원문을 수집하고, LangGraph 그래프(수집 → 추출 → 요약 → 렌더링)를  
통해 Groq LLM(`openai/gpt-oss-120b`)으로 구조화 요약을 생성한 뒤, 팀장님이 한눈에 볼 수 있는 HTML  
리포트로 저장하는 Streamlit 웹 챗봇임.

기존 `app/`(Groq 직접 호출 CLI 버전)과 완전히 독립된(self-contained) 구현이며, `app/` 코드를  
import·공유하지 않음. 수집 규칙(curl)·노이즈 제거 로직은 참고했으나 코드는 별도로 작성함.

### 주요 기능

- URL 원문 수집: `curl {URL} > .temp/{filename}` (동일 파일 있으면 덮어씀), 실패 시 내용을 지어내지  
  않고 실패 사유만 표시 후 중단
- 본문·제목·언론사·발행일 추출: 광고·네비게이션 등 노이즈 태그 제거 후 본문만 추출
- LangGraph 워크플로우: `collect → extract → summarize → render` 4개 노드를 그래프화, `MemorySaver`로  
  요청(thread_id) 단위 상태 체크포인트 관리
- LCEL 체인: `ChatPromptTemplate`(시스템/유저 메시지 분리) `|` `ChatGroq.with_structured_output(NewsSummary)`
- 비동기 스트리밍: `astream_events()`로 그래프를 순회하며 Groq 응답의 tool-call 청크를 Streamlit UI에  
  실시간 표시
- Structured Output: Output Parser 대신 Pydantic `NewsSummary` 스키마로 강제 파싱, `source`·`source_url`  
  필드 필수 포함
- HTML 리포트 저장: `results/{뉴스주제}_{YYYYMMDD}_{HHMM}.html`

## 실행방법

### 1. 가상환경 설정 (PowerShell 기준)

```powershell
cd langchain
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. 환경변수 설정

워크스페이스 루트(`langchain/`의 상위 폴더)의 `.env` 파일에 아래와 같이 `GROQ_API_KEY`가 설정되어  
있어야 함(`python-dotenv`가 상위 디렉터리까지 자동 탐색해 로드함).

```
GROQ_API_KEY=gsk_xxx...
```

### 3. 실행

```powershell
streamlit run streamlit_app.py
```

실행 후 브라우저(기본 `http://localhost:8501`)가 열리면 채팅창에 뉴스 기사 URL을 입력함.  
정상 완료 시 화면에 구조화 요약 카드가 표시되고 `results/{뉴스주제}_{YYYYMMDD}_{HHMM}.html`  
파일이 생성됨.

## Graph 구조

LangGraph `StateGraph`로 구성한 4단계 노드와 조건부 엣지 구조임. 각 노드는 실패 시 `state`에  
오류 필드(`collect_error`/`extract_error`/`summarize_error`/`render_error`)를 기록하고 즉시  
`END`로 분기하여, 실패를 임의로 보완하지 않고 중단함.

### Mermaid

```mermaid
stateDiagram-v2
    [*] --> collect
    collect --> extract: collect_error 없음
    collect --> [*]: collect_error 있음
    extract --> summarize: extract_error 없음
    extract --> [*]: extract_error 있음
    summarize --> render: summarize_error 없음
    summarize --> [*]: summarize_error 있음
    render --> [*]
```

### PlantUML

```plantuml
@startuml
title LangGraph 뉴스 요약 워크플로우

start
:collect\n(curl로 .temp/에 원문 저장);
if (collect_error 발생?) then (yes)
  :실패 사유 반환;
  stop
else (no)
endif

:extract\n(본문/메타데이터 추출, 노이즈 제거);
if (extract_error 발생?) then (yes)
  :실패 사유 반환;
  stop
else (no)
endif

:summarize\n(LCEL 체인, Groq astream,\nwith_structured_output(NewsSummary));
if (summarize_error 발생?) then (yes)
  :실패 사유 반환;
  stop
else (no)
endif

:render\n(HTML 리포트 저장);
stop
@enduml
```

## 주요 소스설명

| 파일 | 역할 |
|------|------|
| `config.py` | `.env` 로드(상위 디렉터리 자동 탐색), `.temp`/`results` 경로 상수, Groq 모델명(`openai/gpt-oss-120b`),  API 키 마스킹 유틸 정의 |
| `schemas.py` | Structured Output 스키마 `NewsSummary`(Pydantic, `source`·`source_url` 필수) 및 LangGraph  `GraphState`(TypedDict) 정의 |
| `collector.py` | `curl {URL} > .temp/{filename}` 규칙을 서브프로세스로 실행. 리다이렉트 추적·HTTP 오류 처리·  타임아웃 진단 포함, 실패 시 `CollectError` |
| `extractor.py` | `BeautifulSoup(lxml)`로 노이즈 태그 제거 후 `og:title`/`og:site_name`/`article:published_time`  메타태그와 `<p>` 태그 기반으로 제목·언론사·날짜·본문 추출, 본문 미확보 시 `ExtractError` |
| `chains.py` | `ChatPromptTemplate.from_messages([("system", ...), ("human", ...)])`로 시스템/유저 메시지  분리 조립, `ChatGroq(...).with_structured_output(NewsSummary, method="function_calling")`로  Output Parser 없이 구조화 응답 강제 |
| `graph.py` | `StateGraph(GraphState)`에 `collect`/`extract`/`summarize`/`render` 노드와 조건부 엣지 등록,  `MemorySaver`로 체크포인트 구성. `summarize` 노드는 LCEL 체인을 `astream()`으로 직접 순회해  콜백 이벤트(토큰 스트리밍)를 발생시킴 |
| `renderer.py` | 요약 결과를 카드형 HTML 템플릿에 렌더링, 제목 기반 안전한 파일명으로  `results/{주제}_{YYYYMMDD}_{HHMM}.html` 저장 |
| `streamlit_app.py` | Streamlit 챗봇 UI. `graph.astream_events(..., version="v2")`를 동기 이벤트 루프로 직접  순회하여 `on_chat_model_stream` 이벤트의 tool-call 청크를 실시간 표시하고, 완료 후  `graph.get_state(config)`로 최종 상태를 읽어 요약 카드·오류 메시지를 렌더링 |

### 동작 검증 근거

`https://www.yna.co.kr/view/AKR20260714145151530`(연합뉴스, "황우석 전 교수 최고과학기술인상  
취소…수상 22년만에 박탈(종합)") URL로 아래 2가지 방식의 실행 증거를 실제로 확보함.

1. **CLI(비 Streamlit) 파이프라인 실행**: `graph.astream_events()`를 직접 호출해 각 노드  
   (`collect`→`extract`→`summarize`→`render`)의 시작 이벤트와 `on_chat_model_stream` 토큰 이벤트를  
   확인. 4개 오류 필드 모두 `None`, `result_path`에 실제 HTML 경로 확인, `summary`에  
   `source`("연합뉴스")·`source_url`(원문 링크)·`published_at` 필드가 채워진 것을 확인
2. **Streamlit 웹 UI 실제 조작**: `streamlit run streamlit_app.py --server.port 8502`로 앱을 백그라운드  
   실행 후, 브라우저로 접속해 채팅 입력창에 위 URL을 입력·전송. 화면에 "완료" 상태 및 구조화 요약  
   카드(제목/언론사/발행일/원문 링크/핵심 요약/핵심 포인트)가 실제로 렌더링되고, "HTML 리포트 생성  
   완료: `...\results\황우석_전_교수_최고과학기술인상_취소…수상_22년만에_박탈(종합)_20260715_1740.html`"  
   메시지가 표시됨을 `get_page_text`로 확인

두 실행 모두 `results/`에 정상적인 HTML 파일이 생성되었으며, 파일 내 `<a href="...">` 태그에  
원문 URL이 포함되어 있음을 확인함(파일을 직접 열어 내용 검증 완료).

### 알려진 제약 · 확인 필요 사항

- Groq `openai/gpt-oss-120b`의 tool-calling 응답은 이번 테스트에서 인수(args)가 사실상 한 번의  
  청크로 도착함(세부 토큰 단위 분할 스트리밍은 관찰되지 않음). LCEL `astream()`·`astream_events()`  
  구조 자체는 정상 동작하며, Groq 서버가 더 잘게 청크를 분할해 보내면 자동으로 세분화된 스트리밍이  
  표시됨
- 프롬프트(시스템/유저 메시지 조립 내용)는 `references/prompt-guide.md` 8섹션 표준을 반영해 파이가  
  합리적 기본값으로 직접 조립함. v1 프롬프트의 "실행 전 승인 요청" 절차는 오케스트레이터(클로니)의  
  최종 검수 단계에서 확인 필요
- 포트는 로컬 테스트 시 8502(기본값 8501과 충돌 방지용)를 사용함. 실제 배포 포트는 운영 환경에 맞게  
  조정 필요
