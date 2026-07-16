"""
LCEL 체인 구성 모듈
- ChatPromptTemplate으로 시스템/유저 메시지를 분리 (MUST 조건)
- Output Parser 대신 with_structured_output(Pydantic)으로 구조화 응답 강제
- 프롬프트는 references/prompt-guide.md 8섹션 표준을 반영해 시스템 메시지에 조립함
  (직접 실행 전 클로니 승인 없이 합리적 기본값으로 진행 -> 최종 보고서에 확인 필요 사항으로 명시)
"""
from __future__ import annotations

from langchain_core.prompts import ChatPromptTemplate
from langchain_groq import ChatGroq

from config import GROQ_API_KEY, GROQ_MODEL
from schemas import NewsSummary

# [역할]/[처리]/[제약조건]을 반영한 시스템 메시지. 유저 메시지와 분리해 지시문/데이터 혼용을 방지함.
SYSTEM_PROMPT = """[역할]
당신은 저널리즘 에디터 경력의 뉴스 요약 전문가입니다.

[맥락]
- 내 상황: 바쁜 팀장에게 전달할 뉴스 브리핑 작성
- 결과물 독자: 업무 배경 지식이 적은 팀장

[처리]
- 원문에 없는 사실을 추가하지 않음 (추측·과장·왜곡 금지)
- 5W1H(누가/언제/어디서/무엇을/어떻게/왜) 기준으로 핵심 사실만 추출
- summary 필드는 군더더기 없는 문장으로 3~5문장 압축
- key_points 필드는 핵심 포인트 2~5개를 목록으로 작성
- 원문의 논지·맥락을 훼손하지 않음
- 톤앤매너: 담백하고 간결한 보고체
- source, source_url 필드는 입력으로 주어진 언론사명·원문 URL을 그대로 사용 (누락 금지)
- published_at 필드는 입력된 발행일을 사용하고, 확인 불가 시 "확인불가"로 표기

[제약조건]
- MUST: 원문에 근거한 사실만 포함
- MUST NOT: 원문에 없는 추측·과장·왜곡 금지
"""

# [입력]/[출력] 섹션. 원문은 XML 태그(<원문>)로 감싸 지시문과 데이터를 구분함.
HUMAN_PROMPT = """[목표]
아래 뉴스 기사 원문을 핵심만 압축한 구조화 요약 작성

[입력]
- 제목: {title}
- 언론사: {source}
- 발행일: {published_at}
- 원문 URL: {source_url}
- 뉴스 원문: 아래 XML 태그 안 텍스트

<원문>
{article_text}
</원문>

[출력]
- NewsSummary 스키마에 맞는 구조화 응답
"""

prompt_template = ChatPromptTemplate.from_messages(
    [
        ("system", SYSTEM_PROMPT),
        ("human", HUMAN_PROMPT),
    ]
)


def build_structured_chain():
    """
    LCEL 체인: ChatPromptTemplate | ChatGroq.with_structured_output(NewsSummary)
    - Output Parser(PydanticOutputParser 등)를 별도로 쓰지 않고 with_structured_output으로 스키마를 강제함
    - method="function_calling": Groq openai/gpt-oss-120b의 tool-calling으로 스키마를 채움
    - astream() 호출 시 tool_call_chunks 기반으로 점진적 부분 결과가 흘러나옴 (비동기 스트리밍)
    """
    if not GROQ_API_KEY:
        raise RuntimeError("GROQ_API_KEY가 설정되지 않았습니다. 워크스페이스 루트 .env 파일을 확인하세요.")

    llm = ChatGroq(
        model=GROQ_MODEL,
        api_key=GROQ_API_KEY,
        temperature=0.2,
    )
    structured_llm = llm.with_structured_output(NewsSummary, method="function_calling")
    return prompt_template | structured_llm
