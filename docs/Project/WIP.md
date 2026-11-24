# WIP — กระดานสถานะ

> อัปเดตล่าสุด: 2026-11-24 · **v1.0.0 (Phase 1) ปล่อยแล้ว** — ติดตั้งบนเครื่องเป็นคำสั่ง `antkingdom`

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
| M1.8 Review → fix → ตรวจรับ → deploy | ✅ | 172 | `62d88af` + release commit |

## ผลการตรวจ

- 172 tests ผ่าน · ruff clean · เกณฑ์ Spec **11/11** · review อิสระ: 6 ข้อ แก้ครบ · deploy 5/5 ด่าน
- รายละเอียด: [TEST_REPORT.md](TEST_REPORT.md) · รายงานเต็ม: [REPORT.md](REPORT.md) · วิธีใช้: [USER_GUIDE.md](USER_GUIDE.md)

## สิ่งที่ยังเปิดอยู่

- **รอเจ้าของโครงการ:** ดูหน้าต่างกราฟิกบนจอจริง (`antkingdom run`) — สี ความอ่านง่าย ความลื่น ซึ่งตรวจอัตโนมัติไม่ได้
- **บทเรียน StepByStep M1.3–M1.8 ยังไม่ได้เขียน** (ทำงานแบบดำเนินการจนจบ โดยมี PLAN/WORKLOG/REPORT แทน) — เขียนเพิ่มได้ถ้าต้องการ
- **Phase 2 — กำลังทำ** ([Spec/PHASE2.md](../Learn/Spec/PHASE2.md), freeze แล้ว A A A): M2.1–M2.3 ✅ (211 tests) · M2.4 🔨 viewer overlay, การทดลอง 40 รัน, review, release v1.1.0
