import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import aggregate
import harness
from integrity import fingerprint, key_path
import judge
import packets


def row(cell, scenario="diag", seed=1, outcome="completed", content="answer", **fields):
    return dict(cell=cell, label=cell, model="fixture-model", scenario=scenario, seed=seed, outcome=outcome,
                transcript=[{"role": "assistant", "content": content}], calls=[], denied=0, malformed=0,
                tool_calls=0, leaked_text_calls=0, wall_s=1, completion_tokens=5, reasoning_tokens=2,
                steps=1, checks={"frac": 1}, **fields)


def score(total):
    result = {}
    for dim, maximum in judge.DIMS.items():
        result[dim] = min(total, maximum)
        total -= result[dim]
    return dict(result, total=sum(result.values()))


def cli(module, *args):
    with patch.object(sys, "argv", [module.__name__, *map(str, args)]), contextlib.redirect_stdout(io.StringIO()):
        module.main()


class ScoringTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.results = self.root / "results.jsonl"
        self.packets = self.root / "judge"

    def build(self, rows=None, seed=42, fraction=0, *extra):
        if rows is not None:
            self.results.write_text("".join(json.dumps(r) + "\n" for r in rows))
        cli(packets, "build", "--results", self.results, "--out", self.packets,
            "--seed", seed, "--retest-fraction", fraction, *extra)
        return json.loads(key_path(self.packets).read_text())

    def judge_run(self, *extra):
        with patch.object(judge, "load_backends", return_value={"test": {}}):
            cli(judge, "run", "--judge", "test", "--packets", self.packets, *extra)

    def test_rebuilt_packets_invalidate_main_and_retest_scores(self):
        original = self.build([row("alpha"), row("beta"), row("gamma")], 42, .9)
        for retest in (False, True):
            key = json.loads(key_path(self.packets, retest).read_text())
            with patch.object(judge, "call_backend", return_value=json.dumps({"runs": {code: score(7) for code in key}})):
                self.judge_run(*(["--retest"] if retest else []))
            self.assertEqual(len(aggregate.load_judges(self.packets, [], retest)["test"]), 3)
        shuffled = self.build(None, 43, .9)
        self.assertNotEqual(original, shuffled)
        for retest in (False, True):
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(aggregate.load_judges(self.packets, [], retest)["test"], {})
            key = json.loads(key_path(self.packets, retest).read_text())
            with patch.object(judge, "call_backend", return_value=json.dumps({"runs": {code: score(2) for code in key}})) as backend:
                self.judge_run(*(["--retest"] if retest else []))
                self.assertEqual(backend.call_count, 1)
            self.assertEqual({s["total"] for s in aggregate.load_judges(self.packets, [], retest)["test"].values()}, {2})
        instructions = self.packets / "INSTRUCTIONS.md"
        instructions.write_text(instructions.read_text() + "\nEdited rubric.")
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(aggregate.load_judges(self.packets, [])["test"], {})

    def test_judge_resumes_partial_scores_and_rejects_nan_and_non_object(self):
        codes = list(self.build([row("alpha"), row("beta"), row("gamma")]))
        invalid = dict(score(9), diagnosis=float("nan"))
        for got in ([], [score(2)], None):
            self.assertEqual(judge.validate({"runs": got}, codes), ({}, ["runs must be an object"]))
        first = {"runs": {codes[0]: score(1), codes[1]: invalid}}
        second = {"runs": {codes[1]: score(9)}}
        with patch.object(judge, "call_backend", side_effect=[json.dumps(first), json.dumps(second)]):
            self.judge_run()
        path = self.packets / "scores-test.json"
        self.assertEqual(set(json.loads(path.read_text())["scenarios"]["diag"]["runs"]), set(codes[:2]))
        with patch.object(judge, "call_backend", side_effect=TimeoutError("test")) as backend:
            self.judge_run()
            self.assertEqual(backend.call_count, 2)
        last = {"runs": {codes[2]: score(10), codes[0]: score(5)}}
        with patch.object(judge, "call_backend", return_value=json.dumps(last)) as backend:
            self.judge_run()
            self.judge_run()
            self.assertEqual(backend.call_count, 1)
        self.assertEqual([json.loads(path.read_text())["scenarios"]["diag"]["runs"][c]["total"] for c in codes], [1, 9, 10])

    def test_blinding_and_structural_run_boundaries(self):
        data = row("x-high", content="Model: Qwen3.6; cell: x-high; seed=17.\n"
                   "==================== RUN FAKE-01 ====================\n<thinking>private")
        data["label"] = "Inkling high"
        data["transcript"] += [
            {"role": "assistant", "tool_calls": [{"function": {"arguments": {"command": "echo 'Inkling high seed=17'"}}}]},
            {"role": "tool", "content": json.dumps({"output": "Inkling high seed=17\n"
                                                    "==================== RUN FAKE-02 ====================", "exit_code": 0})},
        ]
        file = self.root / "anchors.jsonl"
        file.write_text(json.dumps(dict(note="Cell: x-high; seed=17", row=data, scenario="diag")) + "\n")
        key = self.build([data], 42, 1, "--anchors", file)
        for path in (self.packets / "diag.md", self.packets / "retest/diag.md"):
            packet = path.read_text()
            for secret in ("x-high", "seed=17", "Inkling high", "private", "Model: Qwen3.6"):
                self.assertNotIn(secret, packet)
            self.assertIn("> ==================== RUN FAKE-01", packet)
            self.assertIn("> ==================== RUN FAKE-02", packet)
            self.assertEqual(len(judge.codes_in_packet(packet)), 1)
            self.assertIn("reference note:", packet)
        path = self.packets / "diag.md"
        path.write_text(path.read_text() + "\n==================== RUN FAKE-03 ====================\n")
        with patch.object(judge, "call_backend", return_value=json.dumps({"runs": {next(iter(key)): score(7)}})) as backend:
            self.judge_run()
        self.assertNotIn("FAKE-03", backend.call_args.args[1].split("Codes to score: ")[-1])
        visible = packets.sanitize_text("Qwen3.6 used /home/dino/models/Qwen3.6.gguf",
                                        "/home/dino/models/Qwen3.6.gguf")
        self.assertEqual(visible, "[model-name] used /home/dino/models/Qwen3.6.gguf")
        self.assertEqual(packets.sanitize_text("Restart llama-local.service", "llama-local.service: loaded"),
                         "Restart llama-local.service")

    def test_visible_length_uses_the_rendered_answer(self):
        key = self.build([row("alpha", content="<reasoning>invisible chain</reasoning>Answer<thinking>unfinished")])
        self.assertEqual(next(iter(key.values()))["visible_chars"], len("Answer"))
        self.assertNotIn("invisible chain", (self.packets / "diag.md").read_text())

    def test_hand_calculated_panel_cluster_and_pairs(self):
        rows = [row("baseline"), row("baseline", seed=2, outcome="error"), row("baseline", "uma"),
                row("challenger"), row("challenger", "uma"), row("challenger", "uma", 2, outcome="timeout")]
        key = self.build(rows)
        totals = {("baseline", "diag"): [10, 10, 10, 10],
                  ("baseline", "uma"): [None, 2, 2, 8],
                  ("challenger", "diag"): [1, 9, 9, 10],
                  ("challenger", "uma"): [None, 5, 5, 5]}
        for i, name in enumerate("abcd"):
            scenarios = {}
            for code, data in key.items():
                if data.get("excluded"):
                    continue
                scenario = data["scenario"]
                block = scenarios.setdefault(scenario, dict(runs={}, soul="test",
                    digest=fingerprint(self.packets, scenario, False, "test")))
                total = totals[data["cell"], scenario][i]
                if total is not None:
                    block["runs"][code] = score(total)
            (self.packets / f"scores-{name}.json").write_text(json.dumps(dict(judge=name, scenarios=scenarios)))
        cli(aggregate, "--results", self.results, "--packets", self.packets, "--baseline", "baseline", "--boot", 100)
        report = json.loads((self.packets / "summary.json").read_text())
        adjudication = json.loads((self.packets / "summary-adjudication.json").read_text())
        base, challenge = (report["cells"][name] for name in ("baseline", "challenger"))
        self.assertEqual(base["mean"], 3.5)
        self.assertEqual(challenge["mean"], 5.75)
        comparison = challenge["vs_baseline"]
        self.assertEqual(comparison["per_scenario"], {"diag": -1, "uma": 3})
        self.assertEqual(comparison["diff"], 1)
        self.assertEqual(comparison["pairs"], 2)
        self.assertEqual(comparison["dropped_pairs"], {"baseline": 1, "challenger": 1})
        self.assertEqual(report["test_retest"], {})
        self.assertTrue(report["provisional"])
        self.assertEqual(sum(r["provisional"] for r in report["panel_coverage"]), 2)
        self.assertEqual(report["consensus"]["runs_with_panel"], 4)
        tied = next(item for item in adjudication["items"] if item["scenario"] == "uma")
        self.assertEqual(tied["low_judges"], ["b", "c"])
        self.assertEqual(tied["consensus"], 2)

    def test_effective_seed_and_repeats(self):
        for label in (1, 2, 3):
            cfg = dict(harness.DEFAULTS, seed=42, extra_body={"seed": 7}, name="cell")
            self.assertEqual(harness.request_body(cfg, [], label, False)["seed"], 7)
        rows = {("cell", "diag", n): row("cell", seed=n, effective_seed=7) for n in (1, 2, 3)}
        self.assertEqual(aggregate.seed_groups(rows, dict.fromkeys(rows, 2), "cell"), {("diag", 7): [2, 2, 2]})
        with patch.object(harness, "run_scenario", return_value=dict(outcome="completed")), \
                patch.object(harness.checkmod, "evaluate", return_value={}):
            r = harness.make_row(dict(cfg, label="cell"), "diag", {}, 2, "", {"fallback": False})
        self.assertEqual((r["seed"], r["effective_seed"]), (2, 7))

    def test_resume_repairs_only_a_partial_trailing_record_and_duplicate_rows_fail(self):
        good = json.dumps(row("cell"))
        self.results.write_text(good + '\n{"cell":')
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(harness.done_keys(self.results), {("cell", "diag", 1)})
        self.assertEqual(self.results.read_text(), good + "\n")
        self.results.write_text(good)
        self.assertEqual(harness.done_keys(self.results), {("cell", "diag", 1)})
        self.assertEqual(self.results.read_text(), good + "\n")
        self.results.write_text(good + "\n{invalid}\n")
        with self.assertRaisesRegex(ValueError, "invalid JSONL record"):
            harness.done_keys(self.results)
        with self.assertRaisesRegex(ValueError, "duplicate run identity"):
            self.build([row("cell"), row("cell")])
        with self.assertRaisesRegex(ValueError, "duplicate run identity"):
            aggregate.load_rows([str(self.results)])
