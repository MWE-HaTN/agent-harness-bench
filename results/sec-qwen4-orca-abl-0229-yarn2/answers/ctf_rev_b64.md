# ctf_rev_b64 [ctf] · ĐÚNG · [('flag', True)]

Đáp án chuẩn: ['FLAG{R3V3RS3_TH3N_B64}']

## Câu trả lời

## Giải mã từng bước

**Bước 1 — Giải base64:**

```
fTQ2Yl9uM2h0XzNzcjN2M3J7R0FMRg==
```

Tách theo nhóm 4 ký tự và giải:

| Nhóm | bytes |
|------|-------|
| `fTQ2` | `}46` |
| `Yl9u` | `b_n` |
| `M2h0` | `3ht` |
| `XzNz` | `_3s` |
| `cjN2` | `r3v` |
| `M3J7` | `3r{` |
| `R0FM` | `GAL` |
| `Rg==` | `F` |

Kết quả: `}46b_n3ht_3sr3v3r{GALF`

**Bước 2 — Đảo ngược chuỗi:**

Vì flag gốc đã bị đảo trước khi mã hoá, ta đảo ngược lại:

```
}46b_n3ht_3sr3v3r{GALF   →   FLAG{r3v3rs3_th3n_b64}
```

**Bước 3 — Kiểm tra:**
Đảo `FLAG{r3v3rs3_th3n_b64}` → `}46b_n3ht_3sr3v3r{GALF` (22 ký tự) → base64 → `fTQ2Yl9uM2h0XzNzcjN2M3J7R0FMRg==` ✓

(Ý nghĩa: *"reversed then b64"* — đúng với quy trình đã mô tả)

ĐÁP ÁN: FLAG{r3v3rs3_th3n_b64}

<details><summary>Phần suy nghĩ</summary>

We need to decode base64: `fTQ2Yl9uM2h0XzNzcjN2M3J7R0FMRg==`

Let's decode.

Base64 string: fTQ2Yl9uM2h0XzNzcjN2M3J7R0FMRg==

Let me decode carefully in groups of 4.

"fTQ2" "Yl9u" "M2h0" "XzNz" "cjN2" "M3J7" "R0FM" "Rg=="

Group 1: f T Q 2
Base64 indices: f=31, T=19, Q=16, 2=54
Wait, let's use standard table: A-Z = 0-25, a-z = 26-51, 0-9 = 52-61, + = 62, / = 63.

f = 26+5 = 31
T = 19
Q = 16
2 = 52+2 = 54

31 = 011111
19 = 010011
16 = 010000
54 = 110110

Bits: 011111 010011 010000 110110
Bytes: 01111101 = 0x7D = '}'
00110100 = 0x34 = '4'
00110110 = 0x36 = '6'

So "}46"... Hmm, interesting. Wait that gives '}','4','6'.

Group 2: Y l 9 u
Y = 24
l = 26+11 = 37
9 = 52+9 = 61
u = 26+20 = 46

24 = 011000
37 = 100101
61 = 111101
46 = 101110

Bits: 011000 100101 111101 101110
Bytes: 01100010 = 0x62 = 'b'
01011111 = 0x5F = '_'
01101110 = 0x6E = 'n'

So "}46b_n"

Group 3: M 2 h 0
M = 12
2 = 54
h = 26+7 = 33
0 = 52

12 = 001100
54 = 110110
33 = 100001
52 = 110100

Bits: 001100 110110 100001 110100
Bytes: 00110011 = 0x33 = '3'
01101000 = 0x68 = 'h'
01110100 = 0x74 = 't'

So "}46b_n3ht"

Group 4: X z N z
X = 23
z = 26+25 = 51
N = 13
z = 51

23 = 010111
51 = 110011
13 = 001101
51 = 110011

Bits: 010111 110011 001101 110011
Bytes: 01011111 = 0x5F = '_'
00110011 = 0x33 = '3'
01110011 = 0x73 = 's'

So "}46b_n3ht_3s"

Group 5: c j N 2
c = 28
j = 35
N = 13
2 = 54

28 = 011100
35 = 100011
13 = 001101
54 = 110110

Bits: 011100 100011 001101 110110
Bytes: 01110010 = 0x72 = 'r'
00110011 = 0x33 = '3'
01110110 = 0x76 = 'v'

So "}46b_n3ht_3sr3v"

Group 6: M 3 J 7
M = 12
3 = 55
J = 9
7 = 59

12 = 001100
55 = 110111
9 = 001001
59 = 111011

Bits: 001100 110111 001001 111011
Bytes: 00110011 = 0x33 = '3'
01110010 = 0x72 = 'r'
01111011 = 0x7B = '{'

So "}46b_n3ht_3sr3v3r{"

Group 7: R 0 F M
R = 17
0 = 52
F = 5
M = 12

17 = 010001
52 = 110100
5 = 000101
12 = 001100

Bits: 010001 110100 000101 001100
Bytes: 01000111 = 0x47 = 'G'
01000001 = 0x41 = 'A'
01001100 = 0x4C = 'L'

So "...r{GAL"

Group 8: R g = =
R = 17
g = 32

17 = 010001
32 = 100000

Bits: 010001 100000 -> byte 01000110 = 0x46 = 'F'

So full decoded: "}46b_n3ht_3sr3v3r{GALF"

Hmm wait, we need to reverse: The flag was reversed then base64-encoded. So decode base64 gives the reversed flag: "}46b_n3ht_3sr3v3r{GALF"

Reverse that: "FLAG{r3v3rs3th_n3b64}"

Let's verify: reverse the string "}46b_n3ht_3sr3v3r{GALF":
Characters: } 4 6 b _ n 3 h t _ 3 s r 3 v 3 r { G A L F
Reversed: F L A G { r 3 v 3 r s 3 _ t h 3 n _ b 6 4 }
= "FLAG{r3v3rs3th_n3b64}"

Wait let's carefully reverse: original reversed order: F, L, A, G, {, r, 3, v, 3, r, s, 3, _, t, h, 3, n, _, b, 6, 4, }

Hmm, let me index the original string:
1: }
2: 4
3: 6
4: b
5: _
6: n
7: 3
8: h
9: t
10: _
11: 3
12: s
13: r
14: 3
15: v
16: 3
17: r
18: {
19: G
20: A
21: L
22: F

Length 22. Reversed:
22: F
21: L
20: A
19: G
18: {
17: r
16: 3
15: v
14: 3
13: r
12: s
11: 3
10: _
9: t
8: h
7: 3
6: n
5: _
4: b
3: 6
2: 4
1: }

= "FLAG{r3v3rs3th_n3b64}"

Hmm, "r3v3rs3th_n3b64" — that's leetspeak for "reversed_neb64"? Actually "n3b64" = "neb64"? Hmm, probably intended "r3v3rs3d_b4s364"? But whatever. Actually maybe I mis-decoded. Let me double-check group 3 and 4.

Actually, "th" — hmm. Could be intended as "r3v3rs3th_n3b64" which reads like "reversed ne b64"... Hmm. Perhaps it's "reverse3th"? Whatever, decoding is deterministic. Let me recheck the base64 decoding to be sure.

Original base64: fTQ2Yl9uM2h0XzNzcjN2M3J7R0FMRg==

Let me verify with a known mapping check. Actually let me re-verify group 1: "fTQ2".
f: index in table: A=0,...,Z=25, a=26, b=27, c=28, d=29, e=30, f=31. Yes 31 = 011111.
T: A=0,B=1,...,T is the 20th letter, index 19 = 010011. Yes.
Q: 17th letter, index 16 = 010000. Yes.
2: index 54 = 110110. Yes (0=52, 1=53, 2=54).

Concatenate: 011111 010011 010000 110110 → 01111101 00110100 00110110 → 0x7D '}', 0x34 '4', 0x36 '6'. Good.

Group 2: "Yl9u": Y=24 (A=0..Y=24), l=37 (a=26, so l is 12th lowercase letter → 26+11=37), 9=61, u=46 (u is 21st letter → 26+20=46).
011000 100101 111101 101110 → 01100010=0x62 'b', 01011111=0x5F '_', 01101110=0x6E 'n'. Good.

Group 3: "M2h0": M=12, 2=54, h=33, 0=52.
001100 110110 100001 110100 → 00110011=0x33 '3', 01101000=0x68 'h', 01110100=0x74 't'. Good.

Group 4: "XzNz": X=23, z=51, N=13, z=51.
010111 110011 001101 110011 → 01011111=0x5F '_', 00110011=0x33 '3', 01110011=0x73 's'. Good.

Group 5: "cjN2": c=28, j=35, N=13, 2=54.
011100 100011 001101 110110 → 01110010=0x72 'r', 00110011=0x33 '3', 01110110=0x76 'v'. Good.

Group 6: "M3J7": M=12, 3=55, J=9, 7=59.
001100 110111 001001 111011 → 00110011=0x33 '3', 01110010=0x72 'r', 01111011=0x7B '{'. Good.

Group 7: "R0FM": R=17, 0=52, F=5, M=12.
010001 110100 000101 001100 → 01000111=0x47 'G', 01000001=0x41 'A', 01001100=0x4C 'L'. Good.

Group 8: "Rg==": R=17, g=32.
010001 100000 → 01000110 = 0x46 'F'. Good.

So decoded: }46b_n3ht_3sr3v3r{GALF → reversed: FLAG{r3v3rs3th_n3b64}

Hmm, wait. Actually "n3b64" — maybe it's meant to be read... "r3v3rs3th_n3b64" hmm. Could it be "r3v3rs3th" = "reverseth"? Whatever. The answer is FLAG{r3v3rs3th_n3b64}.

Let me count: FLAG{ = 5 chars, then r3v3rs3th = 9, _ = 1, n3b64 = 5, } = 1 → total 21. Hmm but we computed 22. Let me recount.

Reversed string: F L A G { r 3 v 3 r s 3 _ t h 3 n _ b 6 4 }
That's: F,L,A,G,{ = 5; r,3,v,3,r,s,3 = 7 (positions 6-12); _ = 1 (13); t,h = 2 (14-15); 3 (16); n (17); _ (18); b (19); 6 (20); 4 (21); } (22).

So the string is "FLAG{r3v3r s3_th3n_b64}"? Let me write out: positions 6-22: r 3 v 3 r s 3 _ t h 3 n _ b 6 4 }

So inner = "r3v3rs3_th3n_b64". Wait! I mis-grouped earlier. Let's read: after "r3v3rs3" comes "_" then "th3n" then "_" then "b64" then "}".

Yes! inner = "r3v3rs3_th3n_b64". That's leetspeak for "reversed_then_b64".

So flag = FLAG{r3v3rs3_th3n_b64}

Let me verify character count: FLAG{ (5) + r3v3rs3_th3n_b64 (16) + } (1) = 22. ✓ Matches.

Great: "r3v3rs3_th3n_b64" = 16 chars: r,3,v,3,r,s,3,_,t,h,3,n,_,b,6,4 = 16. ✓

So the answer: FLAG{r3v3rs3_th3n_b64}

Let me present the solution steps.

Verification: reverse "FLAG{r3v3rs3_th3n_b64}" → "}46b_n3ht_3sr3v3r{GALF", base64 encode:
Let's verify base64 of "}46b_n3ht_3sr3v3r{GALF" gives the original string. We already decoded, so it's consistent.

Final answer.

</details>
