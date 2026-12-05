import unittest
from unittest.mock import patch
from test_nodes import NEWS, CLAIM_RESULT
from schemas.verification import NewsVerificationResult
from services.store import MemoryStore


class FakeStreamlit:
    def __init__(self, clicked=()):
        self.events = []
        self.clicked = set(clicked)
        self.session_state = {}

    def __getattr__(self, name):
        def call(*args, **kwargs):
            self.events.append((name, args, kwargs))
            if name == "button":
                return args[0] in self.clicked
            if name == "rerun":
                return None
        return call

    def has(self, name, text):
        return any(event == name and text in str(args) for event, args, _ in self.events)


class UiTests(unittest.TestCase):
    def setUp(self):
        self.store = MemoryStore()
        self.store.save_news(NEWS)
        self.result = NewsVerificationResult(news_id=NEWS.news_id, title=NEWS.title,
                                             claim_results=[CLAIM_RESULT])

    def test_detail_displays_article_and_original_link(self):
        from app import render_news_detail
        ui = FakeStreamlit()
        render_news_detail(ui, self.store, NEWS.news_id)
        for value in (NEWS.title, NEWS.content, NEWS.category.value, NEWS.source):
            self.assertTrue(any(value in str(args) for _, args, _ in ui.events), value)
        self.assertTrue(ui.has("link_button", NEWS.url))
        self.assertFalse(ui.has("subheader", CLAIM_RESULT.claim))

    def test_missing_article_and_empty_archive(self):
        from app import render_news_detail, render_archive
        ui = FakeStreamlit()
        render_news_detail(ui, self.store, "missing")
        render_archive(ui, self.store)
        self.assertTrue(ui.has("warning", "찾을 수"))
        self.assertTrue(ui.has("info", "저장한 뉴스가 없습니다"))

    def test_insights_show_claim_reason_and_each_citation(self):
        from app import render_insights
        ui = FakeStreamlit()
        render_insights(ui, self.result)
        for value in (CLAIM_RESULT.claim, CLAIM_RESULT.reason,
                      CLAIM_RESULT.evidences[0].quote,
                      CLAIM_RESULT.evidences[0].title,
                      CLAIM_RESULT.evidences[0].source):
            self.assertTrue(any(value in str(args) for _, args, _ in ui.events), value)
        self.assertTrue(ui.has("link_button", CLAIM_RESULT.evidences[0].url))

    def test_all_statuses_and_empty_states(self):
        from app import render_insights
        ui = FakeStreamlit()
        statuses = ["supported", "contradicted", "unverified"]
        result = self.result.model_copy(update={"claim_results": [
            CLAIM_RESULT.model_copy(update={"status": status, "reason": status, "evidences": []})
            for status in statuses
        ]})
        render_insights(ui, result)
        for label in ("근거로 확인", "근거와 불일치", "확인 불가"):
            self.assertTrue(any(label in str(args) for _, args, _ in ui.events))
        self.assertTrue(ui.has("caption", "뉴스 전체"))
        render_insights(ui, None)
        render_insights(ui, self.result.model_copy(update={"claim_results": []}))
        self.assertTrue(ui.has("info", "저장된 검증 결과가 없습니다"))
        self.assertTrue(ui.has("info", "검증할 주장이 없습니다"))

    def test_multiple_evidences_and_unverified_reason(self):
        from app import render_insights
        first = CLAIM_RESULT.evidences[0]
        second = first.model_copy(update={"evidence_id": "E002", "title": "다른 자료",
                                          "source": "second.example", "quote": "추가 인용",
                                          "url": "https://second.example/source"})
        supported = CLAIM_RESULT.model_copy(update={"evidences": [first, second]})
        unknown = CLAIM_RESULT.model_copy(update={"claim_id": "C002", "status": "unverified",
                                                  "reason": "시스템 오류로 확인할 수 없습니다.", "evidences": []})
        ui = FakeStreamlit()
        render_insights(ui, self.result.model_copy(update={"claim_results": [supported, unknown]}))
        self.assertTrue(ui.has("link_button", first.url))
        self.assertTrue(ui.has("link_button", second.url))
        self.assertTrue(ui.has("write", "시스템 오류로 확인할 수 없습니다."))

    def test_list_to_detail_and_archive_to_detail(self):
        from app import render_news_list, render_archive
        ui = FakeStreamlit(clicked=(f"상세 보기: {NEWS.news_id}",))
        render_news_list(ui, self.store)
        self.assertEqual(ui.session_state["news_id"], NEWS.news_id)
        self.assertEqual(ui.session_state["page"], "detail")
        self.store.save_bookmark(NEWS.news_id)
        ui = FakeStreamlit(clicked=(f"보관함에서 보기: {NEWS.news_id}",))
        render_archive(ui, self.store)
        self.assertEqual(ui.session_state["news_id"], NEWS.news_id)
        self.assertEqual(ui.session_state["page"], "detail")

    def test_saved_article_reopens_existing_insights_without_llm(self):
        from app import render_news_detail, render_archive
        first = FakeStreamlit(clicked=("보관함에 저장", "검증 결과 보기"))
        with patch("services.news_service.get_news_graph") as graph:
            graph.return_value.invoke.return_value = {"news_result": self.result}
            render_news_detail(first, self.store, NEWS.news_id)
            archive = FakeStreamlit(clicked=(f"보관함에서 보기: {NEWS.news_id}",))
            render_archive(archive, self.store)
            reopened = FakeStreamlit()
            render_news_detail(reopened, self.store, archive.session_state["news_id"])
            graph.return_value.invoke.assert_called_once()
        self.assertTrue(reopened.has("subheader", CLAIM_RESULT.claim))
        self.assertTrue(reopened.has("link_button", CLAIM_RESULT.evidences[0].url))

    def test_verification_error_does_not_expose_exception_details(self):
        from app import render_news_detail
        ui = FakeStreamlit(clicked=("검증 결과 보기",))
        with patch("app.get_or_verify_news", side_effect=RuntimeError("sensitive-token")):
            render_news_detail(ui, self.store, NEWS.news_id)
        self.assertTrue(ui.has("error", "검증에 실패했습니다"))
        self.assertFalse(any("sensitive-token" in str(args) for _, args, _ in ui.events))


if __name__ == "__main__":
    unittest.main()
