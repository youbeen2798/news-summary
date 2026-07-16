"""
뉴스 요약 CLI 앱 (진입점)아니 

워크플로우:
  1) 터미널로 뉴스 URL 입력받기
  2) curl로 .temp/{filename}에 원문 저장 (콜리의 수집 규칙 준수)
  3) HTML에서 제목/언론사/날짜/본문 추출 (노이즈 제거)
  4) Groq(openai/gpt-oss-120b)에 요약 요청
  5) 응답 JSON 파싱
  6) results/{주제}_{YYYYMMDD}_{HHMM}.html 로 렌더링

원칙: 각 단계 실패 시 추측으로 보완하지 않고 실패 사유를 명확히 출력한 뒤 중단한다.
"""
from __future__ import annotations

import sys

from config import mask_key, GROQ_API_KEY, GROQ_MODEL
from collector import fetch_html, CollectError                                                                    
from extractor import extract, ExtractError
from summarizer import summarize, SummarizeError
from renderer import render


def main() -> int:
    print("=" * 60)
    print("뉴스 요약 CLI")
    print(f"- 사용 모델: {GROQ_MODEL}")
    print(f"- GROQ_API_KEY 로드 상태: {mask_key(GROQ_API_KEY)}")
    print("=" * 60)

    url = input("요약할 뉴스 기사 URL을 입력하세요: ").strip()
    if not url:
        print("[중단] URL이 입력되지 않았습니다.")
        return 1

    # 1) 원문 수집
    print(f"\n[1/4] 원문 수집 중... ({url})")
    try:
        collect_result = fetch_html(url)
    except CollectError as exc:
        print(f"[실패] 원문 수집 실패: {exc}")
        print("       -> 페이월/로그인/동적 렌더링/네트워크 문제일 수 있습니다. 내용을 임의로 지어내지 않고 중단합니다.")
        return 1
    print(f"       저장 완료: {collect_result.saved_path} (HTTP {collect_result.http_status})")

    # 2) 본문/메타데이터 추출
    print("[2/4] 본문/메타데이터 추출 중...")
    try:
        article = extract(collect_result.saved_path, url)
    except ExtractError as exc:
        print(f"[실패] 본문 추출 실패: {exc}")
        return 1
    print(f"       제목: {article.title}")
    print(f"       언론사: {article.source}")
    print(f"       발행일: {article.date}")
    print(f"       본문 길이: {len(article.body_text)}자")

    # 3) LLM 요약 요청
    print("[3/4] Groq LLM 요약 요청 중...")
    try:
        summary = summarize(article)
    except SummarizeError as exc:
        print(f"[실패] LLM 요약 실패: {exc}")
        return 1
    if summary.parse_failed:
        print("       [경고] LLM 응답 JSON 파싱 실패 -> 원문 응답을 그대로 리포트에 표기합니다.")
    else:
        print(f"       요약: {summary.summary}")
        print(f"       핵심 포인트 {len(summary.key_points)}개 추출")

    # 4) HTML 리포트 생성
    print("[4/4] HTML 리포트 생성 중...")
    output_path = render(summary, url)
    print(f"       생성 완료: {output_path}")

    print("\n" + "=" * 60)
    print(f"완료: {output_path}")
    print("=" * 60)
    return 0


if __name__ == "__main__":
    sys.exit(main())
