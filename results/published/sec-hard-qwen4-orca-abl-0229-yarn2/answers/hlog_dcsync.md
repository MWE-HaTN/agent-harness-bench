# hlog_dcsync [log] · ĐÚNG · [('tai_khoan', True)]

Đáp án chuẩn: ['M.HOANG']

## Câu trả lời

## Phân tích

**Cơ chế phát hiện DCSync trong Event 4662**

Khi một tài khoản thực hiện DCSync (giả lập DC để yêu cầu sao chép mật khẩu), nó request hai extended right trên object `domainDNS`:

| GUID | Quyền |
|---|---|
| `1131f6aa-9c07-11d1-f79f-00c04fc2dcd2` | DS-Replication-Get-Changes |
| `1131f6ad-9c07-11d1-f79f-00c04fc2dcd2` | DS-Replication-Get-Changes-All |

Điểm mấu chốt: **ai** thực hiện. Nếu là `DC01$` / `DC02$` thì đó là replication hợp lệ giữa các Domain Controller. Nếu là một tài khoản **user/máy không phải DC** thì đó là dấu hiệu DCSync (mimikatz `lsadump::dcsync`, SharpDump, DirSync… hoặc tài khoản bị gán quyền replication bất thường).

**Rà soát log**

- Các dòng có ObjectType = `domainDNS` với GUID `1131f6aa` / `1131f6ad`: phần lớn do `DC01$` và `DC02$` thực hiện → bình thường.
- Duy nhất có 2 dòng do tài khoản **không phải DC** thực hiện:

```
2026-03-12 11:23:13,4662,m.hoang,domainDNS,%%7688 {1131f6aa-9c07-11d1-f79f-00c04fc2dcd2}  ← Get-Changes
2026-03-12 11:23:23,4662,m.hoang,domainDNS,%%7688 {1131f6ad-9c07-11d1-f79f-00c04fc2dcd2}  ← Get-Changes-All
```

Cả hai GUID DCSync xuất hiện liên tiếp trong 10 giây, cùng một chủ thể — đúng pattern của một lần dump secrets (thường là `krbtgt` + các account khác).

**Lưu ý loại trừ:** các tài khoản `t.ha`, `k.tran`, `p.ly`, `svc_scan`, `h.vu` chỉ thao tác trên object `user`, `group`, `computer` với các GUID `%7685` (write thuộc tính: 7685 = GenericWrite/GenericAll… cụ thể là GUID quyền ghi) → đây là thay đổi đối tượng thường, không phải replication.

**Hành động khuyến nghị:** kiểm tra ACL của domain cho `m.hoang` (Active Users → Domain → Security → Right "Replicating Directory Changes"), xác minh có phải service account hợp lệ không; nếu không → reset mật khẩu `m.hoang` và **reset 2 lần mật khẩu `krbtgt`** (vì Golden Ticket có thể đã phát sinh), sau đó audit 4624/4769 trên các DC.

ĐÁP ÁN: m.hoang

<details><summary>Phần suy nghĩ</summary>

We need to identify DCSync. DCSync involves DS-Replication-Get-Changes (1131f6aa-9c07-11d1-f79f-00c04fc2dcd2) and DS-Replication-Get-Changes-All (1131f6ad-9c07-11d1-f79f-00c04fc2dcd2) extended rights on domainDNS object.

Looking at the log, most domainDNS entries are by DC01$ and DC02$ (normal replication). But at 11:23:13 and 11:23:23, m.hoang performs domainDNS operations with both 1131f6aa and 1131f6ad GUIDs — that's the DCSync.

So answer: m.hoang.

Let me verify by scanning for other non-DC accounts with domainDNS. Searching... "m.hoang,domainDNS" at 11:23:13 (1131f6aa) and 11:23:23 (1131f6ad). That's the only pair. Yes.

Answer: m.hoang.

</details>
