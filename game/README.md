# Metal EVO

เลือกแผนที่ สู้มด 3 wave ล้มราชินี แล้วใช้ชิ้นส่วนวิวัฒน์หุ่นของคุณ
spec: [GAME.md](../docs/Learn/Spec/GAME.md) · เหตุผลของการออกแบบ: [ADR 0033](../docs/decisions/0033-metal-evo.md)

## เล่น

ต้องมี Node.js 20 ขึ้นไป

```powershell
cd game
npm install        # ครั้งแรกครั้งเดียว
npm start          # แล้วเปิด http://localhost:8080
```

| ปุ่ม | ทำอะไร |
|---|---|
| W A S D ลูกศร หรือกดค้างบนจอ | เดิน (โจมตีเอง เก็บของเอง) |
| Space | สกิล |
| E | เรียกมดก่อนเวลา ได้ของ ×1.5 |
| T หรือปุ่ม AUTO | เล่นสนามอัตโนมัติ (เฉพาะระดับที่เคยชนะเอง) |
| 4 5 6 หรือปุ่มไอเทม | ใช้ไอเทมในกระเป๋า (Rocket Boost, Radar, Repair Kit) |
| A / G / S ใน battle | ATTACK / GUARD / SKILL |
| 1 2 3 หรือคลิก | เลือกการ์ด |
| P / M | พัก / ปิดเสียง |
| 💬 ให้ความเห็น (หน้าเลือกแผนที่ และหน้าจบด่าน) | เปิดแบบฟอร์มสำหรับผู้ทดสอบ (`docs/feedback/`) |
| 💾 SAVE (หน้าเลือกแผนที่) | คัดลอกหรือโหลดรหัส save · เริ่มใหม่ทั้งหมด |

เล่นออนไลน์ได้ที่ https://13goat.github.io/ant-kingdom/play/ (ไม่ต้องลงอะไร) ·
เปิดแผนที่เดิมซ้ำได้ด้วย `http://localhost:8080/?seed=1004` · เปลี่ยน port ด้วย `$env:PORT = 9000`
ถ้าจะเล่นจากมือถือใน Wi-Fi เดียวกันให้ตั้ง `$env:HOST = "0.0.0.0"` ก่อน `npm start`
เกมก่อนหน้ายังเล่นได้: ป้อมเดินได้ที่ `http://localhost:8080/fort` และเกมสร้างอาณาจักร (G1) ที่ `http://localhost:8080/kingdom`

## โครงสร้าง

| ที่ | หน้าที่ |
|---|---|
| `evo/field.ts` `evo/battle.ts` | กติกาของสนามและ battle รวมถึงการเรียนรู้ของมด · ห้ามวาดภาพหรืออ่านนาฬิกา |
| `evo/data.ts` `evo/meta.ts` | เผ่า ชิ้นส่วน ร่าง สูตร และ save (รวมรหัส save และการรับของตอนจบด่าน) · `test/save-ids.json` ล็อก id ที่อยู่ใน save |
| `evo/draw.ts` `evo/main.ts` `evo/text.ts` | ภาพ หน้าจอ และข้อความ (รวมหน้า Tune-up และเกรด) |
| `evo/fx.ts` `evo/config/fx.json` | effect สกิลของแต่ละร่าง และชุด God ของร่าง tier 5 (ภาพอย่างเดียว ไม่แตะดาเมจ) · `fx.json` สร้างโดย `art.py` จากชุด Combat-FX และ God-Combat-FX |
| `evo/art.py` | สร้าง `evo/art/` จาก `docs/GameConcept` |
| `evo/mutant.ts` `evo/config/mutant.json` | Danger Event: มดกลายพันธุ์ที่ไล่หุ่นในสนาม ค่าพลัง battle และของรางวัล · `mutant.json` สร้างโดย `art.py` |
| `evo/utility.ts` `evo/config/` | ไอเทม Utility และตัวเลขจากแผน Crafting/Utility ของเจ้าของ (`npm run evo-plans` คัดลอกใหม่) |
| `evo/auto.ts` | ตัวเล่นอัตโนมัติของสนาม ใช้ทั้งปุ่ม AUTO และ bot |
| `evo/bots.ts` | bot ที่ใช้ตรวจสมดุล |
| `fort/sim.ts` | กติกาทั้งหมดและตัวเลขทุกตัว (`RULES`) · นิสัยของราชินี (`QUEEN`) ที่ lab ปรับได้ · ห้ามวาดภาพหรืออ่านนาฬิกา |
| `fort/view.ts` `fort/sound.ts` `fort/text.ts` `fort/main.ts` | ภาพ เสียง ข้อความ และปุ่ม |
| `fort/bots.ts` | bot ที่ตรวจว่าปุ่มเรียกมดมีความหมาย |
| `server/` | ส่งหน้าเว็บ และรันเกมรุ่นก่อน |
| `sim/` `client/` `lab/` `config/` | เกมรุ่นก่อน (`fort/` ใช้แค่ `sim/rng.ts`) |

## คำสั่งสำหรับพัฒนา

```powershell
npm test             # ทั้งสามเกม
npm run check        # ตรวจ type
npm run evo-bots     # สมดุลของ Metal EVO
npm run evo-play     # เล่นใน Edge จริงด้วย Playwright แล้วเขียนรายงานพร้อมภาพ (ราว 6 นาที)
npm run evo-play -- video   # เหมือนกัน และอัดวิดีโอแผนที่ละไฟล์ (ครั้งแรก: npx playwright-core install ffmpeg · ต้องมี uv)
npm run evo-site     # สร้าง docs/play/ ใหม่ สำหรับ GitHub Pages (รันทุกครั้งที่แก้เกม แล้ว commit)
npm run evo-wiki     # สร้าง docs/wiki/ (หน้าแรก, ร่างทั้ง 20, มดทุกตัว, มดกลายพันธุ์, ไอเทม, Effect โจมตี, ตัวละครใหม่) จากข้อมูลของเกม · รันหลัง evo-site
npm run fort-bots    # เทียบวิธีเรียกมดบน 40 รอบ
npm run bots         # bot ของเกมรุ่นก่อน
```
