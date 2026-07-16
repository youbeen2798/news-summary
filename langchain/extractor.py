"""
본문/메타데이터 추출 모듈
- 원칙: 추측 보완 금지. 추출 실패 항목은 "확인불가"로 표기
- 광고/네비게이션 등 노이즈 태그 제거 후 본문 텍스트만 추출
- app/extractor.py의 로직을 참고하되 langchain/ 내 self-contained 모듈로 독립 구현함
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

from bs4 import BeautifulSoup

UNKNOWN = "확인불가"
NOISE_TAGS = ["script", "style", "nav", "header", "footer", "aside", "iframe", "form", "noscript", "svg"]
MIN_BODY_LENGTH = 200
MAX_BODY_CHARS_FOR_LLM = 8000


class ExtractError(Exception):
    """본문 추출 실패 (본문을 확보하지 못해 요약을 진행할 수 없는 경우)."""


@dataclass
class Article:
    title: str
    source: str
    date: str
    body_text: str
    url: str


def extract(html_path: Path, url: str) -> Article:
    raw = html_path.read_text(encoding="utf-8", errors="replace")
    soup = BeautifulSoup(raw, "lxml")

    for tag_name in NOISE_TAGS:
        for tag in soup.find_all(tag_name):
            tag.decompose()

    title = _extract_title(soup)
    source = _extract_source(soup, url)
    date = _extract_date(soup)
    body_text = _extract_body(soup)

    if len(body_text) < MIN_BODY_LENGTH:
        raise ExtractError(
            f"본문 추출 실패: 확보된 텍스트가 {len(body_text)}자로 너무 짧습니다 "
            f"(최소 {MIN_BODY_LENGTH}자 필요). 동적 렌더링(자바스크립트 기반) 페이지이거나 "
            f"본문 구조를 인식하지 못했을 가능성이 있습니다."
        )

    return Article(
        title=title,
        source=source,
        date=date,
        body_text=body_text[:MAX_BODY_CHARS_FOR_LLM],
        url=url,
    )


def _extract_title(soup: BeautifulSoup) -> str:
    og_title = soup.find("meta", property="og:title")
    if og_title and og_title.get("content", "").strip():
        return og_title["content"].strip()
    if soup.title and soup.title.get_text(strip=True):
        return soup.title.get_text(strip=True)
    h1 = soup.find("h1")
    if h1 and h1.get_text(strip=True):
        return h1.get_text(strip=True)
    return UNKNOWN


def _extract_source(soup: BeautifulSoup, url: str) -> str:
    og_site = soup.find("meta", property="og:site_name")
    if og_site and og_site.get("content", "").strip():
        return og_site["content"].strip()
    meta_author = soup.find("meta", attrs={"name": "author"})
    if meta_author and meta_author.get("content", "").strip():
        return meta_author["content"].strip()
    domain = urlparse(url).netloc
    if domain:
        return domain
    return UNKNOWN


def _extract_date(soup: BeautifulSoup) -> str:
    meta_candidates = [
        ("meta", {"property": "article:published_time"}),
        ("meta", {"name": "article:published_time"}),
        ("meta", {"name": "date"}),
        ("meta", {"name": "pubdate"}),
        ("meta", {"itemprop": "datePublished"}),
    ]
    for tag_name, attrs in meta_candidates:
        tag = soup.find(tag_name, attrs=attrs)
        if tag and tag.get("content", "").strip():
            return tag["content"].strip()

    time_tag = soup.find("time")
    if time_tag:
        if time_tag.get("datetime", "").strip():
            return time_tag["datetime"].strip()
        if time_tag.get_text(strip=True):
            return time_tag.get_text(strip=True)

    return UNKNOWN


def _extract_body(soup: BeautifulSoup) -> str:
    """
    본문일 가능성이 높은 컨테이너를 우선 탐색하고,
    없으면 <p> 태그가 가장 많은 컨테이너를 본문으로 간주.
    """
    candidates = soup.select("article") or soup.select(
        "[class*=article-body], [class*=article_body], [id*=article-body], "
        "[class*=news-content], [id*=news-content], [class*=content-body]"
    )
    best_text = ""
    for container in candidates:
        text = _paragraphs_to_text(container)
        if len(text) > len(best_text):
            best_text = text

    if len(best_text) >= MIN_BODY_LENGTH:
        return best_text

    # 폴백: 전체 문서에서 <p> 태그 텍스트를 모두 모음
    fallback_text = _paragraphs_to_text(soup)
    return fallback_text if len(fallback_text) > len(best_text) else best_text


def _paragraphs_to_text(container) -> str:
    paragraphs = [p.get_text(" ", strip=True) for p in container.find_all("p")]
    paragraphs = [p for p in paragraphs if len(p) > 20]  # 짧은 네비게이션/캡션성 텍스트 제외
    text = "\n".join(paragraphs)
    return re.sub(r"\n{3,}", "\n\n", text).strip()
