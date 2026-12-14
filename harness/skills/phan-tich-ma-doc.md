---
name: phan-tich-ma-doc
description: "Quy trình phân tích tĩnh mẫu mã độc (PE, .NET, ELF, script, Office, PDF), trích IOC, giải mã lớp làm rối, viết và kiểm luật YARA, viết báo cáo. Dùng khi: người dùng đưa file mẫu, hash, đoạn script đáng ngờ, log hoặc yêu cầu phân tích mã độc, viết YARA, trích IOC."
---
# Phân tích mã độc (chỉ tĩnh)

1. **Nhận mẫu**: file trên máy -> `sample_add`; đoạn script dán vào -> phân tích trực tiếp, chạy giải mã bằng `run_python` (đưa script vào dạng chuỗi, KHÔNG exec).
2. **Tổng quan**: file nhị phân hoặc lớn -> `sample_triage` (loại file, hash, entropy, packer, import, IOC thô). Script ngắn đã đọc hết bằng `read` thì giải mã luôn bằng `run_python`; chỉ `sample_add` khi cần hash cho báo cáo hoặc cần đọc file bằng code.
3. **Đào sâu** bằng `run_python` trên `/samples/<sha256>`:
   - script làm rối: tách từng lớp (base64, gzip/deflate, XOR, char-code, nối chuỗi, đảo chuỗi), in kết quả mỗi lớp;
   - PE: pefile (section, resource, overlay), capstone để xem đoạn mã ở entry hoặc hàm giải mã; .NET: dnfile;
   - cấu hình nhúng (C2, khóa, mutex): tìm khối entropy cao, thử khóa XOR/RC4/AES khi có bằng chứng về khóa; khóa thường được ghép/đảo/băm từ chuỗi khác trong mẫu — lần theo đúng code dựng khóa.
4. **Đối chiếu**: chỉ khi được phép, `web_search` tên họ mã độc hoặc đặc điểm (không gửi IOC sự cố nếu chưa được phép); đọc báo cáo của hãng bảo mật bằng `web_fetch`.
5. **YARA**: viết luật dựa trên chuỗi/đoạn mã đặc trưng (không dựa vào chuỗi thư viện phổ biến), có `condition` giới hạn loại file và kích thước; chạy `yara_test` trên mẫu đích và toàn kho để thấy không khớp bừa.
6. **Báo cáo** theo khung:
   - Kết luận: loại mã độc, mức nguy hiểm, mức chắc chắn
   - Thông tin mẫu: hash, loại, kích thước
   - Hành vi suy ra từ phân tích tĩnh (ghi rõ "suy ra", vì không chạy mẫu)
   - Bảng IOC: loại | giá trị (defang: hxxp, [.]) | nguồn (offset/lớp giải mã) | độ tin cậy
   - MITRE ATT&CK: chỉ liệt kê kỹ thuật có bằng chứng, kèm bằng chứng
   - Luật YARA đã kiểm (kèm kết quả yara_test)
   - Việc nên làm tiếp (phân tích động trong sandbox chuyên dụng, nếu cần)

Không thực thi mẫu. Không truy cập URL/IP trong mẫu.
