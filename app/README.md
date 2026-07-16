# 뉴스 요약 CLI

## 개요

뉴스 기사 URL 1개를 입력받아 원문을 수집하고, Groq LLM(`openai/gpt-oss-120b`)으로 핵심만 요약한 뒤
팀장님이 한눈에 볼 수 있는 HTML 리포트로 저장하는 Python CLI 앱임.

### 주요 기능

- URL 원문 수집: `curl`로 `.temp/{filename}`에 저장 (콜리의 수집 규칙 준수, 동일 파일 있으면 덮어씀)
- 본문/제목/언론사/발행일 추출: 광고·네비게이션 등 노이즈 태그 제거 후 본문만 추출
- Groq LLM 요약: 5W1H 기반 3~5문장 요약 + 핵심 포인트 JSON 응답
- HTML 리포트 생성: `results/{뉴스주제}_{YYYYMMDD}_{HHMM}.html`
- 실패 처리: 페이월/로그인/타임아웃/본문 미확보/JSON 파싱 실패 등 모든 실패 지점에서 추측으로 내용을  
  지어내지 않고 실패 사유를 명확히 출력한 뒤 중단함

## 실행방법

### 1. 가상환경 설정

```bash
cd app
python -m venv venv
```

Windows(PowerShell):

```powershell
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Windows(Git Bash):

```bash
source venv/Scripts/activate
pip install -r requirements.txt
```

### 2. 환경변수 설정

워크스페이스 루트(`app/`의 상위 폴더)의 `.env` 파일에 아래와 같이 `GROQ_API_KEY`가 설정되어 있어야 함  
(본 저장소에는 이미 설정되어 있으며, `python-dotenv`가 상위 디렉터리까지 자동으로 탐색해 로드함).

```
GROQ_API_KEY=gsk_xxx...
```

### 3. 실행

```bash
python main.py
```

실행 후 터미널에 표시되는 안내에 따라 뉴스 기사 URL을 입력하면 됨.  
정상 완료 시 `results/{뉴스주제}_{YYYYMMDD}_{HHMM}.html` 파일이 생성됨.

## 주요 소스설명

| 파일 | 역할 |
|------|------|
| `main.py` | CLI 진입점. URL 입력 → 수집 → 추출 → 요약 → 렌더링 순서로 각 모듈을 호출하고, 단계별 진행 상황과 실패 사유를 터미널에 출력함 |
| `config.py` | `.env` 로드(상위 디렉터리 자동 탐색), `.temp`/`results` 경로 상수, Groq 모델명(`openai/gpt-oss-120b`), API 키 마스킹 유틸 정의 |
| `collector.py` | 콜리의 수집 규칙(`curl {URL} > .temp/{filename}`)을 실제 `curl` 서브프로세스로 실행. `-L`(리다이렉트 추적), `--fail`(HTTP 4xx/5xx를 오류로 처리), `-A`(브라우저 User-Agent)로 안정성을 높였고, 실패 시 원인(타임아웃/DNS/HTTP 상태 등)을 구분해 메시지로 반환함 |
| `extractor.py` | `BeautifulSoup(lxml)`로 HTML 파싱. `script/style/nav/header/footer/aside` 등 노이즈 태그 제거 후 `og:title`/`og:site_name`/`article:published_time` 메타태그와 본문 `<p>` 태그를 기반으로 제목·언론사·날짜·본문을 추출. 추출 실패 항목은 "확인불가"로 표기하고, 본문 자체를 확보하지 못하면 예외를 발생시켜 이후 단계(LLM 요약)를 진행하지 않음 |
| `summarizer.py` | 써머의 요약 원칙이 반영된 프롬프트 템플릿(8섹션 표준, `<원문>` XML 태그로 원문 임베딩)에 기사 데이터를 치환해 Groq(`openai/gpt-oss-120b`)에 `response_format={"type": "json_object"}`로 요청. 응답 JSON 파싱 실패 시 1회 재요청하고, 그래도 실패하면 원문 텍스트를 그대로 노출하며 `parse_failed` 플래그를 세움 |
| `renderer.py` | 요약 결과를 카드형 HTML 템플릿에 렌더링. 제목에서 파일명에 쓸 수 없는 문자(`\/:*?"<>\|`)를 제거해 안전한 파일명을 생성하고 `results/{주제}_{YYYYMMDD}_{HHMM}.html`로 저장 |

### 동작 검증 근거

`https://www.yna.co.kr/view/AKR20260714145151530` (연합뉴스, "황우석 전 교수 최고과학기술인상 취소…수상  
22년만에 박탈(종합)") URL로 전체 파이프라인을 실제 실행해 다음을 확인함.

- `.temp/www.yna.co.kr_20260715_142329.html` (약 160KB) 원문 저장 확인
- 제목/언론사/발행일 정상 추출, 본문 980자 확보
- Groq 응답 JSON 정상 파싱 (3~5문장 요약 + 핵심 포인트 2개)
- `results/황우석_전_교수_최고과학기술인상_취소…수상_22년만에_박탈(종합)_20260715_1423.html` 생성 확인

또한 존재하지 않는 기사 URL로 실패 경로도 검증함: 해당 URL은 HTTP 200으로 응답하지만 본문 텍스트가  
78자에 불과해 최소 기준(200자)에 미달, "본문 추출 실패" 메시지와 함께 안전하게 중단되고 임의의  
내용을 지어내지 않음을 확인함.
