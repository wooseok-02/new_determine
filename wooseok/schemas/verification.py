from typing import Literal

from pydantic import BaseModel, Field, HttpUrl

# 검증 판정값을 세 가지로 제한하는 타입
VerificationStatus = Literal[
    "supported",
    "contradicted",
    "unverified"
]

# LLM이 참조한 근거 ID와 인용문
class EvidenceCitation(BaseModel):
    evidence_id: str
    quote: str = Field(min_length=1)

# LLM이 직접 반환하는 검증 결과
class LLMVerificationResult(BaseModel):
    status: VerificationStatus
    reason: str = Field(min_length=1)
    evidences: list[EvidenceCitation]

# 실제 출처 URL이 연결된 근거 인용 데이터
class ResolvedEvidenceCitation(EvidenceCitation):
    url: HttpUrl

# 유효성 검사 및 출처 연결이 완료된 주장별 검증 결과
class ClaimVerification(BaseModel):
    claim_id: str
    claim: str
    status: VerificationStatus
    reason: str
    evidences: list[ResolvedEvidenceCitation]

# 규칙 기반 유효성 검사 결과
class ValidationResult(BaseModel):
    is_valid: bool
    errors: list[str] = Field(default_factory=list)

# 뉴스 단위의 최종 검증 결과
class VerificationResult(BaseModel):
    news_id: str
    claims: list[ClaimVerification]

class VerifiedEvidence(BaseModel):
    evidence_id: str
    title: str
    url: str
    source: str
    quote: str

class ClaimVerificationResult(BaseModel):
    claim_id: str
    claim: str
    status: VerificationStatus
    reason: str
    evidences: list[VerifiedEvidence]

class NewsVerificationResult(BaseModel):
    news_id: str
    title: str
    claim_results: list[ClaimVerificationResult]