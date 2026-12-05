import unittest
from pathlib import Path
from uuid import uuid4
from unittest.mock import Mock

from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, LLMResult

from evaluation.dataset import EvalCase, load_cases
from evaluation.metrics import classification_metrics, citation_metrics, estimate_cost, aggregate_metrics
from evaluation.runner import UsageCollector, run_case
from evaluation.compare import compare_reports
from test_nodes import CLAIM_RESULT, EVIDENCES


DATASET = Path(__file__).parent / "evaluation" / "data" / "fever_dev_30.jsonl"


class DatasetTests(unittest.TestCase):
    def test_balanced_source_labeled_sample(self):
        cases = load_cases(DATASET)
        self.assertEqual(len(cases), 30)
        self.assertEqual(len({case.id for case in cases}), 30)
        for label in ("supported", "contradicted", "unverified"):
            self.assertEqual(sum(case.label == label for case in cases), 10)
        self.assertTrue(all(case.gold_pages for case in cases if case.label != "unverified"))


class MetricsTests(unittest.TestCase):
    def test_macro_f1_uses_all_three_classes_and_counts_failures(self):
        rows = [
            {"gold": "supported", "predicted": "supported"},
            {"gold": "contradicted", "predicted": "unverified"},
            {"gold": "unverified", "predicted": None},
        ]
        result = classification_metrics(rows)
        self.assertAlmostEqual(result["accuracy"], 1 / 3)
        self.assertAlmostEqual(result["macro_f1"], (1 + 0 + 0) / 3)
        self.assertEqual(result["errors"], 1)

    def test_citation_checks_quote_source_and_reference_page(self):
        valid = citation_metrics(CLAIM_RESULT, EVIDENCES, ["Python_History"])
        self.assertEqual(valid["citations"], 1)
        self.assertEqual(valid["exact_matches"], 1)
        self.assertEqual(valid["gold_page_matches"], 0)
        bad_quote = CLAIM_RESULT.model_copy(deep=True)
        bad_quote.evidences[0].quote = "not in evidence"
        invalid = citation_metrics(bad_quote, EVIDENCES, [])
        self.assertEqual(invalid["exact_matches"], 0)

    def test_cost_estimate_is_explicitly_paygo_equivalent(self):
        cost = estimate_cost("gpt-5-mini", 1_000_000, 1_000_000, 2)
        self.assertAlmostEqual(cost["openai_usd"], 2.25)
        self.assertAlmostEqual(cost["tavily_paygo_usd"], 0.016)
        self.assertAlmostEqual(cost["total_paygo_usd"], 2.266)
        self.assertIsNone(estimate_cost("unknown-model", None, None, 2)["total_paygo_usd"])

    def test_aggregate_keeps_missing_predictions_and_citation_denominator(self):
        rows = [
            {"gold": "supported", "predicted": "supported", "elapsed_seconds": 2.0,
             "citations": 2, "exact_matches": 1, "gold_page_matches": 1,
             "tavily_searches": 2, "input_tokens": 100, "output_tokens": 20,
             "estimated_cost": {"total_paygo_usd": 0.016065}},
            {"gold": "unverified", "predicted": None, "elapsed_seconds": 4.0,
             "citations": 0, "exact_matches": 0, "gold_page_matches": 0,
             "tavily_searches": 0, "input_tokens": None, "output_tokens": None,
             "estimated_cost": {"total_paygo_usd": None}},
        ]
        summary = aggregate_metrics(rows)
        self.assertEqual(summary["classification"]["n"], 2)
        self.assertEqual(summary["citation_exact_rate"], 0.5)
        self.assertEqual(summary["elapsed_seconds_total"], 6.0)
        self.assertEqual(summary["elapsed_seconds_p50"], 3.0)
        self.assertEqual(summary["elapsed_seconds_p95"], 4.0)
        self.assertEqual(summary["tavily_searches_total"], 2)
        self.assertEqual(summary["priced_cases"], 1)


class RunnerTests(unittest.TestCase):
    def test_usage_collector_counts_tokens_from_llm_response(self):
        collector = UsageCollector()
        response = LLMResult(generations=[[ChatGeneration(message=AIMessage(
            content="", usage_metadata={"input_tokens": 12, "output_tokens": 3, "total_tokens": 15}
        ))]])
        collector.on_llm_end(response, run_id=uuid4())
        self.assertEqual((collector.input_tokens, collector.output_tokens), (12, 3))

    def test_run_case_counts_searches_and_hides_error_details(self):
        case = EvalCase("one", "claim", "supported", ())
        client = Mock()
        graph = Mock()
        graph.invoke.side_effect = lambda state, config: (
            client.search("one"),
            {"claim_result": CLAIM_RESULT, "evidences": EVIDENCES, "raw_results": []},
        )[1]
        row = run_case(case, graph=graph, search_client=client, model="gpt-5-mini")
        self.assertEqual(row["predicted"], "supported")
        self.assertEqual(row["tavily_searches"], 1)
        graph.invoke.side_effect = RuntimeError("sensitive-token")
        failed = run_case(case, graph=graph, search_client=client, model="gpt-5-mini")
        self.assertIsNone(failed["predicted"])
        self.assertEqual(failed["error_type"], "RuntimeError")
        self.assertNotIn("sensitive-token", str(failed))


class ComparisonTests(unittest.TestCase):
    def test_paired_comparison_reports_gain_and_regression(self):
        def row(id, gold, predicted):
            return {"id": id, "gold": gold, "predicted": predicted,
                    "elapsed_seconds": 1.0, "citations": 0, "exact_matches": 0,
                    "gold_page_matches": 0, "tavily_searches": 0,
                    "input_tokens": None, "output_tokens": None,
                    "estimated_cost": {"total_paygo_usd": None}}
        baseline = {"rows": [row("a", "supported", "unverified"),
                             row("b", "contradicted", "contradicted")]}
        candidate = {"rows": [row("a", "supported", "supported"),
                              row("b", "contradicted", "unverified")]}
        result = compare_reports(baseline, candidate)
        self.assertEqual(result["gains"], ["a"])
        self.assertEqual(result["regressions"], ["b"])
        with self.assertRaises(ValueError):
            compare_reports(baseline, {"rows": candidate["rows"][:1]})



if __name__ == "__main__":
    unittest.main()
