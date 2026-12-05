import math
import time

import requests


MODEL = "bge-m3:567m"
NUM_CTX = 8192
OLLAMA_URL = "http://localhost:11434/api/embed"


def cosine_similarity(a, b):
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))

    return dot / (norm_a * norm_b)


def main():
    texts = [
        "삼성전자 신규 AI 반도체 공개",
        "삼성, 차세대 인공지능 반도체 발표",
        "삼성전자 반도체 공장 증설 결정",
        "한국은행 기준금리 동결",
    ]

    start = time.perf_counter()

    response = requests.post(
        OLLAMA_URL,
        json={
            "model": MODEL,
            "input": texts,
            "options": {
                "num_ctx": NUM_CTX,
            },
            "truncate": False,
        },
        timeout=120,
    )

    response.raise_for_status()
    embeddings = response.json()["embeddings"]

    elapsed = time.perf_counter() - start

    print("=== 모델 실행 결과 ===")
    print(f"모델: {MODEL}")
    print(f"num_ctx 요청값: {NUM_CTX}")
    print(f"입력 텍스트 수: {len(texts)}")
    print(f"생성 벡터 수: {len(embeddings)}")
    print(f"임베딩 차원: {len(embeddings[0])}")
    print(f"실행 시간: {elapsed:.3f}초")

    print("\n=== 입력 텍스트 ===")

    for i, text in enumerate(texts):
        print(f"{i + 1}. {text}")

    print("\n=== 코사인 유사도 행렬 ===")

    for a in embeddings:
        scores = [
            cosine_similarity(a, b)
            for b in embeddings
        ]

        print(" ".join(f"{s:8.4f}" for s in scores))


if __name__ == "__main__":
    main()
