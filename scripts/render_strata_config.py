"""Dựng cấu hình Strata chạy được từ mẫu trong repo (configs/strata-qwen4.json, đường dẫn dạng <BENCH_ROOT>).

    python -X utf8 scripts/render_strata_config.py --root D:\\llm               # -> configs/strata-qwen4.local.json
    python -X utf8 scripts/render_strata_config.py --root D:\\llm --check D:\\llm\\Strata-v2\\strata-qwen4.json

<BENCH_ROOT> = thư mục chứa Strata-v2\\ (engine, Strata-data, Strata-models) và text\\models\\. Lấy từ --root hoặc biến BENCH_ROOT.
Bản dựng (configs/strata-qwen4.local.json) nằm trong .gitignore: đường dẫn máy không lên git.
--check: so tham số với một cấu hình đang chạy, báo khác biệt (đường dẫn đã chuẩn hóa); mã thoát 1 nếu lệch.
"""
import argparse, json, os, sys
from pathlib import Path

KIT = Path(__file__).resolve().parents[1]
TEMPLATE = KIT / "configs" / "strata-qwen4.json"
OUT = KIT / "configs" / "strata-qwen4.local.json"
PATH_ARGS = {"--pack", "--native", "--native-dense-gguf", "--ple-gguf", "--expert-profile", "--mtp", "--mtp-draft-vocab"}


def render(root: str) -> dict:
    text = TEMPLATE.read_text(encoding="utf-8")
    cfg = json.loads(text.replace("<BENCH_ROOT>", root.rstrip("\\/").replace("\\", "\\\\")))
    missing = []
    for key in ("exe", "cwd", "tokenizer"):
        if cfg.get(key) and not Path(cfg[key]).exists():
            missing.append(f"{key}: {cfg[key]}")
    args = cfg.get("args", [])
    for i, a in enumerate(args[:-1]):
        if a in PATH_ARGS and not Path(args[i + 1]).exists():
            missing.append(f"{a}: {args[i + 1]}")
    if missing:
        sys.exit("Thiếu file theo cấu hình (kiểm tra --root):\n  " + "\n  ".join(missing))
    return cfg


def norm(cfg: dict, root: str) -> dict:
    r = root.rstrip("\\/").lower().replace("/", "\\")
    def n(v):
        return v.lower().replace("/", "\\").replace(r, "<root>") if isinstance(v, str) else v
    out = {k: (n(v) if k != "args" else [n(x) for x in v]) for k, v in cfg.items() if k not in ("log",)}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=os.environ.get("BENCH_ROOT", ""))
    ap.add_argument("--check", help="cấu hình đang chạy để so")
    a = ap.parse_args()
    if not a.root:
        sys.exit("Cần --root hoặc biến BENCH_ROOT (thư mục chứa Strata-v2 và text\\models).")
    cfg = render(a.root)
    if a.check:
        live = json.loads(Path(a.check).read_text(encoding="utf-8"))
        x, y = norm(cfg, a.root), norm(live, a.root)
        diff = [k for k in sorted(set(x) | set(y)) if x.get(k) != y.get(k)]
        if diff:
            print("LỆCH ở:", ", ".join(diff))
            for k in diff:
                print(f"  {k}: mẫu={x.get(k)!r}\n  {' ' * len(k)}  đang chạy={y.get(k)!r}")
            sys.exit(1)
        print("Khớp: cấu hình đang chạy giống mẫu trong repo.")
        return
    OUT.write_text(json.dumps(cfg, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Đã ghi {OUT.relative_to(KIT)}")


if __name__ == "__main__":
    main()
