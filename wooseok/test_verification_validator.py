from schemas.evidence import Evidence

from schemas.verification import (
    EvidenceCitation,
    LLMVerificationResult,
    ValidationResult,
)

from services.verification.verification_validator import (
    run_verification_validation,
)


# 테스트용 실제 근거
def make_evidence() -> Evidence:

    return Evidence(
        evidence_id="C001-E001",
        claim_id="C001",
        title="Python History",
        content=(
            "Python was first released in 1991. "
            "It was created by Guido van Rossum."
        ),
        url="https://example.com/history",
        source="example.com",
        score=0.95,
    )


# 테스트용 LLM 응답
def make_result(
    status="supported",
    reason="최초 공개 연도가 확인되었습니다.",
    evidence_id="C001-E001",
    quote="Python was first released in 1991.",
) -> LLMVerificationResult:

    return LLMVerificationResult(
        status=status,
        reason=reason,
        evidences=[
            EvidenceCitation(
                evidence_id=evidence_id,
                quote=quote,
            )
        ],
    )


# 1. 정상 검증 결과 테스트
def test_valid_result():

    result = make_result()

    validation = run_verification_validation(
        result,
        [make_evidence()],
    )

    assert isinstance(
        validation,
        ValidationResult,
    )

    assert validation.is_valid is True
    assert validation.errors == []

    print("정상 검증 결과 테스트 통과")


# 2. 존재하지 않는 근거 ID 테스트
def test_invalid_evidence_id():

    result = make_result(
        evidence_id="C001-E999"
    )

    validation = run_verification_validation(
        result,
        [make_evidence()],
    )

    assert validation.is_valid is False

    assert any(
        "존재하지 않는 근거 ID" in error
        for error in validation.errors
    )

    print("잘못된 근거 ID 검사 통과")


# 3. 잘못된 인용문 테스트
def test_invalid_quote():

    result = make_result(
        quote="Python was first released in 2000."
    )

    validation = run_verification_validation(
        result,
        [make_evidence()],
    )

    assert validation.is_valid is False

    assert any(
        "인용문이 실제 근거에 존재하지 않습니다"
        in error
        for error in validation.errors
    )

    print("잘못된 인용문 검사 통과")


# 4. 빈 인용문 테스트
def test_empty_quote():

    result = make_result()

    empty_citation = result.evidences[0].model_copy(
        update={"quote": "   "}
    )

    result = result.model_copy(
        update={"evidences": [empty_citation]}
    )

    validation = run_verification_validation(
        result,
        [make_evidence()],
    )

    assert validation.is_valid is False

    assert any(
        "인용문이 비어 있습니다" in error
        for error in validation.errors
    )

    print("빈 인용문 검사 통과")


# 5. 빈 판단 이유 테스트
def test_empty_reason():

    result = make_result().model_copy(
        update={"reason": "   "}
    )

    validation = run_verification_validation(
        result,
        [make_evidence()],
    )

    assert validation.is_valid is False

    assert any(
        "판단 이유가 비어 있습니다" in error
        for error in validation.errors
    )

    print("빈 판단 이유 검사 통과")


# 6. 필수 근거 누락 테스트
def test_missing_citations():

    for status in (
        "supported",
        "contradicted",
    ):

        result = LLMVerificationResult(
            status=status,
            reason="판단이 완료되었습니다.",
            evidences=[],
        )

        validation = run_verification_validation(
            result,
            [make_evidence()],
        )

        assert validation.is_valid is False

        assert any(
            "최소 하나의 근거가 필요합니다"
            in error
            for error in validation.errors
        )

    print("필수 근거 누락 검사 통과")


# 7. 정상적인 확인 불가 결과 테스트
def test_unverified_without_citations():

    result = LLMVerificationResult(
        status="unverified",
        reason="확인할 수 있는 근거가 부족합니다.",
        evidences=[],
    )

    validation = run_verification_validation(
        result,
        [],
    )

    assert validation.is_valid is True

    assert validation.errors == []

    print("확인 불가 결과 검사 통과")


# 8. 허용되지 않은 판정 테스트
def test_invalid_status():

    result = make_result().model_copy(
        update={"status": "unknown"}
    )

    validation = run_verification_validation(
        result,
        [make_evidence()],
    )

    assert validation.is_valid is False

    assert any(
        "허용되지 않은 판정 유형" in error
        for error in validation.errors
    )

    print("잘못된 판정 유형 검사 통과")


# 9. 복수 오류 수집 테스트
def test_multiple_errors():

    result = make_result(
        evidence_id="C001-E999"
    ).model_copy(
        update={"reason": "   "}
    )

    validation = run_verification_validation(
        result,
        [make_evidence()],
    )

    assert validation.is_valid is False

    assert len(validation.errors) == 2

    print("\n[유효성 검사 실패 결과]")

    print(
        validation.model_dump_json(indent=2)
    )

    print("\n복수 오류 수집 테스트 통과")


if __name__ == "__main__":

    test_valid_result()
    test_invalid_evidence_id()
    test_invalid_quote()
    test_empty_quote()
    test_empty_reason()
    test_missing_citations()
    test_unverified_without_citations()
    test_invalid_status()
    test_multiple_errors()

    print("\n모든 규칙 기반 유효성 검사 테스트 통과")