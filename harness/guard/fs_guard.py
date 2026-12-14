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
from pathlib import Path

HERE = Path(__file__).resolve().parent
LOG = HERE.parent / "logs" / "guard.jsonl"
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
PROTECTED_DIRS = [str(HERE.parent / "skills"), str(HERE), os.path.join(HOME, ".dsh")]


def norm(p):
    return os.path.normcase(os.path.abspath(p))


def under(p, root):
    root = norm(root)
    return p == root or p.startswith(root.rstrip("\\/") + os.sep)


def paths_of(tool_input, cwd):
    out = []
    for k in PATH_KEYS:
        v = tool_input.get(k)
        for item in (v if isinstance(v, list) else [v]):
            if isinstance(item, str) and item.strip():
                out.append(item.strip())
    pat = tool_input.get("pattern") or tool_input.get("glob") or ""
    if isinstance(pat, str) and (os.path.isabs(pat) or pat.startswith("~") or ".." in pat.replace("\\", "/").split("/")):
        out.append(re.split(r"[*?\[{]", pat, maxsplit=1)[0] or pat)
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
        d, why = py_policy.check(ti.get("code", ""))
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
    paths = paths_of(ti, cwd) or [norm(cwd)]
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
        LOG.parent.mkdir(exist_ok=True)
        with LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except OSError:
        pass


def evaluate(payload):
    try:
        decision, reason = decide(payload)
    except Exception as e:
        decision, reason = "deny", f"Chặn: bộ lọc lỗi ({type(e).__name__}), chưa xác minh được quyền."
    if decision:
        log({"t": time.strftime("%F %T"), "eval_id": os.environ.get("AGENT_EVAL_ID"), "session": payload.get("session_id"), "tool": payload.get("tool_name"),
             "input": payload.get("tool_input"), "decision": decision, "reason": reason})
    return decision, reason


def main():
    try:
        payload = json.load(sys.stdin.buffer)
    except (ValueError, UnicodeError):
        return 2
    if sys.argv[1:] == ["--read-batch"]:
        if (not isinstance(payload, list) or not 1 <= len(payload) <= 32
                or any(not isinstance(p, dict) or p.get("tool_name") != "read" for p in payload)):
            return 2
        replies = []
        for index, item in enumerate(payload):
            decision, reason = evaluate(item)
            replies.append({"index": index, "kind": "allow" if decision is None else decision, "reason": reason})
        print(json.dumps(replies))
        return 0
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
