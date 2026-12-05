from core.config import get_required_env
from core.llm import get_llm
from core.search import get_tavily_client

from schemas.query import QueryGenerationResult


def test_config():
    get_required_env("OPENAI_API_KEY")
    get_required_env("TAVILY_API_KEY")

    model = get_required_env("OPENAI_MODEL")

    print(f"환경 변수 로드 성공: {model}")


def test_llm():
    llm = get_llm()

    response = llm.invoke(
        "안녕하세요라는 인사말을 한 문장으로 반환하세요."
    )

    assert response.content, "LLM 응답이 비어 있습니다."

    print("\n[LLM 응답]")
    print(response.content)

    print("LLM 호출 성공")


def test_structured_output():
    llm = get_llm()

    structured_llm = llm.with_structured_output(
        QueryGenerationResult,
        method="json_schema",
    )

    result = structured_llm.invoke(
        "파이썬이 1991년에 공개되었다는 주장을 "
        "뒷받침하는 검색어와 반박하는 검색어를 "
        "각각 하나씩 생성하세요."
    )

    assert isinstance(result, QueryGenerationResult)
    assert len(result.queries) >= 2

    purposes = {q.purpose for q in result.queries}

    assert {"support", "refute"}.issubset(purposes)

    print("\n[Structured Output 응답]")
    print(result.model_dump_json(indent=2))

    print("Structured Output 테스트 성공")


def test_tavily():
    client = get_tavily_client()

    response = client.search(
        query="Python programming language official history",
        search_depth="basic",
        max_results=3,
    )

    results = response["results"]

    assert results, "검색 결과가 비어 있습니다."

    print("\n[Tavily 검색 결과]")

    for result in results:
        assert result.get("title")
        assert result.get("url")
        assert result.get("content")

        print(f"제목: {result['title']}")
        print(f"URL: {result['url']}")
        print(f"본문: {result['content'][:200]}")
        print("-" * 40)

    print("Tavily 검색 성공")


if __name__ == "__main__":
    test_config()
    test_llm()
    test_structured_output()
    test_tavily()

    print("\n모든 API 연결 테스트 통과")