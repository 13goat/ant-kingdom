# WIP — กระดานสถานะ

> อัปเดตล่าสุด: 2026-11-25 · **v1.2.1** (แก้ viewer crash) · Phase 2 ครบทั้งสอง release

## ▶ งานถัดไป (เริ่มที่นี่ใน chat ใหม่)

เจ้าของโครงการอนุมัติ **"ข้อ 1: ทดลองนำร่องแล้วประกาศใหม่"** — ทำ v1.2.0 experiment ใหม่ให้ถูกวิธี:

1. ✅ **Pilot รอบ 1–3** → พบ **การล้อมรัง** → ADR 0013 rev 2 (`give_up_ticks`) · pre-register **R2** (ADR 0015, `8e55497`) แล้วรัน
2. ✅ **Review อิสระระหว่าง R2** พบ **การสังหารหน้ารัง** → ผล R2 **พักไว้โดยไม่อ่าน** (SHA-256 ใน ADR 0015) → rev 3 (`flee_avoid`)
3. ✅ **Pilot รอบ 4–6** → rev 4 (`sprint_interval`, `satiety_kills` ตามข้อเสนอเจ้าของ) → เลือก sp16g50
4. ✅ **R3** pre-register (ADR 0016) → รัน → review พบบั๊ก 2 ข้อ → **ปิดผนึกโดยไม่อ่าน** → rev 5 → pilot 7 ยืนยันค่า
5. ✅ **R4** pre-register (ADR 0017) → รัน → review พบบั๊ก (หนึ่งในนั้นผมสร้างเองตอนแก้) → **ปิดผนึกโดยไม่อ่าน**
6. ✅ **เปลี่ยนวิธีทำงาน: audit ก่อน pre-register** — rev 6 (handling time, ถอย D2b) · `scripts/audit_predation.py` · gate อิสระ FAIL (ทหารเข้าประชิดตายก่อนตี) →
   rev 7 (`soldier_hold`) → gate **PASS**
7. ✅ **R5** pre-register (`8a40dfb`) → รัน → review หลังรัน PASS → ผล: H5-R5 สรุปไม่ได้ · H6-R5 เป็นจริง · H7-R5 สรุปไม่ได้ · H8-R5 เป็นจริง
8. 🟡 **ถัดไป** รายงาน: REPORT Part IV (v1.2.0 → R2 → R5, เรื่องที่เรียนรู้), TEST_REPORT, บทเรียน 04 · จากนั้นเปิดผล R2–R4 เป็นหมายเหตุ · release
9. ไม่แตะ pinned hashes (Phase 1 parity, v1.2.1, R2 ปิด flee_avoid)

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

## ผลการตรวจ

- **v1.2.0:** 266 tests · ตรวจรับ **9/9** · การทดลองที่ประกาศล่วงหน้า: H6, H8 เป็นจริง · H5, H9 สรุปไม่ได้ · H7 ขัดแย้ง (REPORT Part III)
- **v1.1.0:** 214 tests · ตรวจรับ **9/9** · review อิสระ: ไม่พบบั๊กพฤติกรรม, 7 ข้อความรุนแรงต่ำ (แก้ 4, บันทึก 3)
- **v1.0.0:** 172 tests · เกณฑ์ Spec **11/11** · review อิสระ: 6 ข้อ แก้ครบ · deploy 5/5 ด่าน
- รายละเอียด: [TEST_REPORT.md](TEST_REPORT.md) · รายงานเต็ม: [REPORT.md](REPORT.md) · วิธีใช้: [USER_GUIDE.md](USER_GUIDE.md)

## ## สิ่งที่ยังเปิดอยู่

- **รอเจ้าของโครงการ:** ดูหน้าจอจริง `antkingdom run --config configs/society.toml` (legend, สีใหม่, panel)
- **ข้อเสนอสำหรับการทดลองถัดไป** (REPORT §17–18): ทำ pilot บน seed แยกเพื่อปรับความโหดของผู้ล่า แล้ว pre-register ใหม่โดยวัด
  อาหารที่เก็บได้, เวลาอยู่รอด และการตายต่อ tick ที่มีชีวิต แทนการตายสะสม
- **คำถามเปิดจาก v1.1.0:** ข้อความอ่อนเพราะรัศมี 6 ≈ สายตา 5 หรือไม่
- **Phase 3** (persona traits, เกิด-แก่-ตาย, genetics) ยังไม่เริ่ม — ต้องวางแผนใหม่