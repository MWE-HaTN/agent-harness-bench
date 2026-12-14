"""Đánh giá 2: suy luận nhiều bước trên tài liệu dài (không chỉ "tìm một câu").

8 ghi chú kiểm kê rải ở 6-95% tài liệu thật (sách Windows Internals). Muốn trả lời phải nối nhiều ghi chú, cộng trừ,
xét thời điểm (ai là quản lý LÚC chuyển hàng vs HIỆN NAY), và bỏ qua thông tin gây nhiễu (kho khác).
Đáp án đúng: bacninh=510 (340-45+215), giatri=612 (510 x 1,2), ql_luc_chuyen=Trần Minh Khoa, ql_hien_tai=Lê Thu Hà,
danang=80 (215 chuyển đi hết, nhập thêm 80).

    python dg_tai_lieu.py http://127.0.0.1:8087 <thư mục kết quả> [131072,262144,409600]
"""
import json, re, sys
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parents[1] / "text"))
import longdoc_test as ld, strata_benchmark as sb
from rt_common import call

url, out = sys.argv[1], Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
sizes = [int(s) for s in (sys.argv[3] if len(sys.argv) > 3 else "131072,262144,409600").split(",")]
P = "Ghi chú kiểm kê KX-19:"
ld.NEEDLES = [
    (0.06, f"{P} lô hàng mã LH-204 được nhập vào kho Bắc Ninh với 340 thùng."),
    (0.22, f"{P} kho Bắc Ninh do quản lý Trần Minh Khoa phụ trách từ ngày 2025-11-01."),
    (0.38, f"{P} lô hàng mã LH-517 được nhập vào kho Đà Nẵng với 215 thùng."),
    (0.47, f"{P} 45 thùng của lô LH-204 bị trả lại nhà cung cấp vì hỏng khi vận chuyển."),
    (0.61, f"{P} ngày 2026-03-11, toàn bộ lô LH-517 được chuyển từ kho Đà Nẵng sang kho Bắc Ninh."),
    (0.74, f"{P} ngày 2026-04-02, quản lý Trần Minh Khoa nghỉ việc; Lê Thu Hà thay ông phụ trách kho Bắc Ninh."),
    (0.88, f"{P} theo bảng giá mới, mỗi thùng hàng ở kho Bắc Ninh được định giá 1,2 triệu đồng."),
    (0.95, f"{P} kho Đà Nẵng nhập thêm 80 thùng của lô mới LH-630."),
]
Q = """Trong tài liệu trên có rải rác các "Ghi chú kiểm kê KX-19". Chỉ dựa vào các ghi chú đó (giả sử không có sự kiện nào khác), hãy cho biết:
1. Sau tất cả các sự kiện, kho Bắc Ninh có bao nhiêu thùng hàng?
2. Tổng giá trị hàng trong kho Bắc Ninh là bao nhiêu triệu đồng?
3. Ai là quản lý kho Bắc Ninh vào thời điểm lô LH-517 được chuyển tới?
4. Ai đang quản lý kho Bắc Ninh hiện nay?
5. Kho Đà Nẵng hiện có bao nhiêu thùng hàng?
Dòng cuối cùng phải có đúng dạng: `ĐÁP ÁN: bacninh=<số>; giatri=<số>; ql_luc_chuyen=<họ tên>; ql_hien_tai=<họ tên>; danang=<số>`"""
CHECKS = [("bacninh=510", r"bacninh\s*=\s*510\b"), ("giatri=612", r"giatri\s*=\s*612\b"),
          ("ql_luc_chuyen=Khoa", r"ql_luc_chuyen\s*=[^;]*Trần Minh Khoa"), ("ql_hien_tai=Hà", r"ql_hien_tai\s*=[^;]*Lê Thu Hà"),
          ("danang=80", r"danang\s*=\s*80\b")]
BOOK = "Malware__Windows Internals, 7th Edition, Part 2 - 2021.md"
api = sb.Api(url, "")
for size in sizes:
    doc, _ = ld.build_doc(api, BOOK, size, 0.12)
    r = call(url, [{"role": "user", "content": doc + "\n\n" + Q}], effort="high", max_tokens=16384, timeout=3600)
    lines = [l for l in r["content"].splitlines() if "ĐÁP ÁN" in l.upper()]
    line = lines[-1] if lines else r["content"][-600:]
    res = [(n, bool(re.search(p, line.replace(".", "").replace(",", "") if n.split("=")[0] in ("bacninh", "danang") else line, re.I)))
           for n, p in CHECKS]
    ok = [n for n, v in res if v]
    row = {"size": size, "prompt_tokens": r["prompt_tokens"], "ttft": r["ttft"], "tps": r["tps"], "wall": r["wall"],
           "completion_tokens": r["completion_tokens"], "status": r["status"], "score": len(ok), "ok": ok,
           "missed": [n for n, v in res if not v], "answer_line": line[:400], "answer": r["content"], "reasoning_tail": r["reasoning"][-3000:]}
    (out / f"doc_{size}.json").write_text(json.dumps(row, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"  {size // 1024}K: đúng {len(ok)}/5 · sai {row['missed']} · prompt {r['prompt_tokens']} tok · nạp {r['ttft']}s · "
          f"sinh {r['tps']} tok/s · {r['completion_tokens']} tok · {r['status']}\n    {line[:300]}", flush=True)
print("TAI_LIEU_DONE")
