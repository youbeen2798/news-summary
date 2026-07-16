"""
Groq LLM(openai/gpt-oss-120b) 기반 요약 모듈
- 써머의 요약 원칙을 반영한 프롬프트 템플릿을 그대로 사용 (내용 판단은 여기서 하지 않음)
- 응답 JSON 파싱, 실패 시 1회 재요청, 그래도 실패하면 원문 노출 + 파싱 실패 플래그
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field

from groq import Groq

from config import GROQ_API_KEY, GROQ_MODEL
from extractor import Article

# [입력]의 프롬프트 템플릿을 그대로 사용 (변수만 치환). JSON 스키마의 중괄호와 충돌하지 않도록
# str.format() 대신 단순 치환(replace)으로 변수를 채운다.
PROMPT_TEMPLATE = """[목표]
뉴스 기사 원문을 핵심만 압축한 요약 작성

[역할]
당신은 저널리즘 에디터 경력의 뉴스 요약 전문가입니다.

[맥락]
- 내 상황: 바쁜 팀장에게 전달할 뉴스 브리핑 작성
- 결과물 독자: 업무 배경 지식이 적은 팀장

[입력]
- 제목: __TITLE__
- 언론사: __SOURCE__
- 발행일: __DATE__
- 뉴스 원문: 아래 XML 태그 안 텍스트
<원문>
__ARTICLE_TEXT__
</원문>

[처리]
- 원문에 없는 사실을 추가하지 않음 (추측·과장 금지)
- 5W1H(누가/언제/어디서/무엇을/어떻게/왜) 기준으로 핵심 사실만 추출
- 군더더기 없는 문장으로 3~5문장 압축
- 원문의 논지·맥락을 훼손하지 않음
- 톤앤매너: 담백하고 간결한 보고체
- 출력은 아래 JSON 스키마만 반환 (다른 텍스트 금지): {"title": "", "source": "", "date": "", "summary": "", "key_points": ["", ""]}

[출력]
- 위 JSON 스키마의 순수 JSON 문자열 (마크다운 코드블록 금지)

[제약조건]
- MUST: 원문에 근거한 사실만 포함
- MUST NOT: 원문에 없는 추측·과장·왜곡 금지
- 완료조건: JSON.parse가 성공하는 응답
"""


class SummarizeError(Exception):
    """LLM 호출 자체가 실패한 경우 (API 오류, 키 누락 등)."""


@dataclass
class SummaryResult:
    title: str
    source: str
    date: str
    summary: str
    key_points: list = field(default_factory=list)
    parse_failed: bool = False
    raw_text: str = ""


def _build_prompt(article: Article) -> str:
    prompt = PROMPT_TEMPLATE
    prompt = prompt.replace("__TITLE__", article.title)
    prompt = prompt.replace("__SOURCE__", article.source)
    prompt = prompt.replace("__DATE__", article.date)
    prompt = prompt.replace("__ARTICLE_TEXT__", article.body_text)
    return prompt


def _call_groq(client: Groq, prompt: str) -> str:
    response = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"},
        temperature=0.2,
    )
    return response.choices[0].message.content or ""


def _try_parse(raw_text: str) -> dict | None:
    text = raw_text.strip()
    # 혹시 모델이 코드블록으로 감싼 경우를 대비한 방어적 처리
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:].strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return None


def summarize(article: Article) -> SummaryResult:
    if not GROQ_API_KEY:
        raise SummarizeError(
            "GROQ_API_KEY가 설정되지 않았습니다. .env 파일을 확인해 주세요."
        )

    client = Groq(api_key=GROQ_API_KEY)
    prompt = _build_prompt(article)

    try:
        raw_text = _call_groq(client, prompt)
    except Exception as exc:  # Groq SDK 예외 전반 (네트워크/인증/한도 등)
        raise SummarizeError(f"Groq API 호출 실패: {exc}") from exc

    parsed = _try_parse(raw_text)

    if parsed is None:
        # 1회 재요청
        try:
            raw_text_retry = _call_groq(client, prompt)
        except Exception as exc:
            raise SummarizeError(f"Groq API 재호출 실패: {exc}") from exc
        parsed = _try_parse(raw_text_retry)
        raw_text = raw_text_retry if parsed is not None else raw_text_retry

    if parsed is None:
        return SummaryResult(
            title=article.title,
            source=article.source,
            date=article.date,
            summary="",
            key_points=[],
            parse_failed=True,
            raw_text=raw_text,
        )

    return SummaryResult(
        title=parsed.get("title") or article.title,
        source=parsed.get("source") or article.source,
        date=parsed.get("date") or article.date,
        summary=parsed.get("summary", ""),
        key_points=parsed.get("key_points", []) or [],
        parse_failed=False,
        raw_text=raw_text,
    )
