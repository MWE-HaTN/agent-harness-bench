"""Kiểm thử vòng đời MCP offline. Chỉ test tích hợp host chạy py_runner thật."""
import atexit
import importlib.util
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, call, patch


SOURCE = Path(__file__).resolve().parents[2] / "harness" / "agent_tools.py"
LIMITS = ("--network none --read-only --tmpfs /tmp:size=128m --memory 1g --cpus 2 "
          "--pids-limit 128 --cap-drop ALL --security-opt no-new-privileges --user 65534:65534 "
          "-v /test/samples:/samples:ro")
OK = (0, "ok", "")
MISSING = (1, "", "Error response from daemon: No such container")
SHA = "a" * 64


class ToolScopeTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(tempfile, "tempdir", str(self.root)))
        self.enterContext(patch.object(sys, "path", sys.path.copy()))
        self.enterContext(patch.dict(os.environ))
        for key in list(os.environ):
            if key.startswith("AGENT_TOOLS_"):
                del os.environ[key]
        os.environ.update(AGENT_TOOLS_HOST_SAMPLES=str(self.root / "samples"),
                          AGENT_TOOLS_SAMPLES="/test/samples")
        self.register = self.enterContext(patch.object(atexit, "register"))

    def load(self, mode="host", scope=None):
        os.environ["AGENT_TOOLS_MODE"] = mode
        if scope is not None:
            os.environ["AGENT_TOOLS_SCOPE"] = scope
        spec = importlib.util.spec_from_file_location("scope_tools", SOURCE)
        tools = importlib.util.module_from_spec(spec)
        with patch.object(subprocess, "run", side_effect=AssertionError("unexpected process")):
            spec.loader.exec_module(tools)
        tools.vm = Mock(return_value=OK)
        tools.log = Mock()
        return tools

    def invoke(self, tools, code):
        return tools.handle({"method": "tools/call", "params": {
            "name": "run_python", "arguments": {"code": code}}})

    def exit_session(self):
        self.register.assert_called_once()
        callback, *args = self.register.call_args.args
        callback(*args, **self.register.call_args.kwargs)

    def test_default_host_new_directory_per_call(self):
        tools = self.load()
        tools._host_run = Mock(return_value=OK)
        tools._chat_startup()
        for _ in range(2):
            self.assertFalse(self.invoke(tools, "print(1)")["isError"])
        first, second = [Path(c.kwargs["cwd"]) for c in tools._host_run.call_args_list]
        self.assertNotEqual(first, second)
        for path in (first, second):
            self.assertTrue(path.name.startswith("agt-"))
            self.assertFalse(path.exists())
        entry = tools.log.call_args.args[0]
        self.assertEqual(entry["scope"], "call")
        self.assertNotIn("chat_dir_mb", entry)
        self.assertNotIn("container", entry)
        self.register.assert_not_called()

    def test_default_vm_original_commands(self):
        tools = self.load("vm")
        tools._chat_startup()
        tools.run_python("print(1)")
        tools.sample_triage(SHA)
        tools.pyi_extract(SHA, ["entry"])
        base = f"docker run --rm -i {LIMITS} agent-analyzer:2 timeout"
        self.assertEqual(tools.vm.call_args_list, [
            call(f"{base} 30 python -I -", stdin="print(1)", timeout=90),
            call(f"{base} 90 python -I /opt/agent-tools/triage.py /samples/{SHA} 150", stdin=None, timeout=180),
            call(f"{base} 90 python -I /opt/agent-tools/pyi_extract.py /samples/{SHA} entry", stdin=None, timeout=180),
        ])
        self.register.assert_not_called()

    def test_host_chat_reuses_runner_directory_and_cleans_up(self):
        tools = self.load(scope="chat")
        tools._host_run = Mock(return_value=OK)
        tools._chat_startup()
        path = self.root / f"agt-chat-{tools.SESSION}"
        self.assertFalse(path.exists())
        self.invoke(tools, "print(1)")
        (path / "data").write_bytes(b"x" * 1024)
        self.invoke(tools, "print(2)")
        self.assertEqual(tools._host_run.call_count, 2)
        for invocation in tools._host_run.call_args_list:
            self.assertEqual(invocation.args[0][6], str(path))
            self.assertEqual(invocation.kwargs["cwd"], str(path))
            self.assertEqual(invocation.kwargs["env_extra"], dict(TEMP=str(path), TMP=str(path)))
        self.assertEqual([p.name for p in path.iterdir()], ["data"])
        entry = tools.log.call_args.args[0]
        self.assertEqual(entry["scope"], "chat")
        self.assertGreater(entry["chat_dir_mb"], 0)
        self.assertTrue(all(str(path) not in str(value) for value in entry.values()))
        self.exit_session()
        self.assertFalse(path.exists())

    def test_host_chat_real_runner_keeps_file_and_audit_hook(self):
        tools = self.load(scope="chat")
        if not Path(tools.TOOLS_PY).is_file():
            self.skipTest("Chưa có Python trong harness/.venv-tools để chạy py_runner thật")
        written = self.invoke(tools, "with open('note.txt','w') as f: f.write('saved')")
        self.assertFalse(written["isError"], written)
        read = self.invoke(tools, "print(open('note.txt').read())")
        self.assertEqual(read["content"][0]["text"], "saved")
        denied = self.invoke(tools, "open('../outside.txt','w')")
        self.assertTrue(denied["isError"], denied)
        self.assertIn("py_runner:", tools.LAST["blocked"])
        self.assertFalse((self.root / "outside.txt").exists())
        self.exit_session()

    def test_policy_blocks_before_creating_directory(self):
        for scope in ("call", "chat"):
            with self.subTest(scope=scope):
                tools = self.load(scope=scope)
                tools._host_run = Mock()
                self.assertTrue(self.invoke(tools, "import subprocess")["isError"])
                self.assertIn("py_policy:", tools.LAST["blocked"])
                tools._host_run.assert_not_called()
                self.assertIsNone(tools.CHAT_DIR)

    def test_host_chat_quota_is_checked_before_execution(self):
        tools = self.load(scope="chat")
        tools._host_run = Mock(return_value=OK)
        self.assertEqual(tools.CHAT_MAX_BYTES, 512 * 1024 * 1024)
        root = Path(tools._host_chat_dir())
        (root / "sub").mkdir()
        (root / "sub" / "data").write_bytes(b"1234")
        with patch.object(tools, "CHAT_MAX_BYTES", 4):
            self.assertFalse(self.invoke(tools, "print(1)")["isError"])
            (root / "more").write_bytes(b"x")
            denied = self.invoke(tools, "print(2)")
        self.assertTrue(denied["isError"])
        self.assertIn("512 MB", denied["content"][0]["text"])
        tools._host_run.assert_called_once()

    def test_host_startup_only_removes_expired_chat_dirs(self):
        tools = self.load(scope="chat")
        now = 1700000000
        for name, hours in (("agt-chat-old", 25), ("agt-chat-new", 1), ("agt-chat-boundary", 24),
                            ("agt-old", 48), ("other", 48), ("agt-chat-file", 48)):
            path = self.root / name
            if name.endswith("-file"):
                path.touch()
            else:
                path.mkdir()
            stamp = now - hours * 3600
            os.utime(path, (stamp, stamp))
        with patch.object(tools.time, "time", return_value=now), patch.object(sys, "stdin", io.StringIO("")):
            tools.main()
        self.assertEqual({p.name for p in self.root.iterdir()},
                         {"agt-chat-new", "agt-chat-boundary", "agt-old", "other", "agt-chat-file"})

    def test_vm_chat_lifecycle_and_separate_yara(self):
        tools = self.load("vm", "chat")
        name = f"agt-{tools.SESSION}"
        tools.yara_test("rule text")
        tools.vm.assert_called_once_with(
            f"docker run --rm -i {LIMITS} agent-yara:1 timeout 60 python -I /opt/agent-tools/yara_test.py ALL",
            stdin="rule text", timeout=120)
        tools.vm.reset_mock()
        with patch.object(tools.time, "time", return_value=1700000000):
            self.invoke(tools, "print(1)")
        tools.sample_triage(SHA, 12)
        tools.pyi_extract(SHA, ["main"])
        prefix = f"docker exec -i -w /work {name} timeout"
        self.assertEqual(tools.vm.call_args_list, [
            call(f"docker run -d --name {name} --label agt.session={tools.SESSION} --label agt.created=1700000000 "
                 f"{LIMITS} --tmpfs /work:size=512m,uid=65534,gid=65534 -w /work agent-analyzer:2 sleep infinity"),
            call(f"{prefix} 30 python -I -", stdin="print(1)", timeout=90),
            call(f"{prefix} 90 python -I /opt/agent-tools/triage.py /samples/{SHA} 12", stdin=None, timeout=180),
            call(f"{prefix} 90 python -I /opt/agent-tools/pyi_extract.py /samples/{SHA} main", stdin=None, timeout=180),
        ])
        entry = tools.log.call_args.args[0]
        self.assertEqual(entry["container"], name)
        self.assertEqual(entry["scope"], "chat")
        self.exit_session()
        cleanup = tools.vm.call_args.args[0]
        self.assertIn(f"--filter label=agt.session={tools.SESSION}", cleanup)
        self.assertIn(f"then docker rm -f {name}; fi", cleanup)

    def test_vm_chat_missing_recreates_once_and_replays_stdin(self):
        tools = self.load("vm", "chat")
        tools.run_python("print(1)")
        tools.vm.reset_mock()
        tools.vm.side_effect = [MISSING, (0, "", ""), OK, OK]
        self.assertFalse(self.invoke(tools, "print(2)")["isError"])
        first, probe, start, retry = tools.vm.call_args_list
        self.assertIn("docker ps", probe.args[0])
        self.assertTrue(start.args[0].startswith("docker run -d"))
        self.assertEqual(first, retry)
        self.assertEqual(retry.kwargs["stdin"], "print(2)")
        self.assertTrue(tools.LAST["container_recreated"])
        self.assertTrue(tools.log.call_args.args[0]["container_recreated"])
        self.register.assert_called_once()

    def test_vm_chat_stopped_retries_only_once_even_if_retry_fails(self):
        tools = self.load("vm", "chat")
        tools.vm.side_effect = [OK, MISSING, (0, "exited\n", ""), OK, OK, MISSING]
        result = self.invoke(tools, "print(1)")
        self.assertTrue(result["isError"])
        self.assertTrue(tools.LAST["container_recreated"])
        self.assertEqual(tools.vm.call_count, 6)
        self.assertIn(f"docker rm -f {tools.CONTAINER}", tools.vm.call_args_list[3].args[0])
        self.register.assert_called_once()

    def test_vm_chat_never_replays_python_error_in_running_container(self):
        tools = self.load("vm", "chat")
        tools.vm.side_effect = [OK, MISSING, (0, "running\n", "")]
        self.assertTrue(self.invoke(tools, "print(1)")["isError"])
        self.assertNotIn("container_recreated", tools.LAST)
        self.assertEqual(tools.vm.call_count, 3)

    def test_vm_chat_failed_probe_keeps_original_error(self):
        tools = self.load("vm", "chat")
        tools.vm.side_effect = [OK, (1, "", "original failure"), subprocess.TimeoutExpired("ssh", 10)]
        result = self.invoke(tools, "print(1)")
        self.assertTrue(result["isError"])
        self.assertIn("original failure", result["content"][0]["text"])
        self.assertNotIn("container_recreated", tools.LAST)
        self.assertEqual(tools.vm.call_count, 3)

    def test_vm_chat_name_conflict_never_removes_other_container(self):
        tools = self.load("vm", "chat")
        tools.vm.return_value = (125, "", "Conflict: container name already in use")
        self.assertTrue(self.invoke(tools, "print(1)")["isError"])
        tools.vm.assert_called_once()
        self.assertTrue(tools.vm.call_args.args[0].startswith("docker run -d"))
        self.register.assert_not_called()

    def test_vm_chat_startup_once_label_and_ttl_with_timeout(self):
        os.environ["AGENT_TOOLS_CHAT_TTL_H"] = "2"
        tools = self.load("vm", "chat")
        tools.vm.side_effect = subprocess.TimeoutExpired("ssh", 10)
        with patch.object(tools.time, "time", return_value=1700000000), \
                patch.object(sys, "stdin", io.StringIO('{"method":"ping"}\n' * 2)):
            tools.main()
        tools.vm.assert_called_once()
        cleanup = tools.vm.call_args.args[0]
        self.assertIn("docker ps -aq --no-trunc --filter label=agt.session", cleanup)
        self.assertIn('index .Config.Labels "agt.created"', cleanup)
        self.assertIn('if [ "$created" -lt 1699992800 ]; then docker rm -f "$id"', cleanup)
        self.assertLessEqual(tools.vm.call_args.kwargs["timeout"], 10)
        self.register.assert_not_called()


if __name__ == "__main__":
    unittest.main()


class VmStdinTest(unittest.TestCase):
    """ssh không được thừa hưởng stdin của MCP: nếu không, nó nuốt tin JSON-RPC của dsh (lỗi thật 16/12/2026)."""

    def test_vm_without_input_uses_devnull(self):
        import importlib, subprocess as sp
        from unittest import mock
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "harness"))
        with mock.patch.dict(os.environ, {"AGENT_TOOLS_MODE": "vm", "AGENT_TOOLS_SCOPE": "call"}):
            import agent_tools as at
            at = importlib.reload(at)
            with mock.patch.object(at.subprocess, "run", return_value=sp.CompletedProcess([], 0, "", "")) as run:
                at.vm("true")
                self.assertIs(run.call_args.kwargs.get("stdin"), sp.DEVNULL)
                self.assertNotIn("input", run.call_args.kwargs)
                at.vm("cat", stdin="abc")
                self.assertEqual(run.call_args.kwargs.get("input"), "abc")
                self.assertNotIn("stdin", run.call_args.kwargs)
