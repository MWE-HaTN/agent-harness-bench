"""Kiểm tra cấu hình A/B offline, không import bộ chấm hay khởi động MCP."""
import atexit
import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

import ab_harness as ab
import pick_harness as pick

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
VM = dict(AGENT_EVAL_HARNESS_MODE="vm", AGENT_TOOLS_WEB="host", AGENT_TOOLS_SCOPE="chat",
          AGENT_TOOLS_FAKEDNS="1", AGENT_TOOLS_IMAGE="agent-analyzer:3", AGENT_GUARD_PY_SANDBOX="vm-fakedns",
          AGENT_TOOLS_VM="tester@vm.invalid", AGENT_TOOLS_VM_KEY="private-key")


def config(folder, source):
    # Chỉ lấy hằng cấu hình và các hàm overlay. Import eval_run sẽ đọc đáp án.
    ns = dict(os=os, sys=sys, json=json, Path=Path, HERE=folder, ROOT=ROOT, RUNS=folder / "ws", DSH_DIR="dsh")
    for start, end in (("ARM_MODE = ", "# Địa chỉ model"), ("_PROXY = ", "TIMEOUT = ")):
        pos = source.index(start)
        exec(source[pos:source.index(end, pos)], ns)
    end = "\n    return out\n"
    exec(source[source.index("TOOLS_MODE = "):source.index(end, source.index("def render_overlay(")) + len(end)], ns)
    return ns


class OfflineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ))
        for key in list(os.environ):
            if key.startswith(("AGENT_", "EVAL_", "BENCH_")):
                del os.environ[key]

    def overlay(self, **env):
        os.environ.update(env)
        ns = config(self.tmp, (HERE / "eval_run.py").read_text(encoding="utf-8"))
        self.assertEqual(ns["www_of"]("harness-host"), "127.0.0.1:8899")
        with patch("urllib.request.urlopen") as request:
            ns["ensure_www"]("harness-host")
            request.assert_called_once_with("http://127.0.0.1:8899/advisory.html", timeout=3)
        output = []
        for name in ("overlay-harness.yml", "overlay-guard.yml"):
            (self.tmp / name).write_bytes((HERE / name).read_bytes())
            result = ns["render_overlay"](name, "harness-host").read_text(encoding="utf-8")
            output.extend(line.strip() for line in result.splitlines())
        return output

    def test_default_overlay(self):
        lines = self.overlay(AGENT_TOOLS_MODE="vm")
        for line in ("AGENT_TOOLS_MODE: host", "AGENT_TOOLS_SCOPE: 'call'", "AGENT_TOOLS_IMAGE: 'agent-analyzer:2'",
                     "AGENT_TOOLS_FAKEDNS: '0'", "AGENT_TOOLS_WEB: 'host'", "AGENT_TOOLS_SEARX: ''", "pySandbox: host"):
            self.assertIn(line, lines)

    def test_vm_host_web_overlay(self):
        lines = self.overlay(**VM, AGENT_TOOLS_SEARX="http://search.invalid")
        for line in ("AGENT_TOOLS_MODE: vm", "AGENT_TOOLS_SCOPE: 'chat'", "AGENT_TOOLS_IMAGE: 'agent-analyzer:3'",
                     "AGENT_TOOLS_FAKEDNS: '1'", "AGENT_TOOLS_WEB: 'host'", "AGENT_TOOLS_SEARX: ''",
                     "AGENT_TOOLS_FETCH_ALLOW: 127.0.0.1:8899", "pySandbox: vm-fakedns"):
            self.assertIn(line, lines)

    def test_modes(self):
        source = (HERE / "eval_run.py").read_text(encoding="utf-8")
        os.environ["AGENT_EVAL_HARNESS_MODE"] = "bad"
        with self.assertRaisesRegex(ValueError, "AGENT_EVAL_HARNESS_MODE"):
            config(self.tmp, source)
        os.environ.update(AGENT_EVAL_HARNESS_MODE="vm", AGENT_TOOLS_VM="x@server.invalid")
        ns = config(self.tmp, source)
        self.assertEqual(ns["www_of"]("harness-host"), "server.invalid:8899")
        self.assertEqual(ns["mode_of"]("harness-v3"), "host")
        os.environ["AGENT_TOOLS_WEB"] = "bad"
        with self.assertRaisesRegex(ValueError, "AGENT_TOOLS_WEB"):
            ns["www_of"]("harness-host")

    def tools(self, **env):
        os.environ.update(env)
        spec = importlib.util.spec_from_file_location("ab_tools", ROOT / "harness/agent_tools.py")
        tools = importlib.util.module_from_spec(spec)
        self.enterContext(patch.object(sys, "path", sys.path.copy()))
        self.enterContext(patch.object(atexit, "register"))
        self.enterContext(patch.object(subprocess, "run", side_effect=AssertionError("unexpected process")))
        spec.loader.exec_module(tools)
        tools.vm = Mock(return_value=(0, "ok", ""))
        return tools

    def test_web_host_no_ssh(self):
        t = self.tools(AGENT_TOOLS_MODE="vm", **VM)
        self.assertEqual((t.MODE, t.WEB), ("vm", "host"))
        self.assertIn("Web chạy trên máy thật", t.INSTRUCTIONS)
        with patch.object(t.urllib.request, "urlopen") as request, patch.object(t.urllib.request, "build_opener") as build, \
                patch.object(t.socket, "getaddrinfo", side_effect=AssertionError("DNS")), patch.object(t, "_ip_blocked", return_value=None):
            request.return_value.__enter__.return_value.read.return_value = (
                b"""<a href="https://docs.invalid/" class='result-link'>Found</a>""")
            self.assertIn("Found", t.web_search("test"))
            self.assertIn("duckduckgo", request.call_args.args[0].full_url)
            response = build.return_value.open.return_value.__enter__.return_value
            response.status, response.headers = 200, {"Content-Type": "text/plain"}
            response.read.return_value = b"host response"
            self.assertIn("host response", t.web_fetch("https://docs.invalid/"))
            os.environ["AGENT_TOOLS_SEARX"] = t.SEARX
            request.side_effect = [OSError("offline"), request.return_value]
            self.assertIn("Found", t.web_search("test"))
            self.assertIn("searx_error", t.LAST)
        t.vm.assert_not_called()
        t.subprocess.run.assert_not_called()

    def test_vm_chat_analyzer_3(self):
        t = self.tools(AGENT_TOOLS_MODE="vm", **VM)
        t.run_python("print(42)")
        t.sample_triage("a" * 64)
        t.pyi_extract("a" * 64)
        t.yara_test("rule t { condition: false }")
        start, *commands = [c.args[0] for c in t.vm.call_args_list]
        self.assertIn("agent-analyzer:3 sleep infinity", start)
        self.assertIn("--network none", start)
        self.assertEqual(len(commands), 4)
        for cmd in commands[:3]:
            self.assertTrue(cmd.startswith(f"docker exec -i -w /work {t.CONTAINER} "))
        # yara_test luôn chạy image YARA riêng (agent-analyzer:3 không có thư viện yara)
        self.assertTrue(commands[-1].startswith("docker run --rm -i "))
        self.assertIn(f"{t.YARA_IMAGE} timeout 60", commands[-1])
        self.assertIn("yara_test.py ALL", commands[-1])
        self.assertEqual(t.vm.call_args.kwargs["stdin"], "rule t { condition: false }")

    def test_vm_web_only_and_invalid_web(self):
        t = self.tools(AGENT_TOOLS_MODE="host", AGENT_TOOLS_WEB="vm")
        with patch.object(t, "_ip_blocked", return_value=None), patch.object(t, "host_fetch") as host:
            t.vm.return_value = (0, "VM response\n__AGT__ 200 text/plain ", "")
            self.assertIn("VM response", t.web_fetch("https://docs.invalid/"))
            host.assert_not_called()
            t.vm.assert_called_once()
        with patch.object(t.urllib.request, "urlopen", side_effect=OSError("offline")), \
                patch.object(t, "ddg_search") as fallback, self.assertRaises(OSError):
            t.web_search("test")
        fallback.assert_not_called()
        with self.assertRaisesRegex(ValueError, "AGENT_TOOLS_WEB"):
            self.tools(AGENT_TOOLS_WEB="invalid")

    def test_arm_env_validation(self):
        for value in ("C:KEY=x", "A:bad=x", "A:X-Y=x", "A:=x", "A:KEY", "AKEY=x"):
            with self.subTest(value=value), contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as err:
                ab.parse_args(["--arm", "A=a", "--out", "test", "--arm-env", value])
            self.assertEqual(err.exception.code, 2)

    def test_arm_env_and_log(self):
        args = ab.parse_args(["--arm", "A=a", "--arm", "B=b", "--out", "test", "--only", "demo",
                              "--reps", "1", "--no-interim", "--arm-env", "B:KEY_1=opaque:=data",
                              "--arm-env", "B:AGENT_TOOLS_VM=" + VM["AGENT_TOOLS_VM"]])
        root = self.tmp / "kit" / "worktree"
        proc = subprocess.CompletedProcess([], 1, "", VM["AGENT_TOOLS_VM"] + " opaque:=data")
        with patch.object(ab, "ROOT", root), patch.object(ab, "up", side_effect=[True, False, False] + [True] * 20), \
                patch.object(ab, "preflight", return_value=(True, "OK")), patch.object(ab, "keep_awake"), \
                patch.object(ab, "report"), patch.object(subprocess, "Popen") as spawn, \
                patch.object(subprocess, "run", side_effect=[subprocess.CompletedProcess([], 0, "", ""), proc, None, None]) as run, \
                contextlib.redirect_stdout(io.StringIO()):
            ab.run(args)
        for calls in (spawn.call_args_list, run.call_args_list):
            a, b = [c.kwargs["env"] for c in calls[:2]]
            self.assertNotIn("KEY_1", a)
            self.assertNotIn("AGENT_TOOLS_VM", a)
            self.assertEqual(b["KEY_1"], "opaque:=data")
            self.assertEqual(b["AGENT_TOOLS_VM"], VM["AGENT_TOOLS_VM"])
        log = (root / "results/local/agent/test/progress.log").read_text(encoding="utf-8")
        self.assertIn("env A: —", log)
        self.assertIn("env B: AGENT_TOOLS_VM, KEY_1", log)
        self.assertNotIn("opaque:=data", log)
        self.assertNotIn(VM["AGENT_TOOLS_VM"], log)

    def test_preflight_only_vm_inspects_image(self):
        ok = subprocess.CompletedProcess([], 0, "OK", "")
        with patch.object(subprocess, "run", return_value=ok) as run:
            self.assertTrue(ab.preflight("a")[0])
            self.assertEqual(run.call_count, 1)
            self.assertTrue(ab.preflight("b", VM)[0])
            cmd = run.call_args.args[0]
            self.assertEqual(cmd[0], "ssh")
            self.assertEqual(cmd[-4:], ["-i", VM["AGENT_TOOLS_VM_KEY"], VM["AGENT_TOOLS_VM"],
                                       "docker image inspect agent-analyzer:3"])
            self.assertEqual(run.call_args.kwargs["timeout"], 20)
        for error in (subprocess.CompletedProcess([], 1, "", VM["AGENT_TOOLS_VM"]),
                      subprocess.TimeoutExpired(cmd, 20), FileNotFoundError()):
            with patch.object(subprocess, "run", side_effect=[ok, error]):
                passed, msg = ab.preflight("b", VM)
                self.assertFalse(passed)
                self.assertNotIn(VM["AGENT_TOOLS_VM"], msg)


class BlindArmsTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ))
        for key in list(os.environ):
            if key.startswith("GIT_"):
                del os.environ[key]
        os.environ.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0",
                          GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="test@invalid")
        self.a, self.b = self.root / "ahb-blind", self.root / "ahb-blind-b"
        self.log = self.root / "results/AP-DUNG-HARNESS.md"
        self.enterContext(patch.multiple(pick, BLIND_A=self.a, BLIND_B=self.b, LOGF=self.log))
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.check = self.enterContext(patch.object(ab, "preflight", return_value=(True, "OK")))
        # Dữ liệu hoàn toàn giả lập. Tạo lịch sử trong repo tạm bằng fast-import.
        self.git("init", "-q", "-b", "main")
        stream = ""
        for i, name in enumerate(("base", "t1", "t2", "h1", "h2"), 1):
            stream += (f"commit refs/heads/fixture\nmark :{i}\ncommitter Test <test@invalid> 170000000{i} +0000\n"
                       f"data {len(name)}\n{name}\nM 100644 inline order\ndata {len(name)}\n{name}\n")
            if i == 1:
                body = "import unittest\nclass T(unittest.TestCase):\n def test_ok(self): pass\n"
                stream += f"M 100644 inline benchmarks/agent/test_demo.py\ndata {len(body)}\n{body}\n"
            stream += "\n"
        subprocess.run(["git", "fast-import", "--quiet"], cwd=self.root, input=stream.encode(), check=True)
        self.git("branch", "main", "fixture~4")
        self.git("worktree", "add", "-q", "-b", "blind-set", str(self.a), "main")
        self.git("worktree", "add", "-q", "-b", "blind-b", str(self.b), "main")
        self.base = self.git("rev-parse", "main")
        ids = self.git("rev-list", "--reverse", "main..fixture").splitlines()
        self.argv = ["blind-arms", "--tasks", *ids[:2], "--harness", *ids[2:]]

    def git(self, *args, cwd=None):
        return pick.git(*args, cwd=cwd or self.root)

    def test_blind_arms(self):
        pick.main(self.argv)
        self.assertEqual(self.check.call_count, 2)
        log = self.log.read_text(encoding="utf-8")
        for wt, branch, count in ((self.a, "blind-arm-a", 2), (self.b, "blind-arm-b", 4)):
            self.assertEqual(self.git("branch", "--show-current", cwd=wt), branch)
            self.assertEqual(self.git("rev-list", "--count", "main..HEAD", cwd=wt), str(count))
            self.assertEqual(self.git("rev-parse", "HEAD^{tree}", cwd=wt),
                             self.git("rev-parse", f"fixture~{4-count}^{{tree}}"))
            tag = self.git("tag", "--list", f"bak-{branch}-*")
            self.assertEqual(self.git("rev-parse", tag), self.base)
            self.assertIn(tag, log)
        for name in ("main", "blind-set", "blind-b"):
            self.assertEqual(self.git("rev-parse", name), self.base)
        self.assertEqual(log.count("unittest OK"), 2)

    def test_failed_preflight_or_tests_stop_before_b(self):
        for ok in (False, True):
            self.check.return_value = (ok, "stub")
            with patch.object(pick, "unittests", return_value=(not ok, "stub")), self.assertRaises(SystemExit) as err:
                pick.main(self.argv)
            self.assertEqual(err.exception.code, 2)
            self.assertEqual(self.git("branch", "--show-current", cwd=self.b), "blind-b")
        self.assertEqual(self.log.read_text(encoding="utf-8").count("DỪNG"), 2)

    def test_conflict_stops_and_aborts_cherry_pick(self):
        # Bỏ t1 để t2 xung đột với base.
        with self.assertRaises(SystemExit) as err:
            pick.main(self.argv[:2] + self.argv[3:])
        self.assertEqual(err.exception.code, 2)
        self.check.assert_not_called()
        self.assertEqual(self.git("status", "--porcelain", cwd=self.a), "")
        self.assertEqual(self.git("rev-parse", "HEAD", cwd=self.a), self.base)
        self.assertIn("DỪNG", self.log.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
