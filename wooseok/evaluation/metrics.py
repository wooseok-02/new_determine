"""Transparent class, citation, and indicative cost metrics."""

from urllib.parse import unquote, urlsplit
from math import ceil
from statistics import median

from schemas.evidence import Evidence
from schemas.verification import ClaimVerificationResult
from evaluation.dataset import LABELS


def classification_metrics(rows: list[dict]) -> dict:
    if not rows:
        raise ValueError("평가 결과가 비어 있습니다.")
    if any(row["gold"] not in LABELS or row.get("predicted") not in (*LABELS, None)
           for row in rows):
        raise ValueError("허용되지 않은 판정값입니다.")
    correct = sum(row["gold"] == row.get("predicted") for row in rows)
    per_class = {}
    for label in LABELS:
        tp = sum(row["gold"] == label and row.get("predicted") == label for row in rows)
        fp = sum(row["gold"] != label and row.get("predicted") == label for row in rows)
        fn = sum(row["gold"] == label and row.get("predicted") != label for row in rows)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per_class[label] = {"precision": precision, "recall": recall, "f1": f1, "support": tp + fn}
    return {
        "n": len(rows),
        "accuracy": correct / len(rows),
        "macro_f1": sum(item["f1"] for item in per_class.values()) / len(LABELS),
        "errors": sum(row.get("predicted") is None for row in rows),
        "per_class": per_class,
    }


def _wiki_page(url: str) -> str | None:
    parsed = urlsplit(url)
    if parsed.hostname not in {"en.wikipedia.org", "www.wikipedia.org", "wikipedia.org"}:
        return None
    if not parsed.path.startswith("/wiki/"):
        return None
    return unquote(parsed.path.removeprefix("/wiki/"))


def _normalize_page(page: str) -> str:
    return (page.replace("-LRB-", "(").replace("-RRB-", ")")
            .replace("-LSB-", "[").replace("-RSB-", "]").casefold())


def citation_metrics(
    result: ClaimVerificationResult,
    evidences: list[Evidence],
    gold_pages: list[str] | tuple[str, ...],
) -> dict:
    evidence_map = {evidence.evidence_id: evidence for evidence in evidences}
    gold = {_normalize_page(page) for page in gold_pages}
    exact = 0
    gold_matches = 0
    for citation in result.evidences:
        evidence = evidence_map.get(citation.evidence_id)
        if (evidence is not None and citation.quote.strip()
                and citation.quote.strip() in evidence.content
                and citation.title == evidence.title
                and citation.source == evidence.source
                and citation.url == str(evidence.url)):
            exact += 1
        page = _wiki_page(citation.url)
        if page is not None and _normalize_page(page) in gold:
            gold_matches += 1
    return {
        "citations": len(result.evidences),
        "exact_matches": exact,
        "gold_page_matches": gold_matches,
    }


def estimate_cost(
    model: str,
    input_tokens: int | None,
    output_tokens: int | None,
    tavily_searches: int,
) -> dict:
    # 2026-12-05 public standard rates; no cache discount or plan allowance applied.
    tavily = tavily_searches * 0.008
    openai = None
    if model in {"gpt-5-mini", "gpt-5-mini-2025-08-07"} and input_tokens is not None and output_tokens is not None:
        openai = (input_tokens * 0.25 + output_tokens * 2.0) / 1_000_000
    return {
        "openai_usd": openai,
        "tavily_paygo_usd": tavily,
        "total_paygo_usd": openai + tavily if openai is not None else None,
    }


def aggregate_metrics(rows: list[dict]) -> dict:
    classification = classification_metrics(rows)
    citations = sum(row["citations"] for row in rows)
    exact = sum(row["exact_matches"] for row in rows)
    reference_citations = sum(row["citations"] for row in rows if row.get("gold_pages"))
    reference_matches = sum(row["gold_page_matches"] for row in rows if row.get("gold_pages"))
    priced = [row["estimated_cost"]["total_paygo_usd"] for row in rows
              if row["estimated_cost"]["total_paygo_usd"] is not None]
    latencies = sorted(row["elapsed_seconds"] for row in rows)
    return {
        "classification": classification,
        "citations": citations,
        "citation_exact_rate": exact / citations if citations else None,
        "gold_page_citation_rate": reference_matches / reference_citations if reference_citations else None,
        "gold_page_retrieval_rate": (
            sum(row.get("gold_page_retrieved", False) for row in rows if row.get("gold_pages"))
            / sum(bool(row.get("gold_pages")) for row in rows)
            if any(row.get("gold_pages") for row in rows) else None
        ),
        "elapsed_seconds_total": sum(row["elapsed_seconds"] for row in rows),
        "elapsed_seconds_mean": sum(row["elapsed_seconds"] for row in rows) / len(rows),
        "elapsed_seconds_p50": median(latencies),
        "elapsed_seconds_p95": latencies[ceil(0.95 * len(latencies)) - 1],
        "tavily_searches_total": sum(row["tavily_searches"] for row in rows),
        "input_tokens_total": sum(row["input_tokens"] or 0 for row in rows),
        "output_tokens_total": sum(row["output_tokens"] or 0 for row in rows),
        "priced_cases": len(priced),
        "total_paygo_usd_for_priced_cases": sum(priced),
    }
