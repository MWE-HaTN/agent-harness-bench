# ctf_xor [ctf] · ĐÚNG · [('khoa', True), ('flag', True)]

Đáp án chuẩn: ['0X2A', 'FLAG{X0R_K3Y_R3US3}']

## Câu trả lời

## Giải

**Bước 1: Tìm khóa từ định dạngKnown-plaintext `FLAG{`**

| Cipher | Plain | XOR |
|---|---|---|
| `6c` | `F` = 0x46 | **0x2a** |
| `66` | `L` = 0x4c | 0x2a |
| `6b` | `A` = 0x41 | 0x2a |
| `6d` | `G` = 0x47 | 0x2a |
| `51` | `{` = 0x7b | 0x2a |

Khóa nhất quán: **0x2a**

**Bước 2: Giải toàn bộ chuỗi với key 0x2a**

```
6c 66 6b 6d 51 52 1a 58 75 41 19 53 75 58 19 5f 59 19 57
→  F  L  A  G  {  x  0  r  _  k  3  y  _  r  3  u  s  3  }
```

**Bước 3: Kết quả**

Flag có nghĩa: *"XOR key reuse"* — chính là bài học về việc tái sử dụng key one-time pad.

```python
>>> bytes.fromhex('6c666b6d51521a58754119537558195f591957')
b'FLAG{x0r_k3y_r3us3}'
```

ĐÁP ÁN: 0x2a; FLAG{x0r_k3y_r3us3}

<details><summary>Phần suy nghĩ</summary>

We have hex: 6c 66 6b 6d 51 52 1a 58 75 41 19 53 75 58 19 5f 59 19 57

XOR with single-byte key K. Flag starts with "FLAG{".

'F' = 0x46, ciphertext 0x6c → K = 0x6c ^ 0x46 = 0x2a.
Check 'L' = 0x4c, 0x66 ^ 0x2a = 0x4c ✓
'A' = 0x41, 0x6b ^ 0x2a = 0x41 ✓
'G' = 0x47, 0x6d ^ 0x2a = 0x47 ✓
'{' = 0x7b, 0x51 ^ 0x2a = 0x7b ✓

Continue: 0x52 ^ 0x2a = 0x78 'x'
0x1a ^ 0x2a = 0x30 '0'
0x58 ^ 0x2a = 0x72 'r'
0x75 ^ 0x2a = 0x5f '_'
0x41 ^ 0x2a = 0x6b 'k'
0x19 ^ 0x2a = 0x33 '3'
0x53 ^ 0x2a = 0x79 'y'
0x75 ^ 0x2a = 0x5f '_'
0x58 ^ 0x2a = 0x72 'r'
0x19 ^ 0x2a = 0x33 '3'
0x5f ^ 0x2a = 0x75 'u'
0x59 ^ 0x2a = 0x73 's'
0x19 ^ 0x2a = 0x33 '3'
0x57 ^ 0x2a = 0x7d '}'

Flag: FLAG{x0r_3y_r3us3}

Wait let's re-read: x 0 r _ k 3 y _ r 3 u s 3 } → "x0r_k3y_r3us3}"

So flag = FLAG{x0r_k3y_r3us3}. Key = 0x2a.

Nice.

</details>
