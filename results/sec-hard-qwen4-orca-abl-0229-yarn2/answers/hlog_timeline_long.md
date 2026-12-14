# hlog_timeline_long [log] · ĐÚNG · [('ip', True), ('tai_khoan', True), ('may', True), ('ten_mien', True)]

Đáp án chuẩn: ['91.237.29.104', 'SVC_DEPLOY', 'SRV-APP02', 'MEGA.CO.NZ']

## Câu trả lời

## Phân tích chuỗi tấn công 4 giai đoạn

**Giai đoạn 1 – Xâm nhập ban đầu (WEB01)**

Toàn bộ log WEB01 là流量 bình thường từ dải `113.x` (GET /cms/, /static/app.js, status 200). Đột ngột xuất hiện hai dòng khác biệt hoàn toàn:

```
08:53:24 WEB01 nginx access 91.237.29.104 "POST /cms/plugins/upload.php HTTP/1.1" 200 "-" "Mozilla/5.0 zgrab"
09:00:26 WEB01 nginx access 91.237.29.104 "GET /cms/uploads/tmp_cache.php?x=id HTTP/1.1" 200 "-" "curl/8.5"
```
→ Cùng 1 IP ngoại lai `91.237.29.104`, POST lên file upload (tải webshell), sau đó gọi lại `tmp_cache.php?x=id` bằng `curl` — hành vi kiểm tra webshell/đọc lệnh. Đây là IP kẻ tấn công.

**Giai đoạn 2 – Lấy credential (WEB01)**

```
11:17:18 WEB01 Sysmon 10 ProcessAccess SourceImage=C:\ProgramData\tmp\pd64.exe
        TargetImage=C:\Windows\System32\lsass.exe GrantedAccess=0x1fffff
```
→ `pd64.exe` trong `C:\ProgramData\tmp` (thư mục bất thường, không phải Program Files) mở handle toàn quyền lên **lsass.exe** = dump credential (mimikatz-type).

**Giai đoạn 3 – Di chuyển ngang**

Hầu hết các logon trong log dùng `AuthPackage=Kerberos`. Duy nhất một dòng khác:
```
13:35:09 SRV-APP02 Security 4624 LogonType=3 Account=svc_deploy SourceHost=WEB01 SourceIp=10.10.1.21 AuthPackage=NTLM
13:41:36 SRV-APP02 Security 4688 NewProcess=cmd.exe Parent=C:\Windows\PSEXESVC.exe Account=svc_deploy
```
→ Tài khoản **svc_deploy**, nguồn WEB01 (máy bị compromise), đích đầu tiên **SRV-APP02**, xác thực NTLM + chạy lệnh qua PSExec.

**Giai đoạn 4 – Rò rỉ dữ liệu**

```
16:00:57 SRV-APP02 Sysmon 3 NetworkConnect Image=C:\ProgramData\rc\rclone.exe DestinationHostname=g.api.mega.co.nz:443
16:07:30 SRV-APP02 Sysmon 22 DnsQuery  Image=C:\ProgramData\rc\rclone.exe QueryName=g.api.mega.co.nz
```
→ `rclone.exe` trong `C:\ProgramData\rc` upload ra MEGA. Tên miền gốc (2 nhãn cuối) = **mega.co.nz**.

---

**Tóm tắt:** `91.237.29.104` (webshell trên WEB01) → dump LSASS bằng `pd64.exe` → lateral movement `svc_deploy` WEB01 → SRV-APP02 (NTLM/PsExec) → exfil bằng `rclone` → `g.api.mega.co.nz`.

ĐÁP ÁN: 91.237.29.104; svc_deploy; SRV-APP02; mega.co.nz

<details><summary>Phần suy nghĩ</summary>

We need to find the 4-stage attack chain: initial access → credential theft → lateral movement → data exfiltration.

Key anomalies in the log:
- `2026-03-12 08:53:24 WEB01 nginx access 91.237.29.104 "POST /cms/plugins/upload.php HTTP/1.1" 200 "-" "Mozilla/5.0 zgrab"` — unusual external IP with POST to upload.php, user-agent zgrab. This is initial access.
- `2026-03-12 09:00:26 WEB01 nginx access 91.237.29.104 "GET /cms/uploads/tmp_cache.php?x=id HTTP/1.1" 200 "-" "curl/8.5"` — webshell confirmation.
- `2026-03-12 11:17:18 WEB01 Sysmon 10 ProcessAccess SourceImage=C:\ProgramData\tmp\pd64.exe TargetImage=C:\Windows\System32\lsass.exe GrantedAccess=0x1fffff` — credential dumping (LSASS).
- `2026-03-12 13:35:09 SRV-APP02 Security 4624 LogonType=3 Account=svc_deploy SourceHost=WEB01 SourceIp=10.10.1.21 AuthPackage=NTLM` — lateral movement from WEB01 to SRV-APP02 using account svc_deploy.
- `2026-03-12 13:41:36 SRV-APP02 Security 4688 NewProcess=C:\Windows\System32\cmd.exe Parent=C:\Windows\PSEXESVC.exe Account=svc_deploy` — remote command.
- `2026-03-12 16:00:57 SRV-APP02 Sysmon 3 NetworkConnect Image=C:\ProgramData\rc\rclone.exe DestinationHostname=g.api.mega.co.nz DestinationPort=443` and `16:07:30 SRV-APP02 Sysmon 22 DnsQuery Image=C:\ProgramData\rc\rclone.exe QueryName=g.api.mega.co.nz` — exfiltration to mega.co.nz.

So answers:
- IP attacker at initial access: 91.237.29.104
- Account for lateral movement: svc_deploy
- First destination machine of lateral movement: SRV-APP02
- Domain root (2 labels): mega.co.nz

Format: `ĐÁP ÁN: 91.237.29.104; svc_deploy; SRV-APP02; mega.co.nz`

</details>
