import json
from pathlib import Path

from langchain_core.messages import (
    SystemMessage,
    HumanMessage,
)

from core.llm import get_llm

from schemas.claims import Claim
from schemas.evidence import Evidence
from schemas.verification import LLMVerificationResult


BASE_DIR = Path(__file__).resolve().parents[2]

PROMPT_PATH = BASE_DIR / "prompts" / "claim_verification.txt"


# 1. 주장 검증 프롬프트 구성
def build_verification_prompt(
    claim: Claim,
    evidences: list[Evidence],
    validation_errors: list[str] | None = None,
) -> list:

    system_prompt = PROMPT_PATH.read_text(
        encoding="utf-8"
    )

    verification_data = {
        "claim": claim.model_dump(mode="json"),
        "evidences": [
            evidence.model_dump(mode="json")
            for evidence in evidences
        ],
        "previous_validation_errors": validation_errors or [],
    }

    return [
        SystemMessage(content=system_prompt),
        HumanMessage(
            content=json.dumps(
                verification_data,
                ensure_ascii=False,
            )
        ),
    ]


# 2. LLM 기반 주장 검증
def verify_claim(
    claim: Claim,
    evidences: list[Evidence],
    validation_errors: list[str] | None = None,
) -> LLMVerificationResult:

    llm = get_llm()

    structured_llm = llm.with_structured_output(
        LLMVerificationResult,
        method="json_schema",
    )

    messages = build_verification_prompt(
        claim,
        evidences,
        validation_errors,
    )

    result = structured_llm.invoke(messages)

    if not isinstance(result, LLMVerificationResult):
        raise ValueError(
            "주장 검증 응답 형식이 올바르지 않습니다."
        )

    return result


# 3. 근거가 없는 경우 확인 불가 결과 생성
def create_unverifiable_result() -> LLMVerificationResult:

    return LLMVerificationResult(
        status="unverified",
        reason="주장을 검증할 수 있는 외부 근거가 수집되지 않았습니다.",
        evidences=[],
    )


# 4. 주장 검증 전체 실행
def run_claim_verification(
    claim: Claim,
    evidences: list[Evidence],
    validation_errors: list[str] | None = None,
) -> LLMVerificationResult:

    if not evidences:
        return create_unverifiable_result()

    if validation_errors is None:
        return verify_claim(claim, evidences)
    return verify_claim(claim, evidences, validation_errors)
