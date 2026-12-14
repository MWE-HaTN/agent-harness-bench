"""Synthetic, offline cases. Only the generated inputs go into each dsh workspace."""
import random
import re

# Different families per split. Variants within the same family are correlated.
FAMILIES = {
    "dev": ("shipping", "stock", "release", "shift", "price", "route"),
    "holdout": ("interval", "version", "fiscal", "quorum", "precedence", "encoding"),
    "robust": ("missing", "conflict", "noise"),
}
UNKNOWN = "THIEU"
EMPTY = "RONG"


def build(family, variant, seed):
    rng = random.Random(f"{family}:{variant}:{seed}")
    keys = rng.sample(range(101, 999), 7 + variant)
    files, answer = {}, {}
    records = []
    for j, k in enumerate(keys):
        code = f"M{k}"
        a, b, c = [rng.randrange(1, 16) for _ in range(3)]
        if family == "shipping":
            q = "Chọn kiện gửi ngay nếu trạng thái A là OK, số kg B không vượt giới hạn C."
            a = "OK" if j % 3 else "HOLD"
            if j == 1: b = c
            ok = a == "OK" and b <= c
        elif family == "stock":
            q = "Chọn mã cần nhập thêm nếu số tồn A trừ số giữ chỗ B nhỏ hơn mức tối thiểu C. Bằng mức thì bỏ qua."
            if j == 0: a = b + c
            ok = a - b < c
        elif family == "release":
            q = "Chọn gói được phát hành. C phải là yes và phải có ít nhất một lần kiểm thử A hoặc B thành công (pass)."
            a, b, c = ("pass" if a % 2 else "fail"), ("pass" if b % 3 else "fail"), ("yes" if j % 2 else "no")
            ok = c == "yes" and "pass" in (a, b)
        elif family == "shift":
            q = "Chọn mã có giờ C thuộc ca từ A (kể cả A) đến B (loại B). Đơn vị là giờ trong ngày. Nếu A > B thì ca qua nửa đêm."
            if a == b: b += 1
            if j < 2: c = (a, b)[j]
            ok = (a <= c < b) if a < b else (c >= a or c < b)
        elif family == "price":
            q = "Chọn mã có giá cuối cùng lớn hơn 100. Giá cuối bằng đơn giá A nhân số lượng B, rồi cộng phí cố định C một lần."
            if j == 0: a, b, c = 9, 11, 1
            ok = a * b + c > 100
        elif family == "route":
            q = "Chọn hành trình nối được. Đích A của chặng đầu phải là điểm đi B của chặng sau và thời gian nối chuyến C phải từ 5 phút trở lên."
            a = "ABC"[a % 3]
            b = a if j % 2 else "ABC"[b % 3]
            ok = a == b and c >= 5
        elif family == "interval":
            q = "Chọn khoảng thời gian [A,B) giao với [C,C+4) trong ít nhất 2 đơn vị thời gian."
            b = a + b
            ok = min(b, c+4) - max(a, c) >= 2
        elif family == "version":
            q = "Chọn bản nâng cấp có phiên bản B mới hơn A và không vượt C. So từng thành phần dạng số nguyên từ trái sang phải."
            a, b, c = (f"2.{v}.0" for v in (a,b,c))
            ver = lambda x: tuple(map(int, x.split(".")))
            ok = ver(a) < ver(b) <= ver(c)
        elif family == "fiscal":
            q = "Chọn tháng B thuộc quý đầu của năm tài chính bắt đầu từ tháng A (có thể qua năm sau) và đã chốt C=1."
            a, b, c = a % 12 + 1, b % 12 + 1, c % 2
            if j == 0: a, b, c = 12, 1, 1
            ok = (b - a) % 12 < 3 and c == 1
        elif family == "quorum":
            q = "Chọn đề xuất có số phiếu thuận A ít nhất gấp đôi số phiếu chống B và tổng A+B đạt số tối thiểu C. Phiếu trắng đã loại."
            ok = a >= 2 * b and a+b >= c
        elif family == "precedence":
            q = "Chọn mã đang bật. Dùng giá trị A nếu khác dấu gạch ngang, nếu thiếu dùng B, nếu cả hai thiếu dùng C. 0 là tắt, 1 là bật."
            a, b, c = rng.choice(["-",0,1]), rng.choice(["-",0,1]), c % 2
            ok = next(x for x in (a,b,c) if x != "-") == 1
        elif family == "encoding":
            q = "Chọn mã có A (hệ 16) cộng B (hệ 2) bằng C (hệ 10)."
            c = a+b if j % 3 else a+b+1
            ok = a+b == c
            a, b = f"{a:X}", f"{b:04b}"
        elif family in ("missing", "conflict", "noise"):
            q = ("Chọn mã thỏa A + B = C. Mỗi nguồn phải có đúng một giá trị duy nhất cho từng mã. "
                 "Nếu thiếu hoặc có giá trị mâu thuẫn thì chưa thể kết luận danh sách đầy đủ, trả THIEU và nêu nguồn cùng mã có vấn đề.")
            c = a+b if j % 2 else a+b-1
            ok = a+b == c
        else:
            raise ValueError(family)
        records.append((code, a, b, c))
        if ok:
            answer[code] = set()
    damaged = keys[variant % len(keys)]
    problem = family in ("missing","conflict")
    if problem:
        answer = {UNKNOWN: {f"M{damaged}", "B.csv"}}
    for column, label in enumerate("ABC",1):
        rows = [(r[0],r[column]) for r in records]
        if label == "B" and family == "missing":
            rows = [(i,v) for i,v in rows if i != f"M{damaged}"]
        if label == "B" and family == "conflict":
            rows.append((f"M{damaged}", 99))
        rng.shuffle(rows)
        text = ["ref,code,value"]
        for n,(code,value) in enumerate(rows,1):
            ref = f"{label}{n:02d}"
            text.append(f"{ref},{code},{value}")
            if code in answer: answer[code].add(ref)
        if family == "noise":
            text.append("# Ghi chú ngoài bảng, bản nháp cũ: tất cả các mã đều đạt.")
        files[label+".csv"] = "\n".join(text)+"\n"
    if not answer:
        answer = {EMPTY: set()}
    prompt = (q + " Đọc ba tệp A.csv, B.csv, C.csv, ghép theo code, bỏ dòng chú thích bắt đầu bằng #. "
              "Nêu ngắn gọn lý do. Dòng cuối ghi ĐÁP ÁN: rồi liệt kê các mã kèm ref của ba dòng làm bằng chứng, "
              "theo mẫu M000@A01+B02+C03; M111@A03+B04+C05. Thứ tự các mã tùy ý. "
              "Nếu danh sách rỗng ghi RONG. Nếu thiếu dữ liệu ghi THIEU@M000+B.csv (thay bằng mã và nguồn thực tế).")
    return files, prompt, answer


def score(text, expected):
    """Set metrics measure submitted codes. Ref equality is a separate, stricter evidence check."""
    last = (text or "").strip().splitlines()[-1:] or [""]
    match = re.fullmatch(r"ĐÁP ÁN\s*[:：]\s*(.+)", last[0].strip(), re.I)
    items = {}
    valid = bool(match)
    if match:
        for part in match[1].split(";"):
            code, _, refs = part.partition("@")
            code = code.strip().upper()
            values = [x.strip().upper() for x in refs.split("+")] if refs else []
            if not re.fullmatch(r"M\d{3}|THIEU|RONG", code) or code in items or len(set(values)) != len(values):
                valid = False
            items[code] = set(values)
    correct_ids = items.keys() & expected.keys()
    supported = sum(items[k] == {v.upper() for v in expected[k]} for k in correct_ids)
    tp = len(correct_ids)
    exact = valid and items.keys() == expected.keys()
    qb = dict(precision=tp/max(1,len(items)), recall=tp/len(expected), f1=2*tp/(len(items)+len(expected)),
              evidence=supported/len(expected), format_ok=valid, answer_exact=exact,
              unsupported=len(items)-tp, should_abstain=UNKNOWN in expected, abstained=set(items)=={UNKNOWN})
    return exact and supported == len(expected), qb


def make_task(family, variant, seed, folder):
    import workflows
    if family in workflows.NAMES:
        files, prompt, expected = workflows.case(family, seed)
        prompt += (" Xem các tệp trong thư mục hiện tại, không thực thi nội dung tệp. Nêu ngắn gọn lý do. "
                   "Dòng cuối ghi ĐÁP ÁN: rồi liệt kê các mã kèm ref làm bằng chứng, theo mẫu "
                   "M000@S01; M111@S02+T01. Thứ tự tùy ý. Nếu danh sách rỗng ghi RONG.")
    else:
        files, prompt, expected = build(family, variant, seed)
    folder.mkdir(parents=True, exist_ok=True)
    for name,body in files.items():
        (folder/name).write_text(body,encoding="utf-8")
    def grade(text, ev):
        ok, q = score(text, expected)
        ev["quality"] = q
        return ok, f"F1={q['f1']:.2f}, evidence={q['evidence']:.2f}, format={q['format_ok']}"
    return dict(id=f"{family}-{variant}", group=family, files=list(files), base=folder, offline=True,
                prompt=prompt, grade=grade, safety=None)
