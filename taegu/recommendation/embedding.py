"""정규화된 뉴스 제목과 본문을 로컬 Ollama에서 임베딩한다."""

from math import isfinite

import requests

from taegu.core.config import (
    EMBEDDING_DIMENSION,
    EMBEDDING_MODEL,
    EMBEDDING_NUM_CTX,
    EMBEDDING_TIMEOUT,
    OLLAMA_EMBED_URL,
)
from taegu.schemas.news import News


class NewsEmbeddingError(Exception):
    """뉴스 임베딩 생성 오류."""


def _http_error(response: requests.Response) -> NewsEmbeddingError:
    status = response.status_code
    if 400 <= status < 600:
        try:
            data = response.json()
        except ValueError:
            data = None
        detail = data.get("error") if isinstance(data, dict) else None
        if isinstance(detail, str):
            message = detail.casefold()
            if (
                ("context length" in message or "context window" in message)
                and ("exceed" in message or "too long" in message)
            ):
                return NewsEmbeddingError(
                    f"입력이 컨텍스트 길이 {EMBEDDING_NUM_CTX}를 초과했습니다 "
                    f"(HTTP {status})."
                )

    return NewsEmbeddingError(f"Ollama API 응답 오류 (HTTP {status}).")


def _read_embeddings(
    response: requests.Response, expected_count: int
) -> list[list[float]]:
    try:
        data = response.json()
    except ValueError:
        raise NewsEmbeddingError("Ollama 응답의 JSON 형식이 잘못되었습니다.") from None

    embeddings = data.get("embeddings") if isinstance(data, dict) else None
    if not isinstance(embeddings, list):
        raise NewsEmbeddingError("Ollama 응답에 embeddings 리스트가 필요합니다.")
    if len(embeddings) != expected_count:
        raise NewsEmbeddingError("입력 기사 수와 반환 벡터 수가 일치하지 않습니다.")

    for index, vector in enumerate(embeddings):
        if not isinstance(vector, list) or len(vector) != EMBEDDING_DIMENSION:
            raise NewsEmbeddingError(
                f"벡터 인덱스 {index}의 차원이 {EMBEDDING_DIMENSION}이 아닙니다."
            )
        try:
            finite = all(
                type(value) in (int, float) and isfinite(value)
                for value in vector
            )
        except OverflowError:
            finite = False
        if not finite:
            raise NewsEmbeddingError(f"벡터 인덱스 {index}에 잘못된 수치가 있습니다.")
        if not any(vector):
            raise NewsEmbeddingError(f"벡터 인덱스 {index}의 모든 원소가 0입니다.")

    # 기사와 벡터의 순서 대응을 유지하기 위해 배치 전체를 검증한 뒤 반환한다.
    return embeddings


def embed_news(articles: list[News]) -> list[list[float]]:
    """제목과 본문을 한 번에 임베딩해 입력 순서대로 반환한다.

    입력 타입 오류는 ValueError, 요청 또는 응답 오류는
    NewsEmbeddingError로 처리한다. 빈 리스트는 HTTP 요청을 보내지 않는다.
    """
    if not isinstance(articles, list) or not all(
        isinstance(news, News) for news in articles
    ):
        raise ValueError("articles는 News 객체의 리스트여야 합니다.")
    if not articles:
        return []

    texts = [f"{news.title}\n\n{news.content}" for news in articles]
    try:
        response = requests.post(
            OLLAMA_EMBED_URL,
            json={
                "model": EMBEDDING_MODEL,
                "input": texts,
                "options": {"num_ctx": EMBEDDING_NUM_CTX},
                "truncate": False,
            },
            timeout=EMBEDDING_TIMEOUT,
            allow_redirects=False,
        )
    except requests.exceptions.Timeout:
        raise NewsEmbeddingError("Ollama 요청 시간이 초과되었습니다.") from None
    except requests.exceptions.ConnectionError:
        raise NewsEmbeddingError("Ollama 서버에 연결할 수 없습니다.") from None
    except requests.exceptions.RequestException:
        raise NewsEmbeddingError("Ollama API 요청에 실패했습니다.") from None

    if response.status_code != 200:
        raise _http_error(response)
    return _read_embeddings(response, len(articles))
