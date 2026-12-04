
import os
import re
from pathlib import Path
from datetime import datetime, timedelta, timezone
from collections import defaultdict

import requests
from dotenv import load_dotenv


# 1. 환경변수 설정
load_dotenv(Path(__file__).resolve().parent / ".env")

API_KEY = os.getenv("GNEWS_API_KEY")

if not API_KEY:
    raise ValueError("GNEWS_API_KEY가 설정되지 않았습니다.")


# 2. 기본 설정
URL = "https://gnews.io/api/v4/top-headlines"

CATEGORIES = {
    "nation": "국내",
    "world": "세계",
    "business": "경제",
    "technology": "기술",
    "sports": "스포츠",
    "science": "과학",
}

COLLECT_LIMIT = 10

KST = timezone(timedelta(hours=9))


# 3. 뉴스 수집 기간 설정 (최근 24시간)
end_at = datetime.now(timezone.utc)
start_at = end_at - timedelta(days=1)

print("=" * 70)
print("GNews 카테고리별 뉴스 수집 테스트")
print(f"수집 시작: {start_at.astimezone(KST)}")
print(f"수집 종료: {end_at.astimezone(KST)}")
print("=" * 70)


# 4. 테스트 결과 저장용 변수
results = []
article_categories = defaultdict(set)


# 5. 카테고리별 API 호출
for category, label in CATEGORIES.items():

    print(f"\n{'=' * 70}")
    print(f"[{label} - {category}]")
    print("=" * 70)

    params = {
        "apikey": API_KEY,
        "category": category,
        "lang": "ko",
        "country": "kr",
        "max": COLLECT_LIMIT,
        "from": start_at.isoformat(),
        "to": end_at.isoformat(),
    }

    try:
        response = requests.get(
            URL,
            params=params,
            timeout=15
        )
    except requests.RequestException:
        print("네트워크 연결 오류")
        results.append({"category": label, "status": "실패"})
        continue

    print(f"HTTP 상태 코드: {response.status_code}")

    if response.status_code != 200:
        print("API 요청 실패")
        results.append({"category": label, "status": "실패"})
        continue

    data = response.json()
    articles = data.get("articles", [])

    print(f"전체 검색 결과: {data.get('totalArticles')}")
    print(f"실제 수집 기사 수: {len(articles)}")

    sources = set()
    missing_ids = 0
    missing_source_ids = 0
    invalid_dates = 0
    truncated_count = 0
    missing_content = 0

    # 6. 기사별 데이터 검사
    for idx, article in enumerate(articles, start=1):

        article_id = article.get("id")
        source = article.get("source") or {}
        source_id = source.get("id")
        source_name = source.get("name")
        published_at = article.get("publishedAt")
        content = article.get("content") or ""

        # 기사 ID 검사
        if not article_id:
            missing_ids += 1

        # 언론사 ID 검사
        if not source_id:
            missing_source_ids += 1

        if source_id or source_name:
            sources.add(source_id or source_name)

        # 날짜 범위 검사
        try:
            published_dt = datetime.fromisoformat(
                published_at.replace("Z", "+00:00")
            )

            if not start_at <= published_dt < end_at:
                invalid_dates += 1

            published_kst = published_dt.astimezone(KST)

        except (ValueError, TypeError, AttributeError):
            invalid_dates += 1
            published_kst = "날짜 오류"

        # 본문 상태 검사
        is_truncated = bool(
            re.search(r"\[\d+\s+chars\]\s*$", content)
        )

        if is_truncated:
            truncated_count += 1

        if not content.strip():
            missing_content += 1

        # 카테고리 간 중복 확인
        identity = article_id or article.get("url")

        if identity:
            article_categories[identity].add(category)

        print(f"\n[뉴스 {idx}]")
        print(f"기사 ID: {article_id}")
        print(f"카테고리: {label}")
        print(f"제목: {article.get('title')}")
        print(f"언론사 ID: {source_id}")
        print(f"언론사: {source_name}")
        print(f"발행일(KST): {published_kst}")
        print(f"본문 길이: {len(content)}자")
        print(f"본문 잘림: {is_truncated}")
        print(f"URL: {article.get('url')}")

    results.append({
        "category": label,
        "status": "성공",
        "article_count": len(articles),
        "source_count": len(sources),
        "missing_ids": missing_ids,
        "missing_source_ids": missing_source_ids,
        "invalid_dates": invalid_dates,
        "truncated_count": truncated_count,
        "missing_content": missing_content,
    })


# 7. 카테고리별 최종 결과 출력
print("\n" + "=" * 70)
print("최종 테스트 결과")
print("=" * 70)

for result in results:
    print(f"\n카테고리: {result['category']}")
    print(f"상태: {result['status']}")

    if result["status"] == "성공":
        print(f"수집 기사: {result['article_count']}개")
        print(f"고유 언론사: {result['source_count']}곳")
        print(f"기사 ID 누락: {result['missing_ids']}개")
        print(f"언론사 ID 누락: {result['missing_source_ids']}개")
        print(f"날짜 범위 오류: {result['invalid_dates']}개")
        print(f"본문 잘림: {result['truncated_count']}개")
        print(f"본문 누락: {result['missing_content']}개")


# 8. 카테고리 간 중복 기사 확인
duplicates = {
    identity: categories
    for identity, categories in article_categories.items()
    if len(categories) > 1
}

print("\n" + "=" * 70)
print("카테고리 간 중복 기사 검사")
print("=" * 70)

print(f"중복 기사 수: {len(duplicates)}개")

for identity, categories in duplicates.items():
    labels = [
        CATEGORIES[category]
        for category in sorted(categories)
    ]

    print(f"기사 ID 또는 URL: {identity}")
    print(f"수집 카테고리: {', '.join(labels)}")

print("\n테스트 종료")
