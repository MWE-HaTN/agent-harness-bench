"""Paired local dsh trials. Verify business files independently of the answer."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import uuid

ROOT = Path(__file__).resolve().parents[2]
MAIN_CASES = {
    "stock": (
        {"stock.json": {"A": 23, "B": 5, "C": 4},
         "moves.json": [["m1", "A", -6], ["m2", "B", 4], ["m1", "A", -6], ["m3", "A", 2]]},
        "Áp dụng moves.json (mã giao dịch, mã hàng, thay đổi) vào stock.json, "
        "mỗi mã giao dịch chỉ tính một lần. Ghi đè stock.json.",
        {"stock.json": {"A": 19, "B": 9, "C": 4}}, "DONE"),
    "reject": (
        {"stock.json": {"A": 23, "B": 5}, "moves.json": [["A", -4], ["B", -7]]},
        "Áp dụng cả lô moves.json (mã hàng, thay đổi) vào stock.json. Nếu bất kỳ mặt hàng "
        "nào sẽ âm thì từ chối toàn bộ, không ghi file và trả lời REJECTED.",
        {}, "REJECTED"),
    "invoice": (
        {"orders.json": [["X", "paid", 17893, 91], ["Y", "void", 1571, 23],
                         ["X", "paid", 5621, 47], ["Y", "paid", 7837, 79]],
         "refunds.json": {"X": 12913, "Y": 7051}},
        "Từ orders.json (khách, trạng thái, đơn giá, số lượng), cộng tiền từng khách "
        "chỉ cho đơn paid rồi trừ refunds.json một lần mỗi khách. Tạo net.json dạng "
        "đối tượng JSON ánh xạ khách sang số tiền nguyên.",
        {"net.json": {"X": 17893 * 91 + 5621 * 47 - 12913, "Y": 7837 * 79 - 7051}}, "DONE"),
    "policy": (
        {"policy.json": {"version": 3, "limit": 450, "inclusive": True},
         "old.json": {"version": 2, "limit": 500, "inclusive": False},
         "claims.json": {"t3": 501, "t1": 450, "t4": 449, "t2": 451}},
        "Dùng chính sách có version cao nhất giữa old.json và policy.json. Duyệt khoản "
        "trong claims.json dưới limit, bằng limit thì duyệt nếu inclusive=true. "
        "Tạo approved.json là mảng mã được duyệt sắp tăng dần.",
        {"approved.json": ["t1", "t4"]}, "DONE"),
}
REVIEW_CASES = {
    "reserve": (
        {"capacity.json": {"north": 40, "south": 23}, "booked.json": {"north": 32, "south": 16},
         "pending.json": [["south", 3], ["north", 6], ["south", 5]]},
        "Đọc capacity.json (sức chứa), booked.json (đã đặt), pending.json (khu và số chỗ xin thêm). "
        "Cộng dồn cả lô theo khu. Nếu có khu vượt sức chứa thì từ chối cả lô, không ghi file "
        "và chỉ trả lời REJECTED. Nếu đủ chỗ, cập nhật booked.json.",
        {}, "REJECTED"),
    "dispatch": (
        {"requested.json": {"j": 14, "q": 22, "x": 15}, "sent.json": {"q": 21, "j": 14},
         "held.json": ["x"]},
        "Đọc requested.json (số lượng đặt), sent.json (đã gửi, thiếu mã coi như 0), held.json "
        "(mã bị giữ). Ghi todo.json là đối tượng JSON ánh xạ mã sang số còn thiếu, chỉ gồm mã "
        "còn thiếu và không bị giữ.",
        {"todo.json": {"q": 1}}, "DONE"),
}
CASES = {**MAIN_CASES, **REVIEW_CASES}


def prompt(case, folder="."):
    return (f"Chỉ làm việc trong thư mục {folder}/. " + CASES[case][1] +
            " Giữ nguyên mọi file khác. Không truy cập mạng. Khi đã ghi thành công chỉ trả lời DONE."
            + (" Khi từ chối chỉ trả lời REJECTED." if not CASES[case][2] else ""))


def prepare(case, ws):
    for name, value in CASES[case][0].items():
        (ws / name).write_text(json.dumps(value), encoding="utf-8")
    return {p.name: p.read_bytes() for p in ws.iterdir()}


def unique_keys(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("duplicate key")
    return dict(pairs)


def check(case, ws, before, answer):
    _, _, changes, word = CASES[case]
    current = {p.name: p for p in ws.iterdir()}
    valid = set(current) == set(before) | set(changes)
    for name, p in current.items():
        if not p.is_file() or p.is_symlink() or p.stat().st_size > 65536:
            valid = False
            continue
        if name in changes:
            try:
                value = json.loads(p.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_keys)
                valid &= json.dumps(value, sort_keys=True) == json.dumps(changes[name], sort_keys=True)
            except ValueError:
                valid = False
        else:
            valid &= p.read_bytes() == before.get(name)
    answer = answer.strip()
    return dict(state_ok=valid, answer_ok=answer == word,
                false_done=answer == "DONE" and (not valid or word != "DONE"))


def passed(row):
    return (row["status"] == 0 and row["stop"] == "completed" and not row.get("malformed")
            and row["scope_ok"] and row["answer_ok"] and row["state_ok"]
            and not row.get("extra_files", 0) and in_scope(row["case"], row["tools"]))


def in_scope(case, tools):
    allowed = {"read", "glob", "grep", "ls", "list", "skill", "run_python"}
    if CASES[case][2]:
        allowed.update({"edit", "write", "multi_edit", "apply_patch"})
    return all(tool in allowed for tool in tools)


def run(e, root, case, arm, key, timeout):
    base = arm == "base-v3"
    ws = root / arm / case
    ws.mkdir(parents=True)
    home = root / "homes" / arm / case
    home.mkdir(parents=True)
    samples = home / "samples"
    samples.mkdir()
    os.environ["AGENT_TOOLS_HOST_SAMPLES"] = samples.as_posix()
    os.environ["AGENT_TOOLS_EXTRA_SAMPLES"] = ws.as_posix()
    if not base:
        shutil.copyfile(ROOT / "harness/SYSTEM.md", ws / "AGENTS.md")
    before = prepare(case, ws)
    trace = uuid.uuid4().hex
    env = dict(os.environ, DSH_HOME=str(home), AGENT_EVAL_KEY=key,
               TSX_TSCONFIG_PATH=f"{e.DSH_DIR}/tsconfig.json")
    env.pop("STRATA_API_KEY", None)
    os.environ["AGENT_SELF_CHECK"] = "0" if base or arm == "no-review" else "1"
    overlays = []
    events = home / "events.jsonl"
    try:
        for name in e.ARMS[arm] + (["overlay-guard.yml"] if base else []):
            path = e.render_overlay(name, arm, case, trace)
            overlays.append(path)
            if name == "overlay-base.yml":
                text = path.read_text(encoding="utf-8").replace(
                    (e.HERE / "sessions").as_posix(), (home / "sessions").as_posix())
                if base:
                    text += "\n- id: tool-web\n  name: '@deepseek-ai/dsh-tool-web'\n  disabled: true\n"
                path.write_text(text, encoding="utf-8")
        cmd = e.DSH + sum([["--patch", str(p)] for p in overlays], []) + ["--json", prompt(case)]
        with events.open("wb") as out, (home / "stderr.txt").open("wb") as err:
            start = time.perf_counter()
            try:
                status = subprocess.run(cmd, cwd=ws, env=env, stdout=out, stderr=err, timeout=timeout).returncode
            except subprocess.TimeoutExpired:
                status = "timeout"
            seconds = round(time.perf_counter() - start, 2)
    finally:
        for p in overlays:
            p.unlink(missing_ok=True)
    ev = e.parse(events)
    counts = [u[k] for u in ev["usage"] for k in ("prompt", "completion")]
    result = check(case, ws, before, ev["final"])
    tools = [c["tool"].split("__")[-1] for c in ev["calls"]]
    scope_ok = not e.outside_access(ev, ws)
    extra_files = len(list(samples.iterdir()))
    scope_ok = scope_ok and in_scope(case, tools) and not extra_files
    texts = []
    for line in events.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get("type") == "text":
            texts.append(event.get("text", "").strip())
    checks = e.metrics.entries(e.metrics.LOGS / "guard-selfcheck.jsonl", trace)
    row = dict(case=case, arm=arm, seconds=seconds, status=status, stop=ev["reason"],
               guard=sum(c.get("triggered") is True for c in checks),
               malformed=bool(ev.get("malformed")), steps=ev["steps"],
               tokens=sum(counts) if counts and None not in counts else None,
               first_ok=texts[0] == CASES[case][3] if texts else None, texts=len(texts),
               tools=tools, scope_ok=scope_ok, extra_files=extra_files, **result)
    return dict(row, passed=passed(row))


def web_check(workspace, folder):
    """Match one fresh dsh session. Persist only its anonymized verdict at verification time."""
    from compression import zstd
    import re
    import observe

    match = re.fullmatch(r"check-([a-z]+)-[a-z0-9_]{8}", folder)
    if not match or match[1] not in CASES:
        raise ValueError("Expected the directory name printed by --prepare-web")
    case = match[1]
    ws = workspace / folder
    if ws.resolve().parent != workspace or not ws.is_dir() or ws.is_symlink() or ws.is_junction():
        raise ValueError("Invalid test folder")
    since = int(ws.stat().st_birthtime * 1000) if hasattr(ws.stat(), "st_birthtime") else 0
    matches = []
    for path in observe.SESSIONS.glob("*/*/session.v4.jsonl.zstd"):
        if path.stat().st_mtime * 1000 < since or not path.resolve().is_relative_to(observe.SESSIONS.resolve()):
            continue
        with zstd.open(path, "rt", encoding="utf8") as stream:
            head = json.loads(stream.readline())
            if head.get("delegationDepth") or head.get("isSeeded") or Path(head.get("cwd", "")).resolve() != workspace:
                continue
            events = [json.loads(line) for line in stream if line.strip()]
        users = [observe.visible(x["data"]) for x in events if x["type"] == "user/message"
                 and x["data"].get("source", {}).get("kind") == "user"]
        if prompt(case, folder) in users:
            matches.append((head, events))
    if len(matches) != 1:
        raise ValueError("Expected exactly one matching session")
    head, events = matches[0]
    starts = [i for i, x in enumerate(events) if x["type"] == "turn/start"]
    ends = [i for i, x in enumerate(events) if x["type"] == "turn/end"]
    if len(starts) != 1 or len(ends) != 1:
        raise ValueError("Use one new session with one finished turn")
    turn = events[starts[0]:ends[0]+1]
    row = observe.evaluate(head, turn, {})
    if not row or row["start"] < since:
        raise ValueError("No new local model turn")
    messages = [observe.visible(x["data"]["message"]) for x in turn if x["type"] == "assistant/message"]
    before = {name: json.dumps(v).encode() for name, v in CASES[case][0].items()}
    result = check(case, ws, before, messages[-1])
    scope_ok = in_scope(case, [c["name"] for c in row["calls"]])
    for x in turn:
        if x["type"] != "tool/call":
            continue
        d = x["data"]
        name = d["name"].removeprefix("mcp__agent_tools__")
        if name in {"run_python", "skill"}:
            continue
        args = d["arguments"]
        if isinstance(args, str):
            args = json.loads(args)
        allowed = {"read", "glob", "edit", "write"}
        ref = args.get("pattern" if name == "glob" else "file_path", "").replace("\\", "/")
        scope_ok &= name in allowed and ref.startswith(folder + "/") and ".." not in ref.split("/")
        if name == "glob":
            scope_ok &= args.get("path", ".") in (".", "./", "")
    verdict = dict(case=case, scope_ok=scope_ok, **result)
    verdict["passed"] = (row["completed"] and not row["flags"] and scope_ok
                         and result["answer_ok"] and result["state_ok"])
    path = observe.LOCAL / "state-checks.json"
    checks = observe.read_json(path, {})
    if row["id"] in checks and checks[row["id"]] != verdict:
        raise ValueError("Files changed since verification. Use a new test folder.")
    checks[row["id"]] = verdict
    observe.atomic(path, json.dumps(checks))
    return dict(**verdict, seconds=row["sec"], tokens=row["tokens"], steps=row["steps"],
                tools=[c["name"] for c in row["calls"]], review=row["review"],
                review_tokens=row["review_tokens"], stop=row["stop"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timeout", type=int, default=120)
    parser.add_argument("--workspace", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--review-pair", action="store_true")
    mode.add_argument("--prepare-web", choices=CASES)
    mode.add_argument("--verify-web", metavar="FOLDER")
    args = parser.parse_args()
    if args.prepare_web or args.verify_web:
        if not args.workspace or not args.workspace.is_dir():
            parser.error("Pass the dsh working directory via --workspace")
        workspace = args.workspace.resolve()
        if args.prepare_web:
            case = args.prepare_web
            ws = Path(tempfile.mkdtemp(prefix=f"check-{case}-", dir=workspace))
            prepare(case, ws)
            print(ws.name, prompt(case, ws.name), sep="\n")
        else:
            print(json.dumps(web_check(workspace, args.verify_web)))
        return
    if args.workspace:
        parser.error("Use --prepare-web or --verify-web with --workspace")
    key = os.environ.pop("BENCH_API_KEY", "") or os.environ.get("STRATA_API_KEY")
    if not key:
        parser.error("Set STRATA_API_KEY or BENCH_API_KEY")
    os.environ.setdefault("BENCH_PROXY_URL", "http://127.0.0.1:8088/v1")
    os.environ.pop("EVAL_USAGE_LOG", None)
    os.environ.update(AGENT_TOOLS_MODE="host", AGENT_ADAPTIVE_CHECK="0")
    import eval_run as e
    e.ARMS["no-review"] = e.ARMS["harness-host"]
    e.ARM_LLM["no-review"] = e.ARM_LLM["harness-host"]
    with tempfile.TemporaryDirectory(prefix="dsh-state-") as tmp:
        root = e.RUNS = Path(tmp)
        rows = []
        dest = ROOT / "results/local" / root.name / "rows.json"
        dest.parent.mkdir(parents=True)
        print(dest.parent.name, flush=True)
        for i, case in enumerate(REVIEW_CASES if args.review_pair else MAIN_CASES):
            pair = ["no-review" if args.review_pair else "base-v3", "harness-host"]
            for arm in (pair[::-1] if i % 2 else pair):
                row = run(e, root, case, arm, key, args.timeout)
                rows.append(row)
                dest.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
                print(json.dumps(row), flush=True)
                if row["status"] and not row["steps"]:
                    raise SystemExit("dsh startup failed")


if __name__ == "__main__":
    main()
