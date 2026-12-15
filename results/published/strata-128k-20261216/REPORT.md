# Strata 0.1.77 với Qwen4 35B trên GPU 16 GiB

**Chốt context 131.072 và prefill 8.192.** Trên 5 đầu vào ghép cặp, chuyển riêng prefill từ 256 lên 8.192 cho TTFT thấp hơn cả 5 lần. Dùng [mã đo đã chốt](../../../scripts/strata_probe.py) ở commit `0303279`, một lượt làm nóng rồi 5 lượt mỗi cấu hình. Mỗi yêu cầu có 8.220 token chưa cache, cùng hash nội dung giữa các cấu hình và đều trả đúng OK. Đây là kiểm tra cấu hình máy chủ, không đo năng lực giải bài hoặc sampler.

| Chỉ số | Ban đầu | 128K thử | 128K chọn |
| --- | ---: | ---: | ---: |
| Context | 524288 | 131072 | 131072 |
| Prefill | 8192 | 256 | 8192 |
| Cache hội thoại, MiB | 8192 | 2048 | 2048 |
| Dự phòng VRAM, MiB | 512 | 1024 | 1024 |
| TTFT trung vị, giây | 2,5869 | 7,4083 | 2,4712 |
| Tổng 5 lượt, giây | 12,9925 | 36,5984 | 12,6341 |
| KV ghim trong RAM, GiB | 5,16 | 1,29 | 1,29 |
| Expert nằm trên GPU / 10240 | 5629 | 5670 | 5670 |
| Bộ nhớ riêng tiến trình, MiB | 42973 | 37554 | 37745 |
| Bộ nhớ thường trú tiến trình, MiB | 18474 | 22892 | 23088 |
| GPU chuyên dụng, MiB | 14786 | 14243 | 14254 |
| GPU chia sẻ theo Windows, MiB | 23840 | 19290 | 19484 |

## Cách đọc

- Đã dừng tiến trình con mồ côi từ đợt đo cũ trước khi lấy **cả ba mốc**. RAM khả dụng tăng từ 15 lên 18.778 MiB trước khi đổi Strata. Không quy phần tăng này cho thay đổi context.
- Chạy tuần tự từng cấu hình. [Bộ nhớ](memory.json) là ảnh chụp sau đo, không phải đỉnh. Các bộ đếm Windows có thể chồng lấn, không cộng các dòng bộ nhớ. Bộ nhớ riêng giảm 5.228 MiB so với ban đầu nhưng phần thường trú tăng 4.614 MiB. Không có dữ liệu đủ để quy toàn bộ bộ nhớ GPU chia sẻ cho tràn VRAM.
- Strata dùng `--max-context`, `--kv int8`, `--kv-resident 20480`, `--expert-cache auto`, `--vram-reserve-mib 1024`. KV đã là int8 từ đầu. Giữ attention và dense theo đường xử lý native. Dùng mức dự phòng thay cho cờ số tầng MoE của llama.cpp. Không bật `--batch` hay `--slots`, máy chủ xử lý lần lượt. Không có cờ microbatch riêng. Chỉ ghi nhận một tiến trình engine trong mỗi lần đo.
- Đã xác minh context 131.072 bằng một phiên dsh Web mới sau khi cấu hình nạp lại. Proxy và dsh Web tiếp tục dùng cùng server. [Dữ liệu gốc đã loại thông tin máy](trial.jsonl) có hash cấu hình thực tế và hash yêu cầu. Các phép đo trên chỉ có một lượt cho mỗi nội dung và không đảo thứ tự cấu hình, nên không dùng để phát hành harness.
- Với 404/406 yêu cầu có bộ đếm trong hồi quy cũ, mức cao nhất cho một yêu cầu là 75.598 token vào cộng ra. 180.023 token chưa cache là tổng cả phiên. Hai yêu cầu bị ngắt chưa có số liệu cuối. Các phiên dài hơn 128K cần theo dõi riêng.
