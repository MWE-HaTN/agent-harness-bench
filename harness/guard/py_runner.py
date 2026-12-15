"""py_runner: chạy code Python của model trên máy thật dưới audit hook (PEP 578) — lớp chặn LÚC CHẠY.

    python -I -X utf8 py_runner.py <file code> <thư mục tạm> <thư mục mẫu>

Chặn (raise PermissionError) khi code:
  * tạo tiến trình (subprocess, os.system/exec/spawn/startfile), gọi DLL (ctypes), mở socket/DNS, sửa registry
  * GHI/xoá/đổi tên file ngoài <thư mục tạm>
  * ĐỌC file ngoài <thư mục mẫu>, <thư mục tạm> và thư mục cài Python (để import được thư viện)
  * lấy frame/đổi audit hook
Audit hook không phải ranh giới bảo mật tuyệt đối (tài liệu Python nói rõ); nó đi kèm py_policy (xét code trước) và luật
"không bao giờ chạy mẫu". Mục tiêu: chặn code sinh ra do lệnh chèn hoặc do model nhầm, như sandbox của Claude Code trên Linux/macOS.
"""
import os, sys

code_path, tmp, samples = sys.argv[1], os.path.realpath(sys.argv[2]), os.path.realpath(sys.argv[3])
roots_read = [tmp, samples] + list({os.path.realpath(p) for p in (sys.prefix, sys.base_prefix, sys.exec_prefix,
                                                                     os.path.dirname(sys.executable)) if p})
roots_read += [os.path.realpath(p) for p in sys.path if p and os.path.isdir(p)]
norm = lambda p: os.path.normcase(os.path.realpath(p))
R = [norm(r) for r in roots_read]
W = norm(tmp)


def inside(p, roots):
    p = norm(p)
    return any(p == r or p.startswith(r.rstrip("\\/") + os.sep) for r in roots)


BLOCK = {"subprocess.Popen", "os.system", "os.exec", "os.posix_spawn", "os.spawn", "os.startfile", "os.fork", "os.forkpty",
         "os.kill", "os.killpg", "ctypes.dlopen", "ctypes.dlsym",
         "socket.connect", "socket.bind", "socket.getaddrinfo", "socket.gethostbyname", "socket.sendto", "socket.sendmsg",
         "socket.__new__", "winreg.CreateKey", "winreg.SetValue", "winreg.DeleteKey", "winreg.OpenKey", "winreg.ConnectRegistry",
         "sys._getframe", "sys.addaudithook", "sys.settrace", "sys.setprofile", "webbrowser.open", "urllib.Request", "http.client.connect",
         "_winapi.CreateProcess", "_winapi.CreateNamedPipe", "os.add_dll_directory", "pickle.find_class"}
WRITE_EVENTS = {"os.remove", "os.rmdir", "os.rename", "os.mkdir", "os.chmod", "os.truncate", "os.link", "os.symlink",
                "shutil.rmtree", "shutil.move", "shutil.copyfile", "shutil.copytree", "shutil.make_archive", "shutil.unpack_archive",
                "os.utime", "os.chown"}
started = False


def hook(event, args):
    if not started:
        return
    if event in BLOCK or event.startswith(("winreg.", "_winapi.")):
        raise PermissionError(f"[rào chắn] chặn '{event}': code trên máy thật không được tạo tiến trình, gọi DLL, dùng mạng hay registry")
    if event == "open":
        path, mode = args[0], (args[1] or "r")
        if isinstance(path, int) or path is None:
            return
        path = os.fsdecode(path)
        writing = any(c in str(mode) for c in "wax+")
        if writing and not inside(path, [W]):
            raise PermissionError(f"[rào chắn] chặn ghi '{path}': chỉ được ghi trong thư mục tạm (đường dẫn tương đối)")
        if not writing and not inside(path, R):
            raise PermissionError(f"[rào chắn] chặn đọc '{path}': chỉ đọc được kho mẫu ({samples}) và thư mục tạm")
    elif event in WRITE_EVENTS:
        for p in args:
            if isinstance(p, (str, bytes, os.PathLike)) and not inside(os.fsdecode(p), [W]):
                raise PermissionError(f"[rào chắn] chặn '{event}' trên '{os.fsdecode(p)}': chỉ được sửa file trong thư mục tạm")
    elif event in ("os.listdir", "os.scandir", "glob.glob"):
        p = args[0] if args else "."
        if isinstance(p, (str, bytes, os.PathLike)) and not inside(os.fsdecode(p) or ".", R):
            raise PermissionError(f"[rào chắn] chặn liệt kê '{os.fsdecode(p)}': chỉ liệt kê được kho mẫu và thư mục tạm")


# Nạp sẵn thư viện phân tích TRƯỚC khi bật hook: capstone/lief/magic nạp DLL của chính chúng lúc import (tin cậy được);
# sau khi bật hook, code của model không nạp thêm DLL nào được (ctypes.dlopen bị chặn; import ctypes bị py_policy chặn).
for _m in ("capstone", "pefile", "lief", "dnfile", "magic", "oletools.olevba", "Crypto.Cipher.ARC4", "cryptography", "yara",
           "PyInstaller.archive.readers"):
    try:
        __import__(_m)
    except Exception:
        pass

with open(code_path, "r", encoding="utf-8") as f:
    src = f.read()
code_obj = compile(src, "<agent>", "exec")
g = {"__name__": "__main__", "__builtins__": __builtins__}
if sys.argv[4:] in (["--text-stdin"], ["--read-streams"], ["--read-paths"]):
    import json
    # Transport only. Never concatenate file contents with executable code.
    raw = sys.stdin.buffer.read(65537)
    if len(raw) > 65536:
        raise ValueError("Text input too large")
    texts = json.loads(raw.decode("utf8"))
    aliases = {}
    if sys.argv[4]=="--read-paths":
        import hashlib
        if texts.get("single") is True:
            (g["SOURCE_TEXT"],) = texts["text"].values()
        aliases, texts = texts["aliases"], texts["text"]
    g["FILES"] = texts.copy()
    if sys.argv[4] in ("--read-streams","--read-paths"):
        import io

        def text_open(file, mode="r", buffering=-1, encoding=None, errors=None, newline=None,
                      closefd=True, opener=None):
            # Only this script namespace has a virtual open. Never resolve a path,
            # delegate to the real open or modify Python's builtins or audit hook.
            if aliases and type(file) is str and file not in texts:
                file = aliases.get(hashlib.sha256(file.replace("\\","/").encode("utf8")).hexdigest())
            codec = "utf-8" if encoding is None else encoding
            if (type(file) is not str or file not in texts or mode not in ("r","rt","tr")
                    or buffering != -1 or opener is not None or closefd is not True
                    or errors not in (None,"strict") or type(codec) is not str
                    or codec.lower() not in ("utf-8","utf8","utf-8-sig","utf_8_sig")):
                raise PermissionError("[rào chắn] chỉ đọc văn bản UTF-8 theo đúng tên có trong FILES")
            buf = io.BufferedReader(io.BytesIO(texts[file].encode("utf8")))
            return io.TextIOWrapper(buf, encoding=codec, newline=newline)

        g["open"] = text_open
os.chdir(tmp)
sys.addaudithook(hook)
started = True
exec(code_obj, g)
