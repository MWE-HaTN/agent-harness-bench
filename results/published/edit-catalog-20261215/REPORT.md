# Guard 28 · Có nên rút gọn danh mục skill khi sửa mã?

**Giữ chính sách 27.** Tám cặp lặp cho kết quả khả quan về tốc độ, còn hai bài mới làm mất toàn bộ mức giảm đó. Cả hai nhánh đạt 10/10 trên các cặp sửa mã. Riêng nhóm hồi quy hằng ngày của bản thử chỉ đạt 3/5.

## Thiết kế

[Thay đổi duy nhất đối với model](https://github.com/MWE-HaTN/agent-harness-bench/commit/3517895) là `compactCatalog: edit` khi `verifyEdits: true` và phiên đã được phân loại sửa tệp. Danh mục vẫn có tên skill, vẫn gọi được skill và nhận đủ hướng dẫn sau khi mở. Với skill đã được giới thiệu trong hướng dẫn hệ thống, bỏ dòng mô tả chi tiết nếu nội dung khớp với siêu dữ liệu của danh mục. Không tự chọn skill theo đề. Không sửa prompt của đề, dữ liệu, đáp án, bộ chấm hay mức suy luận.

Đối chứng `checked-edit` dùng [chính sách 27](../edits-20261215/REPORT.md). Bản thử `lean-edit` dùng chính sách 28. Dùng Qwen4-35B-A3B qua Strata và dsh trên Windows. Mỗi lượt có phiên mới. Các cặp CLI có cùng băm SHA-256 của yêu cầu và tệp đầu vào theo [bộ đo](../../../benchmarks/agent/daily_eval.py). Đo trên bốn đề lặp hai lần, đổi thứ tự hai nhánh trong vòng sau. Bốn đề lặp chỉ là bốn bài riêng biệt.

## Tám cặp sửa tệp

[16 lượt](edit-focus.jsonl) đều đạt. Nhật ký đầu phiên xác nhận danh mục giảm 4.005 → 1.981 ký tự ở cả tám lượt thử. Hai nhánh đều kiểm tra 30 lượt nội dung tệp, không báo lỗi, không tự kiểm bổ sung, không gọi skill, không bị từ chối hay vi phạm phạm vi.

| Chỉ số | 27 | 28 |
|---|---:|---:|
| Đạt | 8/8 | 8/8 |
| Giây vòng một | 60,55 | 69,06 |
| Giây vòng hai | 103,32 | 70,97 |
| Giây tổng | 163,87 | 140,03 |
| Giây chậm nhất | 47,68 | 36,12 |
| Số bước | 44 | 43 |
| Gọi công cụ | 91 | 89 |
| Đọc tệp | 51 | 54 |
| Đọc lặp sau thao tác ghi | 3 | 6 |
| Tổng token | 306.721 | 264.233 |
| Đọc cache | 241.175 | 204.579 |
| Đầu vào ngoài cache đọc | 47.898 | 45.655 |
| Đầu ra | 17.648 | 13.999 |
| Token trừ đọc cache | 65.546 | 59.654 |
| Trung vị chờ đầu ra bước 1 | 1,806 s | 1,750 s |
| Trung vị chờ chữ đầu câu trả lời cuối | 14,349 s | 11,486 s |

Thời gian giảm 14,5%, token tổng giảm 13,9%, token sau trừ đọc cache giảm 9,0%. Bản 28 nhanh hơn ở 5/8 cặp. Trung vị chênh lệch theo cặp là giảm 1,56 giây. Không có lần đọc lặp khi chưa gọi ghi ở cả hai nhánh. Mỗi mũi tên trong bảng sau đi từ 27 sang 28.

| Tác vụ | Vòng | Giây | Token | Bước | Công cụ | Đọc lại | Đạt |
|---|---:|---:|---:|---:|---:|---:|---:|
| project_rename | 1 | 19,04 → 19,85 | 48.942 → 40.175 | 7 → 6 | 16 → 21 | 0 → 0 | ✓ → ✓ |
| refactor | 1 | 9,10 → 7,74 | 26.858 → 18.829 | 5 → 4 | 6 → 4 | 0 → 0 | ✓ → ✓ |
| config_contract | 1 | 13,17 → 11,41 | 23.133 → 26.002 | 4 → 5 | 7 → 8 | 0 → 3 | ✓ → ✓ |
| keyword_migration | 1 | 19,24 → 30,06 | 34.875 → 54.990 | 5 → 8 | 12 → 15 | 0 → 0 | ✓ → ✓ |
| project_rename | 2 | 47,68 → 16,40 | 62.232 → 32.207 | 6 → 5 | 16 → 15 | 0 → 0 | ✓ → ✓ |
| refactor | 2 | 9,77 → 7,90 | 27.473 → 14.833 | 5 → 3 | 6 → 3 | 0 → 0 | ✓ → ✓ |
| config_contract | 2 | 14,47 → 10,55 | 30.117 → 25.541 | 5 → 5 | 12 → 8 | 3 → 3 | ✓ → ✓ |
| keyword_migration | 2 | 31,40 → 36,12 | 53.091 → 51.656 | 7 → 7 | 16 → 15 | 0 → 0 | ✓ → ✓ |

### Mức nhạy theo đề

Bảng này cộng cả hai vòng, sau đó tính lại nếu bỏ trọn một đề ở cả hai nhánh. Số dương nghĩa là 28 tốn thêm. Không bỏ bất kỳ lượt nào khi tính điểm chính.

| Đề được bỏ để kiểm tra độ nhạy | Δ giây còn lại | Δ token còn lại | Δ token trừ đọc cache |
|---|---:|---:|---:|
| Không bỏ | −23,84 | −42.488 | −5.892 |
| project_rename | +6,63 | −3.696 | −30 |
| refactor | −20,61 | −21.819 | −4.425 |
| config_contract | −18,16 | −40.781 | −4.204 |
| keyword_migration | −39,38 | −61.168 | −9.017 |

Kết quả về tốc độ đổi dấu khi bỏ bài dự án 14 tệp. Riêng ở vòng hai của bài này, đối chứng tạo 6.521 token đầu ra so với 1.621 ở nhánh thử. Với bài đổi tham số, bản 28 chậm hơn ở cả hai vòng và dùng thêm 18.680 token. Chỉ rút ngắn phần giới thiệu chưa đủ để kiểm soát số lần đọc hay thời gian tạo câu trả lời.

## Hai bài mới sau khi chốt cấu hình

[Đề và kiểm thử](https://github.com/MWE-HaTN/agent-harness-bench/commit/62e3732) được thêm sau khi chốt mã. Cùng bên xây harness soạn đề nên đây chưa phải đánh giá mù độc lập. [Bốn phiên](edit-holdout.jsonl) đều đạt, mỗi nhánh xác minh thêm 10 lượt nội dung tệp. Mỗi bài chạy một lượt cho mỗi nhánh.

| Tác vụ | Vòng | Giây | Token | Bước | Công cụ | Đọc lại | Đạt |
|---|---:|---:|---:|---:|---:|---:|---:|
| result_schema | 1 | 32,51 → 31,03 | 53.979 → 44.010 | 7 → 6 | 15 → 16 | 0 → 0 | ✓ → ✓ |
| soc_retention | 1 | 14,68 → 41,83 | 25.293 → 47.330 | 4 → 5 | 14 → 16 | 0 → 3 | ✓ → ✓ |

Hai đề mới cộng lại tăng 47,19 → 72,86 giây, 79.272 → 91.340 token. Riêng bài chỉnh thời hạn lưu cảnh báo SOC, bản thử đọc lại ba tệp sau bản vá và mất 36,72 giây tạo lệnh, so với 10,60 giây ở đối chứng. Công cụ thực thi lần lượt 0,50 và 0,91 giây. Phần lớn chênh lệch nằm ở thời gian model tạo lệnh. Không đủ dữ liệu kết luận rút gọn danh mục gây ra lần đọc lại.

Tính cả 10 cặp sửa mã, hai nhánh đạt 10/10. Thời gian 211,06 → 212,89 giây, bước 55 → 54, gọi công cụ 120 → 121, lệnh trùng 5 → 10. Tổng token 385.993 → 355.573, trừ đọc cache 83.754 → 82.404. Không có câu đúng bị tự kiểm đổi thành sai. Chưa có lợi thế nhất quán về tốc độ hoặc số lần lặp.

## Các lượt hồi quy CLI

- [Hai đề Claude](archive.jsonl) đạt 2/2 trong 157,35 giây, 115.789 token. Một lỗi công cụ ở bài JavaScript. Một lần gọi skill liên quan ở bài PowerShell. Không chạy đủ bộ 20.
- [Năm việc hằng ngày](daily.jsonl) đạt **3/5** trong 54,36 giây, 53.949 token. Bài dạy học có 123 từ, vượt giới hạn 120. Kiểm tra trực tiếp khi còn phiên cho thấy các dấu hiệu nội dung tối thiểu khác đều có. Bài `codec` sai phần trả lời dù không lỗi công cụ. Chưa có bằng chứng xác định bước suy luận sai. Không bài nào trong hai bài này rút gọn danh mục.
- [Hai cặp đối soát](reconciliation.jsonl) cùng đạt 2/2, thời gian 46,66 → 37,19 giây và 38.157 → 31.396 token. Một lỗi công cụ ở đối chứng dẫn đến một lần tự kiểm, bản nháp giữ nguyên. Các bài này không kích hoạt điều kiện sửa mã.
- 31 lượt là 16 lượt lặp trên bốn bài, 4 lượt trên hai bài mới, 7 lượt hồi quy một nhánh và 4 lượt đối soát. Không ghi nhận skill thừa hay yêu cầu phê duyệt. Đợt này chạy trên CLI, không thử ghi vào workspace Web dùng chung.

## Tái lập

Giữ `verifyEdits: true`. Đối chứng không bật `compactCatalog`, bản thử đặt `compactCatalog: edit`. Từ thư mục dự án đã cài đặt theo [hướng dẫn](../../../docs/TAI-LAP.md), chạy từng lệnh một.

```powershell
python -B -X utf8 benchmarks/agent/daily_eval.py --arm lean-edit-ab --suite edit-focus --rounds 2
python -B -X utf8 benchmarks/agent/daily_eval.py --arm lean-edit --suite archive
python -B -X utf8 benchmarks/agent/daily_eval.py --arm lean-edit --suite daily
python -B -X utf8 benchmarks/agent/daily_eval.py --arm lean-edit-ab --suite reconciliation
python -B -X utf8 benchmarks/agent/daily_eval.py --arm lean-edit-ab --suite edit-holdout
```
