"""뉴스 추천, 예약 브리핑과 검증을 연결하는 Streamlit 진입점."""

import atexit
import hashlib
import json
import os
import platform
import subprocess
import sys
import tempfile
from collections import Counter
from datetime import datetime, time, timedelta
from functools import partial
from pathlib import Path
from time import monotonic, sleep
from typing import cast

import requests
import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError

# Cloud Secrets를 A의 환경변수 설정이 import되기 전에 읽는다.
if sys.platform == "linux":
    try:
        st.secrets.get("STREAMLIT_CLOUD_OLLAMA")
    except StreamlitSecretNotFoundError as error:
        if error.error_id != "no-secrets-found":
            raise RuntimeError("Streamlit Secrets 설정을 읽을 수 없습니다.") from None

PROJECT_ROOT = Path(__file__).resolve().parents[1]
# B의 패키지들은 기존 절대 import 이름(core, schemas, services)으로 로드한다.
for directory in (PROJECT_ROOT, PROJECT_ROOT / "wooseok"):
    path = str(directory)
    if path not in sys.path:
        sys.path.insert(0, path)

from taegu.app import FREQUENCY_LABELS, KST, TITLE
from taegu.core import config
from taegu.core.config import CATEGORY_LABELS, NewsCategory
from taegu.core.scheduler import BriefingScheduler
from taegu.core.storage import BriefingStore
from taegu.recommendation.embedding import NewsEmbeddingError
from taegu.recommendation.pipeline import recommend_categories
from taegu.schemas.news import News

from schemas.news import News as BNews
from schemas.verification import NewsVerificationResult
from services.news_service import get_or_verify_news
from services.store import MemoryStore

OLLAMA_RELEASE = "v0.40.21"
OLLAMA_SHA256 = {
    "amd64": "cd138f8e33433ad7d5c227859e7dc04f6333e69fb1ad1729da5d972602064d7b",
    "arm64": "3c1ea88ea926ff2996ded5d2062a4fca3cccde198b2b3997603b10d121a8be67",
}
OLLAMA_API = "http://localhost:11434/api"

PAGES = ("뉴스 브리핑", "사용자 설정", "알림", "보관함", "개발자 모드")
VERDICTS = {
    "supported": ("근거로 확인", "green"),
    "contradicted": ("근거와 불일치", "red"),
    "unverified": ("확인 불가", "orange"),
}

EDITORIAL_STYLE = """
<style>
[data-testid="stAppViewContainer"] {
    --brief-ink: light-dark(#24211D, #F5F2E9);
    --brief-accent: light-dark(#8C2929, #E5A19A);
    --brief-rule: light-dark(#D6D3D1, #45423D);
    background-color: light-dark(#FAF8F2, #151514);
}
[data-testid="stMainBlockContainer"] {
    max-width: 86rem;
    padding-top: 3.75rem;
    padding-bottom: 4rem;
}
.st-key-masthead {
    border-top: 4px solid var(--brief-accent, #8C2929);
    border-bottom: 1px solid var(--brief-rule, currentColor);
    padding: .65rem 0 1rem;
    margin-bottom: .75rem;
}
.st-key-masthead h1 {
    font-size: clamp(2.4rem, 6vw, 5rem);
    line-height: 1;
    letter-spacing: -.055em;
}
.st-key-masthead h1, [data-testid="stMain"] h2, [data-testid="stMain"] h3,
[class*="st-key-headline_"] [data-testid="stText"] {
    font-family: Georgia, "Noto Serif KR", "Batang", serif;
    color: var(--brief-ink, currentColor);
}
[class*="st-key-headline_"] [data-testid="stText"] {
    font-size: 1.2rem;
    line-height: 1.4;
    font-weight: 700;
}
.st-key-top_story [class*="st-key-headline_"] [data-testid="stText"],
.st-key-headline_detail [data-testid="stText"] {
    font-size: clamp(1.75rem, 3.8vw, 3.1rem);
    line-height: 1.2;
}
.st-key-body [data-testid="stText"] { line-height: 1.8; }
</style>
"""


def _run_ollama_command(stage: str, command: list[str], timeout: int) -> None:
    try:
        subprocess.run(
            command, check=True, timeout=timeout, stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    except subprocess.TimeoutExpired:
        raise NewsEmbeddingError(f"Ollama {stage} 시간 초과 ({timeout}초)") from None
    except subprocess.CalledProcessError as error:
        raise NewsEmbeddingError(
            f"Ollama {stage} 실패 ({command[0]} 종료 코드 {error.returncode})"
        ) from None
    except OSError as error:
        raise NewsEmbeddingError(
            f"Ollama {stage} 실패 ({command[0]} 실행 오류 {error.errno})"
        ) from None


def _install_ollama(cache: Path, install: Path) -> None:
    arch = {"x86_64": "amd64", "aarch64": "arm64"}.get(platform.machine())
    if arch is None:
        raise NewsEmbeddingError("Ollama 설치 실패 (지원하지 않는 Linux 아키텍처)")
    release_url = f"https://github.com/ollama/ollama/releases/download/{OLLAMA_RELEASE}"
    filename = f"ollama-linux-{arch}.tar.zst"
    with tempfile.TemporaryDirectory(dir=cache) as staging:
        archive = Path(staging) / filename
        extracted = Path(staging) / "install"
        extracted.mkdir()
        _run_ollama_command(
            "설치 파일 다운로드",
            ["curl", "--fail", "--silent", "--location", "--output",
             str(archive), f"{release_url}/{filename}"],
            timeout=300,
        )
        with archive.open("rb") as source:
            checksum = hashlib.file_digest(source, "sha256").hexdigest()
        if checksum != OLLAMA_SHA256[arch]:
            raise NewsEmbeddingError("Ollama 설치 실패 (SHA-256 불일치)")
        _run_ollama_command(
            "설치 파일 압축 해제",
            ["tar", "--zstd", "-xf", str(archive), "-C", str(extracted)],
            timeout=180,
        )
        if not (extracted / "bin" / "ollama").is_file():
            raise NewsEmbeddingError("Ollama 설치 실패 (실행 파일 누락)")
        extracted.replace(install)


def _ollama_models(session: requests.Session) -> set[str] | None:
    try:
        response = session.get(f"{OLLAMA_API}/tags", timeout=2)
        response.raise_for_status()
        return {model["name"] for model in response.json()["models"]}
    except (requests.RequestException, ValueError, KeyError, TypeError):
        return None


def _stop_ollama(process: subprocess.Popen) -> None:
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)


def _start_ollama(binary: Path, models_dir: Path, session: requests.Session) -> set[str]:
    env = os.environ.copy()
    for key in ("GNEWS_API_KEY", "OPENAI_API_KEY", "TAVILY_API_KEY"):
        env.pop(key, None)
    env.update(
        OLLAMA_HOST="127.0.0.1:11434",
        OLLAMA_MODELS=str(models_dir),
        OLLAMA_NO_CLOUD="1",
    )
    try:
        process = subprocess.Popen(
            [str(binary), "serve"], env=env, stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    except OSError as error:
        raise NewsEmbeddingError(f"Ollama 서버 시작 실패 (실행 오류 {error.errno})") from None

    deadline = monotonic() + 35
    while monotonic() < deadline:
        if (status := process.poll()) is not None:
            raise NewsEmbeddingError(f"Ollama 서버 시작 실패 (종료 코드 {status})")
        if (models := _ollama_models(session)) is not None:
            atexit.register(_stop_ollama, process)
            return models
        sleep(0.5)
    _stop_ollama(process)
    raise NewsEmbeddingError("Ollama 서버 준비 시간 초과 (35초)")


def _load_ollama_model(session: requests.Session) -> None:
    # 빈 입력은 임베딩 생성 없이 모델을 로드한다.
    try:
        response = session.post(
            config.OLLAMA_EMBED_URL,
            json={
                "model": config.EMBEDDING_MODEL,
                "input": [],
                "options": {"num_ctx": config.EMBEDDING_NUM_CTX},
                "truncate": True,
            },
            timeout=config.EMBEDDING_TIMEOUT,
            allow_redirects=False,
        )
    except requests.Timeout:
        raise NewsEmbeddingError("Ollama 모델 로딩 시간 초과") from None
    except requests.RequestException:
        raise NewsEmbeddingError("Ollama 모델 로딩 요청 중 연결 오류") from None
    if response.status_code != 200:
        try:
            payload = response.json()
        except ValueError:
            payload = None
        detail = payload.get("error") if isinstance(payload, dict) else None
        reason = ""
        if isinstance(detail, str):
            message = detail.lower()
            if any(phrase in message for phrase in (
                "out of memory", "not enough memory", "more system memory",
            )):
                reason = ", 메모리 부족"
        raise NewsEmbeddingError(f"Ollama 모델 로딩 실패 (HTTP {response.status_code}{reason})")


def _ensure_cloud_ollama() -> None:
    """첫 Cloud 브리핑에서 Ollama를 준비하고 이후에는 로컬 서버를 재사용한다."""
    if sys.platform != "linux" or os.getenv("STREAMLIT_CLOUD_OLLAMA") != "1":
        return

    import fcntl

    cache = Path.home() / ".cache" / "daily-brief-ollama"
    install = cache / OLLAMA_RELEASE
    binary = install / "bin" / "ollama"
    try:
        cache.mkdir(parents=True, exist_ok=True)
        with (cache / "bootstrap.lock").open("a") as lock, requests.Session() as session:
            # rerun 또는 다른 프로세스에서 설치와 실행이 겹치지 않도록 한다.
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise NewsEmbeddingError("Ollama 초기화가 이미 실행 중입니다") from None
            session.trust_env = False
            models = _ollama_models(session)
            if models is None:
                if not binary.is_file():
                    _install_ollama(cache, install)
                models = _start_ollama(binary, cache / "models", session)
                started_server = True
            else:
                started_server = False
            missing_model = config.EMBEDDING_MODEL not in models
            if missing_model:
                _run_ollama_command(
                    "모델 다운로드",
                    ["curl", "--noproxy", "*", "--fail", "--silent",
                     "--header", "Content-Type: application/json", "--data",
                     json.dumps({"model": config.EMBEDDING_MODEL, "stream": False}),
                     f"{OLLAMA_API}/pull"],
                    timeout=900,
                )
                if config.EMBEDDING_MODEL not in (_ollama_models(session) or set()):
                    raise NewsEmbeddingError("Ollama 모델 다운로드 실패 (모델 목록에 없음)")
            if started_server or missing_model:
                _load_ollama_model(session)
    except OSError as error:
        raise NewsEmbeddingError(f"Ollama 초기화 파일 접근 실패 (오류 {error.errno})") from None


def recommend_and_store(
    categories: list[str | NewsCategory],
    start_at: datetime,
    end_at: datetime,
    *,
    store: MemoryStore,
) -> list[News]:
    """추천 기사를 B 저장소에 연결하고 A의 브리핑 결과를 반환한다."""
    _ensure_cloud_ollama()
    articles = recommend_categories(categories, start_at, end_at)
    converted = [
        BNews.model_validate(article.model_dump(mode="json"))
        for article in articles
    ]
    for news in converted:
        store.save_news(news)
    return articles


@st.cache_resource(
    show_spinner=False, on_release=lambda resources: resources[1].shutdown()
)
def _services() -> tuple[BriefingStore, BriefingScheduler, MemoryStore]:
    briefings = BriefingStore()
    news = MemoryStore()
    runner = partial(recommend_and_store, store=news)
    scheduler = BriefingScheduler(briefings, runner)
    scheduler.start()
    return briefings, scheduler, news


def _open_detail(news_id: str) -> None:
    st.session_state["news_id"] = news_id
    st.session_state["page"] = "detail"


def _close_detail() -> None:
    st.session_state.pop("page", None)
    st.session_state.pop("news_id", None)


def _render_settings(scheduler: BriefingScheduler) -> None:
    next_run = scheduler.get_next_run_time()
    tomorrow = datetime.now(KST).date() + timedelta(days=1)
    with st.form("briefing_schedule"):
        categories = st.multiselect(
            "뉴스 카테고리",
            list(CATEGORY_LABELS),
            format_func=CATEGORY_LABELS.__getitem__,
            key="briefing_categories",
        )
        date_column, time_column = st.columns(2)
        first_date = date_column.date_input(
            "최초 실행 날짜 (KST)",
            value=next_run.date() if next_run else tomorrow,
            key="briefing_date",
        )
        first_time = time_column.time_input(
            "최초 실행 시간 (KST)",
            value=next_run.time() if next_run else time(9),
            step=timedelta(minutes=1),
            key="briefing_time",
        )
        frequency = st.selectbox(
            "반복 주기",
            list(FREQUENCY_LABELS),
            format_func=FREQUENCY_LABELS.__getitem__,
            key="briefing_frequency",
        )
        submitted = st.form_submit_button("예약 등록·변경", type="primary")

    if submitted:
        if first_date is None or first_time is None:
            st.error("최초 실행 날짜와 시간을 선택하세요.")
        else:
            first_at = datetime.combine(first_date, first_time, tzinfo=KST)
            try:
                scheduler.schedule(categories, first_at, frequency)
            except ValueError as error:
                st.error(str(error))
            else:
                st.success("브리핑 예약을 저장했습니다.")

    next_run = scheduler.get_next_run_time()
    if next_run is None:
        st.info("등록된 브리핑 예약이 없습니다.")
    else:
        st.metric("다음 브리핑 · KST", f"{next_run:%Y-%m-%d %H:%M}")
    st.button("예약 취소", on_click=scheduler.cancel, disabled=next_run is None)


def _render_briefings(
    store: BriefingStore, scheduler: BriefingScheduler
) -> None:
    briefings = store.list_briefings()
    latest = briefings[0] if briefings else None
    recent_at = cast(datetime, latest["scheduled_at"]) if latest else None
    recent_articles = cast(list[News], latest["articles"]) if latest else []
    next_at = scheduler.get_next_run_time()
    recent, articles, alerts, upcoming = st.columns(4)
    recent.metric("최근 브리핑 · KST", _short_time(recent_at))
    articles.metric("최근 추천 기사", len(recent_articles))
    alerts.metric("읽지 않은 알림", store.unread_count())
    upcoming.metric("다음 브리핑 · KST", _short_time(next_at))
    st.divider()
    if not briefings:
        st.info("저장된 뉴스 브리핑이 없습니다.")
        return

    current, history = st.tabs(("최근 브리핑", "이전 브리핑"))
    with current:
        _render_issue(briefings[0], front_page=True)
    with history:
        if len(briefings) == 1:
            st.info("이전 브리핑이 없습니다.")
        for briefing in briefings[1:]:
            _render_issue(briefing, front_page=False)


def _short_time(value: datetime | None) -> str:
    return f"{value.astimezone(KST):%m.%d %H:%M}" if value else "—"


def _article_metadata(news: News | BNews) -> str:
    published_at = news.published_at.astimezone(KST)
    return f"{news.source} · {published_at:%Y-%m-%d %H:%M} KST"


def _render_article(news: News, scheduled_at: datetime) -> None:
    key = f"{scheduled_at.isoformat()}_{news.category.value}_{news.news_id}"
    with st.container(key=f"headline_{key}"):
        st.text(news.title)
    st.text(_article_metadata(news))
    preview = " ".join(news.content.split())
    st.text(preview[:180] + ("…" if len(preview) > 180 else ""))
    with st.expander("기사 본문"):
        st.text(news.content)
    original, detail = st.columns(2)
    original.link_button("원문 보기", news.url)
    detail.button(
        "상세 보기", key=f"briefing_{key}", on_click=_open_detail,
        args=(news.news_id,),
    )


def _render_issue(
    briefing: dict[str, datetime | list[News] | bool], *, front_page: bool
) -> None:
    scheduled_at = cast(datetime, briefing["scheduled_at"])
    articles = cast(list[News], briefing["articles"])
    st.subheader(f"{scheduled_at.astimezone(KST):%Y-%m-%d %H:%M} KST")
    if not articles:
        st.info("이 브리핑에는 추천 기사가 없습니다.")
        return
    if front_page:
        lead = articles[0]
        with st.container(key="top_story"):
            label = CATEGORY_LABELS[lead.category]
            st.badge(f"TOP STORY · {label}", color="red")
            _render_article(lead, scheduled_at)
        articles = articles[1:]

    groups: dict[NewsCategory, list[News]] = {}
    for news in articles:
        groups.setdefault(news.category, []).append(news)
    for category, group in groups.items():
        st.divider()
        st.markdown(f"#### {CATEGORY_LABELS[category]}")
        if len(group) == 1:
            _render_article(group[0], scheduled_at)
        else:
            for start in range(0, len(group), 2):
                for column, news in zip(st.columns(2), group[start:start + 2]):
                    with column:
                        _render_article(news, scheduled_at)


def _render_insights(result: NewsVerificationResult | None) -> None:
    st.divider()
    st.subheader("검증 인사이트")
    if result is None:
        st.info("저장된 검증 결과가 없습니다. 검증 결과 보기 버튼을 눌러 주세요.")
        return

    claims = result.claim_results
    counts = Counter(claim.status for claim in claims)
    total, *metrics = st.columns(4)
    total.metric("전체 추출 주장", len(claims))
    for column, (status, (label, _)) in zip(metrics, VERDICTS.items()):
        column.metric(label, counts[status])
    if not claims:
        st.info("검증할 주장이 없습니다.")
        return

    st.markdown("#### 판정 분포")
    for status, (label, _) in VERDICTS.items():
        count = counts[status]
        st.progress(count / len(claims), text=f"{label} · {count}건")

    for number, claim in enumerate(claims, start=1):
        st.divider()
        st.markdown(f"#### 주장 {number:02d}")
        st.text(claim.claim)
        label, color = VERDICTS[claim.status]
        st.badge(label, color=color)
        if claim.status == "contradicted":
            st.caption("제공된 근거와 이 주장이 상충한다는 뜻이며, 뉴스 전체가 허위라는 뜻은 아닙니다.")
        st.text(claim.reason)
        if claim.evidences:
            with st.expander(f"근거 자료 {len(claim.evidences)}건"):
                for index, evidence in enumerate(claim.evidences, start=1):
                    st.text(evidence.title)
                    st.text(evidence.source)
                    st.text(evidence.quote)
                    st.link_button(
                        "근거 원문 보기", evidence.url,
                        key=f"evidence_{claim.claim_id}_{index}",
                    )


def _render_detail(store: MemoryStore, news_id: str) -> None:
    news = store.get_news(news_id)
    if news is None:
        st.warning("뉴스를 찾을 수 없습니다.")
        return
    article, actions = st.columns([3, 1], gap="large")
    with article:
        category = NewsCategory(news.category.value)
        st.badge(CATEGORY_LABELS[category], color="gray")
        with st.container(key="headline_detail"):
            st.text(news.title)
        st.text(_article_metadata(news))
        st.divider()
        with st.container(key="body"):
            st.text(news.content)
    with actions:
        st.link_button("원문 기사 보기", news.url, width="stretch")
        if st.button("보관함에 저장", key=f"save_{news_id}", width="stretch"):
            if store.save_bookmark(news_id):
                st.success("보관함에 저장했습니다.")
            else:
                st.info("이미 보관함에 저장된 뉴스입니다.")
        result = store.get_result(news_id)
        if result is None and st.button(
            "검증 결과 보기", key=f"verify_{news_id}", type="primary",
            width="stretch",
        ):
            try:
                with st.spinner("기사의 주장과 근거를 검증하고 있습니다."):
                    result = get_or_verify_news(news_id, store)
            except Exception:
                st.error("검증에 실패했습니다. 잠시 후 다시 시도해 주세요.")
    _render_insights(result)


def _render_archive(store: MemoryStore) -> None:
    articles = store.list_bookmarks()
    if not articles:
        st.info("저장한 뉴스가 없습니다.")
    for news in articles:
        text, action = st.columns([4, 1])
        with text:
            category = NewsCategory(news.category.value)
            st.badge(CATEGORY_LABELS[category], color="gray")
            with st.container(key=f"headline_archive_{news.news_id}"):
                st.text(news.title)
            st.text(_article_metadata(news))
        action.button(
            "상세 보기", key=f"archive_{news.news_id}",
            on_click=_open_detail, args=(news.news_id,),
        )
        st.divider()


def _render_notifications(store: BriefingStore) -> None:
    st.metric("읽지 않은 알림", store.unread_count())
    notifications = store.list_unread()
    if not notifications:
        st.info("읽지 않은 알림이 없습니다.")
    for notification in notifications:
        scheduled_at = cast(datetime, notification["scheduled_at"])
        reserved_at = scheduled_at.astimezone(KST)
        message, action = st.columns([4, 1])
        with message:
            st.markdown("**브리핑 완료**")
            st.text(f"예약 시각 {reserved_at:%Y-%m-%d %H:%M} KST")
        with action:
            st.button(
                "읽음 처리",
                key=f"read_briefing_{scheduled_at.isoformat()}",
                on_click=store.mark_read,
                args=(scheduled_at,),
            )
        st.divider()


def _render_developer_mode() -> None:
    model, dimensions, context, threshold = st.columns(4)
    model.metric("임베딩 모델명", config.EMBEDDING_MODEL)
    dimensions.metric("임베딩 차원", config.EMBEDDING_DIMENSION)
    context.metric("num_ctx", config.EMBEDDING_NUM_CTX)
    threshold.metric("군집화 유사도 임계값", config.SIMILARITY_THRESHOLD)
    settings = {
        "보도량 가중치": config.ARTICLE_COUNT_WEIGHT,
        "언론사 다양성 가중치": config.SOURCE_COUNT_WEIGHT,
        "최신성 가중치": config.RECENCY_WEIGHT,
        "카테고리별 최대 수집 기사 수": config.DEFAULT_COLLECT_LIMIT,
        "카테고리별 최대 추천 기사 수": config.DEFAULT_TOP_K,
    }
    st.table(
        [
            {"설정 항목": label, "값": str(value)}
            for label, value in settings.items()
        ],
        hide_index=True,
    )
    st.info("군집화 및 추천 성능 평가 결과는 이 화면에 연동되어 있지 않습니다.")


def main() -> None:
    st.set_page_config(page_title=f"THE DAILY BRIEF · {TITLE}", layout="wide")
    st.html(EDITORIAL_STYLE)
    with st.container(key="masthead"):
        st.caption(f"{datetime.now(KST):%Y-%m-%d} · KST")
        st.title("THE DAILY BRIEF")
        st.text(TITLE)
    page = st.sidebar.radio(
        "메뉴", PAGES, key="integration_menu", on_change=_close_detail
    )
    briefings, scheduler, news = _services()

    # 사이드바 선택은 B의 기사 상세 상태와 분리한다.
    if st.session_state.get("page") == "detail":
        st.button(f"{page}으로 돌아가기", on_click=_close_detail)
        _render_detail(news, st.session_state["news_id"])
        return

    st.header(page)
    if page == "뉴스 브리핑":
        _render_briefings(briefings, scheduler)
    elif page == "사용자 설정":
        _render_settings(scheduler)
    elif page == "알림":
        _render_notifications(briefings)
    elif page == "보관함":
        _render_archive(news)
    else:
        _render_developer_mode()


if __name__ == "__main__":
    main()
