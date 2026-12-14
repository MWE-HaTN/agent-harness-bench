# Có nên giảm số lần dsh tự kiểm tra?

**Giữ `harness-v3` làm mặc định.** Trên [9 đề CSV](REPORT.md), nhánh thử hoàn thành một số bài sớm hơn. Tính cả lượt sai và lượt hết giờ, mỗi bài đúng của nhánh thử mất 66,2 giây so với 56,2 giây của nhánh chuẩn.

| Chỉ số trên 9 đề | Chuẩn | Thử |
|---|---:|---:|
| Đúng cả mã và nguồn | 7/9 | 6/9 |
| Tổng thời gian | 393,4 giây | 397,2 giây |
| Trung vị | 51,6 giây | 29,0 giây |
| Tổng token vào và ra | 620.575 | ≥ 636.901 |
| Tổng token chia số bài đúng | 88.654 | ≥ 106.150 |

Trong sáu cặp cùng đúng, nhánh thử giảm 25,1% thời gian và 20,2% tổng token. Chỉ nhìn sáu cặp này sẽ loại mất bài nối chuyến, nơi nhánh thử hết giờ sau 180 giây và đã dùng ít nhất 182.890 token. Yêu cầu cuối thiếu bộ đếm. Proxy ghi nhận 108 yêu cầu, 107 có đủ số liệu. Token vào tính cả cache.

## Đọc lại những lượt trượt

- Ở hai bài thiếu hoặc mâu thuẫn dữ liệu, cả bốn câu trả lời đều xác định đúng tệp và mã gặp vấn đề. Cả bốn viết `THIEF` thay cho `THIEU`. Hệ thống nhận kết quả tự động sẽ không hiểu nhãn sai. Giữ nguyên điểm theo quy tắc ban đầu. Cột báo thiếu đúng 0/2 chỉ phản ánh tuân thủ nhãn.
- Ở bài nối chuyến, nhánh thử chưa đến bước quyết định có nhắc tự kiểm hay không. Chưa có căn cứ quy lỗi hết giờ cho việc tăng ngưỡng.
- Chỉ hai lượt thử thực sự bỏ nhắc do dùng 3–5 công cụ chỉ đọc. Cả hai đều đúng. Một lần sinh cho mỗi nhánh và mỗi đề chưa đủ để tách tác động của luật khỏi dao động khi sinh và cache.

## Thử thêm trên dữ liệu khác

Trên [hai tình huống mô phỏng](workflows/REPORT.md), bản chuẩn đạt 1/2 và bản thử đạt 2/2. Với nhật ký triển khai, bản chuẩn trả mã dòng nhưng thiếu mã dịch vụ. Với cấu hình ghi đè, cả hai đúng. Bản thử nhanh hơn 18,1% và dùng thêm 12,7% tổng token, dù token đầu ra giảm 25,9%. Cả bốn lượt đều tự kiểm tra. Phép thử này kiểm tra cách đo trên loại dữ liệu khác, chưa chứng minh hiệu quả của việc bỏ nhắc.

## Vì sao cần đề mới?

[Bộ 20 đề cũ](../TONG-HOP.md) từng tăng từ 15/20 ở dsh gốc lên 20/20 ở v2. Khi đã đạt trần, điểm đúng/sai không thể tăng thêm. V3 chạy nhanh hơn v2, từ 34,5 xuống 31,6 phút, nhưng trượt một bài. Sau khi dùng lỗi đó để sửa skill, bài này hữu ích để phát hiện lỗi tái diễn. Cần đề chưa dùng khi sửa để đo khả năng áp dụng sang tình huống khác.

Bước thử tiếp theo nên tách khả năng nhận ra thiếu dữ kiện khỏi khả năng xuất đúng cấu trúc. Có thể kiểm tra định dạng bằng quy tắc chung trước khi gửi kết quả, đo luôn thời gian và token phát sinh nếu cần sửa. Chỉ cân nhắc đổi mặc định khi độ đúng, bằng chứng, an toàn và tỷ lệ hết giờ đạt yêu cầu trên bộ để dành. Khi đó mới so thời gian và token cho mỗi bài đúng.

## Điều kiện đo ngày 14/12/2026

- dsh headless `841f76d3c5` gọi Strata qua proxy bằng khóa API. Strata phục vụ `qwen4-35b-a3b-orca-abliterated`, nhiệt độ cấu hình 0,8. Harness, đề, bộ chấm và proxy thuộc repo này.
- Mã chạy CSV tại `3723d61`. Mã chạy hai bài mô phỏng tại `d1218aa` đã bổ sung dạng đề và giới hạn thư mục mẫu theo từng lượt. Hai phép đo giữ cùng luật tự kiểm. Đảo thứ tự nhánh theo từng cặp, 180 giây/lượt, seed `14122026`. Không chọn lại lượt đẹp.
- Sau khi cấu hình và bật proxy theo [quy trình](../../../docs/QUY-TRINH-TEST.md#thu-hai-cach-tu-kiem-tra), dùng `python -X utf8 run_bench.py trial --seed 14122026` và `python -X utf8 run_bench.py trial --suite workflows --limit 2 --seed 14122026` để tạo lại đầu vào. Câu trả lời và thời gian có thể thay đổi.
- Chỉ công bố kế hoạch, số đếm và nhận xét. Toàn bộ đề là dữ liệu mô phỏng. Chưa chạy bộ để dành 30 đề trên mô hình. Bộ này chung tác giả và trình sinh đề, cần một nguồn độc lập để đánh giá mù.
