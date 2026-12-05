"""Run a labeled claim benchmark against the existing Claim Graph."""

import argparse
import json
from contextlib import ExitStack
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from core.config import get_required_env
from evaluation.dataset import DEFAULT_DATASET, load_cases
from evaluation.metrics import aggregate_metrics
from evaluation.runner import run_case
from services.verification import claim_verifier, evidence_search, query_generator


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--limit", type=int, default=30)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--prompt-dir", type=Path)
    parser.add_argument("--max-search-results", type=int)
    args = parser.parse_args()
    cases = load_cases(args.dataset)
    if not 1 <= args.limit <= len(cases):
        parser.error("--limit은 1 이상 평가 데이터 건수 이하여야 합니다.")
    cases = cases[:args.limit]
    model = get_required_env("OPENAI_MODEL")
    args.output.parent.mkdir(parents=True, exist_ok=True)

    with ExitStack() as stack:
        if args.max_search_results is not None:
            if not 1 <= args.max_search_results <= 20:
                parser.error("--max-search-results는 1~20이어야 합니다.")
            stack.enter_context(patch.object(evidence_search, "MAX_SEARCH_RESULTS", args.max_search_results))
        if args.prompt_dir:
            for module, filename in (
                (query_generator, "query_generation.txt"),
                (claim_verifier, "claim_verification.txt"),
            ):
                path = args.prompt_dir / filename
                if not path.is_file():
                    parser.error(f"프롬프트 파일이 없습니다: {filename}")
                stack.enter_context(patch.object(module, "PROMPT_PATH", path))
        rows = []
        for index, case in enumerate(cases, start=1):
            row = run_case(case, model=model)
            rows.append(row)
            report = {
                "dataset": args.dataset.name,
                "prompt_variant": str(args.prompt_dir) if args.prompt_dir else "production",
                "max_search_results": args.max_search_results or evidence_search.MAX_SEARCH_RESULTS,
                "model": model,
                "measured_at_utc": datetime.now(timezone.utc).isoformat(),
                "summary": aggregate_metrics(rows),
                "rows": rows,
                "notes": [
                    "FEVER 2018 labels refer to a fixed Wikipedia corpus; current web search can differ.",
                    "Quote exactness is mechanical and does not establish semantic support.",
                    "Cost is a standard-rate pay-as-you-go equivalent, not an invoice.",
                ],
            }
            temporary = args.output.with_suffix(args.output.suffix + ".tmp")
            temporary.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
            temporary.replace(args.output)
            print(f"{index}/{len(cases)} {case.id}: {row['predicted'] or row['error_type']} ({row['elapsed_seconds']}s)", flush=True)
    print(f"report: {args.output}", flush=True)


if __name__ == "__main__":
    main()
