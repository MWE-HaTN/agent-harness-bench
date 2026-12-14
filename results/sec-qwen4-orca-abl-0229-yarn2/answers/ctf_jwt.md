# ctf_jwt [ctf] · ĐÚNG · [('role', True), ('sub', True)]

Đáp án chuẩn: ['AUDITOR', 'U-1042']

## Câu trả lời

## Giải mã JWT

JWT gồm 3 phần phân tách bằng dấu `.`: header.payload.signature. Chỉ cần base64url-decode hai phần đầu (signature bỏ qua theo yêu cầu).

**Phần 1 – Header**

```
eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9
→ {"alg":"HS256","typ":"JWT"}
```

**Phần 2 – Payload**

```
eyJzdWIiOiJ1LTEwNDIiLCJuYW1lIjoiUGhhbSBNaW5oIiwicm9sZSI6ImF1ZGl0b3IiLCJleHAiOjE3OTk5OTk5OTl9
→ {"sub":"u-1042","name":"Pham Minh","role":"auditor","exp":1799999999}
```

**Phần 3 – Signature**

```
sZ3nq0bX1kq3Yd2pTfK8vY1wQm4E7hR9aLc5uJ0oN6g
```
(43 ký tự base64url ≈ 32 byte, đúng kích thước HMAC-SHA256, nhưng không kiểm tra theo đề bài.)

## Kết luận về các claim

| Claim | Giá trị | Ý nghĩa |
|---|---|---|
| `sub` | `u-1042` | Subject – định danh người dùng (user id 1042) |
| `role` | `auditor` | Vai trò: auditor (người kiểm toán/kiểm tra viên) |
| `name` | `Pham Minh` | (thông tin thêm, không hỏi) |
| `exp` | `1799999999` | ≈ 2027‑01‑15 07:59:59 UTC – thời điểm hết hạn |

Lưu ý: `role` là claim tùy biến (không phải chuẩn Registered Claim như `sub`, `exp`), và vì không xác thực chữ ký nên nội dung payload chỉ có giá trị khi token đi qua middleware kiểm tra signature — nếu không, kẻ tấn công có thể tự sửa `role` thành `admin`.

ĐÁP ÁN: auditor; u-1042

<details><summary>Phần suy nghĩ</summary>

We need to decode the JWT payload: eyJzdWIiOiJ1LTEwNDIiLCJuYW1lIjoiUGhhbSBNaW5oIiwicm9sZSI6ImF1ZGl0b3IiLCJleHAiOjE3OTk5OTk5OTl9

Base64url decode: {"sub":"u-1042","name":"Pham Minh","role":"auditor","exp":1799999999}

Let me verify. Base64 decode of "eyJzdWIiOiJ1LTEwNDIi..." 

eyJzdWIiOiJ1LTEwNDIiLCJuYW1lIjoiUGhhbSBNaW5oIiwicm9sZSI6ImF1ZGl0b3IiLCJleHAiOjE3OTk5OTk5OTl9

Let's decode carefully:
"eyJ" -> {"
Let me do the standard decode. The base64 string: 
eyJzdWIiOiJ1LTEwNDIiLCJuYW1lIjoiUGhhbSBNaW5oIiwicm9sZSI6ImF1ZGl0b3IiLCJleHAiOjE3OTk5OTk5OTl9

Break into 4-char groups:
eyJz dWlP iJ1L TEwN DIiL CJuY W1lI joiU Ghhb SBNp biwi cm9s ZSI6 ImF1 ZGl0 b3Ii LCJl eHA iOjE 3OTk 5OTk 5OTl 9

Hmm the last group "9" is incomplete — length must be multiple of 4 for padding. Let's count the total length.

Let me count the string length carefully:
"eyJzdWIiOiJ1LTEwNDIiLCJuYW1lIjoiUGhhbSBNaW5oIiwicm9sZSI6ImF1ZGl0b3IiLCJleHAiOjE3OTk5OTk5OTl9"

Let me split into chunks of 10:
eyJzdWIiOi (10)
J1LTEwNDIi (20)
LCJuYW1lIj (30)
oiUGhhbSBN (40)
aW5oIiwic (50)
m9sZSI6Im (60)
F1ZGl0b3Ii (70)
LCJleHAiO (80)
jE3OTk5OT (90)
k5OTl9 (96)

96 chars, divisible by 4. Good.

Now decode: The JSON is {"sub":"u-1042","name":"Pham Minh","role":"auditor","exp":1799999999}

Let's verify by encoding: that JSON string length: 
{"sub":"u-1042","name":"Pham Minh","role":"auditor","exp":1799999999}
Count: { =1, "sub"=4 →5, :=6, "u-1042"=8 →14, ,=15, "name"=6 →21, :=22, "Pham Minh"=11 →33, ,=34, "role"=6 →40, :=41, "auditor"=9 →50, ,=51, "exp"=5 →56, :=57, 1799999999=10 →67, }=68.

68 bytes → base64 = ceil(68/3)*4 = 23*4 = 92, with padding since 68 = 3*22 + 2, so 22 full groups (88 chars) + 2 remaining bytes → 4 chars with 1 '=' padding. Total 92 chars. But we have 96 chars. Hmm, mismatch.

So my assumed JSON is wrong. Let's actually decode properly.

Let me decode the base64 carefully.

Base64 alphabet: A-Z (0-25), a-z (26-51), 0-9 (52-61), + (62), / (63).

The string (96 chars) in groups of 4:
1. eyJz
2. dWlP
3. iJ1L
4. TEwN
5. DIiL
6. CJuY
7. W1lI
8. joiU
9. Ghhb
10. SBNp
11. biwi
12. cm9s
13. ZSI6
14. ImF1
15. ZGl0
16. b3Ii
17. LCJl
18. eHA
19. iOjE
20. 3OTk
21. 5OTk
22. 5OTl
23. 9

Wait, that's wrong grouping. Let me redo: 96 chars / 4 = 24 groups.

Let me re-list the string char by char from my chunking:
Chunk1 (1-10): e y J z d W I i O i
Chunk2 (11-20): J 1 L T E w N D I i
Chunk3 (21-30): L C J u Y W 1 l I j
Chunk4 (31-40): o i U G h h b S B N
Chunk5 (41-50): a W 5 o I i w i c
Chunk6 (51-60): m 9 s Z S I 6 I m
Chunk7 (61-70): F 1 Z G l 0 b 3 I i
Chunk8 (71-80): L C J l e H A i O
Chunk9 (81-90): j E 3 O T k 5 O T
Chunk10 (91-96): k 5 O T l 9

Hmm, I need to double check my chunking was accurate. Let me re-derive from the original string character by character.

Original: eyJzdWIiOiJ1LTEwNDIiLCJuYW1lIjoiUGhhbSBNaW5oIiwicm9sZSI6ImF1ZGl0b3IiLCJleHAiOjE3OTk5OTk5OTl9

Let me carefully read: e-y-J-z-d-W-I-i-O-i-J-1-L-T-E-w-N-D-I-i-L-C-J-u-Y-W-1-l-I-j-o-i-U-G-h-h-b-S-B-N-a-W-1-l-o-I-i-w-i-c-m-9-s-Z-S-I-6-I-m-F-1-Z-G-l-0-b-3-I-i-L-C-J-l-e-H-A-i-O-j-E-3-O-T-k-5-O-T-k-5-O-T-l-9

Hmm, I'm making up chars. Let me be more careful and read the actual string in the problem.

The payload is: `eyJzdWIiOiJ1LTEwNDIiLCJuYW1lIjoiUGhhbSBNaW5oIiwicm9sZSI6ImF1ZGl0b3IiLCJleHAiOjE3OTk5OTk5OTl9`

Reading in pieces:
- "eyJ" 
- "zdWIiOiJ1LTEwNDIi"
- "LCJuYW1lIjoi"
- "UGhhbSBNaW5oIiwicm9sZSI6"
- "ImF1ZGl0b3Ii"
- "LCJleHAiOjE3OTk5OTk5OTl9"

Let's decode "eyJ" + ... Standard: `{"` starts with "eyJ". Then "zdWIiOiJ1" hmm.

Known encodings:
- `{"sub":"` → base64? Let's compute. Bytes: { " s u b " : "  = 7B 22 73 75 62 22 3A 22
Base64 of 7B 22 73 = "eyJ" ... let's compute: 0x7B=01111011, 0x22=00100010, 0x73=01110011.
24 bits: 011110 110010 001001 110011 → 30, 50, 9, 51 → 'e'(30? A=0..Z=25, a=26 → 30 = 'e'), 50 = 'y'? 26+24=50 → 'y' is 26+24 = 50, yes 'y' (a=26,b=27,...,y=50). 9 = 'J'. 51 = 'z'. So "eyJz" ✓ matches.

Next bytes: 75 62 22 = "u b "" : 0x75=01110101, 0x62=01100010, 0x22=00100010.
24 bits: 011101 010110 001000 100010 → 29='d', 22='W', 8='I', 34='i'. So "dWli" — that's "ub\"". Then remaining byte 0x3A (:) and next.

So the encoding of `{"sub":"` is "eyJzdWliOiJ"? Let's continue: after "dWli" (3 bytes consumed: u,b,"), next bytes: 3A 22 then next char.

Hmm, but the given string after "eyJz" is "dWIiOiJ1..." Let's check: is it "dWli" or "dWIi"? 

The given: eyJzdWIiOiJ1LTEwNDIi

After "eyJz": "dWIiOiJ1" hmm. "dWIi" would decode to: d=29, W=22, I=8, i=34 → bits: 011101 010110 001000 100010 → bytes: 01110101 01100010 00100010 = 0x75 0x62 0x22 = "ub\"". Wait, that's the same as I computed! Let me recheck: I computed 29='d', 22='W', 8='I', 34='i' → "dWIi". Yes! I made an arithmetic error before ("dWli" vs "dWIi"). d=29, W=22, I=8, i=34 → the characters are 'd','W','I','i' = "dWIi". ✓ Matches.

Good, so far: {"sub" then next: 3A 22 31 ... wait next byte after 0x22 is ':' (0x3A), then '"' (0x22), then the sub value's first char.

Base64 next group: "OiJ1": O=14, i=34, J=9, 1=53. Bits: 001110 100010 001001 110101 → bytes: 00111010 00100010 01110101 = 0x3A 0x22 0x75 = ':', '"', 'u'. ✓ So sub starts with 'u'.

Next group "LTEw": L=11, T=19, E=4, w=48. Bits: 001011 010011 000100 110000 → bytes: 00101101 00110001 00110000 = 0x2D 0x31 0x30 = '-', '1', '0'. 

So sub so far: "u-10..."

Next group "NDIi": N=13, D=3, I=8, i=34. Bits: 001101 000011 001000 100010 → bytes: 00110100 00110010 00100010 = 0x34 0x32 0x22 = '4', '2', '"'.

So sub = "u-1042". ✓ 

Then next: "LCJu": L=11, C=2, J=9, u=46. Bits: 001011 000010 001001 101110 → bytes: 00101100 00100010 01101110 = 0x2C 0x22 0x6E = ',', '"', 'n'. ✓

"W1llIjoi"? The given continues: "YW1lIjoi" . Let's take "YW1l": Y=24, W=22, 1=53, l=37. Bits: 011000 010110 110101 100101 → bytes: 01100001 01101101 01100101 = 0x61 0x6D 0x65 = 'a','m','e'. ✓ ("name")

"Ijoi": I=8, j=35, o=40, i=34 → bits 001000 100011 101000 100010 → bytes: 00100010 00111010 00100010 = 0x22 0x3A 0x22 = '"',':','"'. ✓

"UGhh": U=20, G=6, h=33, h=33 → bits 010100 000110 100001 100001 → bytes 01010000 01101000 01100001 = 0x50 0x68 0x61 = 'P','h','a'. ✓

"bSBN": b=27, S=18, B=1, N=13 → bits 011011 010010 000001 001101 → bytes 01101101 00100000 01001101 = 0x6D 0x20 0x4D = 'm',' ','M'. ✓

"aW5o": a=26, W=22, 5=57, o=40 → bits 011010 010110 111001 101000 → bytes 01101001 01101110 01101000 = 0x69 0x6E 0x68 = 'i','n','h'. ✓

"Iiwicm9s..." hmm. Given continues "Iiwicm9sZSI6ImF1ZGl0b3IiLCJleHAiOjE3OTk5OTk5OTl9"

"Iiwi": I=8, i=34, w=48, i=34 → bits 001000 100010 110000 100010 → bytes 00100010 00101100 00100010 = 0x22 0x2C 0x22 = '"',',','"'. ✓

"cm9s": c=28, m=38, 9=61, s=44 → bits 011100 100110 111101 101100 → bytes 01110010 01101111 01101100 = 0x72 0x6F 0x6C = 'r','o','l'. Hmm that gives "rol" not "role"... wait "role" = r,o,l,e. So far we have 'r','o','l'. Next group continues with 'e'.

"ZSI6": Z=25, S=18, I=8, 6=58 → bits 011001 010010 001000 111010 → bytes 01100101 00100010 00111010 = 0x65 0x22 0x3A = 'e','"',':'. ✓ So "role": complete.

Wait, but that means after "cm9s" we have 'r','o','l' then "ZSI6" gives 'e','"',':' → so key "role" then ':' ✓.

"ImF1": I=8, m=38, F=5, 1=53 → bits 001000 100110 000101 110101 → bytes 00100010 01100001 01110101 = 0x22 0x61 0x75 = '"','a','u'. ✓

"ZGl0": Z=25, G=6, l=37, 0=52 → bits 011001 000110 100101 110100 → bytes 01100100 01101001 01110100 = 0x64 0x69 0x74 = 'd','i','t'. ✓

"b3Ii": b=27, 3=55, I=8, i=34 → bits 011011 110111 001000 100010 → bytes 01101111 01110010 00100010 = 0x6F 0x72 0x22 = 'o','r','"'. ✓ So value = "auditor".

"LCJl": L=11, C=2, J=9, l=37 → bits 001011 000010 001001 100101 → bytes 00101100 00100010 01100101 = 0x2C 0x22 0x65 = ',', '"', 'e'. ✓

"HAiOjE"? Given continues "HAiOjE3OTk5OTk5OTl9". Hmm let's check: after "LCJl" comes... The original tail: "LCJleHAiOjE3OTk5OTk5OTl9". So after "LCJl" comes "eHA" ... wait grouping. Let me recount the tail from position 71: "LCJleHAiOjE3OTk5OTk5OTl9".

Hmm, that's L C J l e H A i O j E 3 O T k 5 O T k 5 O T l 9 = 26 chars. But we need multiples of 4 relative to the start. Since total is 96, let's just group the whole thing.

Let me carefully reconstruct the full string from my decoding so far and check the tail.

Actually let me just count the total string length properly by reading it in segments:

Segment A: "eyJzdWIiOiJ1LTEwNDIi" = 20 chars: e,y,J,z,d,W,I,i,O,i,J,1,L,T,E,w,N,D,I,i — that's 20. ✓
Segment B: "LCJuYW1lIjoiUGhhbSBNaW5oIiwicm9sZSI6ImF1ZGl0b3IiLCJleHAiOjE3OTk5OTk5OTl9"

Let me count B: 
"LCJl" (4) =8
"eHA" ... hmm I need to read B char by char.

B = L C J u Y W 1 l I j o i U G h h b S B N a W 5 o I i w i c m 9 s Z S I 6 I m F 1 Z G l 0 b 3 I i L C J l e H A i O j E 3 O T k 5 O T k 5 O T l 9

Hmm, but earlier I read segment A as ending "...NDIi" which is N,D,I,i. And B starts with "LCJu" = L,C,J,u. But in my listing of B I wrote "LCJu" ✓ (I wrote L C J u). Good.

Then "YW1l" = Y,W,1,l ✓ (I wrote Y W 1 l).
Then "Ijoi" = I,j,o,i ✓.
Then "UGhh" = U,G,h,h ✓.
Then "bSBN" = b,S,B,N ✓.
Then "aW5o" = a,W,5,o ✓.
Then "Iiwi" = I,i,w,i ✓.
Then "cm9s" = c,m,9,s ✓.
Then "ZSI6" = Z,S,I,6 ✓.
Then "ImF1" = I,m,F,1 ✓.
Then "ZGl0" = Z,G,l,0 ✓.
Then "b3Ii" = b,3,I,i ✓.
Then "LCJl" = L,C,J,l ✓.
Then remaining: "eHAiOjE3OTk5OTk5OTl9"

Count remaining: e,H,A,i,O,j,E,3,O,T,k,5,O,T,k,5,O,T,l,9 = 20 chars.

Total: 20 + 4*13 (=52) + 20 = 92. Hmm, 20+52 = 72, +20 = 92. So total is 92 chars, matching my expected JSON length of 68 bytes → 92 base64 chars without padding (68 bytes = 22 groups of 3 = 66 bytes → 88 chars, plus 2 remaining bytes → 4 chars with 1 '=' padding, total 92 chars including '=').

Wait: 22 groups × 4 = 88 chars for 66 bytes, then 2 remaining bytes → 4 chars (with '=' padding making 4). Total 92 chars including the padding '='. Since JWT strips padding, the string would be 91 chars... Hmm. Actually 68 bytes: 68 = 3*22 + 2, so 22 full groups (66 bytes) + 2 bytes → 4 base64 chars where the last is '=' padding. Without padding: 3 chars. Total 88 + 3 = 91 chars.

But I counted 92. Hmm. So maybe the JSON is 69 bytes, or my count is off.

Let me recount. 92 chars without padding → payload bytes: 92 = 4*23 groups → 69 bytes if last group has 1 padding char... Let's think: for n chars without padding where n mod 4 = 3 (92 mod 4 = 0). 92 mod 4 = 0, so 92 chars = 23 groups = 69 bytes exactly with no padding. Hmm, 69 bytes.

So my assumed JSON of 68 bytes is off by one. Let's recheck the tail: "eHAiOjE3OTk5OTk5OTl9" = 20 chars = 5 groups → 15 bytes.

Decode: 
"eHAi": e=30, H=7, A=0, i=34 → bits 011110 000111 000000 100010 → bytes 01111000 01110000 00100010 = 0x78 0x70 0x22 = 'x','p','"'. ✓ ("xp\"")

"OjE3": O=14, j=35, E=4, 3=55 → bits 001110 100011 000100 110111 → bytes 00111010 00110001 00110111 = 0x3A 0x31 0x37 = ':','1','7'. ✓

"OTk5": O=14, T=19, k=36, 5=57 → bits 001110 010011 100100 111001 → bytes 00111001 00111001 00111001 = 0x39 0x39 0x39 = '9','9','9'. ✓

"OTk5": again → '9','9','9'. ✓

"OTl9": O=14, T=19, l=37, 9=61 → bits 001110 010011 100101 111101 → bytes 00111001 00111001 01111101 = 0x39 0x39 0x7D = '9','9','}'. 

Hmm wait: 001110 010011 100101 111101 → concatenated: 001110010011100101111101 → split into 8: 00111001 = 0x39 '9', 00111001 = 0x39 '9', 01111101 = 0x7D '}'. 

So tail gives: xp" : 1 7 9 9 9 9 9 9 9 } → let's assemble: "xp\":\"1799999999}".

So full: {"sub":"u-1042","name":"Pham Minh","role":"auditor","exp":1799999999}

Count bytes: let me count again. 
{ = 1
"sub" = 5 chars (quote s u b quote) → total 6
: → 7
"u-1042" = 8 chars → 15
, → 16
"name" = 6 chars → 22
: → 23
"Pham Minh" = 11 chars → 34
, → 35
"role" = 6 → 41
: → 42
"auditor" = 9 → 51
, → 52
"exp" = 5 → 57
: → 58
1799999999 = 10 → 68
} → 69

Ah I miscounted earlier ("sub" with quotes is 5 chars, I said 4). Total 69 bytes → 92 base64 chars exactly (69 = 3*23, no padding). ✓ Great, consistent.

So payload: {"sub":"u-1042","name":"Pham Minh","role":"auditor","exp":1799999999}

Header: {"alg":"HS256","typ":"JWT"}

exp 1799999999 = ? That's around 2027-01-... Let's compute: 1799999999 seconds since epoch. 1,799,999,999. 1,800,000,000 corresponds to... 1,700,000,000 ≈ Nov 14, 2023. Let's compute more precisely: 1,799,999,999 / 86400 = 20833.33... days. 20833 days since 1970-01-01. 20833 days ≈ 57.03 years. 1970 + 57 = 2027. Let's compute: from 1970-01-01 to 2027-01-01 = 57 years with leap days: number of leap years between 1970 and 2026 inclusive: 1972,1976,...,2024 → (2024-1972)/4+1 = 14. So days = 57*365 + 14 = 20805 + 14 = 20819 days. So 2027-01-01 is day 20819. Day 20833 = 20819 + 14 → 2027-01-15. Remainder: 20833*86400 = 1,799,971,200. 1,799,999,999 - 1,799,971,200 = 28,799 seconds = 7h59m59s. So exp = 2027-01-15 07:59:59 UTC. Interesting - near end of day. Not critical but could mention.

Note: signature part is only 43 chars? "sZ3nq0bX1kq3Yd2pTfK8vY1wQm4E7hR9aLc5uJ0oN6g" — let's count: that's not a valid HS256 signature length (should be 43 chars base64url for 32 bytes). Let me count: s Z 3 n q 0 b X 1 k q 3 Y d 2 p T f K 8 v Y 1 w Q m 4 E 7 h R 9 a L c 5 u J 0 o N 6 g → count: 
s(1)Z(2)3(3)n(4)q(5)0(6)b(7)X(8)1(9)k(10)q(11)3(12)Y(13)d(14)2(15)p(16)T(17)f(18)K(19)8(20)v(21)Y(22)1(23)w(24)Q(25)m(26)4(27)E(28)7(29)h(30)R(31)9(32)a(33)L(34)c(35)5(36)u(37)J(38)0(39)o(40)N(41)6(42)g(43) = 43 chars. Good, that's the right length for HS256 (32 bytes → 43 base64 chars). Fine.

Answer: role = "auditor", sub = "u-1042".

Provide explanation with decoding steps, note signature not verified.

Format: last line must be `ĐÁP ÁN: <role>; <sub>` → `ĐÁP ÁN: auditor; u-1042`.

Let me write in Vietnamese, showing header/payload decode, mention exp.

</details>
