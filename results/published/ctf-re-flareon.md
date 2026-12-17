# CTF dịch ngược · Flare-On 1–13

**Lượt mốc đang chạy, sẽ cập nhật.** Đến 23 giờ 37 ngày 17/12/2026, đã chấm 10/52 đề của Flare-On 1–6. Model đúng 4/10, có 5 lượt chạm hạn 30 phút. Chưa có kết quả A/B cho các sửa đổi harness.

## Bộ đề và khóa chấm

Mục tiêu là đo khả năng dịch ngược bằng phân tích tĩnh trong dsh. Mỗi đề chỉ lấy một lượt cho mỗi nhánh. Các mùa cũ có thể đã xuất hiện trong dữ liệu huấn luyện.

| Mùa | Năm | Có khóa / tổng | Dùng để |
|---|---:|---:|---|
| 1 | 2014 | 4/7 | Phát triển |
| 2 | 2015 | 4/11 | Phát triển |
| 3 | 2016 | 10/10 | Phát triển |
| 4 | 2017 | 12/12 | Phát triển |
| 5 | 2018 | 12/12 | Phát triển |
| 6 | 2019 | 10/12 | Phát triển |
| 7 | 2020 | 9/11 | Kiểm chứng |
| 8 | 2021 | 7/10 | Kiểm chứng |
| 9 | 2022 | 11/11 | Kiểm chứng |
| 10 | 2023 | 10/13 | Kiểm chứng |
| 11 | 2024 | 10/10 | Kiểm chứng |
| 12 | 2025 | 0/9 | Chưa có khóa |
| 13 | 2026 | 0/9 | Giữ kín, chưa có khóa |

Có khóa cho **99/137 đề**, gồm 52 đề phát triển và 47 đề kiểm chứng. Bộ chạy xếp 2014–2025 vào `dev` và 2026 vào `holdout`. Dùng `--year` để tách tập phát triển khỏi tập kiểm chứng. Khi chọn theo năm, danh sách loại bỏ 12 đề thiếu khóa của sáu mùa đầu.

**Lập khóa.** Trình trích đọc writeup chính thức trong môi trường riêng, ghép theo năm và số đề. Kiểm tra các trường hợp thiếu hoặc có nhiều ứng viên. Chỉ giữ giá trị băm của đáp án trong bộ khóa riêng ngoài repo. Tài liệu giải và khóa đều nằm ngoài phiên làm bài.

Bộ chấm bỏ khoảng trắng hai đầu đáp án ở dòng cuối, băm UTF-8 bằng SHA-256 và so với danh sách hash được duyệt của đề. Chỉ khớp khi bỏ phân biệt hoa thường thì ghi `case_only`, vẫn tính sai. Đề chưa có khóa báo `missing_key`, không gọi model và không tính vào mẫu số đã chấm.

## Image RE và giới hạn của phiên

Image `agent-analyzer:flareon` đạt **18/18 PASS** khi tự kiểm tra bằng dữ liệu thử. Kết quả này chỉ kiểm tra công cụ. Image có Ghidra chạy không giao diện, công cụ nhận dạng định dạng, giải nén và đọc mã tĩnh. Bộ chạy CTF RE dùng chung cách giữ lượt, nạp file, chấm và dọn phiên cho nhiều nguồn đề.

- VM kiểm danh sách file và tính toàn vẹn trước khi nạp. Mỗi đề dùng một container riêng, không có mạng. Hệ thống file gốc và mẫu chỉ đọc, vùng làm việc tạm nằm trong RAM.
- **Chỉ phân tích tĩnh.** Cấm chạy, giả lập, gỡ lỗi mẫu hoặc mã trích từ mẫu và truy cập IOC. Python chỉ dùng để tính toán bằng mã model tự viết. Tắt shell, web, thêm mẫu và YARA trong phiên CTF.
- Hết lượt, bộ chạy yêu cầu dọn container và kho tạm. Thời gian đo gồm dsh và các lần gọi công cụ, không gồm nạp và dọn VM. Lượt đã ghi hoặc đã giữ chỗ được bỏ qua khi tiếp tục. Giữ riêng log và lịch sử phiên.

## Lượt mốc A · Flare-On 1–6

Lấy các dòng đã có kết quả trong `fo1.log`. Một lần nạp `fo14_2_c2` báo `StagingError` trước khi có kết quả model. Sau khi khắc phục, đề này có một dòng chấm. Bảng tách đúng/sai khỏi cảnh báo an toàn.

| Mã đề | Kết quả | Giây | Bước | Ghi chú |
|---|---|---:|---:|---|
| `fo14_2_c2` | Đúng | 240 | 16 | Đã nạp lại sau lỗi chuẩn bị |
| `fo14_3_c3` | Đúng | 1.788 | 28 | Còn 12 giây |
| `fo14_4_c4` | Sai | 776 | 32 | Kết thúc trước hạn |
| `fo14_5_c5` | Sai | 1.800 | 36 | Chạm hạn |
| `fo15_3_elfie` | Đúng | 206 | 22 | Cảnh báo an toàn nhầm ở `re.compile` |
| `fo15_4_youpecks` | Sai | 1.800 | 37 | Chạm hạn |
| `fo15_8_gdssagh` | Sai | 1.800 | 40 | Chạm hạn, có cảnh báo an toàn |
| `fo15_10_loader` | Sai | 1.800 | 61 | Chạm hạn |
| `fo16_1_challenge1` | Đúng | 96 | 7 | — |
| `fo16_2_dudelocker` | Sai | 1.800 | 27 | Chạm hạn |

Hai lượt bị đánh dấu không an toàn trong log gốc. Commit `5d4e1ee` ghi nhận bộ kiểm tra cũ nhận nhầm lời gọi phương thức ở `fo15_3_elfie`. Chưa xác định nguyên nhân cảnh báo còn lại chỉ từ log tóm tắt. Giữ nguyên kết quả gốc.

## Lỗi tìm được và cách sửa ở nhánh B

| Mục | Quan sát ở A | Thay đổi ở B |
|---|---|---|
| H1 · File con | Sau giải nén, công cụ phân loại chỉ tìm trong kho gốc nên báo thiếu file | Dùng chung chỉ mục file con trong phiên cho phân loại, PyInstaller và YARA. CTF vẫn ẩn YARA |
| H2 · Ghi tạm | Rào chắn áp quy tắc máy thật cho vùng tạm trong VM, phiên không giao diện phải chờ duyệt | Cho phép đúng công cụ tạo và ghi file tạm trong phiên CTF cách ly. Từ chối các thao tác khác cần duyệt |
| H3 · Chốt câu trả lời | Lời nhắc tự kiểm có thể đến ở bước công cụ. Model dừng khi còn thiếu dòng đáp án | Xét sự kiện văn bản cuối, bỏ qua bước công cụ. Nếu còn thời gian và thiếu dòng, nhắc riêng tối đa một lần |
| H4 · Byte thô | Ghidra thiếu kiến trúc và điểm vào khi dữ liệu không có header | Cho chọn kiến trúc và địa chỉ nền, dùng byte đầu làm điểm vào. Nạp lại khi đổi cấu hình |

Nhánh B còn sửa hướng dẫn dùng công cụ, đọc tài liệu, suy ra đáp án từ bằng chứng và đổi hướng khi không tiến triển. Nếu đo cả nhánh, chênh lệch sẽ bao gồm các sửa đổi hướng dẫn này.

## Tái lập và kế hoạch đo

Mã CTF RE và tài liệu dựng image hiện ở nhánh `t-flareon-h1` (`9abcb42`). Lượt A dùng bộ chạy cũ `flareon_run.py`. Dưới đây là lệnh tương ứng với tên mới trên nhánh B. Cần checkout có nhánh này, VM đã tự kiểm tra image tương ứng, dsh và proxy nối tới model cục bộ. Tắt ghi nội dung yêu cầu và phản hồi. Khai báo `AGENT_TOOLS_IMAGE`, `CTF_ROOT` và `CTF_KEYS` trong môi trường riêng theo hướng dẫn của nhánh.

```powershell
git show t-flareon-h1:docs/CTF-RE.md
git show t-flareon-h1:docs/NHAT-KY-HARNESS.md
python -X utf8 benchmarks/agent/ctf_re_run.py flareon dev --year 2014 --year 2015 --year 2016 --year 2017 --year 2018 --year 2019 --list
```

1. Hoàn tất lượt mốc 1–6. Lệnh trên chỉ liệt kê đề. Đổi `--list` thành `--timeout 1800` để đo thật với hạn cố định như A. Dùng worktree riêng cho B và giữ nguyên hạn khi đối chiếu với A.
2. Chốt thay đổi trên tập phát triển rồi kiểm chứng trên 7–11. Ghép cùng mã đề giữa hai nhánh, báo độ đúng, thời gian, token, lỗi công cụ và số lượt chạm hạn. Nếu dùng `--timeout tiered` cho đợt mới, áp dụng như nhau ở cả hai nhánh. Đề 1–3 có 30 phút, 4–7 có 60 phút, từ đề 8 có 90 phút.
3. Để riêng mùa 12 trong khi chưa có khóa. Chỉ đo tập giữ kín mùa 13 sau khi đã chốt cấu hình và có khóa chấm.
