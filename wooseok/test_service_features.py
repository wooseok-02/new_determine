import unittest
from unittest.mock import patch

from test_nodes import NEWS, CLAIM_RESULT
from schemas.verification import NewsVerificationResult


class ServiceTests(unittest.TestCase):
    def setUp(self):
        from services.store import MemoryStore
        self.store = MemoryStore()
        self.store.save_news(NEWS)
        self.result = NewsVerificationResult(
            news_id=NEWS.news_id, title=NEWS.title,
            claim_results=[CLAIM_RESULT],
        )

    def test_result_saved_and_reused_without_graph_call(self):
        from services.news_service import get_or_verify_news
        with patch("services.news_service.get_news_graph") as graph:
            graph.return_value.invoke.return_value = {"news_result": self.result}
            self.assertEqual(get_or_verify_news(NEWS.news_id, self.store), self.result)
            self.assertEqual(get_or_verify_news(NEWS.news_id, self.store), self.result)
            graph.return_value.invoke.assert_called_once()
        self.assertEqual(self.store.get_result(NEWS.news_id), self.result)
        stored_claim = self.store.get_result(NEWS.news_id).claim_results[0]
        self.assertEqual(stored_claim.status, CLAIM_RESULT.status)
        self.assertEqual(stored_claim.reason, CLAIM_RESULT.reason)
        self.assertEqual(stored_claim.evidences[0].quote, CLAIM_RESULT.evidences[0].quote)
        self.assertEqual(stored_claim.evidences[0].title, CLAIM_RESULT.evidences[0].title)
        self.assertEqual(stored_claim.evidences[0].source, CLAIM_RESULT.evidences[0].source)
        self.assertEqual(stored_claim.evidences[0].url, CLAIM_RESULT.evidences[0].url)
        self.assertEqual(self.store.get_result("missing"), None)

    def test_result_and_news_ids_must_match(self):
        with self.assertRaises(ValueError):
            self.store.save_result("wrong", self.result)
        with self.assertRaises(KeyError):
            self.store.save_result("missing", self.result.model_copy(update={"news_id": "missing"}))

    def test_bookmarks_are_unique_and_reopen_saved_result(self):
        self.store.save_result(NEWS.news_id, self.result)
        self.assertTrue(self.store.save_bookmark(NEWS.news_id))
        self.assertFalse(self.store.save_bookmark(NEWS.news_id))
        self.assertEqual(self.store.list_bookmarks(), [NEWS])
        self.assertEqual(self.store.get_result(self.store.list_bookmarks()[0].news_id), self.result)
        with self.assertRaises(KeyError):
            self.store.save_bookmark("missing")

    def test_unknown_news_is_not_verified(self):
        from services.news_service import get_or_verify_news
        with patch("services.news_service.get_news_graph") as graph:
            with self.assertRaises(KeyError):
                get_or_verify_news("missing", self.store)
            graph.assert_not_called()

    def test_claim_error_reason_does_not_expose_exception_details(self):
        from services.verification.news_graph import verify_claim_node
        from test_nodes import CLAIM
        with patch("services.verification.news_graph.get_claim_graph") as graph:
            graph.return_value.invoke.side_effect = RuntimeError("sensitive-token")
            result = verify_claim_node({"claim": CLAIM})["claim_results"][0]
        self.assertEqual(result.status, "unverified")
        self.assertNotIn("sensitive-token", result.reason)


if __name__ == "__main__":
    unittest.main()
