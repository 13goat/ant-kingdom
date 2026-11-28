# คู่มือผู้ใช้ — Ant Kingdom AI Sandbox v1.5.0

## 1. ติดตั้ง (ครั้งเดียว)

ต้องมี [uv](https://docs.astral.sh/uv/) อยู่แล้ว (ติดตั้งไปตอน M1.0) จากนั้นที่โฟลเดอร์โปรเจกต์:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/deploy.ps1
```

สคริปต์จะ: ตรวจ lint → รัน test ทั้งหมด → build เป็นไฟล์ wheel → ติดตั้งเป็นคำสั่ง `antkingdom` แบบแยกสภาพแวดล้อม →
ทดลองรันคำสั่งที่ติดตั้งแล้วจากโฟลเดอร์ชั่วคราวนอก repo หากขั้นใดล้ม สคริปต์จะหยุดทันทีและไม่ติดตั้งของที่ยังไม่ผ่าน

หลังติดตั้ง **เปิด terminal ใหม่** แล้วพิมพ์ `antkingdom --version` ได้จากทุกโฟลเดอร์

> ยังไม่อยากติดตั้ง? ในโฟลเดอร์โปรเจกต์ใช้ `uv run antkingdom ...` แทน `antkingdom ...` ได้ทุกคำสั่ง

ถอนการติดตั้ง: `uv tool uninstall antkingdom`

## 2. คำสั่งทั้งหมด

| คำสั่ง | ทำอะไร |
|--------|--------|
| `antkingdom run` | เปิดหน้าต่างดู simulation แบบ real-time |
| `antkingdom headless` | รันโดยไม่มีกราฟิก เขียนผลลงโฟลเดอร์ |
| `antkingdom bench` | วัดความเร็ว และเทียบ A* กับ greedy บนแผนที่เดียวกัน |
| `antkingdom explain --ant 5` | แสดงว่ามดตัวที่ 5 เห็นอะไร เลือกทำอะไร และเพราะอะไร ทุก tick |
| `antkingdom show-world` | พิมพ์แผนที่เป็นตัวอักษร |

ตัวเลือกที่ใช้ได้กับทุกคำสั่ง (ยกเว้น bench ที่มีของตัวเอง):

| ตัวเลือก | ความหมาย |
|---------|---------|
| `--config FILE` | ไฟล์ TOML ของการทดลอง (ไม่ระบุ = ใช้ค่าตั้งต้นที่มากับโปรแกรม) |
| `--seed N` | เปลี่ยน seed — แผนที่และเหตุการณ์ทั้งหมดจะต่างไป แต่ seed เดิมได้ผลเดิมเสมอ |
| `--mode astar\|greedy` | เปลี่ยนวิธีหาเส้นทาง |
| `--ticks N` | จำนวน tick ที่จะรัน |

## 3. หน้าต่างกราฟิก (`antkingdom run`)

```powershell
antkingdom run                    # ค่าตั้งต้น
antkingdom run --explain 5        # ไฮไลต์มดตัวที่ 5 และแสดงเหตุผลของมันใน panel
antkingdom run --seed 7 --mode greedy
antkingdom run --load saves/quicksave.json
```

| ปุ่ม | ทำอะไร |
|------|--------|
| `Space` | หยุด / เล่นต่อ |
| `→` | เดินหน้า 1 tick (ใช้ได้ตอนหยุดอยู่) |
| `+` / `-` | เร่ง / ลดความเร็ว (×2 / ÷2) |
| `S` | บันทึกสถานะลง `saves/quicksave.json` |
| `L` | โหลดสถานะจากไฟล์เดียวกัน |
| `P` | แสดง / ซ่อนชั้น pheromone (เส้นสีฟ้า) |
| `H` | แสดง / ซ่อนคอลัมน์ Legend (คำอธิบายสี) ทางขวาสุด |
| `Esc` | ออก |

**Legend ในหน้าต่าง** (คอลัมน์ขวาสุด) บอกความหมายของทุกสี — ป้ายเป็นภาษาอังกฤษเพราะ font ของ pygame ไม่มีตัวไทย คำแปล:

| ป้าย | ความหมาย |
|---|---|
| floor / wall / nest | พื้น / กำแพง / รัง |
| food (brighter = more) | อาหาร — ยิ่งสว่างยิ่งมาก |
| pheromone trail (brighter = nearer food) | เส้น pheromone — ยิ่งสว่างยิ่งใกล้อาหาร |
| queen | ราชินี |
| exploring / going home | มดที่กำลังสำรวจ หรือเดินกลับรังมือเปล่า (พลังงานต่ำ) |
| going to food | กำลังเดินไปหาอาหารที่เห็นหรือจำได้ |
| resting | กำลังพักที่รัง |
| carrying food | กำลังแบกอาหารกลับรัง (ตัวใหญ่กว่า) |
| scout | มดสอดแนม — สำรวจและประกาศแหล่งอาหารไปไกล ไม่ขนอาหาร (สีม่วงอ่อน) |
| soldier | มดทหาร — เฝ้ารอบรังและสู้กับผู้ล่า (สีแดง) |
| ant being explained | มดที่ panel กำลังอธิบายเหตุผล (`--explain`) — **กรอบเหลือง** |
| predator | ผู้ล่า — สี่เหลี่ยมดำขอบแดง ใหญ่กว่ามด |

**สีบนแผนที่:** พื้นสีน้ำตาลเข้ม · กำแพงสีเทา · รังสีม่วง · ราชินีสีชมพู · อาหารสีเขียว (ยิ่งสว่างยิ่งมาก) ·
**pheromone สีฟ้า** (ยิ่งเข้มยิ่งใกล้อาหาร)

**สีของมด:** ขาว = กำลังสำรวจหรือเดินกลับ · ฟ้า = กำลังไปหาอาหาร · น้ำเงิน = กำลังพัก ·
**ส้มตัวใหญ่ = แบกอาหารอยู่** · กรอบแดง = มดที่กำลังถูกอธิบาย

**Panel ขวา:** tick, ประชากร, อาหารในคลัง, อาหารที่เหลือในโลก, จำนวนที่ตาย, TPS (tick ต่อวินาทีที่วัดได้จริง),
เวลาเฉลี่ยต่อเที่ยว, แหล่งอาหารที่ถูกค้นพบ, ปริมาณ pheromone รวม, ข้อความที่ส่ง/ที่มีผล,
จำนวนมดในแต่ละงาน, เหตุผลล่าสุดของมดที่ถูกอธิบาย, และเหตุการณ์ล่าสุด (เช่น "ant 12 heard 7: FOOD_FOUND (63, 20)")

## 4. รันแบบไม่มีกราฟิก (`antkingdom headless`)

```powershell
antkingdom headless --ticks 10000 --out runs/exp1
antkingdom headless --ticks 10000 --out runs/exp1 --explain 5,12   # บันทึกเหตุผลของมด 2 ตัว
antkingdom headless --load runs/exp1/snapshot.json --ticks 5000 --out runs/exp1b   # รันต่อ
```

ไฟล์ที่ได้ในโฟลเดอร์ `--out`:

| ไฟล์ | เนื้อหา |
|------|--------|
| `summary.json` | สรุป: ผลลัพธ์สุดท้าย, เวลาที่ใช้, TPS, state hash, git commit, config ทั้งหมด |
| `metrics.csv` | ค่าทุก ๆ 50 tick: ประชากร, อาหาร, การตาย, พลังงานเฉลี่ย, เวลาต่อเที่ยว, coverage, จำนวนมดแต่ละงาน |
| `events.jsonl` | เหตุการณ์ทีละบรรทัด: เจออาหาร, ค้นพบแหล่งอาหาร, ข้อความที่ส่ง (`SIGNAL_SENT` พร้อมผู้รับ), ข้อความที่มีผล (`SIGNAL_ACTED`), มดตาย, อาณานิคมล่ม, และ decision ของมดที่ถูกอธิบาย |
| `snapshot.json` | สถานะเต็ม ใช้กับ `--load` เพื่อรันต่อได้ผลเหมือนไม่เคยหยุด |
| `config.json` | config ที่ใช้จริง |

เปิด `metrics.csv` ด้วย Excel ได้เลย หรือใน Python: `pandas.read_csv("runs/exp1/metrics.csv")`

## 5. การสื่อสาร (v1.1.0)

`configs/default.toml` (ค่าตั้งต้นของทุกคำสั่ง) **เปิด** pheromone และข้อความ ถ้าต้องการพฤติกรรมแบบ v1.0.0 ทุกประการ:

```powershell
antkingdom run --config configs/phase1_baseline.toml
```

| ส่วนใน config | ค่า | ผล |
|---|---|---|
| `[pheromone] enabled` | true / false | มดที่ขนอาหารทิ้ง trail ที่ชี้ไปหาอาหาร มดสำรวจไต่ตาม |
| `evaporation` | 0–1 | สัดส่วนที่ระเหยต่อ tick (0.02 ≈ ครึ่งชีวิต 34 ticks) |
| `trail_length` | ก้าว | ระยะที่ trail จางจากค่าเต็มจนเป็นศูนย์ |
| `follow_threshold`, `cooldown` | | trail ที่อ่อนกว่านี้ไม่ถูกตาม · หยุดตามกี่ tick หลังเจอทางตัน |
| `[signals] enabled` | true / false | มดที่ค้นพบอาหารเองบอกมดรอบตัวในรัศมี `radius` |

ดูว่ามดใช้ข้อมูลเหล่านี้อย่างไร: `antkingdom explain --ant 7 --ticks 400 --every 20` จะแสดง `trail here … uphill …`
และ `heard ant … FOOD_FOUND …` ทุกครั้งที่เกี่ยวข้อง

ทำซ้ำการทดลองของรายงาน: `uv run python scripts/experiment_comm.py` (40 รัน, ~5 นาที)

## 6. สังคมของอาณานิคม (v1.2.0)

เปิดดูทุกฟีเจอร์พร้อมกัน — มดสอดแนม ทหาร ผู้ล่า และราชินี:

```powershell
antkingdom run --config configs/society.toml --explain 9
```

ใน panel จะมีบรรทัด **Predators** (จำนวนผู้ล่าที่ยังอยู่ / ที่ถูกทหารฆ่า), **Queen priority**
(GATHER หาอาหาร · EXPLORE สำรวจ · DEFEND ป้องกัน · CONSERVE ประหยัดแรง) และ **Roles** (W มดงาน · Sc สอดแนม · So ทหาร)

| ส่วนใน config | ผล |
|---|---|
| `[roles] scout_ratio`, `soldier_ratio` | สัดส่วนมดสอดแนม / ทหาร (0 = ทุกตัวเป็นมดงาน) |
| `[danger] enabled` | ผู้ล่าเกิดที่ขอบแผนที่ทุก `spawn_interval` ticks ไล่มดที่อยู่ใกล้ **เข้ารังไม่ได้** |
| `[queen] enabled` | ราชินีเลือก priority ทุก `decision_interval` ticks และปรับสัดส่วนบทบาท / เรียกมดกลับรัง |

มดงานที่เห็นผู้ล่าจะวิ่งกลับรังและส่งสัญญาณ DANGER ทหารที่ได้ยินจะวิ่งเข้าหา

### 6.1 ผู้ล่าที่ปรับเทียบแล้ว (v1.3.0)

`configs/society.toml` ใช้ค่าเดียวกับการทดลอง R5 (ADR 0018) สวิตช์ใหม่ 6 ตัวใน `[danger]` — ทุกตัว **0 / false = ปิด**
ซึ่งให้ผลเหมือน v1.2.x ทุก bit:

| ค่า (ค่าใน society.toml) | ผล |
|---|---|
| `give_up_ticks` (50) | ผู้ล่าที่จับไม่ได้เลยครบ N ticks จะจากไป — แก้ "การล้อมรัง" |
| `flee_avoid` (true) | มดที่หนีไม่ก้าวไปติดผู้ล่า (ยกเว้นบนรัง) |
| `sprint_interval` (16) | ผู้ล่าก้าวเพิ่ม 1 ก้าวทุก N ticks (เร็ว 1 + 1/N เท่า) |
| `satiety_kills` (10) | กินครบ N ตัวแล้วอิ่ม จากไป |
| `handling_ticks` (2) | หลังฆ่า ผู้ล่ากิน N ticks: ไม่เดิน ไม่จับ |
| `soldier_hold` (true) | ทหารที่อยู่ห่าง 2 ช่องยืนรอให้ผู้ล่าเข้ามา จึงได้ตีก่อน |

panel แสดงจำนวนผู้ล่าที่จากไปด้วย (left)

**อัปเกรดจาก v1.2.x:** ไฟล์ config ของคุณเองที่สร้างจาก v1.2 จะถูกปฏิเสธพร้อมรายชื่อ 6 ฟิลด์ที่ขาด (กฎ "ต้องระบุทุกฟิลด์")
ให้เพิ่มทั้ง 6 บรรทัดใน `[danger]` — ใส่ `0` / `false` ถ้าต้องการพฤติกรรมเดิม (ดูตัวอย่างใน `configs/default.toml`)

**ตรวจกลไกเอง:** `uv run python scripts/audit_predation.py --seeds 101 102 103 --out runs/my_audit` จัดประเภทการตายทุกราย
(ปฏิเสธ seed 1–10 เพราะเป็นของการทดลอง) — อธิบายใน [บทเรียน 05](../Learn/StepByStep/05-rerun.html)

## 7. เปรียบเทียบ (`antkingdom bench`)

```powershell
antkingdom bench --ticks 10000                 # A* กับ greedy บนแผนที่เดียวกัน
antkingdom bench --ticks 10000 --seed 3 --out runs/bench3.json
```

## 8. ทำการทดลองของคุณเอง

1. ก๊อป `configs/default.toml` เป็นไฟล์ใหม่ เช่น `configs/many_walls.toml`
2. แก้ค่าที่อยากทดลอง เช่น `obstacle_density = 0.30`
3. `antkingdom headless --config configs/many_walls.toml --out runs/many_walls`
4. เทียบ `summary.json` กับรันของ config ตั้งต้น

**กฎของไฟล์ config:** ต้องระบุ**ทุกฟิลด์** — ขาดฟิลด์ไหนโปรแกรมจะปฏิเสธพร้อมบอกชื่อ และพิมพ์ชื่อผิดก็จะปฏิเสธเช่นกัน
นี่เป็นความตั้งใจ: ไฟล์ config คือบันทึกการทดลอง ต้องครบและถูกต้องเสมอ

ค่าที่น่าลองเปลี่ยน:

| ค่า | ผลที่คาดว่าจะเห็น |
|-----|-----------------|
| `obstacle_density` (0–0.35) | กำแพงมาก → เที่ยวยาวขึ้น, greedy ติดหลังกำแพงบ่อยขึ้น |
| `pathfinding` | `greedy` = baseline ที่ไม่ฉลาด ใช้วัดว่า A* ช่วยได้แค่ไหน |
| `perception_radius` | มองไกลขึ้น → เจออาหารเร็วขึ้น |
| `energy_per_move`, `return_energy_ratio` | มดต้องกลับไปพักบ่อยขึ้น / เสี่ยงอดตาย |
| `explore_persistence` | ใกล้ 1 = เดินตรงไกล ๆ, ใกล้ 0 = เดินวนอยู่แถวเดิม |
| `initial_workers` | มดมากขึ้นหาอาหารได้เร็วขึ้น — แต่เร็วขึ้นเป็นเส้นตรงไหม? |

### 8.1 ให้วิวัฒนาการหาค่าเอง (v1.4.0)

แทนที่จะเดาค่าทีละตัว ให้อัลกอริทึมวิวัฒนาการลองแทน (รายละเอียด: REPORT Part V)

```powershell
antkingdom run --config configs/evolved.toml          # ดูอาณานิคมที่วิวัฒน์มา (เทียบกับ default.toml)
uv run python scripts/evolve.py --seed 7               # การค้นหาหนึ่งรอบ ~1 ชม. บน 10 cores
uv run python scripts/evolve.py --seed 7 --population 6 --generations 2 --seeds 2 --ticks 300 --out runs/evolution/try
                                                       # ลองเร็ว ๆ ไม่กี่นาที
```

ผลอยู่ที่ `runs/evolution/seed7/`: `summary.md` (genome ที่ดีที่สุด เทียบกับค่าที่ตั้งด้วยมือ), `curve.html` (learning curve —
เปิดในเบราว์เซอร์), `steps.csv`, `genomes.csv`, `best.json`

- `configs/evolved.toml` = `default.toml` ที่เปลี่ยนแค่ 4 ค่าพฤติกรรม: กลับรังช้าลง (0.14), เดินตรงเสมอ (1.0),
  `follow_threshold` 0.048, `cooldown` 16 (`scout_ratio` ยังเป็น 0 เหมือนเดิม)
- ถ้ายังไม่ได้ติดตั้งด้วย `deploy.ps1` ให้เติม `uv run` หน้าคำสั่ง `antkingdom`
- การค้นหาใช้แผนที่ฝึก 201–210 และตรวจบน 301–310 เท่านั้น แผนที่ทดสอบ 401+ ถูกล็อก (ใช้โดยการทดลองที่ประกาศล่วงหน้า)
- วิวัฒน์ได้เฉพาะค่าพฤติกรรม ไม่ใช่กฎของโลก — ดูรายการใน `src/antkingdom/evolution/genome.py` (`BEHAVIOUR_FIELDS`)

### 8.2 สมองที่เรียนรู้เอง (v1.5.0)

แทนกฎทั้งชุดด้วย neural network ที่ฝึกด้วย reinforcement learning (รายละเอียด: REPORT Part VI) ใช้ได้กับโลก E1 เท่านั้น
(ไม่มีผู้ล่า ไม่มีราชินี เช่น `configs/evolved.toml` หรือ `default.toml`)

```powershell
antkingdom run --config configs/evolved.toml --explain 5 --brain docs/Project/results/rl-experiment/brain-seed2-u040.npz
                                         # แผงด้านขวาแสดงความน่าจะเป็นที่ network ให้แต่ละตัวเลือกของมดตัวที่ 5
antkingdom headless --config configs/evolved.toml --ticks 1200 --brain <ไฟล์ .npz>
                                         # summary.json บันทึกไฟล์สมองและ seed ที่ใช้
```

- **ดูสมองที่เรียนรู้ไม่ต้องติดตั้ง PyTorch** — network รันด้วย NumPy · ต้องใช้ PyTorch เฉพาะตอน**ฝึก**: `uv sync --extra rl`
- สมอง**สุ่ม**ตัวเลือกตามความน่าจะเป็นจาก random stream ของตัวเอง · seed ปริยายคือ seed ที่การทดลองใช้บนแผนที่นั้น
  (รันได้ผลเดียวกับที่เผยแพร่) · เปลี่ยนด้วย `--brain-seed N`
- ใช้ `--brain` คู่กับ `--load` ไม่ได้ (snapshot ไม่เก็บ random stream ของสมอง) · ปุ่ม S/L ใน viewer บันทึกเฉพาะโลก — ถ้าโหลดกลับจะเดินต่อด้วยกฎ
- สมองที่เผยแพร่: `docs/Project/results/rl-experiment/brain-seed*-u*.npz` (5 รอบฝึกของการทดลอง) ·
  `docs/Project/results/rl-step2/imitation-brain.npz` (สมองที่เลียนแบบกฎ)
- ฝึกเอง: `uv run python scripts/rl_train.py --arm imitation --reward colony --entropy 0 --lr 1e-4 --warmup 5 --minutes 30`
  (ใช้แผนที่ฝึก 211–300 · แผนที่ทดสอบ 431–500 ถูกล็อก)

## 9. แก้ปัญหา

| อาการ | วิธีแก้ |
|------|--------|
| `antkingdom` not recognized | เปิด terminal ใหม่ หรือรัน `uv tool update-shell` แล้วเปิดใหม่ |
| `config ... must specify every field explicitly; missing: ...` | เพิ่มฟิลด์ที่บอกชื่อลงในไฟล์ (ดูตัวอย่างใน `configs/default.toml`) |
| `Input should be less than or equal to 0.35` | กำแพงเกินเพดาน — ดูเหตุผลใน `docs/decisions/0003-obstacle-density-cap.md` |
| หน้าต่างไม่ขึ้นบนเครื่องที่ไม่มีจอ | ใช้ `antkingdom headless` แทน |
| `load failed` ตอนกด L | ยังไม่เคยกด S บันทึก หรือไฟล์ `saves/quicksave.json` ถูกลบ |
| `unsupported snapshot format 1 ... v1.0.0` (หรือ 2 ... v1.1.0) | snapshot จากเวอร์ชันเก่า — รันใหม่เพื่อสร้าง snapshot ใหม่ |
| `cannot be combined with --load` | snapshot กำหนด config/seed/mode ไว้แล้ว ใช้ `--load` อย่างเดียว |
