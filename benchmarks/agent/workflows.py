"""Ten simulated office and engineering workflows. No customer data or live services."""
import json
import random
from datetime import datetime, timedelta, timezone

NAMES = ("deployments", "policy", "events", "billing", "units", "timezones",
         "dedup", "calendar", "pipeline", "translations")


def case(name, seed):
    """Create small artifacts and map expected IDs to source references."""
    rng = random.Random(f"{name}-{seed}")
    ids = [f"M{x}" for x in rng.sample(range(101, 999), 7)]
    rng.shuffle(ids)
    files, expected = {}, {}
    source, target = [], []
    for idx, key in enumerate(ids):
        a, b = rng.sample(range(1, 15), 2)
        r, t = f"S{idx+1:02d}", f"T{idx+1:02d}"
        if name == "deployments":
            prompt = "Chọn dịch vụ có lần triển khai cuối (theo số thứ tự seq) bị lỗi. Dẫn duy nhất ref của lần cuối."
            for j in (0, 1):
                ref = f"L{idx*2+j+1:02d}"
                failed = (a + j + idx) % 3 == 0 or (idx==1 and j==1)
                source.append(f"{ref} service={key} seq={a+j} state={'FAIL' if failed else 'OK'}")
                if j and failed:
                    expected[key]={ref}
        elif name == "policy":
            prompt = "Cấu hình riêng ghi đè mặc định nếu khác null. Chọn dịch vụ tắt gửi thư. Dẫn ref duy nhất của giá trị quyết định."
            base = bool(a%2)
            override = [False,None,True][idx%3]
            source.append(dict(ref=r,service=key,mail=base))
            target.append(dict(ref=t,service=key,mail=override))
            if not (base if override is None else override):
                expected[key]={r if override is None else t}
        elif name == "events":
            prompt = "Chọn mã công việc chạy quá 3 phút từ start tới finish. Hai file cùng ngày và đều dùng giờ UTC. Dẫn ref đầu và cuối."
            source.append(f"{r} {key} start 11:{a:02d}:00")
            target.append(f"{t} {key} finish 11:{a+b:02d}:00")
            if b>3: expected[key]={r,t}
        elif name == "billing":
            prompt = "Chọn đơn hàng có số tiền đã ghi sổ khác giá sau giảm. Giảm tính bằng số tiền cố định trên cả đơn. Dẫn ref đơn và bút toán."
            source.append(f"{r}|{key}|qty={a}|unit=190|discount={b}")
            target.append(f"{t}|{key}|paid={a*190-b+(idx%3==1)}")
            if idx%3==1: expected[key]={r,t}
        elif name == "units":
            prompt = "Chọn thiết bị có số byte thực tế vượt dung lượng ghi trên nhãn. KiB theo hệ nhị phân, kB theo hệ thập phân. Dẫn cả ref nhãn và số đo."
            unit = "KiB" if idx%2 else "kB"
            source.append(f"{r} device={key} limit={a}{unit}")
            target.append(f"{t} device={key} bytes={a*1010}")
            if unit=="kB": expected[key]={r,t}
        elif name == "timezones":
            prompt = "Chọn sự kiện rơi vào ngày 2026-11-02 theo giờ Việt Nam UTC+7. Mỗi dòng có thời điểm ISO 8601. Dẫn ref sự kiện."
            local = datetime(2026,11,2,0,0,tzinfo=timezone(timedelta(hours=7))) + timedelta(hours=idx-3)
            zone = timezone(timedelta(hours=rng.choice([-7,0,8,9])))
            source.append(f"{r} {key} {local.astimezone(zone).isoformat()}")
            if local.day==2: expected[key]={r}
        elif name == "dedup":
            prompt = "Mỗi mã chỉ tính một lần theo revision cao nhất. Chọn mã mà trạng thái cuối là OPEN. Dẫn duy nhất ref của revision được dùng."
            for j in (0,1):
                ref=f"V{2*idx+j+1:02d}"
                state="OPEN" if (idx+j)%2 else "CLOSED"
                source.append(dict(ref=ref,ticket=key,revision=a+j,status=state))
                if j and state=="OPEN": expected[key]={ref}
        elif name == "calendar":
            prompt = "Chọn công việc kết thúc trước hạn, bỏ qua cuối tuần hay ngày lễ khi so sánh, dùng trực tiếp hai ngày dương lịch. Hạn có dạng DD/MM/YYYY. Dẫn ref hạn và ngày xong."
            day = datetime(2026,3,1)+timedelta(days=a-8)
            done = day+timedelta(days=idx%3-1)
            source.append(f"{r} {key} due={day:%d/%m/%Y}")
            target.append(f"{t} {key} done={done:%Y-%m-%d}")
            if done<day: expected[key]={r,t}
        elif name == "pipeline":
            prompt = "Đọc tĩnh hàm trong transform.txt. Chọn bản ghi trả True. Chỉ dẫn ref của bản ghi, không chạy mã trong tệp."
            files["transform.txt"]="def keep(row):\n    return row['paid'] and row.get('refund', 0) == 0\n"
            sample=dict(ref=r,code=key,paid=bool(idx%2))
            if idx%3: sample["refund"]=0 if idx%3==1 else b
            source.append(sample)
            if sample["paid"] and not sample.get("refund"): expected[key]={r}
        elif name == "translations":
            prompt = "Đọc thông báo tiếng Anh và bản cập nhật. Chọn mã bị hoãn sau khi áp dụng cập nhật. Dẫn ref duy nhất của thông báo có hiệu lực."
            source.append(f"{r} {key} is {'postponed' if idx%2 else 'on schedule'}.")
            if idx%3==0:
                target.append(f"{t} {key} will {'be delayed' if idx%2==0 else 'proceed as planned'} after all.")
                if idx%2==0: expected[key]={t}
            elif idx%2: expected[key]={r}
        else:
            raise ValueError(name)
    for label, rows in [("source",source),("update",target)]:
        rng.shuffle(rows)
        if not rows: continue
        if isinstance(rows[0],dict):
            files[label+".json"]=json.dumps(rows,indent=2)
        else:
            files[label+".txt"]="\n".join(rows)+"\n"
    return files,prompt,expected or {"RONG":set()}
