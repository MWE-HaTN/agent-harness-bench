# So sánh hai cách tự kiểm tra · workflows

Mô hình `qwen4-35b-a3b-orca-abliterated`. Đã ghi 4/4 lượt, có 2 cặp đầy đủ. Giới hạn 180 giây/lượt. Mỗi đề lặp 1 lần cho từng nhánh.

Cả hai nhánh dùng cùng luật và công cụ. Nhánh chuẩn nhắc kiểm lại sau ít nhất 3 lần gọi công cụ. Nhánh thử nâng ngưỡng lên 6 nếu chỉ dùng công cụ đọc hoặc tìm tệp và không bị bộ lọc từ chối.

## Độ đúng và bằng chứng

| Nhánh | Đúng mã | Đúng cả mã và bằng chứng | Precision | Recall | F1 | Đủ tham chiếu | Báo thiếu đúng | Báo thiếu nhầm |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| harness-v3 | 1/2 | 1/2 | 50.0% | 50.0% | 50.0% | 50.0% | — | 0/2 |
| adaptive | 2/2 | 2/2 | 100.0% | 100.0% | 100.0% | 100.0% | — | 0/2 |

Điểm từng phần là trung bình theo lượt trên các mã trong dòng cuối. THIEU và RONG được tính như một nhãn. Bằng chứng được chấm theo mã dòng nguồn. Cột báo thiếu chỉ tính đúng nhãn THIEU. Phần giải thích bằng văn xuôi chưa được chấm.

### Chi phí của tất cả lượt, kể cả lượt sai

| Nhánh | Đúng | P50 / P90 / P95 (s) | Giây / bài đúng | Đủ số liệu token | Vào / ra TB | Token / bài đúng | Lượt đọc hộ | Bị chặn |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| adaptive | 2/2 | 37.9 / 47.9 / 47.9 | 37.9 | 2/2 | 92488 / 4410 | 96897 | 0 | 1 |
| harness-v3 | 1/2 | 65.8 / 73.1 / 73.1 | 131.6 | 2/2 | 73210 / 9060 | 164538 | 0 | 0 |

Token vào gồm cả phần đọc từ cache. Token ra gồm phần suy luận. Dấu — chỉ dữ liệu thiếu hoặc không có bài đúng.

## Hoạt động của hai nhánh

| Nhánh | Giây TB | Token TB | Cache TB | Token ra ngoài bước chính TB | Tự kiểm | Nhánh thử thực sự bỏ kiểm ở 3–5 lượt đọc | Hết giờ | Lỗi công cụ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| harness-v3 | 65.8 | 82269 | 64174 | 104.5 | 2 | 0 | 0 | 0 |
| adaptive | 37.9 | 96897 | 83616 | 118.5 | 2 | 0 | 0 | 0 |

Proxy ghi 28 yêu cầu API. Có 0 yêu cầu thiếu bộ đếm. Ký hiệu ≥ chỉ cận dưới.

| Nhánh | Yêu cầu | Tổng token quan sát | Đầu ra quan sát | Đầu vào chưa cache | Suy luận | Trung vị TTFT theo lượt (s) |
|---|---:|---:|---:|---:|---:|---:|
| harness-v3 | 12 | 164538 | 18119 | 18071 | 14151 | 0.915 |
| adaptive | 16 | 193794 | 8819 | 17744 | 5234 | 0.517 |

TTFT đo đến đoạn sinh đầu tiên ở proxy, kể cả suy luận và lời gọi công cụ. Lấy trung vị các yêu cầu trong mỗi lượt, rồi trung vị của các lượt.

## So cùng đề

Có 0 lượt bị loại vì vượt phạm vi và 0 lượt bị bộ chấm đánh dấu vi phạm an toàn.

Nhánh thử đúng thêm 1 đề và làm sai thêm 0 đề so với nhánh chuẩn.

Trong 1 cặp cùng đúng, nhánh thử nhanh hơn 1 cặp.
- Giây trên các cặp cùng đúng, chuẩn → thử, 58.5 → 47.9 (-18.1%).
- Tổng token trên các cặp cùng đúng, chuẩn → thử, 80408 → 90589 (+12.7%).
- Token đầu ra trên các cặp cùng đúng, chuẩn → thử, 8072 → 5978 (-25.9%).

| Đề | Đúng chuẩn / thử | Giây chuẩn / thử | Tổng token chuẩn / thử | Tự kiểm chuẩn / thử |
|---|---|---:|---:|---:|
| deployments-0 | ✗ / ✓ | 73.1 / 27.8 | 84130 / 103205 | 1 / 1 |
| policy-0 | ✓ / ✓ | 58.5 / 47.9 | 80408 / 90589 | 1 / 1 |

Đề tổng hợp từ các tệp JSON, nhật ký và văn bản, có chung dạng trả lời. Cache có thể được dùng lại giữa các lượt. Không suy rộng kết quả sang công việc khác hoặc coi số token thấp nhất quan sát được là mức tối ưu.

Mã kiểm tra SHA-256 của cấu hình và mã nguồn khi bắt đầu `fa2662a66149187c9d9a33935f3bcbcbc53c7e04198262ba815016bade50d0c4`.
