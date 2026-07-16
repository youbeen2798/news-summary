"""
Streamlit 웹 챗봇 UI
- 뉴스 URL을 채팅 입력으로 받아 LangGraph 파이프라인(수집->추출->요약->렌더링)을 실행
- graph.astream_events()를 동기 이벤트 루프로 직접 순회하여 Groq 응답의 비동기 스트리밍 토큰(tool_call_chunks)을
  실시간으로 화면에 표시함
- 실패 단계(수집/추출/요약/렌더링)는 절대 내용을 지어내지 않고 실패 사유를 그대로 노출하고 중단함
"""
from __future__ import annotations

import asyncio
import time
import uuid

import streamlit as st

from config import GROQ_MODEL, mask_key, GROQ_API_KEY
from graph import build_graph

st.set_page_config(page_title="뉴스 요약 챗봇 (LangChain/LangGraph)", page_icon="📰")

NODE_LABELS = {
    "collect": "1/4 원문 수집 중 (curl)...",
    "extract": "2/4 본문·메타데이터 추출 중...",
    "summarize": "3/4 Groq LLM 요약 생성 중 (스트리밍)...",
    "render": "4/4 HTML 리포트 렌더링 중...",
}

ERROR_FIELDS = ["collect_error", "extract_error", "summarize_error", "render_error"]


@st.cache_resource(show_spinner=False)
def get_graph():
    return build_graph()


def _consume_events_sync(app, inputs, config, holder):
    """
    graph.astream_events()(비동기 제너레이터)를 동기 제너레이터로 변환.
    Streamlit의 st.chat_input 콜백은 동기 컨텍스트이므로, 이벤트 루프를 직접 돌며
    한 스텝씩 진행시켜 tool_call_chunks의 부분 JSON 문자열을 순서대로 yield한다.
    """
    loop = asyncio.new_event_loop()
    agen = app.astream_events(inputs, config=config, version="v2")
    try:
        while True:
            try:
                event = loop.run_until_complete(agen.__anext__())
            except StopAsyncIteration:
                break

            kind = event.get("event")
            name = event.get("name")

            if kind == "on_chain_start" and name in NODE_LABELS:
                holder["status"].update(label=NODE_LABELS[name], state="running")

            elif kind == "on_chat_model_stream":
                chunk = event["data"].get("chunk")
                tool_chunks = getattr(chunk, "tool_call_chunks", None) or []
                for tc in tool_chunks:
                    args_piece = tc.get("args")
                    if args_piece:
                        holder["raw_json"] += args_piece
                        yield args_piece
    finally:
        loop.close()


def render_summary_card(summary: dict, result_path: str | None):
    st.markdown(f"### {summary.get('title', '확인불가')}")
    meta_cols = st.columns(3)
    meta_cols[0].markdown(f"**언론사**\n\n{summary.get('source', '확인불가')}")
    meta_cols[1].markdown(f"**발행일**\n\n{summary.get('published_at', '확인불가')}")
    meta_cols[2].markdown(f"**원문 링크**\n\n[바로가기]({summary.get('source_url', '#')})")
    st.markdown("**핵심 요약**")
    st.write(summary.get("summary", ""))
    key_points = summary.get("key_points") or []
    if key_points:
        st.markdown("**핵심 포인트**")
        for point in key_points:
            st.markdown(f"- {point}")
    if result_path:
        st.success(f"HTML 리포트 생성 완료: `{result_path}`")


def main():
    st.title("📰 뉴스 요약 챗봇")
    st.caption(
        f"LangChain · LangGraph · Streamlit 기반 · 모델: `{GROQ_MODEL}` · "
        f"GROQ_API_KEY: {mask_key(GROQ_API_KEY)}"
    )
    st.caption("뉴스 기사 URL을 입력하면 원문을 수집(curl)하여 핵심만 요약해 드립니다.")

    if "messages" not in st.session_state:
        st.session_state.messages = []

    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            if message.get("kind") == "summary":
                render_summary_card(message["summary"], message.get("result_path"))
            else:
                st.markdown(message["content"])

    url = st.chat_input("요약할 뉴스 기사 URL을 입력하세요 (예: https://www.yna.co.kr/view/...)")
    if not url:
        return

    st.session_state.messages.append({"role": "user", "content": url, "kind": "text"})
    with st.chat_message("user"):
        st.markdown(url)

    app = get_graph()
    thread_id = str(uuid.uuid4())
    config = {"configurable": {"thread_id": thread_id}}
    inputs = {"url": url.strip()}

    with st.chat_message("assistant"):
        holder = {"raw_json": ""}
        with st.status(NODE_LABELS["collect"], expanded=False) as status:
            holder["status"] = status
            with st.expander("실시간 생성 로그 (구조화 응답 원시 스트림)", expanded=False):
                st.write_stream(_consume_events_sync(app, inputs, config, holder))
            status.update(label="완료", state="complete")

        final_state = app.get_state(config).values

        error_message = None
        for field in ERROR_FIELDS:
            if final_state.get(field):
                error_message = final_state[field]
                break

        if error_message:
            st.error(f"파이프라인 중단: {error_message}")
            st.caption("원문을 임의로 지어내지 않고 실패 사유만 보고합니다.")
            st.session_state.messages.append(
                {"role": "assistant", "content": f"파이프라인 중단: {error_message}", "kind": "text"}
            )
            return

        summary = final_state.get("summary")
        result_path = final_state.get("result_path")
        if not summary:
            st.error("요약 결과를 생성하지 못했습니다 (원인 불명). 로그를 확인해 주세요.")
            return

        render_summary_card(summary, result_path)
        st.session_state.messages.append(
            {"role": "assistant", "kind": "summary", "summary": summary, "result_path": result_path}
        )


if __name__ == "__main__":
    main()
