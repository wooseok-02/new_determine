# 개발 계획

기준: 2026-12-05. `CheckList.md`, 현재 프로젝트 코드와 테스트를 확인했다. 번호는 이번 요청의 작업 번호를 따른다. 1~3단계 완료는 사용자 보고이며, 검증 범위는 `PROGRESS.md`에 구분한다. 4단계 구현은 사용자가 별도로 Work에 전달한다.

## 1단계 — 공통 기반 구성

| 번호 | 작업 | 현재 근거 |
| --- | --- | --- |
| 01 | Pydantic 스키마 | `schemas/`의 News, Claim, SearchQuery, Evidence, Verification 관련 모델 |
| 02 | NewsState / ClaimState | `services/verification/state.py` |
| 03 | LLM / Tavily 환경 | `core/config.py`, `core/llm.py`, `core/search.py`, `requirements.txt` |

## 2단계 — 핵심 AI 함수

| 번호 | 작업 | 현재 근거 |
| --- | --- | --- |
| 04 | 주장 추출 | `claim_extractor.py` |
| 05 | 쿼리 생성 | `query_generator.py` |
| 06 | Function Calling 및 Tavily 검색 | `evidence_search.py` |
| 07 | 근거 정제 | `evidence_processor.py` |
| 08 | RAG LLM 검증 | `claim_verifier.py` |
| 09 | 규칙 기반 유효성 검사 | `verification_validator.py` |
| 10 | 최종 주장 결과 구성 | `result_builder.py` |

위 서비스 파일은 `services/verification/` 아래에 있다.

## 3단계 — LangGraph 통합

| 번호 | 작업 | 현재 근거 |
| --- | --- | --- |
| 11 | Node | `services/verification/nodes.py` |
| 12 | Claim Subgraph | `claim_graph.py` |
| 13 | News Main Graph (Send + Reducer) | `news_graph.py`, `state.py` |
| 14 | 조건부 분기 및 재시도 | `routing.py`, `retry_policy.py`, `nodes.py` |
| 15 | 전체 Graph 실행 인터페이스 | `get_claim_graph()`, `get_news_graph()`의 컴파일된 그래프와 `.invoke()` 사용 |
| 16 | 통합 테스트 | `test_claim_graph.py`, `test_news_graph.py`, `test_retry_policy.py` 등의 테스트 코드 |

작업 15는 별도 공개 API 함수가 아니라 현재 확인된 그래프 진입점으로 기술했다. `CheckList.md`의 3단계는 조건 분기와 재검색을 별도 항목으로 적어 번호 구성이 다르다.

## 4단계 — 서비스 기능 (2026-12-05 구현)

| 번호 | 작업 | 현재 구현 |
| --- | --- | --- |
| 17 | 검증 결과 저장 연동 | `services/store.py`, `services/news_service.py` |
| 18 | 뉴스 상세 화면 | `app.py`의 뉴스 목록·상세 화면, `services/news_feed.py`의 팀 수집기 연결 |
| 19 | 검증 인사이트 UI | `app.py::render_insights`의 주장별 판정·이유·근거 표시 |
| 20 | 뉴스 보관함 화면 | `app.py::render_archive`, `MemoryStore`의 중복 없는 보관함 |

착수 시 확인한 `wooseok/`과 상위 프로젝트 파일에는 기존 저장소 또는 UI 구현이 없었다. 이번 사용자 지시서에 명시된 Streamlit과 메모리 저장을 사용했다. 팀의 별도 저장소·인증 계약은 미확인이다. 작업 19의 범위는 이번 사용자 지시서의 “검증 인사이트 UI”를 따른다.

## 5단계 — 성능 평가 및 개선

`CheckList.md`에 다음 다섯 작업명이 있으므로 기존 문서의 명칭으로 보존한다. 번호 21~25의 대응은 목록 순서에 따른 잠정 매핑이며, 이번 대화에서 정확한 번호별 명칭이 별도로 확인된 것은 아니다.

| 잠정 번호 | 기존 문서의 작업명 | 2026-12-05 실행 범위 |
| --- | --- | --- |
| 21 | 평가 데이터 구축 | `evaluation/data/fever_dev_30.jsonl` 30건. 한국어 뉴스 정답 데이터는 미확인 |
| 22 | 검증 정확도 및 Macro F1 측정 | 23건 탐색 평가. 전체 30건과 운영 정확도는 미측정 |
| 23 | 근거 인용 정확도 측정 | 원문·메타데이터 일치 및 FEVER 문서 일치 측정. 의미적 정당성은 미측정 |
| 24 | 처리 시간 및 비용 측정 | 23건 시간·토큰·검색 호출 및 표준 요금 환산치 측정 |
| 25 | 프롬프트 및 검색 성능 개선 | 9건 비교 실험에서 정확도 개선이 없어 운영 변경 보류 |

실행 도구와 수치는 `evaluation/README.md`, `evaluation/REPORT.md`에 기록했다. 사용자의 적정 범위 요청에 따라 실 API 반복 실행을 멈췄다.

## 실행 원칙

작업 전 `AGENTS.md`, 이 계획, `ARCHITECTURE.md`, `PROGRESS.md`와 실제 코드·테스트를 대조한다. 기존 인터페이스와 팀 공용 자산을 우선한다. 작업을 마친 뒤 직접 확인한 테스트 결과와 미확인 항목을 `PROGRESS.md`에 갱신한다.
