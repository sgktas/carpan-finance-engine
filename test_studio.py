import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from engine import report
from studio import CHECKS, JEV, OPENAI, plan, post

REQUEST = "Yalnızca para birimi uyuşmayanları göster"
ENV = {"OPENAI_API_KEY": "synthetic-a", "TYPESAFE_API_KEY": "synthetic-b",
       "OPENAI_MODEL": "test-model"}


def response(selected="currency_mismatch"):
    return {"status": "completed", "output": [{"type": "message", "content": [
        {"type": "output_text", "text": json.dumps({"filter": selected})}]}]}


def review():
    return {"model": "test", "answers": {
        k: {"type": "choice", "choice": "accept", "confidence": .95,
            "probabilities": {"accept": .9, "review": .08, "insufficient_context": .02}}
        for k in CHECKS}}


@patch.dict(os.environ, ENV, clear=True)
class StudioTests(unittest.TestCase):
    def test_pipeline(self):
        send = Mock(side_effect=[response(), review()])
        view = plan(REQUEST, send)
        first, second = [c.args for c in send.call_args_list]
        self.assertEqual(first[:3], (OPENAI, "/v1/responses", ENV["OPENAI_API_KEY"]))
        self.assertEqual(second[:3], (JEV, "/v1/systemone", ENV["TYPESAFE_API_KEY"]))
        self.assertIs(first[3]["store"], False)
        self.assertEqual(first[3]["input"], REQUEST)
        self.assertEqual(set(second[3]["state"]), {"request", "filter", "meaning"})
        self.assertEqual(second[3]["state"]["filter"], "currency_mismatch")
        self.assertEqual(set(second[3]["questions"]), {"intent", "scope"})
        examples = Path(__file__).parent / "examples"
        with tempfile.TemporaryDirectory() as tmp:
            stats = report(examples / "bank.csv", examples / "invoices.csv",
                           Path(tmp) / "out.xlsx", view)
            self.assertEqual(stats["displayed_bank_rows"], 1)
            self.assertEqual(stats["review"], 6)

    def test_missing_key_prevents_calls(self):
        del os.environ["TYPESAFE_API_KEY"]
        send = Mock()
        with self.assertRaises(ValueError):
            plan(REQUEST, send)
        send.assert_not_called()

    def test_bad_plan_skips_jev(self):
        for data in [None, {}, response("unsupported"), response("other"),
                     dict(response(), status="incomplete")]:
            send = Mock(return_value=data)
            with self.assertRaises(ValueError):
                plan(REQUEST, send)
            self.assertEqual(send.call_count, 1)

    def test_both_questions_required(self):
        result = review()
        del result["answers"]["scope"]
        with self.assertRaises(ValueError):
            plan(REQUEST, Mock(side_effect=[response(), result]))

    def test_jev_never_overrides_rejection(self):
        for change in [{"choice": "review"}, {"choice": "insufficient_context"},
                       {"confidence": .84}, {"confidence": True}, {"confidence": float("nan")},
                       {"probabilities": {"accept": .8, "review": .1, "insufficient_context": .1}},
                       {"probabilities": {"accept": .99, "review": .1, "insufficient_context": .1}}]:
            data = review()
            data["answers"]["intent"].update(change)
            with self.assertRaises(ValueError):
                plan(REQUEST, Mock(side_effect=[response(), data]))

    @patch("studio.HTTPSConnection")
    def test_timeout_redacted(self, connection):
        connection.return_value.request.side_effect = TimeoutError("synthetic-a")
        with self.assertRaises(ValueError) as error:
            post(OPENAI, "/v1/responses", ENV["OPENAI_API_KEY"], {})
        self.assertNotIn("synthetic-a", str(error.exception))
        connection.return_value.close.assert_called_once()

    @patch("studio.HTTPSConnection")
    def test_no_redirect(self, connection):
        connection.return_value.getresponse.return_value.status = 307
        with self.assertRaises(ValueError):
            post(JEV, "/v1/systemone", ENV["TYPESAFE_API_KEY"], {})
        connection.return_value.request.assert_called_once()
