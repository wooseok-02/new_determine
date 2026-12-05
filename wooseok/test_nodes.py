from unittest.mock import patch

from schemas.news import News, NewsCategory
from schemas.claims import Claim
from schemas.query import SearchQuery
from schemas.evidence import RawSearchResult, Evidence

from schemas.verification import (
    EvidenceCitation,
    LLMVerificationResult,
    ValidationResult,
    VerifiedEvidence,
    ClaimVerificationResult,
)

from services.verification.nodes import (
    claim_extraction_node,
    query_generation_node,
    evidence_search_node,
    evidence_processing_node,
    claim_verification_node,
    validation_node,
    result_building_node,
)


NODE_PATH = "services.verification.nodes"


# ==========================================
# 공통 테스트 데이터
# ==========================================

NEWS = News(
    news_id="N001",
    category=NewsCategory.TECHNOLOGY,
    title="Python 프로그래밍 언어의 역사",
    content="Python은 1991년에 처음 공개되었다.",
    source_id="test_source",
    source="테스트 언론사",
    published_at="2026-12-04T09:00:00+09:00",
    url="https://example.com/news/1",
)

CLAIM = Claim(
    claim_id="C001",
    claim="Python은 1991년에 처음 공개되었다.",
    type="fact",
)

QUERIES = [
    SearchQuery(
        query="Python official history",
        purpose="support",
    ),
    SearchQuery(
        query="Python earliest release records",
        purpose="refute",
    ),
]

RAW_RESULTS = [
    RawSearchResult(
        title="Python History",
        content="Python was first released in 1991.",
        url="https://example.com/history",
        score=0.95,
    )
]

EVIDENCES = [
    Evidence(
        evidence_id="C001-E001",
        claim_id="C001",
        title="Python History",
        content="Python was first released in 1991.",
        url="https://example.com/history",
        source="example.com",
        score=0.95,
    )
]

VERIFICATION = LLMVerificationResult(
    status="supported",
    reason="최초 공개 연도가 확인됩니다.",
    evidences=[
        EvidenceCitation(
            evidence_id="C001-E001",
            quote="Python was first released in 1991.",
        )
    ],
)

VALIDATION = ValidationResult(
    is_valid=True,
    errors=[],
)

CLAIM_RESULT = ClaimVerificationResult(
    claim_id="C001",
    claim=CLAIM.claim,
    status="supported",
    reason=VERIFICATION.reason,
    evidences=[
        VerifiedEvidence(
            evidence_id="C001-E001",
            title="Python History",
            url="https://example.com/history",
            source="example.com",
            quote="Python was first released in 1991.",
        )
    ],
)


# ==========================================
# Node 단위 테스트
# ==========================================

# 1. 주장 추출 Node
def test_claim_extraction_node():

    state = {
        "news": NEWS,
    }

    with patch(
        f"{NODE_PATH}.run_claim_extraction",
        return_value=[CLAIM],
    ) as mock_service:

        result = claim_extraction_node(state)

        mock_service.assert_called_once_with(
            news=NEWS,
        )

    assert result == {
        "claims": [CLAIM],
    }

    print("주장 추출 Node 테스트 통과")


# 2. 검색 쿼리 생성 Node
def test_query_generation_node():

    state = {
        "claim": CLAIM,
    }

    with patch(
        f"{NODE_PATH}.run_query_generation",
        return_value=QUERIES,
    ) as mock_service:

        result = query_generation_node(state)

        mock_service.assert_called_once_with(
            claim=CLAIM,
        )

    assert result == {
        "queries": QUERIES,
    }

    print("검색 쿼리 생성 Node 테스트 통과")


# 3. 외부 근거 검색 Node
def test_evidence_search_node():

    state = {
        "claim": CLAIM,
        "queries": QUERIES,
    }

    with patch(
        f"{NODE_PATH}.run_evidence_search",
        return_value=RAW_RESULTS,
    ) as mock_service:

        result = evidence_search_node(state)

        mock_service.assert_called_once_with(
            queries=QUERIES,
        )

    assert result == {
        "raw_results": RAW_RESULTS,
    }

    print("외부 근거 검색 Node 테스트 통과")


# 4. 근거 정제 Node
def test_evidence_processing_node():

    state = {
        "claim": CLAIM,
        "raw_results": RAW_RESULTS,
    }

    with patch(
        f"{NODE_PATH}.run_evidence_processing",
        return_value=EVIDENCES,
    ) as mock_service:

        result = evidence_processing_node(state)

        mock_service.assert_called_once_with(
            claim_id=CLAIM.claim_id,
            raw_results=RAW_RESULTS,
        )

    assert result == {
        "evidences": EVIDENCES,
    }

    print("근거 정제 Node 테스트 통과")


# 5. LLM 검증 Node
def test_claim_verification_node():

    state = {
        "claim": CLAIM,
        "evidences": EVIDENCES,
    }

    with patch(
        f"{NODE_PATH}.run_claim_verification",
        return_value=VERIFICATION,
    ) as mock_service:

        result = claim_verification_node(state)

        mock_service.assert_called_once_with(
            claim=CLAIM,
            evidences=EVIDENCES,
        )

    assert result == {
        "verification": VERIFICATION,
    }

    print("LLM 검증 Node 테스트 통과")


# 6. 유효성 검사 Node
def test_validation_node():

    state = {
        "claim": CLAIM,
        "verification": VERIFICATION,
        "evidences": EVIDENCES,
    }

    with patch(
        f"{NODE_PATH}.run_verification_validation",
        return_value=VALIDATION,
    ) as mock_service:

        result = validation_node(state)

        mock_service.assert_called_once_with(
            result=VERIFICATION,
            evidences=EVIDENCES,
        )

    assert result == {
        "validation_result": VALIDATION,
    }

    print("유효성 검사 Node 테스트 통과")


# 7. 결과 구성 Node
def test_result_building_node():

    state = {
        "claim": CLAIM,
        "verification": VERIFICATION,
        "evidences": EVIDENCES,
        "validation_result": VALIDATION,
    }

    with patch(
        f"{NODE_PATH}.run_result_building",
        return_value=CLAIM_RESULT,
    ) as mock_service:

        result = result_building_node(state)

        mock_service.assert_called_once_with(
            claim=CLAIM,
            verification=VERIFICATION,
            evidences=EVIDENCES,
            validation=VALIDATION,
        )

    assert result == {
        "claim_result": CLAIM_RESULT,
    }

    print("결과 구성 Node 테스트 통과")


if __name__ == "__main__":

    test_claim_extraction_node()
    test_query_generation_node()
    test_evidence_search_node()
    test_evidence_processing_node()
    test_claim_verification_node()
    test_validation_node()
    test_result_building_node()

    print("\n모든 LangGraph Node 테스트 통과")