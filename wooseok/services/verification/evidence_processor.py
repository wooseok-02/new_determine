from urllib.parse import urlsplit, urlunsplit

from schemas.evidence import RawSearchResult, Evidence


MAX_EVIDENCES = 5
MAX_CONTENT_LENGTH = 3000


# 1. URL 정규화
def normalize_url(url: str) -> str:

    parsed = urlsplit(url.strip())

    return urlunsplit((
        parsed.scheme.lower(),
        parsed.netloc.lower(),
        parsed.path,
        parsed.query,
        "",
    ))


# 2. 근거 데이터 정규화
def normalize_evidence(
    results: list[RawSearchResult],
) -> list[RawSearchResult]:

    normalized = []

    for result in results:

        try:
            url = normalize_url(str(result.url))
        except ValueError:
            continue

        normalized.append(
            result.model_copy(
                update={
                    "title": " ".join(result.title.split()),
                    "content": " ".join(result.content.split()),
                    "url": url,
                }
            )
        )

    return normalized


# 3. 유효하지 않은 근거 제거
def filter_evidence(
    results: list[RawSearchResult],
) -> list[RawSearchResult]:

    filtered = []

    for result in results:

        if not result.title or not result.content:
            continue

        try:
            parsed = urlsplit(str(result.url))

            if parsed.scheme not in ("http", "https"):
                continue

            if not parsed.hostname:
                continue

        except ValueError:
            continue

        filtered.append(result)

    return filtered


# 4. 관련성 점수 반환
def get_evidence_score(result: RawSearchResult) -> float:

    if result.score is None:
        return -1.0

    return result.score


# 5. 중복 근거 제거
def remove_duplicate_evidence(
    results: list[RawSearchResult],
) -> list[RawSearchResult]:

    unique = {}

    for result in results:

        url = str(result.url)

        if url not in unique:
            unique[url] = result
            continue

        if get_evidence_score(result) > get_evidence_score(unique[url]):
            unique[url] = result

    return list(unique.values())


# 6. 관련성 점수 기반 정렬
def rank_evidence(
    results: list[RawSearchResult],
) -> list[RawSearchResult]:

    return sorted(
        results,
        key=get_evidence_score,
        reverse=True,
    )


# 7. 사용할 근거 선정
def select_evidence(
    results: list[RawSearchResult],
) -> list[RawSearchResult]:

    return results[:MAX_EVIDENCES]


# 8. 근거 ID 부여 및 스키마 변환
def assign_evidence_ids(
    claim_id: str,
    results: list[RawSearchResult],
) -> list[Evidence]:

    evidences = []

    for index, result in enumerate(results, start=1):

        source = urlsplit(str(result.url)).hostname

        evidence = Evidence(
            evidence_id=f"{claim_id}-E{index:03d}",
            claim_id=claim_id,
            title=result.title,
            content=result.content[:MAX_CONTENT_LENGTH],
            url=result.url,
            source=source,
            score=result.score,
        )

        evidences.append(evidence)

    return evidences


# 9. 전체 근거 데이터 정제 실행
def run_evidence_processing(
    claim_id: str,
    raw_results: list[RawSearchResult],
) -> list[Evidence]:

    normalized = normalize_evidence(raw_results)

    filtered = filter_evidence(normalized)

    unique = remove_duplicate_evidence(filtered)

    ranked = rank_evidence(unique)

    selected = select_evidence(ranked)

    evidences = assign_evidence_ids(
        claim_id,
        selected,
    )

    return evidences