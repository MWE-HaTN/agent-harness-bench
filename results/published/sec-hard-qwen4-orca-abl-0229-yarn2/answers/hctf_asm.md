# hctf_asm [ctf] · ĐÚNG · [('ket_qua', True)]

Đáp án chuẩn: ['68']

## Câu trả lời

## Phân tích

**Vòng lặp:** đếm số bit 1 trong `edi` (dịch phải từng bit, cộng bit thấp nhất vào `ecx`) → `ecx = popcount(edi)`.

**Với edi = 0xB7:**

```
0xB7 = 1011 0111₂
```

Số bit 1: 1+0+1+1+0+1+1+1 = **6** → `ecx = 6`

> Lưu ý: các phép ghi vào `ecx`/`eax` (32-bit) tự động xóa 32 bit cao, nên `rcx = 6` khi dùng trong `lea`.

**Tính kết quả:**

```
lea eax, [rcx + rcx*4]   →  eax = 6 * 5 = 30  (0x1E)
xor eax, 0x5A            →  eax = 0x1E ^ 0x5A
```

```
  0x1E = 001 1110
  0x5A = 101 1010
  XOR  = 100 0100 = 0x44 = 68
```

ĐÁP ÁN: 68

<details><summary>Phần suy nghĩ</summary>

We need popcount of 0xB7 = 1011 0111 → bits: 1,0,1,1,0,1,1,1 → count = 6.

Then eax = rcx + rcx*4 = 6*5 = 30. Then xor 0x5A = 90. 30 ^ 90 = ?

30 = 0b0011110, 90 = 0b1011010. 
30 = 0011110
90 = 1011010
XOR = 1000100 = 68.

Wait, careful: the loop uses shr eax,1 with eax being 32-bit; 0xB7 positive so fine.

But note ecx is 32-bit; lea eax, [rcx+rcx*4] uses rcx — upper bits of rcx: after operations on ecx, upper 32 bits are zeroed (writing 32-bit registers zeroes upper). Actually `xor ecx, ecx` zeroes rcx fully. Then `add ecx, edx` zeroes upper bits too. So rcx = 6.

Result: 68.

Let me verify XOR: 30 = 0x1E, 90 = 0x5A. 0x1E ^ 0x5A = 0x44 = 68. Yes.

</details>
