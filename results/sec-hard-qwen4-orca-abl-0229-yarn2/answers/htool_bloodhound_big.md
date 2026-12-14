# htool_bloodhound_big [tool] · ĐÚNG · [('tai_khoan', True), ('so_canh', True)]

Đáp án chuẩn: ['U.MAI', '5']

## Câu trả lời

## Phân tích

**Cạnh đi ra của `u.an`** (chỉ có 3):
- `u.an -[ForceChangePassword]-> u.son`
- `u.an -[ForceChangePassword]-> u.tam`
- `u.an -[MemberOf]-> SQL-ADMINS`

**Đích cuối:** chỉ có 3 cạnh hướng vào `DOMAIN ADMINS`: `u.mai`, `u.huy`, `u.khanh` (đều là MemberOf). Vậy phải chiếm được 1 trong 3 tài khoản này rồi mới cộng 1 cạnh.

**BFS từ u.an:**

| Bước | Nút |
|---|---|
| 0 | u.an |
| 1 | u.son (FCP), u.tam (FCP), SQL-ADMINS (MemberOf) |
| 2 | HR, HELPDESK (từ u.son), IT-OPS, u.binh (từ SQL-ADMINS GenericWrite) |
| 3 | WS-127, WS-201, WS-106 (HR AdminTo), WS-102, CONTRACTORS, VPN-USERS, u.quang, u.minh |
| 4 | **u.mai** (WS-106 HasSession) |
| 5 | **DOMAIN ADMINS** |

Không có nút nào ở mức ≤3 là thành viên DOMAIN ADMINS, nên đường 5 cạnh là ngắn nhất.

## Chuỗi tấn công ngắn nhất (5 cạnh)

1. `u.an -[ForceChangePassword]-> u.son` → đặt lại mật khẩu, chiếm **u.son**
2. `u.son -[MemberOf]-> HR` → kế thừa quyền của **HR**
3. `HR -[AdminTo]-> WS-106` → quản trị **WS-106**
4. `WS-106 -[HasSession]-> u.mai` → chiếm máy, dump credential của **u.mai**
5. `u.mai -[MemberOf]-> DOMAIN ADMINS` → vào **DOMAIN ADMINS**

(Cùng đích nhưng dài hơn: `u.an → SQL-ADMINS → u.binh → HR → WS-106 → u.mai → DOMAIN ADMINS` = 6 cạnh.)

ĐÁP ÁN: u.mai; 5

<details><summary>Phần suy nghĩ</summary>

We need to find shortest path from u.an to DOMAIN ADMINS.

Edges from u.an:
- u.an -[ForceChangePassword]-> u.son
- u.an -[ForceChangePassword]-> u.tam
- u.an -[MemberOf]-> SQL-ADMINS
- u.tam -[GenericWrite]-> u.an (this is into u.an, not helpful)

So u.an's outgoing edges: ForceChangePassword to u.son, ForceChangePassword to u.tam, MemberOf SQL-ADMINS.

SQL-ADMINS -[GenericWrite]-> u.binh. So SQL-ADMINS can write u.binh — take over u.binh.

u.binh: MemberOf CONTRACTORS; AddSelf VPN-USERS; WriteDacl u.quang; MemberOf CONTRACTORS; GenericWrite u.minh; GenericWrite HR.

So path: u.an -> SQL-ADMINS (1) -> u.binh (2) -> then from u.binh: HR (GenericWrite) (3) -> HR ... u.trang MemberOf HR... hmm but we need to reach DOMAIN ADMINS.

Members of DOMAIN ADMINS: u.mai, u.huy, u.khanh.

Let's check: who has session on machines? Let's think about paths.

Goal: reach u.mai, u.huy, or u.khanh (MemberOf DOMAIN ADMINS).

Let's enumerate.

u.an -> SQL-ADMINS (edge 1) -> GenericWrite u.binh (edge 2) -> u.binh.

From u.binh: HR (GenericWrite) edge 3 -> HR. From HR: AdminTo WS-127, WS-201, WS-106. WS-106 HasSession u.mai (edge 4 -> WS-106, edge 5 -> u.mai). Then u.mai MemberOf DOMAIN ADMINS (edge 6). Hmm that's 6 edges.

Wait, but do we need to "capture" via session? Path counting: each edge counts. Let's search for shorter.

Alternative: u.an ForceChangePassword u.son (edge1) -> u.son. u.son MemberOf HR (edge2), HELPDESK (edge2), AddSelf IT-OPS (edge2). From HR (edge 3) -> ... HR AdminTo WS-106 (edge4) -> u.mai (edge5) -> DOMAIN ADMINS (edge6). Same 6.

Hmm, can we reach u.mai faster? u.mai MemberOf HR, PRINT-OPS, DOMAIN ADMINS. WS-106 HasSession u.mai. WS-106 AdminTo by HR, WEB-DEV.

u.huy MemberOf WEB-DEV, DOMAIN ADMINS. u.chi ForceChangePassword u.huy (edge to u.chi then u.huy).

u.khanh MemberOf DOMAIN ADMINS, IT-OPS. u.uyen WriteDacl u.khanh. TIER1 ForceChangePassword u.uyen.

Let's BFS from u.an.

Level 0: u.an.
Level 1: SQL-ADMINS (MemberOf), u.son (ForceChangePassword), u.tam (ForceChangePassword).

Level 2 (outgoing from SQL-ADMINS, u.son, u.tam):
- SQL-ADMINS: u.binh (GenericWrite).
- u.son: HR (MemberOf), HELPDESK (MemberOf), IT-OPS (AddSelf).
- u.tam: (u.tam has no outgoing edges listed? "u.tam -[GenericWrite]-> u.an" is incoming to u.an. Any others? No.)

Level 2 set: u.binh, HR, HELPDESK, IT-OPS.

Level 3:
- u.binh: CONTRACTORS (MemberOf), VPN-USERS (AddSelf), u.quang (WriteDacl), u.minh (GenericWrite), HR (GenericWrite - already).
- HR: WS-127 (AdminTo), WS-201 (AdminTo), WS-106 (AdminTo).
- HELPDESK: no outgoing.
- IT-OPS: WS-102 (AdminTo).

Level 3 set: CONTRACTORS, VPN-USERS, u.quang, u.minh, WS-127, WS-201, WS-106, WS-102.

Level 4:
- CONTRACTORS: WS-201 (AdminTo) - already.
- VPN-USERS: u.duc (WriteDacl), u.son (GenericWrite - already).
- u.quang: no outgoing.
- u.minh: u.yen (GenericWrite).
- WS-127: no outgoing (WS-127 HasSession? "HR -[AdminTo]-> WS-127" only).
- WS-201: HasSession u.tuan.
- WS-106: HasSession u.mai.  ← u.mai at level 4!
- WS-102: no outgoing.

Level 4 includes u.mai via WS-106 (path: u.an -> SQL-ADMINS -> u.binh -> HR -> WS-106 -> u.mai). Wait count edges: u.an->SQL-ADMINS (1), SQL-ADMINS->u.binh (2), u.binh->HR (3), HR->WS-106 (4), WS-106->u.mai (5). So u.mai at level 5, not 4. Let me recount.

Level 0: u.an
Level 1: SQL-ADMINS
Level 2: u.binh
Level 3: HR
Level 4: WS-106
Level 5: u.mai
Level 6: DOMAIN ADMINS

Hmm so 6 edges. But wait, is there a shorter path to DOMAIN ADMINS? Let's check if any level-5 node is a member of DOMAIN ADMINS or has an edge into DOMAIN ADMINS.

Actually we need path to DOMAIN ADMINS node itself, so the final edge is MemberOf X -> DOMAIN ADMINS. Let's check DOMAIN ADMINS incoming edges: u.mai MemberOf, u.huy MemberOf, u.khanh MemberOf. Any group edges into DOMAIN ADMINS? Looking... "DOMAIN ADMINS" appears as target only from u.mai, u.huy, u.khanh. Let's check: 
- u.mai -[MemberOf]-> DOMAIN ADMINS
- u.huy -[MemberOf]-> DOMAIN ADMINS
- u.khanh -[MemberOf]-> DOMAIN ADMINS
Yes, only those three.

So shortest = 1 (to reach one of u.mai, u.huy, u.khanh) + ... Actually we need min distance to any of these three, then +1.

Let's compute distances to u.mai, u.huy, u.khanh.

u.mai: distance 5 via above path. Any shorter? u.mai incoming: WS-106 HasSession u.mai; SRV-BAK01 HasSession u.mai. Also who can write u.mai? No one listed (u.mai has no incoming ACL edges). So must come from WS-106 or SRV-BAK01.

Distance to WS-106: HR AdminTo WS-106 (3 edges to HR... wait). Let's compute: u.an=0, SQL-ADMINS=1, u.binh=2, HR=3, WS-106=4. Then u.mai=5. Alternatively WEB-DEV AdminTo WS-106; WEB-DEV distance? Longer presumably.

Hmm, but wait — can we reach HR faster? u.an -> u.son (FCP, 1) -> HR (MemberOf, 2)! Yes! u.son MemberOf HR. So u.son at distance 1, HR at distance 2.

Then HR -> WS-106 (3), WS-106 -> u.mai (4), u.mai -> DOMAIN ADMINS (5). Total 5 edges.

Let's double check: u.an -[ForceChangePassword]-> u.son (1). u.son -[MemberOf]-> HR (2). HR -[AdminTo]-> WS-106 (3). WS-106 -[HasSession]-> u.mai (4). u.mai -[MemberOf]-> DOMAIN ADMINS (5). Yes, 5 edges.

Can we do 4 or fewer? We'd need u.mai/u.huy/u.khanh at distance 3, or a direct edge from distance-3 node.

Level 3 nodes (distance exactly 3): computed above: CONTRACTORS, VPN-USERS, u.quang, u.minh, WS-127, WS-201, WS-106, WS-102. Hmm wait, level 3 with the new HR at distance 2: HR at 2 gives WS-127, WS-201, WS-106 at 3. Also from u.son at 1: HR(2), HELPDESK(2), IT-OPS(2). IT-OPS AdminTo WS-102 → WS-102 at 3. HELPDESK no outgoing.

From u.binh at distance 2: CONTRACTORS(3), VPN-USERS(3), u.quang(3), u.minh(3), HR(3 but already 2).

So distance-3 set: {CONTRACTORS, VPN-USERS, u.quang, u.minh, WS-127, WS-201, WS-106, WS-102}. None is u.mai/huy/khanh. So min distance to a DOMAIN ADMINS member is 4 (u.mai via WS-106). Unless u.huy or u.khanh reachable in 4? Doesn't matter; the shortest path total is 5.

But wait — could there be a path of length 4 to DOMAIN ADMINS via some other mechanism? Only three edges into DOMAIN ADMINS. So no.

Also check: is there a shorter path to u.mai via SRV-BAK01? SRV-BAK01 AdminTo WEB-DEV... WEB-DEV AdminTo SRV-BAK01. Hmm, direction: "WEB-DEV -[AdminTo]-> SRV-BAK01" means WEB-DEV group administers SRV-BAK01. Distance to WEB-DEV would be longer. Not relevant.

So answer: u.mai, 5 edges.

Wait, but also need to double check whether ForceChangePassword on u.son from u.an is truly usable — yes, given the problem states exploitable edges.

Also verify HR is a group that u.son is member of: "u.son -[MemberOf]-> HR" yes.

And "HR -[AdminTo]-> WS-106" yes. "WS-106 -[HasSession]-> u.mai" yes. "u.mai -[MemberOf]-> DOMAIN ADMINS" yes.

Also alternative 5-edge path: u.an -> SQL-ADMINS -> u.binh -> HR -> WS-106 -> u.mai -> DOMAIN ADMINS = 6. So the 5-edge one is shortest.

Answer: u.mai; 5.

Let me also double-check whether there's a path where we take over u.huy: u.chi ForceChangePassword u.huy. u.chi distance? Not short.

Any path length 5 alternative? Fine.

Provide reasoning and answer.

</details>
