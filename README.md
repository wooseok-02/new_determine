# THE DAILY BRIEF
### AI 맞춤형 뉴스 추천 및 사실 검증 에이전트

## 1. 프로젝트 소개

THE DAILY BRIEF는 정보 과부하와 허위·왜곡 정보 문제를 완화하기 위한 AI 맞춤형 뉴스 브리핑 에이전트입니다.

사용자의 관심 분야와 설정된 일정에 맞춰 주요 뉴스를 자동으로 선별·제공하고, 외부 검색 자료를 기반으로 기사 속 핵심 주장을 검증하여 효율적이고 합리적인 뉴스 소비를 지원합니다.

## 2. 주요 기능

- 관심 분야별 뉴스 자동 수집 및 추천
- BGE-M3 임베딩 기반 동일 사건 군집화
- 기사 수, 언론사 수, 최신성을 기반으로 중요도 계산
- 카테고리별 주요 뉴스 Top-3 추천
- 사용자 맞춤형 뉴스 브리핑 예약 및 알림
- 외부 검색 근거 기반 AI 사실 검증
- 검증 결과, 판단 이유 및 출처 제공
- 관심 기사 보관 기능

## 3. 적용 기술

### 핵심 AI 기술

| 기술 | 적용 내용 |
|---|---|
| Web RAG | Tavily API를 통해 외부 근거를 검색하고 LLM에 제공하여 기사 속 핵심 주장 검증 |
| Function Calling | LLM의 검색 도구 호출 요청 생성, 호출 인자 검증 및 실제 도구 실행 |
| LangGraph | 주장별 검증 워크플로, 병렬 처리, 조건부 분기, 재검색 및 재검증 구현 |

### 개발 기술 스택

| 기술 | 사용 목적 |
|---|---|
| Python | 전체 시스템 구현 |
| Ollama / BGE-M3 | 뉴스 텍스트 임베딩 생성 |
| Cosine Similarity | 뉴스 의미적 유사도 계산 |
| Complete Linkage | 동일 사건 군집화 |
| GNews API | 뉴스 수집 |
| OpenAI API | 핵심 주장 추출 및 사실 검증 |
| Tavily API | 외부 검증 근거 검색 |
| LangChain | LLM 연동 및 도구 호출 |
| LangGraph | 사실 검증 워크플로 관리 |
| APScheduler | 뉴스 브리핑 예약 실행 |
| Streamlit | 통합 웹 인터페이스 |
| Pydantic | 데이터 구조 정의 및 유효성 검사 |
| Streamlit Community Cloud | 웹 서비스 배포 |

## 4. 프로젝트 구조

```text
new_determine/
├── taegu/
│   ├── core/             # 설정, 예약, 저장 관리
│   ├── recommendation/   # 뉴스 추천 알고리즘
│   ├── schemas/          # 뉴스 데이터 구조
│   ├── evaluation/       # 추천 성능 평가
│   └── test/             # 기능 테스트
├── wooseok/
│   ├── core/             # LLM 및 검색 API 설정
│   ├── services/         # 사실 검증 서비스
│   ├── schemas/          # 검증 데이터 구조
│   ├── prompts/          # LLM 프롬프트
│   └── evaluation/       # 사실 검증 성능 평가
├── integration/
│   └── app.py            # 통합 웹 서비스
├── requirements.txt
├── packages.txt
└── README.md
```

## 5. 실행 방법

### 5-1. 저장소 복제

```bash
git clone https://github.com/wooseok-02/new_determine.git
cd new_determine
```

### 5-2. Python 가상환경 및 패키지 설치

Python 3.13 기준이며, 아래 명령어는 Windows PowerShell 환경을 기준으로 합니다.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 5-3. API 키 설정

`taegu/.env` 파일을 생성합니다.

```env
GNEWS_API_KEY=YOUR_GNEWS_API_KEY
```

`wooseok/.env` 파일을 생성합니다.

```env
OPENAI_API_KEY=YOUR_OPENAI_API_KEY
OPENAI_MODEL=gpt-5-mini
TAVILY_API_KEY=YOUR_TAVILY_API_KEY
```

실제 API 키는 개인 환경 변수 파일에 저장하며 GitHub에 업로드하지 않습니다.

### 5-4. Ollama 및 임베딩 모델 설치

Ollama를 설치합니다.

https://ollama.com/download

BGE-M3 임베딩 모델을 다운로드합니다.

```bash
ollama pull bge-m3:567m
```

Ollama 서버가 실행되어 있지 않다면 별도 터미널에서 실행합니다.

```bash
ollama serve
```

### 5-5. 통합 웹 서비스 실행

프로젝트 루트 디렉터리에서 실행합니다.

```powershell
.\.venv\Scripts\python.exe -m streamlit run integration/app.py
```

실행 후 다음 주소로 접속합니다.

http://localhost:8501

## 6. 서비스 이용 방법

1. 사용자 설정에서 관심 뉴스 카테고리를 선택합니다.
2. 브리핑 시작 날짜, 시간 및 반복 주기를 설정합니다.
3. 예약된 시간에 자동으로 뉴스를 수집하고 추천합니다.
4. 뉴스 브리핑 화면에서 추천 기사를 확인합니다.
5. AI 사실 검증 기능을 실행하여 핵심 주장별 검증 결과와 외부 근거를 확인합니다.

## 7. 성능 평가

뉴스 추천 파이프라인 테스트:

```powershell
.\.venv\Scripts\python.exe -B -m taegu.test.test_pipeline
```

뉴스 군집화 및 추천 성능 평가:

```powershell
.\.venv\Scripts\python.exe -B -m taegu.evaluation.evaluate
```

군집화는 Pairwise Precision, Recall, F1-score를 사용하며, 뉴스 추천은 Precision@3를 사용하여 평가합니다.

## 8. 배포 서비스

Streamlit Community Cloud

https://the-daily-brief.streamlit.app/

현재 허용된 이메일만 들어갈 수 있습니다.

## 9. 한계점 및 향후 개선 방향

- 뉴스 중요도 평가 및 추천 정확도 개선
- 외부 검색 근거의 신뢰성과 사실 검증 정확도 개선
- 임베딩 및 뉴스 처리 속도 최적화
- 예약 정보 및 검증 결과의 영구 저장 기능 구현

현재 서비스는 메모리 기반으로 데이터를 관리하므로 서버 재시작 시 저장된 정보가 초기화될 수 있습니다. AI 사실 검증 결과는 사용자의 판단을 돕기 위한 참고 정보입니다.
