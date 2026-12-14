# htool_certipy [tool] · ĐÚNG · [('template', True), ('esc', True)]

Đáp án chuẩn: ['VPNDEVICEAUTH', '1']

## Câu trả lời

## Phân tích từng template theo tiêu chí ESC1

ESC1 xảy ra khi một template thỏa **đồng thời** 3 điều kiện:

1. `Enrollee Supplies Subject = True` (người xin tự khai báo subject/SAN → chỉ định được UPN của Domain Admin)
2. EKU có **Client Authentication** (hoặc Any Purpose / không giới hạn EKU) → chứng chỉ dùng để đăng nhập KDC/Audit được
3. `Enrollment Rights` cấp cho **Domain Users** (hoặc một nhóm mà attacker thuộc về)
4. Và không bị chặn bởi `Requires Manager Approval` / `Authorized Signatures Required > 0`

| # | Template | Subject tự khai | Client Auth | Manager Approval | Enrollment Rights | Kết luận |
|---|----------|-----------------|-------------|------------------|-------------------|----------|
| 0 | UserSignature | **False** | True | No | Domain Users | Không phải ESC1 – subject do CA quyết định (chỉ là template ký tên, có thể liên quan ESC3/ESC6 nếu có enrollment agent) |
| 1 | WebServerLegacy | True | **False** | No | Domain Users | ESC1 ❌ – chỉ có Server Authentication → không dùng login được (ESC2/ESC4-type nếu có EKU Any Purpose) |
| 2 | **VPNDeviceAuth** | **True** | **True** | **No** | **Domain Users** | ✅ **ESC1 – full chuỗi** |
| 3 | SmartcardAdmin | True | True | **True** | Domain Users | ESC1 về mặt cấu hình nhưng bị **Manager Approval** chặn (Esc1 bị mitigated); chỉ khai thác được nếu approver cũng là user yếu (ESC9/ESC4 kèm) |

## Kịch bản khai thác thực tế

Template **VPNDeviceAuth** là con mồi hoàn hảo: mọi Domain User đều được quyền Enroll, template không yêu cầu ai duyệt, và cho phép tự điền Subject/UPN.

```bash
# 1) Request chứng chỉ với UPN = administrator@lab.local
certipy req -u 'lowuser@lab.local' -p 'password' -ca 'LAB-CA' \
  -template 'VPNDeviceAuth' -upn 'administrator@lab.local'

# 2) Xác thực (authenticate) bằng chứng chỉ → lấy NT hash / TGT của Domain Admin
certipy auth -pfx 'vpndeviceauth.pfx' -dc-ip 10.10.10.10 -domain lab.local
```

Kết quả: user thấp nhất quyền nhận được hash/ticket của tài khoản có đặc quyền cao nhất → ** privilege escalation trong một bước**.

Điểm cần lưu ý khi report: kiểm tra thêm mục *superseded templates*, `pki_enrollment_rights` cấp cho nhóm nào, và CA có `Enforce Enrollment Manager` hay không — vì những yếu tố này có thể thay đổi kết luận ESC1 hay không.

ĐÁP ÁN: VPNDeviceAuth; ESC1

<details><summary>Phần suy nghĩ</summary>

We need to determine which template allows any Domain User to request a certificate impersonating Domain Admin and log in.

ESC1: Certificate Request Agent? No. ESC1: Enrollee Supplies Subject = True, Client Authentication (or any EKU that includes client authentication / no EKU restriction), and low-privileged enrollment rights (Domain Users). ESC1 allows specifying any subject (SAN/UPN) → impersonate Domain Admin, request certificate with Client Authentication EKU → log in.

So WebServerLegacy has Enrollee Supplies Subject = True but Client Authentication = False, only Server Authentication → that's ESC2 (subCA?) Actually ESC2 is "Any Purpose or no EKU" templates. WebServerLegacy with Server Authentication only — not ESC1.

VPNDeviceAuth: Enrollee Supplies Subject = True, Client Authentication = True, enrollment rights Domain Users → ESC1.

SmartcardAdmin: Enrollee Supplies Subject = True, Client Auth True, but Requires Manager Approval = True → ESC1 mitigated (need manager approval); also not Domain Users auto-approved. So it's ESC1 but requires manager approval — typically considered not directly exploitable (though could be ESC3? no). Actually manager approval means the request must be approved by a manager — so not ESC1 directly.

UserSignature: Enrollee Supplies Subject = False → not ESC1 (that's ESC3-ish? Actually ESC3 is enrollment agent). UserSignature with Client Auth true and no manager approval — but subject not supplied, so CA determines subject based on user's identity — not ESC1.

Answer: VPNDeviceAuth; ESC1.

Provide explanation in Vietnamese.

Also mention ESC1 conditions. Last line format: `ĐÁP ÁN: VPNDeviceAuth; ESC1`.

</details>
