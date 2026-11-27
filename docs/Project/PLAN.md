# แผนโครงการ — Ant Kingdom AI Sandbox

> เอกสารนี้คือ "แผนแม่บท" เขียน**ก่อน**ลงมือ และแก้เมื่อแผนเปลี่ยนเท่านั้น (ทุกครั้งที่แก้จะบันทึกใน WORKLOG)
> สถานะปัจจุบันดูที่ [WIP.md](WIP.md) · สิ่งที่ทำไปแล้วดูที่ [WORKLOG.md](WORKLOG.md)

## 1. เป้าหมาย

สร้าง simulation อาณาจักรมด 2D ที่ใช้เป็น **แท่นทดลอง AI/ML** ได้จริง:
รันซ้ำได้ผลเดิม (reproducible), วัดผลได้, อธิบายพฤติกรรมได้, และต่อยอดไปสู่ reinforcement learning ได้โดยไม่รื้อ

## 2. ขอบเขตของ release นี้: v1.0.0 = Phase 1 ครบ

นิยามของคำว่าเสร็จคือ [Spec/PHASE1.md](../Learn/Spec/PHASE1.md) ที่ freeze ไว้ (เกณฑ์ตรวจรับ 11 ข้อ)

| อยู่ในขอบเขต | ไม่อยู่ (เป็น release ถัดไป) |
|---|---|
| โลก grid, รัง, ราชินี, มดงาน, อาหาร, กำแพง | pheromone, การสื่อสาร (Phase 2) |
| A* pathfinding + greedy baseline | genetics, เกิด/ตายตามอายุ (Phase 3) |
| พฤติกรรม rule-based, ความจำตำแหน่งอาหาร | reinforcement learning (Phase 4+) |
| พลังงาน, การพัก, การตาย | การกินอาหารจากคลัง (Phase 6) |
| metrics, event log, decision log ที่อธิบายได้ | หลายอาณานิคม (Phase 8) |
| save/load, headless, กราฟิก pygame-ce, CLI | |

**เหตุผลที่ไม่ทำทุกเฟสรวดเดียว:** หลักการข้อ 3 ของโครงการ — เพิ่ม ML ต่อเมื่อ baseline วัดผลได้แล้ว
Phase 2 จะพิสูจน์ว่า pheromone "ดีขึ้น" ได้ก็ต่อเมื่อมีตัวเลขของ Phase 1 ที่เชื่อถือได้ไว้เทียบ

## 3. กระบวนการทำงาน (ต่อ 1 milestone)

```
PLAN       ออกแบบ + ตัดสินใจ → บันทึกเป็น ADR ใน docs/decisions/
IMPLEMENT  เขียนโค้ด + test ไปพร้อมกัน
TEST       uv run pytest · uv run ruff check . · benchmark
FIX        แก้จนผ่านทั้งหมด บันทึกบั๊กที่น่าสนใจลง WORKLOG
RECORD     อัปเดต WIP.md, WORKLOG.md, TEST_REPORT.md → git commit
```

จบทุก milestone แล้ว: **REVIEW** (ให้ agent อีกตัวที่ไม่เห็นงานมาก่อนตรวจโค้ดอย่างอิสระ) → **FIX** →
**ACCEPT** (ไล่เกณฑ์ 11 ข้อพร้อมหลักฐาน) → **DEPLOY** (ติดตั้งและรันบนเครื่องจริง, tag `v1.0.0`)

## 4. Milestones

| ID | เนื้อหา | ผลลัพธ์ที่ตรวจได้ |
|----|--------|------------------|
| M1.0 | สภาพแวดล้อม | ✅ เสร็จ |
| M1.1 | Config, RNG, Engine loop | ✅ เสร็จ (commit `31f50e5`) |
| M1.2 | World grid | ✅ เสร็จ (commit `31f50e5`) |
| M1.3 | Entities: มดงาน ราชินี อาณานิคม การเคลื่อนที่ | มดเกิดที่รัง เดินได้ ไม่ทะลุกำแพง |
| M1.4 | Pathfinding: A* + greedy + path cache | A* ให้เส้นทางสั้นสุดเทียบกับ oracle |
| M1.5 | พฤติกรรม rule-based + ความจำ + พลังงาน/ตาย + decision log | มดขนอาหารกลับรังได้ครบวงจร |
| M1.6 | Metrics, event log, save/load, CLI, headless | รัน headless ได้ไฟล์ผลลัพธ์, save/load ให้ผลเท่ารันรวดเดียว |
| M1.7 | กราฟิก pygame-ce + side panel + คีย์ลัด | เปิดหน้าต่างดูและควบคุมได้ |
| M1.8 | ตรวจรับ, benchmark, baseline, รายงาน, deploy | ✅ เสร็จ — 11/11, tag `v1.0.0` (commit `7dd7ebe`) |

### Phase 2 — การสื่อสารและสังคม (spec: [Spec/PHASE2.md](../Learn/Spec/PHASE2.md), สถานะ: ✅ เสร็จ — v1.1.0, v1.2.0)

ปล่อยเป็น 2 release เพื่อเปลี่ยนทีละตัวแปร: **v1.1.0** เพิ่มเฉพาะ "การแบ่งปันข้อมูล" บนโลกเดิม
(pheromone + สัญญาณ) แล้ววัดเทียบ baseline ของ Phase 1 บน seed เดียวกัน; **v1.2.0** จึงเปลี่ยนโลกและประชากร
(ผู้ล่า, บทบาท, ราชินี)

| ID | เนื้อหา | release |
|----|--------|---------|
| M2.1 | ชั้น pheromone: วาง/ระเหย/hash/snapshot/overlay | v1.1.0 |
| M2.2 | วาง trail ขณะขนกลับ + ตาม trail; ปิดแล้วเท่ากับ Phase 1 ทุก bit | v1.1.0 |
| M2.3 | ระบบข้อความ: คิว → inbox, FOOD_FOUND, บันทึกทุกสัญญาณ, metric | v1.1.0 |
| M2.4 | การทดลอง 4 เงื่อนไข × 5 seeds × 2 รัศมี, review, acceptance, release | v1.1.0 |
| M2.5 | บทบาท scout / soldier + quota | v1.2.0 |
| M2.6 | ผู้ล่า + DANGER / NEED_HELP / PROTECT_QUEEN | v1.2.0 |
| M2.7 | ราชินี: กฎ priority + compliance metric | v1.2.0 |
| M2.8 | viewer ครบ, การทดลอง, review, acceptance, release | v1.2.0 |

**ความเสี่ยงเฉพาะ Phase 2:** (1) baseline ของ Phase 1 แข็งแรงมาก (A\* + ความจำสมบูรณ์) pheromone อาจไม่แสดงประโยชน์ —
เป็นข้อค้นพบที่ต้องรายงานตรง ๆ ไม่ใช่ปรับจนได้ผล; (2) ฟีเจอร์ที่ "ปิด" แอบดึงเลขสุ่มแล้วทำให้ Phase 1 reproduce ไม่ได้ —
กันด้วย test เทียบกับ hash ของ `7dd7ebe`; (3) มดตามแต่ trail จนไม่สำรวจ — วัดด้วย coverage ที่ tick 1,000

### Phase 3 — วิวัฒนาการ: ML ตัวแรก (spec: [Spec/PHASE3.md](../Learn/Spec/PHASE3.md), สถานะ: ✅ เสร็จ — v1.4.0)

**แผนเปลี่ยน (2026-11-26, [ADR 0019](../decisions/0019-phase3-scope.md)):** roadmap เดิมให้ Phase 3 เป็น persona + เกิด-แก่-ตาย + genetics ในโลก
เจ้าของโครงการเลือกทำ **การเรียนรู้ก่อน**: ให้อัลกอริทึมวิวัฒนาการหาค่าพฤติกรรมที่ผมเคยตั้งด้วยมือ โดยหน่วยที่ถูกคัดเลือกคืออาณานิคมทั้งรัง
ส่วนเกิด-แก่-ตายในโลกเลื่อนเป็น Phase 3b (ไม่บังคับ) · การทดลองต่อเรื่องทหาร (REPORT §27) พักไว้ · จบ Phase 3 แล้วไป Phase 4 (RL)

**คำถามหลัก:** genome ที่วิวัฒน์มาชนะค่าที่ตั้งด้วยมือ บนแผนที่ที่ไม่เคยเห็นไหม

| ID | เนื้อหา | ผลลัพธ์ที่ตรวจได้ |
|----|--------|------------------|
| M3.1 ✅ | Genome: รายการยีน + ช่วงค่า, แปลง genome ↔ config, ห้ามแตะฟิสิกส์ ([ADR 0020](../decisions/0020-genome.md)) | genome ของค่าตั้งมือ = v1.3.0 ทุก bit |
| M3.2 ✅ | Fitness + ตัวประเมินแบบขนาน, seed 3 ชุด (ฝึก 201+ / ตรวจ 301+ / ทดสอบ 401+), pilot เลือกความยาว episode = 1,200 ticks | ประเมินซ้ำได้คะแนนเดิม · รู้ขนาดสัญญาณรบกวน |
| M3.3 ✅ | วงวิวัฒนาการ (selection + mutation) + random search งบเท่ากัน + learning curve ([ADR 0022](../decisions/0022-evolution-algorithm.md)) | fitness ชุดฝึกดีขึ้นตามรุ่น · seed เดียวกันให้ผลเดิม |
| M3.4 ✅ | การทดลองที่ประกาศล่วงหน้าบน seed ทดสอบ (H10–H12, [ADR 0023](../decisions/0023-evolution-experiment-preregistration.md)), ตรวจพฤติกรรมผู้ชนะ, review, ตรวจรับ, บทเรียน 06, release | v1.4.0 |
| (3b) | traits รายตัว + เกิด-แก่-ตาย + สืบทอดในโลก | ตัดสินใจหลัง M3.4 |

**สิ่งที่ engine ไม่ต้องเปลี่ยน:** genome คือค่า config ชุดหนึ่ง การประเมิน = การรัน simulation ตามปกติ โค้ดใหม่อยู่ในแพ็กเกจใหม่ `evolution/`
(genome, fitness, วงวิวัฒนาการ) และสคริปต์ทดลอง

**ความเสี่ยงเฉพาะ Phase 3:** (1) **fitness ถูกโกง** — วิวัฒนาการจะหารูรั่วของโลกหรือของตัวคะแนนเจอก่อนเรา → เปิดดูพฤติกรรมของผู้ชนะก่อนเชื่อคะแนน
และ genome แตะฟิสิกส์ไม่ได้ (test); (2) **overfitting** กับ seed ชุดฝึก → ตัดสินบน seed ทดสอบที่แตะครั้งเดียว; (3) **สัญญาณรบกวน** ระหว่างแผนที่กลบผลของยีน →
เฉลี่ยหลาย seed + paired; (4) **เวลาคำนวณ** (1 การรันเต็ม ≈ 34 s) → pilot เลือก episode / ประชากร / จำนวนรุ่น ให้หนึ่งรอบจบใน ~30 นาที;
(5) วิวัฒนาการไม่ชนะ random search → รายงานตรง ๆ เป็นผลการค้นพบ

**เจ้าของตัดสินแล้ว (2026-11-26, [ADR 0021](../decisions/0021-fitness-environment-seeds.md)):** fitness = อาหารที่เก็บได้เมื่อจบ episode (F1) ·
ฝึกในโลกที่ไม่มีผู้ล่า (E1, `default.toml`, 5 ยีน) · ความยาว episode เลือกจาก pilot ใน M3.2: ต้องไม่ชนเพดานอาหาร 2,000
และยาวกว่าหนึ่งช่วงพลังงานของมด (~770 ticks) ไม่อย่างนั้น "ไม่ต้องพักเลย" จะเป็นคำตอบที่ดีที่สุด

### Phase 4 — Reinforcement learning: สมองมดที่เรียนรู้เอง (spec: [Spec/PHASE4.md](../Learn/Spec/PHASE4.md), สถานะ: 🟡 กำลังทำ — M4.1–M4.2 เสร็จ — v1.5.0)

**เจ้าของตัดสินแล้ว (2026-11-27, [ADR 0024](../decisions/0024-phase4-scope.md)):** RL เรียน **สมองของมดงาน** — network เดียวใช้ร่วมกันทั้ง 200 ตัว
เลือก action ระดับสูง (สำรวจ / ไปหาอาหาร / ตาม trail / กลับรัง / พัก) แทนกฎ 13 ข้อที่เขียนด้วยมือ การเดินยังใช้ A\* ·
เครื่องมือ: **PyTorch + อัลกอริทึมที่เขียนเอง** (dependency เสริม `antkingdom[rl]`)

**คำถามหลัก:** policy ที่เรียนมาเก็บอาหารได้เท่าหรือมากกว่ากฎที่วิวัฒน์แล้ว (`configs/evolved.toml`) บนแผนที่ที่ไม่เคยเห็นไหม

| ID | เนื้อหา | ผลลัพธ์ที่ตรวจได้ |
|----|--------|------------------|
| M4.1 ✅ | ส่วนต่อประสาน: Observation → เลข, action + mask, policy ที่ห่อ network, PyTorch แบบ optional ([ADR 0025](../decisions/0025-learned-brain-interface.md)) | network สุ่มรันครบ episode · ไม่มี torch แล้วของเดิมยังผ่าน · hash เดิมไม่เปลี่ยน |
| M4.2 ✅ | บันไดตรวจสอบ: มด 1 ตัวในโลกเล็ก + เลียนแบบกฎ · เลือกอัลกอริทึมและ reward (ADR 0026) | อัลกอริทึมเรียนงานเล็กได้ · network เลียนแบบกฎได้คะแนนใกล้ baseline |
| M4.3 | ฝึกในโลกเต็ม + learning curve + pilot งบและ hyperparameter (seed ฝึก/ตรวจเท่านั้น) | คะแนนบน seed ตรวจดีขึ้นตามการฝึก · seed เดียวกันให้ผลเดิม |
| M4.4 | การทดลองที่ประกาศล่วงหน้า (H13–H15, ADR 0027), review 3 รอบ, ตรวจรับ, บทเรียน 07, release | v1.5.0 |

**seed:** ฝึก 211–300 · ตรวจ 311–400 · ทดสอบ 431–500 (แตะครั้งเดียว) · ตัววัดผลเดิมของ Phase 3 (อาหารใน 1,200 ticks, โลก E1)

**ความเสี่ยงเฉพาะ Phase 4:** (1) **credit assignment** — 200 ตัว รางวัลมาช้า; (2) **baseline แข็ง** RL อาจเสมอหรือแพ้ → H13 เป็นสองด้าน รายงานตรง ๆ;
(3) **reward ถูกโกง** → ตรวจมดตาย, รันยาว, ดูพฤติกรรมก่อนเชื่อคะแนน; (4) **ลองจนได้** → งบการปรับแต่งบันทึกทั้งหมด seed ทดสอบล็อก;
(5) **รันซ้ำทุก bit ยากขึ้น** เพราะ PyTorch → thread เดียว + deterministic + ไฟล์น้ำหนักมี hash และเปิดเผยข้อจำกัดข้ามเครื่อง

**เรื่องที่จะถามเจ้าของภายหลัง:** จบ M4.2 — RL เริ่มจากศูนย์หรือเริ่มจาก network ที่เลียนแบบกฎ · reward รายตัวหรือทั้งรัง · จบ M4.3 — งบของการทดลอง

## 5. สถาปัตยกรรม

รายละเอียดเหตุผลอยู่ใน [Reference/architecture.html](../Learn/Reference/architecture.html) — สรุปโครงสร้างเป้าหมายของ v1.0.0:

```
src/antkingdom/
├─ config/        Pydantic models + strict TOML loader          (ไม่ import อะไรในโปรเจกต์)
├─ world/         grid 2 ชั้น + generator                        (import config เท่านั้น)
├─ pathfinding/   A*, greedy step, path cache                    (import world)
├─ entities/      Ant, Colony — การแก้สถานะมดอยู่ที่นี่ที่เดียว    (import config, world)
├─ behavior/      perception, policy (pure), navigator, explorer (import ข้างบนทั้งหมด)
├─ core/          engine (tick 6 เฟส), rng, protocols            (ประกอบทุกอย่างเข้าด้วยกัน)
├─ metrics/       sinks: memory, CSV
├─ eventlog/      sinks: JSONL
├─ persistence/   snapshot JSON
├─ render/        pygame-ce — ที่เดียวที่ import pygame
├─ evolution/     genome (Phase 3) — ขับ simulation จากข้างนอก    (import config, core, metrics)
├─ learning/      สมองที่เรียนรู้ (Phase 4): options, features, MLP (NumPy) · torch_*.py = ที่เดียวที่ import torch
└─ cli.py         คำสั่ง antkingdom run / headless / bench / show-world
```

กฎที่บังคับด้วย test (`tests/test_architecture.py`): ความสุ่มมีเจ้าของเดียว · pygame อยู่ใน `render/` เท่านั้น ·
logic ไม่อ่านนาฬิกาจริง · `world/` ไม่รู้จักมด

**หัวใจของการออกแบบ:** policy เป็นฟังก์ชันบริสุทธิ์ `Observation → Decision` (ไม่สุ่ม ไม่แก้สถานะ)
engine เป็นผู้ลงมือ — Phase 4 จึงเปลี่ยนสมองจากกฎเป็น neural network ได้โดยไม่แตะ engine

## 6. อำนาจการตัดสินใจ

เจ้าของโครงการมอบให้ Claude วางแผนและดำเนินการจนจบ โดยมีเงื่อนไข:
ทุกการตัดสินใจที่มีผลต่อความหมายของการทดลองต้องบันทึกเป็น ADR พร้อมทางเลือกและเหตุผล เพื่อให้เจ้าของโครงการตรวจย้อนและกลับคำตัดสินได้

## 7. ความเสี่ยงที่เห็นล่วงหน้า

| ความเสี่ยง | แผนรับมือ |
|-----------|----------|
| Python ช้าเกินเป้า (200 มด × 10,000 ticks < 60 วินาที) | วัดด้วย cProfile ก่อน optimize; ใช้ NumPy ในจุดที่ร้อน |
| save/load ไม่ให้ผลเท่ารันรวดเดียว | test เทียบ state hash ทุกโหมด pathfinding; เก็บสถานะ RNG และเส้นทางของมด |
| อาหารหมดเร็วจน benchmark ไม่มีความหมาย | ปรับปริมาณอาหารตั้งต้น บันทึกเป็น ADR |
| โค้ดกราฟิกทดสอบอัตโนมัติยาก | smoke test ด้วย SDL dummy driver + ให้เจ้าของโครงการลองใช้จริง |

## 8. เอกสารของโครงการ

| ไฟล์ | คืออะไร | อัปเดตเมื่อ |
|------|--------|-----------|
| [PLAN.md](PLAN.md) | แผนแม่บท (ไฟล์นี้) | แผนเปลี่ยน |
| [WIP.md](WIP.md) | กระดานสถานะ: ถึงไหนแล้ว เหลืออะไร | ทุก milestone |
| [WORKLOG.md](WORKLOG.md) | สมุดบันทึกการทดลอง: ทำอะไร ใช้คำสั่งอะไร ได้ผลอะไร เจอปัญหาอะไร | ทุกขั้นตอนสำคัญ |
| [TEST_REPORT.md](TEST_REPORT.md) | ผลการทดสอบ, benchmark, หลักฐานเกณฑ์ตรวจรับ | ทุกครั้งที่รันชุดทดสอบเต็ม |
| [REPORT.md](REPORT.md) | รายงานแบบงานวิจัย: วิธีการ สถาปัตยกรรม ผลการทดลอง ข้อจำกัด | ปิด release |
| [USER_GUIDE.md](USER_GUIDE.md) | วิธีติดตั้งและใช้งาน | ปิด release |
| [../decisions/](../decisions/) | ADR — การตัดสินใจทีละเรื่อง | ทุกการตัดสินใจ |
