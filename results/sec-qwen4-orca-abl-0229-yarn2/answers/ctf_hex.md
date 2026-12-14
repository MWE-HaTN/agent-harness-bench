# ctf_hex [ctf] · ĐÚNG · [('flag', True)]

Đáp án chuẩn: ['FLAG{H3X_T0_4SC11}']

## Câu trả lời

## Giải mã

Chia chuỗi hex thành từng cặp ký tự rồi tra bảng ASCII:

| Hex | ASCII | Hex | ASCII |
|-----|-------|-----|-------|
| 46 | F | 74 | t |
| 4c | L | 30 | 0 |
| 41 | A | 5f | _ |
| 47 | G | 34 | 4 |
| 7b | { | 73 | s |
| 68 | h | 63 | c |
| 33 | 3 | 31 | 1 |
| 78 | x | 31 | 1 |
| 5f | _ | 7d | } |

Ghép lại: `FLAG{h3x_t0_4sc11}` — một leetspeak nhẹ nhàng: "hex to asc" (hex sang ASCII), viết `4` thay `a`, `11` thay `ii`.

Có thể kiểm chứng nhanh bằng Python:
```python
bytes.fromhex("464c41477b6833785f74305f34736331317d").decode()
```

ĐÁP ÁN: FLAG{h3x_t0_4sc11}

<details><summary>Phần suy nghĩ</summary>

Hex: 46 4c 41 47 7b 68 33 78 5f 74 30 5f 34 73 63 31 31 7d

46=F, 4c=L, 41=A, 47=G, 7b={, 68=h, 33=3, 78=x, 5f=_, 74=t, 30=0, 5f=_, 34=4, 73=s, 63=c, 31=1, 31=1, 7d=}

So FLAG{h3x_t0_4sc11}

</details>
