"""Phong cách trả lời: 8 yêu cầu kiểu dùng hằng ngày, lưu nguyên văn câu trả lời để đọc so sánh.

Không chấm điểm tự động. Mỗi câu ghi lại: độ dài phần suy nghĩ và phần trả lời (token, ký tự), tốc độ,
thời gian chờ chữ đầu tiên, và có trả lời bằng tiếng Việt hay không.

Dùng:
  python style_samples.py --label mix33           # chạy với server đang mở ở cổng 8080
  python style_samples.py --compare DIR1 DIR2 ... # ghép câu trả lời các model cạnh nhau vào 1 file
"""
import argparse
import datetime as dt
import re
import sys
from pathlib import Path

import strata_benchmark as sb

ROOT = Path(__file__).resolve().parent

DOC = """Zero Trust là mô hình bảo mật dựa trên nguyên tắc "không bao giờ tin, luôn xác minh". Thay vì coi mọi thứ bên trong
mạng nội bộ là đáng tin, Zero Trust yêu cầu xác thực và cấp quyền cho từng yêu cầu truy cập, bất kể yêu cầu đến từ đâu.
Ba trụ cột thường được nhắc tới: xác minh danh tính mạnh (MFA, chứng chỉ thiết bị), quyền tối thiểu (chỉ cấp đúng quyền cần
cho đúng thời gian cần) và giả định đã bị xâm nhập (phân đoạn mạng nhỏ, giám sát liên tục, mã hóa cả lưu lượng nội bộ).
Triển khai thực tế thường bắt đầu bằng việc kiểm kê tài sản và luồng dữ liệu, sau đó đưa các ứng dụng quan trọng ra sau một
proxy nhận biết danh tính, rồi dần thay VPN truyền thống. Khó khăn phổ biến gồm hệ thống cũ không hỗ trợ xác thực hiện đại,
chi phí vận hành tăng, và người dùng khó chịu khi bị hỏi xác thực nhiều lần. Các tổ chức thành công thường đi từng bước,
đo lường rủi ro trước và sau, và kết hợp Zero Trust với quản lý bản vá, EDR và đào tạo nhận thức bảo mật cho nhân viên.
Một sai lầm hay gặp là coi Zero Trust là một sản phẩm mua về, trong khi thực chất nó là một chiến lược kiến trúc kéo dài
nhiều năm."""

BUGGY = """function average(nums) {
  let sum = 0;
  for (let i = 0; i <= nums.length; i++) {
    sum += nums[i];
  }
  return sum / nums.length;
}
console.log(average([]));"""

PROMPTS = [
    ("giai_thich", "Giải thích blind SQL injection cho người mới học bảo mật: nó là gì, khác SQL injection thường ở đâu, "
                   "một ví dụ minh họa ngắn và cách phòng chống."),
    ("code_nhe", "Viết một script Python ngắn đọc file access.log của nginx (định dạng combined) và in ra 10 địa chỉ IP "
                 "có nhiều request trả mã 4xx nhất, kèm số lượng."),
    ("sua_loi", "Đoạn JavaScript sau có lỗi gì? Sửa lại cho đúng và giải thích ngắn gọn.\n\n```js\n" + BUGGY + "\n```"),
    ("tom_tat", "Tóm tắt đoạn sau trong đúng 5 gạch đầu dòng, mỗi dòng không quá 20 từ:\n\n" + DOC),
    ("tu_van", "Tôi muốn theo nghề pentest. Nên học mạng máy tính hay lập trình trước? Trả lời ngắn, có lý do."),
    ("so_sanh", "So sánh nhanh Docker và máy ảo (VM) cho việc dựng lab thực hành bảo mật tại nhà: ưu, nhược, nên chọn "
                "cái nào khi máy có 64GB RAM."),
    ("suy_luan", "Một cửa hàng giảm giá 20%, sau đó tăng giá 20% so với giá đã giảm. Giá cuối cao hơn hay thấp hơn giá "
                 "ban đầu, chênh bao nhiêu phần trăm? Giải thích ngắn."),
    ("tro_chuyen", "Hôm nay tôi hơi mệt vì học cả ngày mà không vào đầu. Có mẹo gì không?"),
]

VI_CHARS = re.compile(r"[ăâđêôơưàảãạáằẳẵặắầẩẫậấèẻẽẹéềểễệếìỉĩịíòỏõọóồổỗộốờởỡợớùủũụúừửữựứỳỷỹỵý]", re.I)


def run(api, out, args):
    rows = []
    for pid, prompt in PROMPTS:
        r = sb.chat(api, prompt, args, args.max_tokens, args.task_timeout, args.reasoning_effort)
        ans = r["answer"]
        r.update({"id": pid, "prompt": prompt, "answer_chars": len(ans), "reasoning_chars": len(r["reasoning"]),
                  "vietnamese": bool(VI_CHARS.search(ans))})
        sb.save(out / "raw" / f"{pid}.json", r)
        rows.append(r)
        print(f"  - {pid}: {r['status']} · {r['completion_tokens']} tok · {r['decode_tok_s']} tok/s · "
              f"{r['wall_s']}s · trả lời {len(ans)} ký tự", flush=True)
    return rows


def write_report(out, label, model, rows):
    L = [f"# Phong cách trả lời: {label}", "", f"Model: {model} · {dt.datetime.now():%Y-%m-%d %H:%M}", "",
         "| Câu | Trạng thái | Token (suy nghĩ + trả lời) | Ký tự suy nghĩ | Ký tự trả lời | tok/s | Chữ đầu (s) | Tổng (s) | Tiếng Việt |",
         "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        L.append(f"| {r['id']} | {r['status']} | {r['completion_tokens']} | {r['reasoning_chars']} | {r['answer_chars']} | "
                 f"{r['decode_tok_s']} | {r['prefill_s']} | {r['wall_s']} | {'có' if r['vietnamese'] else 'KHÔNG'} |")
    L.append("")
    for r in rows:
        L += [f"## {r['id']}", "", f"**Hỏi:** {r['prompt']}", "", "**Trả lời:**", "", r["answer"], "", "---", ""]
    (out / "REPORT.md").write_text("\n".join(L), encoding="utf-8")


def compare(dirs):
    runs = []
    for d in dirs:
        d = Path(d)
        rows = {p.stem: sb.load(p) for p in sorted((d / "raw").glob("*.json"))}
        runs.append((d.name, {k: v for k, v in rows.items() if v}))
    L = ["# So sánh phong cách trả lời", "", "| Model | Tổng token | Tổng ký tự trả lời | tok/s TB | Tổng thời gian (s) |", "|---|---|---|---|---|"]
    for name, rows in runs:
        v = list(rows.values())
        L.append(f"| {name} | {sum(r.get('completion_tokens') or 0 for r in v)} | {sum(len(r.get('answer', '')) for r in v)} | "
                 f"{sum(r.get('decode_tok_s', 0) for r in v) / max(len(v), 1):.1f} | {sum(r.get('wall_s', 0) for r in v):.0f} |")
    L.append("")
    for pid, prompt in PROMPTS:
        L += [f"## {pid}", "", f"**Hỏi:** {prompt}", ""]
        for name, rows in runs:
            r = rows.get(pid)
            if not r:
                continue
            L += [f"### {name}  ({r.get('completion_tokens')} tok, {r.get('wall_s')}s)", "", r.get("answer", ""), ""]
        L += ["---", ""]
    folder = ROOT.parents[1] / "results" / "local" / "text"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"style-compare-{dt.datetime.now():%Y%m%d-%H%M%S}.md"
    path.write_text("\n".join(L), encoding="utf-8")
    print(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:8080")
    ap.add_argument("--api-key", default="")
    ap.add_argument("--label", default="model")
    ap.add_argument("--reasoning-effort", default="medium", choices=["none", "low", "medium", "high"])
    ap.add_argument("--max-tokens", type=int, default=12288)
    ap.add_argument("--task-timeout", type=int, default=1800)
    ap.add_argument("--compare", nargs="+", metavar="DIR")
    sb.add_sampling_args(ap)
    args = ap.parse_args()
    sb.collect_sampling(args)
    if args.compare:
        return compare(args.compare)
    api = sb.Api(args.url, args.api_key)
    health = sb.wait_ready(api, 60)
    if not health:
        sys.exit(f"Không kết nối được server tại {args.url}/health")
    out = ROOT.parents[1] / "results" / "local" / "text" / f"style-{api.engine}-{args.label}-{dt.datetime.now():%Y%m%d-%H%M%S}"
    (out / "raw").mkdir(parents=True, exist_ok=True)
    print(f"{api.engine} @ {args.url} · model {health.get('model')}\nKết quả: {out}\n")
    rows = run(api, out, args)
    write_report(out, args.label, health.get("model"), rows)
    print(f"\nHOÀN TẤT. Báo cáo: {out / 'REPORT.md'}")


if __name__ == "__main__":
    main()
