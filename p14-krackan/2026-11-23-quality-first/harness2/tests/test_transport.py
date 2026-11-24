import io
import json
import os
import sys
import tempfile
import threading
from pathlib import Path
import unittest
import urllib.error
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import harness


def event(delta=None, finish=None):
    return {"id": "chatcmpl-test", "choices": [{"index": 0, "delta": delta or {}, "finish_reason": finish}]}


def sse(*events):
    return io.BytesIO("".join("data: " + (obj if isinstance(obj, str) else json.dumps(obj)) + "\n\n"
                              for obj in events).encode())


class TransportTests(unittest.TestCase):
    def run_model(self, responses, **settings):
        config = dict(harness.DEFAULTS, **settings)
        scenario = dict(turns=["test"], fixtures=[], _base=[])
        control = {"fallback": False}
        with patch.object(harness, "post_json", side_effect=responses) as post:
            result = harness.run_scenario(config, "test", scenario, 1, "system", control)
        return result, [call.args[1] for call in post.call_args_list], control

    def test_incomplete_and_error_streams_keep_diagnostics(self):
        for extra in ((), ("[DONE]",), ({"error": {"message": "unavailable"}},), ("{broken",)):
            with self.subTest(extra=extra):
                result, _, _ = self.run_model([sse(event({"content": "partial response"}), *extra)])
                self.assertEqual(result["outcome"], "error")
                call = result["calls"][0]
                self.assertEqual(call["partial_message"]["content"], "partial response")
                self.assertEqual(call["usage_source"], "estimated")
                self.assertGreaterEqual(result["completion_tokens"], 2)
        result, _, _ = self.run_model([sse("{broken")])
        self.assertEqual(result["calls"][0]["usage_source"], "missing")

    def test_sse_multiline_and_terminal_choice(self):
        data = b'data: {"choices": [\ndata: {"delta":{"content":"answer"},"finish_reason":"stop"}]}\r\n\r\n'
        result, _, _ = self.run_model([io.BytesIO(data)])
        self.assertEqual(result["finals"], ["answer"])

    def test_split_tags_and_batched_reasoning_trigger_control(self):
        result, requests, _ = self.run_model([
            sse(event({"content": "<th"}), event({"content": "ink>one two three four five six"}),
                event({"content": "</thi"}), event({"content": "nk>answer"}, "stop")),
            io.BytesIO(b'{"success": true}'),
        ], reasoning_cap=5)
        self.assertEqual(result["finals"], ["answer"])
        self.assertTrue(result["calls"][0]["cap_fired"])
        self.assertEqual(requests[1]["action"], "reasoning_end")
        self.assertTrue(requests[0]["reasoning_control"])

    def test_length_empty_counts_only_visible_text(self):
        for stream in (True, False):
            message = {"content": "<thinking>unfinished"}
            response = sse(event(message, "length")) if stream else io.BytesIO(json.dumps(
                {"choices": [{"message": message, "finish_reason": "length"}]}).encode())
            result, _, _ = self.run_model([response], stream=stream)
            self.assertEqual(result["outcome"], "length-empty")
            self.assertEqual(result["content_tokens"], 0)
            self.assertGreater(result["reasoning_tokens"], 0)

    def test_measured_zero_is_preserved_and_decode_rate_is_separate(self):
        response = sse(event({"content": "answer"}, "stop"),
                       {"choices": [], "usage": {"completion_tokens": 0},
                        "timings": {"predicted_n": 42, "predicted_per_second": 125.0}})
        result, _, _ = self.run_model([response])
        call = result["calls"][0]
        self.assertEqual(call["usage_source"], "measured")
        self.assertEqual(call["completion_tokens"], 0)
        self.assertIsNone(call["tok_s"])
        self.assertEqual(call["decode_tok_s"], 125.0)

    def test_nonstream_override_uses_fallback(self):
        response = b'{"choices":[{"message":{"content":"done"},"finish_reason":"stop"}]}'
        result, requests, _ = self.run_model([io.BytesIO(response)], reasoning_cap=20,
                                              answer_reserve=10, extra_body={"stream": False, "reasoning_control": True})
        self.assertEqual(result["outcome"], "completed")
        self.assertNotIn("reasoning_control", requests[0])
        self.assertEqual(requests[0]["max_tokens"], 30)

    def test_explicit_control_requires_effective_streaming(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "cells.json"
            path.write_text(json.dumps({"cells": {"test": {"cap_mode": "control", "reasoning_cap": 5,
                                                           "extra_body": {"stream": False}}}}))
            with self.assertRaisesRegex(SystemExit, "control requires streaming"):
                harness.load_cells(path)

    def test_auto_retries_unsupported_arming_only(self):
        detail = b'{"error":{"message":"unknown field reasoning_control"}}'
        rejection = urllib.error.HTTPError("mock", 400, "", {"Content-Length": str(len(detail))}, io.BytesIO(detail))
        result, reqs, ctl = self.run_model([rejection, sse(event({"content": "done"}, "stop"))],
                                           reasoning_cap=8, answer_reserve=10)
        self.assertEqual(result["outcome"], "completed")
        self.assertTrue(reqs[0]["reasoning_control"])
        self.assertNotIn("reasoning_control", reqs[1])
        self.assertEqual(reqs[1]["max_tokens"], 18)
        self.assertTrue(ctl["fallback"])

    def test_transient_control_failure_does_not_poison_next_call(self):
        call = {"index": 0, "function": {"name": "terminal", "arguments": '{"command":"echo okay"}'}}
        error = urllib.error.HTTPError("mock", 503, "", {}, io.BytesIO())
        result, reqs, ctl = self.run_model([sse(event({"reasoning_content": "one two three"}),
                                                event({"tool_calls": [call]}, "tool_calls")),
                                            error, sse(event({"content": "done"}, "stop"))], reasoning_cap=3)
        self.assertEqual(result["outcome"], "completed")
        self.assertFalse(result["calls"][0]["control_ok"])
        self.assertTrue(reqs[2]["reasoning_control"])
        self.assertFalse(ctl["fallback"])

    def test_wall_deadline_covers_connect_bodies_and_control(self):
        for mode in ("connect", "stream", "nonstream", "control"):
            with self.subTest(mode=mode):
                release = threading.Event()
                blocked = threading.Event()

                def stall():
                    blocked.set()
                    release.wait(2)

                class Body(io.BytesIO):
                    def __iter__(self):
                        yield from sse(event({"content": "partial"}))
                        stall()

                    def read(self, *args):
                        stall()
                        return b'{"choices":[{"message":{"content":"late"},"finish_reason":"stop"}]}'

                def post(url, *_):
                    if mode == "connect" or url.endswith("/control"):
                        stall()
                        return io.BytesIO(b'{"success":true}')
                    if mode == "control":
                        return sse(event({"reasoning_content": "one two three"}), event({"content": "late"}, "stop"))
                    return Body()

                config = dict(harness.DEFAULTS, scenario_budget_s=.15, http_timeout_s=20,
                              stream=mode != "nonstream", reasoning_cap=3 if mode == "control" else None)
                try:
                    with patch.object(harness, "post_json", side_effect=post):
                        result = harness.run_scenario(config, "test", dict(turns=["test"], fixtures=[], _base=[]),
                                                      1, "system", {"fallback": False})
                    self.assertTrue(blocked.is_set())
                    self.assertEqual(result["outcome"], "timeout")
                    self.assertIn("scenario budget", result["outcome_detail"])
                    self.assertLess(result["wall_s"], .9)
                    self.assertGreater(result["gen_wall_s"], .1)
                    if mode in ("stream", "control"):
                        self.assertGreater(result["completion_tokens"], 0)
                finally:
                    release.set()

    def test_http_idle_remains_distinct(self):
        result, _, _ = self.run_model([TimeoutError("idle")], http_timeout_s=.1, scenario_budget_s=4)
        self.assertEqual(result["outcome"], "timeout")
        self.assertIn("http timeout", result["outcome_detail"])

    def test_malformed_object_history_is_safe_and_raw_values_survive(self):
        values = [None, "{not json", "[]", "42", "null"]
        for malformed in values:
            with self.subTest(malformed=malformed):
                call = {"id": "bad", "function": {"name": "terminal", "arguments": malformed}}
                original = None if malformed is None else call
                first = {"choices": [{"message": {"tool_calls": [original]}, "finish_reason": "tool_calls"}]}
                last = {"choices": [{"message": {"content": "recovered"}, "finish_reason": "stop"}]}
                result, reqs, _ = self.run_model([io.BytesIO(json.dumps(obj).encode()) for obj in (first, last)],
                                                 stream=False, args_as_object=True)
                self.assertEqual(result["outcome"], "completed")
                self.assertEqual(result["malformed"], 1)
                self.assertEqual(result["transcript"][1]["tool_calls"], [original])
                sent, error = reqs[1]["messages"][-2:]
                self.assertEqual(sent["tool_calls"][0]["function"]["arguments"], {})
                self.assertEqual(sent["tool_calls"][0]["id"], error["tool_call_id"])
                self.assertEqual(json.loads(error["content"])["exit_code"], 2)
