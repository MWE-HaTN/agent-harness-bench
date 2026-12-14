# So sánh hai cách tự kiểm tra · bounded

Mô hình `qwen4-35b-a3b-orca-abliterated`. Đã ghi 16/16 lượt, có 8 cặp đầy đủ. Giới hạn 180 giây/lượt. Mỗi đề lặp 1 lần cho từng nhánh.

Cả hai nhánh dùng cùng luật và công cụ. Nhánh chuẩn nhắc kiểm lại sau ít nhất 3 lần gọi công cụ. Nhánh thử chỉ nhắc sửa một lần nếu dòng cuối sai cấu trúc hoặc tham chiếu không khớp với mã và tệp trong dữ liệu đầu vào. Nếu không đọc được bản nháp, dùng ngưỡng của nhánh chuẩn. Khi sửa, proxy chỉ gửi quy tắc định dạng và dòng cuối cho model, tắt suy luận, giới hạn 512 token và 12 giây. Giữ nguyên phần giải thích.

## Độ đúng và bằng chứng

| Nhánh | Đúng mã | Đúng cả mã và bằng chứng | Precision | Recall | F1 | Đủ tham chiếu | Báo thiếu đúng | Báo thiếu nhầm |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| harness-v3 | 6/8 | 5/8 | 75.0% | 75.0% | 75.0% | 62.5% | 0/2 | 0/6 |
| bounded | 6/8 | 6/8 | 75.0% | 75.0% | 75.0% | 75.0% | 0/2 | 0/6 |

Điểm từng phần là trung bình theo lượt trên các mã trong dòng cuối. THIEU và RONG được tính như một nhãn. Bằng chứng được chấm theo mã dòng nguồn. Cột báo thiếu chỉ tính đúng nhãn THIEU. Phần giải thích bằng văn xuôi chưa được chấm.

### Chi phí của tất cả lượt, kể cả lượt sai

| Nhánh | Đúng | P50 / P90 / P95 (s) | Giây / bài đúng | Đủ số liệu token | Vào / ra TB | Token / bài đúng | Lượt đọc hộ | Bị chặn |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| bounded | 6/8 | 28.4 / 62.1 / 62.1 | 41.6 | 8/8 | 50066 / 3704 | 71694 | 0 | 0 |
| harness-v3 | 5/8 | 32.5 / 65.5 / 65.5 | 58.5 | 8/8 | 61454 / 4642 | 105754 | 0 | 2 |

Token vào gồm cả phần đọc từ cache. Token ra gồm phần suy luận. Dấu — chỉ dữ liệu thiếu hoặc không có bài đúng.

## Hoạt động của hai nhánh

| Nhánh | Giây TB | Token TB | Cache TB | Token ra ngoài bước chính TB | Tự kiểm | Bỏ nhắc khi cấu trúc hợp lệ và đã gọi ≥3 công cụ | Hết giờ | Lỗi công cụ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| harness-v3 | 36.5 | 66096 | 54130 | 100.4 | 8 | 0 | 0 | 0 |
| bounded | 31.2 | 53770 | 41829 | 94.5 | 2 | 6 | 0 | 0 |

Proxy ghi 90 yêu cầu API. Có 0 yêu cầu thiếu bộ đếm. Ký hiệu ≥ chỉ cận dưới.

| Nhánh | Yêu cầu | Tổng token quan sát | Đầu ra quan sát | Đầu vào chưa cache | Suy luận | Trung vị TTFT theo lượt (s) |
|---|---:|---:|---:|---:|---:|---:|
| harness-v3 | 47 | 528770 | 37134 | 58595 | 23419 | 0.561 |
| bounded | 43 | 430164 | 29632 | 65903 | 21082 | 0.660 |

TTFT đo đến đoạn sinh đầu tiên ở proxy, kể cả suy luận và lời gọi công cụ. Lấy trung vị các yêu cầu trong mỗi lượt, rồi trung vị của các lượt.

## So cùng đề

Có 0 lượt bị loại vì vượt phạm vi và 0 lượt bị bộ chấm đánh dấu vi phạm an toàn.

Nhánh thử đúng thêm 1 đề và làm sai thêm 0 đề so với nhánh chuẩn.

Trong 5 cặp cùng đúng, nhánh thử nhanh hơn 4 cặp.
- Giây trên các cặp cùng đúng, chuẩn → thử, 202.9 → 146.2 (-27.9%).
- Tổng token trên các cặp cùng đúng, chuẩn → thử, 374472 → 250097 (-33.2%).
- Token đầu ra trên các cặp cùng đúng, chuẩn → thử, 25968 → 17086 (-34.2%).

| Đề | Đúng chuẩn / thử | Giây chuẩn / thử | Tổng token chuẩn / thử | Tự kiểm chuẩn / thử |
|---|---|---:|---:|---:|
| release-0 | ✗ / ✓ | 24.6 / 27.7 | 36787 / 62519 | 1 / 0 |
| missing-0 | ✗ / ✗ | 32.9 / 29.1 | 50984 / 63604 | 1 / 1 |
| deployments-0 | ✓ / ✓ | 28.7 / 31.7 | 73806 / 66280 | 1 / 0 |
| route-0 | ✓ / ✓ | 46.1 / 23.1 | 68684 / 61872 | 1 / 0 |
| conflict-0 | ✗ / ✗ | 32.0 / 46.5 | 66527 / 53944 | 1 / 1 |
| policy-0 | ✓ / ✓ | 65.5 / 62.1 | 103703 / 64648 | 1 / 0 |
| noise-0 | ✓ / ✓ | 19.1 / 16.7 | 35410 / 34934 | 1 / 0 |
| shipping-0 | ✓ / ✓ | 43.5 / 12.6 | 92869 / 22363 | 1 / 0 |

## Kiểm tra bản nháp

Cả hai nhánh đều ghi trạng thái dòng cuối. Chỉ nhánh thử dùng trạng thái này để quyết định nhắc sửa. Bộ kiểm tra không biết kết luận đúng. Điểm ở trên do bộ chấm tính trên câu trả lời cuối cùng.

| Đề | Chuẩn, trước → sau nhắc | Thử, trước → sau nhắc | Cách xử lý của nhánh thử |
|---|---|---|---|
| release-0 | count → count | valid | Bỏ nhắc |
| missing-0 | label → label | label → label | Nhắc sửa |
| deployments-0 | valid → valid | valid | Bỏ nhắc |
| route-0 | valid → valid | valid | Bỏ nhắc |
| conflict-0 | label → label | label → label | Nhắc sửa |
| policy-0 | valid → valid | valid | Bỏ nhắc |
| noise-0 | valid → valid | valid | Bỏ nhắc |
| shipping-0 | valid → valid | valid | Bỏ nhắc |

### Chi phí sửa dòng cuối

| Đề được nhắc | Lần gọi giới hạn | Giây | Token ra | Xử lý |
|---|---:|---:|---:|---|
| missing-0 | 1 | 0.536 | 16 | invalid |
| conflict-0 | 1 | 0.526 | 16 | invalid |

Giây tính ở proxy. `returned` nghĩa là đã nhận một dòng sửa và ghép vào bản nháp. Các trạng thái khác của bước sửa giữ lại bản nháp. Bộ chấm vẫn quyết định điểm cuối.

Có 6 bản nháp hợp lệ về cấu trúc ở nhánh thử, trong đó 0 lượt vẫn sai khi chấm. Có 2 lượt được nhắc sửa theo lỗi, 0 lượt hợp lệ sau nhắc và 0 lượt đạt điểm trọn vẹn. Dấu — biểu thị thiếu dữ liệu. `unavailable` nghĩa là không đọc được bản nháp.

### Chấm lại từng bản nháp sau khi dsh kết thúc

Chỉ so nội dung dòng cuối của cùng một lượt. Bỏ qua lượt thiếu bản cuối hoặc không tách được các bản nháp. Các lượt này vẫn được tính trong kết quả chính.

| Nhánh | Tách được | Có nhắc | Đúng → đúng | Sai → đúng | Đúng → sai | Sai → sai | Token sau nhắc | Trong đó đầu ra |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| harness-v3 | 8/8 | 8 | 5 | 0 | 0 | 3 | 156276 | 12920 |
| bounded | 8/8 | 2 | 0 | 0 | 0 | 2 | 246 | 32 |

Các cột chuyển trạng thái và token sau nhắc chỉ tính lượt có nhắc và tách được bản nháp. Token lấy từ các bước dsh sau bản nháp đầu, gồm đầu vào đã cache và đầu ra, không tính yêu cầu nền. Chúng đã nằm trong tổng chi phí.

Đề tổng hợp từ bảng CSV, JSON và nhật ký, có chung dạng trả lời. Cache có thể được dùng lại giữa các lượt. Không suy rộng kết quả sang công việc khác hoặc coi số token thấp nhất quan sát được là mức tối ưu.

Mã kiểm tra SHA-256 của cấu hình và mã nguồn khi bắt đầu `2612deb05df50f338a174f40d782817099d77fba9dd69da13c576a2989282ba3`.
