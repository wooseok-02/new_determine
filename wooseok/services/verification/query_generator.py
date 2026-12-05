import json
from pathlib import Path

from langchain_core.messages import (
    SystemMessage,
    HumanMessage,
)

from core.llm import get_llm
from schemas.claims import Claim
from schemas.query import (
    SearchQuery,
    QueryGenerationResult,
)


BASE_DIR = Path(__file__).resolve().parents[2]

PROMPT_PATH = BASE_DIR / "prompts" / "query_generation.txt"

REQUIRED_PURPOSES = ("support", "refute")


# 1. 프롬프트 구성
def build_query_prompt(claim: Claim, previous_queries: list[str] | None = None) -> list:

    system_prompt = PROMPT_PATH.read_text(
        encoding="utf-8"
    )

    claim_data = {
        "claim": claim.claim,
        "previous_queries": previous_queries or [],
    }

    return [
        SystemMessage(content=system_prompt),
        HumanMessage(
            content=json.dumps(
                claim_data,
                ensure_ascii=False,
            )
        ),
    ]


# 2. LLM 기반 검색 쿼리 생성
def generate_queries(
    claim: Claim,
    previous_queries: list[str] | None = None,
) -> QueryGenerationResult:

    llm = get_llm()

    structured_llm = llm.with_structured_output(
        QueryGenerationResult,
        method="json_schema",
    )

    messages = build_query_prompt(claim, previous_queries)

    result = structured_llm.invoke(messages)

    if not isinstance(result, QueryGenerationResult):
        raise ValueError(
            "검색 쿼리 생성 응답 형식이 올바르지 않습니다."
        )

    return result


# 3. 검색 쿼리 유효성 검사 및 정제
def validate_queries(
    queries: list[SearchQuery],
) -> list[SearchQuery]:

    selected = {}
    seen = set()

    for query in queries:

        text = " ".join(query.query.split())

        if not text:
            continue

        normalized = text.casefold()

        if normalized in seen:
            continue

        if query.purpose in selected:
            continue

        selected[query.purpose] = SearchQuery(
            query=text,
            purpose=query.purpose,
        )

        seen.add(normalized)

    for purpose in REQUIRED_PURPOSES:

        if purpose not in selected:
            raise ValueError(
                f"필수 검색 목적이 누락되었습니다: {purpose}"
            )

    return [
        selected[purpose]
        for purpose in REQUIRED_PURPOSES
    ]


# 4. 검색 쿼리 생성 전체 실행
def run_query_generation(
    claim: Claim,
    previous_queries: list[str] | None = None,
) -> list[SearchQuery]:

    if previous_queries is None:
        generation_result = generate_queries(claim)
    else:
        generation_result = generate_queries(claim, previous_queries)

    validated_queries = validate_queries(
        generation_result.queries
    )

    return validated_queries
