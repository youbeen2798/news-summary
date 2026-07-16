"""
LangGraph 워크플로우 정의
- 노드: collect(수집) -> extract(추출) -> summarize(요약) -> render(렌더링)
- MemorySaver로 thread_id 단위 체크포인트를 남겨 노드 간 상태 공유 및 트랜잭션(단계별 실행) 분리
- 각 단계 실패 시 원인을 state에 기록하고 조건부 엣지로 즉시 종료 (임의 보완 금지, 콜리/써머 원칙 준수)
"""
from __future__ import annotations

from pathlib import Path

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, StateGraph

from chains import build_structured_chain
from collector import CollectError, fetch_html
from extractor import ExtractError, extract
from renderer import render
from schemas import GraphState, NewsSummary


def collect_node(state: GraphState) -> dict:
    url = state["url"]
    try:
        result = fetch_html(url)
    except CollectError as exc:
        return {"collect_error": str(exc)}
    return {"html_path": str(result.saved_path), "collect_error": None}


def extract_node(state: GraphState) -> dict:
    try:
        article = extract(Path(state["html_path"]), state["url"])
    except ExtractError as exc:
        return {"extract_error": str(exc)}
    return {
        "title": article.title,
        "source": article.source,
        "published_at": article.date,
        "body_text": article.body_text,
        "extract_error": None,
    }


async def summarize_node(state: GraphState) -> dict:
    """
    LCEL 체인(ChatPromptTemplate | ChatGroq.with_structured_output)을 astream으로 호출.
    - astream을 직접 순회해야 콜백 매니저가 실제 토큰/툴콜 청크 스트리밍 이벤트를 발생시킴
      (이 노드를 감싼 그래프를 astream_events로 호출하면 이 이벤트가 상위로 전파되어
       Streamlit UI가 실시간 스트리밍을 표시할 수 있음)
    - 마지막으로 수신된 청크가 가장 완전한 상태이므로 이를 NewsSummary로 최종 검증함
    """
    try:
        chain = build_structured_chain()
    except RuntimeError as exc:
        return {"summarize_error": str(exc)}

    inputs = {
        "title": state.get("title", "확인불가"),
        "source": state.get("source", "확인불가"),
        "published_at": state.get("published_at", "확인불가"),
        "source_url": state["url"],
        "article_text": state.get("body_text", ""),
    }

    last_chunk = None
    try:
        async for chunk in chain.astream(inputs):
            last_chunk = chunk
    except Exception as exc:  # Groq API 오류/네트워크 오류 등
        return {"summarize_error": f"Groq 요약 호출 실패: {exc}"}

    if last_chunk is None:
        return {"summarize_error": "Groq로부터 응답을 받지 못했습니다."}

    try:
        if isinstance(last_chunk, NewsSummary):
            summary = last_chunk
        elif isinstance(last_chunk, dict):
            summary = NewsSummary(**last_chunk)
        else:
            summary = NewsSummary.model_validate(last_chunk)
    except Exception as exc:  # 스키마 검증 실패 (필수 필드 누락 등)
        return {"summarize_error": f"구조화 응답 검증 실패: {exc}"}

    # source/source_url이 모델 응답에서 비었거나 다르게 나온 경우 원문 값으로 보정하지 않고
    # 원칙상 필수 필드이므로, 비어 있으면 입력값(사실 그대로)을 그대로 채워 넣는다(추측 아님).
    if not summary.source_url:
        summary.source_url = state["url"]
    if not summary.source:
        summary.source = state.get("source", "확인불가")

    return {"summary": summary.model_dump(), "summarize_error": None}


def render_node(state: GraphState) -> dict:
    try:
        summary = NewsSummary(**state["summary"])
        output_path = render(summary)
    except Exception as exc:
        return {"render_error": f"HTML 렌더링 실패: {exc}"}
    return {"result_path": str(output_path), "render_error": None}


def _after_collect(state: GraphState) -> str:
    return "extract" if not state.get("collect_error") else END


def _after_extract(state: GraphState) -> str:
    return "summarize" if not state.get("extract_error") else END


def _after_summarize(state: GraphState) -> str:
    return "render" if not state.get("summarize_error") else END


def build_graph():
    builder = StateGraph(GraphState)
    builder.add_node("collect", collect_node)
    builder.add_node("extract", extract_node)
    builder.add_node("summarize", summarize_node)
    builder.add_node("render", render_node)

    builder.set_entry_point("collect")
    builder.add_conditional_edges("collect", _after_collect, {"extract": "extract", END: END})
    builder.add_conditional_edges("extract", _after_extract, {"summarize": "summarize", END: END})
    builder.add_conditional_edges("summarize", _after_summarize, {"render": "render", END: END})
    builder.add_edge("render", END)

    checkpointer = MemorySaver()
    return builder.compile(checkpointer=checkpointer)
