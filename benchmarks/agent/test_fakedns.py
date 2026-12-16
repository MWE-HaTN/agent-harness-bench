"""Kiểm thử DNS giả ngoại tuyến, không cần Docker, VM hay quyền quản trị."""
import _socket
import atexit
import hashlib
import importlib.util
import ipaddress
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
import venv


ROOT = Path(__file__).resolve().parents[2]
DNS = ROOT / "harness/tools/fakedns.py"
SITE = ROOT / "scripts/optional-vm/sitecustomize.py"
HOOKS = ("getaddrinfo", "gethostbyname", "gethostbyname_ex", "gethostbyaddr", "getnameinfo")


def load(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ResolverTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, AGENT_FAKEDNS="1"))
        forbidden = Mock(side_effect=AssertionError("Không được phân giải thật hoặc mở socket"))
        for module in (socket, _socket):
            self.enterContext(patch.multiple(module, **{k: forbidden for k in (*HOOKS, "socket")}))
        self.addCleanup(forbidden.assert_not_called)
        self.dns = load(DNS)
        with patch.object(atexit, "register") as register:
            self.dns.install()
            self.dns.install()
            register.assert_called_once_with(self.dns._report)

    def test_normalized_addresses_and_reverse(self):
        ip = socket.gethostbyname("c2.example")
        digest = hashlib.sha256(b"c2.example").digest()
        self.assertEqual(ip, f"192.0.2.{1 + int.from_bytes(digest, 'big') % 254}")
        for host in ("c2.example", "C2.Example.", b"C2.EXAMPLE"):
            self.assertEqual(socket.gethostbyname(host), ip)
            self.assertEqual(socket.gethostbyname_ex(host), ("c2.example", [], [ip]))
        self.assertEqual(socket.gethostbyaddr(ip), ("c2.example", [], [ip]))
        self.assertEqual(socket.getnameinfo((ip, 80), 0), ("c2.example", "http"))
        flags = socket.NI_NUMERICHOST | socket.NI_NUMERICSERV
        self.assertEqual(socket.getnameinfo((ip, 80), flags), (ip, "80"))
        self.assertEqual(list(self.dns._queries), ["c2.example"])
        self.assertEqual(socket.gethostbyname("LOCALHOST."), "127.0.0.1")

    def test_families_transport_and_canonical_name(self):
        rows = socket.getaddrinfo("C2.example.", "443", socket.AF_UNSPEC,
                                  socket.SOCK_STREAM, flags=socket.AI_CANONNAME)
        self.assertEqual(len(rows), 2)
        v4, v6 = rows
        ip = socket.gethostbyname("c2.example")
        self.assertEqual(v4, (socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP,
                              "c2.example", (ip, 443)))
        ip6 = v6[4][0]
        self.assertIn(ipaddress.ip_address(ip6), ipaddress.ip_network("2001:db8::/32"))
        self.assertEqual(v6, (socket.AF_INET6, socket.SOCK_STREAM, socket.IPPROTO_TCP,
                              "", (ip6, 443, 0, 0)))
        self.assertEqual(socket.getaddrinfo("c2.example", "domain", socket.AF_INET6,
                                            proto=socket.IPPROTO_UDP),
                         [(socket.AF_INET6, socket.SOCK_DGRAM, socket.IPPROTO_UDP,
                           "", (ip6, 53, 0, 0))])
        self.assertEqual(socket.getnameinfo(v6[4], socket.NI_NUMERICSERV), ("c2.example", "443"))
        self.assertEqual(socket.gethostbyaddr(ip6), ("c2.example", [], [ip6]))

    def test_literals_passive_and_numeric_flags(self):
        for ip, af in (("198.51.100.7", socket.AF_INET), ("2001:DB8::AB", socket.AF_INET6)):
            self.assertEqual(socket.gethostbyname(ip), ip)
            rows = socket.getaddrinfo(ip, None, flags=socket.AI_NUMERICHOST)
            self.assertTrue(rows)
            for row in rows:
                self.assertEqual((row[0], row[4][:2]), (af, (ip, 0)))
            self.assertEqual(socket.gethostbyaddr(ip), (ip, [], [ip]))
        mapped = socket.getaddrinfo("192.0.2.7", 80, socket.AF_INET6, flags=socket.AI_V4MAPPED)
        self.assertEqual(mapped[0][4], ("::ffff:192.0.2.7", 80, 0, 0))
        passive = socket.getaddrinfo(None, 80, type=socket.SOCK_DGRAM, flags=socket.AI_PASSIVE)
        self.assertEqual([r[4] for r in passive], [("0.0.0.0", 80), ("::", 80, 0, 0)])
        with self.assertRaises(socket.gaierror):
            socket.getaddrinfo("a.example", 80, flags=socket.AI_NUMERICHOST)
        with self.assertRaises(socket.gaierror):
            socket.getaddrinfo("a.example", "http", flags=socket.AI_NUMERICSERV)
        with self.assertRaises(socket.gaierror):
            socket.getaddrinfo("a.example", 80, type=socket.SOCK_STREAM, proto=socket.IPPROTO_UDP)
        self.assertFalse(self.dns._queries)

    def test_mapped_addresses_and_errors(self):
        rows = socket.getaddrinfo("mapped.example", 80, socket.AF_INET6, socket.SOCK_STREAM,
                                  flags=socket.AI_V4MAPPED | socket.AI_ALL)
        self.assertEqual(len(rows), 2)
        self.assertTrue(rows[1][4][0].startswith("::ffff:192.0.2."))
        self.assertEqual(socket.getnameinfo(rows[1][4], socket.NI_NAMEREQD), ("mapped.example", "http"))
        with self.assertRaises(socket.gaierror):
            socket.getnameinfo(("198.51.100.1", 80), socket.NI_NAMEREQD)
        for options, error in ((dict(family=9999), socket.EAI_FAMILY),
                               (dict(type=9999), socket.EAI_SOCKTYPE),
                               (dict(flags=1 << 29), socket.EAI_BADFLAGS)):
            with self.assertRaises(socket.gaierror) as exc:
                socket.getaddrinfo("invalid.example", 80, **options)
            self.assertEqual(exc.exception.errno, error)
        self.assertEqual(list(self.dns._queries), ["mapped.example"])

    def test_name_limits(self):
        valid = ".".join(["a" * 63] * 3 + ["b" * 61])
        for name in (valid + "b", "x" * 64 + ".example"):
            for func in (socket.gethostbyname, socket.gethostbyname_ex,
                         lambda s: socket.getaddrinfo(s, 80)):
                with self.assertRaises(socket.gaierror) as exc:
                    func(name)
                self.assertEqual(exc.exception.errno, socket.EAI_NONAME)
        self.assertFalse(self.dns._queries)
        self.assertTrue(socket.gethostbyname(valid + ".").startswith("192.0.2."))

    def test_storage_cap(self):
        for i in range(505):
            socket.gethostbyname(f"{i}.example")
        self.assertEqual(list(self.dns._queries), [f"{i}.example" for i in range(500)])
        socket.gethostbyname("504.EXAMPLE.")
        self.assertEqual(len(self.dns._overflow), 5)


class StartupTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.dict(os.environ))
        os.environ.pop("AGENT_FAKEDNS", None)

    def child(self, code, *, python=None):
        # -I bỏ PYTHONPATH. Các test stderr dùng -S và nhập sitecustomize thủ công
        # từ bản sao tạm. Test venv bên dưới để chính Python nạp site như trong image.
        args = [python or sys.executable, "-I"]
        if python is None:
            for path in (DNS, SITE):
                shutil.copyfile(path, self.root / path.name)
            args.append("-S")
            code = f"import sys; sys.path.insert(0, {str(self.root)!r}); import sitecustomize\n" + code
        proc = subprocess.run([*args, "-c", code], capture_output=True, encoding="utf-8", timeout=30)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return proc

    def test_exit_order_deduplication_and_truncation(self):
        proc = self.child("""
import socket, fakedns
assert socket.gethostbyname is fakedns.gethostbyname
fakedns.install()
for i in range(503):
    socket.gethostbyname(f'n{i}.example')
    socket.gethostbyname(f'N{i}.EXAMPLE.')
""")
        self.assertEqual(proc.stdout, "")
        self.assertEqual(len(proc.stderr.splitlines()), 1)
        self.assertTrue(proc.stderr.startswith("⟦DNS giả⟧ 503 tên được hỏi (IP tài liệu, không có mạng thật): "))
        entries = proc.stderr.strip().split(": ", 1)[1].split(", ")
        self.assertEqual([s.split(" → ")[0] for s in entries[:-1]], [f"n{i}.example" for i in range(50)])
        self.assertEqual(proc.stderr.count(" → 192.0.2."), 50)
        self.assertEqual(entries[-1], "... và 453 tên khác")

    def test_quiet_without_names(self):
        self.assertEqual(self.child("pass").stderr, "")
        proc = self.child("""
import socket, fakedns
assert socket.getaddrinfo is fakedns.getaddrinfo
socket.getaddrinfo("2001:db8::1", 42)
socket.gethostbyaddr("192.0.2.1")
""")
        self.assertEqual(proc.stderr, "")

    def test_disabled_leaves_functions_intact(self):
        os.environ["AGENT_FAKEDNS"] = "0"
        proc = self.child(f"""
import socket, fakedns
for attr in {HOOKS!r}:
    assert getattr(socket, attr) is not getattr(fakedns, attr)
""")
        self.assertEqual(proc.stderr, "")

    def test_sitecustomize_ignores_install_error(self):
        broken = Mock()
        broken.install.side_effect = RuntimeError("hook unavailable")
        with patch.dict(sys.modules, fakedns=broken), patch.object(sys, "stderr") as stderr:
            load(SITE)
            broken.install.assert_called_once_with()
            stderr.write.assert_not_called()

    def test_isolated_python_loads_sitecustomize(self):
        try:
            venv.EnvBuilder(with_pip=False).create(self.root)
        except OSError as exc:
            self.skipTest(f"Không tạo được venv tạm trên máy này: {exc}")
        python = self.root / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        probe = self.child("import json, sysconfig; print(json.dumps(sysconfig.get_path('purelib')))", python=python)
        packages = Path(json.loads(probe.stdout)).resolve()
        if not packages.is_relative_to(self.root):
            self.skipTest("site-packages nằm ngoài venv tạm, không ghi vào Python hệ thống")
        for path in (DNS, SITE):
            shutil.copyfile(path, packages / path.name)
        proc = self.child(f"""
import sys, socket
from pathlib import Path
assert sys.flags.isolated and not sys.flags.no_site
assert Path(sys.modules["sitecustomize"].__file__).resolve() == Path({str(packages / SITE.name)!r})
assert socket.gethostbyname is sys.modules["fakedns"].gethostbyname
print(socket.gethostbyname("venv.example"))
""", python=python)
        self.assertTrue(proc.stdout.startswith("192.0.2."))
        self.assertEqual(proc.stderr, "⟦DNS giả⟧ 1 tên được hỏi (IP tài liệu, không có mạng thật): "
                         f"venv.example → {proc.stdout.strip()}\n")


class GuardTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ))
        os.environ.pop("AGENT_GUARD_PY_SANDBOX", None)
        self.enterContext(patch.object(sys, "path", sys.path.copy()))
        self.guard = load(ROOT / "harness/guard/fs_guard.py")

    def decision(self, code):
        return self.guard.decide({"tool_name": "mcp__agent_tools__run_python",
                                  "tool_input": {"code": code}})[0]

    def test_socket_requires_explicit_vm_fakedns(self):
        self.assertEqual(self.decision("import socket"), "deny")
        for mode in ("host", "vm", "", "vm-fakedns-typo"):
            with self.subTest(mode=mode):
                os.environ["AGENT_GUARD_PY_SANDBOX"] = mode
                self.assertEqual(self.decision("import socket"), "deny")
                self.assertEqual(self.decision("from socket import *"), "deny")

    def test_vm_fakedns_allows_socket_imports(self):
        os.environ["AGENT_GUARD_PY_SANDBOX"] = "vm-fakedns"
        # Dấu * chỉ lấy các tên công khai từ chính module socket.
        for code in ("import socket; socket.gethostbyname('a.example')",
                     "import socket as s", "from socket import getaddrinfo as lookup",
                     "from socket import *"):
            with self.subTest(code=code):
                self.assertIsNone(self.decision(code))

    def test_vm_fakedns_keeps_other_restrictions(self):
        os.environ["AGENT_GUARD_PY_SANDBOX"] = "vm-fakedns"
        for code in ("import _socket", "from _socket import gethostbyname", "from socket import _socket",
                     "import socket; socket._socket", "import socket; getattr(socket, '_socket')",
                     "import socket.submodule", "from .socket import *",
                     "import ssl", "import socketserver", "import asyncio", "import socket, ssl",
                     "import subprocess", "import ctypes", "exec('pass')", "eval('1')",
                     "__import__('socket')", "import socket; exec('pass')"):
            with self.subTest(code=code):
                self.assertEqual(self.decision(code), "deny")
        self.assertEqual(self.decision("import socket; open(path, 'w')"), "ask")

    def test_host_policy_ignores_guard_sandbox(self):
        os.environ.update(AGENT_GUARD_PY_SANDBOX="vm-fakedns", AGENT_TOOLS_MODE="host",
                          AGENT_TOOLS_FAKEDNS="1")
        tools = load(ROOT / "harness/agent_tools.py")
        with patch.object(tools, "_host_run") as run:
            result = tools.host_run_python("import socket", 1)
            run.assert_not_called()
        self.assertIn("Bị rào chắn chặn", result)
        self.assertIn("module 'socket'", tools.LAST["blocked"])


class DescriptionTests(unittest.TestCase):
    def description(self):
        tools = load(ROOT / "harness/agent_tools.py")
        return next(t["description"] for t in tools.handle({"method": "tools/list"})["tools"]
                    if t["name"] == "run_python")

    def test_dns_description_only_for_opted_in_vm(self):
        for mode in ("host", "vm"):
            for scope in ("call", "chat"):
                with self.subTest(mode=mode, scope=scope), patch.dict(
                        os.environ, AGENT_TOOLS_MODE=mode, AGENT_TOOLS_SCOPE=scope,
                        AGENT_TOOLS_PYTHON_CONTRACT="", AGENT_TOOLS_ARTIFACTS=""):
                    os.environ.pop("AGENT_TOOLS_FAKEDNS", None)
                    default = self.description()
                    self.assertIn("subprocess/socket/ctypes", default)
                    self.assertNotIn("192.0.2.x", default)
                    os.environ["AGENT_TOOLS_FAKEDNS"] = "0"
                    self.assertEqual(self.description(), default)
                    os.environ["AGENT_TOOLS_FAKEDNS"] = "1"
                    enabled = self.description()
                    if mode == "host":
                        self.assertEqual(enabled, default)
                    else:
                        self.assertNotIn("subprocess/socket/ctypes", enabled)
                        for phrase in ("192.0.2.x", "2001:db8::", "không kết nối", "cuối stderr"):
                            self.assertIn(phrase, enabled)


if __name__ == "__main__":
    unittest.main()
