"""Recreate the balanced 30-claim subset from official FEVER dev JSONL."""

import argparse
import json
import random
from pathlib import Path


LABELS = {"SUPPORTS": "supported", "REFUTES": "contradicted", "NOT ENOUGH INFO": "unverified"}
SEED = 20261205


def build_sample(source: Path, output: Path) -> None:
    rows = [json.loads(line) for line in source.read_text(encoding="utf-8").splitlines()]
    rng = random.Random(SEED)
    groups = {}
    for label, status in LABELS.items():
        eligible = []
        for row in rows:
            if row["label"] != label or not 25 <= len(row["claim"]) <= 120:
                continue
            pages = sorted({item[2] for group in row["evidence"] for item in group if item[2]})
            if status != "unverified" and not pages:
                continue
            eligible.append({"id": str(row["id"]), "claim": row["claim"],
                             "label": status, "gold_pages": pages})
        groups[label] = rng.sample(eligible, 10)
    sample = [groups[label][index] for index in range(10) for label in LABELS]
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in sample), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    build_sample(args.source, args.output)
