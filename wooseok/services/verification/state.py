from typing import TypedDict, NotRequired

from schemas.news import News
from schemas.claims import  Claim
from schemas.query import SearchQuery
from schemas.evidence import Evidence, RawSearchResult
from schemas.verification import (
    LLMVerificationResult,
    ClaimVerification,
    ValidationResult,
    VerificationResult,
)


class NewsState(TypedDict):
    # 담당자 A에게 전달받은 원본 뉴스
    news: News

    # 뉴스에서 추출한 검증 대상 주장 목록
    claims: NotRequired[list[Claim]]
    # 개별 주장의 최종 검증 결과 목록
    claim_results: NotRequired[list[ClaimVerification]]
    # 뉴스 단위의 최종 검증 결과
    final_result: NotRequired[VerificationResult]

class ClaimState(TypedDict):
    claim: Claim

    queries: NotRequired[list[SearchQuery]]
    raw_results: NotRequired[list[RawSearchResult]]
    evidences: NotRequired[list[Evidence]]

    verification: NotRequired[LLMVerificationResult]
    validation: NotRequired[ValidationResult]
    final_result: NotRequired[ClaimVerification]

    search_retry_count: int
    verify_retry_count: int
    errors: list[str]