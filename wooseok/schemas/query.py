from typing import Literal

from pydantic import BaseModel, Field


# 하나의 쿼리에 대한 요청 스키마
class SearchQuery(BaseModel):
    query: str = Field(min_length=1)
    purpose: Literal["support","refute"] # 뒷받침 또는 반박

# 모든 쿼리를 묶는 요청 스키마
class QueryGenerationResult(BaseModel):
    queries: list[SearchQuery]
