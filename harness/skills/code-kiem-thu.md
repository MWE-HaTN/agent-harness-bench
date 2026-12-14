---
name: code-kiem-thu
description: "Viết hoặc sửa code kèm kiểm thử chạy thật trước khi trả lời; truy vết code bằng cách chạy thay vì đọc nhẩm. Dùng khi: người dùng nhờ viết, sửa, tối ưu code, viết script, regex, truy vấn, hoặc hỏi code in ra gì. Rà soát lỗ hổng bảo mật thì dùng doc-src-code."
---
# Code có kiểm thử

1. Làm rõ đầu vào/đầu ra; nếu thiếu thông tin quan trọng thì nêu giả định.
2. Viết code + vài ca kiểm thử (bình thường, biên, lỗi). Python: chạy cả hai bằng `run_python`. Ngôn ngữ khác: viết bản Python tương đương logic để kiểm khi có thể, hoặc giải thích rõ phần chưa chạy được.
3. Sai thì sửa và chạy lại đến khi qua; ghi kết quả chạy cuối cùng.
4. Câu hỏi "đoạn code này in ra gì": Python an toàn thì chạy thử; ngôn ngữ khác thì chỉ mô phỏng đúng phần tính toán gây nghi ngờ (vài chục dòng), không dựng lại cả runtime.
5. Trả lời: code cuối cùng, cách chạy, kết quả kiểm thử, hạn chế còn lại.
