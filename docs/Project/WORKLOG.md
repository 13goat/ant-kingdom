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

---

## 2026-11-24 — M1.6 metrics/events/save-load/CLI และ M1.7 viewer

**สร้าง:**
- `metrics/sinks.py` (Memory, CSV) · `eventlog/sinks.py` (JSONL พร้อมตัวกรองชนิด + นับทุกชนิด, FanOut)
- `persistence/snapshot.py` — save แบบ atomic (เขียนไฟล์ชั่วคราวแล้ว rename) และ load พร้อม error ที่อ่านรู้เรื่อง
- `cli.py` — คำสั่ง `run`, `headless`, `bench`, `explain`, `show-world` · `textmap.py` · version 1.0.0
- `render/viewer.py` — pygame-ce: วาดแผนที่ด้วย NumPy ครั้งเดียวต่อเฟรม, accumulator แยก TPS ออกจาก FPS, panel, คีย์ลัด 6 ปุ่ม

**คำสั่งที่ใช้ตรวจ และผล:**
```
uv run antkingdom headless --ticks 2000 --out runs/smoke --explain 5
  -> 559 TPS · stored 1577 · hash 14e8f26785ac139b (ตรงกับรอบที่เปิด invariants = invariants ไม่เปลี่ยนผล)

uv run antkingdom headless --load runs/smoke/snapshot.json --ticks 2000   -> hash 44b8a2c8a1491be9
uv run antkingdom headless --ticks 4000                                  -> hash 44b8a2c8a1491be9   (ตรงกัน)

uv run antkingdom bench --ticks 10000
  mode    seconds  TPS  collected  avg trip  coverage  deaths
  astar     22.22  450       2000     143.8      100%       0
  greedy    11.20  893       1474     370.6      100%     169
```

**ข้อค้นพบ:** greedy ทำให้มด **ตาย 169 ตัว** — มดพลังงานต่ำเดินกลับรังด้วย greedy แล้วติดหลังกำแพงจนอดตาย
A* เก็บอาหารครบทั้ง 2,000 หน่วย, เวลาต่อเที่ยวสั้นกว่า 2.6 เท่า ส่วน greedy รันเร็วกว่า 2 เท่าเพราะไม่ต้องคำนวณเส้นทาง

**ตรวจด้วยตา:** จับภาพหน้าจอผ่าน SDL dummy driver (`--screenshot`) → [img/viewer.png](img/viewer.png)
เห็นมดเดินเป็น "ทางด่วน" ตามเส้นทาง A* ที่ cache ร่วมกัน — คล้ายเส้นทางของมดจริงทั้งที่ยังไม่มี pheromone

**ปัญหาที่เจอและแก้:**
1. ลูกศร `→` ในข้อความช่วยเหลือแสดงเป็นกล่อง เพราะ font เริ่มต้นของ pygame ไม่มีตัวอักษรนี้ → ใช้ ASCII ล้วน (เจอจากการดู screenshot ไม่ใช่จาก test — นี่คือเหตุผลที่ต้องดูด้วยตาด้วย)
2. viewer เข้าถึง `sim._explain` (private) → เพิ่ม property `explained_ants`
3. ruff เตือน `×` (เครื่องหมายคูณ) คล้ายตัว x → เปลี่ยนเป็น x

**ทดสอบ:** **162 passed** · ruff clean · test ใหม่: CSV/JSONL sinks, snapshot ไฟล์ (atomic, ไฟล์หาย, JSON เสีย),
CLI ทุกคำสั่ง (รวม resume ผ่าน CLI ได้ hash เท่ารันรวด), viewer 6 test ส่ง key จำลองผ่าน SDL dummy

---

## 2026-11-24 — M1.8: review อิสระ, baseline, ตรวจรับ, deploy

### Review อิสระ (subagent)
ส่ง agent อีกตัวที่ไม่เห็นงานมาก่อนไปรีวิว `src/` เทียบกับ Spec — ให้ยืนยันทุกข้อด้วยการรันโค้ดจริง ห้ามแก้ไฟล์
- ผล: **ไม่พบบั๊กร้ายแรง** · ทดสอบ save/resume 96 configs × 3 จุดตัด ทุกกรณี hash ตรง
- พบ 6 ข้อ แก้ครบพร้อม regression test ข้อละ 1 ตัว (รายละเอียดใน [TEST_REPORT.md](TEST_REPORT.md) §4) — commit `62d88af`
- **ข้อ 1 ชี้ว่าเหตุผลในบทเรียน M1.1 ที่ผมเขียนเองผิด** (metric ติดป้ายเร็วไป 1 tick) → แก้โค้ดและใส่กล่องแก้ไขในบทเรียน
- การแก้ของผมเองทำให้ test `test_path_cache_size_does_not_change_the_run` ล้ม: ใส่ colony config ทั้งก้อนลงใน hash รวม `path_cache_size` ที่เป็นแค่ปุ่มความเร็ว → ตัดฟิลด์นี้ออกจาก hash test เดิมถูกต้อง โค้ดใหม่ผิด

### Baseline (5 seeds × 2 modes × 10,000 ticks)
```
uv run python scripts/baseline.py
```
A* เก็บครึ่งหนึ่งได้ใน 960 ± 254 ticks vs greedy 1,810 ± 1,058 · มดตาย 0 vs 108 ± 75
ข้อค้นพบ: greedy แปรปรวนตามแผนที่มาก (ตาย 6 ถึง 181) และ seed 42 ที่ใช้ทดสอบมาตลอดเป็นแผนที่ที่แย่ที่สุดแผนหนึ่งสำหรับ greedy
→ ถ้าเทียบด้วย seed เดียวจะสรุปเกินจริง ทุกการเทียบในเฟสต่อไปต้องใช้หลาย seed
รันซ้ำหลังแก้ review แล้วได้ตัวเลขเท่าเดิมทุกค่า = การแก้ไม่ได้เปลี่ยนพฤติกรรมของมด

### ตรวจรับ
```
uv run python scripts/acceptance.py   ->  11/11 passed  (10,000 ticks = 23.5 s, 425 TPS)
```

### Deploy
```
powershell -ExecutionPolicy Bypass -File scripts/deploy.ps1
```
- ครั้งแรกผ่าน แต่ log เผยว่าติดตั้ง numpy 2.5.5 / pydantic 2.14.4 / pygame-ce 2.5.8 แทนเวอร์ชันใน `uv.lock`
  (2.5.1 / 2.13.4 / 2.5.7) เพราะ `uv tool install` ไม่อ่าน lockfile — ผลตรงกันโดยบังเอิญ
- แก้: export lockfile เป็น constraints ตอนติดตั้ง + เพิ่มด่าน "hash บน production ต้องเท่ากับ dev"
- ครั้งที่สอง: ผ่านทั้ง 5 ด่าน · ติดตั้งที่ `C:\Users\the_1\.local\bin\antkingdom.exe`

### เอกสาร
[TEST_REPORT.md](TEST_REPORT.md), [REPORT.md](REPORT.md), [USER_GUIDE.md](USER_GUIDE.md), หลักฐานใน [results/](results/)
พบและแก้: ตัวเลข "เร็วกว่าที่ต้องการ 7 เท่า" ในรายงานผิด ความจริง 2.5 เท่า — ตรวจตัวเลขทุกตัวในรายงานกับ `runs.csv` ก่อนปิดงาน

---

## 2026-11-24 — วางแผน Phase 2

**คำสั่ง:** "เริ่มวางแผน Phase 2 ได้เลย"

**ทำ:** เขียน [Spec/PHASE2.md](../Learn/Spec/PHASE2.md) (ร่าง) และเพิ่มหมวด Phase 2 ใน PLAN.md

**ข้อสังเกตจากข้อมูล Phase 1 ที่กำหนดทิศทางแผน:**
- ครึ่งแรกของอาหารใช้ 960 ticks, ครึ่งหลัง ~1,360 ticks ทั้งที่อาหารเหลือน้อยลง → คอขวดคือ *การค้นพบ* ไม่ใช่การขน
  Phase 2 จึงมุ่งที่ "การแบ่งปันข้อมูลว่าอาหารอยู่ไหน" และวัดด้วย `ticks_to_half_food` + `discovery_ticks` เป็นหลัก
- baseline แข็งแรงมาก (A* + ความจำ) → ออกแบบการทดลองให้ยอมรับผล "ไม่ดีขึ้น" ได้ และเพิ่มตัวแปรรอง perception_radius ∈ {2,5}

**ตัดสินเอง (เรื่องกลาง จะบันทึกเป็น ADR ตอน implement):**
- pheromone ชั้นเดียว ค่าที่วางลดลงตามระยะจากอาหาร (gradient ชี้ไปอาหาร ไม่ใช่กลับรัง เพราะมดรู้ทางกลับจาก A* แล้ว)
- ข้อความส่งใน tick t ถูกส่งมอบเป็น inbox ใน tick t+1 → policy ยังบริสุทธิ์, double buffering คงอยู่
- ฟีเจอร์ที่ปิดต้องไม่ดึงเลขสุ่ม → "ปิดทุกอย่าง" reproduce Phase 1 ได้ เป็นเกณฑ์ตรวจรับ

**รอเจ้าของโครงการ:** แบ่ง 2 release?, รูปแบบอันตราย?, baseline ของการทดลองสื่อสาร? (Spec §10)

---

## 2026-11-24 — Phase 2: spec freeze, M2.1–M2.3 (pheromone + messages)

**การตัดสินใจของเจ้าของ:** A A A → spec freeze, [ADR 0007](../decisions/0007-phase2-scope.md)

**ก่อนแก้โค้ด:** บันทึก hash อ้างอิงของ v1.0.0 (1,000 ticks) — 42/astar `44cb21e9…`, 42/greedy `f63a3e58…`,
3/astar `9d1d7505…`, 3/greedy `cd4bfa2f…` → ตรึงไว้ใน `tests/test_phase1_parity.py`

**สร้าง:** `PheromoneConfig`, `SignalsConfig` · ชั้น `World.trail` + `food_sources` · `communication/` (Message, MessageBus)
· Observation.trail_here/trail_step/inbox · Decision.announce/start_cooldown/heeded · Action.FOLLOW_TRAIL
· กฎนโยบาย 10–12 · engine: ส่งมอบข้อความใน SENSE, วาง trail ใน ACT, ระเหยใน WORLD, metric 9 ตัว,
hash แบบมีเงื่อนไข, snapshot format 2 · `configs/phase1_baseline.toml` · default เปิดทั้งสองฟีเจอร์

**ผลการตรวจ parity:** config ที่ปิดฟีเจอร์ให้ hash **ตรงกับ v1.0.0 ทั้ง 4 กรณี** ตั้งแต่ครั้งแรกที่รัน

**ข้อค้นพบระหว่างทำ:**
1. รอบแรกกฎ "ประกาศเมื่อพบอาหารใหม่" นับช่องถัดไปในกองเดิมเป็นการพบใหม่ → seed 42, 2,000 ticks: ส่ง 2,463 ข้อความ มีผล 0.5%
   แก้เป็นประกาศเมื่อไม่มีความจำเลยแล้วพบเอง → 180 ข้อความ มีผล 7.7% ([ADR 0009](../decisions/0009-messages.md))
2. การแทนที่ข้อความใน PowerShell ล้มเหลวเงียบ ๆ บนไฟล์ CRLF (import หายไป ruff จับได้) → แปลงโค้ดทั้งหมดเป็น LF
3. test เก่า `test_incomplete_snapshot_is_a_clean_error` ใช้เลข format ตายตัว → เปลี่ยนเป็นอ้าง `STATE_FORMAT`
4. test ใหม่ข้อหนึ่งที่ผมเขียนมี `if` ครอบ assert (อาจไม่ถูกตรวจเลย) → แก้ให้ตรวจเสมอ

**ทดสอบ:** **211 passed** · ruff clean · test ใหม่ 41 ตัว: parity กับ v1.0.0 (4), trail layer, การดม, กฎนโยบายใหม่ทุกข้อ,
message bus, gradient ของ trail ตามสูตร, การส่งต่อข้อความถึงผู้รับ, determinism + save/load ขณะมีข้อความค้างในคิว (ทั้งสองโหมด)

**ADR:** 0007, 0008, 0009, 0010

---

## 2026-11-24 — M2.4: การทดลอง, review, ตรวจรับ, release v1.1.0

### ข้อบกพร่องการออกแบบ pheromone (ADR 0008 rev 1)
`antkingdom explain --ant 7` แสดง `trail here 9.8  uphill None` กลางเส้นทาง → การบวกสะสมจนชนเพดานทำให้ gradient แบน
แก้เป็น refresh-to-max ลบ `max_level` · หลังแก้: ค่าบนเส้นทางลดหลั่นต่อเนื่อง · test ใหม่ `test_busy_path_keeps_its_gradient`

### การทดลอง 40 รัน (`scripts/experiment_comm.py`, 5 โปรเซสขนาน)
pheromone เร็วขึ้นทุกแผนที่ (−306 r2, −164 r5) · ข้อความ −68 r2, −14 r5 (ไม่ชัด) · both ≈ pheromone · trip/การค้นพบครั้งแรกไม่เปลี่ยน

### Review อิสระ (subagent ตัวที่สอง)
ไม่พบบั๊กพฤติกรรม/parity/save-load — reviewer เทียบกับซอร์ส v1.0.0 จริงทีละ tick ที่รัศมี 2 และ 5 (ครอบคลุมกว่า test ตรึง hash ของผม)
7 ข้อ ทั้งหมดความรุนแรงต่ำ — ข้อ 1–3 อยู่ในสคริปต์วิเคราะห์ และสำคัญเชิงความซื่อตรง:
- สคริปต์ของผมตัดสิน H1 ด้วยกฎ**คนละแบบ**กับ spec ที่ประกาศล่วงหน้า
- ตามกฎของ spec (±sd ไม่ซ้อน) **H1 ไม่ผ่านทุกกรณี** ทั้งที่ pheromone เร็วขึ้น 5/5 แผนที่
- ตัดสินใจ: รายงานทั้งสองกฎคู่กัน, ใช้ paired t-test เป็นหลักอย่างเปิดเผย → [ADR 0011](../decisions/0011-paired-analysis.md)
- ผลด้วยสถิติที่ถูกต้องแก้ข้อสรุปของผม 2 จุด: H3 ที่ r5 ไม่มีนัยสำคัญ (t −2.69 < 2.776), H4 ที่ r5 สรุปไม่ได้
- ข้อ 4 (FOOD_FOUND ตอนรับข่าว) แก้ + test · ข้อ 5–7 บันทึกเป็นข้อจำกัด
- ไม่มีข้อใดเปลี่ยนพฤติกรรม → ไม่ต้องรันการทดลองใหม่ วิเคราะห์ซ้ำจาก CSV (`--from-csv`)

### ตรวจรับ
```
uv run python scripts/acceptance_v1_1.py  ->  9/9
```
รอบแรก 8/9: ล้มที่ lint ของสคริปต์ตรวจรับเอง (เปิดไฟล์ไม่ใช้ context manager) แก้แล้วผ่าน
ข้อ 2 (หนักสุด): ปิดฟีเจอร์ → seeds 1–5 × 10,000 ticks ตรงกับ v1.0.0 รวมถึง hash สุดท้าย · 10,000 ticks เปิดทุกอย่าง 23.6 s

### เอกสาร
REPORT Part II, TEST_REPORT §8, USER_GUIDE §5, บทเรียน [03-communication](../Learn/StepByStep/03-communication.html) (มีกล่อง "กฎที่ประกาศล่วงหน้าไม่ผ่าน")
ตรวจตัวเลขในรายงานกับข้อมูลดิบ: แก้ 2 จุด (จำนวน test 37→36, ค่า t ของ "both")

---

## 2026-11-25 — v1.2.0: legend, pre-registration, roles / predators / queen, release

### คำสั่งจากเจ้าของ
"เริ่ม v1.2.0 ได้เลย" และ "ดูไม่ออกว่าชิ้นส่วนไหนคืออะไร อยากให้มี Panel บอกว่าสีไหนคืออะไร"

### Legend (`d3fae2b`)
คอลัมน์ Legend ขวาสุดใน viewer ปุ่ม H เปิด/ปิด สร้างจากค่าสีชุดเดียวกับที่ใช้วาด + test ว่าทุกสีที่วาดต้องอยู่ใน legend
ป้ายภาษาอังกฤษ (font ของ pygame ไม่มีตัวไทย) คำแปลอยู่ใน USER_GUIDE
ข้อสังเกตจากภาพ: tick ~470 ไม่มีมดสำรวจเลยสักตัว — มดเริ่มพลังงานเต็มพร้อมกันจึงกลับรังเป็นระลอก

### Pre-registration (`c887962`) — ก่อนเขียนโค้ด v1.2.0 แม้แต่บรรทัดเดียว
บันทึก hash อ้างอิงของ v1.1.0 ก่อน แล้วเขียน spec §5: การออกแบบ, E1–E3, H5–H9, ค่าพารามิเตอร์ทุกตัว, 10 seeds, paired t-test |t| > 2.262

### Implement (`f4534c6`, `77163f5`)
RolesConfig/DangerConfig/QueenConfig · บทบาทแจกตาม id ไม่ใช้เลขสุ่ม · `danger/` PredatorPack · policy แยกตามบทบาท ·
เฟส PREDATORS · ราชินี · compliance · snapshot format 3 · ADR 0012–0014 · viewer สีใหม่ + legend หมวด Danger ·
กรอบมดที่ถูกอธิบายเปลี่ยนเป็นสีเหลือง (สีแดงสงวนไว้ให้การต่อสู้) · `configs/society.toml` · `antkingdom.stats`
parity: v1.1.0 ตรง 4/4, v1.0.0 ตรง — ตั้งแต่รอบแรก

ปัญหาที่ผมเจอเอง: index-splice ทำย่อหน้าเพี้ยน 2 ครั้ง (ruff/ast จับได้) · docstring ของ policy ยังเป็นฉบับ v1.0.0 เพราะการแก้ตอน
v1.1.0 ล้มเงียบจาก CRLF · test ราชินีมี `if` ครอบ assert · test fixture โหดจนอาณานิคมทดสอบตายที่ tick ~240 ·
test สถิติข้อหนึ่ง assert ผิดเอง · panel ยาวจนทับปุ่มลัด (เห็นจาก screenshot)

### Review อิสระ (subagent ตัวที่สาม)
parity / determinism / save-load ผ่านหมด (เทียบกับซอร์ส v1.1.0 จริง 32 แบบ) แต่พบ:
1. **คำสั่งที่ทำตามอยู่ได้แค่ 1 tick** — ทหารก้าวไปหาจุดที่ถูกเรียกแค่ก้าวเดียว (182/208 ครั้ง) ไม่ตรงกับที่ประกาศ
   → การทดลองรอบแรกกำลังรัน: **หยุดก่อนมีผลถูกเขียน** (ตรวจแล้วว่าไม่มีไฟล์ผล) แก้เป็น "ธุระ" ที่จำจนไปถึง (ADR 0013 rev 1)
2. scout ไม่เคยลืมแหล่งอาหาร → ราชินีเข้า EXPLORE ไม่ได้อีก → นับเฉพาะความจำของมดงาน (ADR 0014 rev 1)
3. ตารางสรุปขาดคอลัมน์ "จำนวน seed ที่ไปในทิศที่คาด" ที่ pre-registration กำหนด → เพิ่ม
commit การแก้ (`838fe2c`) **ก่อน**รันการทดลองจริง

### การทดลองที่ประกาศไว้ (70 รัน, `838fe2c`)
H5 สรุปไม่ได้ · H6 เป็นจริง · **H7 ขัดแย้ง** · H8 เป็นจริง · H9 สรุปไม่ได้
ผู้ล่าโหดเกินจนตัวชี้วัดการตายชนเพดาน (ตาย 160–196/200, ล่ม 5–7/10)
เชิงสำรวจ (ติดป้ายชัด): ทหาร +386/+716 อาหาร · ราชินีเก็บครบ 2,000 ทุกแผนที่ อยู่รอด 9,951 vs 6,548 ticks แต่เหลือ 2–21 ตัว
บทเรียน: ต้องทำ pilot ก่อน pre-register และเลือกตัวชี้วัดที่ไม่ปนเวลาอยู่รอด

### ตรวจรับ
`scripts/acceptance_v1_2.py` → **9/9** · รอบแรกค้าง: ลูปหาจุด save วนไม่จบเมื่ออาณานิคมล่มก่อน → ใส่ขอบเขต
ตรวจตัวเลขในรายงานกับข้อมูลรายแผนที่: แก้ 1 จุด (ช่วงประชากรที่รอด 50–90 → 58–77)

## 2026-11-25 — v1.2.1: แก้ viewer crash (KeyError Task.GUARDING)

- **อาการ:** `antkingdom run --config configs/society.toml` ล่มกลางทาง: `KeyError: <Task.GUARDING: 5>` ใน `_draw_ants`.
- **สาเหตุ:** ราชินี rebalance บทบาทขณะมดอยู่ในรัง ทหารที่ถูกเปลี่ยนเป็นมดงานยังถือ task GUARDING ค้าง 1 tick; ตารางสี `TASK_COLOURS` มีเฉพาะ task ของมดงาน. ไม่กระทบ simulation/ผลทดลอง (เป็นแค่การวาด).
- **แก้:** `TASK_COLOURS.get(...)` + test `test_any_role_with_any_task_can_be_drawn` (ทุก role × ทุก task). ยืนยัน: รันฉากเดิม 3,000 frames ผ่าน; pytest 267 passed.
- **บทเรียน:** test ของ viewer วาดเฉพาะสถานะที่ 'ควรเกิด' — ควรวาดทุกคู่ role × task เพราะสถานะผสมเกิดได้ช่วงเปลี่ยนบทบาท.

## 2026-11-25 — Pilot ปรับความโหดของผู้ล่า (exploratory, seed 101–105) → พบ "การล้อมรัง"

- **สคริปต์:** `scripts/pilot_society.py` · 6 ชุดค่าผู้ล่า (v120 → 1 ตัว/รัศมีไล่ 3) × 4 เงื่อนไข (E1 ทหาร 0/0.2, E2 ราชินีปิด/เปิด) × 5 seed = 120 รัน · ไม่แตะ seed 1–10
- **คำสั่ง:** `uv run python scripts/pilot_society.py` (~15 นาที, 10 workers) · ผล: [results/pilot-summary.md](results/pilot-summary.md), [results/pilot-runs.csv](results/pilot-runs.csv)
- **สิ่งที่ผิดสังเกต:** ไม่มีทหาร: ผู้ล่า 3 ตัวฆ่าพอ ๆ กับ 1 ตัว (~105) · ทหาร/ราชินีทำให้ตาย *มากขึ้น* ในเกือบทุกชุด
- **ตรวจกลไก (seed 101, E1 ไม่มีทหาร):** ตั้งแต่ tick ~2,000 ทุกอย่างหยุด — ตายคงที่ อาหารคงที่ ถึง tick 10,000
  - ผู้ล่ายืนขยับไปมา (49,47)↔(50,47)↔(51,47) ติดขอบรัง 3×3 ตลอด 8,000 ticks
  - มดก้าวออกจากรัง 1 ช่อง → เห็นผู้ล่า (≤5) → หนีกลับ tick ถัดไป; ผู้ล่ามีเหยื่อในรัศมีไล่ตลอดจึงไม่เดินจากไป
  - มดขยับก่อนผู้ล่า (ACT ก่อน PREDATORS) จึงกลับเข้ารังทันทุกครั้ง → ไม่มีใครตาย ไม่มีใครออกหาอาหาร
- **ข้อสรุป:** เป็น **ข้อบกพร่องของการออกแบบ (ADR 0013)** ไม่ใช่เรื่องตัวเลข — "รังปลอดภัย + หนีเมื่อเห็น + ไล่ตัวที่ใกล้สุด" ทำให้เกิด
  การล้อมรังถาวร ปรับ `max_predators`/`chase_radius` แก้ไม่ได้ · ผล v1.2.0 (seed 1–10) น่าจะได้รับผลแบบเดียวกัน (การตายหยุดเมื่อถูกล้อม) — ต้องเปิดเผยในรายงาน
- **สถานะ:** หยุด pilot รอเจ้าของโครงการเลือกวิธีแก้กลไก (เปลี่ยนความหมายของการทดลอง = การตัดสินใจใหญ่)

### เจ้าของโครงการเลือก: ผู้ล่ายอมแพ้แล้วจากไป → ADR 0013 rev 2
- **โค้ด:** `danger.give_up_ticks` (0 = ไม่ยอมแพ้ = v1.2.0) · `Predator.idle_ticks/left` · `PredatorPack.give_up()` · event `PREDATOR_LEFT` · metric `predators_left` · viewer แสดงจำนวนที่จากไป
- **tests:** +6 (การล้อมจบลงเมื่อครบเวลา, การฆ่ารีเซ็ตนาฬิกา, ปิด = ไม่มีใครจากไป + fingerprint เดิม, snapshot v1.2.0 โหลดได้, save/resume เมื่อเปิด, hash v1.2.1 ที่ pin ไว้) → **273 passed**, ruff ผ่าน
- **ปัญหาที่เจอเอง:** เพิ่มฟิลด์ config อย่างเดียวทำ hash ของ v1.2.0 เปลี่ยน (state_hash ใส่ config ของ danger เป็น JSON) — ตรวจพบเพราะรัน 4 รันจาก `society-runs.csv` เทียบ hash: 3/4 ไม่ตรง (เฉพาะเงื่อนไขที่มีผู้ล่า) · `git stash` ยืนยันว่าโค้ดเดิมตรง 4/4 → ตัดฟิลด์ออกจาก hash เมื่อเป็น 0 → ตรง 4/4 · pin hash สั้นไว้ใน test
- **ตรวจว่า v1.2.0 โดนการล้อมจริง (seed 1–2, กลไกเดิม, ข้อมูลที่เผยแพร่แล้ว):** E1 ไม่มีทหาร: หาอาหารครั้งสุดท้าย tick 1,070/950, ถูกล่าครั้งสุดท้าย 1,120/1,070 → นิ่ง ~8,900 ticks · E2 ราชินีปิด seed 1: อาหารหยุดที่ 1,530 แต่ยังตายต่อถึงล่มที่ 6,008 (ทหารยังออกไปสู้)
- **Pilot รอบ 2:** `give_up_ticks` ∈ {100, 300} × `max_predators` ∈ {1, 2, 3} (chase 6, spawn 300 ตามเดิม) · seed 101–105 · ผลที่ `runs/pilot2/`

### Pilot รอบ 2 และ 3
- **รอบ 2** ([results/pilot2-summary.md](results/pilot2-summary.md)): การล้อมหายแล้ว (ฆ่าครั้งสุดท้ายที่ tick ~7,500–9,600 แทน ~1,000) แต่ตาย 180–199/200 → ยังชนเพดาน · `max_predators` แทบไม่มีผลเมื่อ give-up 100 (p3g100 = p2g100) เพราะผู้ล่าจากไปก่อนจะสะสมได้
- **รอบ 3** ([results/pilot3-summary.md](results/pilot3-summary.md)): ผู้ล่าครั้งละ 1 ตัว, give-up 100, `spawn_interval` ∈ {600, 1000, 1500} × `chase_radius` ∈ {6, 4} → **รอด 120/120** ·
  ที่ spawn 1000–1500 ราชินีเปิดแทบไม่มีใครตาย (0–5) = ชนพื้น · ที่ spawn 600 ตัวชี้วัดกระจายดีทุกเงื่อนไข
- **เพิ่มเติม:** ทหาร 0.1 ที่ s600c4 / s600c6 (5 seed) → รอดทุกรัน ตาย 151–188
- **เลือก `s600c4`** (`max_predators 1`, `give_up_ticks 100`, `spawn_interval 600`, `chase_radius 4`; ที่เหลือเท่าเดิม):
  ทหาร 0 / 0.1 / 0.2 → อัตราตาย 20.4 / 15.0 / 8.6 ต่อแสน ant-ticks · ราชินีปิด/เปิด 12.9 / 3.9 · ไม่ชนพื้นไม่ชนเพดาน
- **ผลต่อการเลือกตัวชี้วัด:** รอดถึง 10,000 ทุกรัน → "เวลาอยู่รอด" ไม่มีความแปรปรวน ใช้เป็นตัวหลักไม่ได้ · อาหารที่เก็บได้ = 2,000 เกือบทุกรัน (เพดาน) →
  ตัวหลักด้านการล่า = **อัตราตายต่อแสน ant-ticks** · ด้านการหาอาหาร = `ticks_to_half_food` (เหมือน v1.2.0)

## 2026-11-25 — review R2 → "การสังหารหน้ารัง" → R2 ถูกพักไว้โดยไม่อ่าน → ADR 0013 rev 3

- **Review อิสระ (ระหว่าง R2 รัน):** กลไก give-up ถูกต้อง, ปิด = 672ea94 ทุก bit (worktree เทียบ), สคริปต์ตรง ADR 0015 (ต่างเล็กน้อย F5–F8) ·
  **F3 (สูง):** มดที่หนีวิ่งกลับรังผ่านผู้ล่าที่ยืนขวางปากรัง → ผู้ล่าฆ่าทุก ~2 ticks และไม่เคยถึงเวลายอมแพ้ · **F9:** test การล้อมผ่านเพราะกรองมดที่ถูกจับออกเอง
- **ยืนยันเอง (seed 121–125):** ไม่มีทหาร: 78–94% ของการตายอยู่ห่างรัง ≤1 ช่อง, ผู้ล่าตัวเดียวฆ่า 94–110 ตัว
- **เจ้าของเลือก:** แก้การหนี แล้วทำ R3 · ผล R2 ย้ายไป `runs/society_r2_UNREAD/` **โดยไม่เปิดอ่าน** + บันทึก SHA-256 ใน ADR 0015
- **โค้ด (ADR 0013 rev 3):** `danger.flee_avoid` · `Decision.avoid` · `Simulation._keep_clear` — ก้าวที่ตกในระยะผู้ล่า (Chebyshev ≤1, ไม่ใช่รัง) ถูกแทนด้วยช่องปลอดภัยที่ใกล้เป้าหมายสุด (หรือไกลผู้ล่าสุดถ้าสำรวจ) · ไม่ดึงเลขสุ่ม
  - รอบแรกยังรั่ว: seed 122 ตาย 62 ตัวหน้ารัง — มด**บนรัง**ข้ามกฎหนีแล้วเดินออกไปหาผู้ล่า → ขยายให้ทุกการเคลื่อนที่ของ worker/scout ที่เห็นผู้ล่าต้องหลบ
  - ผล: ตายหน้ารัง 0 ใน 20/20 รัน · ปิด = R2 ทุก bit (hash เทียบกับ `8e55497`) · pin hash ใน test
- **tests:** แก้ F9 (ไม่กรองแล้ว, ผู้ล่าไล่จริงทุก tick), F10 (ยืนยันว่าจากไปเมื่อครบ), + flee_avoid 6 tests → **280 passed**
- **Pilot รอบ 4** ([results/pilot4-summary.md](results/pilot4-summary.md)): flee_avoid เปิด, spawn 300, give-up 100, ผู้ล่า {2,3,5} × chase {6,8}
  - ผู้ล่า 2/3/5 ได้ผล**เท่ากันทุกตัวเลข** — มีผู้ล่าไม่เกิน 1 ตัวพร้อมกัน (จากไปหลัง ~100, เกิดใหม่ทุก 300)
  - มดงานแทบไม่ถูกจับ (ไม่มีทหาร: ตาย 3–5) — ความเร็วเท่ากัน มดที่เห็นผู้ล่าหนีพ้นเสมอ
  - ผู้ตายส่วนใหญ่คือทหารที่เดินเข้าหาผู้ล่า → ทหาร/ราชินีทำให้ตาย*มากขึ้น* (ทหาร 0.2: 38, ราชินีเปิด: 47)
  - **สรุป:** ไม่มีปุ่มความโหดที่ปรับได้ในแบบจำลองนี้ → ถามเจ้าของโครงการ

### เจ้าของเลือก: ผู้ล่าเร็วกว่ามด + (ข้อเสนอของเจ้าของเอง) ผู้ล่ามีค่าความอิ่ม → ADR 0013 rev 4
- commit `395a6ef` = flee_avoid (checkpoint ก่อนเปลี่ยนต่อ)
- **โค้ด:** `danger.sprint_interval` (ทุก N ticks ก้าวเพิ่ม 1 ก้าว → ความเร็ว 1 + 1/N, ดึงเลขสุ่ม 2 ตัวต่อก้าว ตารางขึ้นกับ tick อย่างเดียว) ·
  `danger.satiety_kills` (กินครบแล้วอิ่ม → จากไป, event `reason: full`, metric `predators_full`) · ทั้งคู่ 0 = ปิด และไม่อยู่ใน hash
- **ปัญหาที่เจอเอง:** แทรกบรรทัด satiety ผิดที่ใน fingerprint ทำให้ตัวนับ idle ของ give-up หลุดจาก hash → test hash R2 ที่ pin ไว้จับได้ทันที → แก้
- **tests:** +4 (sprint ตามตาราง + เลขสุ่มไม่ขึ้นกับมด, อิ่มแล้วจากไป, ปิด = ไม่อิ่ม, save/resume เมื่อเปิดทุกอย่าง + เหตุผลใน event) → **284 passed**
- **Pilot รอบ 5:** sprint {2, 4} × satiety {5, 10, 20} · spawn 300 · ผู้ล่าสูงสุด 2 · chase 6 · give-up 100 · flee_avoid เปิด
- **ผลรอบ 5** ([results/pilot5-summary.md](results/pilot5-summary.md)): ผู้ล่า**ทุกตัวกินครบโควตา** — ตาย ≈ จำนวนรอบที่มา × satiety (~28 × 5 ≈ 140, × 10 ≈ 190) ·
  ทหาร/ราชินีแทบไม่เปลี่ยนผล (141 / 128 / 136) = เพดานแบบซ่อน: ผลถูกกำหนดโดยตารางเวลา ไม่ใช่พฤติกรรมอาณานิคม · เร็ว 1.25× ก็พอให้กินครบภายใน 100 ticks
- **รอบ 6:** หาช่วงกลางระหว่างรอบ 4 (จับไม่ได้) กับรอบ 5 (จับครบเสมอ) — sprint {4, 8, 16} × give-up {50, 100}, satiety 10 · เพิ่มคอลัมน์ "สัดส่วนที่จากไปเพราะอิ่ม"
- **ผลรอบ 6** ([results/pilot6-summary.md](results/pilot6-summary.md)): **sp16g50** (sprint 16 = เร็ว 1.0625 เท่า, give-up 50, satiety 10) —
  ไม่มีทหาร 87 ± 8, ทหาร 0.1 91 ± 20, ทหาร 0.2 72 ± 19, ราชินีปิด 85 ± 19, ราชินีเปิด 69 ± 15 · อิ่มแล้วจากไป 8–21% · รอด 125/125
- **Pre-registration R3:** ADR 0016 + PHASE2 §5.6 + `scripts/experiment_society_r3.py` (แก้ F6–F8 จาก review) · smoke test บน seed 101–103 เท่านั้น · เจ้าของอนุมัติ
