"""Streamlit news list, detail, verification insights, and archive."""

from schemas.news import NewsCategory
from schemas.verification import NewsVerificationResult
from services.news_service import get_or_verify_news
from services.store import MemoryStore, get_store


STATUS_LABELS = {
    "supported": "근거로 확인",
    "contradicted": "근거와 불일치",
    "unverified": "확인 불가",
}


def _open_detail(st, news_id: str) -> None:
    st.session_state["news_id"] = news_id
    st.session_state["page"] = "detail"
    st.rerun()


def render_news_list(st, store: MemoryStore) -> None:
    st.header("뉴스 목록")
    articles = store.list_news()
    if not articles:
        st.info("표시할 뉴스가 없습니다. 뉴스를 불러와 주세요.")
        return
    for news in articles:
        st.subheader(news.title)
        st.caption(f"{news.category.value} · {news.source} · {news.published_at:%Y-%m-%d %H:%M %Z}")
        if st.button(f"상세 보기: {news.news_id}", key=f"list_{news.news_id}"):
            _open_detail(st, news.news_id)


def render_insights(st, result: NewsVerificationResult | None) -> None:
    st.header("검증 인사이트")
    if result is None:
        st.info("저장된 검증 결과가 없습니다. 검증 결과 보기 버튼을 눌러 주세요.")
        return
    if not result.claim_results:
        st.info("검증할 주장이 없습니다.")
        return
    for claim in result.claim_results:
        st.subheader(claim.claim)
        label = STATUS_LABELS[claim.status]
        if claim.status == "supported":
            st.success(label)
        elif claim.status == "contradicted":
            st.error(label)
            st.caption("제공된 근거와 이 주장이 상충한다는 뜻이며, 뉴스 전체가 허위라는 뜻은 아닙니다.")
        else:
            st.warning(label)
        st.write(claim.reason)
        for index, evidence in enumerate(claim.evidences, start=1):
            st.write(f"근거 {index}: {evidence.title}")
            st.caption(evidence.source)
            st.write(evidence.quote)
            st.link_button("근거 원문 보기", evidence.url, key=f"evidence_{claim.claim_id}_{index}")


def render_news_detail(st, store: MemoryStore, news_id: str) -> None:
    news = store.get_news(news_id)
    if news is None:
        st.warning("뉴스를 찾을 수 없습니다.")
        return
    st.title(news.title)
    st.caption(f"카테고리: {news.category.value}")
    st.caption(f"언론사: {news.source}")
    st.caption(f"발행 시간: {news.published_at:%Y-%m-%d %H:%M %Z}")
    st.write(news.content)
    st.link_button("원문 기사 보기", news.url)
    if st.button("보관함에 저장", key=f"save_{news_id}"):
        if store.save_bookmark(news_id):
            st.success("보관함에 저장했습니다.")
        else:
            st.info("이미 보관함에 저장된 뉴스입니다.")
    result = store.get_result(news_id)
    if result is None and st.button("검증 결과 보기", key=f"verify_{news_id}"):
        try:
            result = get_or_verify_news(news_id, store)
        except Exception:
            st.error("검증에 실패했습니다. 잠시 후 다시 시도해 주세요.")
    render_insights(st, result)


def render_archive(st, store: MemoryStore) -> None:
    st.header("뉴스 보관함")
    articles = store.list_bookmarks()
    if not articles:
        st.info("저장한 뉴스가 없습니다.")
        return
    for news in articles:
        st.subheader(news.title)
        st.caption(news.source)
        if st.button(f"보관함에서 보기: {news.news_id}", key=f"archive_{news.news_id}"):
            _open_detail(st, news.news_id)


def main() -> None:
    import streamlit as st
    from services.news_feed import collect_recent_news

    store = get_store()
    st.sidebar.title("AI 뉴스 서비스")
    if st.sidebar.button("뉴스 목록"):
        st.session_state["page"] = "list"
    if st.sidebar.button("보관함"):
        st.session_state["page"] = "archive"

    page = st.session_state.get("page", "list")
    if page == "archive":
        render_archive(st, store)
    elif page == "detail":
        render_news_detail(st, store, st.session_state.get("news_id", ""))
    else:
        category = st.selectbox("관심 카테고리", [item.value for item in NewsCategory])
        if st.button("뉴스 불러오기"):
            try:
                count = collect_recent_news(category, store)
                st.success(f"뉴스 {count}건을 불러왔습니다.")
            except Exception:
                st.error("뉴스를 불러오지 못했습니다. 잠시 후 다시 시도해 주세요.")
        render_news_list(st, store)


if __name__ == "__main__":
    main()
