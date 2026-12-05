import os
from pathlib import Path

import requests
from dotenv import load_dotenv


# 1. 환경변수 불러오기
load_dotenv(Path(__file__).resolve().parent / ".env")

API_KEY = os.getenv("GNEWS_API_KEY")

if not API_KEY:
    raise ValueError("GNEWS_API_KEY가 설정되지 않았습니다.")


# 2. API 요청 설정
URL = "https://gnews.io/api/v4/top-headlines"

params = {
    "apikey": API_KEY,
    "category": "technology",
    # TODO: 사용자가 입력한 카테고리가 반영되게끔 수정
    "lang": "ko",
    "country": "kr",
    "max": 10,
}


# 3. API 요청
try:
    response = requests.get(
        URL,
        params=params,
        timeout=15
    )
except requests.RequestException:
    print("API 연결 실패: 네트워크 또는 타임아웃 오류")
    raise SystemExit(1)

print(f"HTTP 상태 코드: {response.status_code}")


# 4. 응답 데이터 확인
if response.status_code == 200:
    data = response.json()
    articles = data.get("articles", [])

    print("API 연결 성공")
    print(f"전체 검색 결과: {data.get('totalArticles')}")
    print(f"실제 수집 기사 수: {len(articles)}")

    for idx, article in enumerate(articles, start=1):
        print("\n" + "=" * 60)
        print(f"[뉴스 {idx}]")
        print(f"제목: {article.get('title')}")
        print(f"언론사: {article.get('source', {}).get('name')}")
        print(f"발행일: {article.get('publishedAt')}")
        print(f"요약: {article.get('description')}")
        print(f"본문: {article.get('content')}")
        print(f"원문 URL: {article.get('url')}")

else:
    print("API 호출 실패")
    print("API Key, 요금제 및 요청 파라미터를 확인하세요.")
