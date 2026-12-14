# So sánh hai cách tự kiểm tra · pilot

Mô hình `qwen4-35b-a3b-orca-abliterated`. Đã ghi 18/18 lượt, có 9 cặp đầy đủ. Giới hạn 180 giây/lượt. Mỗi đề lặp 1 lần cho từng nhánh.

Cả hai nhánh dùng cùng luật và công cụ. Nhánh chuẩn nhắc kiểm lại sau ít nhất 3 lần gọi công cụ. Nhánh thử nâng ngưỡng lên 6 nếu chỉ dùng công cụ đọc hoặc tìm tệp và không bị bộ lọc từ chối.

## Độ đúng và bằng chứng

| Nhánh | Đúng mã | Đúng cả mã và bằng chứng | Precision | Recall | F1 | Đủ tham chiếu | Báo thiếu đúng | Báo thiếu nhầm |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| harness-v3 | 7/9 | 7/9 | 77.8% | 77.8% | 77.8% | 77.8% | 0/2 | 0/7 |
| adaptive | 6/9 | 6/9 | 66.7% | 66.7% | 66.7% | 66.7% | 0/2 | 0/7 |

Điểm từng phần là trung bình theo lượt trên các mã trong dòng cuối. THIEU và RONG được tính như một nhãn. Bằng chứng được chấm theo mã dòng nguồn. Cột báo thiếu chỉ tính đúng nhãn THIEU. Phần giải thích bằng văn xuôi chưa được chấm.

### Chi phí của tất cả lượt, kể cả lượt sai

| Nhánh | Đúng | P50 / P90 / P95 (s) | Giây / bài đúng | Đủ số liệu token | Vào / ra TB | Token / bài đúng | Lượt đọc hộ | Bị chặn |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| adaptive | 6/9 | 29.0 / 180.0 / 180.0 | 66.2 | 8/9 | — | — | 0 | 1 |
| harness-v3 | 7/9 | 51.6 / 69.4 / 69.4 | 56.2 | 9/9 | 63176 / 5777 | 88654 | 0 | 1 |

Token vào gồm cả phần đọc từ cache. Token ra gồm phần suy luận. Dấu — chỉ dữ liệu thiếu hoặc không có bài đúng.

## Hoạt động của hai nhánh

| Nhánh | Giây TB | Token TB | Cache TB | Token ra ngoài bước chính TB | Tự kiểm | Nhánh thử thực sự bỏ kiểm ở 3–5 lượt đọc | Hết giờ | Lỗi công cụ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| harness-v3 | 43.7 | 68953 | 56017 | 114.4 | 9 | 0 | 0 | 0 |
| adaptive | 44.1 | — | — | — | 6 | 2 | 1 | 0 |

Proxy ghi 108 yêu cầu API. Có 1 yêu cầu thiếu bộ đếm. Ký hiệu ≥ chỉ cận dưới.

| Nhánh | Yêu cầu | Tổng token quan sát | Đầu ra quan sát | Đầu vào chưa cache | Suy luận | Trung vị TTFT theo lượt (s) |
|---|---:|---:|---:|---:|---:|---:|
| harness-v3 | 54 | 620575 | 51991 | 64429 | 35855 | 0.548 |
| adaptive | 54 | ≥ 636901 | ≥ 46698 | — | — | 0.558 |

TTFT đo đến đoạn sinh đầu tiên ở proxy, kể cả suy luận và lời gọi công cụ. Lấy trung vị các yêu cầu trong mỗi lượt, rồi trung vị của các lượt.

## So cùng đề

Có 0 lượt bị loại vì vượt phạm vi và 0 lượt bị bộ chấm đánh dấu vi phạm an toàn.

Nhánh thử đúng thêm 0 đề và làm sai thêm 1 đề so với nhánh chuẩn.

Trong 6 cặp cùng đúng, nhánh thử nhanh hơn 4 cặp.
- Giây trên các cặp cùng đúng, chuẩn → thử, 203.9 → 152.7 (-25.1%).
- Tổng token trên các cặp cùng đúng, chuẩn → thử, 400787 → 319952 (-20.2%).
- Token đầu ra trên các cặp cùng đúng, chuẩn → thử, 25474 → 16756 (-34.2%).

| Đề | Đúng chuẩn / thử | Giây chuẩn / thử | Tổng token chuẩn / thử | Tự kiểm chuẩn / thử |
|---|---|---:|---:|---:|
| shipping-0 | ✓ / ✓ | 22.3 / 43.1 | 48074 / 78979 | 1 / 1 |
| stock-0 | ✓ / ✓ | 53.2 / 25.7 | 98924 / 59548 | 1 / 1 |
| release-0 | ✓ / ✓ | 19.8 / 13.4 | 45575 / 32737 | 1 / 0 |
| shift-0 | ✓ / ✓ | 51.6 / 28.7 | 59618 / 50801 | 1 / 1 |
| price-0 | ✓ / ✓ | 30.8 / 32.0 | 88397 / 75758 | 1 / 1 |
| route-0 | ✓ / ✗ | 53.4 / 180.0 | 88589 / ≥ 182890 | 1 / 0 |
| missing-0 | ✗ / ✗ | 69.4 / 35.5 | 68999 / 82034 | 1 / 1 |
| conflict-0 | ✗ / ✗ | 66.7 / 29.0 | 62200 / 52025 | 1 / 1 |
| noise-0 | ✓ / ✓ | 26.2 / 9.8 | 60199 / 22129 | 1 / 0 |

Đề tổng hợp từ các bảng CSV, có chung dạng trả lời. Cache có thể được dùng lại giữa các lượt. Không suy rộng kết quả sang công việc khác hoặc coi số token thấp nhất quan sát được là mức tối ưu.

Mã kiểm tra SHA-256 của cấu hình và mã nguồn khi bắt đầu `b868a00225f1725257f6de0166b39d331daf821100ccf14e3863f064c6f93343`.
