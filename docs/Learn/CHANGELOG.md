# CHANGELOG — เอกสารการเรียนรู้ / Learning docs

รูปแบบตาม [Keep a Changelog](https://keepachangelog.com/) · ใช้ [Semantic Versioning](https://semver.org/)
นโยบายว่าเมื่อไหร่ขึ้นเลขไหน อยู่ใน [README.md](README.md)

---

## [2.7.0] — 2026-11-28

### เพิ่ม / Added

- **StepByStep/07-reinforcement-learning.html** — v1.5.0: ตัวเลือกระดับสูงที่แสดงกฎได้ครบ, PPO ภาษาคน, สมอง greedy ติดวงวน → สมองที่สุ่ม,
  โศกนาฏกรรมของส่วนรวมจากรางวัลรายตัว (ตารางรังผสม), equivalence test (TOST) และผล H13–H15
- **index.html** — การ์ด Phase 4 / v1.5.0 · แถว Phase 4 ในแผนระยะยาวเปลี่ยนตาม ADR 0024

### แก้ / Changed

- **06-evolution.html** — ลิงก์ไปบทถัดไป

---

## [2.6.0] — 2026-11-27

### เพิ่ม / Added

- **StepByStep/06-evolution.html** — v1.4.0: genome ที่แตะได้เฉพาะการตัดสินใจ, fitness ที่ถูกโกงได้ ("ไม่พักเลย" ใน episode สั้น),
  แผนที่ฝึก/ตรวจ/ทดสอบ, random search เป็นคู่เทียบ, การจำลองกรณีไม่มีผลที่จับกฎตัดสินผิดก่อนรัน, ผล H10–H12 และสิ่งที่มันเรียนรู้
- **index.html** — การ์ด Phase 3 / v1.4.0 · แถว Phase 3 ในแผนระยะยาวเปลี่ยนตาม ADR 0019

### แก้ / Changed

- **05-rerun.html** — ลิงก์ไปบทถัดไป

---

## [2.5.0] — 2026-11-26

### เพิ่ม / Added

- **StepByStep/05-rerun.html** — v1.3.0: อัตราแทนยอดสะสม, ปิดผนึกผลโดยไม่อ่าน, จัดประเภทการตายทุกราย,
  "ไม่มีปุ่มให้ปรับ" คือผลการค้นพบ, การแก้บั๊กคือโค้ดใหม่, ลำดับ audit → gate → ประกาศ → รัน, R5 และผล R2–R4 ที่เปิดผนึก
- **index.html** — การ์ด v1.3.0

### แก้ / Changed

- **04-society.html** — กล่อง "ภายหลัง" ชี้ไปผล R5 และลิงก์ไปบทถัดไป · **03-communication.html** — ลิงก์ไปบทถัดไป

---

## [2.4.0] — 2026-11-25

### เพิ่ม / Added

- **StepByStep/04-society.html** — v1.2.0: การประกาศการทดลองล่วงหน้า, บทบาทที่แจกโดยไม่ใช้เลขสุ่ม,
  ผู้ล่าและรังที่ปลอดภัย, ราชินีที่ตั้ง priority แต่ไม่สั่งมดรายตัว, ผลการทดลองตามที่ประกาศ และเหตุที่ต้องอ่านอย่างระวัง
- **index.html** — การ์ด v1.2.0

---

## [2.3.0] — 2026-11-24

### เพิ่ม / Added

- **StepByStep/03-communication.html** — Phase 2 v1.1.0: stigmergy และ gradient, บั๊กการบวกสะสม,
  ข้อความช้า 1 tick, กลุ่มควบคุมที่เท่ากับ Phase 1 ทุก bit, ผลการทดลอง 40 รันด้วย paired t-test,
  และกล่องอธิบายว่ากฎที่ประกาศล่วงหน้าไม่ผ่านเพราะอะไร
- **Spec/PHASE2.md** — freeze พร้อมการตัดสินใจ A A A
- **index.html** — หมวด Phase 2

---

## [2.2.0] — 2026-11-24

### แก้ไข / Corrected

- **01-config-engine.html** — บทเรียนเคยสอนว่า COLLECT ต้องมาก่อน `tick += 1` ซึ่งผิด (metric ติดป้ายเร็วไป 1 tick)
  reviewer อิสระตอนปิด Phase 1 เป็นคนพบ ใส่กล่องแก้ไขที่อธิบายทั้งความผิดและบทเรียนที่ได้

### หมายเหตุ / Note

- M1.3–M1.8 ดำเนินการโดย Claude จนจบเป็น release v1.0.0 เอกสารของงานส่วนนี้อยู่ที่ `docs/Project/`
  (PLAN, WIP, WORKLOG, TEST_REPORT, REPORT, USER_GUIDE) ไม่ใช่บทเรียน StepByStep

---

## [2.1.0] — 2026-11-18

### เพิ่ม / Added

- **StepByStep/02-world-grid.html** — M1.2 ในรูปแบบ "วิธีคิด": โลกสองชั้น, พิกัด [y,x],
  สายพานสร้างโลก 5 ขั้น (โค้ดระบายสี), flood fill / BFS เป็นพื้นฐานของ A*, กฎอนุรักษ์อาหาร,
  oracle test, และ **กรณีศึกษา percolation threshold** ที่ค้นพบระหว่างตรวจบทเรียน
- **docs/decisions/0001-grid-indexing.md**, **0002-food-only-on-reachable-cells.md** — ADR สองฉบับแรก
- **scripts/show_world.py** — พิมพ์แผนที่เป็นตัวอักษร เพื่อสังเกตโลกก่อนมีกราฟิก

### โค้ด / Code (M1.2 implemented — 70 tests)

- การตัดสินใจ **B**: `load_config` ปฏิเสธไฟล์ที่ขาดฟิลด์ใด ๆ พร้อมบอกชื่อแบบ dotted path
- `world/grid.py`, `world/generator.py` — โลก, การสร้างโลกแบบ deterministic, การเข้าถึง
- `core/engine.py` — สร้างโลกตอนเริ่ม, ใส่โลกใน state hash, `check_invariants()`, metric `food_in_world`
- test ใหม่: 36 (world) + 4 (engine) + 3 (config) + 1 (architecture: `world/` ห้ามรู้จักมด)
- spatial index ย้ายไป M1.3 (ยังไม่มีมดให้ index)

### เปลี่ยน / Changed

- M1.1: บันทึกว่าผู้เรียนเลือก **B** สำหรับเรื่อง default ของ config

### ตัดสินใจแล้ว / Decided

- **เพดานความหนาแน่นกำแพง = 0.35 (B)** โดยผู้เรียน — ต่ำกว่า percolation threshold (~0.41)
  บันทึกเป็น **ADR 0003** · `WorldConfig.obstacle_density` เปลี่ยนจาก `le=0.6` เป็น `le=0.35`
  · test ของโลกย้ายมาตรวจที่ค่าเพดาน 0.35 · เพิ่ม test ว่า 0.36 ถูกปฏิเสธ (รวม **71 tests**)
- บทเรียน M1.2 ข้อทดลอง 3 เปลี่ยนเป็น "เดินไปที่เพดาน แล้วลองข้าม" — เห็นการค้นพบกลายเป็นกฎที่ระบบบังคับเอง

---

## [2.0.0] — 2026-11-18

### เปลี่ยนแบบ breaking / Breaking change — บทบาทและรูปแบบหลักสูตร

- **Claude เขียนโค้ด ผู้เรียนเป็น architect / researcher** — เป้าหมายคือเข้าใจ AI/ML และ system design
  ไม่ใช่ความคล่องในการเขียน Python ผู้เรียนต้อง *อ่านโค้ดออก* แต่ไม่ต้องเขียนเอง
  เรื่องเล็ก Claude ตัดสินเอง เรื่องใหญ่ถามผู้เรียน
  *Claude implements; the learner is architect/researcher. Code literacy, not authorship.*
- **รูปแบบบทเรียน A→B→C (v1.4.0) ถูกแทนด้วยรูปแบบ "วิธีคิด" 10 หัวข้อ** — ดู README
- **StepByStep/01-config-engine.html** เขียนใหม่ทั้งหน้า: ปัญหา → ภาพรวมระบบ → แนวคิด 4 ข้อ →
  ตารางการตัดสินใจ → แผนที่โค้ด (engine.py ฉบับย่อระบายสี) → กรณีศึกษาจาก config ที่ผู้เรียนเขียนเอง →
  test เป็นภาษาคน → การทดลอง → คำถาม 5 ข้อ

### โค้ด / Code (M1.1 implemented)

- เขียน `core/engine.py` และ test 4 ไฟล์ — **26 tests ผ่าน** (บทเรียนเดิมเขียนว่า 15 ซึ่งนับผิด)
- รีวิวและแก้ไฟล์ที่ผู้เรียนเขียน: เพิ่ม `food_per_cluster` ที่หายจาก model, ลบ `from tabnanny import check`,
  ลบตัวอักษรเกินใน protocols.py, แก้ `target_fps` → `target_tps` และแยกบรรทัด
  `energy_rest_gain` / `return_energy_ratio` ที่ถูกรวมกันใน `configs/default.toml`

### รอตัดสินใจ / Pending decision

- ฟิลด์ที่ไม่ได้ระบุในไฟล์ config ควรใช้ค่า default หรือไม่ (A / B / C) — ดูบท M1.1 หัวข้อ 6

---

## [1.4.0] — 2026-08-08

### เปลี่ยน / Changed

- **เปลี่ยนรูปแบบบทเรียนที่มีการเขียนโค้ด จาก "ให้โจทย์แล้วปล่อย" เป็น "สอนทีละบรรทัด"**
  ทุกไฟล์เดินตามจังหวะ **A → B → C**
  *Coding chapters changed from "here are the TODOs, good luck" to guided teaching. Every file follows an A → B → C rhythm.*
  - **A · โครงที่ต้องเตรียม** — โครงเปล่าพร้อม `TODO(1)…TODO(n)` เห็นภาพรวมไฟล์ก่อน
  - **B · เติมทีละ TODO** — บอกว่าใส่ตรงไหน ใส่อะไร (โค้ดจริง) และ *ทำไมต้องเป็นแบบนั้น*
  - **C · ไฟล์สมบูรณ์** — กล่อง collapse/expand แสดงทั้งไฟล์ **ระบายสีตามลำดับที่สร้าง** พร้อม legend
- **StepByStep/01-config-engine.html** — เขียนใหม่ทั้งหน้าตามรูปแบบใหม่
  models.py 6 stages · loader.py 4 stages · rng.py 4 stages · engine.py 7 stages
  โค้ดทั้งหมดให้มาแบบสมบูรณ์พร้อมคำอธิบายเหตุผลรายจุด ไม่ใช่ `NotImplementedError` อีกต่อไป

### เพิ่ม / Added

- **assets/style.css** — ระบบ staged code: `pre.staged` + `.stage.s1…s7` (แถบสี + พื้นหลังอ่อน),
  `.legend` สำหรับคำอธิบายสี, `details.filepreview` สำหรับกล่องเปิด/ปิดดูไฟล์เต็ม
  สีเป็นค่าคงที่ไม่ผูกกับธีม เพราะพื้นหลังของ `pre` เป็นสีเข้มทั้งใน light และ dark

---

## [1.3.0] — 2026-08-02

### เพิ่ม / Added

- **StepByStep/01-config-engine.html** — M1.1: Pydantic config models (frozen + `extra="forbid"`),
  TOML loader, `RandomSource` ที่เป็นเจ้าของความสุ่มเพียงตัวเดียวและ save/restore stream ได้,
  `MetricSink`/`EventSink` protocols พร้อม null objects, และ `Simulation` ที่มี tick pipeline 6 เฟส
  รูปแบบ skeleton + `TODO` (ผู้เรียนเติม logic) แต่ **test ให้มาเต็ม 15 ตัว**
  *M1.1 delivered as skeleton + TODO, with all 15 tests given in full as the specification.*
  - รวม `tests/test_architecture.py` ที่บังคับกฎ 3 ข้อ: ห้าม RNG ทั่วโลก, ห้าม pygame นอก `render/`,
    ห้ามอ่านนาฬิกาใน simulation logic

### เปลี่ยน / Changed

- **StepByStep/index.html** — M1.0 เป็น ✅ เสร็จแล้ว, ปลดล็อกการ์ด M1.1

---

## [1.2.0] — 2026-08-01

### เปลี่ยน / Changed

- **ทุกหน้า HTML เป็นสองภาษา TH/EN แบบ side-by-side** — ไทยซ้าย อังกฤษขวา เรียงตรงกันทีละย่อหน้า
  ไม่ต้องกดสลับภาษา อ่านเทียบได้ทันที
  *All HTML pages are now bilingual: Thai left, English right, paragraph-aligned. No toggling required.*
  - `StepByStep/index.html`, `StepByStep/00-setup.html`
  - `Reference/architecture.html`, `Reference/patterns.html`, `Reference/debugging.html`
- **assets/style.css** — เพิ่มระบบ layout สองภาษา: `.bi` (สองคอลัมน์ + เส้นคั่น),
  `.en` แบบ inline สำหรับเซลล์ตาราง/รายการ/หัวข้อ, จอแคบกว่า 860px จะ stack เป็นคอลัมน์เดียวอัตโนมัติ
  ขยายความกว้างหน้าจาก 900 เป็น 1180px เพื่อรองรับสองคอลัมน์
- **assets/doc.js** — เพิ่มปุ่ม `TH+EN / TH / EN` มุมขวาบน (sticky) สำหรับซ่อนภาษาเมื่ออยากโฟกัส
  ค่าเริ่มต้นคือแสดงทั้งคู่ · จำค่าไว้ใน localStorage

### หลักการที่ยึดในการทำสองภาษา / Bilingual conventions

- **code block ไม่แปลและไม่ทำซ้ำ** — วางเต็มความกว้างนอกคอลัมน์ เพราะคำสั่งมีชุดเดียว
  ส่วน comment ในโค้ดตัวอย่างใช้ภาษาอังกฤษ (ตรงกับที่จะเขียนจริงในโปรเจกต์)
- **ตาราง** — EN ซ้อนใต้ TH ในเซลล์เดียวกัน ไม่แยกเป็นสองตาราง เพื่อให้เทียบแถวต่อแถวได้
- **ภาษาอังกฤษเป็นการแปลคู่ขนาน ไม่ใช่สรุปย่อ** — ความหมายต้องครบเท่ากันทั้งสองฝั่ง

### ยังไม่ได้แปลง / Not yet converted

- `Spec/PHASE1.md`, `README.md`, `Knowledge/README.md` — ยังเป็นภาษาไทยเป็นหลัก
  (markdown ทำ side-by-side ไม่ได้สวยเท่า HTML — จะทำเป็นหัวข้อสองภาษาแทนเมื่อถึงรอบหน้า)

---

## [1.1.0] — 2026-08-01

### เพิ่ม / Added

- **Spec/PHASE1.md** — แปลง prompt "Implement Phase 1" เป็น specification ที่ freeze แล้ว
  พร้อมส่วนเพิ่มเติมของผู้สอน: ข้อกำหนด reproducibility, การแยกชั้นสถาปัตยกรรม,
  baseline metric ที่ต้องเก็บ, และการแก้ข้อขัดแย้ง 3 จุดกับแผนเดิม
- **Reference/architecture.html** — ทิศทางการพึ่งพา, Ports & Adapters, tick pipeline,
  determinism ในฐานะข้อบังคับทางสถาปัตยกรรม, AoS vs SoA, ตารางสิทธิ์การ import, ADR
- **Reference/patterns.html** — design pattern 6 ตัวที่ใช้จริงเรียงตามปัญหา,
  anti-pattern 7 ข้อที่ห้ามทำ, SOLID ในบริบทของโปรเจกต์นี้
- **Reference/debugging.html** — invariant, determinism bisect ด้วย state hash,
  การย่อ repro, pdb, cProfile, กับดักของ NumPy/pygame, checklist 8 ข้อ
- **README.md** — ภาพรวมระบบเอกสาร 4 ชนิด, นโยบายเวอร์ชัน, วงจรการทำงานต่อ milestone

### เปลี่ยน / Changed

- **StepByStep/index.html** — ปรับแผน Phase 1 จาก 6 เป็น 9 milestone (M1.0–M1.8)
  หลังรวม requirement จาก Spec: แยก pathfinding เป็น M1.4 เอกเทศ,
  แยก visualization เป็น M1.7 (ทำเป็นอย่างสุดท้ายตาม spec), เพิ่ม M1.8 สำหรับตรวจรับและเก็บ baseline

---

## [1.0.0] — 2026-08-01

### เพิ่ม / Added

- **StepByStep/index.html** — สารบัญ, roadmap 10 เฟส, การ์ด milestone
- **StepByStep/00-setup.html** — M1.0 ตั้งค่าสภาพแวดล้อม: uv, Python 3.12, venv,
  dependency ของ Phase 1, git พร้อม error case 6 เคสที่เจอบ่อยบน Windows
- **StepByStep/assets/** — style.css (ธีม light/dark, ไม่มี CDN),
  doc.js (ปุ่ม copy คำสั่ง, checklist ที่จำสถานะใน localStorage)
- **Knowledge/README.md** — โครงสร้าง knowledge base + template บันทึก error case

---

## ยังไม่ปล่อย / Unreleased

- StepByStep/01 — M1.1 Config, RNG และ Engine loop (รอ M1.0 เสร็จ)
- Reference/testing.html — กลยุทธ์การเขียน test สำหรับ simulation (property-based, oracle, golden master)
- Reference/rl-primer.html — MDP, reward design, การอ่านกราฟ training (ก่อน Phase 4)
