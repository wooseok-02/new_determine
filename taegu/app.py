"""AI 맞춤형 뉴스 브리핑 Streamlit 진입점."""

from datetime import datetime, time, timedelta
from typing import cast
from zoneinfo import ZoneInfo

import streamlit as st

from taegu.core.config import (
    ARTICLE_COUNT_WEIGHT,
    CATEGORY_LABELS,
    DEFAULT_COLLECT_LIMIT,
    DEFAULT_TOP_K,
    EMBEDDING_DIMENSION,
    EMBEDDING_MODEL,
    EMBEDDING_NUM_CTX,
    RECENCY_WEIGHT,
    SIMILARITY_THRESHOLD,
    SOURCE_COUNT_WEIGHT,
    NewsCategory,
)
from taegu.core.scheduler import BriefingScheduler
from taegu.core.storage import BriefingStore
from taegu.recommendation.pipeline import recommend_categories
from taegu.schemas.news import News

TITLE = "AI 맞춤형 뉴스 브리핑"
PAGES = ("뉴스 브리핑", "사용자 설정", "알림", "개발자 모드")
KST = ZoneInfo("Asia/Seoul")
FREQUENCY_LABELS = {
    "daily": "매일",
    "weekly": "매주",
    "biweekly": "2주마다",
    "monthly": "매월",
}


@st.cache_resource(
    show_spinner=False, on_release=lambda resources: resources[1].shutdown()
)
def _services() -> tuple[BriefingStore, BriefingScheduler]:
    """같은 Streamlit 프로세스에서 서비스 객체를 재사용한다."""
    store = BriefingStore()
    scheduler = BriefingScheduler(store, recommend_categories)
    scheduler.start()
    return store, scheduler


def main() -> None:
    st.set_page_config(page_title=TITLE)
    st.title(TITLE)
    page = st.sidebar.radio("메뉴", PAGES)
    st.header(page)
    store, scheduler = _services()

    if page == "사용자 설정":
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
        st.button(
            "예약 취소", on_click=scheduler.cancel, disabled=next_run is None
        )
    elif page == "뉴스 브리핑":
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
    elif page == "알림":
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
    else:
        settings = {
            "임베딩 모델명": EMBEDDING_MODEL,
            "임베딩 차원": EMBEDDING_DIMENSION,
            "num_ctx": EMBEDDING_NUM_CTX,
            "군집화 유사도 임계값": SIMILARITY_THRESHOLD,
            "보도량 가중치": ARTICLE_COUNT_WEIGHT,
            "언론사 다양성 가중치": SOURCE_COUNT_WEIGHT,
            "최신성 가중치": RECENCY_WEIGHT,
            "카테고리별 최대 수집 기사 수": DEFAULT_COLLECT_LIMIT,
            "카테고리별 최대 추천 기사 수": DEFAULT_TOP_K,
        }
        st.table(
            [
                {"설정 항목": label, "값": str(value)}
                for label, value in settings.items()
            ],
            hide_index=True,
        )
        st.info("군집화 및 추천 성능은 미평가 상태입니다.")


if __name__ == "__main__":
    main()
