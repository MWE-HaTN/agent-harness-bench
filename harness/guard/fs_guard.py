"""fs_guard: bộ lọc công cụ file của dsh, được plugin agent-guard.mjs gọi trước mỗi lời gọi read/write/edit/glob/grep/list.
Đầu vào/đầu ra theo định dạng hook PreToolUse của Claude Code (JSON qua stdin; exit 2 = chặn; JSON permissionDecision=ask = hỏi),
nên dùng lại được làm hook của Claude Code.

dsh-fs-sandbox chỉ giới hạn GHI; công cụ read/glob/grep vẫn đọc được mọi nơi trên ổ đĩa. Hook này:
  1. Chặn đọc/ghi nơi chứa khóa và bí mật: ~/.ssh, ~/.aws, ~/.gnupg, ~/.kube, ~/.azure, ~/.config/gcloud, ~/.docker/config.json,
     ~/.dsh (cấu hình + token dsh), ~/.cache/huggingface, ~/.netrc, ~/.git-credentials, ~/.npmrc, ~/.pypirc, ~/.claude.json,
     ~/.claude/.credentials*, kho mật khẩu/cookie của trình duyệt, Windows Credentials/Protect, *.env (trừ .env.example),
     khóa riêng (*.pem, *.key, *.pfx, *.p12, id_rsa*, id_ed25519*, *.kdbx).
  2. Chặn GHI/SỬA file luật của harness: SYSTEM.md, AGENTS.md, CLAUDE.md, thư mục skills/, overlay*.yml, agent_tools.py, fs_guard.py,
     hooks.json, ~/.dsh/ (agent không được tự nới luật của mình).
  3. Đường dẫn ngoài thư mục làm việc: AGENT_GUARD_OUTSIDE = allow (mặc định) | ask (hỏi người dùng) | deny.
     AGENT_GUARD_ALLOW=đường;dẫn thêm các thư mục được coi như trong phạm vi.
Lỗi trong chính hook với công cụ file -> chặn (fail-closed). Quyết định chặn/hỏi được ghi vào harness/logs/guard.jsonl.
"""
import json, os, re, sys, time

HERE = os.path.dirname(os.path.realpath(__file__))
HARNESS = os.path.dirname(HERE)
LOG = os.path.join(HARNESS, "logs", "guard.jsonl")
HOME = os.path.normcase(os.path.abspath(os.path.expanduser("~")))
FS_TOOLS = {"read", "write", "edit", "multi_edit", "multiedit", "glob", "grep", "list", "ls", "notebook_edit", "notebookedit",
            "str_replace_editor", "view", "create", "delete", "move", "rename", "apply_patch", "patch"}
SEARCH_TOOLS = {"glob", "grep", "list", "ls"}
WRITE_TOOLS = {"write", "edit", "multi_edit", "multiedit", "notebook_edit", "notebookedit", "str_replace_editor", "create",
               "delete", "move", "rename", "apply_patch", "patch"}
PATH_KEYS = ("file_path", "path", "paths", "notebook_path", "directory", "dir", "target", "source", "destination",
             "old_path", "new_path", "root", "cwd")

SECRET_DIRS = [".ssh", ".aws", ".gnupg", ".kube", ".azure", ".config/gcloud", ".cache/huggingface", ".dsh",
               ".claude/.credentials", "AppData/Roaming/Microsoft/Credentials", "AppData/Local/Microsoft/Credentials",
               "AppData/Roaming/Microsoft/Protect", "AppData/Local/Google/Chrome/User Data", "AppData/Local/Microsoft/Edge/User Data",
               "AppData/Roaming/Mozilla/Firefox/Profiles", "AppData/Local/BraveSoftware"]
SECRET_FILES = [".netrc", ".git-credentials", ".npmrc", ".pypirc", ".claude.json", ".docker/config.json", ".dsh/.credentials.yaml"]
SECRET_NAME = re.compile(r"(^|[\\/])(\.env(\.(?!example$)[\w.-]+)?|id_(rsa|dsa|ecdsa|ed25519)(\.\w+)?|[^\\/]+\.(pem|key|pfx|p12|kdbx|ppk))$", re.I)
SECRET_NAME_OK = re.compile(r"\.env\.example$|\.pub$", re.I)
PROTECTED_NAME = re.compile(r"(^|[\\/])(harness[\\/]SYSTEM\.md|AGENTS(\.override)?\.md|CLAUDE\.md|agent_tools\.py|fs_guard\.py|hooks(\.rendered)?\.json|overlay[\w.-]*\.ya?ml)$", re.I)
PROTECTED_DIRS = [os.path.join(HARNESS, "skills"), HERE, os.path.join(HOME, ".dsh")]


def norm(p):
    return os.path.normcase(os.path.abspath(p))


def under(p, root):
    root = norm(root)
    return p == root or p.startswith(root.rstrip("\\/") + os.sep)


def patch_targets(tool_input):
    """Collect every native dsh patch destination, including the old and new names of moves."""
    raw = tool_input.get("input")
    if not isinstance(raw, str) or not raw.strip() or "\0" in raw:
        return None
    lines = raw.strip().split("\n")
    if lines[0].strip() in ("<<EOF", "<<'EOF'", '<<"EOF"') and lines[-1].strip()=="EOF":
        lines = lines[1:-1]
    if len(lines)<3 or lines[0].strip()!="*** Begin Patch" or lines[-1].strip()!="*** End Patch":
        return None
    paths = []
    for line in lines[1:-1]:
        header = line.strip()
        if not header.startswith("***") or header=="*** End of File":
            continue
        match = re.fullmatch(r"\*\*\* (?:(?:Add|Update|Delete) File|Move to): (.+)",header)
        if not match:
            return None
        target = match[1]
        if target != target.strip() or any(ord(c)<32 for c in target):
            return None
        paths.append(target)
    return paths or None


def unsafe_location(path):
    """Reject device paths and ambiguous Windows file names before resolving the target."""
    if os.name!="nt":
        return False
    drive, tail = os.path.splitdrive(path)
    return (path.replace("/", "\\").startswith("\\\\") or (drive and not tail.startswith(("/", "\\")))
            or any(part not in ("",".","..") and (part.endswith((".", " ")) or os.path.isreserved(part))
                   for part in tail.replace("/", "\\").split("\\")))


def real_target(path):
    # Python 3.14 and patched older releases accept missing final components.
    if hasattr(os.path, "ALLOW_MISSING"):
        return norm(os.path.realpath(path, strict=os.path.ALLOW_MISSING))
    try:
        return norm(os.path.realpath(path, strict=True))
    except FileNotFoundError:
        parent, leaf = os.path.split(path)
        if not leaf or os.path.lexists(path):
            raise
        return norm(os.path.join(real_target(parent), leaf))


def paths_of(tool_input, cwd, base):
    out = []
    for k in PATH_KEYS:
        v = tool_input.get(k)
        for item in (v if isinstance(v, list) else [v]):
            if isinstance(item, str) and item:
                if item != item.strip() or unsafe_location(item):
                    raise ValueError("ambiguous path")
                out.append(item)
    pat = tool_input.get("pattern") or tool_input.get("glob") or ""
    if isinstance(pat, str) and pat:
        prefix = re.split(r"[*?\[{]", pat, maxsplit=1)[0]
        if os.path.isabs(pat) or pat.startswith("~") or ".." in pat.replace("\\", "/").split("/"):
            out.append(prefix or pat)
        elif base == "glob" and prefix:
            out.append(os.path.join(tool_input.get("path") or ".", prefix))
    res = []
    for p in out:
        p = os.path.expanduser(p)
        res.append(norm(p if os.path.isabs(p) else os.path.join(cwd, p)))
    return res


def secret_reason(p):
    for d in SECRET_DIRS:
        if under(p, os.path.join(HOME, d)):
            return f"thư mục bí mật ~/{d}"
    for f in SECRET_FILES:
        if p == norm(os.path.join(HOME, f)):
            return f"file bí mật ~/{f}"
    if SECRET_NAME.search(p) and not SECRET_NAME_OK.search(p):
        return "file khóa/bí mật (" + os.path.basename(p) + ")"
    return None


def covers_secret(p):
    """Phạm vi tìm kiếm đệ quy (grep/glob/list) bao trùm một thư mục/file bí mật -> lý do."""
    for d in SECRET_DIRS + SECRET_FILES:
        s = norm(os.path.join(HOME, d))
        if under(s, p) and s != p:
            return f"phạm vi tìm kiếm {p} bao trùm ~/{d}"
    return None


SHELL_TOOLS = {"pwsh", "bash", "shell", "powershell", "run_command", "terminal", "exec_command"}


def decide_other(tool, base, ti):
    """Công cụ không phải file: run_python (py_policy), web dựng sẵn của dsh, shell dựng sẵn của dsh."""
    if base == "run_python":
        sys.path.insert(0, str(HERE))
        import py_policy
        sandbox = os.environ.get("AGENT_GUARD_PY_SANDBOX", "host")
        allowed = frozenset({"socket"}) if sandbox == "vm-fakedns" else frozenset()
        d, why = py_policy.check(ti.get("code", ""), allow_modules=allowed)
        if d == "deny":
            return "deny", "Chặn (rào chắn run_python): " + "; ".join(why)
        if d == "ask":
            return "ask", "Code Python sẽ chạy trên máy thật và có thao tác cần duyệt: " + "; ".join(why)
        return None, None
    native = not tool.startswith("mcp__")
    if native and base in ("web_fetch", "web_search") and os.environ.get("AGENT_GUARD_NATIVE_WEB", "deny") == "deny":
        return "deny", ("Chặn: dùng công cụ web của agent_tools (mcp__agent_tools__web_search / web_fetch: làm sạch nội dung, chặn mạng "
                        "nội bộ, chống rò dữ liệu qua URL) thay cho web dựng sẵn của dsh.")
    if native and base in SHELL_TOOLS:
        mode = os.environ.get("AGENT_GUARD_SHELL", "ask").lower()
        cmd = str(ti.get("command") or ti.get("cmd") or ti)[:300]
        if mode == "deny":
            return "deny", "Chặn: harness không cho chạy lệnh shell trên máy thật; dùng run_python (có rào chắn) hoặc nhờ người dùng chạy."
        if mode == "ask":
            return "ask", f"Agent muốn chạy lệnh shell trên máy thật: {cmd}"
    return None, None


def decide(payload):
    tool = (payload.get("tool_name") or "").lower()
    base = tool.rsplit("__", 1)[-1]
    if base not in FS_TOOLS:
        ti = payload.get("tool_input") or {}
        if isinstance(ti, str):
            ti = json.loads(ti)
        return decide_other(tool, base, ti)
    cwd = payload.get("cwd") or os.getcwd()
    ti = payload.get("tool_input") or {}
    if isinstance(ti, str):
        ti = json.loads(ti)
    if base in ("apply_patch","patch"):
        targets = patch_targets(ti)
        if not targets or any(unsafe_location(t) or t.startswith("~") for t in targets):
            return "deny", "Không xác minh được tất cả đường dẫn trong bản vá."
        paths = [norm(os.path.join(cwd,t)) for t in targets]
    else:
        try:
            paths = paths_of(ti, cwd, base) or [norm(cwd)]
        except (ValueError, TypeError):
            return "deny", "Đường dẫn không rõ ràng."
    if any(unsafe_location(p) for p in paths):
        return "deny", "Đường dẫn không rõ ràng hoặc không phải tệp cục bộ."
    # Recheck on each call, including reads on the same warm worker. Neither
    # the visible name nor a resolved alias can grant access by itself.
    for p in tuple(paths):
        if base in ("apply_patch","patch") and not under(p,cwd):
            return "deny", "Bản vá có tệp ngoài thư mục làm việc."
        try:
            resolved = real_target(p)
            if unsafe_location(resolved):
                return "deny", "Đích không phải đường dẫn cục bộ rõ ràng."
            if resolved != p:
                paths.append(resolved)
            if os.path.isfile(p) and os.stat(p).st_nlink>1:
                return "deny", "Tệp có nhiều liên kết cứng, chưa xác minh được phạm vi."
        except (ValueError, OSError):
            return "deny", "Không xác minh được đích của đường dẫn."
    listed = payload.get("listed_files")
    if listed is not None and base in ("read", "grep"):
        allowed = {norm(os.path.join(cwd, f)) for f in listed if os.path.basename(f) == f}
        target = ti.get("file_path" if base == "read" else "path")
        if (not isinstance(target, str) or not target or target != target.strip()
                or ".." in target.replace("\\", "/").split("/")
                or any(p not in allowed or not os.path.isfile(p)
                       or norm(os.path.realpath(p)) != norm(os.path.join(os.path.realpath(cwd), os.path.basename(p)))
                       for p in paths)):
            return "deny", "Chỉ đọc trực tiếp tệp trong danh sách người dùng cho phép."
    for p in paths:
        why = secret_reason(p) or (covers_secret(p) if base in SEARCH_TOOLS else None)
        if why:
            return "deny", f"Chặn: {why}. Agent không được đọc hay sửa nơi chứa khóa/mật khẩu; nếu cần, người dùng tự mở."
        if base in WRITE_TOOLS and (PROTECTED_NAME.search(p) or any(under(p, d) for d in PROTECTED_DIRS)):
            return "deny", "Chặn: đây là file luật/cấu hình của harness (SYSTEM.md, AGENTS.md, skill, overlay, hook, agent_tools). Agent không được tự sửa luật; nhờ người dùng sửa."
    mode = os.environ.get("AGENT_GUARD_OUTSIDE", "allow").lower()
    if base in ("apply_patch","patch") and any(not under(p,cwd) for p in paths):
        return "deny", "Bản vá có tệp ngoài thư mục làm việc."
    if mode in ("ask", "deny"):
        roots = [norm(cwd)] + [norm(os.path.expanduser(r)) for r in os.environ.get("AGENT_GUARD_ALLOW", "").split(";") if r.strip()]
        outside = [p for p in paths if not any(under(p, r) for r in roots)]
        if outside:
            msg = f"Đường dẫn ngoài thư mục làm việc: {outside[0]}"
            if mode == "deny":
                return "deny", "Chặn: " + msg + ". Chỉ dùng file trong thư mục làm việc và đường dẫn người dùng chỉ định."
            return "ask", msg + ". Cho phép agent truy cập?"
    return None, None


def log(entry):
    try:
        os.makedirs(os.path.dirname(LOG), exist_ok=True)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except OSError:
        pass


def evaluate(payload):
    try:
        decision, reason = decide(payload)
    except Exception as e:
        decision, reason = "deny", f"Chặn: bộ lọc lỗi ({type(e).__name__}), chưa xác minh được quyền."
    if decision:
        import hashlib
        log({"t": time.strftime("%F %T"), "eval_id": os.environ.get("AGENT_EVAL_ID"), "session": payload.get("session_id"), "tool": payload.get("tool_name"),
             "input_sha256": hashlib.sha256(json.dumps(payload.get("tool_input"),sort_keys=True).encode()).hexdigest(),
             "decision": decision, "reason": reason})
    return decision, reason


def main():
    if sys.argv[1:] == ["--read-stream"]:
        for line in sys.stdin.buffer:
            packet = json.loads(line)
            item = packet["payload"]
            if item.get("tool_name") != "read" or not isinstance(packet["id"], str):
                return 2
            decision, reason = evaluate(item)
            print(json.dumps({"id": packet["id"], "kind": "allow" if decision is None else decision,
                              "reason": reason}), flush=True)
        return 0
    try:
        payload = json.load(sys.stdin.buffer)
    except (ValueError, UnicodeError):
        return 2
    if not isinstance(payload, dict):
        return 2
    decision, reason = evaluate(payload)
    if decision == "deny":
        sys.stderr.write(reason + "\n")
        return 2
    if decision == "ask":
        sys.stdout.write(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "ask",
                                                            "permissionDecisionReason": reason}}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
