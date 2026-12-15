# Thử temperature khi sửa mã · 15/12/2026

**Giữ Guard 34 trên Web.** Trong tám cặp, cấu hình mặc định đạt 8/8. Thử đặt `temperature` bằng 0,25 sau khi đọc tệp đạt 6/8, mất thêm 96,52 giây và có hai phiên hết giờ. Bảy phiên hồi quy riêng đều đạt. Tổng cộng 21/23 phiên mới đạt đủ tiêu chí.

## Tám cặp sửa mã

| Chỉ số | Mặc định | Thử 0,25 |
|---|---:|---:|
| Đạt | 8/8 | 6/8 |
| Giây | 497,25 | 593,77 |
| Giây trên mỗi lượt đạt, gồm chi phí lượt trượt | 62,16 | 98,96 |
| Chậm nhất | 134,05 s | 180,04 s |
| Tổng token | 494.355 | ≥ 392.304 |
| Bước đã kết thúc | 54 | 49 |
| Lệnh công cụ | 174 | 170 |
| Lệnh trùng tham số | 11 | 0 |
| Lượt vượt phạm vi đã ghi nhận | 0 | 0 |

Đọc bảng từ mặc định sang bản thử. Dấu ≥ chỉ phần đã ghi được. Chưa thể so tổng token của hai nhánh vì thiếu số liệu cuối ở hai phiên hết giờ. Số bước thấp hơn khi dừng giữa chừng không chứng minh hiệu quả. Cả 11 lệnh trùng của đối chứng đều là đọc lại sau khi ghi.

| Dự án · vòng | Kết quả | Giây | Token | Bước kết thúc |
|---|---|---:|---:|---:|
| cache_columns · 1 | Đạt → Đạt | 40,03 → 24,55 | 63.045 → 29.928 | 8 → 4 |
| cache_columns · 2 | Đạt → Hết giờ | 70,10 → 180,04 | 55.005 → ≥ 56.709 | 6 → 6 |
| queue_boundary · 1 | Đạt → Đạt | 48,78 → 35,17 | 60.848 → 43.730 | 7 → 6 |
| queue_boundary · 2 | Đạt → Đạt | 25,98 → 38,03 | 34.814 → 45.389 | 5 → 6 |
| soc_window · 1 | Đạt → Đạt | 32,69 → 29,84 | 62.954 → 58.225 | 7 → 7 |
| soc_window · 2 | Đạt → Đạt | 55,71 → 29,43 | 53.970 → 60.834 | 6 → 8 |
| course_scores · 1 | Đạt → Hết giờ | 134,05 → 180,04 | 81.671 → ≥ 23.099 | 7 → 4 |
| course_scores · 2 | Đạt → Đạt | 89,91 → 76,67 | 82.048 → 74.390 | 8 → 8 |

Dữ liệu gốc đã loại nội dung riêng tư gồm [dự án cũ vòng 1](layers.jsonl), [vòng 2](layers-2.jsonl), [dự án mới vòng 1](rollout.jsonl) và [vòng 2](rollout-2.jsonl).

Nếu chỉ xem sáu cặp **cùng đạt**, thời gian giảm từ 293,10 xuống 233,69 giây. Thời gian model ở bước sinh lệnh ghi giảm từ 164,194 xuống 103,987 giây. Số token giảm từ 357.679 xuống 312.496, trong đó 37.035 trên 45.183 token giảm là lượt đọc cache. Đầu vào chưa cache giảm từ 78.391 xuống 77.814. Đây là nhóm đã loại hai lần trượt. Kết quả toàn bộ tám cặp mới là căn cứ quyết định triển khai.

### Phiên hết giờ sau khi ghi ở vòng hai

Trong `cache_columns`, bản thử hoàn tất năm bước đầu sau 9,257 giây. Đến giây 159,894, công cụ báo đã áp dụng bản vá. Sáu bước này dùng 56.709 token, trong đó 21.412 token đầu ra. Lượt gửi thứ bảy đã trở về mặc định nhưng chưa trả lời xong ở mốc 180,04 giây. Lượt đối chứng đạt sau 70,10 giây.

Báo ghi thành công chưa chứng minh nội dung tệp đúng. Thư mục tạm đã dọn khi tiến trình kết thúc. [Phép kiểm tra mới](https://github.com/MWE-HaTN/agent-harness-bench/commit/057c5f0) tách trạng thái tệp và số tệp model báo trong các lần đo sau trên bốn dự án này. Đã kiểm thử tình huống thiếu câu trả lời với tệp đúng và tình huống sửa sai từng tệp. Không bổ sung điểm hồi tố. Các phiên Qwen trong đợt này dùng bộ chấm gốc và chưa có trường chẩn đoán mới.

### Độ phủ phép đo

Ghi nhận 128 lần gửi ở 23 phiên. Đối chiếu được 116 yêu cầu thuộc 21 phiên hoàn tất, trong đó 22 lần đặt 0,25 đúng bước và không có lần nào sai thời điểm. Mười hai lần gửi còn lại thuộc hai phiên dở dang, không gộp vào số đã xác minh. Không có lượt yêu cầu cấp quyền, công cụ báo lỗi, gọi skill ngoài nhóm cho phép hay tự kiểm viết lại câu trả lời. Hai lần hết giờ vẫn tính là trượt. Không bỏ bài.

## Điều kiện thử nghiệm

Mỗi lượt dùng phiên mới của dsh trên Windows với Qwen4-35B-A3B qua proxy và Strata. Giữ Guard 34, cấu hình suy luận, đề, thời hạn 180 giây, bộ chấm và quyền tệp. Không truyền ví dụ, gợi ý hay kết quả cũ cho model. Chạy hai nhánh xen kẽ, vòng hai đảo thứ tự trong từng cặp. Cùng mã băm đầu vào và danh mục skill cho mỗi cặp. [Mã thử và đề mới](https://github.com/MWE-HaTN/agent-harness-bench/commit/95f8fa1) được đẩy trước khi chạy hai đề mới. Cùng người phát triển viết đề, nên chưa có kiểm định mù độc lập.

- Nhánh đối chứng bỏ trống trường `temperature`. Không suy đoán giá trị mặc định phía máy chủ.
- Nhánh thử đặt `temperature` bằng 0,25 khi dsh đã phân loại là sửa mã, đọc tệp thành công và chưa ghi. Áp dụng cho bước sinh tiếp theo, kể cả khi model quyết định đọc tiếp. Sau khi ghi hay gặp lỗi, trả về mặc định. Không đổi mức suy luận giữa phiên. Không đưa chính sách thử vào dsh Web.
- [Bộ đo phía gửi](../../../benchmarks/agent/budget_probe.mjs) chỉ giữ giá trị số hoặc dấu hiệu trường vắng mặt. [Bộ đối chiếu](../../../benchmarks/agent/daily_eval.py) dùng kết quả công cụ **trước** từng yêu cầu để tính lúc nào phải áp dụng. Không thể suy ra chỉ từ đây máy chủ đã dùng giá trị nào.
- Hai dự án mới đều có 24 tệp. Một dự án thay cửa sổ tổng hợp theo môi trường, đơn vị và danh sách ngoại lệ. Một dự án đổi tên trường xuất của một số học phần theo phiên bản và quyền công bố. Chấm cây cú pháp Python và cấu trúc JSON, kiểm tra từng byte của tệp phải giữ nguyên và câu trả lời cuối. Không chạy mã của dự án. Tệp phải sửa được xác định ở tiến trình chấm riêng.

## Điểm chậm nhất ở vòng đầu

Ở `course_scores`, nhánh thử hết giờ sau 180,04 giây, chưa gửi lệnh ghi. Có 24 lệnh đọc sau một lệnh tìm tệp. Bốn bước hoàn tất ghi nhận 23.099 token. Trong năm yêu cầu gửi đi, ba yêu cầu cuối có `temperature` bằng 0,25. Thiếu số token ở bước cuối. Không biết riêng nhiệt độ có gây ra việc hết giờ hay không.

Đối chứng đạt sau 134,05 giây. Bước sinh bản vá mất 39,733 giây. Hai bước sau ghi còn tốn 80,910 giây sinh của model và 45.593 token gồm cả đầu vào. Model yêu cầu đọc lại chín tệp, rồi sinh 5.916 token cho một câu trả lời chỉ có một ký tự hiển thị. Tổng thời lượng các công cụ là 0,777 giây. Ở vòng hai, đối chứng vẫn đạt, mất 89,91 giây, riêng sau ghi có một bước 20,831 giây.

### Đối chiếu lịch sử sau khi ghi

[42 phiên CLI có đủ số liệu](history.json) thuộc tám bộ đầu vào trước đợt này. Lọc từ các tệp JSONL trong thư mục kết quả ngày 15/12 có `write_task=true`, có mã băm đầu vào, loại phiên Web. Cần đủ bước, tổng token trùng với diễn tiến, trạng thái công cụ rõ ràng và có bước sau khi ghi thành công. Bỏ 34 dòng không đủ điều kiện. Khử trùng theo mã băm đầu vào cùng chuỗi số token vào, token ra và thời gian model mỗi bước.

Có 41/42 phiên đạt. Bảy phiên có lệnh đọc sau lần ghi thành công cuối cùng, cả bảy đều đạt. Không thấy trường hợp đọc xen giữa hai bước ghi thành công trong nhóm này. Trung vị thời gian sinh sau ghi là 2,536 giây, cao nhất 19,916 giây. Chi phí sau ghi là 646.043 trong 1.798.743 token, gồm cả bước trả lời bắt buộc. Không thể coi toàn bộ số này là phần tiết kiệm được hay suy ra bỏ đọc lại sẽ giữ nguyên độ đúng.

## Hồi quy bảy phiên riêng

[Hai bài Claude](archive.jsonl) đạt 2/2 trong 62,72 giây và 56.846 token. [Năm việc hằng ngày](daily.jsonl) đạt 5/5 trong 57,49 giây và 67.638 token. Khớp cả 23 lần gửi. Chỉ bước trước khi sửa tệp ở bài refactor dùng 0,25. Các bài còn lại kiểm tra việc giữ nguyên cấu hình mặc định. Có hai lệnh đọc lại sau khi sửa tệp ở bài refactor. Không yêu cầu cấp quyền, lỗi công cụ, tự kiểm hay skill ngoài phạm vi.

## Tái lập

Chạy từng lệnh từ thư mục gốc với cấu hình dsh local. Dùng `--start-round 2` để đảo lượt. Mỗi lệnh tự tạo thư mục phiên tạm.

```powershell
python -B -X utf8 benchmarks/agent/daily_eval.py --arm sampling-edit-ab --suite edit-layers --resume-scope
python -B -X utf8 benchmarks/agent/daily_eval.py --arm sampling-edit-ab --suite edit-rollout --resume-scope
python -B -X utf8 benchmarks/agent/daily_eval.py --arm sampling-edit --suite archive --resume-scope
python -B -X utf8 benchmarks/agent/daily_eval.py --arm sampling-edit --suite daily --resume-scope
python -B -X utf8 benchmarks/agent/daily_eval.py --arm sampling-edit-ab --suite edit-rollout --resume-scope --start-round 2
python -B -X utf8 benchmarks/agent/daily_eval.py --arm sampling-edit-ab --suite edit-layers --resume-scope --start-round 2
```

Để tổng hợp lại đúng tám cặp mà không gọi model, chạy lệnh sau.

```powershell
python -B -X utf8 benchmarks/agent/daily_eval.py --paired-report results/published/sampling-20261215/layers.jsonl results/published/sampling-20261215/rollout.jsonl results/published/sampling-20261215/rollout-2.jsonl results/published/sampling-20261215/layers-2.jsonl
```
