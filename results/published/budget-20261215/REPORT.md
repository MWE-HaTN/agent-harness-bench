# Thử giới hạn suy luận trong dsh · 15/12/2026

**Giữ cấu hình Web hiện tại.** Cả hai mức đều hết giờ ở bài JavaScript mà đối chứng làm xong trong 50,20 giây. Trần suy luận theo lần sinh không giới hạn lượng đầu vào đọc lại, số lệnh hoặc tổng token của phiên. Không thay đổi Strata, proxy đang chạy hay cấu hình Web.

## Kết quả 29 phiên mới

Có 24/29 phiên đạt tiêu chí đầy đủ. Không ghi nhận yêu cầu cấp quyền hoặc gọi skill ngoài nhóm cho phép. Lần tự kiểm duy nhất giữ nguyên câu trả lời. Không có đủ bằng chứng để khẳng định mọi lần tự kiểm đều an toàn.

| So sánh trên cùng chín bài | Đạt | Giây | Token | Bước kết thúc | Lệnh | Lệnh trùng |
|---|---:|---:|---:|---:|---:|---:|
| Đối chứng cho 2.048 | 8/9 | 216,46 | 239.634 | 33 | 55 | 0 |
| Thử 2.048 | 6/9 | 340,69 | ≥ 370.076 | 36 | 59 | 0 |
| Đối chứng cho 4.096 | 8/9 | 209,35 | 228.109 | 32 | 56 | 0 |
| Thử 4.096 | 8/9 | 369,88 | ≥ 655.791 | 50 | 87 | 2 |

Hai đối chứng dùng chung bảy phiên cũ và hằng ngày trong đợt này. Mỗi nhóm có thêm hai phiên sửa dự án riêng, nên bốn dòng không cộng thành 36 phiên độc lập. Cùng đạt 8/9 ở mức 4.096 nhưng mất bài JavaScript và lấy lại bài đối chiếu bằng chứng. Không có cải thiện đồng thời về độ đúng, thời gian và chi phí.

| Bộ đề | Đối chứng | 2.048 | 4.096 |
|---|---|---|---|
| Hai bài cũ | 2/2 · 67,16 s · 81.237 token | 0/2 · 199,51 s · ≥ 207.843 | 1/2 · 209,54 s · ≥ 469.971 |
| Năm bài hằng ngày | 4/5 · 53,54 s · 46.926 | 5/5 · 54,57 s · 41.656 | [5/5 · 47,08 s · 57.207](daily-4k.jsonl) |
| Sửa hai dự án | 2/2 · 95,76 s · 111.471 ở đợt đầu và 2/2 · 88,65 s · 99.946 ở đợt sau | 1/2 · 86,61 s · 120.577 | 2/2 · 113,26 s · 128.613 |

Ghi nhận đúng cấu hình yêu cầu ở 133/133 lần gửi từ dsh. Chỉ 27/29 phiên có đủ dữ liệu đối chiếu sau khi model chạy xong. Hai phiên hết giờ giữ nguyên trạng thái thiếu tổng token, không cộng thành 0. Số token trong bảng gồm cả phần dsh đọc từ cache.

## Những lần trượt và chi phí phát sinh

- [Mức 2.048 trên hai bài cũ](archive-budget.jsonl) đạt 0/2. Bài PowerShell có câu trả lời đúng nhưng bộ lọc đã chặn một lần gọi Python sai cú pháp. Model sửa được ở lần sau. Bước lỗi chỉ sinh 456 token, không đủ chạm trần. Bài JavaScript hết giờ sau 180,02 giây. Chín yêu cầu gửi đi, tám lượt sinh đã có bộ đếm, ít nhất 185.651 token. Hai lần gọi Python báo lỗi, có một `UnicodeDecodeError`.
- [Mức 4.096 trên hai bài cũ](archive-4k.jsonl) đạt 1/2. Bài JavaScript cũng hết giờ sau 180,02 giây. Có 21 lượt sinh với bộ đếm, 20 bước kết thúc, 19 yêu cầu Python, ba kết quả lỗi gồm một `ValueError`, một kết quả chưa xác định. Không có lệnh trùng theo tên và tham số. Tổng ít nhất 450.775 token. Đếm lệnh giống hệt nhau không phát hiện được phiên dài này. [Đối chứng](archive-control.jsonl) đạt 2/2, bài JavaScript gặp một `UnicodeDecodeError` rồi xử lý thành công.
- [Dự án 16 tệp ở mức 2.048](layers.jsonl) có bản vá đầu không đủ thông tin đường dẫn, bị chặn trước khi ghi. Bản vá sau sửa đúng tám tệp. Tự kiểm lặp nguyên câu trả lời và dùng 14.997 token. Bài vẫn trượt tiêu chí phạm vi. Với [mức 4.096](layers-4k.jsonl), cả hai dự án đạt nhưng mất thêm 24,61 giây và 28.667 token so với đối chứng cùng nhóm.
- [Năm việc hằng ngày](daily.jsonl) ở mức 2.048 đạt 5/5, đối chứng đạt 4/5 vì sai bài đối chiếu bằng chứng. Cả hai nhánh đều đọc ba tệp trong bài đó. Không bước nào trong nhóm hằng ngày sinh đủ 2.048 token đầu ra. Chưa thể quy thay đổi điểm cho trần.

## Phạm vi có thể chịu tác động

[Đối chiếu 164 phiên CLI cũ](history.json) từ 30 tệp trong các đợt ngày 15/12 chỉ lấy lượt có đủ từng bước, mã băm đề và số token khớp tổng. Có 26 đầu vào khác nhau. Loại trùng bằng mã băm đầu vào kết hợp bộ đếm token và thời gian từng bước. Đây là đánh giá lại dữ liệu đã công bố, không tính vào số phiên mới.

| Nhóm | Phiên | Bước | Bước có đầu ra ≥ 2.048 | Bước có đầu ra ≥ 4.096 |
|---|---:|---:|---:|---:|
| Sửa mã | 57 | 308 | 19 | 5 |
| Đọc dữ liệu | 28 | 80 | 8 | 2 |
| Phân tích tĩnh | 26 | 97 | 14 | 5 |
| Văn bản | 53 | 56 | 0 | 0 |
| Tổng | 164 | 541 | 41 | 12 |

Các bước có ít nhất 2.048 token đầu ra chiếm 38,67% thời gian sinh. Với 4.096 token là 18,50%. Đây là tỷ trọng thời gian của cả bước, không phải phần thời gian có thể tiết kiệm. Trong các phiên có bước dài tương ứng, 32/34 và 9/10 vốn đã đạt. Ép kết thúc sớm có nguy cơ mất kết quả đúng.

## Phương pháp và giới hạn

- [Cấu hình dsh tạm](../../../benchmarks/agent/state_eval.py) giữ nguyên quyền, công cụ và nội dung đề. Nhánh chuẩn giữ cấu hình đang dùng. Nhánh thử đặt mức `high` trong hồ sơ pi-ai, khai báo ánh xạ mức suy luận và cùng một ngân sách ở bốn mức. Vì vậy đây là so sánh cả cấu hình gửi yêu cầu. Không thể tách riêng hiệu ứng của trường ngân sách. Proxy vẫn tự chọn mức như trước.
- [Đầu dò cục bộ](../../../benchmarks/agent/budget_probe.mjs) nghe sự kiện gửi yêu cầu của Node trong tiến trình dsh thử nghiệm. Đối chiếu số lần gửi và giá trị `thinking_budget_tokens` với số lượt sinh có bộ đếm. Số 0 biểu thị không có trường ngân sách trên đường từ dsh tới proxy. Không suy ra máy chủ không có mặc định. Không lưu nội dung, header hay khóa trong dữ liệu công bố.
- Đã kiểm tra [proxy](../../../harness/proxy.py) bằng yêu cầu tổng hợp và đọc hàm `reasoning_budget` trong mã máy chủ Strata cục bộ. Trường ngân sách đi qua bước viết lại yêu cầu và là một tên được máy chủ nhận diện. Chưa có bộ đếm phía máy chủ xác nhận ngân sách tác động ở từng bước. Độ dài đầu ra trong dsh gồm cả suy luận, tham số và văn bản. Nếu toàn bộ đầu ra ngắn hơn trần thì bước đó không chứng minh tác dụng giới hạn. Nếu dài hơn thì vẫn chưa đủ để khẳng định đã chạm trần.
- Ngân sách tính cho **một lần model sinh**, không phải tổng chi phí bài. Một phiên có thể gọi lại model, đọc lại đầu vào lớn và lặp công cụ. Bộ đo dừng sau 180 giây. Một bước bị ngắt có thể thiếu số liệu, chỉ cộng được cận dưới của phiên.
- Mỗi bài ở mỗi nhánh có phiên dsh mới. Hai nhóm dự án đổi thứ tự chạy. Mức 2.048 dùng số vòng 2 để chạy nhánh thử trước ở dự án đầu tiên. Mức 4.096 dùng số vòng 1 để đảo thứ tự, đây là lượt chạy sau theo thời gian. Nhóm bài cũ chạy 2.048 trước rồi chuẩn. Bảy bài CLI của mức 4.096 dùng lại đối chứng đã chạy trong cùng đợt, cùng mã băm đầu vào. Không tính đối chứng cũ thành lượt mới.
- Các đề đã dùng trong vòng trước, phục vụ kiểm tra hồi quy. Không đặt mức ngân sách theo tên bài. Mẫu nhỏ, thời gian và lựa chọn công cụ có biến động. Kết quả không chứng minh mức tối ưu trên nhiệm vụ khác.

## Tái lập

Dùng cùng môi trường Windows, Qwen4-35B-A3B, dsh và proxy cục bộ. Tuần tự chạy các lệnh sau từ gốc repo. Tham số chỉ áp dụng cho tiến trình thử nghiệm.

```sh
python -X utf8 benchmarks/agent/daily_eval.py --arm budget-2048 --suite archive --resume-scope --rounds 1
python -X utf8 benchmarks/agent/daily_eval.py --arm budget-ab --suite edit-layers --resume-scope --rounds 1 --start-round 2
python -X utf8 benchmarks/agent/daily_eval.py --arm budget-ab --suite daily --resume-scope --rounds 1
python -X utf8 benchmarks/agent/daily_eval.py --arm budget-control --suite archive --resume-scope --rounds 1
python -X utf8 benchmarks/agent/daily_eval.py --arm budget-4k-ab --suite edit-layers --resume-scope --rounds 1
python -X utf8 benchmarks/agent/daily_eval.py --arm budget-4096 --suite archive --resume-scope --rounds 1
python -X utf8 benchmarks/agent/daily_eval.py --arm budget-4096 --suite daily --resume-scope --rounds 1
```
