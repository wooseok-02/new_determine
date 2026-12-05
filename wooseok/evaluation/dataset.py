"""Load a fixed, labeled FEVER development subset."""

import json
from dataclasses import dataclass
from pathlib import Path


LABELS = ("supported", "contradicted", "unverified")
DEFAULT_DATASET = Path(__file__).parent / "data" / "fever_dev_30.jsonl"


@dataclass(frozen=True)
class EvalCase:
    id: str
    claim: str
    label: str
    gold_pages: tuple[str, ...]


def load_cases(path: Path = DEFAULT_DATASET) -> list[EvalCase]:
    cases = []
    seen = set()
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        row = json.loads(line)
        case = EvalCase(
            id=str(row["id"]),
            claim=row["claim"],
            label=row["label"],
            gold_pages=tuple(row["gold_pages"]),
        )
        if (not case.id or not case.claim.strip() or case.label not in LABELS
                or case.id in seen or not all(case.gold_pages)):
            raise ValueError(f"평가 데이터 {number}행이 올바르지 않습니다.")
        seen.add(case.id)
        cases.append(case)
    if not cases:
        raise ValueError("평가 데이터가 비어 있습니다.")
    return cases
