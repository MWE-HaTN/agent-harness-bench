"""py_policy: xét code Python của model TRƯỚC khi chạy trên máy thật -> ("allow" | "ask" | "deny", [lý do]).

Thay cho sandbox hệ điều hành (Windows gốc không có, kể cả Claude Code cũng không có trên Windows). Kết hợp với py_runner.py (audit hook
lúc chạy) — hai lớp độc lập: lớp này cho agent-guard hỏi người dùng sớm, lớp kia chặn thật khi code chạy.
  deny : chạy tiến trình, gọi DLL/ctypes, mạng, nạp module động, exec/eval/compile chuỗi, thoát sandbox bằng thuộc tính đặc biệt,
         pickle/shelve (giải tuần tự = chạy code), đọc nơi chứa khóa, thực thi mẫu.
  ask  : ghi/xoá/đổi tên file mà không chứng minh được là trong thư mục tạm; getattr/setattr với tên không phải hằng.
  allow: còn lại (struct, base64, re, hashlib, zlib, marshal.loads, dis, pefile, capstone, lief, oletools, PyInstaller reader...).
Không phân tích được (lỗi cú pháp) -> deny (fail-closed).
"""
import ast, re

DENY_MODULES = {
    "subprocess", "socket", "ssl", "ctypes", "_ctypes", "cffi", "winreg", "_winreg", "_winapi", "msvcrt", "multiprocessing",
    "concurrent", "pty", "pexpect", "webbrowser", "ftplib", "smtplib", "telnetlib", "poplib", "imaplib", "nntplib", "xmlrpc",
    "http", "requests", "httpx", "aiohttp", "urllib3", "paramiko", "asyncio", "selectors", "select", "win32api", "win32con",
    "win32process", "win32com", "pythoncom", "pywintypes", "wmi", "psutil", "runpy", "importlib", "imp", "code", "codeop",
    "pickle", "_pickle", "cPickle", "dill", "shelve", "joblib", "cloudpickle", "pydoc", "sysconfig", "site", "zipimport", "pdb",
    "bdb", "faulthandler", "signal", "mmap", "resource", "pwd", "grp", "fcntl", "termios", "tty", "crypt", "spwd", "readline",
    "rlcompleter", "tkinter", "turtle", "smtpd", "socketserver", "wsgiref", "cgi", "cgitb", "urllib.request", "urllib.response",
    "urllib.error", "urllib.robotparser", "email.mime", "uuid"}
ALLOW_SUBMODULES = {"urllib.parse"}
DENY_CALLS = {"exec", "eval", "compile", "__import__", "breakpoint", "help", "open_code"}
DENY_ATTRS = {"__subclasses__", "__globals__", "__builtins__", "__bases__", "__base__", "__mro__", "__getattribute__", "__reduce__",
              "__reduce_ex__", "__loader__", "__spec__", "__code__", "__closure__", "f_globals", "f_builtins", "f_locals", "f_back",
              "gi_frame", "cr_frame", "ag_frame", "tb_frame", "_getframe", "settrace", "setprofile", "addaudithook", "FunctionType",
              "LambdaType", "MethodType", "CodeType", "load_module", "exec_module", "system", "popen", "startfile", "spawnl",
              "spawnle", "spawnlp", "spawnv", "spawnve", "spawnvp", "execl", "execle", "execlp", "execv", "execve", "execvp",
              "execvpe", "fork", "forkpty", "kill", "killpg", "posix_spawn", "add_dll_directory", "putenv", "unsetenv", "setuid",
              "setgid", "chroot", "CDLL", "WinDLL", "OleDLL", "windll", "cdll", "LoadLibrary"}
WRITE_ATTRS = {"remove", "unlink", "rmdir", "removedirs", "rename", "renames", "replace", "chmod", "chown", "lchmod", "truncate",
               "link", "symlink", "rmtree", "move", "copy", "copy2", "copyfile", "copytree", "make_archive", "unpack_archive",
               "write_text", "write_bytes", "touch", "mkdir", "makedirs", "extractall", "extract", "hardlink_to", "symlink_to"}
SECRET = re.compile(r"\.ssh|\.aws|\.gnupg|\.kube|\.azure|\.dsh|huggingface|\.netrc|\.git-credentials|\.npmrc|\.pypirc|\.claude|"
                    r"credentials|Login Data|Cookies|Local State|\\Protect|\.kdbx|id_rsa|id_ed25519|\.pem\b|\.pfx\b|\.p12\b|\.env\b", re.I)


def _modname(node):
    if isinstance(node, ast.Import):
        return [a.name for a in node.names]
    if isinstance(node, ast.ImportFrom):
        base = node.module or ""
        return [base] + [f"{base}.{a.name}" for a in node.names]
    return []


def _denied_module(name, node, allow_modules):
    # Hook DNS giả chỉ thay các hàm của socket, không thay module native _socket.
    if "socket" in allow_modules and (name.partition(".")[0] == "_socket" or name == "socket._socket"):
        return True
    if isinstance(node, ast.ImportFrom):
        # Với "from socket import *", so tên module nguồn, không so "socket.*".
        if not node.level and node.module in allow_modules:
            return False
    elif name in allow_modules:
        return False
    if name in ALLOW_SUBMODULES:
        return False
    parts = name.split(".")
    return any(".".join(parts[:i]) in DENY_MODULES for i in range(1, len(parts) + 1))


def _relative_literal(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        p = node.value.replace("\\", "/")
        return not (p.startswith("/") or re.match(r"^[A-Za-z]:", p) or ".." in p.split("/") or p.startswith("~"))
    return False


def check(code, allow_modules=frozenset()):
    """-> (quyết định, [lý do])"""
    try:
        tree = ast.parse(code or "")
    except SyntaxError as e:
        return "deny", [f"code không phân tích được (lỗi cú pháp dòng {e.lineno}) — rào chắn không cho chạy khi chưa kiểm được"]
    deny, ask = [], []
    deny_attrs = DENY_ATTRS | {"_socket"} if "socket" in allow_modules else DENY_ATTRS
    for n in ast.walk(tree):
        for m in _modname(n):
            if m and _denied_module(m, n, allow_modules):
                deny.append(f"nạp module '{m}' (tiến trình/mạng/DLL/nạp động/giải tuần tự không an toàn)")
        if isinstance(n, ast.Call):
            f = n.func
            name = f.id if isinstance(f, ast.Name) else (f.attr if isinstance(f, ast.Attribute) else "")
            if name in DENY_CALLS:
                deny.append(f"gọi {name}() — không chạy code động")
            if name in ("getattr", "setattr", "delattr") and len(n.args) >= 2:
                a = n.args[1]
                if isinstance(a, ast.Constant) and isinstance(a.value, str):
                    if a.value.startswith("__") or a.value in deny_attrs:
                        deny.append(f"{name}(..., '{a.value}')")
                else:
                    ask.append(f"{name}() với tên thuộc tính không phải hằng")
            if name == "open" and isinstance(f, ast.Name):
                mode = n.args[1] if len(n.args) > 1 else next((k.value for k in n.keywords if k.arg == "mode"), None)
                mval = mode.value if isinstance(mode, ast.Constant) and isinstance(mode.value, str) else ("r" if mode is None else "?")
                if any(c in mval for c in "wax+?") and not (n.args and _relative_literal(n.args[0])):
                    ask.append("open() ghi file mà đường dẫn không phải đường dẫn tương đối cố định (thư mục tạm)")
            if isinstance(f, ast.Attribute) and f.attr in WRITE_ATTRS:
                tgt = n.args[0] if n.args else None
                if not (tgt is not None and _relative_literal(tgt) and f.attr not in ("rmtree", "move")):
                    ask.append(f".{f.attr}() — ghi/xoá/đổi tên file ngoài thư mục tạm?")
        if isinstance(n, ast.Attribute) and n.attr in deny_attrs:
            deny.append(f"thuộc tính '{n.attr}' (chạy tiến trình/thoát sandbox)")
        if isinstance(n, ast.Name) and n.id in ("__builtins__", "__loader__", "__spec__"):
            deny.append(f"tên '{n.id}'")
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and SECRET.search(n.value):
            deny.append(f"chuỗi trỏ tới nơi chứa khóa/bí mật: '{n.value[:60]}'")
    uniq = lambda xs: list(dict.fromkeys(xs))
    if deny:
        return "deny", uniq(deny)[:6]
    if ask:
        return "ask", uniq(ask)[:6]
    return "allow", []


if __name__ == "__main__":
    import sys
    d, why = check(sys.stdin.read())
    print(d, why)
