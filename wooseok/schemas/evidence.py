from pydantic import BaseModel, HttpUrl

# 왜 외부근거 데이터 스키마에는 외부 api한테 주는 입력 스키마가 없지? -> 그건 그 api에 따라 스키마가 다르기 때문에.

# 외부 검색에서 반환된 개별 검색 결과
class RawSearchResult(BaseModel):
    title : str
    content: str
    url : HttpUrl
    score: float | None = None

# 전처리 및 선정[중복 제거 · 필터링 · 근거 선정 · ID 부여]이 완료된 검증용 근거
class Evidence(RawSearchResult):
    evidence_id : str
    claim_id : str
    source : str