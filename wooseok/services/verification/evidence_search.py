import json
from pathlib import Path

from langchain_core.tools import tool
from langchain_core.messages import (
    SystemMessage,
    HumanMessage,
)

from core.llm import get_llm
from core.search import get_tavily_client

from schemas.query import SearchQuery
from schemas.evidence import RawSearchResult


BASE_DIR = Path(__file__).resolve().parents[2]

PROMPT_PATH = BASE_DIR / "prompts" / "evidence_search.txt"

MAX_SEARCH_RESULTS = 5


# 1. Tavily 검색 도구 정의
@tool
def search_tavily(query: str) -> list[dict]:
    """입력된 검색어를 사용하여 외부 웹 자료를 검색한다."""

    client = get_tavily_client()

    response = client.search(
        query=query,
        search_depth="basic",
        max_results=MAX_SEARCH_RESULTS,
    )

    return response["results"]


# 2. LLM에 검색 도구 등록
def bind_search_tools():

    llm = get_llm()

    return llm.bind_tools(
        [search_tavily],
        tool_choice="search_tavily",
        parallel_tool_calls=False,
    )


# 3. LLM 기반 도구 호출 요청 생성
def invoke_search_tool(query: SearchQuery) -> dict:

    system_prompt = PROMPT_PATH.read_text(
        encoding="utf-8"
    )

    messages = [
        SystemMessage(content=system_prompt),
        HumanMessage(
            content=json.dumps(
                query.model_dump(),
                ensure_ascii=False,
            )
        ),
    ]

    llm_with_tools = bind_search_tools()

    response = llm_with_tools.invoke(messages)

    tool_calls = response.tool_calls

    if len(tool_calls) != 1:
        raise ValueError(
            "검색 도구 호출 요청은 정확히 하나여야 합니다."
        )

    return tool_calls[0]


# 4. 도구 호출 요청 검사 및 실행
def execute_tool_call(
    tool_call: dict,
    expected_query: SearchQuery,
) -> list[RawSearchResult]:

    if tool_call.get("name") != search_tavily.name:
        raise ValueError("허용되지 않은 도구입니다.")

    args = tool_call.get("args")

    if not isinstance(args, dict):
        raise ValueError("잘못된 도구 호출 인자입니다.")

    if set(args) != {"query"}:
        raise ValueError("허용되지 않은 검색 인자입니다.")

    if args["query"] != expected_query.query:
        raise ValueError("기존 검색 쿼리가 변경되었습니다.")

    raw_results = search_tavily.invoke(args)

    results = []

    for raw_result in raw_results:

        result = RawSearchResult.model_validate(
            raw_result
        )

        results.append(result)

    return results


# 5. 검색 쿼리별 실행 및 결과 취합
def collect_search_results(
    queries: list[SearchQuery],
) -> list[RawSearchResult]:

    collected_results = []

    for query in queries:

        tool_call = invoke_search_tool(query)

        results = execute_tool_call(
            tool_call,
            expected_query=query,
        )

        collected_results.extend(results)

    return collected_results


# 6. 외부 근거 검색 전체 실행
def run_evidence_search(
    queries: list[SearchQuery],
) -> list[RawSearchResult]:

    return collect_search_results(queries)