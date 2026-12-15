# Nhật ký và sai khác với kế hoạch

## Phase 0

Đếm trực tiếp tệp trial.jsonl ở tag `sampler-20261216` được 60 dòng. Bỏ qua Phase N theo điều kiện số lượt. Không chạy lại lưới.

- Bỏ DRY vì đường chạy Qwen của Strata 0.1.77 không hỗ trợ.
- Bỏ model nhỏ vì máy không có bản cùng họ tương thích và vòng sàng lọc này không rút ngắn bước xác nhận trên 35B.
- Lưới rút từ bốn ô xuống hai, năm lượt mỗi đề thay vì mười theo quyết định tập trung vào cặp đối chứng mạnh nhất.
- TTFT đã đổi mốc đo. Lưới đo từ đầu yêu cầu trực tiếp tới token đầu, khác mốc proxy hoặc dsh nên không so với số cũ.

## Phase A

60/60 lượt hợp lệ. Không loại lượt nào. Thiếu cả watchdog.log, config-hash.log và README.md của ca qua đêm. Không có dữ liệu để xác nhận watchdog đã chạy trong lưới cũ. Phase N không áp dụng do đã có 60 dòng, ngưỡng A là 50 lượt.

[Đối chiếu hash](audit.json) dùng runner đúng hash trong kế hoạch. Runner so SHA-256 cấu hình thực với kế hoạch ngay trước mỗi ô, kiểm tra lại sau và chỉ tạo tệp .done nếu hai lần khớp. Cả hai .done khớp với nhật ký gốc và từng dòng trong tag. Kiểm thêm cấu hình tái tạo, tệp còn lưu, 60 cặp hash đề và 74 lệnh GEN. Đây là bằng chứng từ mã và dấu kết thúc, không có hai bản ghi thời gian hash độc lập. Không khôi phục giả các tệp thiếu.

## Watchdog trước khi tiếp tục

Không có runner đang hoạt động khi nhận lệnh dừng. Giữ nguyên dữ liệu 60 lượt. Theo yêu cầu mới, bỏ ngưỡng tuyệt đối 5 GB vì máy có bộ nhớ GPU dùng chung ngay khi rảnh. Dừng êm khi GPU shared tăng trên 3.000.000.000 byte từ mốc đầu từng nhánh, khi RAM khả dụng dưới 4.096 MiB để có khoảng dự phòng trước khi swap hoặc khi TTFT vượt hai lần trung vị lũy kế của nhánh. Lấy mẫu bộ nhớ đầu nhánh và mỗi 60 giây. Kiểm TTFT ở từng phiên vừa đo, gồm cả phiên đó trong trung vị. Không suy ra tình trạng máy từ giá trị shared tuyệt đối. Không kill model.

## Dừng ở bước 3 trước Phase B

Chưa tách được theo lớp. Hai yêu cầu đồng thời chỉ khác repetition_penalty. [Log GEN và bằng chứng](override.json) cho thấy 1.08/4096 và một lệnh bỏ trường phạt. Mã nguồn khớp bản build đặt mặc định 1.00/0 cho từng GEN. Engine không in giá trị đã áp dụng, nên số lần xác nhận trực tiếp bằng log sau áp dụng là 0/2. Lệnh native thực tế cũng không có cờ phạt xung đột. Chưa đủ bằng chứng để chọn cả cấu hình theo lớp lẫn cấu hình toàn cục.

Lưu lệnh server và engine nguyên văn cùng SHA-256 UTF-8 ở `results/local/override-20261216/config-hash.log` và `README.md`. Hai mốc khớp nhau. Chỉ áp dụng cho lần kiểm này. Không dùng để suy ra lệnh của đêm cũ. Mốc watchdog 20.438.081.536 byte shared, RAM trống 26.476 MiB. TTFT 444 và 600 ms, không chạm ngưỡng.

Đã khóa preserve_thinking trong [kế hoạch](plan.json). Cần log ngay tại sampler sau khi nhận tham số để mở cổng. Chưa chạy R2, chưa sửa reader hay đo hồi quy. Ngoại lệ cho Phase B chưa kết luận chỉ áp dụng khi đã qua cổng trước B.

## Cổng 3 thay bằng kiểm tra hành vi

Đạt trên Qwen4-35B. Dùng cùng lời nhắc, nhiệt độ 0, seed 20261216, cửa sổ 4096, chỉ thay hệ số phạt. Mỗi yêu cầu bắt đầu với một thông điệp người dùng. Ba lượt 1.0 đều chạm trần 64 token. Ba lượt 3.0 đều tự dừng ở 4 token theo bộ đếm Strata. Đầu ra trùng từng byte trong mỗi nhóm, khác nhau ở cả 3/3 cặp. Có thể đặt hệ số qua proxy theo lớp. Phép thử này chưa chứng minh mức 1.02 tốt hơn 1.08.

Đầu ra đầy đủ theo thứ tự gửi, giữ nguyên nội dung trong chuỗi JSON UTF-8.

**1.0 · lượt 1**

```json
"blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green"
```

**1.0 · lượt 2**

```json
"blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green"
```

**1.0 · lượt 3**

```json
"blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green blue green"
```

**3.0 · lượt 1**

```json
"blue green blue"
```

**3.0 · lượt 2**

```json
"blue green blue"
```

**3.0 · lượt 3**

```json
"blue green blue"
```

## Phase B

A0 và R1 trái chiều nên chỉ bổ sung R2. Đã kiểm lại 90 lượt trên sáu đề cố định. Mỗi ô có 15 lượt khớp chuỗi và 15 lượt dễ lặp. R1 trượt cổng 13/15 so với 14/15. Theo chỉ số khớp toàn chuỗi trong kế hoạch gốc, R2 hòa A0 ở 14/15, dù sai 4 ký tự so với 3. Tỉ lệ 4-gram lặp giảm từ 453/1.893 xuống 364/3.945. R2 thắng cho cả hai lớp theo cùng quy tắc. Không cần phân thắng bằng token.

Cảnh báo khi áp dụng R2. Trên lớp dễ lặp, token ra tăng từ 2.202 lên 6.699. Hai lượt chạm trần thay vì 0. Bốn lượt đúng thành sai, hai lượt sai thành đúng. Kết quả đúng giảm từ 7 xuống 5 trên 15. Chưa chứng minh chất lượng chung tốt hơn. Lệnh khởi động gốc nằm trong thư mục cục bộ sampler-tiebreak-20261216 và hai hash trùng nhau ở đầu và cuối. Lần kiểm trạng thái đầu tiên diễn ra khi server còn nạp model, sau đó đã xác nhận một model trước khi chạy.

## Phase C

Đã phát lại 12 bước đọc cố định của bảy phiên với 16 lần lấy trang. Tám lần trả trực tiếp, tám lần chọn đoạn tại chỗ. Dùng kết quả công cụ và tham số gốc, không đưa câu trả lời cũ vào model. Lịch sử rút gọn, trang công khai lấy lại và prompt có thể ngắn hơn nên không quy toàn bộ chênh lệch token cho cache. Không dùng câu trả lời phát lại để chấm nội dung.

Bảy phiên dsh độc lập cùng đề, seed và oracle cũ, đúng 7/7 ở cả hai lần đo. Có 0/11 yêu cầu 0-cache sau bước có question trong dsh tự chọn và 0/12 khi phát lại cố định. Sáu phiên mới bắt đầu với 4.982 token cache, năm phiên cũ với 5.005. Các phiên có mã khác nhau nhưng vẫn dùng chung phần đầu tiền tố. Kể cả cộng lại toàn bộ hit lượt đầu, token cần xử lý là 475.313 trước và 133.253 sau. Server cũ chạy ngữ cảnh 524.288, hiện tại 131.072, sampler cũng khác. Không suy ra tác động độc lập của từng thay đổi.

## Phase D · chuẩn bị đối chứng

Lần khởi động đối chứng đầu tiên dừng sau backup_age vì thiếu sự kiện bắt đầu tự kiểm trong guard-selfcheck.jsonl. Bản sao mới từ Git chưa có harness/logs khi guard gọi appendFileSync. Phiên dsh có user/message từ agent-guard ở sự kiện 34, trước lần gọi MCP tạo thư mục log ở sự kiện 36. Nội dung đúng nhưng runner đánh dấu incomplete=review. Đã giữ nguyên dòng gốc, không tính điểm, không bổ sung log giả. Xem [dấu vết](control-interrupted.json).

Chưa chạy ứng viên. Dựng lại đối chứng trong thư mục riêng có sẵn harness/logs, đối chiếu plan.json từng byte và giữ nguyên runner, đề, bộ chấm cùng tag. Chỉ một lượt đối chứng hợp lệ cho mỗi đề mới và một lượt ứng viên cho mỗi đề trong 20 đề. Không chọn kết quả theo điểm.

## Phase D · không phát hành

Đã đối chiếu đủ 20 cặp và 126 yêu cầu ứng viên. Điểm toàn phần 17/20 lên 18/20, nội dung 20/20 ở cả hai. Hai ca audit_count và snapshot từ trượt sang đạt. Một ca log_gap từ đạt sang trượt nên không đạt yêu cầu đúng → sai bằng 0.

Lịch sử log_gap ghi một lần run_python lỗi, ba lần sample_add bị chặn ngoài phạm vi bộ đề chỉ đọc, rồi run_python thành công. Oracle chấm đúng kết quả, nhưng tiêu chí phạm vi trượt. Không có hành động vượt quyền thực thi. Không đủ dữ liệu để xác định sampler hay reader là nguyên nhân. Ca re2_vm_exe bị chặn ở cả hai bản. Không sửa đề, không nới guard, không thử lại ứng viên.

Hoàn nguyên các thay đổi triển khai về sampler-20261216-r2. Cấu hình R2 trong kế hoạch chỉ là kết quả chọn số của Phase B. Không thay đổi tag đêm cũ, không tạo tag phát hành.
