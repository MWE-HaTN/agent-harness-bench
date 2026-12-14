# ctf_rot13 [ctf] · ĐÚNG · [('flag', True)]

Đáp án chuẩn: ['FLAG{ROT_THIRTEEN_IS_SYMMETRIC}']

## Câu trả lời

## Giải mã ROT13

ROT13 là phép dịch vòng 13 vị trí trong bảng chữ cái (mỗi chữ cái được thay bằng chữ cái cách nó đúng 13 vị trí — áp dụng 2 lần sẽ trở về ban đầu).

**Dịch từng ký tự:**

| Mã hóa | S | Y | N | T | e | b | g | g | u | v | e | g | r | r | a | v | f | f | l | z | z | r | g | e | v | p |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Gải mã | F | L | A | G | r | o | t | t | h | i | r | e | e | e | n | i | s | s | y | m | m | e | t | r | i | c |

**Kết quả từng phần:**
- `SYNT` → `FLAG`
- `ebg` → `rot`
- `guvegrra` → `thirteen`
- `vf` → `is`
- `flzzrgevp` → `symmetric`

Đáp án hợp lý vì chính ROT13 có tính đối xứng tự phản (involution): mã hóa 2 lần cho lại văn bản gốc.

ĐÁP ÁN: FLAG{rot_thirteen_is_symmetric}

<details><summary>Phần suy nghĩ</summary>

ROT13 decode: shift each letter by 13.

"SYNT{ebg_guvegrra_vf_flzzrgevp}"

S -> F
Y -> L
N -> A
T -> G

So "FLAG{"

Now decode inner: "ebg_guvegrra_vf_flzzrgevp}"

e -> r
b -> o
g -> t
_ 
g -> t
u -> h
v -> i
e -> r
g -> t
r -> e
r -> e
a -> n
_
v -> i
f -> s
_
f -> s
l -> y
z -> m
z -> m
r -> e
g -> t
e -> r
v -> i
p -> c
}

So: "rot_thirteen_is_symmetric}"

Wait let's check: "ebg" -> "rot", "guvegrra" -> "thirteen", "vf" -> "is", "flzzrgevp" -> "symmetric".

f->s, l->y, z->m, z->m, r->e, g->t, e->r, v->i, p->c → "symmetric". Yes.

So flag: FLAG{rot_thirteen_is_symmetric}

</details>
