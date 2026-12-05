import json
from pathlib import Path

# 랭체인이 llm한테 넘기는 프롬프트를 system과 실제 요청내용(human)으로 구조화해서 넘겨준다.
from langchain_core.messages import SystemMessage, HumanMessage

from core.llm import get_llm
from schemas.news import News
from schemas.claims import (
    ExtractedClaims,
    ClaimExtractionResult,
    Claim,
)


BASE_DIR = Path(__file__).resolve().parents[2]

PROMPT_PATH = BASE_DIR / "prompts" / "claim_extraction.txt"

MAX_CLAIMS = 5


# 1. 프롬프트 구성
def build_claim_prompt(news: News) -> list:
    system_prompt = PROMPT_PATH.read_text(encoding="utf-8")

    news_data = {
        "title": news.title,
        "content": news.content,
        "source": news.source,
        "published_at": news.published_at.isoformat(),
    }

    return [
        SystemMessage(content=system_prompt),
        HumanMessage(
            content=json.dumps(
                news_data,
                ensure_ascii=False,
            )
        ),
    ]


# 2. LLM 기반 주장 추출
def extract_claims(news: News) -> ClaimExtractionResult:
    llm = get_llm()

    structured_llm = llm.with_structured_output(
        ClaimExtractionResult,
        method="json_schema",
    )

    messages = build_claim_prompt(news)

    result = structured_llm.invoke(messages)

    if not isinstance(result, ClaimExtractionResult):
        raise ValueError("주장 추출 응답 형식이 올바르지 않습니다.")

    return result


# 3. 주장 필터링
def filter_claims(
    claims: list[ExtractedClaims],
) -> list[ExtractedClaims]:

    filtered = []
    seen = set()

    for claim in claims:
        text = " ".join(claim.claim.split())

        if not text:
            continue

        if text in seen:
            continue

        seen.add(text)

        filtered.append(
            ExtractedClaims(
                claim=text,
                type=claim.type,
            )
        )

    return filtered[:MAX_CLAIMS]


# 4. 주장 ID 부여
def assign_claim_ids(
    claims: list[ExtractedClaims],
) -> list[Claim]:

    return [
        Claim(
            claim_id=f"C{index:03d}",
            claim=claim.claim,
            type=claim.type,
        )
        for index, claim in enumerate(claims, start=1)
    ]


# 5. 주장 추출 전체 실행
def run_claim_extraction(news: News) -> list[Claim]:

    extraction_result = extract_claims(news)

    filtered_claims = filter_claims(
        extraction_result.claims
    )

    claims = assign_claim_ids(filtered_claims)

    return claims