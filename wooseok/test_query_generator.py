from schemas.claims import Claim
from schemas.query import SearchQuery

from services.verification.query_generator import (
    validate_queries,
    run_query_generation,
)


# 1. 검색 쿼리 정제 테스트
def test_validate_queries():

    queries = [
        SearchQuery(
            query="  Python 공식 출시 기록  ",
            purpose="support",
        ),
        SearchQuery(
            query="Python 공식 출시 기록",
            purpose="support",
        ),
        SearchQuery(
            query="Python 개발 역사",
            purpose="support",
        ),
        SearchQuery(
            query="   ",
            purpose="refute",
        ),
        SearchQuery(
            query="Python 초기 공개 시점 관련 기록",
            purpose="refute",
        ),
    ]

    result = validate_queries(queries)

    assert len(result) == 2

    assert result[0].purpose == "support"
    assert result[1].purpose == "refute"

    assert result[0].query == "Python 공식 출시 기록"

    print("검색 쿼리 정제 테스트 통과")


# 2. 필수 검색 목적 누락 테스트
def test_missing_purpose():

    queries = [
        SearchQuery(
            query="Python 공식 출시 기록",
            purpose="support",
        ),
    ]

    try:

        validate_queries(queries)

    except ValueError as e:

        assert "refute" in str(e)

        print("필수 검색 목적 누락 검사 통과")

    else:

        raise AssertionError(
            "검색 목적 누락 오류가 발생하지 않았습니다."
        )


# 3. 검색 목적 간 중복 테스트
def test_duplicate_queries():

    queries = [
        SearchQuery(
            query="Python Official History",
            purpose="support",
        ),
        SearchQuery(
            query="python official history",
            purpose="refute",
        ),
    ]

    try:

        validate_queries(queries)

    except ValueError:

        print("검색 목적 간 중복 검사 통과")

    else:

        raise AssertionError(
            "중복 검색어가 허용되었습니다."
        )


# 4. 실제 LLM 검색 쿼리 생성 테스트
def test_run_query_generation():

    claim = Claim(
        claim_id="C001",
        claim="Python은 1991년에 처음 공개되었다.",
    )

    result = run_query_generation(claim)

    assert isinstance(result, list)
    assert len(result) == 2

    assert all(
        isinstance(query, SearchQuery)
        for query in result
    )

    purposes = {query.purpose for query in result}

    assert purposes == {"support", "refute"}

    print("\n[검색 쿼리 생성 결과]")

    for query in result:

        print(query.model_dump_json(indent=2))

    print("\n검색 쿼리 생성 파이프라인 테스트 통과")


if __name__ == "__main__":

    test_validate_queries()
    test_missing_purpose()
    test_duplicate_queries()
    test_run_query_generation()

    print("\n모든 검색 쿼리 생성 테스트 통과")