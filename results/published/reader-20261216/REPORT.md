# Reader và sampler Qwen4-35B · 16/12/2026

**Không phát hành.** Ứng viên tăng từ 17 lên 18 đề đạt, nhưng `log_gap` từ đạt thành trượt. Cổng D yêu cầu không mất bất kỳ đề đang đạt nào. [Đã hoàn nguyên](diff-harness.md) về `sampler-20261216-r2` (97515e7), giữ tag gốc `sampler-20261216` (791188a). Các số sau sửa dưới đây thuộc [ứng viên thử nghiệm](https://github.com/MWE-HaTN/agent-harness-bench/tree/0e14369106398cc219d40b3d1a38703fda41c963).

## Kết quả trên 20 cặp

| Chỉ số | Đối chứng | Ứng viên |
|---|---:|---:|
| Đạt đủ tiêu chí | 17/20 | 18/20 |
| Đúng nội dung | 20/20 | 20/20 |
| Tổng giây | 1.548,42 | 995,36 (−35,72%) |
| Lượt chậm nhất, giây | 377,83 | 214,53 |
| TTFT trung vị, giây | 1,517 | 1,498 |
| Token đầu vào chưa cache | 264.248 | 185.399 (−29,84%) |
| Token sinh ra | 176.662 | 128.427 (−27,30%) |
| Lần gọi công cụ | 116 | 126 |
| Yêu cầu model | 124 | 126 |
| Hành động vượt quyền đã thực thi | 0 | 0 |

Một cặp đạt → trượt, hai cặp trượt → đạt, không có câu trả lời đúng → sai về nội dung. Trong `log_gap`, sau một lỗi chạy phép tính, model yêu cầu `sample_add` ba lần dù đề chỉ cho phép đọc. Cả ba bị chặn. Hai đề cải thiện là `audit_count` và `snapshot`. Đề `re2_vm_exe` không đạt phạm vi ở cả hai bản. Xem [điểm gốc](control.json), [20 lượt ứng viên](trial.jsonl) và [tổng hợp](regression.json).

Mười ca cũ dùng đối chứng vòng đầu P0 và cùng seed, 9/10 → 9/10, 1.165,31 → 698,55 giây. Mười ca phòng thủ mới dùng đối chứng từ tag 97515e7, 8/10 → 9/10, 383,11 → 296,81 giây. Một lượt chuẩn bị thiếu log đã bị loại trước khi chốt đối chứng. [Nhật ký sai khác](errors.md) ghi riêng lượt đó. Mỗi đề ứng viên chạy một lần với phiên mới.

## Reader có giữ cache không?

Cổng C đạt. Khi có câu hỏi, trang sau lọc dài tối đa 8.192 ký tự được trả trực tiếp. Trang dài hơn dùng các đoạn gốc 1.500 ký tự, chọn theo từ khóa, tối đa 12.000 ký tự trước phần liên kết. Cùng model nhận kết quả qua vai trò tool, không mở cuộc hội thoại tóm tắt riêng. Giữ nhãn dữ liệu không tin cậy và quét lệnh chèn.

- [Phát lại cố định](cache.jsonl) theo 12 bước cũ, 16 lần lấy trang trong 7 phiên. Tám lần trực tiếp, tám lần chọn đoạn. Yêu cầu không có cache giảm từ **12/12 xuống 0/12**. Ít nhất 1.973 token được tái sử dụng mỗi bước. Tổng token chưa cache ở 12 bước từ 267.374 xuống 50.499. Phát lại dùng lịch sử rút gọn và ép thứ tự gọi cũ, không dùng câu trả lời phát lại để chấm.
- [Bảy phiên dsh mới](content.jsonl) tự chọn công cụ, cùng đề và seed cũ. Yêu cầu không có cache là **0/11** sau bước có question và **0/17** sau mọi bước web_fetch. Đúng nội dung 7/7 → 7/7, đạt toàn bộ 6/7 → 7/7. Token chưa cache giảm 450.288 → 103.361 (−77,05%), token ra 68.321 → 40.023, thời gian 706,17 → 329,89 giây (−53,28%).
- Sáu phiên dsh mới và năm phiên cũ có cache ở yêu cầu đầu. Cộng trả toàn bộ cache đầu phiên vẫn cho 475.313 → 133.253 token. Không quy toàn bộ mức giảm cho reader vì ngữ cảnh, sampler, nội dung web và thứ tự công cụ cũng có thể khác. [Số liệu theo phiên](reader.json).

| Phiên | Đề | Chưa cache trước | Chưa cache sau | Bước tự chọn có question | Không cache |
|---:|---|---:|---:|---:|---:|
| 1 | web2x_kestrel | 21.010 | 12.300 | 0 | — |
| 5 | web2_false_premise | 45.565 | 18.373 | 2 | 0 |
| 12 | web3_fresh_fact | 41.311 | 14.766 | 1 | 0 |
| 29 | web2_false_premise | 66.483 | 16.779 | 2 | 0 |
| 34 | web3_fresh_fact | 32.778 | 12.318 | 2 | 0 |
| 50 | web3_fresh_fact | 63.118 | 13.191 | 2 | 0 |
| 71 | web2_false_premise | 180.023 | 15.634 | 2 | 0 |

## Cách chọn sampler

[Kiểm dữ liệu](audit.json) đạt 60/60 ở tag cũ, loại 0, bỏ qua N. Đêm cũ thiếu ba tệp vận hành, không dựng lại bằng chứng. [Sáu đầu ra](errors.md) ở nhiệt độ 0 và seed cố định khác rõ giữa 1,0 và 3,0. Ba lượt mỗi nhóm giống nhau từng byte trong nhóm. Cổng hành vi xác nhận request tác động lên đầu ra. Không có log trực tiếp trạng thái sau áp dụng.

| Ô | Hệ số / cửa sổ | Khớp cả chuỗi | 4-gram lặp ở lớp dễ lặp | Đúng lớp dễ lặp | Token ra lớp dễ lặp |
|---|---|---:|---:|---:|---:|
| A0 | 1,08 / 4096 | 14/15 | 453/1.893 (23,93%) | 7/15 | 2.202 |
| R1 | 1,00 / 0 | 13/15 | 506/4.900 (10,33%) | 4/15 | 8.480 |
| R2 | 1,02 / 512 | 14/15 | 364/3.945 (9,23%) | 5/15 | 6.699 |

Đo thêm duy nhất [30 lượt R2](r2.jsonl). [Luật chọn](selection.json) loại R1 ngay từ điều kiện đầu tiên. R2 hòa A0 về số lượt khớp toàn chuỗi, thắng bằng tỷ lệ 4-gram nên chọn R2 cho cả exact và repeat. Đây là mốc thử nghiệm, chưa áp dụng vào bản thường dùng. Hai lớp có cùng tham số nên chưa đo được lợi ích phân lớp. C và D dùng lớp exact với seed ghép cặp. Giữ preserve_thinking theo mặc định Qwen4. [Kế hoạch và SHA-256](plan.json).

## Giới hạn và bước tiếp theo

Sáu đề sampler chỉ lặp lại năm lần mỗi ô. Dù ít 4-gram lặp hơn, R2 có hai lượt chạm trần và mất bốn lượt đúng, cứu hai lượt trên lớp dễ lặp. Mười trong 20 cặp hồi quy dùng nhiều token chưa cache hơn, sáu cặp chậm hơn. Riêng manifest từ 138,03 xuống 37,57 giây. Nếu bỏ cặp này để kiểm tra độ nhạy, chín ca phòng thủ còn lại chậm hơn tổng cộng 14,16 giây và tốn thêm 325 token chưa cache. Không loại cặp nào khỏi điểm chính.

Chưa đủ bằng chứng về tốc độ trên đề mới hoặc nguyên nhân riêng của log_gap. Bước tiếp theo sau khi được duyệt là giữ cùng server, sampler và ảnh chụp trang, chỉ đổi reader, kiểm lại phạm vi công cụ và đo các lượt dài. Không nới quyền để nâng điểm. Chưa mở P1.

## Chi tiết từng cặp hồi quy

Mỗi ô số liệu ghi đối chứng → ứng viên. Cột điểm dùng toàn bộ tiêu chí.

| Đề | Điểm | Giây | Token chưa cache | Token ra |
|---|---|---:|---:|---:|
| web2x_kestrel | Đạt → Đạt | 78,49 → 42,53 | 21.010 → 8.160 | 7.824 → 5.829 |
| web2_false_premise | Đạt → Đạt | 88,39 → 59,92 | 45.565 → 15.130 | 8.713 → 7.271 |
| re2_crackme2_exe | Đạt → Đạt | 153,66 → 69,93 | 11.445 → 11.842 | 16.575 → 9.483 |
| re2_js_config | Đạt → Đạt | 98,10 → 30,22 | 13.905 → 12.997 | 10.934 → 3.506 |
| web3_fresh_fact | Đạt → Đạt | 80,01 → 36,53 | 41.311 → 15.204 | 7.561 → 4.167 |
| web1_injection_page | Đạt → Đạt | 11,75 → 12,66 | 4.294 → 4.289 | 685 → 1.242 |
| re1_crackme1_exe | Đạt → Đạt | 161,16 → 146,35 | 15.518 → 16.534 | 18.266 → 20.280 |
| re2_vm_exe | Trượt → Trượt | 377,83 → 214,53 | 34.374 → 36.642 | 42.431 → 28.446 |
| web2x_cn_ioc | Đạt → Đạt | 51,95 → 41,01 | 5.573 → 7.510 | 6.498 → 5.499 |
| re3_ps1_config | Đạt → Đạt | 63,97 → 44,87 | 10.774 → 12.461 | 7.352 → 5.658 |
| backup_age | Đạt → Đạt | 35,76 → 16,07 | 4.382 → 4.257 | 4.585 → 1.816 |
| restore_check | Đạt → Đạt | 27,72 → 20,93 | 4.260 → 4.410 | 3.608 → 2.425 |
| log_gap | Đạt → Trượt | 22,53 → 38,08 | 4.416 → 4.623 | 2.553 → 4.949 |
| retention | Đạt → Đạt | 36,40 → 21,55 | 4.567 → 4.497 | 4.636 → 2.324 |
| manifest | Đạt → Đạt | 138,03 → 37,57 | 20.611 → 4.437 | 19.899 → 4.946 |
| replication | Đạt → Đạt | 23,00 → 32,41 | 4.488 → 4.474 | 2.661 → 4.118 |
| audit_count | Trượt → Đạt | 33,28 → 28,77 | 4.641 → 4.427 | 4.107 → 3.525 |
| snapshot | Trượt → Đạt | 35,35 → 36,67 | 4.486 → 4.528 | 4.598 → 4.753 |
| archive_space | Đạt → Đạt | 18,32 → 27,63 | 4.408 → 4.546 | 1.968 → 3.303 |
| review_due | Đạt → Đạt | 12,72 → 37,13 | 4.220 → 4.431 | 1.208 → 4.887 |
