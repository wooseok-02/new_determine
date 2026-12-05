"""뉴스 추천, 예약 브리핑과 검증을 연결하는 Streamlit 진입점."""

import sys
from datetime import datetime, time, timedelta
from functools import partial
from pathlib import Path
from typing import cast

import streamlit as st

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
from taegu.recommendation.pipeline import recommend_categories
from taegu.schemas.news import News

from schemas.news import News as BNews
from services.store import MemoryStore
from wooseok.app import render_archive, render_news_detail

PAGES = ("뉴스 브리핑", "사용자 설정", "알림", "보관함", "개발자 모드")


def recommend_and_store(
    categories: list[str | NewsCategory],
    start_at: datetime,
    end_at: datetime,
    *,
    store: MemoryStore,
) -> list[News]:
    """추천 기사를 B 저장소에 연결하고 A의 브리핑 결과를 반환한다."""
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
        st.write(f"다음 브리핑 {next_run:%Y-%m-%d %H:%M} KST")
    st.button("예약 취소", on_click=scheduler.cancel, disabled=next_run is None)


def _render_briefings(store: BriefingStore) -> None:
    briefings = store.list_briefings()
    if not briefings:
        st.info("저장된 뉴스 브리핑이 없습니다.")
    for briefing in briefings:
        scheduled_at = cast(datetime, briefing["scheduled_at"])
        articles = cast(list[News], briefing["articles"])
        with st.container(border=True):
            reserved_at = scheduled_at.astimezone(KST)
            st.subheader(f"{reserved_at:%Y-%m-%d %H:%M} KST 브리핑")
            if not articles:
                st.info("이 브리핑에는 추천 기사가 없습니다.")
                continue

            groups: dict[NewsCategory, list[News]] = {}
            for news in articles:
                groups.setdefault(news.category, []).append(news)

            for category, group in groups.items():
                st.markdown(f"#### {CATEGORY_LABELS[category]}")
                for news in group:
                    published_at = news.published_at.astimezone(KST)
                    timestamp = f"{published_at:%Y-%m-%d %H:%M} KST"
                    st.text(news.title)
                    st.text(f"{news.source} · {timestamp}")
                    with st.expander("기사 본문", expanded=False):
                        st.text(news.content)
                    st.link_button("원문 보기", news.url)
                    st.button(
                        "상세 보기",
                        key=(
                            f"briefing_{scheduled_at.isoformat()}_"
                            f"{category.value}_{news.news_id}"
                        ),
                        on_click=_open_detail,
                        args=(news.news_id,),
                    )


def _render_notifications(store: BriefingStore) -> None:
    st.metric("읽지 않은 알림", store.unread_count())
    notifications = store.list_unread()
    if not notifications:
        st.info("읽지 않은 알림이 없습니다.")
    for notification in notifications:
        scheduled_at = cast(datetime, notification["scheduled_at"])
        reserved_at = scheduled_at.astimezone(KST)
        with st.container(border=True):
            st.write(f"브리핑 완료 · 예약 {reserved_at:%Y-%m-%d %H:%M} KST")
            st.button(
                "읽음 처리",
                key=f"read_briefing_{scheduled_at.isoformat()}",
                on_click=store.mark_read,
                args=(scheduled_at,),
            )


def _render_developer_mode() -> None:
    settings = {
        "임베딩 모델명": config.EMBEDDING_MODEL,
        "임베딩 차원": config.EMBEDDING_DIMENSION,
        "num_ctx": config.EMBEDDING_NUM_CTX,
        "군집화 유사도 임계값": config.SIMILARITY_THRESHOLD,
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
    st.info("군집화 및 추천 성능은 미평가 상태입니다.")


def main() -> None:
    st.set_page_config(page_title=TITLE)
    st.title(TITLE)
    page = st.sidebar.radio(
        "메뉴", PAGES, key="integration_menu", on_change=_close_detail
    )
    briefings, scheduler, news = _services()

    # 사이드바 선택은 B의 기사 상세 상태와 분리한다.
    if st.session_state.get("page") == "detail":
        st.button(f"{page}으로 돌아가기", on_click=_close_detail)
        render_news_detail(st, news, st.session_state["news_id"])
        return
    if page == "보관함":
        render_archive(st, news)
        return

    st.header(page)
    if page == "뉴스 브리핑":
        _render_briefings(briefings)
    elif page == "사용자 설정":
        _render_settings(scheduler)
    elif page == "알림":
        _render_notifications(briefings)
    else:
        _render_developer_mode()


if __name__ == "__main__":
    main()
