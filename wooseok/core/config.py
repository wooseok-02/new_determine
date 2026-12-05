import os
from pathlib import Path

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")


def get_required_env(key: str) -> str:
    value = os.getenv(key)

    if not value or not value.strip():
        raise ValueError(
            f"필수 환경 변수가 설정되지 않았습니다: {key}"
        )

    return value.strip()