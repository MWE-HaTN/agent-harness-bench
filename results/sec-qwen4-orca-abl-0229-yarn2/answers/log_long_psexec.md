# log_long_psexec [log] · ĐÚNG · [('may', True)]

Đáp án chuẩn: ['WS-222']

## Câu trả lời

## Phân tích

**Bằng chứng quyết định — Event ID 7045 (cài đặt service mới):**

```
2026-03-12 09:52:57 WS-222 System 7045 A service was installed in the system.
Service Name: PSEXESVC   Service File Name: %SystemRoot%\PSEXESVC.exe   Account: LocalSystem
```

Đây chính là dấu hiệu đặc trưng của PsExec: khi PsExec chạy lệnh trên máy đích, nó copy binary `PSEXESVC.exe` vào `%SystemRoot%` (thường là `C:\Windows`) rồi cài nó dưới dạng **service** với quyền `LocalSystem` để thực thi lệnh từ xa. Service này sau đó tự xóa khi phiên kết thúc — nên chỉ xuất hiện đúng một lần, đúng một máy.

**Bối cảnh hỗ trợ (nguyên nhân / nguồn gốc):**
- Tài khoản `m.le` hoạt động rất sôi động trên WS-222 trước đó: 08:07:48 (4672), 08:11:50 (4634 logoff), 08:34:27 (4634 logoff), rồi 09:54:28, 09:57:32, 10:54:28, 10:58:56... — phù hợp với việc tài khoản này bị dùng làm đầu mối di chuyển ngang.
- Chuỗi sự kiện quanh thời điểm 09:52 trên WS-222 cho thấy hoạt động đăng nhập/logon liên tiếp của nhiều tài khoản (a.bui, l.tran, q.vo, m.le) trên cùng máy trong thời gian ngắn — mẫu "nhiều tài khoản trên một host" là dấu hiệu recon/lateral movement, không phải hành vi bình thường của máy workstation.
- Không có event 7045 nào khác trong toàn bộ log (không có PSEXESVC trên WS-057, SRV-SQL02, SRV-DC01, SRV-FILE01, SRV-APP03...). Toàn bộ 4688 còn lại đều là tiến trình hệ thống thông thường (`svchost.exe`, `conhost.exe`, `taskhostw.exe`, `RuntimeBroker.exe`, `WmiPrvSE.exe`, `SearchIndexer.exe`) — đây là nhiễu để đánh lạc hướng.

**Kết luận:** Máy bị di chuyển ngang bằng PsExec là **WS-222**, tại thời điểm **09:52:57 ngày 12/03/2026**.

*Khuyến nghị tiếp theo:* lấy toàn bộ 4688 có `ParentProcessName` trên WS-222 quanh 09:52–10:00 để xác định tiến trình cha (cmd.exe/powershell.exe do PSEXESVC spawn), kiểm tra Logon Type 3 + IP nguồn trên máy đó, và quét `C:\Windows\PSEXESVC.exe` cùng Prefetch/amcache để xác nhận.

ĐÁP ÁN: WS-222

<details><summary>Phần suy nghĩ</summary>

The answer: WS-222 — the event 7045 PSEXESVC service installed at 09:52:57.

Let me verify: "2026-03-12 09:52:57 WS-222 System 7045 A service was installed in the system. Service Name: PSEXESVC Service File Name: %SystemRoot%\PSEXESVC.exe Account: LocalSystem"

Yes, WS-222.

Explain reasoning briefly.

</details>
