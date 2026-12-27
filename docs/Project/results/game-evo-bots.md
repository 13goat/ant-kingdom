# Metal EVO: ผลจาก bot (2026-12-20)

ปรับตัวเลขด้วย seed 1001–1040 แล้วยืนยันด้วย seed ใหม่ 5001–5040 · รันซ้ำ: `npm run evo-bots -- 5001 40` ใน `game/`

| SPROUT ระดับ 1 (ชนะ/40 รอบ) | ชุดที่ใช้ปรับ | ชุดใหม่ |
|---|---:|---:|
| เรียกมดเมื่อพร้อม | 20 | 16 |
| ไม่เรียกเลย | 13 | 21 |
| เรียกทันทีทุกครั้ง | 18 | 20 |
| ยืนเฉยๆ | 0 | 0 |
| ราชินีไม่เรียนรู้ | 26 | 21 |

**อ่านผล**
- การเรียกมด **ไม่ได้ทำให้ชนะบ่อยขึ้น** (รวมสองชุด: 36, 34, 38 จาก 80) ข้อดีที่เห็นคือรอบสั้นลงจากราว 135 เหลือ 45–60 วินาที
- ราชินีที่เรียนรู้ดูเก่งขึ้น (bot ชนะ 36 เทียบกับ 47 จาก 80) แต่จำนวนรอบยังน้อยเกินกว่าจะสรุป
- ใน battle ผลชัดกว่า: bot ที่ ATTACK อย่างเดียวชนะ 54% กับมดที่สุ่ม และ 0% กับมดที่เรียนรู้ (400 ครั้งต่อแบบ)
- TIDE ยากที่สุดในระดับ 1 (9/40) VENOM ง่ายที่สุด (27/40)
- รอบที่ต้องเล่นจนถึง tier 2, 3, 4, 5 มีค่ากลางราว 1, 3, 11, 25 · หลังล็อกของตามระดับ (2026-12-21, seeds 5001–5010) เป็นราว 1, 4–5, 12, 33

**ระบบเศษตามแผน Crafting V9 (2026-12-26, seeds 5001–5020, 5 Seed ต่อสาย, bot ใช้เวลารอบละราว 1 นาที):**

| ถึง tier | TIDE (นาที / รอบ) | EMBER (นาที / รอบ) | เป้าในแผน |
|---|---|---|---|
| 2 | 1 / 1 | 1–2 / 1 | 3–5 นาที |
| 3 | 3–12 / 2–10 | 3–13 / 2–10 | 20–40 นาที |
| 4 | 12–25 / 8–18 | 9–18 / 7–13 | 2–4 ชั่วโมง |
| 5 | 52–114 / 36–82 | 45–72 / 31–48 | 8–15 ชั่วโมง |

เร็วกว่าเป้าราว 5–10 เท่า

**ปรับของจากราชินี (2026-12-27, seeds 5001–5005 ต่อแผนที่, TIDE และ EMBER):** สคริปต์ `runs/evo/queen-drop.mts` (ไม่อยู่ใน git)

| ตัวเลือก | เศษ Heart ต่อราชินี | Core | ถึง tier 5 |
|---|---|---|---|
| แผนเดิม | 1–3 (+5% ทั้งชิ้น) | 30% | 45–114 นาที |
| A | 1 | 30% | 39–156 นาที |
| B | 1–3 (+5%) | 10% | 1–6.5 ชั่วโมง |
| C | 1 | 10% | 1.1–7 ชั่วโมง |
| **D (เจ้าของเลือก)** | **1** | **5%** | **2–10.5 ชั่วโมง** |
| E | 1–3 (+5%) | 5% | 2–8 ชั่วโมง |

ความต่างระหว่างผู้เล่นกว้างมาก เพราะ Core 5 เศษขึ้นกับดวง · อัตราชนะของแต่ละร่างที่ระดับของตัวเองอยู่ที่ 8–16 จาก 20

**ข้อจำกัด:** bot เลือกการ์ดมั่วและไล่จับ Carrier ไม่เก่ง ผลจึงไม่ใช่อัตราชนะของคนจริง

## ผลเต็มของชุดใหม่

```text
seeds 5001-5040, all five maps
sprout L1, ready           won  16/40  lost in wave 0/4/19  seconds 60  cards 7  kills 66  hp left 0%  soldier 5/8  queen 16/24
sprout L1, never           won  21/40  lost in wave 1/3/14  seconds 136  cards 6  kills 59  hp left 28%  soldier 7/7  queen 21/24
sprout L1, always          won  20/40  lost in wave 0/2/17  seconds 44  cards 7  kills 67  hp left 26%  soldier 6/6  queen 20/27
sprout L1, stands still    won   0/40  lost in wave 35/5/0  seconds 20  cards 1  kills 16  hp left 0%  soldier 0/0  queen 0/0
sprout L1, no learning     won  21/40  lost in wave 0/1/17  seconds 60  cards 7  kills 62  hp left 47%  soldier 2/2  queen 21/30
sprout L1 on ember         won  19/40  lost in wave 1/2/17  seconds 66  cards 7  kills 67  hp left 26%  soldier 2/4  queen 19/24
sprout L1 on gale          won  17/40  lost in wave 0/4/19  seconds 55  cards 7  kills 59  hp left 0%  soldier 4/8  queen 17/20
sprout L1 on venom         won  27/40  lost in wave 0/0/13  seconds 56  cards 7  kills 68  hp left 46%  soldier 2/3  queen 27/35
sprout L1 on boulder       won  24/40  lost in wave 0/1/15  seconds 64  cards 7  kills 67  hp left 38%  soldier 4/5  queen 24/34
sprout L1 on tide          won   9/40  lost in wave 0/8/23  seconds 61  cards 6  kills 63  hp left 0%  soldier 3/7  queen 9/18
clawkit L2                 won  28/40  lost in wave 0/0/12  seconds 53  cards 7  kills 72  hp left 43%  soldier 9/11  queen 28/37
pebblepop L2               won  27/40  lost in wave 0/1/12  seconds 57  cards 7  kills 70  hp left 65%  soldier 16/17  queen 27/33
tuskbud L2                 won  33/40  lost in wave 0/3/4  seconds 63  cards 7  kills 67  hp left 60%  soldier 8/9  queen 33/35
finbit L2                  won  20/40  lost in wave 0/2/18  seconds 59  cards 7  kills 68  hp left 26%  soldier 9/13  queen 20/31
blazefang L3               won  25/40  lost in wave 0/5/10  seconds 50  cards 7  kills 68  hp left 50%  soldier 26/32  queen 25/30
jetgriff L3                won  28/40  lost in wave 0/1/11  seconds 54  cards 7  kills 70  hp left 36%  soldier 7/12  queen 28/34
mortoad L3                 won  23/40  lost in wave 0/3/14  seconds 61  cards 7  kills 69  hp left 46%  soldier 15/17  queen 23/32
mammothrax L3              won  30/40  lost in wave 0/1/9  seconds 72  cards 7  kills 67  hp left 49%  soldier 10/10  queen 30/35
torpent L3                 won  23/40  lost in wave 0/5/12  seconds 58  cards 7  kills 69  hp left 27%  soldier 8/12  queen 23/31
ramclaw L4                 won  27/40  lost in wave 0/6/7  seconds 51  cards 7  kills 69  hp left 67%  soldier 20/25  queen 27/33
skyrake L4                 won  22/40  lost in wave 0/3/15  seconds 54  cards 7  kills 69  hp left 30%  soldier 7/10  queen 22/33
jawfort L4                 won  24/40  lost in wave 0/2/14  seconds 57  cards 7  kills 70  hp left 54%  soldier 15/16  queen 24/33
ironhump L4                won  30/40  lost in wave 0/0/10  seconds 62  cards 7  kills 68  hp left 65%  soldier 10/10  queen 30/35
razortide L4               won  23/40  lost in wave 0/2/15  seconds 58  cards 7  kills 65  hp left 26%  soldier 11/14  queen 23/31
siegemane L5               won  26/40  lost in wave 0/6/8  seconds 51  cards 7  kills 71  hp left 61%  soldier 25/30  queen 26/33
stratorex L5               won  22/40  lost in wave 0/3/15  seconds 53  cards 7  kills 69  hp left 32%  soldier 6/8  queen 22/34
caldera L5                 won  25/40  lost in wave 0/5/10  seconds 57  cards 7  kills 72  hp left 52%  soldier 15/15  queen 25/31
bastion L5                 won  28/40  lost in wave 0/1/11  seconds 61  cards 7  kills 67  hp left 52%  soldier 11/14  queen 28/33
abysscoil L5               won  24/40  lost in wave 0/2/14  seconds 61  cards 7  kills 67  hp left 28%  soldier 10/14  queen 24/34
runs until tier 2,3,4,5 (tide): 1,2,5,32  1,4,6,36  1,2,12,23  1,3,11,21  1,2,19,27  1,7,12,27  1,4,16,23  1,3,10,15  2,5,10,26  1,2,4,14
battle, trusting  against a random ant  : won 96%
battle, trusting  against a learning ant: won 78%
battle, careful   against a random ant  : won 82%
battle, careful   against a learning ant: won 62%
battle, random    against a random ant  : won 55%
battle, random    against a learning ant: won 34%
battle, attacker  against a random ant  : won 54%
battle, attacker  against a learning ant: won 0%
```
