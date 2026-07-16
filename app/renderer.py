"""
HTML 리포트 렌더링 모듈
- 팀장님이 한눈에 볼 수 있도록 제목/언론사/날짜/요약/핵심포인트를 깔끔하게 배치
- 파일명: results/{뉴스주제}_{YYYYMMDD}_{HHMM}.html (한글/특수문자 안전 처리)
"""
from __future__ import annotations

import html
import re
import time
from pathlib import Path

from config import RESULTS_DIR
from summarizer import SummaryResult

INVALID_FILENAME_CHARS = r'[\\/:*?"<>|]'
MAX_TOPIC_LENGTH = 40

TEMPLATE = """<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{title} - 뉴스 요약</title>
<style>
  body {{
    font-family: "Malgun Gothic", "Apple SD Gothic Neo", sans-serif;
    background: #f4f5f7;
    color: #222;
    margin: 0;
    padding: 40px 16px;
  }}
  .card {{
    max-width: 720px;
    margin: 0 auto;
    background: #fff;
    border-radius: 12px;
    box-shadow: 0 2px 10px rgba(0,0,0,0.08);
    padding: 32px 36px;
  }}
  h1 {{
    font-size: 22px;
    line-height: 1.4;
    margin: 0 0 12px 0;
    color: #1a1a1a;
  }}
  .meta {{
    color: #666;
    font-size: 13px;
    margin-bottom: 24px;
    border-bottom: 1px solid #eee;
    padding-bottom: 16px;
  }}
  .meta span {{
    margin-right: 14px;
  }}
  .section-label {{
    font-size: 13px;
    font-weight: bold;
    color: #0b5cff;
    margin: 20px 0 8px 0;
  }}
  .summary {{
    font-size: 15.5px;
    line-height: 1.7;
    white-space: pre-line;
  }}
  ul.key-points {{
    margin: 0;
    padding-left: 20px;
    font-size: 14.5px;
    line-height: 1.8;
  }}
  .parse-warning {{
    margin-top: 20px;
    padding: 12px 14px;
    background: #fff4e5;
    border: 1px solid #ffcc80;
    border-radius: 8px;
    font-size: 13px;
    color: #8a5000;
  }}
  .raw-text {{
    white-space: pre-wrap;
    font-size: 13px;
    background: #f8f8f8;
    padding: 12px;
    border-radius: 8px;
    margin-top: 8px;
  }}
  .footer {{
    margin-top: 28px;
    font-size: 11px;
    color: #aaa;
  }}
</style>
</head>
<body>
  <div class="card">
    <h1>{title}</h1>
    <div class="meta">
      <span>언론사: {source}</span>
      <span>발행일: {date}</span>
      <span>원문: <a href="{url}" target="_blank" rel="noopener">링크</a></span>
    </div>
    {body}
    <div class="footer">생성 시각: {generated_at} · news-summary 파이프라인 자동 생성</div>
  </div>
</body>
</html>
"""


def _sanitize_filename_part(text: str) -> str:
    text = re.sub(INVALID_FILENAME_CHARS, "_", text)
    text = re.sub(r"\s+", "_", text).strip("_")
    return text[:MAX_TOPIC_LENGTH] or "뉴스요약"


def _build_body_html(summary: SummaryResult) -> str:
    if summary.parse_failed:
        escaped_raw = html.escape(summary.raw_text or "(빈 응답)")
        return (
            '<div class="parse-warning">'
            "LLM 응답을 JSON으로 파싱하지 못했습니다. 아래는 모델의 원문 응답입니다."
            f'<div class="raw-text">{escaped_raw}</div>'
            "</div>"
        )

    summary_html = html.escape(summary.summary).replace("\n", "<br>")
    points_html = "".join(
        f"<li>{html.escape(str(point))}</li>" for point in summary.key_points
    )
    return (
        '<div class="section-label">핵심 요약</div>'
        f'<div class="summary">{summary_html}</div>'
        '<div class="section-label">핵심 포인트</div>'
        f'<ul class="key-points">{points_html}</ul>'
    )


def render(summary: SummaryResult, url: str) -> Path:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    topic = _sanitize_filename_part(summary.title or "뉴스요약")
    timestamp = time.strftime("%Y%m%d_%H%M")
    filename = f"{topic}_{timestamp}.html"
    output_path = RESULTS_DIR / filename

    html_content = TEMPLATE.format(
        title=html.escape(summary.title or "확인불가"),
        source=html.escape(summary.source or "확인불가"),
        date=html.escape(summary.date or "확인불가"),
        url=html.escape(url),
        body=_build_body_html(summary),
        generated_at=time.strftime("%Y-%m-%d %H:%M:%S"),
    )

    output_path.write_text(html_content, encoding="utf-8")
    return output_path
