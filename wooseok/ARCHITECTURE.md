# 현재 아키텍처

기준: 2026-12-05. 아래 내용은 `wooseok/`의 실제 코드와 `../taegu/`의 일부 공용 후보 코드를 읽고 정리했다. 계획된 4단계 구성은 구현된 아키텍처로 취급하지 않는다.

## 입출력 계약

- 입력: `schemas/news.py::News` (`news_id`, `category`, `title`, `content`, `source_id`, `source`, `published_at`, `url`). `NewsCategory`는 nation/world/business/technology/sports/science.
- 뉴스 그래프 실행: `get_news_graph().invoke({"news": News, "claim_results": []})`. `test_retry_policy.py`에는 `{"news": News}`만 전달하는 예도 있다. 4단계에서 호출자용 `get_or_verify_news(news_id, store)`를 추가했다.
- 실제 그래프 출력: 반환 State의 `news_result: NewsVerificationResult` (`news_id`, `title`, `claim_results`). 각 `ClaimVerificationResult`는 `claim_id`, `claim`, `status`, `reason`, `evidences`를 가지며 인용 근거는 `VerifiedEvidence` (`evidence_id`, `title`, `url`, `source`, `quote`). 판정은 `supported`, `contradicted`, `unverified`.
- `schemas/verification.py`에는 `VerificationResult`, `ClaimVerification`, `ResolvedEvidenceCitation` 등도 정의되어 있으나 현재 그래프의 최종 출력 경로는 `NewsVerificationResult`이다. 호출부가 두 계열을 혼용하지 않도록 확인해야 한다.

## State

- `NewsState`: 필수로 선언된 `news: News`, `claim_results: Annotated[list[ClaimVerificationResult], operator.add]`; 선택 `claims: list[Claim]`, `final_result: VerificationResult`, `news_result: NewsVerificationResult`. `claim_results`의 reducer는 병렬 주장 결과를 합친다. `final_result`는 현재 그래프에서 설정되지 않는다.
- `ClaimState`: 필수로 선언된 `claim: Claim`, `search_retry_count: int`, `verify_retry_count: int`, `errors: list[str]`; 선택 `queries`, `raw_results`, `evidences`, `verification`, `validation`, `final_result`, `validation_result`, `claim_result`, `verification_retry_count`, `previous_queries`, `validation_errors`. 실제 그래프 테스트는 `claim`만으로 호출하며, 노드는 재시도 횟수를 `.get(..., 0)`으로 읽는다. 일부 필수 선언과 실제 사용이 다르고, `verify_retry_count`·`verification_retry_count`, `validation`·`validation_result`, `final_result`·`claim_result`가 병존한다. 기존 소비자를 확인하기 전 임의로 통합하지 않는다.

## 서비스와 그래프

1. `run_claim_extraction(news)`는 구조화된 LLM 출력에서 주장 중복·공백을 제거하고 최대 5개에 `C001` 형식 ID를 부여한다.
2. `run_query_generation(claim, previous_queries=None)`는 뒷받침·반박 목적 쿼리를 각각 하나씩 선택한다.
3. `run_evidence_search(queries)`는 LLM의 단일 `search_tavily` 도구 호출을 검사하고 각 쿼리를 Tavily 기본 검색(최대 5건)으로 실행한다.
4. `run_evidence_processing(claim_id, raw_results)`는 URL·본문 정규화, 빈 데이터 필터링, URL 중복 제거, 점수 정렬 후 최대 5개를 선택한다. 본문은 3000자로 자르고 근거 ID를 부여한다.
5. `run_claim_verification(claim, evidences, validation_errors=None)`는 구조화된 LLM 응답을 얻는다. 근거가 없으면 `unverified`를 반환한다.
6. `run_verification_validation(result, evidences)`가 판정·이유·인용을 검사한다. `run_result_building(...)`은 통과한 인용을 원 근거의 URL·제목·출처에 연결한다.
7. `get_claim_graph()`는 쿼리→검색→정제→검증→유효성 검사→결과 구성의 컴파일된 그래프를 캐시한다. 근거 부족과 유효성 실패는 `routing.py`에서 분기한다.
8. `get_news_graph()`는 주장 추출 뒤 `Send`로 주장별 검증을 분배하고 `claim_results` reducer로 취합한다. 추출 순서대로 정렬해 뉴스 결과를 만든다. 개별 주장 예외는 해당 주장 `unverified` 결과로 바꾼다.

## 검증 및 재시도 정책

- `supported`·`contradicted`에는 최소 한 개의 인용이 필요하다. 인용 ID는 수집된 근거에 있어야 하며 인용문은 근거 `content`의 부분 문자열이어야 한다. `reason`은 공백이 아니어야 한다.
- 근거가 없거나 `unverified`이면 검색을 최대 한 번 더 시도한다. 유효성 실패는 검색 회차마다 검증을 최대 두 번 더 시도한 뒤 `unverified`로 마감한다.
- 연결·시간 초과·HTTP 429·5xx 등 일부 일시 오류에 한해 LangGraph 노드별 최대 3회 시도한다. LLM 클라이언트 자체 재시도는 0으로 설정되어 있다.

## 설계 근거와 확인된 한계

- 구조화된 Pydantic 출력과 인용문 대조는 LLM 판정을 후처리하고 외부 출처를 연결하기 위한 현재 구현이다. 인용문 존재 여부 검사는 출처의 신뢰도나 주장에 대한 실제 함의를 증명하지 않는다.
- 상위 프로젝트의 `../taegu/schemas/news.py`도 뉴스 모델을 정의하지만, 현재 `wooseok` 그래프는 `schemas.news.News`를 사용한다. 필드명은 유사하나 검증 규칙이 같지는 않다. 팀 연동 전 모델 변환·소유권을 확인해야 한다.
- 4단계 착수 전에는 저장소·UI·서비스 배포 경로가 확인되지 않았다. `../integration/`에는 빈 `init.py`만 있다. 이번 서비스 구현은 아래 절에 기록한다.
- 실제 외부 API를 이용한 종단 간 동작과 운영상 성능은 이 문서 작성 시 검증하지 못했다. 테스트 상태는 `PROGRESS.md` 참조.

## 4단계 서비스 연결 (2026-12-05 추가)

- `services/store.py`의 프로세스 내 `MemoryStore`가 뉴스 ID별 기사·`NewsVerificationResult`·보관함 ID를 보관한다. 기존 공용 저장소는 확인되지 않아 추가했다. 서버 재시작 시 데이터는 사라지며 사용자 계정 구분은 아직 없다.
- `services/news_service.py::get_or_verify_news(news_id, store)`는 저장된 결과를 먼저 반환한다. 없을 때만 `get_news_graph().invoke({"news": news, "claim_results": []})`를 실행하고 뉴스 ID가 일치하는 결과를 저장한다.
- `services/news_feed.py::collect_recent_news`는 팀원의 `taegu` 수집·정규화 결과를 현재 검증용 `schemas.news.News`로 변환해 저장한다. 팀원 모듈은 수정하지 않았다.
- `app.py`는 Streamlit 뉴스 목록, 상세, 주장별 검증 인사이트, 보관함 화면을 제공한다. 보관함에서 같은 뉴스 ID의 저장된 검증 결과를 다시 읽는다.
- 사용자 화면에 표시되는 수집·검증 예외와 주장 단위 시스템 오류 이유에는 원본 예외 문자열을 넣지 않는다. 외부 SDK 예외의 내부 요청 정보가 화면에 노출되지 않게 한다.
- Streamlit은 `requirements.txt`에 추가했다. 현재 기본 가상환경에는 설치되지 않아 임시 설치 경로의 AppTest로 화면 흐름을 확인했다. 실제 외부 API 호출과 브라우저 수동 검사는 아직 수행하지 않았다.

## 5단계 탐색 평가 (2026-12-05 추가)

- `evaluation/`은 기존 Claim Graph를 변경하지 않고 FEVER 라벨 표본을 평가한다. 고정 3개 판정의 정확도와 Macro F1, 근거 인용의 기계적 일치, 정답 위키백과 문서 일치, 처리 시간·토큰·Tavily 호출 수를 기록한다.
- 비용은 공개 표준 요금의 종량제 환산치다. 실제 청구액이나 의미적 인용 정확도와 구분한다.
- 프롬프트·검색 후보 수 변경은 별도 실험 파일에서만 실행했다. 9건 비교에서 정확도 개선이 없어 운영 Graph·프롬프트·검색 설정은 유지한다.
