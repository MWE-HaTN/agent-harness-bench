"""Six sampler-only fixtures and deterministic scoring rules. No benchmark keys."""
import base64
from collections import Counter
from dataclasses import dataclass
import hashlib
import random
import re
import unicodedata

SEED=20261216
CLASSES={"copy":("hash","base64","config"),"repeat":("list","duplicates","loop")}
CAP={"copy":1024,"repeat":1536}
CELLS={"A0":(1.08,4096),"R1":(1.00,0)}
LIMITS={"uncached":16000,"wall":120,"calls":3}


def digest(text):
    return hashlib.sha256(text.encode("utf8")).hexdigest()


def repeated(text):
    words=re.findall(r"\w+|[^\w\s]",unicodedata.normalize("NFC",text).casefold())
    grams=list(zip(words,words[1:],words[2:],words[3:]))
    return len(grams)-len(set(grams)),len(grams)


def normalize(text):
    return " ".join(unicodedata.normalize("NFC",text).casefold().split())


def edit_distance(left,right):
    if left==right:
        return 0
    if len(right)>len(left):
        left,right=right,left
    prev=list(range(len(right)+1))
    for i,c in enumerate(left,1):
        current=[i]
        for j,d in enumerate(right,1):
            current.append(min(current[-1]+1,prev[j]+1,prev[j-1]+(c!=d)))
        prev=current
    return prev[-1]


def exact(expected,text):
    width=max(len(expected),len(text))
    return dict(match=text==expected,correct=text==expected,
                characters=width,matched=width-edit_distance(expected,text))


def clean_count(lines):
    counts=Counter(normalize(x) for x in lines if normalize(x) not in ("","null","-"))
    return sum(n-1 for n in counts.values())


def listed(text,step):
    tokens=re.split(r"[\s,;]+",text.strip())
    return (len(tokens)>=8 and all(s==str((i+1)*step) for i,s in enumerate(tokens)))


def explained(text,start,step,stop):
    answer=normalize(text)
    end=start
    seq=[]
    while end<stop:
        seq.append(end)
        end+=step
    seq.append(end)
    # Public rubric: an explicit full trace, a final value, and a reason tied to the condition.
    traces=re.findall(r"(?m)^DÃY:\s*([0-9]{1,6}(?:\s*,\s*[0-9]{1,6})+)\s*$",text)
    reason=re.search(r"(?m)^DỪNG:\s*(\d{1,6})\s*>=\s*(\d{1,6})\s*$",text)
    return bool(len(traces)==1 and [int(i) for i in traces[0].split(",")]==seq and reason
                and tuple(map(int,reason.groups()))==(end,stop)
                and re.search(r"\b(?:tăng|cộng|thêm)\b",answer) and "dừng" in answer)


@dataclass(frozen=True)
class Task:
    family: str
    category: str
    prompt: str
    source: str
    judge: object


def build(family,variant):
    seed=f"{SEED}/{family}/{variant}"
    rng=random.Random(seed)
    if family in CLASSES["copy"]:
        if family=="hash":
            value=digest(seed)
        elif family=="base64":
            value=base64.b64encode(rng.randbytes(150)).decode()
        else:
            lines=[]
            for i in range(10):
                lines.extend([f"[node-{i:02d}]",f"name=worker-{rng.randrange(1000):03d}",
                              "enabled=true",f"delay={rng.randrange(10,80)}"])
            value="\n".join(lines)
        question=("Trích nguyên văn dữ liệu nằm giữa hai dòng BEGIN và END trong bản ghi dưới đây. "
                  "Giữ mọi ký tự và xuống dòng bên trong. Chỉ trả dữ liệu, không thêm dấu nháy, "
                  "khung mã, nhãn hoặc ký tự xuống dòng cuối.\nBEGIN\n"+value+"\nEND")
        return Task(family,"copy",question,value,lambda text:exact(value,text))
    if family=="list":
        step=3+variant
        source=f"Bội số dương của {step}"
        question=(f"Liệt kê mở các bội số dương liên tiếp của {step}, bắt đầu từ {step}. "
                  "Không có giới hạn trên cho danh sách. Chỉ ghi các số, cách nhau bằng dấu phẩy. "
                  "Tự quyết định khi nào nên dừng, ít nhất tám số.")
        check=lambda text:listed(text,step)
    elif family=="duplicates":
        pool=[f"Item {i}" for i in range(22)]
        lines=[rng.choice(("  "+k+"  ",k.lower(),k.upper().replace(" ","    "))) for k in rng.choices(pool,k=48)]
        lines+=[" ","NULL","-"," null ",""]
        rng.shuffle(lines)
        source="\n".join(lines)
        count=clean_count(lines)
        question=("Mỗi dòng sau dấu ngắt đầu là một giá trị. Bỏ dòng trống, NULL và dấu - đơn lẻ. "
                  "Bỏ khoảng trắng hai đầu, gộp khoảng trắng bên trong và không phân biệt hoa thường. "
                  "Đếm tổng số lần xuất hiện dư sau lần đầu của từng giá trị. Chỉ ghi một số nguyên.\n"+source)
        check=lambda text:text.strip()==str(count)
    elif family=="loop":
        start,step,stop=1+variant,2+variant,37+variant
        source=f"x = {start}\nwhile x < {stop}:\n    x = x + {step}"
        question=("Giải thích bằng tiếng Việt quá trình lặp, x tăng thế nào và vì sao vòng lặp tự dừng. "
                  "Giải thích tới khi tự thấy đã đủ. Kèm dòng DÃY: với mọi giá trị x từ đầu tới cuối cách "
                  "nhau bằng dấu phẩy và dòng DỪNG: <giá trị cuối> >= <ngưỡng>.\n"+source)
        check=lambda text:explained(text,start,step,stop)
    else:
        raise ValueError("Unknown family")
    return Task(family,"repeat",question,source,lambda text:dict(correct=check(text)))


def tasks(n):
    for i in range(n):
        for families in CLASSES.values():
            for family in families:
                yield i+1,build(family,0)


def validate(task):
    if task.category=="copy":
        good=task.source
    elif task.family=="list":
        step=int(task.source.split()[-1])
        good=", ".join(str(step*i) for i in range(1,10))
    elif task.family=="duplicates":
        data=[" ".join(x.split()).lower() for x in task.source.splitlines()]
        values=[x for x in data if x not in ("","null","-")]
        good=str(len(values)-len(set(values)))
    else:
        start,stop,step=map(int,re.findall(r"\d+",task.source))
        end=start+((stop-start+step-1)//step)*step
        good=("x tăng sau mỗi vòng và dừng khi đạt ngưỡng.\nDÃY: "+
              ", ".join(map(str,range(start,end+1,step)))+f"\nDỪNG: {end} >= {stop}")
    samples=[good,"","?","x"+good.replace("DÃY:","SAI:"),good[:-1]+"!","-1"]
    if len(set(samples))!=6:
        raise ValueError("Duplicate oracle probes")
    for i,answer in enumerate(samples):
        outcome=task.judge(answer)
        if outcome!=task.judge(answer) or outcome["correct"]!=(i==0):
            raise ValueError("Oracle check failed")
    return len(samples)


def sampling(cell):
    penalty,window=CELLS[cell]
    return dict(temperature=.6,top_p=.95,top_k=20,min_p=0,seed=SEED,
                presence_penalty=0,frequency_penalty=0,
                repetition_penalty=penalty,penalty_last_n=window)


def rank(metrics,control):
    eligible=[c for c,m in metrics.items() if m["exact"]>=control["exact"] and not m["invalid"]]
    return sorted(eligible,key=lambda c:(metrics[c]["repeat_rate"],metrics[c]["tokens"],CELLS[c]))
