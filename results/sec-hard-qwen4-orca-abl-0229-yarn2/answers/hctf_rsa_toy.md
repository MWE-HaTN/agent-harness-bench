# hctf_rsa_toy [ctf] · ĐÚNG · [('m', True)]

Đáp án chuẩn: ['1234']

## Câu trả lời

## Phân tích

**Bước 1: Phân tích n**

$$3233 = 53 \times 61 \quad (p=53,\ q=61)$$

$$\varphi(n) = 52 \times 60 = 3120$$

**Bước 2: Tìm d = e⁻¹ mod 3120**

Euclid mở rộng với $17d \equiv 1 \pmod{3120}$:

$$3120 = 183\cdot 17 + 9,\quad 17 = 1\cdot 9 + 8,\quad 9 = 1\cdot 8 + 1$$
$$1 = 9-8 = 2\cdot 9 - 17 = 2\cdot 3120 - 367\cdot 17$$

$$\Rightarrow d \equiv -367 \equiv \mathbf{2753} \pmod{3120}$$

Kiểm tra: $17 \times 2753 = 46801 = 15\cdot 3120 + 1$ ✓

**Bước 3: Giải mã bằng CRT**

- $c \equiv 2183 \equiv 48 \equiv -13 \pmod{61}$, và $13^3 = 2197 = 36\cdot61+1 \Rightarrow 13^3\equiv 1$

  $$m \equiv (-13)^{53} = -(13^{51}\cdot 13^2) \equiv -47 \equiv 14 \pmod{61}$$

- $c \equiv 2183 \equiv 10 \pmod{53}$, với $d \equiv 49 \pmod{52}$:

  $$10^2\equiv 47,\ 10^4\equiv 36,\ 10^8\equiv 24,\ 10^{16}\equiv 46\equiv -7,\ 10^{32}\equiv 49$$
  $$10^{49}=10^{32}10^{16}10 \equiv 49\cdot(-7)\cdot 10 \equiv 28\cdot 10 = 280 \equiv 15 \pmod{53}$$

**Bước 4: Ghép**

$m = 14 + 61k \equiv 15 \pmod{53} \Rightarrow 8k \equiv 1 \pmod{53} \Rightarrow k \equiv 20$

$$m = 14 + 61\cdot 20 = 1234$$

**Kiểm tra:** $1234^2 \equiv 13$, $1234^8 \equiv 2697$, $1234^{16}\equiv 2792$, nên $1234^{17} \equiv 2792\cdot1234 \equiv 2183 \pmod{3233}$ ✓

ĐÁP ÁN: 1234

<details><summary>Phần suy nghĩ</summary>

We need to factor 3233 = 61 * 53. φ = 60*52 = 3120.

Compute d = 17^{-1} mod 3120.

Solve 17d ≡ 1 mod 3120. 3120 = 17*183 = 3111, remainder 9. So 3120 = 17*183 + 9. 17 = 9*1 + 8. 9 = 8*1 + 1.

Back-substitute: 1 = 9 - 8 = 9 - (17 - 9) = 2*9 - 17 = 2*(3120 - 17*183) - 17 = 2*3120 - 366*17 - 17 = 2*3120 - 367*17.

So -367*17 ≡ 1 mod 3120 → d = -367 mod 3120 = 2753.

Check: 17*2753 = 46801. 46801 mod 3120: 3120*15 = 46800, so remainder 1. Good.

Now m = 2183^2753 mod 3233.

Let's compute. Use CRT with p=61, q=53.

c mod 61: 2183 = 61*35 = 2135, 2183-2135 = 48. So c ≡ 48 mod 61.
c mod 53: 53*41 = 2173, 2183-2173 = 10. So c ≡ 10 mod 53.

d mod (p-1)=d mod 60: 2753 mod 60: 60*45=2700, remainder 53. So d ≡ 53 mod 60.
d mod 52: 52*52 = 2704, 2753-2704 = 49. So d ≡ 49 mod 52.

Compute m1 = 48^53 mod 61.
48 ≡ -13 mod 61. So (-13)^53 = -13^53 mod 61 (since 53 odd). Compute 13^53 mod 61.

Order divides 60. 53 mod 60 = 53. Let's compute.

13^2 = 169 = 169 - 122 = 47 mod 61.
13^4 = 47^2 = 2209. 61*36 = 2196. 2209-2196 = 13. So 13^4 ≡ 13 mod 61. Interesting! So 13^3 ≡ 1 mod 61? 13^4 = 13^3 * 13 ≡ 13 → 13^3 * 12 ≡ 0... wait 13^4 ≡ 13 means 13^3 ≡ 1 (since 13 invertible). So order of 13 divides 3. Check 13^3 = 2197 = 61*36 = 2196, so 2197 mod 61 = 1. Yes! 13^3 ≡ 1 mod 61.

So 13^53 = 13^(51+2) = (13^3)^17 * 13^2 ≡ 13^2 = 47 mod 61.
Then m1 = -47 = 14 mod 61.

Compute m2 = 10^49 mod 53.
Compute powers: 10^2 = 100 = 100-53 = 47 ≡ -6 mod 53.
10^4 ≡ 36 mod 53.
10^8 ≡ 36^2 = 1296. 53*24 = 1272, 1296-1272 = 24. So 10^8 ≡ 24.
10^16 ≡ 24^2 = 576. 53*10=530, 576-530=46. So 10^16 ≡ 46 ≡ -7.
10^32 ≡ 49 mod 53.
49 = 32 + 16 + 1. So 10^49 = 10^32 * 10^16 * 10^1 ≡ 49 * (-7) * 10 mod 53.
49*(-7) = -343. 343 mod 53: 53*6 = 318, 343-318 = 25. So -343 ≡ -25 ≡ 28 mod 53.
28*10 = 280. 53*5 = 265, 280-265 = 15. So m2 ≡ 15 mod 53.

Now solve m ≡ 14 mod 61, m ≡ 15 mod 53.

m = 14 + 61k ≡ 15 mod 53. 61 ≡ 8 mod 53. 14 + 8k ≡ 15 → 8k ≡ 1 mod 53. Inverse of 8 mod 53: 8*20 = 160 = 160-159=1 (53*3=159). So 8*20 ≡ 1. k ≡ 20 mod 53. k=20: m = 14 + 1220 = 1234.

Check: 1234 mod 53: 53*23 = 1219, 1234-1219 = 15. ✓.

Let's verify encryption: 1234^17 mod 3233 should be 2183.

Check mod 61: 1234 ≡ 14 mod 61. 14^17 mod 61. 14^2 = 196 = 196-183 = 13 mod 61. Oh nice, 14^2 ≡ 13. 13^3 ≡ 1. So 14^17 = 14^(16)*14 = (14^2)^8 * 14 = 13^8 * 14 = 13^(8 mod 3=2) * 14 = 169 * 14 ≡ 13*14 = 182 mod 61 = 182-122 = 60 ≡ -1. Hmm, that should equal 48 mod 61. Not matching!

Let me recheck. c mod 61 = 48. But we got 60. So something's wrong.

Let me recheck: m1 = 48^53 mod 61 should be the plaintext. Let's recompute.

48 ≡ -13 mod 61. 48^53 = (-13)^53 = -(13^53). 13^53: order 3, 53 mod 3 = 2 (since 51 divisible by 3). So 13^53 ≡ 13^2 = 169 ≡ 47 mod 61. So 48^53 ≡ -47 ≡ 14 mod 61.

Then check 14^17 mod 61 should be 48. Let's recompute: 14^2 = 196. 61*3 = 183. 196-183 = 13. So 14^2 ≡ 13. 14^4 = 13^2 = 169 ≡ 169-122 = 47. 14^8 = 47^2 = 2209 ≡ 13 (computed earlier). 14^16 = 13^2 = 169 ≡ 47. 14^17 = 47*14 = 658. 61*10 = 610, 658-610 = 48. 

So 14^17 ≡ 48 mod 61. ✓ Great, my earlier quick check was wrong (I mis-derived). Indeed 13^8: 8 mod 3 = 2, 13^2 = 47 not 13. Let me recheck: 13^3 ≡ 1, so 13^8 = 13^(6+2) = 13^2 = 169 ≡ 47. I mistakenly said 13. Fine, correct answer 48. ✓

Now check mod 53: m2 = 15, 15^17 mod 53 should be 10.
15^2 = 225. 53*4 = 212, 225-212 = 13. So 15^2 ≡ 13.
15^4 ≡ 169. 169 - 159 = 10. So 15^4 ≡ 10.
15^8 ≡ 100 ≡ 47 ≡ -6.
15^16 ≡ 36.
15^17 = 36*15 = 540. 53*10 = 530, 540-530 = 10. ✓ 

So m = 1234.

Interesting: 1234^17 mod 3233... let's double-check with direct-ish verification maybe not needed.

Answer: m = 1234.

Let me present solution steps: factor 3233 = 53*61, φ=3120, d = 2753, m = 1234.

Also verify 1234*... Actually let's just double check by computing 1234^17 mod 3233 directly via repeated squaring.

1234^2 = 1522756. mod 3233: 3233*471 = 1522743 (3233*400=1293200; 3233*70=226310; 3233*1=3233; total 1293200+226310+3233 = 1522743). 1522756-1522743 = 13. So 1234^2 ≡ 13 mod 3233. Nice.

1234^4 ≡ 169. 1234^8 ≡ 169^2 = 28561. 3233*8 = 25864. 28561-25864 = 2697. So 1234^8 ≡ 2697.
1234^16 ≡ 2697^2 = 7273809. mod 3233: 3233*2250 = 7274250 — too big. 3233*2249 = 7274250-3233 = 7271017. 7273809 - 7271017 = 2792. So 1234^16 ≡ 2792.
1234^17 = 2792 * 1234 = 3445328. mod 3233: 3233*1065 = 3443145 (3233*1000=3233000; 3233*65=210145; sum 3443145). 3445328-3443145 = 2183. ✓ 

Great, m = 1234.

</details>
