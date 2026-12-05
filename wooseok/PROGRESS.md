# 진행 현황

기준: 2026-12-05. 완료 보고, 코드 존재, 이 작업에서 직접 실행한 검증을 구분한다.

## 사용자 보고

- 사용자는 1~3단계, 작업 01~16을 완료했다고 보고했다.
- 이후 사용자가 작업 17~20의 일괄 구현 지시서를 전달했다. 그 지시서에 따라 서비스 기능을 구현했다.

## 코드·문서 확인

- `schemas/`, `core/`, `services/verification/`에 1~3단계 대응 구현이 있다. `test_*.py`에는 단위·그래프·재시도 테스트가 있다.
- `CheckList.md`의 1~3단계 항목에는 `[O]`가 표시되어 있으나 문서 상단의 “0/25, 0%”는 갱신되지 않았다. 따라서 이를 객관적인 진행률로 쓰지 않는다.
- `CheckList.md`의 4단계에는 “검증 개발자 화면”이 있고 이번 요청은 “검증 인사이트 UI”라고 한다. 동일 범위인지 미확인이다.
- `CheckList.md`에 5단계 작업명 다섯 개가 있다. 번호 21~25와의 정확한 대응은 별도 확인되지 않았다.
- 상위 프로젝트의 `taegu/`에는 뉴스 수집·정규화 코드가 있다. 공용 저장소와 UI 구현은 확인한 프로젝트 파일에서 찾지 못했다. 다른 위치 존재 여부는 미확인이다.

## 직접 실행한 검사

- `python -m pytest ...` 실행 시 `python` 명령이 없어 시작하지 못했다.
- `python3 -m pytest ...` 실행 시 `pytest` 모듈이 없어 시작하지 못했다.
- `python3 -c 'import pydantic, langgraph'` 실행 시 `langgraph`가 없어 실패했다.
- 따라서 이 작업에서 테스트 통과, 실제 API 연동 성공 또는 01~16의 동작 완료를 직접 검증했다고 기록하지 않는다. API 키 값은 확인하거나 기록하지 않았다.

## 다음 작업에 필요한 확인

- 4단계 시작 전 팀 공용 저장소와 기존 UI, 뉴스 모델의 소유자 및 저장 계약을 확인한다.
- 실행 환경의 의존성을 갖춘 뒤 mock 기반 테스트와 필요 시 별도 승인된 실제 API 테스트를 실행한다. 실제 API 테스트는 비용·외부 통신이 있을 수 있다.
- 새 작업 후 수행한 명령, 결과, 남은 미확인 사항을 이 문서에 날짜와 함께 덧붙인다.

## 2026-12-05 작업 17~20 직접 확인

- 기존 저장소·Streamlit UI는 프로젝트에서 찾지 못했다. `taegu/`의 수집·정규화 함수는 확인했고, 해당 코드를 변경하지 않고 `services/news_feed.py`에서 변환해 연결했다.
- 신규: `services/store.py`, `services/news_service.py`, `services/news_feed.py`, `app.py`, `test_service_features.py`, `test_service_ui.py`, `test_news_feed.py`. 수정: `requirements.txt`와 이 문서, `ARCHITECTURE.md`, `DEVELOPMENT_PLAN.md`.
- `/Users/mac/venvs/news/bin/python3 -m unittest test_service_features test_service_ui test_news_feed -v`: 14개 통과. 뉴스 ID 저장·조회·재사용, 누락, 상세 정보, 세 판정과 근거, 빈 상태, 보관함 중복·재열람, 팀 수집기 변환, 원본 예외 문자열 비노출을 외부 API 없이 검사했다.
- 기존 `test_retry_policy.py`, `test_state.py`, `test_schema.py`, `test_evidence_processor.py`, `test_verification_validator.py`, `test_result_builder.py`, `test_nodes.py`, `test_claim_graph.py`, `test_news_graph.py`와 추가 오프라인 단위 함수 11개 통과. `taegu.test_collector_unit`, `taegu.test_normalizer_unit`: 37개 통과. 새 파일의 컴파일 검사 통과.
- Streamlit 1.68.0을 임시 경로에 설치해 `AppTest`로 목록→상세→보관함 저장→보관함 상세→기존 인사이트 흐름을 실행했고 예외가 없었다. 기본 뉴스 가상환경에는 Streamlit이 아직 설치되지 않았다.
- 실제 GNews/OpenAI/Tavily API 종단 간 호출, 브라우저 수동 확인은 수행하지 않았다. 팀 공용 저장소가 별도로 있는지, 사용자별 보관함 식별 계약이 있는지는 미확인이다. 현재 보관함은 서버 프로세스 전체에 공유되고 재시작 시 사라진다.

## 2026-12-05 작업 21~25 탐색 평가

- 사용자 요청으로 5단계 평가를 시작했다. FEVER 공식 개발 데이터에서 정답 라벨이 있는 30건을 재현 가능한 방식으로 선정하고, 평가 도구·테스트를 `evaluation/`과 `test_evaluation.py`에 추가했다.
- 실제 OpenAI·Tavily를 사용해 23/30건을 실행했다. 사용자의 “적당히 해줘” 요청에 맞춰 남은 반복 실행을 중단했다. 완료된 23건의 정확도 65.2%, Macro F1 0.588, 인용 원문·메타데이터 일치 52/52, 평균 57.11초, 95백분위 99.93초, Tavily 검색 52회, 공개 표준 요금 환산치 약 $0.6721. 청구액은 아니다.
- 동일한 9건에서 프롬프트 보강 + 검색 후보 8건 실험을 완료했다. 정확도는 양쪽 66.7%로 같고 개선 2건·악화 2건이 있어 운영 설정을 변경하지 않았다. 프롬프트 단독 실험은 2건에서 중단했으며 결론에 사용하지 않았다.
- FEVER는 영어 주장과 2017년 위키백과 기준 라벨이므로 한국어 뉴스 서비스의 실제 정확도라고 주장하지 않는다. 의미적 인용 적절성, 전체 30건, 반복 실행, 실제 청구액은 미확인이다. 상세 수치와 출처는 `evaluation/REPORT.md`.

## 2026-12-05 검증 결과 표시 문구

- 통합 화면에서도 사용하는 `render_insights`의 `contradicted` 표시를 `근거와 불일치`로 변경했다. 외부 HTTP를 차단한 `test_service_ui` 테스트 8개가 통과했다.
