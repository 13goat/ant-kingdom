# WIP — กระดานสถานะ

> อัปเดตล่าสุด: 2026-11-25 · **v1.2.1** (แก้ viewer crash) · Phase 2 ครบทั้งสอง release

## ▶ งานถัดไป (เริ่มที่นี่ใน chat ใหม่)

เจ้าของโครงการอนุมัติ **"ข้อ 1: ทดลองนำร่องแล้วประกาศใหม่"** — ทำ v1.2.0 experiment ใหม่ให้ถูกวิธี (ชื่อ **R2**):

1. ✅ **Pilot** (seed 101–105, 3 รอบ) — รอบ 1 พบ **การล้อมรังถาวร** → เจ้าของเลือก "ผู้ล่ายอมแพ้แล้วจากไป" →
   ADR 0013 rev 2 (`give_up_ticks`, 0 = v1.2.0 ทุก bit) · รอบ 2–3 calibrate → เลือก `max_predators 1`,
   `give_up_ticks 100`, `spawn_interval 600`, `chase_radius 4` · ผล: `results/pilot*-summary.md` · 273 tests
2. 🟡 **Pre-registration ร่างเสร็จ** — [ADR 0015](../decisions/0015-society-rerun-preregistration.md) + Spec/PHASE2.md §5.5 +
   `scripts/experiment_society_r2.py` (smoke test บน seed 101–103 เท่านั้น) → **รอเจ้าของอนุมัติ แล้ว commit ก่อนรัน**
3. ⬜ รันบน seed 1–10 (50 รัน, ~8 นาที), วิเคราะห์, รายงานคู่กับผลเดิม (ไม่ลบผล v1.2.0) → REPORT Part IV / TEST_REPORT / บทเรียน 04 · review อิสระ
4. ไม่แตะ pinned hashes ใน tests/test_phase1_parity.py (และ hash v1.2.1 ใน test_society.py)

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