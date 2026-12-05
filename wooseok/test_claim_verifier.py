import json
from unittest.mock import patch

from schemas.claims import Claim
from schemas.evidence import Evidence
from schemas.verification import LLMVerificationResult

from services.verification.claim_verifier import (
    build_verification_prompt,
    run_claim_verification,
)


# 테스트 데이터 생성
def make_claim(text: str) -> Claim:

    return Claim(
        claim_id="C001",
        claim=text,
        type="fact",
    )


def make_evidence(content: str) -> Evidence:

    return Evidence(
        evidence_id="C001-E001",
        claim_id="C001",
        title="테스트용 자료",
        content=content,
        url="https://example.com/reference",
        source="example.com",
        score=0.95,
    )


# 결과 출력
def print_result(result: LLMVerificationResult):

    print(result.model_dump_json(indent=2))


# 1. 프롬프트 구성 테스트
def test_build_verification_prompt():

    claim = make_claim(
        "Python은 1991년에 처음 공개되었다."
    )

    evidences = [
        make_evidence(
            "Python was first released in 1991."
        )
    ]

    messages = build_verification_prompt(
        claim,
        evidences,
    )

    assert len(messages) == 2

    data = json.loads(messages[1].content)

    assert data["claim"]["claim_id"] == "C001"

    assert len(data["evidences"]) == 1

    assert (
        data["evidences"][0]["evidence_id"]
        == "C001-E001"
    )

    print("프롬프트 구성 테스트 통과")


# 2. 빈 근거 처리 테스트
def test_empty_evidences():

    claim = make_claim(
        "Python은 1991년에 처음 공개되었다."
    )

    with patch(
        "services.verification.claim_verifier.get_llm"
    ) as mock_llm:

        result = run_claim_verification(
            claim,
            [],
        )

        mock_llm.assert_not_called()

    assert result.status == "unverified"

    assert result.evidences == []

    print("빈 근거 처리 테스트 통과")


# 테스트 결과의 인용 근거 확인
def assert_valid_citations(
    result: LLMVerificationResult,
    evidences: list[Evidence],
):

    evidence_map = {
        evidence.evidence_id: evidence.content
        for evidence in evidences
    }

    for citation in result.evidences:

        assert citation.evidence_id in evidence_map

        assert citation.quote.strip()

        assert (
            citation.quote
            in evidence_map[citation.evidence_id]
        )


# 3. 근거로 확인 테스트
def test_supported():

    claim = make_claim(
        "Python은 1991년에 처음 공개되었다."
    )

    evidences = [
        make_evidence(
            "Python was first released in 1991."
        )
    ]

    result = run_claim_verification(
        claim,
        evidences,
    )

    print("\n[근거로 확인 테스트]")
    print_result(result)

    assert result.status == "supported"

    assert len(result.evidences) >= 1

    assert_valid_citations(result, evidences)

    print("근거로 확인 테스트 통과")


# 4. 허위·왜곡 테스트
def test_contradicted():

    claim = make_claim(
        "Python은 2010년에 처음 공개되었다."
    )

    evidences = [
        make_evidence(
            "Python was first released in 1991."
        )
    ]

    result = run_claim_verification(
        claim,
        evidences,
    )

    print("\n[허위·왜곡 테스트]")
    print_result(result)

    assert result.status == "contradicted"

    assert len(result.evidences) >= 1

    assert_valid_citations(result, evidences)

    print("허위·왜곡 테스트 통과")


# 5. 근거 부족 테스트
def test_unverified():

    claim = make_claim(
        "Python은 1991년에 처음 공개되었다."
    )

    evidences = [
        make_evidence(
            "Java is a programming language."
        )
    ]

    result = run_claim_verification(
        claim,
        evidences,
    )

    print("\n[확인 불가 테스트]")
    print_result(result)

    assert result.status == "unverified"

    assert_valid_citations(result, evidences)

    print("확인 불가 테스트 통과")


if __name__ == "__main__":

    test_build_verification_prompt()
    test_empty_evidences()

    test_supported()
    test_contradicted()
    test_unverified()

    print("\n모든 주장 검증 테스트 통과")