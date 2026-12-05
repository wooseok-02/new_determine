"""Compare the same evaluation claims before and after a prompt change."""

import argparse
import json
from pathlib import Path

from evaluation.metrics import aggregate_metrics


def compare_reports(baseline: dict, candidate: dict) -> dict:
    before = {row["id"]: row for row in baseline["rows"]}
    after = {row["id"]: row for row in candidate["rows"]}
    if not before or before.keys() != after.keys():
        raise ValueError("동일한 평가 ID의 결과가 필요합니다.")
    if any(before[id]["gold"] != after[id]["gold"] for id in before):
        raise ValueError("정답 라벨이 서로 다릅니다.")
    before_summary = aggregate_metrics(list(before.values()))
    after_summary = aggregate_metrics(list(after.values()))
    gains, regressions = [], []
    for id in before:
        was_correct = before[id]["predicted"] == before[id]["gold"]
        now_correct = after[id]["predicted"] == after[id]["gold"]
        if now_correct and not was_correct:
            gains.append(id)
        elif was_correct and not now_correct:
            regressions.append(id)
    return {
        "n": len(before),
        "accuracy_delta": after_summary["classification"]["accuracy"] - before_summary["classification"]["accuracy"],
        "macro_f1_delta": after_summary["classification"]["macro_f1"] - before_summary["classification"]["macro_f1"],
        "citation_exact_rate_before": before_summary["citation_exact_rate"],
        "citation_exact_rate_after": after_summary["citation_exact_rate"],
        "elapsed_seconds_delta": after_summary["elapsed_seconds_total"] - before_summary["elapsed_seconds_total"],
        "paygo_usd_delta_for_priced_cases": (
            after_summary["total_paygo_usd_for_priced_cases"]
            - before_summary["total_paygo_usd_for_priced_cases"]
        ),
        "gains": gains,
        "regressions": regressions,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path)
    args = parser.parse_args()
    comparison = compare_reports(
        json.loads(args.baseline.read_text(encoding="utf-8")),
        json.loads(args.candidate.read_text(encoding="utf-8")),
    )
    print(json.dumps(comparison, ensure_ascii=False, indent=2))
