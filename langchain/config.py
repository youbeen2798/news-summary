"""
공통 설정 모듈
- .env 파일 로드 (워크스페이스 루트 기준, python-dotenv의 상위 디렉터리 탐색 이용)
- 경로 상수 정의 (.temp, results)
- app/ 코드는 import하지 않음 (langchain/ 독립 self-contained 구성)
"""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import find_dotenv, load_dotenv

# langchain/ 디렉터리 기준 경로
BASE_DIR = Path(__file__).resolve().parent
TEMP_DIR = BASE_DIR / ".temp"
RESULTS_DIR = BASE_DIR / "results"

# .env는 워크스페이스 루트(langchain/의 상위 폴더)에 위치 -> 상위 디렉터리 자동 탐색
_dotenv_path = find_dotenv(usecwd=True)
if not _dotenv_path:
    candidate = BASE_DIR.parent / ".env"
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
