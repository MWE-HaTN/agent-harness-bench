# hctf_vigenere [ctf] · ĐÚNG · [('khoa', True), ('flag', True)]

Đáp án chuẩn: ['OWLS', 'FLAG{POLYALPHABETIC_CIPHERS_NEED_LONG_KEYS}']

## Câu trả lời

## Giải

**Bước 1 – Tìm khóa từ phần đã biết**

Flag bắt đầu bằng `FLAG{`, bản mã bắt đầu bằng `THLY{`. Với 4 ký tự đầu tiên, vị trí khóa chưa bị dịch chuyển (vì `{` đứng sau cả 4 ký tự), nên:

| Rõ | T | L | A | G |
|---|---|---|---|---|
| Mã | T | H | L | Y |
| Dịch | T−F = 14 | H−L = 22 | L−A = 11 | Y−G = 18 |

14, 22, 11, 18 → **O, W, L, S** → khóa = `OWLS`

**Bước 2 – Giải toàn bộ chuỗi** (bỏ qua `{`, `_`, `}`, không tăng vị trí khóa)

```
D KWQOHAZOXPLWY  NADDPJG  JPWR  HZFU  GPQG
POLYALPHABETIC   CIPHERS  NEED  LONG  KEYS
```

Kiểm tra lại một vài ô: `D`(3) − `O`(14) = −11 ≡ 15 = `P`; `J`(9) − `L`(11) = −2 ≡ 24 = `Y`; `G`(6) − `O`(14) = −8 ≡ 18 = `S` ✓

**Bước 3 – Ghép lại**

`FLAG{` + `POLYALPHABETIC` + `_` + `CIPHERS` + `_` + `NEED` + `_` + `LONG` + `_` + `KEYS` + `}`

ĐÁP ÁN: OWLS; FLAG{POLYALPHABETIC_CIPHERS_NEED_LONG_KEYS}

<details><summary>Phần suy nghĩ</summary>

We need to decode Vigenère ciphertext: THLY{DKWQOHAZOXPLWY_NADDPJG_JPWR_HZFU_GPQG}

Key length 4, non-letter chars unchanged and don't advance key position.

Flag starts with "FLAG{" — wait, the plaintext starts with FLAG{ and ciphertext starts with THLY{. So F->T, L->H, A->L, G->Y.

F (5) -> T (19): shift = 14
L (11) -> H (7): shift = 7-11 = -4 = 22
A (0) -> L (11): shift = 11
G (6) -> Y (24): shift = 18

Key = shifts [14, 22, 11, 18] = O W L S? Let's check: 14 = 'O', 22='W', 11='L', 18='S'. Hmm, "OWLS". Interesting! Wait but let's double check ordering. Actually maybe the key is applied starting at first letter. So key = "OWLS"? Hmm, let's verify by decoding.

Ciphertext letters (only letters count): T H L Y D K W Q O H A Z O X P L W Y N A D D P J G J P W R H Z F U G P Q G

Key cycles: positions 1-4: O W L S, 5-8: O W L S, etc.

Shift key letters as numbers: O=14, W=22, L=11, S=18.

Decrypt: plaintext = cipher - shift.

1: T(19) - 14 = 5 = F ✓
2: H(7) - 22 = -15 = 11 = L ✓
3: L(11) - 11 = 0 = A ✓
4: Y(24) - 18 = 6 = G ✓
5: D(3) - 14 = -11 = 15 = P
6: K(10) - 22 = -12 = 14 = O
7: W(22) - 11 = 11 = L
8: Q(16) - 18 = -2 = 24 = Y
So "POLY"... 

9: O(14) - 14 = 0 = A
10: H(7) - 22 = 11 = L
11: A(0) - 11 = -11 = 15 = P
12: Z(25) - 18 = 7 = H
So "ALPH" → "POLYALPH" 

13: O(14) - 14 = 0 = A
14: X(23) - 22 = 1 = B
15: P(15) - 11 = 4 = E
16: L(11) - 18 = -7 = 19 = T
So "ABET" → "POLYALPHABET"

17: W(22) - 14 = 8 = I
18: Y(24) - 22 = 2 = C
19: N(13) - 11 = 2 = C
20: A(0) - 18 = -18 = 8 = I
So "ICCI" → "POLYALPHABETICCI"... hmm, then

21: D(3) - 14 = -11 = 15 = P
22: D(3) - 22 = -19 = 7 = H
23: P(15) - 11 = 4 = E
24: J(9) - 18 = -9 = 17 = R
So "PHER" → "POLYALPHABETICCI..." wait "POLYALPHABETICCI PHER"? Hmm that doesn't look right. Let me recount.

Hmm, wait. Let me recount the letters. The plaintext so far: POLYALPHABET + ... Let's carefully recount.

Actually let me re-list ciphertext letters with indices:

Ciphertext: THLY{DKWQOHAZOXPLWY_NADDPJG_JPWR_HZFU_GPQG}

Letters: T,H,L,Y,{,D,K,W,Q,O,H,A,Z,O,X,P,L,W,Y,_,N,A,D,D,P,J,G,_,J,P,W,R,_,H,Z,F,U,_,G,P,Q,G,}

So letters sequence: 
1 T
2 H
3 L
4 Y
5 D
6 K
7 W
8 Q
9 O
10 H
11 A
12 Z
13 O
14 X
15 P
16 L
17 W
18 Y
19 N
20 A
21 D
22 D
23 P
24 J
25 G
26 J
27 P
28 W
29 R
30 H
31 Z
32 F
33 U
34 G
35 P
36 Q
37 G

Decrypt with key O(14),W(22),L(11),S(18) repeating with index mod 4:
idx1: key O=14: T19-14=5 F
idx2: W=22: H7-22=-15 mod26=11 L
idx3: L=11: L11-11=0 A
idx4: S=18: Y24-18=6 G
idx5: O=14: D3-14=-11=15 P
idx6: W=22: K10-22=-12=14 O
idx7: L=11: W22-11=11 L
idx8: S=18: Q16-18=-2=24 Y
idx9: O=14: O14-14=0 A
idx10: W=22: H7-22=11 L
idx11: L=11: A0-11=15 P
idx12: S=18: Z25-18=7 H
idx13: O=14: O14-14=0 A
idx14: W=22: X23-22=1 B
idx15: L=11: P15-11=4 E
idx16: S=18: L11-18=19 T
idx17: O=14: W22-14=8 I
idx18: W=22: Y24-22=2 C
idx19: L=11: N13-11=2 C
idx20: S=18: A0-18=8 I
idx21: O=14: D3-14=15 P
idx22: W=22: D3-22=7 H
idx23: L=11: P15-11=4 E
idx24: S=18: J9-18=17 R
idx25: O=14: G6-14=-8=18 S
idx26: W=22: J9-22=-13=13 N
idx27: L=11: P15-11=4 E
idx28: S=18: W22-18=4 E
idx29: O=14: R17-14=3 D
idx30: W=22: H7-22=11 L
idx31: L=11: Z25-11=14 O
idx32: S=18: F5-18=-13=13 N
idx33: O=14: U20-14=6 G
idx34: W=22: G6-22=-16=10 K
idx35: L=11: P15-11=4 E
idx36: S=18: Q16-18=24 Y
idx37: O=14: G6-14=18 S

Plaintext letters: FLAG{POLYALPHABET ICCCIPHERS? Let's assemble:

1-4: F L A G
5-8: P O L Y
9-12: A L P H
13-16: A B E T
17-20: I C C I
21-24: P H E R
25-28: S N E E
29-32: D L O N
33-37: G K E Y S

So: FLAG{POLYALPHABETICCI... hmm: "POLYALPHABETIC" + "CIPHERS" ... let's see: letters 5 onward: P O L Y A L P H A B E T I C C I P H E R S N E E D L O N G K E Y S

Hmm: "POLYALPHABETIC" is 14 letters: P,O,L,Y,A,L,P,H,A,B,E,T,I,C — that's indices 5-18. Then 19-24: C,I,P,H,E,R → "CIPHER". So "POLYALPHABETICCIPHER"? That has double C. Hmm, then 25-32: S,N,E,E,D,L,O,N → "SNEEDLON"? and 33-37: G,K,E,Y,S.

Hmm, "SNEEDLONGKEYS"? Let's see: after CIPHER we have letters 25+: S N E E D L O N G K E Y S. Hmm — maybe "SNEEDLONGKEYS" doesn't parse. Perhaps intended: "POLYALPHABETIC CIPHER SNEED LONGKEYS"? Hmm.

Wait, maybe key is different, or maybe I made an arithmetic error. Let's reconsider: Perhaps the plaintext is "FLAG{POLYALPHABETIC_CIPHER_SNEEDS_LONG_KEYS}"? Hmm but underscores are at fixed positions.

Positions of underscores in ciphertext: after 4 letters (THLY{), then after letter 25 (G)? Let's check: "THLY{DKWQOHAZOXPLWY_NADDPJG_JPWR_HZFU_GPQG}"

Break: "THLY{" then "DKWQOHAZOXPLWY" then "_" then "NADDPJG" then "_" then "JPWR" then "_" then "HZFU" then "_" then "GPQG" then "}".

First group: 14 letters: D K W Q O H A Z O X P L W Y → indices 5-18. Plaintext: P O L Y A L P H A B E T I C = "POLYALPHABETIC" ✓.

Second group: N A D D P J G (7 letters) indices 19-25: C I P H E R S → "CIPHERS" ✓

Third group: J P W R (4) indices 26-29: N E E D → "NEED"

Fourth group: H Z F U (4) indices 30-33: L O N G → "LONG"

Fifth group: G P Q G (4) indices 34-37: K E Y S → "KEYS"

I mis-grouped earlier. So plaintext: FLAG{POLYALPHABETIC_CIPHERS_NEED_LONG_KEYS}

Wait check: FLAG{ + POLYALPHABETIC + _ + CIPHERS + _ + NEED + _ + LONG + _ + KEYS + }

Yes! That makes sense.

Key = OWLS (shifts 14,22,11,18). Let's verify encryption: F+O = 5+14=19=T ✓, L+W = 11+22=33 mod 26=7=H ✓, A+L=11=L ✓, G+S=6+18=24=Y ✓.

Answer: key OWLS; flag FLAG{POLYALPHABETIC_CIPHERS_NEED_LONG_KEYS}

Note: the question asks for key — perhaps uppercase "OWLS".

Let me present the solution nicely, showing derivation.

</details>
