"""The spending cap, reply cache and call log, through the real SDK and a local server. No cost."""

from __future__ import annotations

import json
import subprocess
import sys
import unittest
from typing import Any, Dict, List
from unittest import mock

from reviewer import model
from reviewer.model import (
    CAP_RUPEES, CallLogError, ModelCallError, ModelClient, SpendingCapReached, build_request,
    cost_rupees, most_it_could_cost,
)
from tests.fake_api import FakeApi, message
from tests.fixtures import PROJECT, temporary_folder

SCHEMA = {"type": "object", "properties": {}, "additionalProperties": False}
ERROR = {"type": "error", "error": {"type": "x", "message": "x"}}
# 1,000 tokens in at $0.10 and 200 out at $0.50 per million, at 100 rupees to the dollar.
ONE_CALL = 0.02


class CostTest(unittest.TestCase):
    def test_known_prices(self) -> None:
        million = 1_000_000
        cases = {  # usage: rupees, worked out from the price page
            "short": ({"input_tokens": 100_000, "output_tokens": million}, 1.0 + 50.0),
            "one token over costs more for everything":
                ({"input_tokens": 100_001, "output_tokens": million}, 5.00005 + 250.0),
            "cached tokens count towards the length":
                ({"input_tokens": 1, "cache_read_input_tokens": 100_000, "output_tokens": 0},
                 0.00005 + 0.5),
            "cache writes": ({"cache_creation_input_tokens": 50_000,
                              "cache_creation": {"ephemeral_5m_input_tokens": 50_000}}, 0.625),
            "cache writes of unknown length": ({"cache_creation_input_tokens": 50_000}, 1.0),
            "nothing": ({}, 0.0),
        }
        for name, (usage, rupees) in cases.items():
            with self.subTest(name):
                self.assertAlmostEqual(cost_rupees(usage), rupees, places=9)

    def test_the_upper_limit_covers_the_longest_reply_and_every_retry(self) -> None:
        request = {"max_tokens": 1000, "text": "é" * 1000}
        once = cost_rupees({"input_tokens": 2000, "output_tokens": 1000})
        self.assertGreater(most_it_could_cost(request), 3 * once)


class ModelClientTest(unittest.TestCase):
    def setUp(self) -> None:
        self.folder = temporary_folder(self)
        self.answers: List[Any] = []
        self.api = FakeApi(self, lambda _: self.answers.pop(0) if self.answers else (200, message("{}")))

    def client(self, **options: Any) -> ModelClient:
        return ModelClient(self.folder, self.api.client, **options)

    def ask(self, client: ModelClient, user: str = "hello", run: int = 1) -> model.Reply:
        return client.ask("system", user, SCHEMA, run, "label-text")

    def log(self) -> List[Dict[str, Any]]:
        return [json.loads(line) for line in (self.folder / "log.jsonl").read_text().splitlines()]

    def test_a_call_is_sent_once_logged_and_priced(self) -> None:
        with self.client() as client:
            reply = self.ask(client)
            self.assertEqual((reply.text, reply.stop_reason, reply.from_cache),
                             ("{}", "end_turn", False))
            self.assertAlmostEqual(client.spent_rupees, ONE_CALL)
        request = self.api.requests[0]
        self.assertEqual(request["model"], "claude-haiku-5-5")
        self.assertEqual(request["output_config"],
                         {"effort": "medium", "format": {"type": "json_schema", "schema": SCHEMA}})
        self.assertNotIn("temperature", request)
        self.assertNotIn("label-text", json.dumps(request))
        start, end = self.log()
        self.assertEqual((start["event"], end["event"], end["rupees"]), ("start", "end", ONE_CALL))
        self.assertGreater(start["most_rupees"], end["rupees"])
        self.assertEqual(end["usage"]["input_tokens"], 1000)

    def test_a_saved_reply_is_free_but_another_run_is_a_new_question(self) -> None:
        with self.client() as client:
            self.ask(client)
        with self.client() as client:  # a new process would do the same
            self.assertTrue(self.ask(client).from_cache)
            self.assertFalse(self.ask(client, run=2).from_cache)
            self.assertFalse(self.ask(client, user="other").from_cache)
            self.assertAlmostEqual(client.spent_rupees, 3 * ONE_CALL)
        self.assertEqual(len(self.api.requests), 3)

    def test_at_the_cap_nothing_is_sent_and_saved_replies_still_work(self) -> None:
        with self.client() as client:
            self.ask(client)
        with self.client(cap_rupees=1.0) as client:
            with self.assertRaises(SpendingCapReached):
                self.ask(client, user="other")
            self.assertTrue(self.ask(client).from_cache)
            self.assertAlmostEqual(client.spent_rupees, ONE_CALL)
        self.assertEqual(len(self.api.requests), 1)

    def test_calls_under_way_count_towards_the_cap(self) -> None:
        most = most_it_could_cost(build_request("system", "inner", SCHEMA))

        def while_waiting(_: Any) -> Any:
            with self.assertRaises(SpendingCapReached):
                self.ask(client, user="inner")
            return 200, message("{}")
        api = FakeApi(self, while_waiting)
        with ModelClient(self.folder, api.client, cap_rupees=1.5 * most) as client:
            self.ask(client, user="outer")
        self.assertEqual(len(api.requests), 1)

    def test_the_cap_cannot_be_raised_or_switched_off(self) -> None:
        self.assertEqual(CAP_RUPEES, 2000.0)
        for cap in (2000.01, 0, -1, float("inf"), float("nan")):
            with self.subTest(cap), self.assertRaises(ValueError):
                self.client(cap_rupees=cap)

    def test_retries_are_counted_as_if_they_were_billed(self) -> None:
        self.answers = [(429, ERROR), (200, message("{}"))]
        with self.client() as client:
            self.assertAlmostEqual(self.ask(client).rupees, 2 * ONE_CALL)
        self.assertEqual((len(self.api.requests), self.log()[-1]["attempts"]), (2, 2))

    def test_a_refused_request_costs_nothing(self) -> None:
        self.answers = [(400, ERROR)]
        with self.client() as client:
            with self.assertRaisesRegex(ModelCallError, "BadRequestError"):
                self.ask(client)
            self.assertEqual(client.spent_rupees, 0)

    def test_a_lost_answer_counts_at_its_full_possible_cost(self) -> None:
        self.answers = [(0, None)] * 3
        with self.client() as client:
            with self.assertRaisesRegex(ModelCallError, "APIConnectionError"):
                self.ask(client)
            spent = client.spent_rupees
        self.assertAlmostEqual(spent, self.log()[0]["most_rupees"], places=5)

    def test_a_crash_during_a_call_keeps_it_at_its_full_possible_cost(self) -> None:
        def crash(**_: Any) -> None:
            raise KeyboardInterrupt
        api = mock.Mock()
        api.messages.with_raw_response.create = crash
        with self.assertRaises(KeyboardInterrupt), ModelClient(self.folder, api) as client:
            self.ask(client)
        with self.client() as client:
            self.assertAlmostEqual(client.spent_rupees, self.log()[0]["most_rupees"], places=5)
            self.assertFalse(self.ask(client).from_cache)

    def test_a_half_written_last_line_is_dropped_and_other_damage_is_refused(self) -> None:
        with self.client() as client:
            self.ask(client)
        path = self.folder / "log.jsonl"
        whole = path.read_bytes()
        path.write_bytes(whole + b'{"event": "sta')
        with self.client() as client:
            self.assertAlmostEqual(client.spent_rupees, ONE_CALL)
        self.assertEqual(path.read_bytes(), whole)
        path.write_bytes(b"not json\n" + whole)
        with self.assertRaises(CallLogError), self.client():
            pass
        path.write_bytes(whole)
        with self.client():  # the refusal above let go of the folder
            pass

    def test_two_processes_cannot_spend_from_one_log(self) -> None:
        code = ("import sys; from pathlib import Path; from reviewer.model import ModelClient\n"
                "with ModelClient(Path(sys.argv[1]), api=object()): pass")
        command = [sys.executable, "-c", code, str(self.folder)]
        with self.client():
            done = subprocess.run(command, cwd=PROJECT, capture_output=True, text=True, timeout=60)
            self.assertIn("another process is making calls", done.stderr)
        self.assertEqual(subprocess.run(command, cwd=PROJECT, timeout=60).returncode, 0)

    def test_missing_credentials_are_noticed_before_anything_is_logged(self) -> None:
        nobody = mock.Mock(api_key=None, auth_token=None, credentials=None)
        with mock.patch("reviewer.model.anthropic.Anthropic", return_value=nobody):
            with self.assertRaisesRegex(ModelCallError, "no Anthropic credentials"):
                ModelClient(self.folder).__enter__()
        self.assertEqual(list(self.folder.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
