from unittest.mock import patch

from schemas.query import SearchQuery
from schemas.evidence import RawSearchResult

from services.verification.evidence_search import (
    search_tavily,
    invoke_search_tool,
    execute_tool_call,
    run_evidence_search,
    MAX_SEARCH_RESULTS,
)


# 1. Tavily 직접 검색 테스트
def test_search_tavily():

    results = search_tavily.invoke({
        "query": "Python programming language official history"
    })

    assert isinstance(results, list)
    assert 0 < len(results) <= MAX_SEARCH_RESULTS

    for result in results:

        assert result.get("title")
        assert result.get("url")
        assert result.get("content")

    print("Tavily 직접 검색 테스트 통과")


# 2. Function Calling 테스트
def test_invoke_search_tool():

    query = SearchQuery(
        query="Python official history 1991",
        purpose="support",
    )

    result = invoke_search_tool(query)

    assert result["name"] == "search_tavily"
    assert result["args"]["query"] == query.query

    print("\n[LLM Tool Call 응답]")
    print(result)

    print("Function Calling 테스트 통과")


# 3. 허용되지 않은 도구 검사
def test_invalid_tool():

    query = SearchQuery(
        query="Python official history",
        purpose="support",
    )

    tool_call = {
        "name": "unknown_tool",
        "args": {
            "query": query.query
        },
    }

    try:

        execute_tool_call(tool_call, query)

    except ValueError as e:

        assert "허용되지 않은 도구" in str(e)

        print("잘못된 도구 검사 통과")

    else:

        raise AssertionError(
            "허용되지 않은 도구가 실행되었습니다."
        )


# 4. 검색어 변경 검사
def test_changed_query():

    query = SearchQuery(
        query="Python official history",
        purpose="support",
    )

    tool_call = {
        "name": "search_tavily",
        "args": {
            "query": "변경된 검색어"
        },
    }

    try:

        execute_tool_call(tool_call, query)

    except ValueError as e:

        assert "변경되었습니다" in str(e)

        print("검색어 변경 검사 통과")

    else:

        raise AssertionError(
            "변경된 검색어가 허용되었습니다."
        )


# 5. 검색 결과 데이터 변환 테스트
def test_execute_tool_call():

    query = SearchQuery(
        query="Python official history",
        purpose="support",
    )

    tool_call = {
        "name": "search_tavily",
        "args": {
            "query": query.query
        },
    }

    mock_results = [
        {
            "title": "Python History",
            "content": "Python was first released in 1991.",
            "url": "https://www.python.org/",
            "score": 0.95,
        }
    ]

    with patch(
        "services.verification.evidence_search."
        "get_tavily_client"
    ) as mock_client:

        mock_client.return_value.search.return_value = {
            "results": mock_results
        }

        results = execute_tool_call(tool_call, query)

        assert len(results) == 1
        assert isinstance(results[0], RawSearchResult)

        mock_client.return_value.search.assert_called_once_with(
            query=query.query,
            search_depth="basic",
            max_results=MAX_SEARCH_RESULTS,
        )

    print("검색 결과 데이터 변환 테스트 통과")


# 6. 전체 외부 근거 검색 테스트
def test_run_evidence_search():

    queries = [
        SearchQuery(
            query="Python official history first release 1991",
            purpose="support",
        ),
        SearchQuery(
            query="Python earliest public release historical archives",
            purpose="refute",
        ),
    ]

    results = run_evidence_search(queries)

    assert isinstance(results, list)

    assert 0 < len(results) <= (
        len(queries) * MAX_SEARCH_RESULTS
    )

    assert all(
        isinstance(result, RawSearchResult)
        for result in results
    )

    print("\n[외부 근거 검색 결과]")

    for index, result in enumerate(results, start=1):

        print(f"\n근거 {index}")
        print(f"제목: {result.title}")
        print(f"URL: {result.url}")
        print(f"본문: {result.content[:200]}")
        print(f"관련성 점수: {result.score}")
        print("-" * 40)

    print("\n전체 외부 근거 검색 테스트 통과")


if __name__ == "__main__":

    test_invalid_tool()
    test_changed_query()
    test_execute_tool_call()

    test_search_tavily()
    test_invoke_search_tool()
    test_run_evidence_search()

    print("\n모든 외부 근거 검색 테스트 통과")