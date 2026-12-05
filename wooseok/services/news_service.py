"""News verification entry point with cached results by news ID."""

from schemas.verification import NewsVerificationResult
from services.store import MemoryStore, get_store
from services.verification.news_graph import get_news_graph


def get_or_verify_news(news_id: str, store: MemoryStore | None = None) -> NewsVerificationResult:
    store = store if store is not None else get_store()
    news = store.get_news(news_id)
    if news is None:
        raise KeyError(news_id)
    cached = store.get_result(news_id)
    if cached is not None:
        return cached

    state = get_news_graph().invoke({"news": news, "claim_results": []})
    result = state["news_result"]
    if not isinstance(result, NewsVerificationResult):
        result = NewsVerificationResult.model_validate(result)
    store.save_result(news_id, result)
    return result
