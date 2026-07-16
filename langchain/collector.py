"""
원문 수집 모듈 (콜리의 수집 규칙 준수)
- 규칙: curl {URL} > .temp/{filename} (동일 파일 있으면 덮어씀)
- 원칙: 수집 실패 시 내용을 추측/생성하지 않고 실패 사유를 명확히 알리고 중단
- app/collector.py의 로직을 참고하되 langchain/ 내 self-contained 모듈로 독립 구현함
"""
from __future__ import annotations

import re
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

from config import TEMP_DIR

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)
TIMEOUT_SECONDS = 20


class CollectError(Exception):
    """원문 수집 실패 (페이월/로그인/타임아웃/네트워크 오류 등)."""


@dataclass
class CollectResult:
    url: str
    saved_path: Path
    http_status: int


def _safe_filename(url: str) -> str:
    """URL로부터 .temp/ 에 저장할 안전한 파일명 생성."""
    parsed = urlparse(url)
    domain = re.sub(r"[^0-9a-zA-Z.-]", "_", parsed.netloc) or "unknown"
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    return f"{domain}_{timestamp}.html"


def fetch_html(url: str) -> CollectResult:
    """
    콜리의 수집 규칙 'curl {URL} > .temp/{filename}'을 실제 curl 서브프로세스로 실행.
    - -L: 리다이렉트 추적
    - --fail: HTTP 4xx/5xx를 오류로 처리 (본문을 지어내지 않기 위함)
    - -A: 일부 언론사의 curl 기본 UA 차단 우회용 브라우저 UA 지정
    - -w: 실제 HTTP 상태 코드를 별도로 획득해 진단에 사용
    """
    if not url or not url.strip().lower().startswith(("http://", "https://")):
        raise CollectError(f"올바른 URL 형식이 아닙니다: '{url}'")

    TEMP_DIR.mkdir(parents=True, exist_ok=True)
    filename = _safe_filename(url)
    saved_path = TEMP_DIR / filename

    cmd = [
        "curl",
        "-sS",
        "-L",
        "--fail",
        "--max-time",
        str(TIMEOUT_SECONDS),
        "-A",
        USER_AGENT,
        "-w",
        "\n__HTTP_STATUS__:%{http_code}",
        "-o",
        str(saved_path),
        url,
    ]

    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=TIMEOUT_SECONDS + 5,
        )
    except subprocess.TimeoutExpired as exc:
        _cleanup(saved_path)
        raise CollectError(
            f"원문 수집 타임아웃({TIMEOUT_SECONDS}초 초과): {url}"
        ) from exc

    status_match = re.search(r"__HTTP_STATUS__:(\d+)", proc.stdout or "")
    http_status = int(status_match.group(1)) if status_match else 0

    if proc.returncode != 0:
        _cleanup(saved_path)
        reason = _diagnose_curl_error(proc.returncode, proc.stderr, http_status)
        raise CollectError(reason)

    if not saved_path.exists() or saved_path.stat().st_size == 0:
        _cleanup(saved_path)
        raise CollectError(f"원문이 비어 있습니다(0바이트): {url}")

    return CollectResult(url=url, saved_path=saved_path, http_status=http_status)


def _cleanup(path: Path) -> None:
    try:
        if path.exists():
            path.unlink()
    except OSError:
        pass


def _diagnose_curl_error(returncode: int, stderr: str, http_status: int) -> str:
    stderr = (stderr or "").strip()
    if http_status in (401, 403):
        return (
            f"수집 실패(HTTP {http_status}): 로그인/페이월 등으로 접근이 차단된 것으로 추정됩니다. "
            f"curl 메시지: {stderr}"
        )
    if http_status == 404:
        return f"수집 실패(HTTP 404): 기사 페이지를 찾을 수 없습니다. curl 메시지: {stderr}"
    if http_status >= 500:
        return f"수집 실패(HTTP {http_status}): 서버 오류입니다. curl 메시지: {stderr}"
    if returncode == 28:
        return f"수집 실패: 응답 시간 초과(타임아웃). curl 메시지: {stderr}"
    if returncode == 6:
        return f"수집 실패: 도메인을 확인(DNS)할 수 없습니다. curl 메시지: {stderr}"
    return f"수집 실패(curl exit={returncode}, http_status={http_status}): {stderr or '알 수 없는 오류'}"
