# CHANGELOG — เอกสารการเรียนรู้ / Learning docs

รูปแบบตาม [Keep a Changelog](https://keepachangelog.com/) · ใช้ [Semantic Versioning](https://semver.org/)
นโยบายว่าเมื่อไหร่ขึ้นเลขไหน อยู่ใน [README.md](README.md)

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
