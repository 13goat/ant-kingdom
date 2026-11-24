# WORKLOG — สมุดบันทึกการทำงาน

> บันทึกเรียงตามเวลา: ทำอะไร · ใช้คำสั่งอะไร · ได้ผลอะไร · เจอปัญหาอะไรและแก้อย่างไร
> รายการใหม่ต่อท้ายเสมอ ไม่แก้รายการเก่า (ถ้าเข้าใจผิดให้เขียนรายการแก้ไขใหม่)

---

## 2026-11-18 — M1.1 และ M1.2 (ย้อนบันทึก)

รายละเอียดอยู่ในบทเรียน [01-config-engine](../Learn/StepByStep/01-config-engine.html) และ
[02-world-grid](../Learn/StepByStep/02-world-grid.html) · commit `31f50e5` · 71 tests

สิ่งที่ค้นพบระหว่างทำ:
- validation จับ "รูปร่าง" ที่ผิดได้ แต่จับ "ความหมาย" ที่ผิดไม่ได้ → config file ต้องระบุครบทุกฟิลด์ (ADR ในบท M1.1)
- percolation threshold ที่กำแพง ~41% → ตั้งเพดาน 0.35 ([ADR 0003](../decisions/0003-obstacle-density-cap.md))

---

## 2026-11-24 — เปลี่ยนรูปแบบโครงการ: Claude ดำเนินการจนจบ

**คำสั่งจากเจ้าของโครงการ:** วางแผนและสร้างจนเป็นโปรเจกต์ที่พร้อมใช้ ครบ Planning → Implement → Test → Fix → Deploy
พร้อมเอกสารที่อ่านย้อนได้ตลอดว่าทำอะไร ถึงไหน ทดสอบอย่างไร

**สิ่งที่ทำ:**
1. เขียน [PLAN.md](PLAN.md): ขอบเขต v1.0.0 = Phase 1, กระบวนการ, milestone, สถาปัตยกรรมเป้าหมาย, ความเสี่ยง
2. ตั้งระบบเอกสาร `docs/Project/` (PLAN, WIP, WORKLOG, TEST_REPORT, REPORT, USER_GUIDE)
3. ตัดสินเรื่องที่ค้าง: มดเดิน 4 ทิศ (ADR 0004)

---

## 2026-11-24 — M1.3, M1.4, M1.5: แกนของ simulation

**สร้าง:**
- `pathfinding/astar.py` — A* (heuristic Manhattan, tie-break คงที่) + `PathCache` (LRU, ล้างเมื่อ terrain เปลี่ยน, เก็บ path เป็น tuple)
- `entities/ant.py`, `entities/colony.py` — สถานะมด และ "ทุกการแก้สถานะมด" รวมไว้ใน Colony
- `behavior/decision.py` — Observation, Decision, Action, Policy protocol
- `behavior/perception.py` — หาอาหารที่ใกล้ที่สุดในรัศมีการมองเห็น
- `behavior/policy.py` — กฎ 10 ข้อเรียงตามลำดับความสำคัญ, เป็นฟังก์ชันบริสุทธิ์, ให้เหตุผลเมื่อถูกขอ
- `behavior/navigator.py` — A* / greedy (baseline) / correlated random walk
- `core/engine.py` — tick 6 เฟสเต็มรูป, การตาย, จบเมื่ออาณานิคมล่ม, metric sample, invariants, `to_state`/`from_state`
- config เพิ่ม: health, starvation, pathfinding mode, path cache, explore persistence, [metrics], [render]

**ผลรันครั้งแรก** (`configs/default.toml`, เปิด invariants, 2,000 ticks):
```
3.5 วินาที (572 TPS) · เก็บอาหารได้ 1,577 หน่วย · avg trip 134 ticks · coverage 98% · ไม่มีมดตาย
path cache: hit 4,881 / miss 1,018
```

**การตัดสินใจ:** ADR 0004 (4 ทิศ), 0005 (policy บริสุทธิ์ + แก้ conflict ตาม id), 0006 (อาหาร 2,000 หน่วย)

**ปัญหาที่เจอและแก้:**
1. `from tests.conftest import ...` ใช้ไม่ได้เพราะ `tests/` ไม่ใช่ package → ย้าย helper ไป `tests/helpers.py` และตั้ง `pythonpath = ["tests"]`
2. test สถาปัตยกรรมตัวใหม่ (ตาราง import) ฟ้องว่า `config/loader.py imports config` — บั๊กอยู่ใน *test* ที่ลืมให้ package import ตัวเองได้ ไม่ใช่ในโค้ด แก้ที่ test
3. ระหว่างเขียน policy ได้ทำ `reasons` ให้สร้างเฉพาะเมื่อถูกขอ (`if explain`) — มด 200 ตัว × 10,000 tick ไม่ควรจ่ายค่าสร้างข้อความที่ไม่มีใครอ่าน

**ทดสอบ:** `uv run pytest` → **140 passed** · `uv run ruff check .` → clean
test ใหม่ที่สำคัญ: A* สั้นสุดเท่ากับ BFS oracle (15 แผนที่ × 25 คู่), save→load→รันต่อ ได้ hash เท่ารันรวดเดียว (ทั้ง astar และ greedy),
การอธิบายมดไม่เปลี่ยนผลการรัน, ขนาด cache ไม่เปลี่ยนผลการรัน, ตารางสิทธิ์ import ทั้งโปรเจกต์
