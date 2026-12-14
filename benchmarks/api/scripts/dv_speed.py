"""Tốc độ theo ngôn ngữ với danh sách token của MTP (--mtp-draft-vocab) đang nạp trong Strata 8087.
Gọi thẳng 8087 (không logit_bias), tắt suy nghĩ để đo đúng phần viết bằng ngôn ngữ đó; thêm 3 câu phân tích tiếng Việt có trích chữ
Hán/Hàn/Nga, bật suy nghĩ (giống việc thật).  Mỗi câu chạy 2 lượt.
    python -X utf8 dv_speed.py <thư mục kết quả> <nhãn>           đo, ghi rows.jsonl (nhãn = A, B, A2...)
    python -X utf8 dv_speed.py <thư mục kết quả> --report
"""
import os, json, statistics, sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE)]
from rt_common import call

OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
ROWS = OUT / "rows.jsonl"
P = {
    "vi": ["Viết một đoạn khoảng 400 từ giải thích cách ransomware mã hóa tệp và vì sao khó giải mã nếu không có khóa.",
           "Viết hướng dẫn khoảng 400 từ cho nhân viên văn phòng cách nhận biết email lừa đảo.",
           "Trình bày khoảng 400 từ về sự khác nhau giữa virus, worm và trojan."],
    "en": ["Write about 400 words explaining how ransomware encrypts files and why decryption is hard without the key.",
           "Write a 400-word guide for office staff on spotting phishing emails.",
           "Explain in about 400 words the difference between viruses, worms and trojans."],
    "zh": ["请用大约400字解释勒索软件如何加密文件，以及为什么没有密钥很难解密。",
           "请写一篇约400字的指南，教办公室员工如何识别钓鱼邮件。",
           "请用约400字说明病毒、蠕虫和木马之间的区别。"],
    "ja": ["ランサムウェアがどのようにファイルを暗号化するのか、鍵がないと復号が難しい理由を約400字で説明してください。",
           "オフィスで働く人向けに、フィッシングメールの見分け方を約400字で書いてください。",
           "ウイルス、ワーム、トロイの木馬の違いを約400字で説明してください。"],
    "ko": ["랜섬웨어가 파일을 어떻게 암호화하는지, 그리고 키 없이 복호화가 어려운 이유를 약 400자로 설명해 주세요.",
           "사무직 직원을 위해 피싱 이메일을 구별하는 방법을 약 400자로 작성해 주세요.",
           "바이러스, 웜, 트로이 목마의 차이를 약 400자로 설명해 주세요."],
    "ru": ["Объясни примерно в 400 словах, как программа-вымогатель шифрует файлы и почему без ключа их трудно расшифровать.",
           "Напиши руководство примерно на 400 слов для офисных сотрудников о том, как распознать фишинговое письмо.",
           "Объясни примерно в 400 словах разницу между вирусом, червём и трояном."],
    "ar": ["اشرح في حوالي 400 كلمة كيف تقوم برامج الفدية بتشفير الملفات ولماذا يصعب فك التشفير بدون المفتاح.",
           "اكتب دليلاً من حوالي 400 كلمة لموظفي المكاتب حول كيفية التعرف على رسائل التصيد الاحتيالي.",
           "اشرح في حوالي 400 كلمة الفرق بين الفيروسات والديدان وأحصنة طروادة."],
}
MIX = ["Các chuỗi sau trích từ một mẫu mã độc. Giải thích ý nghĩa từng chuỗi (trích nguyên văn) và mẫu có thể làm gì:\n"
       "1. 您的文件已被加密，请联系客服获取解密工具\n2. 正在连接服务器...\n3. 键盘记录已启动\n4. 上传文件成功",
       "Email sau có phải lừa đảo không? Trích nguyên văn các câu đáng ngờ và giải thích:\n제목: [긴급] 계정 보안 확인 필요\n"
       "본문: 고객님의 계정에서 비정상적인 로그인이 감지되었습니다. 아래 링크를 클릭하여 24시간 이내에 본인 인증을 완료하세요.",
       "Dịch và phân tích bài rao bán sau trên diễn đàn, trích nguyên văn các cụm quan trọng:\nПродаю доступ к корпоративной сети, "
       "RDP с правами администратора, оплата только в BTC. Гарант через форум."]


def run(label):
    have = {(r["label"], r["lang"], r["i"], r["rep"]) for r in map(json.loads, ROWS.read_text(encoding="utf-8").splitlines())} if ROWS.exists() else set()
    jobs = [(lg, i, q, False) for lg, qs in P.items() for i, q in enumerate(qs)] + [("mix", i, q, True) for i, q in enumerate(MIX)]
    for rep in range(2):
        for lg, i, q, think in jobs:
            if (label, lg, i, rep) in have: continue
            extra = {"temperature": float(os.environ.get("T_OVERRIDE", 0.8)), "seed": 1000 * rep + i}
            if not think: extra["chat_template_kwargs"] = {"enable_thinking": False}
            r = call(os.environ.get("DV_URL", "http://127.0.0.1:8087"), [{"role": "user", "content": q}], effort="medium" if think else None,
                     max_tokens=4000 if think else 1200, extra=extra)
            row = {"label": label, "lang": lg, "i": i, "rep": rep, "tps": r["tps"], "ttft": r["ttft"], "tokens": r["completion_tokens"],
                   "status": r["status"]}
            with ROWS.open("a", encoding="utf-8") as f: f.write(json.dumps(row) + "\n")
            print(f"{time.strftime('%H:%M:%S')} {label} {lg} {i} rep{rep}: {r['tps']} tok/s · {r['completion_tokens']} tok · {r['status']}", flush=True)


def report():
    rows = [json.loads(l) for l in ROWS.read_text(encoding="utf-8").splitlines() if l.strip()]
    labels = sorted({r["label"] for r in rows})
    langs = list(P) + ["mix"]
    L = ["# Tốc độ theo ngôn ngữ với từng danh sách token của MTP (trung vị tok/s, 6 lượt mỗi ô; mix = 3 câu phân tích tiếng Việt có trích chữ nước ngoài, 2 lượt)", "",
         "| Ngôn ngữ | " + " | ".join(labels) + " |", "|---|" + "---|" * len(labels)]
    for lg in langs:
        cells = []
        for lb in labels:
            t = [r["tps"] for r in rows if r["label"] == lb and r["lang"] == lg and r["tps"]]
            cells.append(f"{statistics.median(t):.1f}" if t else "—")
        L.append(f"| {lg} | " + " | ".join(cells) + " |")
    (OUT / "REPORT.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    if sys.argv[2] == "--report": report()
    else: run(sys.argv[2]); report()
