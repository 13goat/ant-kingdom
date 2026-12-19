# Ant Kingdom: Frontier

เกมสร้างอาณาจักรบนเว็บ สู้กับอาณาจักรมดที่ใช้ชีวิตของมันเอง (milestone G1: เล่นคนเดียว)
spec: [GAME.md](../docs/Learn/Spec/GAME.md) · เหตุผลของสถาปัตยกรรม: [ADR 0031](../docs/decisions/0031-web-coop-game.md)

## เล่น

ต้องมี Node.js 20 ขึ้นไป

```powershell
cd game
npm install        # ครั้งแรกครั้งเดียว
npm start          # แล้วเปิด http://localhost:8080
```

เปิดแผนที่เดิมซ้ำได้ด้วย `http://localhost:8080/?seed=1004` · เปลี่ยน port ด้วย `$env:PORT = 9000`
ตอนนี้เปิดได้เฉพาะเครื่องนี้ ถ้าจะเล่นจากมือถือใน Wi-Fi เดียวกันให้ตั้ง `$env:HOST = "0.0.0.0"` ก่อน `npm start`

| ปุ่ม | ทำอะไร |
|---|---|
| W A S D หรือกดค้างบนแผนที่ | เดินฮีโร่ |
| 1 2 3 4 | เก็บเกี่ยว / ขยายเขต / ป้องกัน / เดินทัพ |
| E / T | สร้างค่าย / หอ ตรงที่ฮีโร่ยืน |
| Space | ฟาดรอบตัว |
| P | พัก |

## โครงสร้าง

| โฟลเดอร์ | หน้าที่ | ห้าม |
|---|---|---|
| `sim/` | กติกาทั้งหมด · `config.ts` เก็บตัวเลขทุกตัว · `view.ts` ตัดสินว่าผู้เล่นเห็นอะไรได้ | วาดภาพ ใช้ network อ่านนาฬิกา |
| `server/` | ห้อง เวลา WebSocket | เชื่ออะไรจาก browser นอกจากคำสั่ง |
| `client/` | วาดภาพและรับปุ่ม | ตัดสินผลการแข่ง |
| `lab/` | bot และการแข่งแบบไม่มีจอ | ถูกใช้ตอนคนเล่น |
| `config/queen-rules.json` | นิสัยของนางพญา ไฟล์เดียวที่ lab จะปรับ | |

## คำสั่งสำหรับพัฒนา

```powershell
npm test           # กติกา, หมอก, server
npm run check      # ตรวจ type
npm run bots       # bot 4 แบบบน 12 แผนที่
'{"seed": 1, "bot": "steady"}' | npx tsx lab/headless.ts --jsonl    # ช่องทางของ Python lab
```
