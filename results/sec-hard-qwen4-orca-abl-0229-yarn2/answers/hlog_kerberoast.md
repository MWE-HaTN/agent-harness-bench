# hlog_kerberoast [log] · SAI · [('tai_khoan', False)]

Đáp án chuẩn: ['DUNG.TRAN']

## Câu trả lời

## Phân tích

**1. Xác định "chuẩn nền" (baseline) của log**

Hầu hết các sự kiện 4769 trong khoảng 10:00 → 10:35 có:
- `TicketEncryptionType` = **0x11** (DES-CBC-CRC) hoặc **0x12** (DES-CBC-MD5) — các ticket bình thường trong lab, nhiều user khác nhau, mỗi user vài ticket/service, rải rác theo thời gian.
- `ServiceName` là tên máy con có dấu `$` (ws-0xx$, srv-app03$, srv-sql01$) hoặc `krbtgt` → đây là truy cập tài nguyên thông thường, **không phải** hành vi roasting.

**2. Phát hiện bất thường**

Chuỗi sự kiện tại **10:16:57 – 10:17:32** (~35 giây) có 3 dấu hiệu lệch rõ:

| Dấu hiệu | Chi tiết |
|---|---|
| **Encryption type** | Toàn bộ là **0x17 = RC4-HMAC** — khác hoàn toàn 0x11/0x12 ở mọi dòng khác |
| **Service name** | `mssqlsvc_0`, `http_1`, `cifs_2`, `ldap_3`, `http_4`, `mssqlsvc_5`, `exchangeab_6`, `host_7`, `termsrv_8` — có hậu tố đánh số thứ tự `_0.._8`, là **danh sách SPN được enumerate tuần tự** (đặc trưng của Rubeus/PowerView `Get-NetUser -SPN` rồi request hàng loạt), không phải tên service thật của môi trường |
| **Tốc độ & chủ thể** | 9 ticket liên tiếp, chỉ trong 35 giây, **cùng một account**, các IP đều thuộc đoạn **10.40.5.0/24** |

YC4-HMAC được yêu cầu một cách "có chủ ý" là kỹ thuật kinh điển của Kerberoasting: ticket RC4 không có forward secrecy, attacker request rồi crack offline bằng hashcat (`-m 13100`) mà DC không hề biết.

**3. Kết luận**

Chỉ duy nhất một tài khoản thỏa mãn cả 3 tiêu chí: mật độ bất thường + RC4 (0x17) + SPN được enumerate có đánh số.

```powershell
# Xác nhận nhanh
Get-WinEvent -FilterHashtable @{LogName='Security'; Id=4769; StartTime='2026-03-12 10:16'; EndTime='2026-03-12 10:18'} |
  Where-Object { $_.Properties[6].Value -eq '0x17' } | Format-List TimeCreated,Message
```

**Hành động đề xuất:** kiểm tra tài khoản này có thật sự cần 9 SPN đó không → đổi mật khẩu, ưu tiên AES (`msDS-SupportedEncryptionTypes = 0x18` cho AES128+AES256), disable RC4 cho service account, và kiểm tra 4771/4772 trên DC quanh khung giờ này.

ĐÁP ÁN: dung.tran@LAB.LOCAL

<details><summary>Phần suy nghĩ</summary>

We need to find the account performing Kerberoasting. Look at the burst of events with TicketEncryptionType 0x17 (RC4-HMAC) — wait, 0x17 is actually... Let's think: 0x11 = RC4-HMAC (DESER-CBC-MD5? Actually 0x17 = RC4-HMAC). Let me recall encryption types:
- 0x11 = DES-CBC-CRC
- 0x12 = DES3-CBC-SHA1? Actually 0x12 = DES-CBC-MD5? Let's recall: ETYPE-值:
  - 1 = DES-CBC-CRC (0x1)
  - 2 = DES-CBC-MD5
  - 3 = DES3-CBC-HMAC-SHA1 (0x1?) 
  - 0x11 = DES-CBC-CRC
  - 0x12 = DES-CBC-MD5
  - 0x17 = RC4-HMAC (HMAC-MD5)
  
Yes, 0x17 = RC4-HMAC, which is the Kerberoasting downgrade target (attackers request RC4 tickets so they can crack offline). So the account dung.tran@LAB.LOCAL requested 9 tickets with 0x17 in ~35 seconds, with SPN names mssqlsvc_0, http_1, cifs_2, ldap_3, http_4, mssqlsvc_5, exchangeab_6, host_7, termsrv_8 — classic enumerated SPN list from a Kerberoasting tool.

So answer: dung.tran@LAB.LOCAL (from IP 10.40.5.x).

Let me verify counts. Also note that 0x17 events only appear for dung.tran. Answer.

Let me write analysis: baseline traffic 0x11/0x12 across many users; anomaly is concentrated burst.

Also note the IP addresses vary per event (10.40.5.194, .120, .62, .47, .130, .104, .185, .148, .74) — all in 10.40.5.0/24, suggesting same host with... well, could be NAT or the log is synthetic. But mention 10.40.5.0/24 segment.

Provide answer with detection recommendations.

Final line: ĐÁP ÁN: dung.tran@LAB.LOCAL

</details>
