"""
LangGraph 상태(State) 및 Structured Output 스키마 정의
- NewsSummary: Groq 구조화 출력 응답 스키마 (source/source_url 필수)
- GraphState: 그래프 노드 간 공유 상태 (MemorySaver로 체크포인트됨)
"""
from __future__ import annotations

from typing import Optional, TypedDict

from pydantic import BaseModel, Field


class NewsSummary(BaseModel):
    """뉴스 기사 구조화 요약 결과 (Output Parser 대신 with_structured_output으로 강제되는 스키마)."""

    title: str = Field(description="기사 제목")
    summary: str = Field(description="5W1H 기반 핵심 요약, 3~5문장")
    key_points: list[str] = Field(default_factory=list, description="핵심 포인트 목록 (2~5개)")
    source: str = Field(description="언론사명")
    source_url: str = Field(description="원문 기사 URL (필수)")
    published_at: str = Field(description="발행일. 확인 불가 시 '확인불가'로 표기")


class GraphState(TypedDict, total=False):
    """LangGraph 노드 간 공유 상태. MemorySaver가 thread_id 단위로 체크포인트함."""

    url: str
    html_path: str
    title: str
    source: str
    published_at: str
    body_text: str
    collect_error: Optional[str]
    extract_error: Optional[str]
    summarize_error: Optional[str]
    render_error: Optional[str]
    summary: Optional[dict]
    result_path: Optional[str]
