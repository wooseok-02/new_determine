"""가상 기사 데이터셋으로 군집화와 Top-K 추천의 성능을 평가한다."""

import json
from datetime import datetime
from itertools import combinations
from pathlib import Path
from unittest.mock import patch

from taegu.recommendation import pipeline
from taegu.schemas.news import News


def _pairwise_counts(
    event_labels: dict[str, str], clusters: list[list[News]]
) -> tuple[int, int, int]:
    cluster_ids = {
        news.news_id: cluster_id
        for cluster_id, cluster in enumerate(clusters)
        for news in cluster
    }
    if (
        cluster_ids.keys() != event_labels.keys()
        or len(cluster_ids) != sum(map(len, clusters))
    ):
        raise ValueError("예측 군집은 정답의 각 기사를 한 번씩 포함해야 합니다.")

    tp = fp = fn = 0
    for left, right in combinations(event_labels, 2):
        same_event = event_labels[left] == event_labels[right]
        same_cluster = cluster_ids[left] == cluster_ids[right]
        if same_event and same_cluster:
            tp += 1
        elif same_cluster:
            fp += 1
        elif same_event:
            fn += 1
    return tp, fp, fn


def _evaluate_group(group: dict) -> None:
    raw_articles = group["articles"]
    articles = [News.model_validate(data) for data in raw_articles]
    start_at = datetime.fromisoformat(group["start_at"])
    end_at = datetime.fromisoformat(group["end_at"])
    event_labels = group["event_labels"]
    expected = group["recommended_event_ids"]
    clusters: list[list[News]] = []
    cluster_news = pipeline.cluster_news

    def capture_clusters(
        batch: list[News], embeddings: list[list[float]]
    ) -> list[list[News]]:
        result = cluster_news(batch, embeddings)
        clusters.extend(result)
        return result

    # 데이터셋을 수집·정규화 결과로 공급하고 실제 군집 결과를 관찰한다.
    # 임베딩, 점수 계산, 정렬과 대표 기사 선정은 기존 경로로 실행한다.
    with (
        patch.object(pipeline, "collect_news", return_value=raw_articles),
        patch.object(pipeline, "normalize_articles", return_value=articles),
        patch.object(pipeline, "cluster_news", side_effect=capture_clusters),
    ):
        recommended = pipeline.recommend_news(
            group["category"], start_at, end_at
        )

    tp, fp, fn = _pairwise_counts(event_labels, clusters)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    score_sum = precision + recall
    f1 = 2 * precision * recall / score_sum if score_sum else 0.0
    predicted = [event_labels[news.news_id] for news in recommended]
    precision_at_3 = len(set(predicted) & set(expected)) / 3

    print(f"[{group['split']}]")
    print(f"전체 기사 수 {len(articles)}")
    print(f"정답 사건 수 {len(set(event_labels.values()))}")
    print(f"예측 군집 수 {len(clusters)}")
    print(f"TP {tp}, FP {fp}, FN {fn}")
    print(f"Pairwise Precision {precision:.4f}")
    print(f"Pairwise Recall {recall:.4f}")
    print(f"Pairwise F1-score {f1:.4f}")
    print(f"추천 정답 사건 ID {', '.join(expected)}")
    print(f"실제 추천 사건 ID {', '.join(predicted)}")
    print(f"Precision@3 {precision_at_3:.4f}")


def main() -> None:
    dataset = Path(__file__).with_name("dataset.json")
    for group in json.loads(dataset.read_text(encoding="utf-8")):
        _evaluate_group(group)


if __name__ == "__main__":
    main()
