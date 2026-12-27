METAL EVO  /  V9  /  PROTOTYPE
Extract the archive and open index.html in a browser. Keep the folders together.
Characters and Ants contain one transparent 1536 x 256 PNG per unit. Slice from the left in 256 x 256 cells. Pivot (0.5, 0.03125) from bottom left. Flip X to face right.
Frames/<unit>/0.png ... 5.png contain the same cells separately.
0 Idle | 1 Walk A | 2 Walk B | 3 Attack | 4 Damaged | 5 Die
manifest.json clip values = [zero-based frame sequence, milliseconds per frame, loop].
Idle is a single pose. The preview adds a small vertical bob and a forward offset on Attack. For Die, hold frame 5. All clips repeat for inspection in the preview.
No projectiles, collision data or gameplay logic supplied separately. Some attack effects are drawn into the poses. These are handoff prototypes; fine details can differ between poses.

--- IN GAME / ใช้ในเกม (updated 2026-12-27) ---
Used. game/evo/art.py turns Characters/ and Ants/ sheets into game/evo/art/bot-<form>.webp and the ant sheets. Normal grade look of every form.
ใช้แล้ว: ชุด Normal ของทุกร่างและมดทุกตัว
