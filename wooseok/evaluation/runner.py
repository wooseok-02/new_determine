"""Measure one claim through the current Claim Graph without changing it."""

from time import perf_counter
from unittest.mock import patch

from langchain_core.callbacks import BaseCallbackHandler

from core.search import get_tavily_client
from evaluation.dataset import EvalCase
from evaluation.metrics import citation_metrics, estimate_cost, _wiki_page, _normalize_page
from schemas.claims import Claim
from services.verification.claim_graph import get_claim_graph


class UsageCollector(BaseCallbackHandler):
    def __init__(self) -> None:
        self.input_tokens = 0
        self.output_tokens = 0
        self.calls_with_usage = 0

    def on_llm_end(self, response, **kwargs) -> None:
        found = False
        for group in response.generations:
            for generation in group:
                usage = getattr(getattr(generation, "message", None), "usage_metadata", None)
                if usage:
                    self.input_tokens += usage.get("input_tokens", 0)
                    self.output_tokens += usage.get("output_tokens", 0)
                    self.calls_with_usage += 1
                    found = True
        if not found:
            usage = (response.llm_output or {}).get("token_usage") or {}
            if usage:
                self.input_tokens += usage.get("prompt_tokens", 0)
                self.output_tokens += usage.get("completion_tokens", 0)
                self.calls_with_usage += 1


def run_case(
    case: EvalCase,
    *,
    graph=None,
    search_client=None,
    model: str,
) -> dict:
    graph = graph if graph is not None else get_claim_graph()
    search_client = search_client if search_client is not None else get_tavily_client()
    usage = UsageCollector()
    prediction = None
    error_type = None
    citations = {"citations": 0, "exact_matches": 0, "gold_page_matches": 0}
    retrieved = False
    started = perf_counter()
    with patch.object(search_client, "search", wraps=search_client.search) as search:
        try:
            state = graph.invoke(
                {"claim": Claim(claim_id=f"FEVER-{case.id}", claim=case.claim, type="fact")},
                config={"callbacks": [usage]},
            )
            result = state["claim_result"]
            prediction = result.status
            citations = citation_metrics(result, state.get("evidences", []), case.gold_pages)
            gold = {_normalize_page(page) for page in case.gold_pages}
            retrieved = any(
                (page := _wiki_page(str(item.url))) is not None and _normalize_page(page) in gold
                for item in state.get("raw_results", [])
            )
        except Exception as error:
            error_type = type(error).__name__
        search_count = search.call_count
    input_tokens = usage.input_tokens if usage.calls_with_usage else None
    output_tokens = usage.output_tokens if usage.calls_with_usage else None
    return {
        "id": case.id,
        "gold": case.label,
        "gold_pages": list(case.gold_pages),
        "predicted": prediction,
        "error_type": error_type,
        "elapsed_seconds": round(perf_counter() - started, 3),
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "tavily_searches": search_count,
        "gold_page_retrieved": retrieved,
        **citations,
        "estimated_cost": estimate_cost(model, input_tokens, output_tokens, search_count),
    }
