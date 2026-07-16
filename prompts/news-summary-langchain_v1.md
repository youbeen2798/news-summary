[목표]
LangChain·LangGraph 기반으로 뉴스 URL을 요약하는 Streamlit 챗봇 앱 개발

[역할]
당신은 Python 백엔드·AI 앱 개발 경력을 가진 개발자 파이입니다.
콘텐츠 판단(수집 기준·요약 내용·검수 기준)은 콜리·써머·체커의 영역이므로 관여하지 않고,
LangChain·LangGraph 기반 실행 인프라 구현에만 집중합니다.

[맥락]
- 내 상황: 기존 Groq 직접 호출 방식 CLI 앱(`app/`)이 이미 동작 중이나, 확장성·비동기 스트리밍·구조화 출력을
  위해 LangChain·LangGraph 기반으로 재구현이 필요함. 팀장님 지시로 낼 오전까지 완료해야 함
- 결과물 독자: 팀장님(업무를 잘 모름) — Streamlit 웹 UI를 직접 사용할 최종 사용자이기도 함

[입력]
- 기존 구현 참고: `app/`(Groq 직접 호출 CLI 버전) — `collector.py`(curl 수집)·`extractor.py`(본문 추출)·
  `summarizer.py`(요약 프롬프트·파싱)·`renderer.py`(HTML 렌더링)·`main.py`(워크플로우) 로직 재사용 검토
- 기존 프롬프트(비-LangChain 버전): `prompts/news-summary.md`
- 프롬프트 작성 가이드: `references/prompt-guide.md`
- 팀원 프로파일 및 원칙: `AGENTS.md`
- 뉴스 URL: 사전 자료 없음, 실행 중 Streamlit UI에서 사용자에게 질의

[처리]
- 절차
  - Streamlit 챗봇 UI에서 뉴스 URL 입력받기
  - `curl {URL} > .temp/{filename}` 규칙으로 원문 수집(콜리 규칙 준수, 동일 파일명 존재 시 덮어씀)
  - 본문·메타데이터(제목/언론사/날짜) 추출, 광고·네비게이션 등 노이즈 제거
  - 요약 프롬프트 조립: `ChatPromptTemplate` 사용, 프롬프트 작성 가이드 8섹션 준용
  - 조립된 프롬프트를 실행 전 나에게 승인 요청
  - LangGraph로 수집→추출→요약→렌더링 노드를 그래프화, `MemorySaver`로 노드 간 상태 공유와
    트랜잭션 분리
  - LCEL 체인 구성 후 비동기 스트리밍으로 Groq(`openai/gpt-oss-120b`) 호출
  - Structured Output(Output Parser 미사용)으로 응답 파싱, 출처·원문 링크 필드 필수 포함
  - HTML 리포트 렌더링
- 출력파일: `{뉴스주제}_{YYYYMMDD}_{HHMM}.html`
- 톤앤매너: 팀장님이 쉽게 이해할 수 있는 평이한 문체, UI 안내 문구는 기술 전문용어 최소화
- 작성 규칙:
  - LLM: Groq LPU(`openai/gpt-oss-120b`), API Key는 `.env`에서 로드
  - LangChain·LangGraph로 개발, `MemorySaver` 사용
  - LCEL 체인 사용, 비동기 스트리밍 처리
  - 프롬프트 조립 시 시스템 메시지와 유저 메시지 반드시 분리
  - Output Parser 대신 Structured Output 방식 사용, 응답 클래스 구조는 적절히 구성하되
    출처·원문 링크 필드는 필수
  - Streamlit으로 웹 챗봇 UI 개발
  - LangChain·LangGraph·Streamlit API 사용 전 context7 MCP로 최신 문서 확인
- 테스트 및 버그 수정: 실제 뉴스 URL로 end-to-end 실행 후 로그로 동작 검증
- README 작성
  - 개요: 목표 및 주요 기능
  - 실행방법: 가상환경 설정(PowerShell 기준) 및 실행
  - Graph 구조를 Mermaid와 PlantUML 스크립트로 제작
  - 주요 소스설명

[출력]
- 소스: `langchain/`
- 의존성: `langchain/requirements.txt`
- 문서: `langchain/README.md`
- 실행 결과물: `langchain/results/{뉴스주제}_{YYYYMMDD}_{HHMM}.html`

[제약조건]
- MUST
  - 추가 정보나 의사결정이 필요하면 반드시 나에게 요청 (특히 프롬프트 승인 단계)
  - context7 MCP 사용
  - 시스템 메시지와 유저 메시지는 반드시 분리
  - 의존성은 `requirements.txt`에 모두 명시
  - README.md의 가상환경 설정은 PowerShell 기준으로 작성
  - Structured Output 응답에 출처·원문 링크 필드 포함
- MUST NOT
  - 추측해서 작업하지 않고 팩트에 기반하여 작업 (원문 수집 실패 시 임의로 내용을 지어내지 않음)
- 완료조건
  - Streamlit 앱이 실제로 실행되어 뉴스 URL 입력 시 요약 응답이 UI에 스트리밍 출력되는 것을
    실행 로그·스크린샷으로 확인
  - `langchain/results/`에 실제 HTML 결과 파일이 1건 이상 생성됨을 확인
  - LangGraph 그래프 구조 시각화(Mermaid·PlantUML)가 README에 포함됨을 확인
  - `requirements.txt` 기준으로 가상환경에서 설치·실행 가능함을 확인

[예시]
Structured Output 응답 스키마 예시:

```python
class NewsSummary(BaseModel):
    title: str
    summary: str        # 3~5문장 핵심 요약
    key_points: list[str]
    source: str          # 언론사명
    source_url: str      # 원문 링크 (필수)
    published_at: str
```
