# Ant Kingdom: Last Fortress

คุณคือหุ่นยนต์ป้อมปราการกลางดงมด อยู่ให้นานที่สุด ไม่มีแพ้ชนะ มีแค่เวลา
spec: [GAME.md](../docs/Learn/Spec/GAME.md) · เหตุผลของการออกแบบ: [ADR 0032](../docs/decisions/0032-walking-fortress.md)

## เล่น

ต้องมี Node.js 20 ขึ้นไป

```powershell
cd game
npm install        # ครั้งแรกครั้งเดียว
npm start          # แล้วเปิด http://localhost:8080
```

| ปุ่ม | ทำอะไร |
|---|---|
| W A S D ลูกศร หรือกดค้างบนจอ | เดิน (ยิงเอง เก็บของเอง) |
| Space หรือปุ่มแดง | เรียกมด ได้ของ ×1.5 |
| 1 2 3 หรือคลิก | เลือกการ์ด |
| P / M | พัก / ปิดเสียง |

เปิดแผนที่เดิมซ้ำได้ด้วย `http://localhost:8080/?seed=1004` · เปลี่ยน port ด้วย `$env:PORT = 9000`
ถ้าจะเล่นจากมือถือใน Wi-Fi เดียวกันให้ตั้ง `$env:HOST = "0.0.0.0"` ก่อน `npm start`
เกมสร้างอาณาจักรรุ่นก่อน (G1) ยังเล่นได้ที่ `http://localhost:8080/kingdom` แต่ไม่พัฒนาต่อ

## โครงสร้าง

| ที่ | หน้าที่ |
|---|---|
| `fort/sim.ts` | กติกาทั้งหมดและตัวเลขทุกตัว (`RULES`) · นิสัยของราชินี (`QUEEN`) ที่ lab ปรับได้ · ห้ามวาดภาพหรืออ่านนาฬิกา |
| `fort/view.ts` `fort/sound.ts` `fort/text.ts` `fort/main.ts` | ภาพ เสียง ข้อความ และปุ่ม |
| `fort/bots.ts` | bot ที่ตรวจว่าปุ่มเรียกมดมีความหมาย |
| `server/` | ส่งหน้าเว็บ และรันเกมรุ่นก่อน |
| `sim/` `client/` `lab/` `config/` | เกมรุ่นก่อน (`fort/` ใช้แค่ `sim/rng.ts`) |

## คำสั่งสำหรับพัฒนา

```powershell
npm test             # ทั้งสองเกม
npm run check        # ตรวจ type
npm run fort-bots    # เทียบวิธีเรียกมดบน 40 รอบ
npm run bots         # bot ของเกมรุ่นก่อน
```
