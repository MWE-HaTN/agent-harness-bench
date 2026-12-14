# Quét temperature 0.1 – 1.0 (Strata hằng ngày, Orca Mix-33G, top_p 0.95, top_k 20, mức nghĩ high)

L2 = 20 đề suy luận (cùng bộ đã đo 07/12). VN = 16 câu tiếng Việt viết dài. 'Chữ Hán' = ký tự CJK (Hán, kana, hangul, dấu câu CJK).
'Chạm trần' = hết giới hạn token (thường là lặp vòng). Tốc độ = trung vị tok/s. 'Server cứu lặp' = số lần Strata phát hiện suy nghĩ lặp và tự nâng temperature lên 1.0 để viết tiếp (có sẵn khi dùng hằng ngày).

| Temp | L2 đúng | Chữ Hán trong trả lời (L2+VN) | Bài có chữ Hán | Chữ Hán trong suy nghĩ | Chạm trần | Token TB | Tốc độ | Server cứu lặp |
|---|---|---|---|---|---|---|---|---|
| 0.1 | 14/20 | 10 | 5/36 | 2 | 2 | 8154 | 156.7 | 0 |
| 0.2 | 15/20 | 21 | 7/36 | 0 | 1 | 8897 | 150.4 | 0 |
| 0.3 | 16/20 | 16 | 7/36 | 2 | 2 | 8532 | 139.6 | 0 |
| 0.4 | 15/20 | 18 | 6/36 | 0 | 2 | 9484 | 155.7 | 0 |
| 0.5 | 13/20 | 23 | 6/36 | 4 | 1 | 8688 | 172.4 | 0 |
| 0.6 | 15/20 | 35 | 10/36 | 9 | 1 | 8876 | 171.1 | 0 |
| 0.7 | 16/20 | 56 | 14/36 | 14 | 1 | 8908 | 170.3 | 0 |
| 0.8 | 16/20 | 60 | 12/36 | 9 | 2 | 9206 | 171.2 | 0 |
| 0.9 | 15/20 | 60 | 13/36 | 14 | 0 | 8478 | 171.1 | 0 |
| 1.0 | 17/20 | 71 | 15/36 | 9 | 1 | 9144 | 167.4 | 0 |

Chữ Hán lọt vào phần trả lời:

- T=0.1 vn vn00: `访`
- T=0.1 vn vn06: `脏`
- T=0.1 vn vn10: `稀疏碎片`
- T=0.1 vn vn12: `语义`
- T=0.1 vn vn13: `攻击`
- T=0.2 vn vn00: `电荷浪费在一`
- T=0.2 vn vn02: `后门`
- T=0.2 vn vn03: `不想`
- T=0.2 vn vn05: `返回值返回值`
- T=0.2 vn vn06: `贡献`
- T=0.2 vn vn07: `线`
- T=0.2 vn vn10: `缓存`
- T=0.3 l2 josephus_L2_7: `计数`
- T=0.3 vn vn01: `控制`
- T=0.3 vn vn04: `精度`
- T=0.3 vn vn06: `最快`
- T=0.3 vn vn07: `替代`
- T=0.3 vn vn12: `模式含义`
- T=0.3 vn vn13: `指令`
- T=0.4 vn vn00: `成本`
- T=0.4 vn vn06: `工作日官方`
- T=0.4 vn vn07: `수命`
- T=0.4 vn vn13: `指令可信度`
- T=0.4 vn vn14: `主线`
- T=0.4 vn vn15: `有人`
- T=0.5 vn vn00: `浪费程序`
- T=0.5 vn vn01: `隔混乱`
- T=0.5 vn vn07: `彼此对方`
- T=0.5 vn vn08: `停机量大`
- T=0.5 vn vn10: `推理推理`
- T=0.5 vn vn11: `卡顿厂商`
- T=0.6 vn vn00: `功耗浪费`
- T=0.6 vn vn03: `全文周转`
- T=0.6 vn vn04: `开销边缘`
- T=0.6 vn vn06: `半途`
- T=0.6 vn vn07: `分发解密`
- T=0.6 vn vn08: `密码全部真正的`
- T=0.6 vn vn09: `具体时间`
- T=0.6 vn vn10: `近似`
- T=0.6 vn vn11: `经典`
- T=0.6 vn vn13: `的低`
- T=0.7 l2 combinatorics_L2_8: `全部评论`
- T=0.7 vn vn00: `死链表`
- T=0.7 vn vn02: `端口`
- T=0.7 vn vn03: `풀`
- T=0.7 vn vn04: `开销训练硬件`
- T=0.7 vn vn05: `返回值返回值生效`
- T=0.7 vn vn06: `脏缺失全部脏`
- T=0.7 vn vn07: `开销`
- T=0.7 vn vn08: `被迫迁移`
- T=0.7 vn vn09: `附任何`
- T=0.7 vn vn11: `厂商每次厂商`
- T=0.7 vn vn12: `冲突策略`
- T=0.7 vn vn13: `自由度`
- T=0.7 vn vn15: `分裂常量`
- T=0.8 l2 order_puzzle_L2_8: `옆`
- T=0.8 l2 combinatorics_L2_7: `自由度`
- T=0.8 vn vn00: `串并`
- T=0.8 vn vn01: `进程`
- T=0.8 vn vn04: `人群训练资源`
