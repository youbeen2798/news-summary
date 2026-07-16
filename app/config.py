"""
공통 설정 모듈
- .env 파일 로드 (워크스페이스 루트 기준, python-dotenv의 상위 디렉터리 탐색 이용)
- 경로 상수 정의 (.temp, results)
"""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import find_dotenv, load_dotenv

# app/ 디렉터리 기준 경로
APP_DIR = Path(__file__).resolve().parent
TEMP_DIR = APP_DIR / ".temp"
RESULTS_DIR = APP_DIR / "results"

# .env는 워크스페이스 루트(app/의 상위 폴더)에 위치 -> 상위 디렉터리 자동 탐색
_dotenv_path = find_dotenv(usecwd=True)
if not _dotenv_path:
    # 실행 위치가 app/ 밖일 수 있으므로 상위 폴더도 명시적으로 확인
    candidate = APP_DIR.parent / ".env"
    _dotenv_path = str(candidate) if candidate.exists() else ""
load_dotenv(_dotenv_path if _dotenv_path else None)

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = "openai/gpt-oss-120b"

TEMP_DIR.mkdir(parents=True, exist_ok=True)
RESULTS_DIR.mkdir(parents=True, exist_ok=True)


def mask_key(key: str) -> str:
    """로그 출력용 API 키 마스킹 (앞 4자리만 노출)."""
    if not key:
        return "(설정되지 않음)"
    if len(key) <= 8:
        return "****"
    return f"{key[:4]}{'*' * (len(key) - 8)}{key[-4:]}"
