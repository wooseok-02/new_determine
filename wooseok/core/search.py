from functools import lru_cache

from tavily import TavilyClient

from core.config import get_required_env

# API Key를 기반으로 Tavily 클라이언트를 생성하고 반환한다.
@lru_cache(maxsize=1)
def get_tavily_client() -> TavilyClient:
    return TavilyClient(
        api_key=get_required_env("TAVILY_API_KEY")
    )