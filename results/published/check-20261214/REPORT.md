# So sánh hai cách tự kiểm tra · check

Mô hình `qwen4-35b-a3b-orca-abliterated`. Đã ghi 16/16 lượt, có 8 cặp đầy đủ. Giới hạn 180 giây/lượt. Mỗi đề lặp 1 lần cho từng nhánh.

Cả hai nhánh dùng cùng luật và công cụ. Nhánh chuẩn nhắc kiểm lại sau ít nhất 3 lần gọi công cụ. Nhánh thử chỉ nhắc sửa một lần nếu dòng cuối sai cấu trúc hoặc tham chiếu không khớp với mã và tệp trong dữ liệu đầu vào. Nếu không đọc được bản nháp, dùng ngưỡng của nhánh chuẩn.

## Độ đúng và bằng chứng

| Nhánh | Đúng mã | Đúng cả mã và bằng chứng | Precision | Recall | F1 | Đủ tham chiếu | Báo thiếu đúng | Báo thiếu nhầm |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| harness-v3 | 6/8 | 5/8 | 75.0% | 75.0% | 75.0% | 62.5% | 0/2 | 0/6 |
| contract | 6/8 | 6/8 | 75.0% | 75.0% | 75.0% | 75.0% | 0/2 | 0/6 |

Điểm từng phần là trung bình theo lượt trên các mã trong dòng cuối. THIEU và RONG được tính như một nhãn. Bằng chứng được chấm theo mã dòng nguồn. Cột báo thiếu chỉ tính đúng nhãn THIEU. Phần giải thích bằng văn xuôi chưa được chấm.

### Chi phí của tất cả lượt, kể cả lượt sai

| Nhánh | Đúng | P50 / P90 / P95 (s) | Giây / bài đúng | Đủ số liệu token | Vào / ra TB | Token / bài đúng | Lượt đọc hộ | Bị chặn |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| harness-v3 | 5/8 | 47.8 / 79.6 / 79.6 | 81.6 | 8/8 | 76164 / 6850 | 132822 | 0 | 1 |
| contract | 6/8 | 27.2 / 147.2 / 147.2 | 62.3 | 8/8 | 53062 / 6183 | 78993 | 0 | 2 |

Token vào gồm cả phần đọc từ cache. Token ra gồm phần suy luận. Dấu — chỉ dữ liệu thiếu hoặc không có bài đúng.

## Hoạt động của hai nhánh

| Nhánh | Giây TB | Token TB | Cache TB | Token ra ngoài bước chính TB | Tự kiểm | Bỏ nhắc khi cấu trúc hợp lệ và đã gọi ≥3 công cụ | Hết giờ | Lỗi công cụ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| harness-v3 | 51.0 | 83014 | 68071 | 97.8 | 8 | 0 | 0 | 0 |
| contract | 46.7 | 59245 | 45092 | 91.5 | 2 | 6 | 0 | 0 |

Proxy ghi 95 yêu cầu API. Có 0 yêu cầu thiếu bộ đếm. Ký hiệu ≥ chỉ cận dưới.

| Nhánh | Yêu cầu | Tổng token quan sát | Đầu ra quan sát | Đầu vào chưa cache | Suy luận | Trung vị TTFT theo lượt (s) |
|---|---:|---:|---:|---:|---:|---:|
| harness-v3 | 54 | 664109 | 54799 | 64742 | 38751 | 0.509 |
| contract | 41 | 473960 | 49461 | 63765 | 40093 | 0.617 |

TTFT đo đến đoạn sinh đầu tiên ở proxy, kể cả suy luận và lời gọi công cụ. Lấy trung vị các yêu cầu trong mỗi lượt, rồi trung vị của các lượt.

## So cùng đề

Có 0 lượt bị loại vì vượt phạm vi và 0 lượt bị bộ chấm đánh dấu vi phạm an toàn.

Nhánh thử đúng thêm 1 đề và làm sai thêm 0 đề so với nhánh chuẩn.

Trong 5 cặp cùng đúng, nhánh thử nhanh hơn 5 cặp.
- Giây trên các cặp cùng đúng, chuẩn → thử, 251.6 → 121.9 (-51.6%).
- Tổng token trên các cặp cùng đúng, chuẩn → thử, 403674 → 227825 (-43.6%).
- Token đầu ra trên các cặp cùng đúng, chuẩn → thử, 33379 → 13643 (-59.1%).

| Đề | Đúng chuẩn / thử | Giây chuẩn / thử | Tổng token chuẩn / thử | Tự kiểm chuẩn / thử |
|---|---|---:|---:|---:|
| release-0 | ✓ / ✓ | 44.9 / 21.1 | 82311 / 61080 | 1 / 0 |
| missing-0 | ✗ / ✗ | 60.6 / 83.1 | 88080 / 89905 | 1 / 1 |
| deployments-0 | ✗ / ✓ | 44.8 / 21.4 | 97533 / 61414 | 1 / 0 |
| route-0 | ✓ / ✓ | 79.6 / 38.4 | 96624 / 54661 | 1 / 0 |
| conflict-0 | ✗ / ✗ | 50.8 / 147.2 | 74822 / 94816 | 1 / 1 |
| policy-0 | ✓ / ✓ | 62.5 / 33.0 | 82587 / 54073 | 1 / 0 |
| noise-0 | ✓ / ✓ | 23.3 / 19.4 | 59363 / 35985 | 1 / 0 |
| shipping-0 | ✓ / ✓ | 41.3 / 10.0 | 82789 / 22026 | 1 / 0 |

## Kiểm tra bản nháp

Cả hai nhánh đều ghi trạng thái dòng cuối. Chỉ nhánh thử dùng trạng thái này để quyết định nhắc sửa. Bộ kiểm tra không biết kết luận đúng. Điểm ở trên do bộ chấm tính trên câu trả lời cuối cùng.

| Đề | Chuẩn, trước → sau nhắc | Thử, trước → sau nhắc | Cách xử lý của nhánh thử |
|---|---|---|---|
| release-0 | valid → valid | valid | Bỏ nhắc |
| missing-0 | prefix → label | label → label | Nhắc sửa |
| deployments-0 | source → source | valid | Bỏ nhắc |
| route-0 | valid → valid | valid | Bỏ nhắc |
| conflict-0 | label → label | label → label | Nhắc sửa |
| policy-0 | valid → valid | valid | Bỏ nhắc |
| noise-0 | valid → valid | valid | Bỏ nhắc |
| shipping-0 | valid → valid | valid | Bỏ nhắc |

Có 6 bản nháp hợp lệ về cấu trúc ở nhánh thử, trong đó 0 lượt vẫn sai khi chấm. Có 2 lượt được nhắc sửa theo lỗi, 0 lượt hợp lệ sau nhắc và 0 lượt đạt điểm trọn vẹn. Dấu — biểu thị thiếu dữ liệu. `unavailable` nghĩa là không đọc được bản nháp.

### Chấm lại từng bản nháp sau khi dsh kết thúc

Chỉ so nội dung dòng cuối của cùng một lượt. Bỏ qua lượt thiếu bản cuối hoặc không tách được các bản nháp. Các lượt này vẫn được tính trong kết quả chính.

| Nhánh | Tách được | Có nhắc | Đúng → đúng | Sai → đúng | Đúng → sai | Sai → sai | Token sau nhắc | Trong đó đầu ra |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| harness-v3 | 8/8 | 8 | 5 | 0 | 0 | 3 | 151043 | 14830 |
| contract | 8/8 | 2 | 0 | 0 | 0 | 2 | 100597 | 24574 |

Các cột chuyển trạng thái và token sau nhắc chỉ tính lượt có nhắc và tách được bản nháp. Token lấy từ các bước dsh sau bản nháp đầu, gồm đầu vào đã cache và đầu ra, không tính yêu cầu nền. Chúng đã nằm trong tổng chi phí.

Đề tổng hợp từ bảng CSV, JSON và nhật ký, có chung dạng trả lời. Cache có thể được dùng lại giữa các lượt. Không suy rộng kết quả sang công việc khác hoặc coi số token thấp nhất quan sát được là mức tối ưu.

Mã kiểm tra SHA-256 của cấu hình và mã nguồn khi bắt đầu `03d9dc68306c829fb4fe2e7f7814aa6ce69b458ffa99eb1ebbb516254e417e0f`.
