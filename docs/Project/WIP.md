# WIP — กระดานสถานะ

> อัปเดตล่าสุด: 2026-11-26 · **v1.3.0** released · Phase 3 กำลังทำ: **M3.1–M3.2 เสร็จ** → ต่อ M3.3

## ▶ งานถัดไป (เริ่มที่นี่ใน chat ใหม่)

**Phase 3 = วิวัฒนาการระดับอาณานิคม (ML ตัวแรก)** — เจ้าของเลือกทางเลือก A เมื่อ 2026-11-26 ([ADR 0019](../decisions/0019-phase3-scope.md))
แผน: [PLAN.md §4](PLAN.md) · spec ร่าง: [Spec/PHASE3.md](../Learn/Spec/PHASE3.md)

1. ✅ เจ้าของตัดสินแล้ว: **F1** (อาหารที่เก็บได้เมื่อจบ episode) + **E1** (ไม่มีผู้ล่า, `default.toml`) → spec freeze, [ADR 0021](../decisions/0021-fitness-environment-seeds.md)
2. ✅ M3.1 Genome ([ADR 0020](../decisions/0020-genome.md)): `src/antkingdom/evolution/genome.py`, `E1_GENES` 5 ยีน, 33 tests
3. ✅ M3.2 ตัวประเมิน: `evolution/fitness.py` (`Evaluator`: รันขนาน, cache, นับ `runs`, ปฏิเสธ seed ทดสอบ 401+ จนกว่าจะปลดล็อก)
   pilot ([results/pilot-evolution-summary.md](results/pilot-evolution-summary.md)) → **episode = 1,200 ticks** (ADR 0021 rev 1)
   ▶ **ถัดไป M3.3 วงวิวัฒนาการ** (`evolution/evolve.py` + random search งบเท่ากัน + learning curve CSV/กราฟ) → ADR 0022
   ต้องตัดสินใน ADR 0022: ขนาดประชากร / จำนวนรุ่น / seed ต่อการประเมิน — งบ 30 นาทีบน 10 workers ซื้อได้ ~2,600 episodes
   (6.8 s ต่อ episode) · ใกล้ค่าที่ตั้งด้วยมือ สัญญาณรบกวนแบบ paired sd 40–110 → ต้องใช้ ~10 seed ต่อการประเมิน
   ข้อควรรู้: ค่าที่ตั้งด้วยมือชนะ genome สุ่มครบ 40/40 → H10 อาจไม่เป็นจริง (รายงานตรง ๆ)
   แล้ว M3.4 การทดลอง (ADR 0023) + release v1.4.0
3. 🟡 ยังรอ: ดูหน้าจอจริง `uv run antkingdom run --config configs/society.toml` (v1.3.0)
4. พักไว้: การทดลองต่อเรื่องทหาร (REPORT §27) · Phase 3b (เกิด-แก่-ตายในโลก)
5. ไม่แตะ pinned hashes · seed ที่ใช้แล้ว: 1–10 (การทดลอง), 101–131 (pilot/audit/probe) · Phase 3: ฝึก 201–300 (pilot ใช้ 201–210 แล้ว) / ตรวจ 301–400 / ทดสอบ 401–500 (สองชุดหลังยังไม่เคยแตะ)

## สถานะรวม

| Milestone | สถานะ | tests (สะสม) | commit |
|-----------|-------|------:|--------|
| M1.0 สภาพแวดล้อม | ✅ | — | `19c560e` |
| M1.1 Config, RNG, Engine | ✅ | 29 | `31f50e5` |
| M1.2 World grid | ✅ | 71 | `31f50e5` |
| M1.3 Entities + การเคลื่อนที่ | ✅ | | `dab4e6b` |
| M1.4 Pathfinding (A* + greedy) | ✅ | | `dab4e6b` |
| M1.5 พฤติกรรม rule-based | ✅ | 140 | `dab4e6b` |
| M1.6 Metrics, events, save/load, CLI | ✅ | | `84fd619` |
| M1.7 กราฟิก | ✅ | 162 | `84fd619` |
| M1.8 Review → fix → ตรวจรับ → deploy | ✅ | 172 | tag `v1.0.0` |
| M2.1 ชั้น pheromone | ✅ | | `6f94902` |
| M2.2 วาง/ตาม trail, parity กับ Phase 1 | ✅ | | `6f94902` |
| M2.3 ข้อความ FOOD_FOUND | ✅ | 211 | `6f94902` |
| M2.4 การทดลอง 40 รัน → review → ตรวจรับ → release | ✅ | 214 | tag `v1.1.0` |
| (legend สี) | ✅ | | `d3fae2b` |
| (pre-registration v1.2.0) | ✅ | | `c887962` |
| M2.5 บทบาท scout / soldier | ✅ | | `f4534c6` |
| M2.6 ผู้ล่า + ข้อความอันตราย | ✅ | | `f4534c6` |
| M2.7 ราชินีเลือก priority | ✅ | 252 | `f4534c6` |
| M2.8 viewer, review, การทดลอง 70 รัน, ตรวจรับ, release | ✅ | 266 | tag `v1.2.0` |
| (viewer crash fix) | ✅ | 267 | tag `v1.2.1` |
| M2.9 ปรับเทียบผู้ล่า (rev 2–7), pilot 8 รอบ, audit gate, R5, ตรวจรับ, release | ✅ | 292 | tag `v1.3.0` |
| M3.1 Genome (ยีนที่อนุญาต, genome ↔ config) | ✅ | 325 | `2b846ce` |
| M3.2 ตัวประเมิน fitness + pilot ความยาว episode | ✅ | 343 | (commit นี้) |

## ผลการตรวจ

- **v1.3.0:** 292 tests · ตรวจรับ **9/9** · R5: H6, H8 เป็นจริง · H5, H7 สรุปไม่ได้ (REPORT Part IV) · R2–R4 เปิดผนึกเป็นหมายเหตุ (§30)

- **v1.2.0:** 266 tests · ตรวจรับ **9/9** · การทดลองที่ประกาศล่วงหน้า: H6, H8 เป็นจริง · H5, H9 สรุปไม่ได้ · H7 ขัดแย้ง (REPORT Part III)
- **v1.1.0:** 214 tests · ตรวจรับ **9/9** · review อิสระ: ไม่พบบั๊กพฤติกรรม, 7 ข้อความรุนแรงต่ำ (แก้ 4, บันทึก 3)
- **v1.0.0:** 172 tests · เกณฑ์ Spec **11/11** · review อิสระ: 6 ข้อ แก้ครบ · deploy 5/5 ด่าน
- รายละเอียด: [TEST_REPORT.md](TEST_REPORT.md) · รายงานเต็ม: [REPORT.md](REPORT.md) · วิธีใช้: [USER_GUIDE.md](USER_GUIDE.md)

## สิ่งที่ยังเปิดอยู่

- **ข้อเสนอสำหรับการทดลองถัดไป** (REPORT §27, §29): ทหารปกป้องมดงานไหม · ตัวชี้วัดการหาอาหารที่มองเห็นผู้ล่า (H6/H8 แทบไม่เกี่ยวกับผู้ล่า, §30 ข้อ 4)
- **คำถามเปิดจาก v1.1.0:** ข้อความอ่อนเพราะรัศมี 6 ≈ สายตา 5 หรือไม่
- **Phase 3b** (persona traits, เกิด-แก่-ตาย, genetics ในโลก) เลื่อนไว้ — ตัดสินใจหลัง M3.4