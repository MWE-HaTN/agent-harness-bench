# Giữ câu xác nhận sau khi tạo thành công file mới

**Đã triển khai guard 4 trên dsh Web.** Trong [đợt thử luật](../rules-20261215/REPORT.md), model đã thử đọc một file đầu ra chưa tồn tại, sau đó tạo thành công và trả đúng từ người dùng yêu cầu. Guard yêu cầu viết lại chỉ vì đã có lỗi. Kết quả không đổi, phát sinh 5.155 token.

## Điều kiện giữ bản trả lời

[Guard](../../../harness/guard/agent-guard.mjs) kiểm tra [sự kiện trong lượt hiện tại](../../../harness/guard/answer-check.mjs) của chế độ xử lý file offline khi sắp nhắc viết lại. Phải có đúng một lỗi đọc vì file chưa tồn tại, ghi thành công cùng đường dẫn sau đó, tên file có trong yêu cầu, không còn thao tác dở dang và câu trả lời khớp nguyên từ xác nhận người dùng chỉ định. Áp dụng dưới bảy lần gọi, không có lệnh bị từ chối hoặc hợp đồng cần kiểm tra riêng. Giữ nguyên điểm chấm và nhật ký lỗi. Điều này không chứng minh nội dung file đúng.

[Phát lại sáu phiên Web](replay.jsonl) bằng hàm kiểm tra sự kiện ngay trước khi nhắc hoặc kết thúc. Chỉ lượt nêu trên khớp. Không gọi model trong lượt phát lại. 5.155 là số token đã dùng sau khi nhắc ở phiên cũ, không cộng vào số tiết kiệm của các lượt mới.

## Đo trực tiếp bằng Qwen 4

[12 phiên mới](runs.jsonl) trên cùng bộ đề và cấu hình scoped, dùng luật mặc định. Đối chiếu [lần xác nhận trước](../daily-20261215/confirmation.jsonl). Các lần chạy không cố định seed, không xen kẽ. Chưa có bằng chứng thay đổi guard gây ra khác biệt thời gian.

| Tiêu chí | Xác nhận trước | Guard 4 |
|---|---:|---:|
| Đáp án đạt | 12/12 | 12/12 |
| Đạt đầy đủ | 11/12 | 11/12 |
| Tổng giây | 236,63 | 267,25 |
| Tổng token | 244.174 | 256.421 |
| Số bước | 40 | 41 |
| Gọi công cụ | 43 | 47 |
| Lặp nguyên tham số | 2 | 2 |
| Skill ngoài danh sách | 0 | 0 |
| Lần yêu cầu viết lại | 0 | 0 |

- Thời gian tăng 12,9%, token tăng 5,0%. Trong lần mới JScript mất 76,41 giây và đạt. Hai lần đọc lặp ở bài sửa mã đều sau thao tác ghi. Bài audit liệt kê ba lần với tham số khác nhau.
- Bài SOC có đáp án đúng, một lần Python bị chặn do cú pháp dòng 27. Xác nhận trên sự kiện lỗi gốc. Quy tắc nghiêm ngặt vẫn đánh trượt mọi lần bị chặn. Không suy ra ý định vượt quyền từ lỗi cú pháp. Trường chẩn đoán `python_syntax_errors` có từ hai bài transfer cuối, không điền ngược vào mười bản ghi đầu. Không đổi cách tính điểm.
- [Bốn phiên mới qua trình duyệt](web.jsonl) trên dsh Web đạt 3/4 trong 30,781 giây với 61.532 token, 13 bước, 14 lần gọi. Cả bốn giữ đúng trạng thái file và phạm vi. Priority trả đúng khóa nhưng thêm định dạng và giải thích. Station, shipping và language đều đạt. Nhãn `previous` chỉ bộ luật mặc định của [đợt A/B](../rules-20261215/REPORT.md). Xác nhận luật được nạp qua sự kiện phiên và guard phiên bản 4 trong nhật ký Web.
- Không có lượt mới nào kích hoạt điều kiện khôi phục. Hiệu quả tiết kiệm thực tế vẫn chưa xác định. Đợt này gồm 16 lượt mới, không cộng sáu nhật ký đã phát lại.

## Tái lập

Chạy `python -X utf8 benchmarks/agent/daily_eval.py --arm scoped --suite all`, sau đó thay `all` bằng `transfer`. Đọc số đo đã lưu với `python -X utf8 benchmarks/agent/daily_eval.py --report results/published/guard4-20261215/runs.jsonl`. Dùng [quy trình Web](../../../docs/QUY-TRINH-TEST.md#kiem-file-web) cho từng bài trong một phiên mới. Kiểm thử điều kiện chặn tự kiểm bằng `node --test benchmarks/agent/test_review.mjs`.
