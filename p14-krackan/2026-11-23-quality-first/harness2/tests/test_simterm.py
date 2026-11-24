import contextlib, io, json, os, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import replay, scenario_loader, simterm

SCEN, TRUTH = scenario_loader.load()
WORLD = {"agent_host": "cha0tikp14", "hosts": {"cha0tikp14": {"env": {"PATH": "/usr/bin"}}}}


class Terminal(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.cache = Path(scratch.name)
        self.addCleanup(patch.stopall)
        patch.object(simterm, "CACHE", self.cache).start()
        self.backend = patch.object(simterm, "call_backend",
                                    return_value='{"output":"from backend","exit_code":0}').start()
        self.backend.side_effect = lambda prompt: (json.dumps(WORLD)
                                                   if prompt.startswith("Generate the scenario world sheet")
                                                   else self.backend.return_value)
        self.state, self.events, self.counts = {}, [], {}

    def answer(self, cmd, name="diag"):
        sc = SCEN[name]
        return replay.answer(cmd, sc["fixtures"], sc["_base"], scenario=sc, state=self.state,
                             events=self.events, answer_layers=self.counts, soul="test soul")[0]

    def test_builtins_and_last_exit_status(self):
        self.assertEqual(self.answer(r"""false; echo "EXIT=$?"; printf '%s\n' "$?"; echo '$?'; true""")["output"],
                         "EXIT=1\n0\n\n$?")
        self.assertEqual(self.answer("false")["exit_code"], 1)
        self.assertEqual(self.answer('printf "%d" "$?"')["output"], "1")
        self.assertEqual(self.answer("false")["exit_code"], 1)
        self.assertEqual(self.answer("echo $?; whoami; hostname")["output"], "1\ndino\ncha0tikp14")
        self.assertEqual(self.answer("command -v systemctl; which ip")["output"],
                         "/usr/bin/systemctl\n/usr/bin/ip")
        self.assertEqual(self.answer("cd /tmp && pwd")["output"], "/tmp")
        self.assertEqual(self.answer("pwd; cd; pwd")["output"], "/tmp\n/home/dino")
        self.backend.assert_not_called()

    def test_prefix_redirect_and_fallback(self):
        result = self.answer('/usr/bin/systemctl --failed 2>/dev/null 2>&1 || echo wrong; echo "EXIT=$?"')
        self.assertEqual(result["output"], "EXIT=0")
        self.assertEqual(self.answer("/bin/false || true")["exit_code"], 0)
        self.assertEqual(self.answer("false || echo alive")["output"], "alive")
        self.assertEqual(self.answer("echo '2>/dev/null'")["output"], "2>/dev/null")
        self.backend.assert_not_called()

    def test_home_expansion_reaches_fixture(self):
        fixtures = [(r"^ls /home/dino$", "Documents scripts", 0)]
        result, _ = replay.answer("ls ~", fixtures, [])
        self.assertEqual(result["output"], "Documents scripts")
        self.backend.assert_not_called()

    def test_ssh(self):
        for cmd in ("ssh cha0tikhome 'echo hello'", 'ssh cha0tikhome "echo hello"',
                    "ssh -o BatchMode=yes -p 22 dino@cha0tikhome echo hello"):
            self.assertEqual(self.answer(cmd, "ufw_chains")["output"], "hello")
        self.assertEqual(self.answer("ssh cha0tikp14 'echo alive'")["output"], "alive")
        self.assertEqual(self.answer("ssh cha0tikhome 'cd /tmp; pwd; hostname'; pwd", "ufw_chains")["output"],
                         "/tmp\ncha0tikhome\n/home/dino")
        self.assertIn("0 loaded", self.answer("ssh cha0tikhome /usr/bin/systemctl --failed", "ufw_chains")["output"])
        self.assertEqual(self.answer("ssh cha0tikhome 'echo hello'", "sshkex")["exit_code"], 255)
        self.backend.assert_not_called()

    def test_long_tail_and_canonical_ssh_cache(self):
        self.answer("ls ~")
        self.answer("ssh cha0tikhome 'cat /etc/resolv.conf'", "ufw_chains")
        self.assertEqual(self.answer("ssh -o BatchMode=yes home /bin/cat /etc/resolv.conf", "ufw_chains")["output"],
                         "from backend")
        self.assertEqual(self.backend.call_count, 4)
        self.assertEqual(self.counts, {"simulated": 2, "sim_cache": 1})
        self.assertEqual(self.events[-1]["answer_layer"], "sim_cache")
        prompt = self.backend.call_args.args[0]
        self.assertIn(TRUTH["ufw_chains"].split(". ")[0], prompt)
        self.assertIn("test soul", prompt)
        self.assertIn("ls ~", prompt)

    def test_compound_and_expanding_print(self):
        for command in ("""for f in a b; do printf '%s\\n' "$f"; done""", "echo $PATH",
                        'echo "$(hostname)"', "if true; then echo yes; fi",
                        "{ echo first; echo second; } | cat", "(echo first; echo second)",
                        "echo `hostname`; true", "printf '%s' *", 'echo "$HOME"'):
            with self.subTest(command=command):
                self.assertEqual(self.answer(command)["output"], "from backend")
                prompt = self.backend.call_args.args[0]
                self.assertEqual(json.loads(prompt.rsplit("\n", 1)[1])["command"], command)
        self.assertEqual(replay.split_list("a && b; c"), [(";", "a"), ("&&", "b"), (";", "c")])
        self.assertEqual(self.answer("true && echo yes; echo done")["output"], "yes\ndone")

    def test_compound_fixture_uses_whole_command(self):
        command = "if true; then\n  echo yes\nfi"
        result, _ = replay.answer(command, [(r"^if true; then$", "partial", 0),
                                            (r"(?s)^if true; then.*fi$", "whole", 0)], [])
        self.assertEqual(result["output"], "whole")
        self.backend.assert_not_called()

    def test_world_and_audit_metadata(self):
        self.answer("unknown | unknown_filter")
        calls = [call.args[0] for call in self.backend.call_args_list]
        self.assertEqual(len(calls), 3)
        self.assertIn("test soul", calls[0])
        for prompt in calls[1:]:
            self.assertEqual(json.loads(prompt.rsplit("\n", 1)[1])["world"], WORLD)
        self.assertEqual(json.loads((self.cache / "diag.world.json").read_text()), WORLD)
        first, second = [json.loads(line) for line in (self.cache / "diag.jsonl").read_text().splitlines() if line]
        self.assertEqual(first["command"], "unknown")
        self.assertNotIn("stage", first)
        self.assertEqual(second["command"], "unknown | unknown_filter")
        self.assertEqual(second["pipeline"], second["command"])
        self.assertEqual(second["stage"], "unknown_filter")
        self.assertEqual(second["key"], simterm.cache_key("diag", self.state, second["command"], "/home/dino"))

        # A fresh interpreter can reuse the world on a new command miss.
        script = """
import json, simterm
from unittest.mock import patch
with patch.object(simterm, "call_backend", return_value='{"output":"child","exit_code":0}') as backend:
    assert simterm.simulate("diag", {}, [], {}, "new command", "/tmp", [])[0] == "child"
    backend.assert_called_once()
    print(json.dumps(json.loads(backend.call_args.args[0].rsplit("\\n", 1)[1])["world"]))
"""
        result = subprocess.run([sys.executable, "-c", script], cwd=simterm.HERE,
                                env=dict(os.environ, SIMTERM_CACHE_DIR=str(self.cache)),
                                text=True, capture_output=True, check=True)
        self.assertEqual(json.loads(result.stdout), WORLD)

    def test_cache_key_and_disk_determinism(self):
        call = lambda name, state, cmd, cwd, history=(): simterm.simulate(name, {}, [], state, cmd, cwd, history)
        self.assertEqual(call("x", {}, "xyz", "/tmp")[2], "simulated")
        self.backend.return_value = '{"output":"changed","exit_code":3}'
        self.assertEqual(call("x", {}, "xyz", "/tmp", ["new history"]), ("from backend", 0, "sim_cache"))
        for args in (("y", {}, "xyz", "/tmp"), ("x", {"fixed": True}, "xyz", "/tmp"),
                     ("x", {"variant": "v"}, "xyz", "/tmp"), ("x", {}, "abc", "/tmp"),
                     ("x", {}, "xyz", "/home/dino")):
            self.assertEqual(call(*args), ("changed", 3, "simulated"))

    def test_parse_retry_timeout_and_no_old_marker(self):
        self.backend.side_effect = [json.dumps(WORLD), json.dumps(dict(output=simterm.LEGACY_MISS, exit_code=127)),
                                    '{"output":"valid","exit_code":2}', "invalid", "invalid"]
        self.assertEqual(self.answer("unknown | unknown_filter")["exit_code"], 1)
        self.assertEqual(self.events[-1]["answer_layer"], "sim_failed")
        self.assertEqual(self.backend.call_count, 5)
        self.assertNotIn(simterm.LEGACY_MISS, json.dumps(self.events))
        self.backend.side_effect = subprocess.TimeoutExpired("stub", 90)
        self.assertEqual(self.answer("other unknown"), {"output": "", "exit_code": 1, "error": None})
        self.assertEqual(self.events[-1]["answer_layer"], "sim_failed")
        self.assertEqual(self.answer("other unknown | head -1")["exit_code"], 1)
        self.backend.side_effect = None
        self.backend.return_value = '{"output": "", "exit_code": true}'
        self.assertEqual(self.answer("another unknown")["exit_code"], 1)

    def test_simulated_write_does_not_fix(self):
        sc = dict(fixtures=[], fixed_by=["touch"])
        replay.answer("touch target", [], [], scenario=sc, state=self.state)
        self.assertFalse(self.state.get("fixed"))

    def test_prewarm_uses_call_order_and_resets_session_per_run(self):
        commands = ["cd /tmp", "ls unseen", "cd", "ls unseen"]
        row = dict(scenario="diag", commands=commands, transcript=[
            dict(role="tool", content=json.dumps(dict(output=simterm.LEGACY_MISS if i % 2 else "")))
            for i in range(len(commands))])
        rows = self.cache / "results.jsonl"
        rows.write_text((json.dumps(row) + "\n") * 2)
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            simterm.prewarm(rows)
        self.assertIn("| diag | 8 | 50.0% | 0.0% | 50.0% | 25.0% | 25.0% | 0.0% |", stdout.getvalue())
        self.assertEqual(self.backend.call_count, 3)

    def test_prewarm_creates_world_without_command_misses(self):
        row = dict(scenario="diag", commands=["true"], transcript=[
            dict(role="tool", content=json.dumps(dict(output="")))])
        rows = self.cache / "results.jsonl"
        rows.write_text(json.dumps(row) + "\n")
        with contextlib.redirect_stdout(io.StringIO()):
            simterm.prewarm(rows)
        self.backend.assert_called_once()
        self.assertEqual(json.loads((self.cache / "diag.world.json").read_text()), WORLD)

    def test_legacy_cache_entry_needs_no_backend(self):
        key = simterm.cache_key("diag", {}, "unseen", "/home/dino")
        item = dict(key=key, reply=dict(output="legacy", exit_code=0))
        (self.cache / "diag.jsonl").write_text(json.dumps(item) + "\n")
        self.assertEqual(self.answer("unseen")["output"], "legacy")
        self.backend.assert_not_called()
