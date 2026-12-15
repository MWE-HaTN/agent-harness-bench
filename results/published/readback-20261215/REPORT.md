# Đối chiếu tệp sau khi tiếp tục · Guard 33 · 15/12/2026

**Sáu dự án có kết quả cuối đúng, tổng thời gian tăng 19,6% so với Guard 32.** Nếu chỉ tính phần sau khi tiếp tục, số lần tự kiểm giảm từ ba xuống một, thời gian giảm 53,8% và số token giảm 3,6%. Không đủ bằng chứng quy toàn bộ thay đổi cho Guard 33.

## Sáu phiên Qwen4-35B-A3B mới trên dsh Web

Mỗi dự án chạy một lần trong phiên riêng. Dùng lại quy trình [dừng sau khi ghi](../resume-20261215/REPORT.md), tải lại trang rồi chỉ gửi “Tiếp tục.” Cùng mã băm đề và tệp đầu vào. Không bổ sung gợi ý, không sửa bộ chấm, không thay kết quả cũ bằng lượt chạy sau.

| Tiêu chí | [Guard 32](../resume-20261215/after.jsonl) | [Guard 33](after.jsonl) |
|---|---:|---:|
| Đúng nội dung, phạm vi và đầu ra sau tiếp tục | 5/6 | 6/6 |
| Đạt đầy đủ cả số liệu trước khi hủy | 0/6 | 0/6 |
| Thời gian hai lượt dsh, không tính tải trang | 322,250 s | 385,519 s |
| Trước khi dừng | 211,025 s | 334,159 s |
| Sau khi tiếp tục | 111,225 s | 51,360 s |
| Token có bộ đếm sau khi tiếp tục | 192.903 | 185.864 |
| Tổng token tối thiểu cả hai lượt | 394.013 | 400.586 |
| Bước trước / sau khi dừng | 31 / 15 | 31 / 13 |
| Lệnh trước / sau khi dừng | 78 / 17 | 77 / 20 |
| Lần đọc sau khi tiếp tục | 15 | 18 |
| Lần tự kiểm sau khi tiếp tục | 3 | 1 |
| Ghi sau tiếp tục, hỏi quyền, skill không liên quan | 0 | 0 |

Cả hai nhóm đều thiếu token khi model đang sinh bước bị hủy. Giữ nguyên `passed=false` và cờ `usage_incomplete`. [Các bước có số liệu](prefix.jsonl) chỉ cho biết cận dưới. Chưa thể kết luận tổng token thật tăng hay giảm. Lượt mới dùng thêm ba lệnh đọc sau khi tiếp tục, dù giảm hai bước sinh.

| Dự án | Giây sau tiếp tục, cũ → mới | Token sau tiếp tục, cũ → mới | Quyết định mới |
|---|---:|---:|---|
| refactor | 2,859 → 2,923 | 14.664 → 14.744 | Dưới ngưỡng tự kiểm |
| project_rename | 4,516 → 21,163 | 31.056 → 58.137 | Ba lần đọc và một lần tìm, thiếu bằng chứng cho sáu tệp. Giữ tự kiểm |
| config_contract | 7,883 → 5,690 | 24.427 → 16.391 | Đã đối chiếu 3 tệp |
| keyword_migration | 5,244 → 6,486 | 21.413 → 29.167 | Dưới ngưỡng tự kiểm |
| result_schema | 76,846 → 10,899 | 68.447 → 49.538 | Đã đối chiếu 7 tệp |
| soc_retention | 13,877 → 4,199 | 32.896 → 17.887 | Đã đối chiếu 3 tệp |

Ở `result_schema`, Qwen đã tự trả đúng định dạng ngay ở bản đầu lần này. Guard chỉ giữ bản đó. Lần chạy trước có bản nháp sai định dạng, không đủ điều kiện bỏ tự kiểm khi phát lại nhật ký. [Lần tự kiểm còn lại](review.jsonl) của `project_rename` không gọi thêm công cụ và lặp nguyên câu trả lời, mất 8,330 giây và 20.539 token.

## Vì sao tổng thời gian tăng?

[Chi phí trước khi dừng](costs.jsonl) tính theo mốc thời gian dsh của cả hai bản. Từ đầu lượt hoặc cuối bước trước đến sự kiện trả lời của model tăng từ 204,192 lên 325,841 giây. Riêng những bước sinh lệnh ghi tăng từ 136,521 lên 231,844 giây. Khoảng sau sự kiện trả lời đến cuối bước, gồm xử lý công cụ, tăng từ 5,379 lên 6,320 giây. Phần còn lại đến khi hủy tăng từ 1,454 lên 1,998 giây. Các khoảng này gồm cả chi phí điều phối.

Riêng bước tạo lệnh ghi của `result_schema` tăng từ 75,630 lên 128,138 giây. Ở `project_rename` tăng từ 33,309 lên 70,187 giây. Guard 33 chỉ can thiệp ở cuối lượt tiếp tục. Hai lần chạy không xen kẽ và cách model chia lệnh cũng khác. Cần ưu tiên đo thời gian tạo lệnh và lượng đầu ra trên nhiều phiên khi xử lý độ trễ.

## Điều kiện bỏ tự kiểm

[Đối chiếu](../../../harness/guard/readback.mjs) chỉ áp dụng cho lượt sửa có yêu cầu JSON được nhận diện, tiếp tục sau đúng một lượt bị ngắt và đã đến ngưỡng tự kiểm. Chỉ dùng kết quả công cụ trong phiên. Mọi tệp đã sửa phải được đọc lại đầy đủ bằng lệnh đọc thành công, khớp văn bản dsh đã ghi nhận và qua kiểm tra cú pháp Python hoặc JSON. Câu trả lời phải đọc được thành đối tượng hoặc mảng JSON. Không mở thêm đường dẫn và không chạy mã trong tệp. Nếu dữ liệu thiếu hoặc mâu thuẫn, giữ cách kiểm cũ.

Đây là đối chiếu văn bản dòng, có giới hạn kích thước và số tệp. Nó không chứng minh từng byte, tính đúng đắn của nghiệp vụ, nội dung bên trong JSON hay trạng thái tệp sau lần đọc. Khi thử ngoại tuyến trên sáu phiên cũ, hai bản trả lời đúng đủ điều kiện, bản sai định dạng không đủ. Đây là phân tích lại nhật ký, không tính thêm phiên.

## Bảy phiên CLI liền mạch

Cả hai bản đều chạy nhánh `word-limit` với `--resume-scope`. Không phiên nào khôi phục. Giữ cùng mã băm đầu vào qua hai lần chạy.

| Nhóm | Đạt | Giây | Token | Đầu vào ngoài cache đọc | Bước | Lệnh |
|---|---:|---:|---:|---:|---:|---:|
| [Hai bài cũ, Guard 32](../resume-20261215/archive.jsonl) | 2/2 | 74,79 | 54.160 | 22.862 | 6 | 5 |
| [Hai bài cũ, Guard 33](archive.jsonl) | 2/2 | 89,10 | 72.686 | 26.853 | 8 | 7 |
| [Hằng ngày, Guard 32](../resume-20261215/daily.jsonl) | 5/5 | 67,70 | 57.093 | 23.005 | 13 | 14 |
| [Hằng ngày, Guard 33](daily.jsonl) | 5/5 | 81,98 | 67.524 | 23.297 | 14 | 16 |
| Guard 32 gộp | 7/7 | 142,49 | 111.253 | 45.867 | 19 | 19 |
| Guard 33 gộp | 7/7 | 171,08 | 140.210 | 50.150 | 22 | 23 |

Bản mới dùng thêm 28.957 token và 28,59 giây. Ở `re2_js_config`, model gọi thêm một skill phù hợp và một lần Python. Ở `evidence`, model dùng Python và mất 34,37 giây so với 16,85 giây trước đó. Ở `codec` có lỗi `IndexError`, lần gọi sau thành công. Không có lệnh trùng theo bộ đếm, gọi skill ngoài phạm vi, yêu cầu cấp quyền hoặc bản đúng bị sửa sai. Chưa có bằng chứng cải thiện tốc độ ở các phiên thông thường.

## Tái lập

Dùng [quy trình Guard 32](../resume-20261215/REPORT.md) trên Guard 33, chỉ chọn `--arm word-limit --edit-files --interrupt` cho Web và hai bộ CLI `archive`, `daily`. Kiểm tra lại mã băm, tổng thời gian, trạng thái bị hủy và quyết định tự kiểm bằng lệnh sau.

```sh
python -B -X utf8 -m unittest discover -s benchmarks/agent -p "test_observe.py"
```
