from pydantic import ValidationError

import os
import sys

sys.path.append(os.path.dirname(os.path.abspath(os.path.dirname(__file__))))

from taegu.schemas.news import News
from schemas.verification import LLMVerificationResult


# 정상 데이터 테스트
news = News(
    news_id="N001",
    category="nation",
    title="A 기업 신규 AI 모델 출시",
    content="A 기업은 신규 AI 모델을 출시했다.",
    source_id="N002",
    source="언론사 A",
    published_at="2026-12-04T09:00:00+09:00",
    url="https://example.com/news/1",
)

print(news.model_dump_json(indent=2))



# 잘못된 판정값 테스트
try:
    LLMVerificationResult(
        status="unknown",
        reason="테스트",
        evidences=[]
    )

    raise AssertionError("유효성 검사 실패")

except ValidationError as e:
    print("검증 상태값 검사 정상 작동")
    print(e)