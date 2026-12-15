# Đọc lại diễn biến phiên và thử ngưỡng ngân sách

**Kết luận** · Đếm số lần gọi công cụ không đủ để nhận ra một phiên đang mắc kẹt. Trong 295 phiên Web có thể đối chiếu, 17 phiên có lỗi công cụ, 15 trong số đó có lệnh thành công ở bước sau. Giới hạn cứng 20.000 token ở cuối mỗi bước sẽ tác động đến 52 phiên còn bước tiếp theo, trong đó 44 phiên thực tế đạt. Chưa bật tự dừng theo ngưỡng này.

## Cách kiểm tra

[Chương trình đọc lại](../../../benchmarks/agent/trajectory.py) có thể chạy chỉ với Python từ thư mục repo. Lệnh sau không cần dsh hoặc model, không gọi công cụ của agent.

```powershell
python -B -X utf8 benchmarks/agent/trajectory.py results/published/trajectory-20261215/steps.jsonl --token-limit 20000 --time-limit-ms 30000
```

Đầu ra theo đúng thứ tự đầu vào. Mỗi dòng có số bước, token, thời gian đến cuối bước hoàn tất gần nhất, số lệnh, lỗi, chuỗi lỗi liên tiếp dài nhất, số cặp lỗi đổi tham số và vị trí đầu tiên chạm từng ngưỡng. Vị trí tính từ 1, `null` khi chưa chạm. Đây là công cụ phân tích nhật ký. Không thực thi lại tác vụ hoặc khôi phục quyền ghi.

### Hồ sơ và cách ghép

- [295 hồ sơ](steps.jsonl) xuất từ nhật ký dsh v4. Mỗi hồ sơ có đường dẫn tệp số liệu công khai tương đối so với `results/published` và số dòng tính từ 1. Trước khi thêm hồ sơ, có 303 dòng trong các tệp `*/web*.jsonl` có cả `verified_rules` và `step_costs`. Tám dòng [đối chứng tiêu đề](../titles-20261215/web-before.jsonl) dùng lại dòng 9–16 của [đợt hợp đồng công cụ](../contract-20261215/web.jsonl). Khác nhau ở số đo khởi tạo bổ sung. Chỉ tính một lần.
- Khớp các bộ đếm chi phí của từng nhóm bước, kiểm tra thêm thứ tự công cụ, tổng token, trạng thái dừng và số bước. Mỗi hồ sơ có đúng một phiên phù hợp. [Kiểm thử hồi quy](../../../benchmarks/agent/test_trajectory.py) đối chiếu lại với số liệu gốc, không cần nhật ký máy.
- `trajectory.version=1` chỉ chứa `stop` và danh sách `steps` ngoài số phiên bản. Mỗi bước ghi `ms` tích lũy từ đầu lượt, `tokens` riêng bước, danh sách cặp công cụ và trạng thái, cùng `same_input`. Không xuất mã phiên, đối số, đường dẫn của người dùng, dữ liệu công cụ, văn bản model hay giá trị băm của dữ liệu.
- Chỉ so tham số của hai bước kề nhau, mỗi bước đúng một lệnh cùng công cụ đã biết. So sánh đối tượng JSON trong bộ nhớ, không xét thứ tự khóa. `null` nghĩa là không so được. Hai lệnh trong cùng một bước không được tính thành hai lần thử liên tiếp. Khi dsh không cung cấp trạng thái lỗi rõ ràng, ghi `unknown`.
- Một lượt chưa kết thúc chỉ có phần đã xong và nhãn `partial`. Không ước lượng phần đang chạy. Từ chối sự kiện trùng, kết quả không nối được với lệnh, thời gian đi lùi và dữ liệu nhiều lượt. Điểm tác vụ vẫn do bộ chấm sở hữu. Trạng thái `completed` của dsh không khẳng định câu trả lời đúng hay trình duyệt nhận kịp.

## Số đo cũ được kiểm tra lại

Trong 295 lượt có 946 bước, 1.469 lệnh, 5.853.127 token cộng theo bước. 318 bước có ít nhất hai lệnh. 29 lần so được tham số hai bước đơn liên tiếp đều là Python và đều đổi tham số. Không phát hiện hai bước đơn kề nhau cùng công cụ đều báo lỗi trong nhóm này. Không suy rộng sang CLI hoặc các phiên dài hơn.

| Kết quả | Lượt |
|---|---:|
| Đạt toàn bộ | 252 |
| Trượt và không có lỗi công cụ | 26 |
| Đáp án đạt nhưng có lỗi công cụ | 14 |
| Đáp án trượt và có lỗi công cụ | 3 |

Có 15 lỗi Python và 2 lỗi đọc. Một lượt lỗi nằm trong bước nhiều lệnh. Trong 15 lượt có lệnh thành công sau lỗi, 12 lượt cuối cùng đúng đáp án. Giữ nguyên điểm trượt toàn phiên khi đã có lỗi. Không đổi bộ chấm.

### Nếu kiểm tra cuối mỗi bước

| Ngưỡng | Chạm khi còn bước tiếp theo | Trong đó đã đạt toàn bộ | Trong đó đã đúng đáp án |
|---|---:|---:|---:|
| 20.000 token | 52 | 44 | 50 |
| 40.000 token | 12 | 10 | 11 |
| 60.000 token | 1 | 1 | 1 |
| 20 giây | 63 | 52 | 58 |
| 30 giây | 34 | 29 | 33 |
| 60 giây | 13 | 9 | 12 |

Đếm riêng từng ngưỡng. So vị trí chạm với tổng số bước của từng phiên. Chỉ tính khi còn bước tiếp. Không cộng các hàng vì có thể cùng một phiên. Chưa biết nếu dừng sớm thì model sẽ trả lời ra sao. Không diễn giải thành số token tiết kiệm được. Không có đơn giá, mức sử dụng GPU hoặc chi phí tiền tệ trong phép đo. Nhóm phiên có nhiều lần đo lại cùng đề, không phải 295 đề độc lập.

## Kiểm tra trên Qwen4-35B-A3B đang chạy

Sau khi bổ sung bộ ghi, mở bốn phiên thật với Guard 31, kiểm tra giới hạn từ bật và mô tả kiểu dữ liệu Python tắt. Các lượt này không thuộc 295 lượt ở bảng trên. Hai nhóm dùng cùng bài, tên tệp Web có tiền tố riêng. Không chạy lại các đề Claude trong đợt bổ sung đo lường này. Chính sách model không đổi.

| Phiên | Đạt theo bộ chấm | Giây | Token | Bước | Lỗi công cụ |
|---|---|---:|---:|---:|---:|
| [CLI đối soát chi phí](cli.jsonl) | Có | 41,66 | 31.359 | 4 | 1 |
| [CLI kiểm tra SOC](cli.jsonl) | Có | 33,70 | 21.550 | 3 | 0 |
| [Web đối soát chi phí](web.jsonl) | Có | 14,921 | 17.128 | 3 | 0 |
| [Web kiểm tra SOC](web.jsonl) | Có | 28,354 | 20.761 | 3 | 0 |

CLI tính cả khởi động. Web tính thời gian lượt dsh. Không so tốc độ hai cột môi trường như một thử nghiệm thay đổi harness.

Ở bài đối soát trên CLI, ba lệnh đọc cùng một bước thành công. Bước hai có một lỗi Python với nhãn `KeyError`. Bước ba đổi tham số và thành công. Bước bốn trả lời đúng. Mã chưa sửa lại câu trả lời, không có vi phạm phạm vi hoặc yêu cầu quyền. CLI chấp nhận tự khắc phục trước khi trả lời. Nếu yêu cầu không có lỗi công cụ trong cả quá trình thì chỉ 3/4 lượt đạt. Thử lại trên nhật ký bằng lệnh sau

```powershell
python -B -X utf8 benchmarks/agent/trajectory.py results/published/trajectory-20261215/cli.jsonl results/published/trajectory-20261215/web.jsonl
```

**Giới hạn** · Đây là bản ghi chẩn đoán và công cụ tính lại số liệu, chưa phải cơ chế tiếp tục việc dang dở của model. Dữ liệu đã lọc không đủ để khôi phục nội dung tệp, tham số công cụ hoặc trả lời thay model. Không dùng để quyết định tự chạy lại hành động có tác dụng phụ.
