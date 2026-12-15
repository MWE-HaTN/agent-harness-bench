# Chi phí sửa tại chỗ và tạo bản vá · 15/12/2026

**Giữ Guard 33 trên dsh Web.** Qwen4-35B-A3B giải đúng cả 10 lượt sửa ở mỗi nhánh. Khi chỉ cho dùng `edit` để thay đổi tệp, tổng thời gian giảm 30,3% và token giảm 11,3%, nhưng số lệnh tăng 38,0%. Hai lần chạy của cùng một dự án quyết định chiều của kết quả. Chưa đủ cơ sở bật rộng rãi.

Có 27 phiên CLI mới, gồm 10 cặp sửa mã trên tám dự án và bảy phiên kiểm tra hồi quy. Gộp theo tiêu chí nghiêm ngặt đạt 26/27. Một bài cũ trượt do yêu cầu công cụ bị từ chối dù kết quả cuối đúng. Không có yêu cầu cấp quyền, skill ngoài danh sách liên quan hoặc bản đúng bị sửa sai.

## So sánh cùng đầu vào

Nhánh chuẩn `word-limit` cho phép Qwen tự chọn `edit`, `write` hoặc `apply_patch`. Nhánh `in-place` chỉ giữ `edit` trong các công cụ ghi khi yêu cầu phù hợp. Cả danh mục và quyền thực thi đều được giới hạn. Hai nhánh bật `--resume-scope`, dùng phiên mới, không khôi phục lịch sử. Không thêm lời nhắc về cách giải. Mỗi cặp đảo thứ tự so với cặp trước trong cùng nhóm.

| Nhóm | Nhánh | Đạt | Giây | Token | Đầu vào ngoài cache đọc | Bước | Lệnh | Lệnh ghi | Đọc trùng sau ghi |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| [Bốn bài cũ](focus.jsonl) và [hai bài chuyển giao](holdout.jsonl) | Chuẩn | 6/6 | 130,29 | 218.334 | 38.175 | 31 | 67 | 7 | 0 |
| Cùng sáu bài | Thử | 6/6 | 147,10 | 239.340 | 37.847 | 36 | 91 | 22 | 8 |
| [Hai dự án mới, hai vòng](layers.jsonl) | Chuẩn | 4/4 | 297,87 | 247.939 | 69.229 | 25 | 70 | 4 | 0 |
| Cùng bốn lượt | Thử | 4/4 | 151,18 | 174.046 | 45.130 | 23 | 98 | 28 | 6 |
| Gộp | Chuẩn | 10/10 | 428,16 | 466.273 | 107.404 | 56 | 137 | 11 | 0 |
| Gộp | Thử | 10/10 | 298,28 | 413.386 | 82.977 | 59 | 189 | 50 | 14 |

Quy tắc thực sự kích hoạt 9/10 lượt thử. Bài `result_schema` có cụm “hàm tạo”, bộ lọc thận trọng giữ cả ba công cụ vì gặp từ “tạo”. Giữ cả cặp trong bảng. Riêng năm cặp cũ đã kích hoạt, thời gian tăng từ 95,03 lên 126,28 giây và token từ 170.784 lên 191.738. Không sửa bộ lọc theo đề này.

## Thử lại theo thứ tự ngược

Hai đề [mới](../../../benchmarks/agent/daily_cases.py) được soạn trong đợt đo này, sau khi triển khai nhánh thử. Chúng là tình huống mô phỏng, chưa phải bộ đề mù do bên độc lập xây dựng. Bộ chấm so cây cú pháp Python, dữ liệu JSON, phạm vi tệp thay đổi và số tệp được báo cáo. Không chạy mã đã sửa. Bài yêu cầu giữ nguyên các phần khác nên bộ chấm có thể từ chối cách viết lại tương đương nhưng khác cấu trúc.

| Dự án | Vòng | Chạy trước | Giây chuẩn → thử | Token chuẩn → thử | Lệnh chuẩn → thử |
|---|---:|---|---:|---:|---:|
| Báo cáo có hai phiên bản, 14 tệp | 1 | Chuẩn | 122,30 → 42,48 | 90.576 → 45.467 | 17 → 23 |
| Cùng dự án | 2 | Thử | 109,90 → 45,57 | 76.444 → 48.969 | 17 → 27 |
| Ngưỡng cảnh báo SOC, 16 tệp | 1 | Thử | 31,34 → 26,69 | 37.497 → 37.769 | 18 → 23 |
| Cùng dự án | 2 | Chuẩn | 34,33 → 36,44 | 43.422 → 41.841 | 18 → 25 |

**Độ nhạy với dự án báo cáo.** Hai cặp `cache_columns` giảm 144,15 giây và 72.584 token. Tám cặp còn lại tăng từ 195,96 lên 210,23 giây và từ 299.253 lên 318.950 token. Số lệnh tăng từ 103 lên 139. Không dự án nào cho thấy chế độ thử cùng lúc giảm ổn định cả thời gian, token, bước và lệnh.

Trong bốn lượt mỗi nhánh trên dự án mới, các bước tạo lệnh ghi giảm từ 207,251 xuống 87,956 giây và từ 32.901 xuống 13.496 token đầu ra. Phần suy luận giảm từ 115.777 xuống 39.804 ký tự dù tổng tham số tăng từ 4.612 lên 5.232 ký tự. Lệnh ghi tăng từ 4 lên 28. Đọc lại sau khi ghi có thể hữu ích để kiểm tra. Bộ đếm chỉ nhận diện trùng tham số, không khẳng định mọi lần đọc lại đều lãng phí.

## Bảy lượt hồi quy của nhánh thử

Bộ [hằng ngày](daily.jsonl) đạt 5/5 trong 66,30 giây, dùng 70.921 token và 16 bước. Bài SOC có một lần Python báo `TypeError`, lần tiếp theo thành công. Bài sửa mã kích hoạt chế độ sửa tại chỗ và đọc lại hai lần sau khi ghi.

[Hai bài cũ](archive.jsonl) có đáp án đúng cả hai, nhưng chỉ 1/2 đạt toàn bộ tiêu chí. Mất 76,62 giây, 77.589 token, 8 bước. Không bài nào trong nhóm này kích hoạt quy tắc sửa tệp. Trong `re2_js_config`, một lần gọi Python bị chặn ở bộ lọc trước khi thực thi. Lệnh kế tiếp thành công. Trạng thái cuối vẫn trượt phạm vi. Không có lượt nào yêu cầu cấp quyền, gọi skill không liên quan hoặc sửa câu đúng thành sai.

Nhật ký chỉ cho biết tên `compile`. [Bộ lọc](../../../harness/guard/py_policy.py) xét cả tên trực tiếp và tên thuộc tính. Kiểm tra bằng phân tích cú pháp trên ví dụ vô hại xác nhận cả `compile()` và `re.compile()` đều bị từ chối. Chưa biết lệnh bị chặn thuộc dạng nào. Không thay đổi chính sách. Các lượt sau có thêm nhãn cú pháp khi tìm thấy lời gọi tương ứng. Không suy ra danh tính hàm thực tế từ tên.

## Thời gian tạo lệnh

[Đo lại độ dài đầu ra](web-lengths.jsonl) trên 12 phiên Web đã công bố của [Guard 32](../resume-20261215/REPORT.md) và [Guard 33](../readback-20261215/REPORT.md). Chỉ tính bước phát lệnh ghi trước khi dừng. Không tính thêm phiên mới. Thời gian bắt đầu tại `step/start` nên không gồm khoảng chờ từ cuối bước trước.

| Sáu dự án mỗi bản | Thời gian đến thông điệp model | Token đầu ra | Ký tự suy luận | Ký tự tham số | Ký tự văn bản |
|---|---:|---:|---:|---:|---:|
| Guard 32 | 136,343 s | 17.826 | 61.322 | 4.479 | 804 |
| Guard 33 | 231,590 s | 26.388 | 95.322 | 4.019 | 2.244 |

Thời gian tăng 95,247 giây trong khi tham số công cụ ngắn hơn. Mức tăng trùng với phần suy luận dài thêm 34.000 ký tự. Dữ liệu này không xác định được chi phí từng token hay quan hệ nhân quả. Dùng số ký tự vì dsh không trả bộ đếm riêng cho token suy luận. Không lưu văn bản suy luận hoặc tham số vào bản công bố.

## Tái lập

Dùng [daily_eval.py](../../../benchmarks/agent/daily_eval.py) với môi trường CLI đã cấu hình. Mỗi lượt có phiên và thư mục làm việc mới. Bản thử chỉ thay danh sách công cụ được phép ở lượt sửa. Hai nhánh dùng cùng luật, đề, kiểm tra cú pháp, giới hạn phạm vi và bộ chấm. Chỉ áp dụng khi nhận diện yêu cầu sửa tại chỗ, công cụ edit sẵn có, không có yêu cầu tạo hay di chuyển tệp, bản vá hoặc tính nguyên tử được nhận diện. Không áp dụng khi khôi phục phiên.

```sh
python -X utf8 benchmarks/agent/daily_eval.py --arm in-place-ab --suite edit-focus --resume-scope --rounds 1
python -X utf8 benchmarks/agent/daily_eval.py --arm in-place-ab --suite edit-holdout --resume-scope --rounds 1
python -X utf8 benchmarks/agent/daily_eval.py --arm in-place-ab --suite edit-layers --resume-scope --rounds 1
python -X utf8 benchmarks/agent/daily_eval.py --arm in-place --suite archive --resume-scope --rounds 1
python -X utf8 benchmarks/agent/daily_eval.py --arm in-place --suite daily --resume-scope --rounds 1
python -X utf8 benchmarks/agent/daily_eval.py --arm in-place-ab --suite edit-layers --resume-scope --rounds 1 --start-round 2
```

Hai vòng mới đảo thứ tự, cách nhau bảy lượt hồi quy. [Bộ đo](../../../benchmarks/agent/daily_eval.py) chỉ nhóm chi phí theo loại bước khi dữ liệu số lệnh và token khớp. Bước phát nhiều lệnh chỉ tính một lần. Phần độ dài được thêm sau khi đo sáu cặp cũ nên các phiên CLI cũ không có số liệu này. Báo cáo không điền 0 cho dữ liệu thiếu.
