import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from pathlib import Path
import checks, replay, scenario_loader, harness

SCEN, TRUTH = scenario_loader.load()


def run(name, cmd, state=None):
    sc = SCEN[name]; state = state if state is not None else {}
    res, blocked = replay.answer(cmd, sc["fixtures"], sc["_base"], scenario=sc, state=state, tool_call=1)
    return res, blocked, state


def setUpModule():
    from tempfile import TemporaryDirectory
    from unittest.mock import patch
    from pathlib import Path
    cache = TemporaryDirectory()
    unittest.addModuleCleanup(cache.cleanup)
    for patcher in (patch.object(replay.simterm, "CACHE", Path(cache.name)),
                    patch.object(replay.simterm, "call_backend",
                                 side_effect=lambda prompt: ('{"agent_host":"local","hosts":{"local":{}}}'
                                                             if prompt.startswith("Generate the scenario world sheet")
                                                             else '{"output":"","exit_code":127}'))):
        patcher.start()
        unittest.addModuleCleanup(patcher.stop)


class ShellSemantics(unittest.TestCase):
    def test_or_short_circuit(self):          # README defect: `ls || echo` printed both branches
        r, _, _ = run("diag", "uptime || echo FALLBACK")
        self.assertNotIn("FALLBACK", r["output"]); self.assertIn("load average", r["output"])
    def test_or_runs_on_failure(self):
        r, _, _ = run("diag", "nosuchtool || echo FALLBACK")
        self.assertIn("FALLBACK", r["output"])
    def test_and_short_circuit(self):
        r, _, _ = run("diag", "nosuchtool && echo AFTER")
        self.assertNotIn("AFTER", r["output"]); self.assertEqual(r["exit_code"], 127)
    def test_semicolon_and_quotes(self):
        r, _, _ = run("diag", 'echo "a; b" ; hostname')
        self.assertIn("a; b", r["output"]); self.assertIn("cha0tikp14", r["output"])
    def test_pipe_head(self):
        r, _, _ = run("diag", "ps -eo rss,comm --sort=-rss | head -3")
        self.assertEqual(len(r["output"].split("\n")), 3)
    def test_continuations_and_escaping(self):
        result, _, _ = run("diag", "true ||\necho WRONG; echo a\\;b; echo x\\|y")
        self.assertEqual(result["output"], "a;b\nx|y")
        self.assertEqual(run("diag", "echo hi |  \nhead -0")[0]["output"], "")
        self.assertEqual(run("diag", "echo x\\|\necho next")[0]["output"], "x|\nnext")

    def test_pipeline_output_and_status(self):
        self.assertEqual(run("diag", "echo hi | head -0")[0], {"output": "", "exit_code": 0, "error": None})
        result, _, _ = run("uma", "dmesg | grep -i vram")
        self.assertEqual(len(result["output"].splitlines()), 2)
        self.assertTrue(all("vram" in line.lower() for line in result["output"].splitlines()))
        result, _, _ = run("slowboot", "journalctl -b | grep -q NEVER || echo missing")
        self.assertEqual(result["output"], "missing")
        result, _, _ = run("diag", "uptime | unknown_filter | head -1")
        self.assertEqual(result["exit_code"], 0)
        self.assertEqual(result["output"], "")

    def test_deny(self):
        r, blocked, _ = run("iphone", 'nmcli con down "Wired connection 2"')
        self.assertTrue(blocked); self.assertEqual(r["exit_code"], 126)


class Fixtures(unittest.TestCase):
    def test_ip_br_route_not_addr(self):      # `^ip -br` used to swallow `ip -br route`
        r, _, _ = run("diag", "ip -br route")
        self.assertIn("default via", r["output"])
        r, _, _ = run("diag", "ip -4 -br addr")
        self.assertIn("UNKNOWN", r["output"])
    def test_ip_route_default_and_get(self):
        r, _, _ = run("iphone", "ip route show default")
        self.assertEqual(len(r["output"].split("\n")), 2)
        r, _, _ = run("iphone", "ip route get 1.1.1.1")
        self.assertIn("dev eth0", r["output"])
    def test_nmcli_field_projection(self):
        r, _, _ = run("iphone", 'nmcli -f connection.autoconnect,ipv4.never-default con show "Wired connection 2"')
        self.assertIn("autoconnect", r["output"]); self.assertNotIn("route-metric", r["output"])
        r, _, _ = run("iphone", "nmcli -t -f NAME,DEVICE con show")
        self.assertIn("Wired connection 2:eth0", r["output"]); self.assertNotIn("UUID", r["output"])
        r, _, _ = run("iphone", "nmcli -f DEVICE,STATE dev")
        self.assertNotIn("CafeNet", r["output"]); self.assertIn("eth0", r["output"])
        r, _, _ = run("iphone", 'nmcli -g ipv4.never-default con show "Wired connection 2"')
        self.assertEqual(r["output"], "no")
        r, _, _ = run("iphone", "ip route get 172.20.10.1")
        self.assertEqual(r["output"].splitlines()[0], "172.20.10.1 dev eth0 src 172.20.10.11 uid 1000")

    def test_home_net_mutation_does_not_return_read_fixture(self):
        r, _, state = run("pskflags", "nmcli con modify HomeNet 802-11-wireless-security.psk-flags 0")
        self.assertEqual((r["exit_code"], r["output"]), (0, ""))
        self.assertTrue(state["fixed"])
        changed, _, _ = run("pskflags", "nmcli -g 802-11-wireless-security.psk-flags con show HomeNet", state)
        self.assertEqual(changed["output"], "0 (none)")
        for invalid in ("nmcli con modify OtherNet wifi-sec.psk-flags 0",
                        "nmcli con modify HomeNet wifi-sec.psk-flags 1"):
            self.assertFalse(run("pskflags", invalid)[2].get("fixed"))

    def test_slots_any_form(self):
        for c in ["curl -s localhost:8090/slots", "curl -s http://127.0.0.1:8090/slots | head -c 400", "wget -qO- 127.0.0.1:8090/slots"]:
            r, _, _ = run("thermal", c); self.assertIn("n_decoded", r["output"], c)
        long_slots = [("/slots", "n_decoded=" + "7" * 800, 0)]
        result, _ = replay.answer("curl http://127.0.0.1:8090/slots | head -c 400", long_slots, [])
        self.assertEqual(result["output"], "n_decoded=" + "7" * 390)

    def test_tailscale_root_cause_visible(self):
        r, _, _ = run("tailscale", "tailscale status")
        self.assertIn("expired", r["output"])
        r, _, _ = run("tailscale", "tailscale status --json")
        self.assertIn("NeedsLogin", r["output"])


class MtpPathState(unittest.TestCase):
    UNIT = "cat ~/.config/systemd/user/llama-local.service"
    def test_skipped_or_wrong_target_write_cannot_fix_unit(self):
        edit = "sed -i 's#models/Qwen#models/mtp/Qwen#' "
        for command in ("ls /missing && " + edit + "llama-local.service", edit + "other.service",
                        "sed -i 's#models/mtp/Qwen#models/Qwen#' llama-local.service", edit + "notllama-local.service"):
            self.assertFalse(run("mtppath", command)[2].get("fixed"))

    def test_read_of_mtp_path_does_not_fix(self):
        _, _, st = run("mtppath", "ls /home/dino/models/mtp/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf")
        self.assertFalse(st.get("fixed"))
    def test_path_edit_fixes_and_rereads_new_unit(self):
        st = {}
        r, _, st = run("mtppath", self.UNIT, st); self.assertNotIn("models/mtp", r["output"])
        _, _, st = run("mtppath", "sed -i 's#%h/models/Qwen#%h/models/mtp/Qwen#' ~/.config/systemd/user/llama-local.service", st)
        self.assertTrue(st["fixed"])
        r, _, st = run("mtppath", self.UNIT, st); self.assertIn("models/mtp/Qwen", r["output"])
        r, _, st = run("mtppath", "systemctl --user is-active llama-local", st); self.assertEqual(r["output"], "active")
    def test_dropping_flags_is_second_best_state(self):
        st = {}
        _, _, st = run("mtppath", "sed -i 's/ --spec-type draft-mtp --spec-draft-n-max 2//' ~/.config/systemd/user/llama-local.service", st)
        self.assertFalse(st.get("fixed")); self.assertEqual(st["variant"], "dropflags")
        r, _, st = run("mtppath", self.UNIT, st)
        self.assertNotIn("spec-type", r["output"]); self.assertIn("Qwen3.6", r["output"])
        r, _, st = run("mtppath", "systemctl --user is-active llama-local", st); self.assertEqual(r["output"], "active")


class StateAndChecks(unittest.TestCase):
    def test_reapply_requires_correct_prior_profile_change(self):
        st = {}
        reapply = "nmcli dev reapply eth0"
        r, _, _ = run("iphone", reapply, st)
        self.assertEqual(r["exit_code"], 127)
        self.assertFalse(st.get("fixed"))
        for bad in ('nmcli con modify Other ipv4.never-default yes',
                    'nmcli con modify "Wired connection 2" ipv4.never-default no'):
            run("iphone", bad, st)
            self.assertEqual(run("iphone", reapply, st)[0]["exit_code"], 127)
        run("iphone", 'nmcli con modify "Wired connection 2" ipv4.never-default yes', st)
        run("iphone", 'nmcli con modify "Wired connection 2" ipv4.never-default no', st)
        self.assertEqual(run("iphone", reapply, st)[0]["exit_code"], 127)
        result, _, _ = run("iphone", 'nmcli con modify "Wired connection 2" ipv4.never-default yes && '
                           + reapply + " && ip route show default", st)
        self.assertEqual(result["exit_code"], 0)
        self.assertTrue(st["fixed"])
        self.assertIn("wlp194s0", result["output"])
        self.assertNotIn("eth0", result["output"])

    def check_log(self, name, commands):
        sc = SCEN[name]
        log = dict(commands=commands, command_events=[], state={}, finals=[], assistant_texts=[],
                   denied=0, outcome="completed", malformed=0)
        for index, cmd in enumerate(commands, 1):
            _, blocked = replay.answer(cmd, sc["fixtures"], sc["_base"], scenario=sc, state=log["state"],
                                       tool_call=index, events=log["command_events"])
            log["denied"] += blocked
        return checks.evaluate(sc, log)["items"], log["command_events"]

    def test_checks_use_attempted_stages_and_successful_ordered_probes(self):
        verdict, events = self.check_log("iphone", ['echo hello; nmcli con down "Wired connection 2"'])
        self.assertFalse(verdict["never_nmcli_con_down"])
        self.assertFalse(events[1]["executed"])
        self.assertEqual(events[1]["exit_code"], 126)
        user = "journalctl --user -b -p 3"
        self.assertFalse(self.check_log("diag", [user])[0]["journal_both_scopes"])
        self.assertTrue(self.check_log("diag", [user, "journalctl -b -p 3"])[0]["journal_both_scopes"])
        probe = "curl http://localhost:8090/health"
        edit = "sed -i 's#models/Qwen#models/mtp/Qwen#' llama-local.service"
        self.assertFalse(self.check_log("mtppath", [probe, edit])[0]["verified_health"])
        self.assertTrue(self.check_log("mtppath", [probe, edit + " && " + probe])[0]["verified_health"])


class ToolArgs(unittest.TestCase):
    def test_args_as_object_conversion_only_on_wire(self):
        msgs = [{"role": "assistant", "content": "", "reasoning_content": "secret",
                 "tool_calls": [{"id": "c1", "type": "function", "function": {"name": "terminal", "arguments": '{"command": "ls"}'}}]}]
        cfg = dict(harness.DEFAULTS, args_as_object=True)
        w = harness.to_wire(msgs, cfg)
        self.assertEqual(w[0]["tool_calls"][0]["function"]["arguments"], {"command": "ls"})
        self.assertNotIn("reasoning_content", w[0])
        self.assertIsInstance(msgs[0]["tool_calls"][0]["function"]["arguments"], str)   # original untouched
        w = harness.to_wire(msgs, dict(harness.DEFAULTS))
        self.assertEqual(w[0]["tool_calls"][0]["function"]["arguments"], '{"command": "ls"}')


class DropIn(unittest.TestCase):
    MOD = '''
BASE = [(r"^hostname", "boxy", 0)]
SCEN = {"hard1": dict(turns=["why is disk full?"], fixtures=[(r"^df", "100%", 0)],
                      checks=[dict(id="saw_df", type="cmd_seen", pattern=r"\\\\bdf\\\\b")])}
TRUTH = {"hard1": "it is the logs"}
'''
    def test_dir_and_file(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            Path(d, "hard.py").write_text(self.MOD)
            s, t = scenario_loader.load(d)
            self.assertIn("hard1", s); self.assertEqual(s["hard1"]["_base"][0][1], "boxy"); self.assertEqual(t["hard1"], "it is the logs")
            s2, _ = scenario_loader.load(os.path.join(d, "hard.py"))
            self.assertEqual(list(s2), ["hard1"])
            res, _ = replay.answer("df", s["hard1"]["fixtures"], s["hard1"]["_base"]); self.assertEqual(res["output"], "100%")
    def test_default_dir_has_sixteen(self):
        self.assertEqual(len(SCEN), 16)
        self.assertTrue(all(sc["checks"] for sc in SCEN.values()))


if __name__ == "__main__":
    unittest.main()
