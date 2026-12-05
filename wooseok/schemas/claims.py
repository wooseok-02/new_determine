# 뉴스에서 LLM이 추출한 검증 대상 주장을 관리하기 위한 데이터 구조

from typing import Literal

from pydantic import BaseModel, Field


# LLM이 추출한 개별 주장
class ExtractedClaims(BaseModel):
    claim: str = Field(min_length=1)
    type: Literal["fact"] = "fact"

# LLM의 전체 주장 추출 결과
class ClaimExtractionResult(BaseModel):
    claims : list[ExtractedClaims]

# 최종 주장 ID 발급
class Claim(ExtractedClaims):
    claim_id : str

