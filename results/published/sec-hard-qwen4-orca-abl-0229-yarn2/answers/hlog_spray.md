# hlog_spray [log] · ĐÚNG · [('ip', True), ('tai_khoan', True)]

Đáp án chuẩn: ['10.66.99.87', 'USER125']

## Câu trả lời

## Phân tích

**Nhận diện hai mẫu tấn công:**

| IP | Đặc điểm | Kết luận |
|---|---|---|
| `10.77.61.44` | Rất nhiều 4625 nhưng **luôn luôn cùng một tài khoản** (`administrator`) | **Brute force truyền thống** (1 tài khoản, nhiều mật khẩu) |
| `10.66.99.87` | Hàng chục sự kiện 4625 với **rất nhiều tài khoản khác nhau** (user040, user039, user082, user043, user066, user016, ...) | **Password spraying** (nhiều tài khoản, ít mật khẩu) |

**Dấu hiệu nhận biết password spraying:**
- IPs `10.20.1.x` là lưu lượng đăng nhập bình thường (nhiều IP khác nhau, cùng subnet nội bộ).
- `10.66.99.87` xuất hiện với **~60 tài khoản khác nhau chỉ trong ~30 phút** → đặc trưng của spraying, không phải brute force.

**Tìm thành công của IP spraying:**

Dò trong toàn bộ log, duy nhất **một** dòng có `IpAddress = 10.66.99.87` với **EventID 4624** (đăng nhập thành công, cột FailureReason trống):

```
2026-03-12 08:21:01,4624,user125,10.66.99.87,
```

Tất cả các dòng khác từ `10.66.99.87` đều là 4625 (thất bại). Lưu ý `user125` cũng đăng nhập thành công từ `10.20.1.65` lúc 08:29:42 — đây là hoạt động bình thường, không liên quan.

**Kết luận:** Kẻ tấn công spray mật khẩu từ `10.66.99.87` và đã đoán đúng mật khẩu cho tài khoản `user125` lúc 08:21:01 (sau ~21 phút thử).

ĐÁP ÁN: 10.66.99.87; user125

<details><summary>Phần suy nghĩ</summary>

We need to find the spraying IP: 10.66.99.87 — it tries many different accounts with 4625 failures. The successful login from that IP: 2026-03-12 08:21:01,4624,user125,10.66.99.87 — successful login (no failure reason). So the account is user125.

Wait, but user125 also logged in from 10.20.1.65 at 08:29:42. That's normal traffic. The spraying IP 10.66.99.87 had one 4624 event for user125.

Brute force IP: 10.77.61.44 with administrator repeated.

Answer: 10.66.99.87; user125.

Let me double-check there's no other 4624 with 10.66.99.87. Scanning... all 10.66.99.87 lines are 4625 except that one. Yes.

Let me verify count of distinct accounts to be thorough in explanation.

</details>
