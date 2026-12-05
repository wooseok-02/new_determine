from functools import lru_cache

from langchain_openai import ChatOpenAI

from core.config import get_required_env

# 환경 변수에 설정된 모델을 기반으로 LLM 클라이언트를 생성하고 반환한다.
@lru_cache(maxsize=1) # 생성한 클라이언트 객체를 재사용
def get_llm() -> ChatOpenAI:
    return ChatOpenAI(
        model=get_required_env("OPENAI_MODEL"),
        api_key=get_required_env("OPENAI_API_KEY"),
        timeout=60,

        # SDK의 자동 재시도를 비활성화 -> LLM 클라이언트 내부에서도 자동으로 재시도하게 되면 실제 API 호출 횟수를 파악하기 어려워질 수 있기 때문에 초기에는 비활성화
        max_retries=0,
    )