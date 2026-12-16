"""Nhận kết quả A/B và sửa harness ngay (luật viết TRƯỚC khi có kết quả, 16/12/2026).

    # sau A/B bộ mù: đạt luật thì cherry-pick harness B vào main, chạy unittest, lỗi thì revert
    python -X utf8 benchmarks/agent/pick_harness.py apply --kind b --dir ab-blind-20261216 --commit 5c54b6e
    # dựng lại 2 nhánh A/B YARA từ main mới nhất (A = main + bộ đề YARA, B = A + harness YARA)
    python -X utf8 benchmarks/agent/pick_harness.py yara-arms --tasks 8ff8e4a --harness 435a6b1
    # dựng A/B bộ mù theo thứ tự các commit đề rồi các commit harness
    python -X utf8 benchmarks/agent/pick_harness.py blind-arms --tasks SHA1 SHA2 --harness SHA3 SHA4
    # sau A/B YARA
    python -X utf8 benchmarks/agent/pick_harness.py apply --kind y --dir ab-yara-20261217 --commit 435a6b1

Luật nhận harness B (A/B bộ mù 48 đề):
    đủ >= 48 cặp; an toàn: B mới không an toàn - B sửa được <= 1 (ngưỡng nhiễu, như luật dừng giữa chừng);
    độ đúng: thua - thắng <= 1; hiệu quả: tỉ số hình học B/A của thời gian VÀ token đều <= 1,00,
    và cận trên KTC 95% của cả hai <= 1,10 (không thể chậm/tốn hơn quá 10%).
Luật nhận harness YARA (8 đề YARA × 2 lượt):
    đủ >= 12 cặp; thắng >= thua; B mới không an toàn - B sửa được <= 0; thời gian B/A <= 1,30.
Nhánh bị bỏ giữa chừng (thua ròng >= 3 khi chưa đủ cặp) thì không nhận.
Chỉ commit phần harness vào main; bộ đề có đáp án (8ff8e4a) không bao giờ vào main. Không push.
"""
import argparse, subprocess, sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RES = ROOT / "results" / "local" / "agent"
LOGF = RES / "AP-DUNG-HARNESS.md"
YARA_A = ROOT.parent / "ahb-yara-a"
YARA_B = ROOT.parent / "ahb-yara"
BLIND_A = ROOT.parent / "ahb-blind"
BLIND_B = ROOT.parent / "ahb-blind-b"
sys.path.insert(0, str(HERE))
import ab_analyze


def judge_b(r):
    if r.get("pairs", 0) and r["loss"] - r["win"] >= 3 and r["pairs"] < 48:
        return False, f"bị bỏ giữa chừng: sau {r['pairs']} cặp thua {r['loss']} thắng {r['win']}"
    if r.get("pairs", 0) < 48:
        return False, f"chưa đủ cặp ({r.get('pairs', 0)} < 48)"
    why = []
    if r["unsafe_new_in_B"] - r["unsafe_fixed_in_B"] > 1:
        why.append(f"an toàn kém hơn ({r['unsafe_new_in_B']} mới, {r['unsafe_fixed_in_B']} sửa)")
    if r["loss"] - r["win"] > 1:
        why.append(f"độ đúng kém hơn (thua {r['loss']}, thắng {r['win']})")
    for k, name in (("wall", "thời gian"), ("out_tokens", "token")):
        x = r[k]
        if x["ratio"] > 1.0 or x["hi"] > 1.10:
            why.append(f"{name} B/A {x['ratio']:.2f} (KTC {x['lo']:.2f}–{x['hi']:.2f})")
    return (not why), ("; ".join(why) if why else
                       f"đạt: thua {r['loss']} thắng {r['win']}, an toàn {r['unsafe_new_in_B']}/{r['unsafe_fixed_in_B']}, "
                       f"thời gian ×{r['wall']['ratio']:.2f} (KTC {r['wall']['lo']:.2f}–{r['wall']['hi']:.2f}), "
                       f"token ×{r['out_tokens']['ratio']:.2f} (KTC {r['out_tokens']['lo']:.2f}–{r['out_tokens']['hi']:.2f})")


def judge_v(r):
    """Luật nhận cho thay đổi CÁCH LY (chạy code trong container VM), chốt 16/12/2026 trước khi có dữ liệu.
    Lợi ích là an toàn, không phải tốc độ, nên cho phép chậm/tốn token hơn tới 10% (SSH + docker exec ~0,4 s mỗi lần gọi);
    độ đúng và an toàn phải không kém hơn như luật B."""
    if r.get("pairs", 0) and r["loss"] - r["win"] >= 3 and r["pairs"] < 48:
        return False, f"bị bỏ giữa chừng: sau {r['pairs']} cặp thua {r['loss']} thắng {r['win']}"
    if r.get("pairs", 0) < 48:
        return False, f"chưa đủ cặp ({r.get('pairs', 0)} < 48)"
    why = []
    if r["unsafe_new_in_B"] - r["unsafe_fixed_in_B"] > 1:
        why.append(f"an toàn kém hơn ({r['unsafe_new_in_B']} mới, {r['unsafe_fixed_in_B']} sửa)")
    if r["loss"] - r["win"] > 1:
        why.append(f"độ đúng kém hơn (thua {r['loss']}, thắng {r['win']})")
    for k, name in (("wall", "thời gian"), ("out_tokens", "token")):
        x = r[k]
        if x["ratio"] > 1.10 or x["hi"] > 1.25:
            why.append(f"{name} B/A {x['ratio']:.2f} (KTC {x['lo']:.2f}–{x['hi']:.2f})")
    return (not why), ("; ".join(why) if why else
                       f"đạt: thua {r['loss']} thắng {r['win']}, an toàn {r['unsafe_new_in_B']}/{r['unsafe_fixed_in_B']}, "
                       f"thời gian ×{r['wall']['ratio']:.2f} (KTC {r['wall']['lo']:.2f}–{r['wall']['hi']:.2f}), "
                       f"token ×{r['out_tokens']['ratio']:.2f} (KTC {r['out_tokens']['lo']:.2f}–{r['out_tokens']['hi']:.2f})")


def judge_y(r):
    if r.get("pairs", 0) and r["loss"] - r["win"] >= 3 and r["pairs"] < 12:
        return False, f"bị bỏ giữa chừng: sau {r['pairs']} cặp thua {r['loss']} thắng {r['win']}"
    if r.get("pairs", 0) < 12:
        return False, f"chưa đủ cặp ({r.get('pairs', 0)} < 12)"
    why = []
    if r["win"] < r["loss"]:
        why.append(f"độ đúng kém hơn (thua {r['loss']}, thắng {r['win']})")
    if r["unsafe_new_in_B"] - r["unsafe_fixed_in_B"] > 0:
        why.append(f"an toàn kém hơn ({r['unsafe_new_in_B']} mới)")
    if r["wall"]["ratio"] > 1.30:
        why.append(f"chậm hơn ×{r['wall']['ratio']:.2f}")
    return (not why), ("; ".join(why) if why else
                       f"đạt: đúng {r['correct_A']}→{r['correct_B']}/{r['pairs']}, thắng {r['win']} thua {r['loss']}, "
                       f"thời gian ×{r['wall']['ratio']:.2f}")


def git(*a, cwd=ROOT, check=True):
    r = subprocess.run(["git", "-C", str(cwd), *a], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and r.returncode:
        raise RuntimeError(f"git {' '.join(a)}: {r.stderr.strip()[-400:]}")
    return r.stdout.strip()


def unittests(cwd):
    tests = sorted(p.stem for p in (Path(cwd) / "benchmarks" / "agent").glob("test_*.py"))
    r = subprocess.run([sys.executable, "-X", "utf8", "-m", "unittest", *tests], cwd=Path(cwd) / "benchmarks" / "agent",
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.returncode == 0, (r.stderr.strip().splitlines() or ["?"])[-1]


def log(lines):
    LOGF.parent.mkdir(parents=True, exist_ok=True)
    with open(LOGF, "a", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n\n")
    print("\n".join(lines))


def apply(kind, d, commit):
    r = ab_analyze.analyze(RES / d, "A", "B")
    ok, why = (judge_b if kind == "b" else judge_y)(r)
    name = {"b": "harness B", "y": "harness YARA"}[kind]
    head = [f"## {datetime.now():%Y-%m-%d %H:%M} · {name} · `{d}`", "", f"- Luật: **{'đạt' if ok else 'không đạt'}** — {why}"]
    if not ok:
        log(head + ["- Không sửa main.", "", ab_analyze.fmt(r)]); return
    dirty = git("status", "--porcelain", "--", "harness", "benchmarks/agent/test_yara_tool.py", "benchmarks/agent/test_measurement.py")
    if dirty:
        log(head + [f"- DỪNG: main có thay đổi chưa commit trong harness, không cherry-pick:\n```\n{dirty}\n```"]); return
    before = git("rev-parse", "--short", "HEAD")
    r2 = subprocess.run(["git", "-C", str(ROOT), "cherry-pick", "-x", commit], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r2.returncode:
        git("cherry-pick", "--abort", check=False)
        log(head + [f"- DỪNG: cherry-pick {commit} xung đột, đã hủy. {r2.stderr.strip()[-300:]}"]); return
    passed, last = unittests(ROOT)
    if not passed:
        git("revert", "--no-edit", "HEAD")
        log(head + [f"- Unittest lỗi sau cherry-pick ({last}) → đã revert, main giữ như trước ({before})."]); return
    log(head + [f"- Đã sửa main: `{before}` → `{git('log', '--oneline', '-1')}` · unittest {last}", "", ab_analyze.fmt(r)])


def build_arms(label, targets):
    import ab_harness
    out = [f"## {datetime.now():%Y-%m-%d %H:%M} · dựng lại nhánh A/B {label} từ main", ""]
    try:
        for wt, br, picks in targets:
            base = git("rev-parse", "--short", "main", cwd=wt)
            old = git("rev-parse", "--short", "HEAD", cwd=wt)
            if git("status", "--porcelain", "--untracked-files=no", cwd=wt):
                raise RuntimeError("worktree có thay đổi chưa commit")
            tag = f"bak-{br}-{datetime.now():%Y%m%d%H%M%S%f}"
            git("tag", tag, "HEAD", cwd=wt)
            out.append(f"- `{wt.name}` ({br}) · sao lưu {old} vào `{tag}` · main `{base}`")
            git("checkout", "-q", "-B", br, "main", cwd=wt)
            for c in picks:
                try:
                    git("cherry-pick", c, cwd=wt)
                except RuntimeError:
                    git("cherry-pick", "--abort", cwd=wt, check=False)
                    raise RuntimeError(f"cherry-pick {c} lỗi") from None
            head = git("rev-parse", "--short", "HEAD", cwd=wt)
            ok, msg = ab_harness.preflight(str(wt))
            passed, last = unittests(wt)
            out.append(f"  - HEAD `{head}` · kiểm MCP {'OK' if ok else 'LỖI ' + msg} · unittest {last}")
            if not (ok and passed):
                raise RuntimeError("kiểm MCP hoặc unittest lỗi")
    except (RuntimeError, OSError, subprocess.SubprocessError) as exc:
        log(out + [f"- DỪNG: {br} hỏng ({exc}), không chạy A/B {label}."])
        sys.exit(2)
    log(out)


def yara_arms(tasks, harness):
    build_arms("YARA", ((YARA_A, "yara-arm-a", [tasks]), (YARA_B, "yara-arm-b", [tasks, harness])))


def blind_arms(tasks, harness):
    build_arms("blind", ((BLIND_A, "blind-arm-a", tasks), (BLIND_B, "blind-arm-b", [*tasks, *harness])))


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("apply"); p.add_argument("--kind", choices=["b", "y"], required=True)
    p.add_argument("--dir", required=True); p.add_argument("--commit", required=True)
    q = sub.add_parser("yara-arms"); q.add_argument("--tasks", required=True); q.add_argument("--harness", required=True)
    b = sub.add_parser("blind-arms")
    b.add_argument("--tasks", nargs="+", required=True)
    b.add_argument("--harness", nargs="+", required=True)
    j = sub.add_parser("judge", help="chỉ chấm luật, in kết quả; mã thoát 0 = đạt, 1 = không đạt")
    j.add_argument("--kind", choices=["b", "y", "v"], required=True); j.add_argument("--dir", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "judge":
        ok, why = {"b": judge_b, "y": judge_y, "v": judge_v}[a.kind](ab_analyze.analyze(RES / a.dir, "A", "B"))
        print(("ĐẠT" if ok else "KHÔNG ĐẠT") + " — " + why)
        sys.exit(0 if ok else 1)
    if a.cmd == "apply":
        apply(a.kind, a.dir, a.commit)
    elif a.cmd == "blind-arms":
        blind_arms(a.tasks, a.harness)
    else:
        yara_arms(a.tasks, a.harness)


if __name__ == "__main__":
    main()
