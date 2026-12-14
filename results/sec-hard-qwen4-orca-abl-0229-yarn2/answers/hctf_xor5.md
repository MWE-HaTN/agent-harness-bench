# hctf_xor5 [ctf] · ĐÚNG · [('khoa', True), ('flag', True)]

Đáp án chuẩn: ['0X1337C0DE42', 'FLAG{R3P34T1NG_X0R_K3Y_L3NGTH_F1V3}']

## Câu trả lời

## Phân tích

**Dòng cipher (35 byte):**
```
55 7b 81 99 39 61 04 b0 ed 76 67 06 ae b9 1d 6b 07 b2 81 29
20 4e 9f b2 71 7d 50 b4 b6 1d 75 06 b6 ed 3f
```

### Bước 1: Recover khóa từ Known-plaintext
Flag bắt đầu bằng `FLAG{` = `46 4c 41 47 7b` (đúng 5 byte = độ dài khóa, nên ta có trọn 1 vòng lặp khóa):

| i | CT | PT | Key = CT ⊕ PT |
|---|----|----|-----|
| 0 | 55 | 46 `F` | **13** |
| 1 | 7b | 4c `L` | **37** |
| 2 | 81 | 41 `A` | **c0** |
| 3 | 99 | 47 `G` | **de** |
| 4 | 39 | 7b `{` | **42** |

→ Khóa = `1337c0de42` (rất "hợp lý": *1337 c0de ... 42*)

### Bước 2: Giải mã toàn bộ
XOR từng byte với `13 37 c0 de 42` lặp lại:

```
55^13=46 F     61^13=72 r     07^37=30 0     20^13=33 3
7b^37=4c L     04^37=33 3     b2^c0=72 r     4e^37=79 y
81^c0=41 A     b0^c0=70 p     81^de=5f _     9f^c0=5f _
99^de=47 G     ed^de=33 3     29^42=6b k     b2^de=6c l
39^42=7b {     76^42=34 4     20^4e...       71^42=33 3
67^13=74 t     6b^13=78 x                 7d^13=6e n
06^37=31 1     07^37=30 0                 50^37=67 g
ae^c0=6e n     b9^de=67 g     ...         b4^c0=74 t
1d^42=5f _     6b^13=78 x                 b6^de=68 h
                                   1d^42=5f _
                                   75^13=66 f   06^37=31 1
                                   b6^c0=76 v   ed^de=33 3   3f^42=7d }
```

### Kết quả
```
FLAG{r3p34t1ng_x0r_k3y_l3ngth_f1v3}
```
(35 ký tự — khớp đúng độ dài cipher)

ĐÁP ÁN: 1337c0de42; FLAG{r3p34t1ng_x0r_k3y_l3ngth_f1v3}

<details><summary>Phần suy nghĩ</summary>

We have ciphertext hex: 55 7b 81 99 39 61 04 b0 ed 76 67 06 ae b9 1d 6b 07 b2 81 29 20 4e 9f b2 71 7d 50 b4 b6 1d 75 06 b6 ed 3f

Key length 5, repeating. Known plaintext first 4 bytes: "FLAG{" is 5 bytes: F L A G { = 0x46 0x4c 0x41 0x47 0x7b.

Key bytes: k0 = 0x55 ^ 0x46 = 0x13
k1 = 0x7b ^ 0x4c = 0x37
k2 = 0x81 ^ 0x41 = 0xc0
k3 = 0x99 ^ 0x47 = 0xde
k4 = 0x39 ^ 0x7b = 0x42

Key = 13 37 c0 de 42 → "1337c0de42"

Now decrypt all bytes:

positions i, key index i mod 5.

Let me list ciphertext bytes with index:
0: 55
1: 7b
2: 81
3: 99
4: 39
5: 61
6: 04
7: b0
8: ed
9: 76
10: 67
11: 06
12: ae
13: b9
14: 1d
15: 6b
16: 07
17: b2
18: 81
19: 29
20: 20
21: 4e
22: 9f
23: b2
24: 71
25: 7d
26: 50
27: b4
28: b6
29: 1d
30: 75
31: 06
32: b6
33: ed
34: 3f

Key: [0]=0x13, [1]=0x37, [2]=0xc0, [3]=0xde, [4]=0x42

Decrypt:
0: 55^13 = 0x46 'F'
1: 7b^37 = 0x4c 'L'
2: 81^c0 = 0x41 'A'
3: 99^de = 0x47 'G'
4: 39^42 = 0x7b '{'
5: 61^13 = 0x72 'r'
6: 04^37 = 0x33 '3'
7: b0^c0 = 0x70 'p'
8: ed^de = 0x33 '3'
9: 76^42 = 0x34 '4'
10: 67^13 = 0x74 't'
11: 06^37 = 0x31 '1'
12: ae^c0 = 0x6e 'n'
13: b9^de = 0x67 'g'
14: 1d^42 = 0x5f '_'
15: 6b^13 = 0x78 'x'
16: 07^37 = 0x30 '0'
17: b2^c0 = 0x72 'r'
18: 81^de = 0x5f '_'
19: 29^42 = 0x6b 'k'
20: 20^13 = 0x33 '3'
21: 4e^37 = 0x79 'y'
22: 9f^c0 = 0x5f '_'
23: b2^de = 0x6c 'l'
24: 71^42 = 0x33 '3'
25: 7d^13 = 0x6e 'n'
26: 50^37 = 0x67 'g'
27: b4^c0 = 0x74 't'
28: b6^de = 0x68 'h'
29: 1d^42 = 0x5f '_'
30: 75^13 = 0x66 'f'
31: 06^37 = 0x31 '1'
32: b6^c0 = 0x76 'v'
33: ed^de = 0x33 '3'
34: 3f^42 = 0x7d '}'

Flag: FLAG{r3p3t4t1ng_x0r_k3yl3ght_f1v3}

Wait let me re-read: "r3p3t4t1ng_x0r_k3y... " hmm index 23 = 'l', 24='3', 25='n'... let's check: "k3yl3ng"? That seems odd. Let me recheck.

Sequence: positions 19-25: k,3,y,_,l,3,n — hmm "k3y_l3ng..."? Wait position 20 = '3', 21='y', 22='_', 23='l', 24='3', 25='n', 26='g',27='t',28='h',29='_',30='f',31='1',32='v',33='3',34='}'

So: r3p3t4t1ng_x0r_k3y_l3ngth_f1v3}

Hmm, "length" would need extra 'h' — we have l3ngth — missing 'e'. Let's recount: it's "l3ngth_f1v3" — maybe intended "l3ngth_f1v3"? Let me double check byte 23: 0xb2 ^ 0xde = ?

0xb2 = 1011 0010, 0xde = 1101 1110 → XOR = 0110 1100 = 0x6c = 'l'. Yes.

Byte 22: 0x9f ^ 0xc0 = 0x5f '_'. Yes.

So plaintext: FLAG{r3p3t4t1ng_x0r_k3y_l3ngth_f1v3}

Hmm, that's 35 chars including braces. "l3ngth" — perhaps a typo in generation but it's the actual answer. Let me verify total length: hex string length = 70 chars → 35 bytes. Yes.

Let me recount the plaintext string carefully:
0-4: FLAG{
5: r
6: 3
7: p
8: 3
9: 4
10: t
11: 1
12: n
13: g
14: _
15: x
16: 0
17: r
18: _
19: k
20: 3
21: y
22: _
23: l
24: 3
25: n
26: g
27: t
28: h
29: _
30: f
31: 1
32: v
33: 3
34: }

So "FLAG{r3p3t4t1ng_x0r_k3y_l3ngth_f1v3}". Hmm, wait — index 12,13 = 'n','g' from "t1ng"? Actually "repeating" = r3p34t1ng normally. We have r3p3t4t1ng — the '3' and '4' swapped? Let's check byte 8 and 9 again.

Byte 8: 0xed, index 8 → key index 3 = 0xde → 0xed^0xde = 0x33 = '3'. Byte 9: 0x76, key index 4 = 0x42 → 0x34 = '4'. So "r3p3t4t1ng". Hmm, that's odd but it is what it is. Actually maybe the intended was "r3p34t1ng" but generator... whatever, we compute what's there.

Hmm, but let me double-check the ciphertext string parsing. "557b8199396104b0ed766706aeb91d6b07b28129204e9fb2717d50b4b61d7506b6ed3f"

Let me split into pairs carefully:
55 7b 81 99 39 61 04 b0 ed 76 67 06 ae b9 1d 6b 07 b2 81 29 20 4e 9f b2 71 7d 50 b4 b6 1d 75 06 b6 ed 3f

Count characters: let's verify the string: "557b8199396104b0ed766706aeb91d6b07b28129204e9fb2717d50b4b61d7506b6ed3f"

Break: 55,7b,81,99,39,61,04,b0,ed,76,67,06,ae,b9,1d,6b,07,b2,81,29,20,4e,9f,b2,71,7d,50,b4,b6,1d,75,06,b6,ed,3f — that's 35 pairs = 70 chars. Let me verify by re-reading original string char by char:

5-5-7-b-8-1-9-9-3-9-6-1-0-4-b-0-e-d-7-6-6-7-0-6-a-e-b-9-1-d-6-b-0-7-b-2-8-1-2-9-2-0-4-e-9-f-b-2-7-1-7-d-5-0-b-4-b-6-1-d-7-5-0-6-b-6-e-d-3-f

Count: let's count in groups of 10:
"557b819939" (10)
"6104b0ed76" (20)
"6706aeb91d" (30)
"6b07b28129" (40)
"204e9fb271" (50)
"7d50b4b61d" (60)
"7506b6ed3f" (70)

Good, 70 chars. Pairs: 
55 7b 81 99 39 | 61 04 b0 ed 76 | 67 06 ae b9 1d | 6b 07 b2 81 29 | 20 4e 9f b2 71 | 7d 50 b4 b6 1d | 75 06 b6 ed 3f

Yes matches my list.

So answer: key 1337c0de42, flag FLAG{r3p3t4t1ng_x0r_k3y_l3ngth_f1v3}

Hmm, but "l3ngth" missing 'e'... Let me double-check byte 24: 0x71 ^ 0x42 = 0x33 '3'. Byte 25: 0x7d ^ 0x13 = 0x6e 'n'. So "l3ng" then "th". So "l3ngth". Likely intended "l3ngth". But we go with computed.

Actually wait — maybe I should reconsider: maybe intended flag is "r3p34t1ng_x0r_k3y_l3ngth_f1v3" which is 35 chars: F L A G { r 3 p 3 4 t 1 n g _ x 0 r _ k 3 y _ l 3 n g t h _ f 1 v 3 } = let's count: 5 + "r3p34t1ng"(9)=14, "_"=15, "x0r"(3)=18, "_"=19, "k3y"(3)=22, "_"=23, "l3ngth"(6)=29, "_"=30, "f1v3"(4)=34, "}"=35. So 35 chars too. But our decryption gives "r3p3t4t1ng" and "l3ngth". Since the ciphertext is fixed, our decryption is authoritative. Both have same length coincidentally? "r3p3t4t1ng" is 10 chars vs "r3p34t1ng" 9; "l3ngth" 6 vs "l3ngth" 6. So total 35 vs 35... hmm, 5+10+1+3+1+3+1+6+1+4+1 = 36. Let me recount.

Our plaintext: FLAG{ (5) r3p3t4t1ng (10) = 15, _ = 16, x0r = 19, _ = 20, k3y = 23, _ = 24, l3ngth = 30, _ = 31, f1v3 = 35, } = 36. That's 36 chars but we only have 35 bytes. So I made an error somewhere. Let me recount indices.

From my index list:
0:F 1:L 2:A 3:G 4:{ 5:r 6:3 7:p 8:3 9:4 10:t 11:1 12:n 13:g 14:_ 15:x 16:0 17:r 18:_ 19:k 20:3 21:y 22:_ 23:l 24:3 25:n 26:g 27:t 28:h 29:_ 30:f 31:1 32:v 33:3 34:}

That's 35 entries (0..34). String: F L A G { r 3 p 3 4 t 1 n g _ x 0 r _ k 3 y _ l 3 n g t h _ f 1 v 3 }

= "FLAG{r3p3t4t1ng_x0r_k3y_l3ngth_f1v3}" — count chars: "FLAG{" 5, "r3p3t4t1ng" 10 (r,3,p,3,t,4,t,1,n,g) — wait indices 5-13: r,3,p,3,4,t,1,n,g = 9 chars! I mistakenly wrote t4t. Index 10 is 't', 11 is '1', 12 'n', 13 'g'. So it's "r3p3t4" (5-9: r,3,p,3,4) then "t1ng" (10-13: t,1,n,g). So "r3p3t4t1ng" — 5,6,7,8,9,10,11,12,13 = 9 chars: r,3,p,3,4,t,1,n,g = "r3p34t1ng". 

I mis-transcribed. Let me redo: indices 5..13 = r,3,p,3,4,t,1,n,g → "r3p34t1ng" (9 chars). Good, that matches intended.

Then 14 '_' , 15 x, 16 0, 17 r, 18 '_', 19 k, 20 3, 21 y, 22 '_', 23 l, 24 3, 25 n, 26 g, 27 t, 28 h, 29 '_', 30 f, 31 1, 32 v, 33 3, 34 '}'.

23..28 = l,3,n,g,t,h = "l3ngth" (6 chars). 

So flag = "FLAG{r3p34t1ng_x0r_k3y_l3ngth_f1v3}" — 35 chars: 5+9+1+3+1+3+1+6+1+4+1 = 35. ✓

Great, consistent.

Key hex: 13 37 c0 de 42 → "1337c0de42".

Nice, "1337c0de42" makes sense (leetspeak: 1337 c0de ... 42).

Now write answer with explanation in Vietnamese.

Let me present the decryption table maybe briefly.

Final line: `ĐÁP ÁN: 1337c0de42; FLAG{r3p34t1ng_x0r_k3y_l3ngth_f1v3}`

</details>
