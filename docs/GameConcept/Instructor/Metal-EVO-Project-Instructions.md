# Metal EVO — Project Instructions

**Document version:** 0.2.0 · ตรงกับเกมที่ commit `dedd072`  
**วันที่จัดทำ:** 28 ธันวาคม 2026 (Asia/Bangkok) · ตรวจเทียบกับโค้ดวันเดียวกัน  
**Art baseline:** V9 · **Project owner:** Founder / Game Designer · **Audience:** AI, Game Design, Art, Developer, QA

ไฟล์นี้คือกฎกลางสำหรับเริ่มต้นงานใน Metal EVO ไม่ใช่ GDD ฉบับสมบูรณ์หรือการรับรองว่าเกมได้พัฒนาเสร็จแล้ว ใช้ป้องกัน Art, Model, Asset, Gameplay และชื่อรหัสหลุดจากทิศทางเดิม ตั้งแต่ version 0.2.0 กติกาและตัวเลขในไฟล์นี้ตรงกับเกมที่เล่นได้จริง หากโค้ดเปลี่ยนให้แก้ไฟล์นี้ตาม

**Source of truth:** ไฟล์ Markdown นี้เป็นต้นฉบับแก้ไข ส่วน [HTML Project Instructions](Metal-EVO-Project-Instructions.html) เป็นฉบับอ่านที่สร้างจาก Markdown เดียวกัน ห้ามแก้สองไฟล์แยกกัน หากเนื้อหาขัดแย้งกัน ให้อ่าน Markdown revision ล่าสุดที่เจ้าของโปรเจกต์รับรองและสร้าง HTML ใหม่

## 01 · กฎสำคัญสำหรับ AI และทีมงาน

ใช้คำสั่งต่อไปนี้เป็น Project Instructions เมื่อเปิด Chat หรือเริ่มงานใหม่:

1. คุณกำลังทำงานในเกม **Metal EVO** ซึ่งเป็นคนละโปรเจกต์กับ **Monster EVO / M-Evo** ห้ามนำสัตว์ชีวภาพ ระบบ Cozy/Farm/Dress-up หรือ Asset จากอีกเกมมาปะปนโดยไม่ได้รับคำอนุมัติ
2. ก่อนทำงานต้องอ่านไฟล์นี้, Game Spec (`docs/Learn/Spec/GAME.md`), Decision Log ([ADR 0033](../../decisions/0033-metal-evo.md)) และ Asset Manifest ที่ตรงกับงาน รวมถึงตรวจเวอร์ชันจาก Repository หากเข้าถึงได้
3. ใช้เฉพาะ Spec และ Asset ที่อ้างอิงได้ ห้ามสร้างชื่อใหม่ เปลี่ยน Character ID, Tier, สาย, Rarity, Recipe, Drop หรือขนาดเฟรมเดิมเพียงเพื่อให้สร้างงานง่ายขึ้น
4. ถ้าโจทย์ใหม่ขัดกับ baseline ให้แจ้งความขัดแย้ง พร้อมผลกระทบและทางเลือกก่อนแก้ Spec; ถ้าข้อมูลไม่มี ให้ใช้สถานะ `UNKNOWN` ห้ามเดาให้กลายเป็นข้อเท็จจริง
5. การเสนอแนวทางใหม่ไม่ได้หมายถึงอนุมัติ ต้องแยก Proposal, Baseline, Approval และสถานะใช้งานจริงเสมอ ไม่เปลี่ยน Balance หรือทำลาย compatibility โดยปริยาย
6. สำหรับงาน Art ให้ระบุ Character/Enemy ID, Tier, Rarity, Reference Asset และ Art Version; สร้าง Pilot ให้ตรวจแล้วจึงผลิต Batch ตามรูปแบบที่ผ่าน
7. สำหรับงาน Dev ให้ตรวจ Manifest, Data Contract, ขอบเขตระบบและ Migration; ปรับเฉพาะส่วนที่ขอ รักษา ID/Save/Asset เก่า และแนบผลทดสอบกับสิ่งที่ยังไม่ทดสอบ
8. เมื่อส่งงานให้สรุปไฟล์ที่เพิ่ม/แก้, Source ที่ใช้, Spec Version, ผล QA, สิ่งที่ยังไม่ยืนยัน และข้อเสนอสำหรับ Decision Log ทุกครั้ง ไม่ระบุว่า Production Ready หากยังไม่ผ่านการทดสอบเกมจริง

## 02 · การควบคุมสถานะและแหล่งอ้างอิง

| สถานะ | ความหมาย |
|---|---|
| LOCKED | เจ้าของโปรเจกต์ระบุหรือเห็นชอบหลักการชัดเจน เปลี่ยนต้องมีการอนุมัติใหม่ |
| ในเกมแล้ว | ตรวจกับโค้ดแล้วว่าเกมทำงานแบบนี้จริง ตัวเลขยังปรับได้หลังผู้ใช้จริงทดสอบ แต่ต้องแก้ config, test และไฟล์นี้พร้อมกัน |
| BASELINE | ข้อมูลที่มีอยู่ในแผน, Manifest หรือ Asset V9 ใช้เป็นจุดตั้งต้น ตรวจเทียบเกมจริงก่อนเปลี่ยนระบบ |
| PROPOSAL | แนวคิด ตาราง Balance หรือค่า Playtest ที่ยังไม่ยืนยัน ห้ามแปลงเป็นกฎ Production โดยอัตโนมัติ |
| UNKNOWN | ยังไม่มีหลักฐานเพียงพอ หรือพบข้อมูลไม่ตรงกัน ต้องตรวจหรือถามก่อนตัดสินใจ |

สถานะของ **ไฟล์ Asset** แยกจากสถานะ Spec: `DRAFT → REVIEW → APPROVED → INTEGRATED → VERIFIED` และ `DEPRECATED` สำหรับงานที่เลิกใช้ ไฟล์ Generated/ZIP/Preview ที่มีอยู่จึงไม่เท่ากับมีการอนุมัติทุกภาพหรือเชื่อมเข้ากับเกมจริงแล้ว

**ลำดับการตัดสินใจ** เมื่อข้อมูลขัดกัน:

- เจ้าของโปรเจกต์และ Decision Log ที่อนุมัติล่าสุด กำหนด Product Intent และการเปลี่ยน Spec
- Master Database / GDD / Art Bible / Asset Contract ฉบับที่อนุมัติแล้ว กำหนดกฎในการดำเนินงาน
- Repository และ Manifest กำหนดพฤติกรรมที่มีอยู่จริงและรูปแบบไฟล์จริง หากไม่ตรงกับ Intent ให้รายงานเป็น Gap ไม่แก้เงียบ
- Prototype, HTML Plan, Concept Art และประวัติ Chat เป็นหลักฐานเสริม ใช้สกัด Proposal หรือกู้บริบท ไม่แทน Spec ที่ผ่านแล้ว

กำหนด version แยกกัน และอย่าเรียก V10 เพียงเพราะเพิ่ม Asset ใหม่หนึ่งชุด:

| รายการ | ค่าปัจจุบัน |
|---|---|
| Project instruction | 0.2.0 |
| Art | V9 |
| Gameplay spec | `docs/Learn/Spec/GAME.md` ส่วน A |
| Save schema | `version: 2` (อ่าน save ของ version 1 ได้) |
| Asset pack | ใช้ version ใน Manifest ของแต่ละ Pack |
| Game build | ยังไม่มีเลข build ให้อ้างอิงด้วย Git commit |

## 03 · Game identity และ Core Loop

**LOCKED — Metal EVO** เป็นเกมสะสมและแปลงร่างสัตว์หุ่นยนต์แฟนตาซีติดอาวุธ ที่ผู้เล่นเดินล่า เก็บชิ้นส่วน พัฒนาพลัง และค้นหาร่างหายาก เน้นจินตนาการของเด็กวัยรุ่น ความสนุกของการได้ร่างใหม่ และความรู้สึกทรงพลังจากการโจมตี

- ใช้ Sci-Fi Sandbox / Evolution Lab เป็นธีมตั้งต้น
- เน้นการต่อสู้และการสะสม ไม่ใช่การสวมอุปกรณ์ทีละชิ้นบนตัวละครใน Prototype
- ใช้ 2D Sprite Sheet แบบร่างสำเร็จ เมื่อ Evolution สำเร็จให้เปลี่ยนรูปลักษณ์ทั้งร่าง
- แยก **Field (Roguelike)** กับ **Battle (Arena)** ชัดเจน: Field ให้เดินหลบ หุ่นโจมตีเอง และเก็บของจากมดที่บุกเป็น wave; Battle ใช้กับ Soldier, Queen และ Mutant เท่านั้น ไม่เปิด Battle สำหรับ Worker
- Core Loop: เลือก Map และระดับ → 3 wave (เก็บของแล้วเลือกการ์ด 1 จาก 3) → สู้ Queen → ได้เศษ/Part/Seed เมื่อจบด่าน → ประกอบ Part → Evolution / เลื่อนเกรด / Tune-up → ระดับที่ยากขึ้น
- ระดับของ Map (1–5), Evolution Tier (1–5), เกรด (Rarity) และเลเวล Tune-up เป็นคนละแกนกัน ห้ามใช้คำแทนกัน
- **ไม่มี EXP และไม่มีเลเวลของตัวละคร** ความแรงระหว่างด่านมาจากการ์ด (หมดเมื่อจบด่าน) ความแรงถาวรมาจาก Evolution และ Tune-up

### กติกาในเกมตอนนี้ (ในเกมแล้ว)

| ระบบ | กติกา |
|---|---|
| Map | 5 Map × 5 ระดับ ชนะแล้วเปิดระดับถัดไปของ Map นั้น |
| Wave | 3 wave, wave ละ 3 ฝูง แล้วพบ Queen; เรียกฝูงก่อนเวลาได้ของ ×1.5 |
| ธาตุ | ชนะทางตีแรง ×1.3, แพ้ทาง ×0.8: Ember > Venom > Boulder > Gale > Tide > Ember |
| Battle | เลือกพร้อมกัน: ATTACK ชนะ SKILL, SKILL ชนะ GUARD, GUARD ชนะ ATTACK; ใช้ SKILL แล้วพัก 2 เทิร์น; ใช้ไอเทมเสีย 1 เทิร์น |
| ท่าทีของมด | มดแสดงท่าก่อนออก ตรงกับท่าจริงราว 70% ที่เหลือคือหลอก |
| แพ้ | แพ้ Soldier หรือ Queen จบด่าน แต่ยังได้ของที่เก็บมา; แพ้ Mutant ไม่จบด่าน |
| AUTO | ใช้ได้เฉพาะระดับที่เคยชนะเองแล้ว; Battle ต้องเล่นเอง; รอบที่ใช้ AUTO ไม่ปลดล็อกระดับใหม่ |

**มดเรียนรู้จากผู้เล่น (ในเกมแล้ว · จุดขายของเกม):** Queen ของแต่ละธาตุจำข้ามรอบว่ามดชนิดไหนและแผนบุกแบบไหนทำผู้เล่นเจ็บ แล้วส่งแบบนั้นมากขึ้น ส่วนมดใน Battle นับนิสัยการออกท่าของผู้เล่นแล้วเดาทาง เกมต้องบอกบนจอว่ามดเรียนอะไรไป และรอบที่ใช้ AUTO ไม่ถูกนับ

### Save (ในเกมแล้ว)

- บันทึกใน browser (localStorage key `metal-evo`, `version: 2`) เมื่อจบด่าน, Tune-up, Evolution และเลื่อนเกรด
- ของที่เก็บในด่านเป็นของผู้เล่นเมื่อด่านจบเท่านั้น (ชนะหรือแพ้ก็ได้); ออกหรือปิดหน้าเว็บกลางด่านไม่ได้ของ
- ปุ่ม SAVE คัดลอกรหัส (ขึ้นต้น `MEVO.`), โหลดรหัส และเริ่มใหม่ทั้งหมดได้
- ID ของไอเทม ร่าง และธาตุถูกล็อกด้วย test (`game/test/save-ids.json`) ถ้าต้องเปลี่ยนให้เพิ่ม Migration และขึ้น version

**ยังไม่มีในเกม:** login, save บน cloud (กำลังพิจารณา Firebase หรือ Google Sheet หลังผู้ใช้จริงทดสอบ), co-op และ PvP

## 04 · Art Bible — ทิศทาง V9

### กฎรูปลักษณ์

- **LOCKED:** เป็นสัตว์หุ่นยนต์ติดอาวุธ 100% ไม่ใช่สัตว์ BIO ผสม Robot; ตาเป็นเลนส์/LED/visor, ขนหรือเกล็ดแทนด้วยแผ่นเกราะ, ข้อต่อและอาวุธเป็นกลไก ไม่เห็นเนื้อ เลือด หรือผิวหนังชีวภาพ
- ใช้ Chibi + Exaggerated Geometry: เลือกขยายส่วนที่สื่อพลังของแต่ละสาย เช่น หัว กรงเล็บ กราม ปีก งา ลำตัว หรือหาง โดยไม่ขยายทุกส่วนเท่ากัน
- มุม 3/4 เหมือนกลุ่ม V9, ตัวละครหลักหันซ้ายเป็นค่าเริ่มต้น; ใช้การ flip X เมื่อหันอีกด้านตาม Contract ของ Pack
- **BASELINE:** เส้นตัดขอบเข้มชัด รูปทรงกลมมนผสมมุมเกราะ สีสดแบบเกมการ์ตูน 2D มีเงา Cel shading และ Highlight เท่าที่จำเป็นเพื่อสื่อวัสดุโลหะและปริมาตร
- ห้ามย้อนกลับไปใช้ภาพกระดาษเก่า/ลายเส้น Bestiary หรือสไตล์ Flat ที่ผู้ใช้ทดลองแล้วปฏิเสธเป็น Style หลัก ห้ามใช้ภาพ 3D สมจริงหรือคัดลอก Character จากเกมอ้างอิง
- รายละเอียดต้องอ่านได้เมื่อย่อเท่าขนาดเล่นจริง: silhouette ชัด ตาและหน้าอ่านออก อาวุธมีเอกลักษณ์ ไม่ใส่ texture/รายละเอียดเล็กจนภาพรก
- สายเดียวกันใช้ภาษารูปทรงและสีต่อเนื่องทุก Tier / Rarity; Rarity ไม่ควรเปลี่ยนชนิดสัตว์หรืออาวุธประจำตัวจนจำไม่ได้

### ภาษา Shape & Color ประจำสาย (BASELINE)

| Element | Role / Family | Shape & Weapon | สีหลัก |
|---|---|---|---|
| Ember | Assault / สิงโต | กรงเล็บใหญ่ เกราะบ่า จรวด | แดง ส้ม ทอง |
| Gale | Speed / Aerial / กริฟฟิน | ปีกใบมีด หัวนก เทอร์ไบน์ | ฟ้า น้ำเงิน ขาว |
| Venom | Artillery / คางคก | กรามใหญ่ ป้อมปืน ถังพลังงาน | เขียว เหลือง เขียวมะนาว |
| Boulder | Defense / แมมมอธ | ลำตัวใหญ่ งา เกราะหนัก ตีนตะขาบ | ม่วง ทอง เทาหิน |
| Tide | Tactical / มังกรน้ำ | ลำตัวโค้ง หางใบมีด/คีม ครีบ | เขียวฟ้า เทอร์ควอยซ์ แดงปะการัง |

สีตา/พลังงาน รอยต่อ วัสดุ และอาวุธต้องอ้างอิงภาพ Normal V9 ของ Character นั้นเป็นหลัก ไม่ใช้คำบรรยายกว้าง ๆ เพียงอย่างเดียว แนวทางตารางนี้ช่วยสื่อสาร แต่ไม่แทนภาพ Reference ที่อนุมัติแล้ว

## 05 · Character / Evolution / Rarity

### Evolution Tree (ในเกมแล้ว)

| Element / Line | T1 | T2 | T3 | T4 | T5 |
|---|---|---|---|---|---|
| Ember / Assault | Sprout | Clawkit | Blazefang | Ramclaw | Siegemane |
| Gale / Aerial | Sprout | Clawkit | Jetgriff | Skyrake | Stratorex |
| Venom / Artillery | Sprout | Pebblepop | Mortoad | Jawfort | Caldera |
| Boulder / Defense | Sprout | Tuskbud | Mammothrax | Ironhump | Bastion |
| Tide / Tactical | Sprout | Finbit | Torpent | Razortide | Abysscoil |

- Sprout ใช้ร่วมกันทุกสายและมีเพียงร่างเดียว; Clawkit เป็น T2 ร่วมของ Ember/Gale (Amber Seed) และแตกสายที่ T3; ไม่สร้าง Ember T2 เพิ่มเอง
- 20 Base Species: T1 = 1, T2 = 4, T3–T5 = 5 ต่อ Tier. สูตร Evo จำนวน 19 เป้าหมาย
- ร่างเดิมไม่หายหลัง Evolution ผู้เล่นกลับไปใช้ร่างที่มีแล้วได้
- รักษาชื่อใน Manifest รวมถึงชื่อเดิมที่ไม่ตรงภาษา Art รุ่นใหม่ เช่น `FurryPlate` เป็น ID ย้อนหลัง ไม่ใช่คำสั่งให้วาดขน BIO
- **LOCKED:** อนุญาตให้เปลี่ยนสายใกล้เคียงโดยใช้ Seed สายปลายทางเพิ่ม; **ในเกมแล้ว:** หกเส้นทาง T3→T4 คือ Jetgriff→Ramclaw, Blazefang→Skyrake, Torpent→Skyrake, Mammothrax→Jawfort, Mortoad→Ironhump และ Mortoad→Razortide. ไม่ถือว่าเส้นทางอื่นได้รับอนุญาต

### เกรด (Rarity / Set Cosplay) — ในเกมแล้ว จำนวนระดับ LOCKED

| Tier | Normal | High | Special | God | จำนวนร่างรวม |
|---|---|---|---|---|---:|
| T1 | ✓ | — | — | — | 1 |
| T2 | ✓ | ✓ | — | — | 8 |
| T3 | ✓ | ✓ | ✓ | — | 15 |
| T4 | ✓ | ✓ | ✓ | ✓ | 20 |
| T5 | ✓ | ✓ | ✓ | ✓ | 20 |

รวม **64 รูปลักษณ์** (20 Normal + 44 Variant); Clawkit นับเพียงครั้งเดียว

| Rarity | Visual intent |
|---|---|
| Normal | ร่างเดิม V9 ห้ามเปลี่ยนเป็นภาพใหม่โดยพลการ |
| High | Costume/เกราะปรับให้ดูแข็งแรงขึ้น |
| Special | เพิ่ม Element Reactor / ชิ้นตกแต่งที่อลังการและอ่านเอกลักษณ์ธาตุได้ |
| God | เกราะ Divine โทนสว่าง/ทองหรือสีธาตุและ Aura แยก Layer |

**ไม่มีการสุ่มเกรด (เจ้าของตัดสิน 27 ธันวาคม 2026):**

- Evolution ครั้งแรกได้ Normal เสมอ
- เลื่อนเกรดทีละขั้น Normal → High → Special → God ด้วยการจ่ายสูตรแรกของร่างนั้นซ้ำ (Seed + Part อย่างละ 1) สำเร็จ 100% จึงไม่ต้องมี reroll หรือ pity
- เกรดเปลี่ยนรูปลักษณ์และเพดาน Tune-up เป็น 10 / 15 / 20 / 25 เลเวล **ไม่เพิ่มค่าพลังเอง**
- เลือกใส่ชุดของเกรดใดก็ได้ที่มีแล้ว; เกรดเป็นของแต่ละร่าง ไม่ติดไปกับร่างที่ Evo ต่อ

### Tune-up (ในเกมแล้ว)

| ค่า | ผลต่อเลเวล |
|---|---|
| HP | +3% |
| ATK | +3% |
| DEF | เจ็บน้อยลง 2% ทั้ง Field และ Battle |

เลเวลที่ n ใช้ Part จากสูตรของร่างนั้น n ชิ้นกับ Gear Coin 10n; เลเวลเป็นของแต่ละร่าง; Sprout ทำ Tune-up ไม่ได้

## 06 · ศัตรูและ Map

### 5 Map / ธาตุ (ในเกมแล้ว)

| Map | Element | Evo Seed | Final target |
|---|---|---|---|
| Ember Foundry | Ember | CrimsonSeed (T2 AmberSeed) | Siegemane |
| Gale Sky Station | Gale | AzureSeed (T2 AmberSeed) | Stratorex |
| Venom Bio Garden | Venom | OliveSeed | Caldera |
| Boulder Crystal Mine | Boulder | VioletSeed | Bastion |
| Tide Coral Dome | Tide | OceanSeed | Abysscoil |

ระดับของ Map กำหนดของที่ได้: ระดับ L ให้ของตามสูตร tier L+1 ของสายนั้น (ระดับ 4 และ 5 ให้ของ tier 5)

ชื่อ Venom Bio Garden เป็นชื่อด่านเดิม ไม่อนุญาตให้ตัวละครกลับไปเป็น BIO; ถ้าจะเปลี่ยนชื่อ Map ให้ทำ Migration แยกจาก Art

| Ant class | หน้าที่ |
|---|---|
| Worker | บุกใน Field เป็นฝูง มี 3 แบบ: ฝูงเร็ว, ตัวใหญ่, ตัวพ่นกรด; ให้ของสำหรับเลือกการ์ด, Gear Coin, Scrap และมีโอกาสได้ Seed/เศษ |
| Bonus / Special Worker (ในโค้ดเรียก Carrier) | แบก Signature Part และวิ่งหนี; ตีโดน 3 ครั้งใน 15 วินาทีได้ Part เต็ม 1 ชิ้น แล้ว Soldier ที่คุ้มกันเข้า Battle ทันที; มีแน่นอนอย่างน้อย 1 ตัวใน wave 2 นอกนั้นแล้วแต่โชค |
| Soldier | Battle หลังจับ Bonus ได้; ที่มาหลักของ Weapon |
| Queen | Boss ท้ายด่าน; ให้ Seed, เศษ Heart และเป็นที่มาเดียวของ Legendary Core |

20 Ant พื้นฐาน (5 ธาตุ × 4 class) จาก V9. Bonus ไม่ใช่ Mutant และไม่ควรดรอป Part ข้ามด่านโดยไม่มีกติกาที่อนุมัติ

### Mutant Ant / Danger Event (LOCKED ด้านแนวคิด; ในเกมแล้ว)

| Mutation | เอกลักษณ์ / Silhouette | รูปแบบโจมตี |
|---|---|---|
| Dark | เกราะดำตัวเตี้ยกว้าง โล่คู่ | ป้องกันสูง ผลัก/กระแทกโล่ |
| Death | ลำตัวสูงแคบ กรรไกรใบเคียวยาว | โจมตีแรง มีจังหวะเตือนก่อนฟัน |
| Mad | ขาลูกสูบยาว บูสเตอร์ หนวดซิกแซก | เร็ว พุ่งและเปลี่ยนทิศ |
| Berserk | กรามและขาหน้าขนาดใหญ่ ร่องพลัง Rage | เพิ่มความดุดันเมื่อ HP ลดลง |

20 รูปแบบ Mutant (5 ธาตุ × 4 mutation). ผู้เล่นเลือกหนีจนหมดเวลาหรือสู้ก็ได้

| เรื่อง | กติกาในเกม |
|---|---|
| โอกาสเกิด | 30% ต่อรอบ ออกมาใน wave 2 หรือ 3 รอบละไม่เกิน 1 ตัว |
| ร่างที่เจอ | tier 2 ขึ้นไป; Mad มาเฉพาะ tier 3 ขึ้นไป; Sprout (T1) ไม่เจอ |
| เวลาที่ต้องหนี | Dark 22.5, Death 15, Mad 12.5, Berserk 20 วินาที (ครึ่งหนึ่งของค่าใน Manifest) |
| โดนจับ | เข้า Battle 1 ต่อ 1 |
| ค่าพิเศษ | Dark ลดดาเมจที่โดน ÷1.75; Berserk แรงขึ้นเมื่อ HP ลด จาก ×2 ถึง ×5 |
| แพ้ | ไม่จบรอบ กลับสนามด้วย HP 15% |
| ชนะ | Part เต็ม 1 ชิ้น (Heart; ถ้า Map ระดับนั้นไม่มี Heart ให้ Signature) + Gear Coin 20; ไม่ให้ Legendary Core |

**เปลี่ยนจากโจทย์เดิม:** version 0.1.0 เขียนว่า T1–T2 ไม่ควรได้รับดาเมจจาก Mutant ในเกมตอนนี้ T1 ไม่เจอ Mutant เลย ส่วน T2 เจอและเสีย HP ได้ ตามที่เจ้าของเลือกเมื่อ 27 ธันวาคม 2026 (เสีย HP แล้วเล่นต่อ)

## 07 · Crafting, Drop และ Utility

### Evolution Economy

**LOCKED:** สะสม Fragment ให้ครบแล้ว Craft เป็น Part เต็ม จากนั้นนำ Part ตามสูตร + Evo Seed สายที่ตรงกันมา Evo ทั้งร่าง. Part อ้างอิงชิ้นส่วนของร่างเป้าหมาย เช่น Heart, Weapon, Signature และ Core; Seed จำเป็นทุกขั้น. Bonus ที่กำจัดสำเร็จให้ Part เต็มโดยไม่ต้อง Craft จากเศษ

| ขั้น | Part เต็ม | Seed | เศษต่อ Part | เศษรวม |
|---|---|---:|---|---:|
| T1→T2 | Signature | 1 | 1 | 1 |
| T2→T3 | Signature + Heart | 1 | 5 / 3 | 8 |
| T3→T4 | Signature + Heart + Weapon | 2 | 8 / 5 / 5 | 18 |
| T4→T5 | Signature + Heart + Weapon + Legendary Core | 3 | 12 / 10 / 10 / 5 | 37 |

ใช้ Part อย่างละ 1 ชิ้น ตัวเลขทั้งหมดในตาราง**ในเกมแล้ว** อ่านจาก `const cfg` ของ Crafting Plan ผ่าน `npm run evo-plans` (จำนวน Seed ใน Manifest V9 เดิมคือ 1 ทุกขั้น เกมใช้ค่าในตารางนี้)

**Cross-line Seed (ในเกมแล้ว):** ใช้ Seed สายปลายทาง = Seed ปกติ + เลข Tier ปลายทาง คือ 2 + 4 = 6 เฉพาะหกเส้นทาง T3→T4 ในข้อ 05

**ที่มาของของ (ในเกมแล้ว):**

| แหล่ง | Evolution | Utility |
|---|---|---|
| Worker | Seed 5%, เศษ Signature 15%, เศษ Weapon 5% (Map ที่ให้ของ T4–T5); ตัวใหญ่โอกาส ×2.5, มดที่เรียกมาก่อนเวลา ×1.5 | Gear Coin 1, Scrap 35% |
| จบ wave 1 | Signature: เศษ 1 (ของ T2 เป็น Part เต็ม) | — |
| Bonus | Signature เต็ม 1 | Gear Coin 5 |
| Soldier | เศษ Weapon 1–3 และ Weapon เต็ม 5% (Map ที่ให้ของ T4–T5) | Gear Coin 8, Scrap 3 |
| Queen | Seed 1, เศษ Heart 1 (ของ T3 ขึ้นไป), เศษ Legendary Core 5% (ของ T5) | Gear Coin 15, Scrap 5 |
| Mutant | Part เต็ม 1 ตามข้อ 06 | Gear Coin 20 |

ได้ของจาก Soldier, Queen และ Mutant เฉพาะเมื่อชนะ เจ้าของเลือกอัตรา Heart/Core แบบช้า (แบบ D, 27 ธันวาคม 2026); bot ใช้เวลาถึง T5 ราว 2–10.5 ชั่วโมง ยังไม่มีข้อมูลจากคนเล่นจริง. ห้ามเปลี่ยนอัตราโดยการแก้รูปภาพ

**Dev contract:**

- Inventory แยก Fragment, Part, Seed และ Utility ตาม ID; เก็บส่วนเกินหลัง Craft
- ตรวจ Map + Target Tier + Enemy class ก่อนกำหนด Loot; Bonus มี partId ตั้งแต่เกิด
- Craft/Evo ต้อง validate → consume/grant → persist เป็น Atomic Transaction; ไม่หักของหากเงื่อนไขไม่ครบ และป้องกันคำสั่งซ้ำ
- ห้ามข้าม Tier; ตรวจ allowed edges, seedId, Part ทั้งหมดและ Rarity rule ก่อน Evo
- ร่างที่มีแล้ว Evo ซ้ำไม่ได้ การผสมซ้ำคือการเลื่อนเกรด; Part ส่วนเกินใช้ Tune-up

### Utility Items (P0 ในเกมแล้ว; P1 เป็น PROPOSAL)

Utility ต้องช่วยให้การล่าเลือกกลยุทธ์ได้ แต่ไม่ใช้แทน Evo Seed หรือ Part และไม่ทำให้ผู้เล่นที่ไม่ใช้ Utility เล่น Core Loop ไม่ได้

| กลุ่ม | ID ตาม V9 / Utility Plan |
|---|---|
| Field | RocketBoost, Radar, Magnet, Teleporter |
| Battle | EnergyShield, Coolant, ShockBomb, Overdrive |
| Field + Battle | RepairKit, ReviveChip |
| Resource / Lab | Scrap, GearCoin, EnergyCell, DataChip |
| Lab use | XPcrystal, BonusChest |

รวม 16 ชนิด ทุก ID อยู่ในเกมแล้ว แต่เปิดใช้เฉพาะ P0:

| P0 | ผล | ต้นทุนที่ Workshop |
|---|---|---|
| RepairKit | ฟื้น HP 35% ใช้ได้ทั้ง Field และ Battle | Scrap 3 + Gear Coin 6 |
| RocketBoost | เดินเร็ว +40% นาน 6 วินาที (Field) | Scrap 4 + Gear Coin 8 |
| Radar | ชี้ตำแหน่ง Bonus 15 วินาที (Field) | Scrap 5 + Gear Coin 10 |
| EnergyShield | เกราะ 30% ของ Max HP รับได้ไม่เกิน 2 การโจมตี (Battle) | Scrap 5 + Gear Coin 10 |

Pouch 3 ชนิด รวมไม่เกิน 6 ชิ้น ชนิดละไม่เกิน 3; ผู้เล่นใหม่ได้ RepairKit 2 และ Radar 1. **PROPOSAL (P1 ยังไม่เปิด):** Magnet, Coolant, ShockBomb, Overdrive, Teleporter, ReviveChip, EnergyCell, DataChip, XPcrystal และ BonusChest

ใช้ ID เดิมตามตัวพิมพ์ในเอกสาร/Manifest รวมถึง `XPcrystal` เว้นแต่ผ่าน Migration; ในโค้ดและ save ตัวแรกเป็นตัวเล็ก เช่น `repairKit`, `xPcrystal`

## 08 · Skill, Cards และ Combat VFX

### Skill ประจำสาย / Ultimate พื้นฐาน (ในเกมแล้ว)

| Line / Character | Skill (asset ID) | T5 Ultimate |
|---|---|---|
| Sprout | Roar (`skill-roar`) | — |
| Gale / Clawkit | Sonic Dive (`skill-sonic-dive`) | Sky Dominion (`ult-stratorex`) |
| Ember จาก T3 | Rocket Salvo (`skill-rocket-salvo`) | King Breaker (`ult-siegemane`) |
| Venom | Magma Burst (`skill-magma-burst`) | Volcanic Cataclysm (`ult-caldera`) |
| Boulder | Iron Fortress (`skill-iron-fortress`) | Titan Bulwark (`ult-bastion`) |
| Tide | Abyss Reaper (`skill-abyss-reaper`) | Leviathan Vortex (`ult-abysscoil`) |

Ultimate ใช้กติกาเดียวกับ Skill ของสายนั้น ต่างกันที่ชื่อ ไอคอน และ FX

การ์ดในด่าน 11 แบบ (Icon Pack เรียก Level Up Cards): POWER, OVERCLOCK, REACH, ROCKET, FLAME RING, TESLA, DRONE, ARMOR, REPAIR, SERVO, FULL REPAIR. ใช้ร่วมทุกสาย; อ้างอิง Icon ID ใน Skill-Card Pack. เก็บของครบแล้วเลือก 1 จาก 3; การ์ด 10 แบบแรกซ้อนได้ใบละ 5 ขั้น ส่วน FULL REPAIR ฟื้น HP เต็ม; การ์ดหมดเมื่อจบด่าน

### God Combat FX (LOCKED แนวคิด; ในเกมแล้ว)

| God T5 | Normal Attack FX | Ultimate FX | Aura |
|---|---|---|---|
| Siegemane | Solar Fang | Divine King Breaker | Solar Halo |
| Stratorex | Seraphic Talon | Heaven's Dominion | Sky Crown |
| Caldera | Divine Magma Bite | Divine Cataclysm | Emerald Crucible |
| Bastion | Celestial Bulwark | Heavenly Fortress | Titan Aegis |
| Abysscoil | Tidal Crescent | Divine Leviathan | Leviathan Halo |

15 FX, 90 เฟรม. ID รูปแบบเดิม `god-attack-<character-lowercase>`, `god-ultimate-<character-lowercase>`, `god-aura-<character-lowercase>`. ใช้ Override เฉพาะ **Tier 5 + God + Character ตรง ID**; T4 God ใช้ FX พื้นฐานกับออร่ารวม (`divine-aura`) และแสงทองตอนกระทบ; Rarity อื่นใช้ FX พื้นฐานเดิม. ไม่ทำลาย 6 Skill/5 Ultimate เดิม, ไม่ปรับ Stat/Skill logic จากการเปลี่ยน FX เพียงอย่างเดียว

### Art/Dev FX policy

- สื่อพลังจาก silhouette, anticipation, impact, follow-through, recovery และสีธาตุ ไม่ใช่เพียงเปลี่ยนสี FX เดิม
- Body, Aura และ FX ที่สร้างแยกให้เป็น render layer อิสระ. Aura อยู่หลัง Character และไม่บังตาหรือ UI
- ผูก damage event, timing, pivot, mirror และ attach point กับ data. Animation frame เป็นสัญญาณ sync ไม่ใช่ผู้ตัดสิน Damage ทุกเฟรม
- Hit Stop, Screen Shake, Flash, Particles เป็นค่าปรับได้และไม่กระทบ simulation; ระวังภาพกระพริบแรง และรองรับลด FX/Shake
- ถ้า Animation มี FX วาดรวมในเฟรม (เช่น Mutant V9) ห้ามเปิด FX เดิมทับซ้ำ; ตรวจในเกมจริงทุก state

## 09 · Asset Contract — สิ่งที่ต้องรักษา

### รูปแบบไฟล์ที่มีหลักฐานแล้ว (BASELINE)

| Pack / Type | Contract ที่มีอยู่ |
|---|---|
| V9 Sprites | PNG โปร่งใส; 256×256/cell, sheet 1536×256 (6×1); 20 Character + 20 Ant พื้นฐาน; หันซ้าย; pivot normalized (0.5, 0.03125) จากล่างซ้าย |
| V9 Rarity Full Design | 64 concept/idle (512×512 / 256×256), Normal sheet เดิม; Aura แยก |
| V9 Rarity Animation | 64 ร่างเป้าหมาย, 6-frame contract เดียวกับ V9; ใช้ Manifest ตรวจ completeness/issue ของแต่ละร่าง |
| V9 Mutant Ant Animation | 20 Mutant × 6 frames; 320×320/cell, 1920×320 sheet; element atlas 1920×1280; pivot (160,270) จากบนซ้าย |
| V9 Combat FX | 6 skill × 6 frames (256×256); 5 ultimate × 8 frames (512×512); ตำแหน่ง/timing ตาม Manifest |
| V9 God Combat FX | 15 × 6 frames; Attack/Aura 256×256, 6×1; Ultimate 512×512, 3×2; Alpha layer แยก |
| Skill / Card Icon | PNG โปร่งใส 256×256 ต่อ Icon; ชื่อ `skill-*.png`, `ult-*.png`, `card-*.png` |
| Parts / Items / Maps / GUI | ใช้ชื่อ, ขนาด, rect, path ตาม Manifest ของ Pack โดยตรง; ไม่บังคับทุกชนิดเป็น 256×256 |

V9 body frame order: 0 Idle · 1 Walk A · 2 Walk B · 3 Attack · 4 Damaged · 5 Die. Idle เดิมเป็นภาพเดียว; การขยับบางส่วนใน Preview เป็น animation จากโค้ด. Clip sequence, ms/frame, loop และ death hold ให้อ่าน `manifest.json`.

Mutant frame order: 0–1 Idle · 2 Wind-up · 3 Impact · 4 Follow-through · 5 Recovery. Attack FX ฝังมากับเฟรม; Pack นี้ยังไม่ใช่ Walk/Damaged/Die set. อย่าใช้ frame order ของ V9 Body กับ Mutant โดยตรง

### เกมแปลงภาพอย่างไร (ในเกมแล้ว)

- `game/evo/art.py` อ่านต้นฉบับจาก `docs/GameConcept/3Metal-EVO-Battle-Sprites/` แล้วสร้าง WebP ใน `game/evo/art/` เกมไม่เปิดต้นฉบับโดยตรง
- Ultimate 512 px และ Mutant 320 px ถูกย่อเป็น cell 256 px; ไอคอนสกิล/การ์ดเป็น 160 px
- ค่า timing, scale และค่าของ Mutant อ่านจาก Manifest ไปที่ `game/evo/config/fx.json` และ `mutant.json`; ห้ามแก้สองไฟล์นี้ด้วยมือ
- `Rarity-Full-Design` ยังไม่ใช้ในเกม เก็บไว้เป็น Visual Reference

### กฎส่งมอบ Asset ใหม่ (PROPOSAL เป็นมาตรฐานงานถัดไป)

- ต้องมี PNG alpha จริง ไม่มีพื้นหลัง, ขอบไม่ติด cell, ไม่มี text/watermark, ไม่มีการตัดส่วนสำคัญ; ไฟล์ Preview ทำแยกได้
- Model ในที่นี้คือ 2D character design/model sheet; คง silhouette, proportion, direction, weapon, palette และจุดยึดระหว่างทุก frame. ห้ามยืดแต่ละเฟรมเพื่อให้พอดี
- โดยปกติส่ง Source Reference, Preview, Individual Frames, Atlas/Sheet, Manifest และ README; ส่งเฉพาะส่วนที่เปลี่ยนเมื่อเป็น patch
- Manifest ขั้นต่ำที่เสนอ: `assetId, characterId/enemyId, element, tier, rarity, artVersion, packVersion, sourceRef, status, frameSize, rects, pivot, origin, direction, clips, fps/durations, impactEvent, fxMode, filePath` (ใช้เฉพาะฟิลด์ที่ตรงประเภท)
- ID และ path เดิมต้องคงอยู่ อย่าสร้าง naming convention ใหม่แล้วเปลี่ยนของเก่าทีเดียว. ถ้าจะเพิ่ม alias ให้เก็บ mapping/compatibility และตรวจ Save เก่า
- ทดสอบไฟล์เปิดได้, alpha, จำนวนเฟรม, ขนาด, padding, pivot, rect ไม่ทับ, frame→atlas ตรงกัน; จากนั้น QA visual และทดลองใน engine จริงก่อน mark VERIFIED
- ก่อนเพิ่ม Rarity/Tier/Enemy ให้คำนวณจำนวนเฟรม Memory/Texture atlas และ Asset ที่ reuse ได้; ไม่สร้าง body animation ใหม่เพื่อผลที่ทำด้วย Aura/FX overlay ได้

## 10 · โครงสร้าง Project Resources

โครงสร้างจริงใน Repository (`13goat/ant-kingdom`):

```text
ant-kingdom/
  docs/GameConcept/                 # ต้นฉบับของเจ้าของ
    Instructor/                     # ไฟล์นี้ (MD) และฉบับอ่าน (HTML)
    1Evo/  2GamePlay/               # ภาพและหน้าแนวคิด
    3Metal-EVO-Battle-Sprites/      # Art V9, Maps, GUI, Items และแผน Crafting/Utility
  docs/Learn/Spec/GAME.md           # Game Spec
  docs/Learn/Reference/             # metal-evo-architecture.html (โครงสร้างโค้ด)
  docs/decisions/0033-metal-evo.md  # Decision Log
  docs/Project/                     # WIP, WORKLOG, รายงาน playtest
  docs/wiki/                        # Wiki 6 หน้า สร้างจากข้อมูลเกม
  docs/play/                        # เกมที่ build แล้ว (GitHub Pages)
  game/evo/                         # โค้ดเกม (TypeScript)
  game/evo/config/                  # crafting, utility, mutant, fx (JSON ที่สร้างจากต้นฉบับ)
  game/evo/art/                     # ภาพ WebP ที่เกมใช้
  game/test/                        # Unit test และ save-ids.json
```

ต้นฉบับภาพ 6 Pack ยังอยู่ในเครื่องของเจ้าของเท่านั้น ไม่ได้อยู่ใน Git: Combat-FX, God-Combat-FX, Mutant-Ant-Animation, Rarity-Animation, Rarity-Full-Design และ Skill-Card-Icons. ผู้ที่ต้องรัน `art.py` ต้องขอไฟล์จากเจ้าของก่อน

### Single Source of Truth

- ข้อมูลกลางตอนนี้คือ `game/evo/config/*.json` กับ `game/evo/data.ts`, `mutant.ts` และ `meta.ts` สำหรับ Character, Enemy, Item, Recipe, Skill, FX และ Map; ใช้ stable ID เชื่อมข้อมูล ไม่ copy ตัวเลขซ้ำหลาย Doc
- GDD กำหนดหลักการ, Art Bible กำหนดภาพ, Manifest กำหนดไฟล์จริง, Decision Log กำหนดเหตุผล/การอนุมัติ, Wiki เป็นหน้าอ่านที่สร้างจากข้อมูลเหล่านั้น ไม่ใช่แหล่งที่แก้ Balance แยก
- **PROPOSAL:** Asset Registry เก็บ pack name, path/link, version, checksum, asset type, associated IDs, supersedes, approval status, integration status และ QA evidence
- ให้เปลี่ยน Spec ผ่าน Change Request เท่านั้น ระบุ old/new, เหตุผล, impacted IDs/files, backward compatibility, test plan, owner, approval, effective version และวันที่
- สำหรับ ChatGPT Project ให้ใส่ MD นี้ใน Resources และนำกฎข้อ 01 ไปใส่ Project Instructions; แนบ Reference/Manifest ที่ใช้บ่อย. สำหรับ Claude Code/Codex ให้อ้าง MD จากไฟล์ instruction ของ Repository ไม่ต้องทำสำเนาเนื้อหาคนละฉบับ

## 11 · Workflow และ Definition of Done

1. **Brief:** เป้าหมาย/ขอบเขต + ID + Source + Spec version; ระบุสิ่งที่ห้ามเปลี่ยน
2. **Validate:** ตรวจข้อมูลจริงที่มีอยู่ เทียบ version และรายงาน conflict/unknown
3. **Pilot:** งาน Art ใช้ 1 ตัวอย่างเทียบ Reference; งาน Dev ใช้ slice เล็กหรือ test fixture
4. **Review:** Owner ตรวจ visual/gameplay; บันทึก Decision ID ก่อนทำ Batch หรือแก้กฎที่ล็อก
5. **Produce:** ผลิตตาม Contract, ทำ Manifest/Preview และ Update Data โดยไม่ลบของเก่าโดยพลการ
6. **QA:** ตรวจ static file/data + visual + actual engine, save/reload, edge case; ระบุ PASS/FAIL/NOT TESTED ตามหลักฐาน
7. **Handoff:** ส่งเฉพาะไฟล์และ changelog ที่เกี่ยวข้อง พร้อมวิธี integrate และ rollback; update Registry/Decision Log/Wiki ภายหลังจากต้นฉบับ

**Checklist ก่อนส่งงาน**

- [ ] อ้างอิง Metal EVO เท่านั้น, V9/Spec version ถูกต้อง
- [ ] ID, Tier, Rarity, Element, Map/Recipe/Skill ตรง Database
- [ ] ภาพ robot 100% และ Design lock ตรง Reference; preview สี/ขนาด/มุม/animation ผ่าน visual review
- [ ] Asset alpha/rect/pivot/metadata ถูกต้อง ไม่มี FX ซ้ำ
- [ ] Gameplay change มี config + test และไม่เปลี่ยน balance/Save โดยพลการ
- [ ] มี source/manifest/decision ID, ผลทดสอบจริง และรายการที่ยังไม่ทดสอบ
- [ ] Owner approve ตาม workflow ก่อน promote เป็น Production

**Change Request ตัวอย่าง (template):** `CR-ID / วันที่ / ผู้เสนอ / Spec เดิม / Spec ใหม่ / เหตุผล / ระบบหรือ Asset ที่ได้รับผล / Migration / QA / สถานะ / ผู้อนุมัติ / Effective version`

## 12 · Resource Index และรายการที่ต้องอัปเดต

ภาพและแผนอยู่ใต้ `docs/GameConcept/3Metal-EVO-Battle-Sprites/` ยกเว้นที่ระบุไว้ แผน HTML มีค่า Proposal ปนอยู่ ให้ยึดไฟล์นี้กับ GAME.md เมื่อไม่ตรงกัน

| Resource | ใช้ทำอะไร | อยู่ที่ไหน |
|---|---|---|
| เกม | เล่นและทดสอบ | [GitHub Pages](https://13goat.github.io/ant-kingdom/play/) |
| Wiki | ร่าง มด Mutant ไอเทม และ FX | [GitHub Pages](https://13goat.github.io/ant-kingdom/wiki/) |
| Architecture | โครงสร้างโค้ดและ keyword | [metal-evo-architecture.html](../../Learn/Reference/metal-evo-architecture.html) |
| Game Spec | กติกาของเกม | [GAME.md](../../Learn/Spec/GAME.md) |
| Decision Log | เหตุผลและการตัดสินใจ | [ADR 0033](../../decisions/0033-metal-evo.md) |
| Metal-EVO-V9-Sprites | ตัวละครและมดพื้นฐาน, Normal Reference, frame contract | ใน Git |
| Metal-EVO-V9-Items | ไอคอน, Recipe Manifest, Crafting Plan, Utility Item Plan | ใน Git |
| Maps, GUI | ฉาก 5 Map + Lab, ปุ่มและ HUD | ใน Git |
| Metal-EVO-Fields.html, Metal-EVO-Battle.html | Prototype แนวคิด Field/Battle (ไม่ใช่เกมปัจจุบัน) | ใน Git ที่ `docs/GameConcept/2GamePlay/` |
| Metal-EVO-V9-Skill-Card-Icons | 6 Skill, 5 Ultimate, 11 Card icons | เครื่องเจ้าของ |
| Metal-EVO-V9-Rarity-Animation | ชุดเกรด High/Special/God และ `divine-aura` | เครื่องเจ้าของ |
| Metal-EVO-V9-Rarity-Full-Design | 64 ร่างสำหรับ Visual Reference (ยังไม่ใช้ในเกม) | เครื่องเจ้าของ |
| Metal-EVO-V9-Combat-FX | Skill/Ultimate FX พื้นฐาน | เครื่องเจ้าของ |
| Metal-EVO-V9-God-Combat-FX | God T5 FX override + aura | เครื่องเจ้าของ |
| Metal-EVO-V9-Mutant-Ant-Animation | Mutant Idle/Attack + baked FX | เครื่องเจ้าของ |

### ข้อมูลเทคนิคที่ยืนยันแล้ว

| รายการ | ค่า |
|---|---|
| Platform | เว็บ (เล่นใน browser) |
| Engine | เขียนเองด้วย TypeScript + Canvas 2D; simulation 30 Hz แบบกำหนด seed ได้ |
| Repository | `13goat/ant-kingdom` โฟลเดอร์ `game/evo` |
| Deploy | GitHub Pages จาก `docs/` |
| จำนวนในเกม | 20 species, 64 รูปลักษณ์, 20 Ant พื้นฐาน, 20 Mutant, 71 ไอเทม |
| QA | Unit test และ Playwright playtest (รายงานใน `docs/Project/results/evo-playtest/`) |

### สิ่งที่ Owner / Dev ต้องยืนยันก่อนกำหนด Master v1.0

| Priority | รายการที่ยังเปิดอยู่ | เจ้าของงานที่เสนอ |
|---|---|---|
| P0 | ผลจากผู้ใช้จริง: ความสนุก, ความยาก, เวลาถึง T5, อัตราดรอป | Owner / Game Design |
| P0 | Reference Normal ที่ Lock ต่อ Character, Rarity variant และ Enemy; ตรวจ continuity ของทุกเฟรม | Art / Owner |
| P1 | จะเก็บต้นฉบับภาพ 6 Pack ไว้ที่ไหนให้ทีมเข้าถึงได้ | Owner / Dev |
| P1 | Login และ save บน cloud | Owner / Dev |
| P1 | จะเปิด Utility P1 หรือไม่ และเปิดตัวใดก่อน | Game Design |
| P2 | Co-op, PvP, เลข Game build และ Asset Registry | Owner / Dev |

**ข้อจำกัด:** version 0.2.0 ตรวจเทียบกติกาและตัวเลขกับโค้ดและ config เท่านั้น ไม่ได้ตรวจภาพทุกเฟรมใหม่ กฎ Art ในข้อ 04 และ Contract ของ Pack ในข้อ 09 คงตาม 0.1.0

### Revision Log

| Version | วันที่ | รายละเอียด | สถานะ |
|---|---|---|---|
| 0.2.0 | 2026-12-28 | ปรับให้ตรงกับเกมที่ commit `dedd072`: เกรดไม่สุ่ม, ไม่มี EXP, เพิ่ม Tune-up / Battle / การเรียนรู้ของมด / AUTO / Save, ค่าจริงของ Crafting, Drop, Utility P0 และ Mutant, โครงสร้าง Repository จริง | ตรงกับโค้ด; ตัวเลขรอผลผู้ใช้จริง |
| 0.1.0 | 2026-12-28 | รวบรวม Project Instructions จาก Metal EVO, Art V9, Craft/Utility, Rarity, Mutant และ Combat FX | Review baseline; ยังรอ Owner ยืนยันกับเกมจริง |
