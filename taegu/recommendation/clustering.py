"""뉴스 임베딩의 코사인 유사도로 동일 사건 기사를 묶는다."""

from itertools import combinations
from math import fsum, isfinite, sqrt

from taegu.core.config import SIMILARITY_THRESHOLD
from taegu.schemas.news import News


def _scaled_vector(vector: list[float]) -> list[float]:
    if not isinstance(vector, list) or not vector:
        raise ValueError("벡터는 비어 있지 않은 리스트여야 합니다.")

    try:
        finite = all(
            type(value) in (int, float) and isfinite(value) for value in vector
        )
    except OverflowError:
        finite = False
    if not finite:
        raise ValueError("벡터에는 유한한 수치만 사용할 수 있습니다.")

    # 최대 절댓값으로 나누면 제곱합의 오버플로와 언더플로를 막을 수 있다.
    scale = max(map(abs, vector))
    if scale == 0:
        raise ValueError("영벡터의 코사인 유사도는 정의되지 않습니다.")
    return [value / scale for value in vector]


def cosine_similarity(a: list[float], b: list[float]) -> float:
    """두 벡터의 코사인 유사도를 반환한다."""
    a = _scaled_vector(a)
    b = _scaled_vector(b)
    if len(a) != len(b):
        raise ValueError("벡터 길이가 일치해야 합니다.")

    dot = fsum(left * right for left, right in zip(a, b))
    a_squared_norm = fsum(value * value for value in a)
    b_squared_norm = fsum(value * value for value in b)
    similarity = dot / sqrt(a_squared_norm * b_squared_norm)
    return max(-1.0, min(1.0, similarity))


def cluster_news(
    articles: list[News],
    embeddings: list[list[float]],
    threshold: float = SIMILARITY_THRESHOLD,
) -> list[list[News]]:
    """단일 카테고리의 뉴스를 Complete Linkage로 묶는다.

    임계값은 0 이상 1 이하이다. 동점에서는 각 군집의 첫 기사 입력
    인덱스를 기준으로 앞선 쌍을 선택한다.
    """
    if not isinstance(articles, list) or not all(
        isinstance(article, News) for article in articles
    ):
        raise ValueError("articles는 News 객체의 리스트여야 합니다.")
    if not isinstance(embeddings, list) or len(articles) != len(embeddings):
        raise ValueError("기사 수와 임베딩 벡터 수가 일치해야 합니다.")
    if type(threshold) not in (int, float) or not 0 <= threshold <= 1:
        raise ValueError("임계값은 0 이상 1 이하의 수치여야 합니다.")
    if not articles:
        return []
    category = articles[0].category
    if any(article.category != category for article in articles):
        raise ValueError("한 번에 하나의 카테고리만 군집화할 수 있습니다.")

    count = len(articles)
    if count == 1:
        _scaled_vector(embeddings[0])
        return [[articles[0]]]

    similarities = [[0.0] * count for _ in articles]
    for left, right in combinations(range(count), 2):
        score = cosine_similarity(embeddings[left], embeddings[right])
        similarities[left][right] = similarities[right][left] = score

    # 키는 각 군집의 첫 입력 인덱스이며 키 순서는 병합 후에도 유지된다.
    clusters = {index: [index] for index in range(count)}
    while len(clusters) > 1:
        left, right = max(
            combinations(clusters, 2),
            key=lambda pair: similarities[pair[0]][pair[1]],
        )
        if similarities[left][right] < threshold:
            break

        clusters[left] = sorted(clusters[left] + clusters.pop(right))
        for other in clusters:
            if other != left:
                # 병합 군집의 유사도는 두 기존 군집의 유사도 중 작은 값이다.
                score = min(
                    similarities[left][other], similarities[right][other]
                )
                similarities[left][other] = similarities[other][left] = score

    return [
        [articles[index] for index in group] for group in clusters.values()
    ]
