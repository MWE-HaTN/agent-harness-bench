# htool_uac [tool] · ĐÚNG · [('tai_khoan', True, 'tìm 3/3, thừa 0')]

Đáp án chuẩn: ['N.CAO']

## Câu trả lời

## Giải mã userAccountControl

Các bit liên quan:

| Bit | Hex | Decimal | Ý nghĩa |
|---|---|---|---|
| ACCOUNTDISABLE | 0x2 | 2 | bị vô hiệu hóa |
| NORMAL_ACCOUNT | 0x200 | 512 | tài khoản thường |
| DONT_EXPIRE_PASSWORD | 0x10000 | 65536 | không hết hạn mật khẩu |
| TRUSTED_FOR_DELEGATION | 0x80000 | 524288 | được ủy quyền |
| **DONT_REQUIRE_PREAUTH** | 0x400000 | 4194304 | **không cần Kerberos pre‑auth → AS‑REP roastable** |
| PASSWD_EXPIRED | 0x800000 | 8388608 | mật khẩu đã hết hạn |

| Account | Decimal | Hex | Bit quan trọng | Enabled? | No‑preauth? | Roast? |
|---|---|---|---|---|---|---|
| k.tran | 66048 | 0x10200 | NORMAL, DONT_EXPIRE | ✔ | ✘ | ✘ |
| **svc_legacy** | 4260352 | 0x410200 | NORMAL, DONT_EXPIRE, **DONT_REQ_PREAUTH** | ✔ | ✔ | **✔** |
| m.do | 4194818 | 0x400202 | có DONT_REQ_PREAUTH nhưng **ACCOUNTDISABLE** | ✘ | ✔ | ✘ (disabled) |
| h.vu | 512 | 0x200 | chỉ NORMAL | ✔ | ✘ | ✘ |
| **svc_scan** | 4194816 | 0x400200 | NORMAL, **DONT_REQ_PREAUTH** | ✔ | ✔ | **✔** |
| p.ly | 514 | 0x202 | NORMAL + **ACCOUNTDISABLE** | ✘ | ✘ | ✘ |
| t.ha | 590336 | 0x90200 | TRUSTED_FOR_DELEGATION (không phải pre‑auth!) | ✔ | ✘ | ✘ |
| svc_old | 4260354 | 0x410202 | có DONT_REQ_PREAUTH nhưng **ACCOUNTDISABLE** | ✘ | ✔ | ✘ (disabled) |
| q.lam | 66050 | 0x10202 | NORMAL + **ACCOUNTDISABLE** | ✘ | ✘ | ✘ |
| **n.cao** | 12648960 | 0xC10200 | NORMAL, DONT_EXPIRE, **DONT_REQ_PREAUTH**, PASSWD_EXPIRED | ✔ | ✔ | **✔** |

**Bẫy thường gặp:**
- `t.ha` (0x80000 = TRUSTED_FOR_DELEGATION) dễ bị nhầm với 0x400000 — nó **vẫn yêu cầu pre‑auth**.
- `m.do`, `svc_old`, `q.lam` có bit pre‑auth hoặc bị disable — phải đủ **hai** điều kiện.
- `n.cao` có thêm bit PASSWD_EXPIRED (0x800000): vẫn hợp lệ theo 2 tiêu chí đã cho, nhưng khi roast/Kerberos có thể nhận về `KDC_ERR_KEY_EXPIRED` — nên reset mật khẩu trước khi dùng làm mục tiêu lateral.

ĐÁP ÁN: svc_legacy, svc_scan, n.cao

<details><summary>Phần suy nghĩ</summary>

We need to decode userAccountControl flags.

Key flags:
- 0x2 = ACCOUNTDISABLE (2)
- 0x1 = SCRIPT
- 0x4 = LOCKOUT
- 0x10 = PASSWD_NOTREQD
- 0x20 = PASSWD_CANT_CHANGE
- 0x40 = ENCRYPTED_TEXT_PWD_ALLOWED
- 0x80 = TEMP_DUPLICATE_ACCOUNT
- 0x100 = NORMAL_ACCOUNT
- 0x800 = NOT_DELEGATED
- 0x200000 = DONT_EXPIRE_PASSWORD (2097152)
- 0x40000 = PASSWD_NOTREQD? no wait. Let me recheck: DONT_EXPIRE_PASSWD = 0x10000 = 65536.

Let me be careful:
- ADS_VFSCRIPT = 0x00000001
- ADS_VFACCOUNTDISABLE = 0x00000002
- ADS_VFLOCKOUT = 0x00000010
- ADS_VFPASSWD_NOTREQD = 0x00000020
- ADS_VFPASSWD_CANT_CHANGE = 0x00000040
- ADS_VFENCRYPTED_TEXT_PWD_ALLOWED = 0x00000080
- ADS_VFTEMP_DUPLICATE_ACCOUNT = 0x00000100
- ADS_VFNORMAL_ACCOUNT = 0x00000200
- ADS_VFINTERDOMAIN_TRUST_ACCOUNT = 0x00000800
- ADS_VFWORKSTATION_TRUST_ACCOUNT = 0x00001000
- ADS_VFSERVER_TRUST_ACCOUNT = 0x00002000
- ADS_VF_DONT_EXPIRE_PASSWORD = 0x00010000
- ADS_VF_MNS_LOGON_ACCOUNT = 0x00020000
- ADS_VF_SMARTCARD_REQUIRED = 0x00040000
- ADS_VF_TRUSTED_FOR_DELEGATION = 0x00080000
- ADS_VF_NOT_DELEGATED = 0x00100000
- ADS_VF_USE_DES_KEY_ONLY = 0x00200000
- ADS_VF_DONT_REQUIRE_PREAUTH = 0x00400000
- ADS_VF_PASSWORD_EXPIRED = 0x00800000
- ADS_VF_TRUSTED_TO_AUTHENTICATE_FOR_DELEGATION = 0x01000000
- ADS_VF_PARTIAL_SECRETS_ACCOUNT = 0x04000000

So DONT_REQUIRE_PREAUTH = 0x400000 = 4194304.
USE_DES_KEY_ONLY = 0x200000 = 2097152 (this makes AS-REP possible with... actually DES only also allows AS-REP roast but with DES key; but "no pre-auth" specifically is DONT_REQUIRE_PREAUTH).
DISABLED = 0x2.

Now compute each:

1. k.tran = 66048
66048 = ? 65536 (0x10000, DONT_EXPIRE_PASSWORD) + 512 (0x200, NORMAL_ACCOUNT) = 66048. Yes.
No ACCOUNTDISABLE (2 not set), no DONT_REQUIRE_PREAUTH. So not roastable.

2. svc_legacy = 4260352
4260352 - 4194304 (DONT_REQUIRE_PREAUTH) = 66048 = DONT_EXPIRE_PASSWORD + NORMAL_ACCOUNT. So 4260352 = 0x410200? Let's check: 0x400000 = 4194304, 0x10000=65536, 0x200=512. Sum = 4260352. Yes. No ACCOUNTDISABLE. So enabled + no preauth → AS-REP roastable. ✓

3. m.do = 4194818
4194818 - 4194304 = 514 = 512 + 2 = NORMAL_ACCOUNT + ACCOUNTDISABLE. So disabled. Not included.

4. h.vu = 512 = NORMAL_ACCOUNT only. Enabled, but preauth required. No.

5. svc_scan = 4194816 = 4194304 + 512 = DONT_REQUIRE_PREAUTH + NORMAL_ACCOUNT. Enabled. ✓

6. p.ly = 514 = 512 + 2 = disabled. No.

7. t.ha = 590336
590336: let's decompose. 0x20000 = 131072 (MNS_LOGON). 0x10000 = 65536. 0x80000 = 524288. 524288 + 65536 = 589824. 590336 - 589824 = 512. So 0x80000 + 0x10000 + 0x200 = 590336? 524288+65536+512 = 590336. Yes. So TRUSTED_FOR_DELEGATION + DONT_EXPIRE_PASSWORD + NORMAL_ACCOUNT. Enabled, but preauth required (0x400000 not set). Note: TRUSTED_FOR_DELEGATION — hmm, actually in Kerberos, accounts with TRUSTED_FOR_DELEGATION... no, pre-auth still required. Actually there's a subtlety: ImpactedByKDCBlock... Not relevant. So no.

Hmm, but wait — actually some tools consider "Kerberos pre-auth not required" only via DONT_REQUIRE_PREAUTH flag. So t.ha not included.

8. svc_old = 4260354 = 4260352 + 2 = DONT_REQUIRE_PREAUTH + DONT_EXPIRE_PASSWORD + NORMAL_ACCOUNT + ACCOUNTDISABLE. Disabled. No.

9. q.lam = 66050 = 65536 + 512 + 2 = disabled. No.

10. n.cao = 12648960
12648960: decompose. 0xC00000 = 12582912 (0x800000 PASSWD_EXPIRED + 0x400000 DONT_REQUIRE_PREAUTH). 12648960 - 12582912 = 66048 = 0x10200. So flags: PASSWD_EXPIRED + DONT_REQUIRE_PREAUTH + DONT_EXPIRE_PASSWORD + NORMAL_ACCOUNT. No ACCOUNTDISABLE → enabled. No preauth → AS-REP roastable. ✓

Note: password expired — in newer Windows, AS-REQ with expired password... Actually KDC will return KDC_ERR_KEY_EXPIRED but still may send... Actually with no pre-auth required, the KDC returns the error in clear text within the AS-REP, which still allows roasting? Hmm. Actually with expired password and pre-auth not required, the KDC sends the error message unencrypted, so no hash. But typically tools like Impacket's GetNPUsers report "KDC_ERR_KEY_EXPIRED" and it's not roastable... Actually, hmm. Let me think.

Actually, for accounts with expired password, GetNPUsers shows them but the hash is derived... Let me recall: Impacket GetNPUsers handles KRB-ERROR responses. If the error code is KDC_ERR_PREAUTH_FAILED it shows the hash. If KDC_ERR_KEY_EXPIRED... In newer Windows versions, the KDC returns the error unencrypted. But there's a known behavior: for non-preauth accounts with expired passwords, Impacket can still get... Hmm.

Actually there's a well-known thing: Password expired accounts are still AS-REP roastable in many cases because the KDC error is sent in clear text — no. Let's think more carefully.

The AS-REP roastable condition: no pre-auth required. The KDC responds with an AS-REP containing the ticket encrypted with the user's key (or error). If password is expired, the KDC sends KRB-ERROR with KDC_ERR_KEY_EXPIRED. In Windows Server 2012+, this error is... I believe still unsigned/clear. So no hash.

Hmm, but the question here is simpler and likely just wants flag decoding. The question says "vừa đang BẬT (không bị vô hiệu hóa) vừa AS-REP roast được (không yêu cầu Kerberos pre-auth)". So criteria: not ACCOUNTDISABLE, and DONT_REQUIRE_PREAUTH set. That gives svc_legacy, svc_scan, n.cao.

But n.cao has PASSWD_EXPIRED (0x800000). Hmm, the question only specifies two criteria. Should we exclude n.cao? The question asks specifically for the two conditions. I think the intended answer includes n.cao but perhaps with a note about the expired password.

Hmm, tricky. Let me reconsider: this looks like a test with traps. Traps: m.do (has preauth flag but disabled), svc_old (has preauth flag but disabled), p.ly and q.lam (disabled), t.ha (TRUSTED_FOR_DELEGATION, not preauth flag), k.tran and h.vu (normal). n.cao has password expired — could be a third trap where technically it's still roastable? Let's check Impacket behavior.

Actually in Impacket's GetNPUsers.py, there's handling: if the response is a KRB-ERROR with KDC_ERR_PREAUTH_REQUIRED... no. Let's recall the code:

```
if self.getTaskStatus(task) ...
```
It sends AS-REQ with no preauth data. Then:
- If KRB-AS-REP received → extract hash (etype 23 or 17 etc.)
- If KRB-ERROR with code KDC_ERR_PREAUTH_FAILED → the error message contains the encrypted pa-data? Actually in that case the KDC includes the timestamp in the error, encrypted... Impacket handles this by constructing the hash from the error data.
- If KRB-ERROR with KDC_ERR_KEY_EXPIRED or KDC_ERR_PASSWORD_EXPIRED → prints "[ERROR] KDC Policy rejects pre-authentication!" Hmm no.

Actually I recall output lines like:
```
[-] User svc_ldap has no AS-REP (KDC_ERR_PREAUTH_REQUIRED)
```
and
```
[*] Getting: domain.local/svc_ldap:...
```

Hmm, there's a known issue where expired password accounts appear as "-2135" or similar. I think Impacket prints "[x] ..." Let me not over-engineer.

Given the question's explicit criteria (enabled + no preauth), the answer should be svc_legacy, svc_scan, n.cao. I'll mention the caveat about n.cao's password expired flag but include it since the criteria given are those two.

Hmm, but if the intended answer excludes n.cao... Let me reconsider the design of the puzzle. The list has 10 accounts. Let's classify:

- k.tran: 66048 → normal, enabled, preauth required
- svc_legacy: 4260352 → enabled, no preauth ✓
- m.do: 4194818 → disabled, no preauth
- h.vu: 512 → enabled, preauth required
- svc_scan: 4194816 → enabled, no preauth ✓
- p.ly: 514 → disabled, preauth required
- t.ha: 590336 → enabled, preauth required, trusted for delegation
- svc_old: 4260354 → disabled, no preauth
- q.lam: 66050 → disabled, preauth required
- n.cao: 12648960 → enabled, no preauth, password expired ✓ (with caveat)

So the answer: svc_legacy, svc_scan, n.cao.

Let me present the decoding table nicely.

Let me double-check n.cao = 12648960 in hex: 12648960 / 16 = 790560, ... let's compute hex: 0xC10200 = 12*16^5? 0xC00000 = 12582912. 0xC10200 = 12582912 + 0x10000 (65536) + 0x200 (512) = 12648960. ✓ So flags: 0x100000? no. 0xC00000 = 0x800000 | 0x400000. Yes: PASSWD_EXPIRED + DONT_REQUIRE_PREAUTH. Plus 0x10000 DONT_EXPIRE_PASSWORD, 0x200 NORMAL_ACCOUNT. Correct.

Interesting: DONT_EXPIRE_PASSWORD set but PASSWD_EXPIRED set too — that's a common combo actually (the password expired flag persists). Hmm, actually if DONT_EXPIRE is set, the password shouldn't be marked expired. Anyway.

Also check svc_legacy: 0x410200 — 0x400000 (DONT_REQUIRE_PREAUTH) + 0x10000 + 0x200. ✓
svc_scan: 0x400200 = 4194304+512 = 4194816 ✓.
svc_old: 0x410202 ✓.
m.do: 0x400202 = 4194304+512+2 = 4194818 ✓.
t.ha: 0x90200 = 524288+65536+512 = 590336 ✓.
q.lam: 0x10202 = 65536+512+2 = 66050 ✓.
p.ly: 0x202 = 514 ✓.
h.vu: 0x200 = 512 ✓.
k.tran: 0x10200 = 66048 ✓.

Answer.

Format: last line `ĐÁP ÁN: svc_legacy, svc_scan, n.cao`

</details>
