from schemas.evidence import RawSearchResult, Evidence

from services.verification.evidence_processor import (
    normalize_url,
    normalize_evidence,
    filter_evidence,
    remove_duplicate_evidence,
    rank_evidence,
    select_evidence,
    assign_evidence_ids,
    run_evidence_processing,
    MAX_EVIDENCES,
    MAX_CONTENT_LENGTH,
)


# 테스트용 데이터 생성 함수
def make_result(
    url: str,
    score: float | None,
    title: str = "Python History",
    content: str = "Python was first released in 1991.",
) -> RawSearchResult:

    return RawSearchResult(
        title=title,
        content=content,
        url=url,
        score=score,
    )


# 1. URL 정규화 테스트
def test_normalize_url():

    result = normalize_url(
        "https://EXAMPLE.com/news?id=123#section1"
    )

    assert result == "https://example.com/news?id=123"

    print("URL 정규화 테스트 통과")


# 2. 텍스트 정규화 테스트
def test_normalize_evidence():

    raw_results = [
        make_result(
            url="https://example.com/news",
            score=0.9,
            title="  Python   History  ",
            content="Python\n\nwas released in 1991.",
        )
    ]

    results = normalize_evidence(raw_results)

    assert results[0].title == "Python History"

    assert results[0].content == (
        "Python was released in 1991."
    )

    print("텍스트 정규화 테스트 통과")


# 3. 유효하지 않은 근거 제거 테스트
def test_filter_evidence():

    valid = make_result(
        "https://example.com/1",
        0.9,
    )

    empty_content = valid.model_copy(
        update={"content": ""}
    )

    invalid_url = valid.model_copy(
        update={"url": "invalid-url"}
    )

    results = filter_evidence([
        valid,
        empty_content,
        invalid_url,
    ])

    assert len(results) == 1

    assert results[0] == valid

    print("근거 필터링 테스트 통과")


# 4. 중복 제거 테스트
def test_remove_duplicate_evidence():

    raw_results = [
        make_result("https://example.com/1", 0.5),
        make_result("https://example.com/1", 0.9),
        make_result("https://example.com/2", 0.7),
    ]

    results = remove_duplicate_evidence(raw_results)

    assert len(results) == 2

    assert results[0].score == 0.9

    print("중복 근거 제거 테스트 통과")


# 5. 관련성 점수 정렬 테스트
def test_rank_evidence():

    raw_results = [
        make_result("https://example.com/1", 0.5),
        make_result("https://example.com/2", 0.9),
        make_result("https://example.com/3", 0.7),
        make_result("https://example.com/4", None),
    ]

    results = rank_evidence(raw_results)

    scores = [result.score for result in results]

    assert scores == [0.9, 0.7, 0.5, None]

    print("관련성 점수 정렬 테스트 통과")


# 6. 최대 근거 개수 테스트
def test_select_evidence():

    raw_results = [
        make_result(
            f"https://example.com/{index}",
            0.9,
        )
        for index in range(10)
    ]

    results = select_evidence(raw_results)

    assert len(results) == MAX_EVIDENCES

    print("최대 근거 개수 테스트 통과")


# 7. 근거 ID 및 출처 생성 테스트
def test_assign_evidence_ids():

    raw_results = [
        make_result(
            "https://example.com/1",
            0.9,
        ),
        make_result(
            "https://example.org/2",
            0.8,
        ),
    ]

    results = assign_evidence_ids(
        "C001",
        raw_results,
    )

    assert len(results) == 2

    assert isinstance(results[0], Evidence)

    assert results[0].claim_id == "C001"

    assert results[0].evidence_id == "C001-E001"
    assert results[1].evidence_id == "C001-E002"

    assert results[0].source == "example.com"

    print("근거 ID 및 출처 생성 테스트 통과")


# 8. 본문 길이 제한 테스트
def test_content_length():

    raw_results = [
        make_result(
            url="https://example.com/1",
            score=0.9,
            content="A" * 5000,
        )
    ]

    results = assign_evidence_ids(
        "C001",
        raw_results,
    )

    assert len(results[0].content) == MAX_CONTENT_LENGTH

    print("본문 길이 제한 테스트 통과")


# 9. 빈 검색 결과 테스트
def test_empty_evidence():

    results = run_evidence_processing(
        claim_id="C001",
        raw_results=[],
    )

    assert results == []

    print("빈 근거 처리 테스트 통과")


# 10. 전체 근거 정제 파이프라인 테스트
def test_run_evidence_processing():

    raw_results = [
        make_result("https://example.com/1", 0.7),
        make_result("https://example.com/1#section2", 0.9),
        make_result("https://example.com/2", 0.85),
        make_result("https://example.com/3", 0.65),
    ]

    results = run_evidence_processing(
        claim_id="C001",
        raw_results=raw_results,
    )

    assert len(results) == 3

    assert results[0].score == 0.9

    assert results[0].evidence_id == "C001-E001"

    assert all(
        isinstance(result, Evidence)
        for result in results
    )

    print("\n[최종 근거 정제 결과]")

    for result in results:
        print(result.model_dump_json(indent=2))

    print("\n전체 근거 정제 파이프라인 테스트 통과")


if __name__ == "__main__":

    test_normalize_url()
    test_normalize_evidence()
    test_filter_evidence()
    test_remove_duplicate_evidence()
    test_rank_evidence()
    test_select_evidence()
    test_assign_evidence_ids()
    test_content_length()
    test_empty_evidence()
    test_run_evidence_processing()

    print("\n모든 근거 데이터 정제 테스트 통과")