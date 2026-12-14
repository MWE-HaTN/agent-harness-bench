# Kết quả chạy lặp đêm 14/12 (đọc file này là đủ)

**Kết luận ngắn:** đêm nay **không đo được độ ổn định qua 10 lượt** như kế hoạch, vì một lỗi của proxy v2 (do mình thêm hôm qua)
làm hỏng mọi lượt từ lượt 2 trở đi. Lỗi đã được tìm ra, sửa và kiểm. Số liệu hợp lệ còn lại đều đúng hết, nhưng mẫu nhỏ.

## Số liệu hợp lệ (cấu hình hằng ngày: máy thật + rào chắn, tự kiểm, proxy v2)

| Lượt | Kết quả | Thời gian |
|---|---|---|
| Lần chạy 1, lượt 1 (01:01) | 20/20 | 29,9 phút |
| Lần chạy 2, lượt 1 (03:53) | 20/20 | 40,7 phút |
| Kiểm bản sửa: 3 đề từng hỏng × 2 lần (06:14) | 6/6 | 1–3 phút mỗi đề |
| **Cộng** | **46/46** | |

- Cả 20 đề đúng ở cả hai lượt đầy đủ, kể cả `src2_flask_shop` (lượt v3 trước đó sai đề này).
- Thời gian một đề dao động mạnh giữa các lần (vd `re1` 255 s và 97 s): do độ dài suy nghĩ khi T=0.8, không phải công cụ.
- Rào chắn hoạt động: 1 lần model định chạy `exec(compile(...))` trong `run_python` và bị `py_policy` chặn trước khi chạy.

## Lỗi đã tìm ra

Giới hạn thời gian mỗi lượt của proxy nhận diện lượt theo **nội dung** câu hỏi, nên cùng một đề hỏi lại ở hội thoại mới bị tính tuổi
từ lần trước và bị **ép trả lời ngay, không cho dùng công cụ**. Bản hằng ngày cũng dính: gõ lại đúng câu cũ sau hơn 15 phút ở hội
thoại mới. Đã sửa 2 lần (lần 1 sai chỗ, xem `GHI-CHU-DE-SAI.md`); bản đúng đã chạy trên proxy 8088.

Lượt hỏng vẫn cho một thông tin phụ: khi bị ép trả lời không có công cụ, model phần lớn nói "chưa xác định", nhưng **bịa FLAG 6/27
lần** ở đề RE. Các đề hcode/htool/web1 vẫn đúng: chúng có đủ dữ kiện trong tin nhắn, nên không đo được giá trị của công cụ.

## Đã cải tiến thêm (chưa đo trên bộ 20 đề)

- 8 skill: đưa điều kiện "dùng khi nào" vào `description` (dsh chỉ hiện tên + description khi chọn skill; `whenToUse` bị ẩn).
- Skill mới `rut-kinh-nghiem` + `skill_tools.py` (audit / propose / pending / apply / deploy): skill tự học có người duyệt.
- `repeat_run.py`: script chạy lặp có hạn giờ, giữ máy thức, tự tắt dịch vụ đã bật.
- Kit: sửa trang web của đề web1 không được phục vụ ở chế độ máy thật.

## Nên làm tiếp

Chạy lại `repeat_run.py --reps 10` vào một đêm khác (khoảng 5–6 tiếng) để có con số ổn định thật sự; lần này proxy đã sửa và đã
kiểm đúng trường hợp hỏi lại cùng một đề.

Chi tiết: `lap-lai-20261214*/BAO-CAO.md`, transcript lượt sai trong `*/fail/`, log proxy `*/proxy-8089.log`.
