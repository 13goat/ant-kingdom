# 0033 — Metal EVO: wave fields, duels, and parts that evolve the robot

- **Status:** prototype built on 2026-12-20 from the owner's concept; the owner has not played it yet.
- **Size:** big (what the game is).
- **Changes:** ADR 0032 for the main page. The walking fortress stays playable at `/fort`, the kingdom at `/kingdom`.

## Context

The owner liked the walking fortress, then drew a full concept (`docs/GameConcept/`): 20 robot forms in 5 tiers, 5 ant
tribes, maps, drops and a battle scene. They described two modes: choose a map and fight waves (3 waves first), and a
battle scene when a bonus or boss appears. They expect ML to matter most in the field, and to guess attacks in battle.

## Decision

1. **The field keeps the fortress core:** walk, fight by itself, cards, and calling ants early for 1.5 times the loot.
   One skill is added. A run is 3 waves of 3 squads, then the queen.
2. **The battle is a guessing game.** Both choose at once: ATTACK beats SKILL, SKILL beats GUARD, GUARD beats ATTACK.
   The ant's body language is honest about 70% of the time. Catching a carrier starts a soldier battle; wave 3 ends in a queen battle.
3. **Evolution follows the concept's tree.** Parts decide the form, not luck. Parts are kept after a defeat.
4. **The ants learn while you play, with small models:** the queen of each tribe learns which ants and tactics hurt
   you (kept in the save); the battle ant learns your habits from counts. Both tell the player what they think.
   No neural network yet: one player gives too little data for it.
5. **Pictures are made from the concept by `game/evo/art.py`.** The originals are never changed.
   Since 2026-12-26 units and parts come from the owner's V9 sheets (six poses per unit, ants included).
6. **Added 2026-12-21: a map at level L drops only what a tier L+1 form needs.** Hearts for tier 3 come from queens
   at level 2, tier 4 weapons and armour from soldiers at level 3, tier 5 hearts at level 4; below that they drop seeds.
   The owner noticed that one map at level 1 could reach tier 3.
8. **Added 2026-12-26: crafting and utility follow the owner's two V9 plans** (`Metal-EVO-Crafting-Plan.html`,
   `Metal-EVO-Utility-Item-Plan.html`). `npm run evo-plans` copies their configs into `game/evo/config/`; a test keeps
   the recipes equal to the plan. Parts drop as fragments and are put together; a recipe takes one of each part and
   1/1/2/3 seeds; six cross paths to tier 4 take six seeds of the target line. Utility phase P0 only: Scrap and Gear
   Coin, a workshop of four recipes, a pouch of three kinds and six items. Battles still come from the run
   (carrier → soldier, wave 3 → queen), not from kill counts, because that loop was already tested.
   The pouch stays packed between runs instead of emptying at the end of each.
   **Changed 2026-12-27 (owner, option D):** a beaten queen gives 1 heart fragment (not 1–3, no whole heart) and a
   core fragment 5% of the time (not 30%). Bots then take 2–10.5 hours to tier 5 instead of 45–114 minutes.
9. **Added 2026-12-27: Tune-up (owner).** Parts of a form one already has are useless for its recipe, so they tune
   that form: HP and ATK +3% a level, DEF 2% less hurt a level, 10 levels each; level n costs n of the form's own
   parts and 10n Gear Coin. Levels belong to the form and are kept in the save (`tune`). Cosplay sets came next
   (item 10).
10. **Added 2026-12-27: grades (owner).** Fusing a form one has again with its first recipe raises its grade:
    Normal, High, Special, God, as far as the owner's art goes (tier 2 to High, tier 3 to Special, tiers 4–5 to
    God). A grade is a look plus a higher tune-up cap (10/15/20/25), not more power by itself, so it does not
    overlap Tune-up. Any reached look can be worn; God adds the static aura. Skill, ultimate and level-up card
    icons come from the owner's V9 icon set; tier 5 skills take the names the art suggests.
11. **Added 2026-12-27: combat effects (owner's FX pack).** Each skill plays the pack's effect, ultimates at tier 5,
    with the pack's per-form profile (scale, repeats, shake) and grade sizes; `art.py` copies them to
    `config/fx.json`. Pictures only: damage stays in the rules. Changed from the pack: each effect lasts at least
    0.56 s (the six-frame ones were 0.4 s, too quick to see) and ultimates are drawn 1.25×, not 2×, a skill.
    The pack's grade modifiers (1.25× size, more sparks) were too small to see, so God adds a golden glow and two
    rings where a skill lands (owner, 2026-12-27); drawn in code until there is art for it.
13. **Added 2026-12-27: God Combat FX (owner's pack) for the five tier 5 forms in the God grade.** A ground aura
    that loops at the feet (in place of the static aura), an effect on each basic attack (field swings and shots, and
    ATTACK in battle) and the pack's ultimate in place of the old one, once, without the gold burst of item 11.
    Pictures only. The pack's suggested sizes are against the robot; drawn at 0.75 (ultimates) and 0.9 (attacks) of
    that on the base the other effects use, since full size covered half the battle screen. Tier 4 God keeps item 11.
12. **Added 2026-12-27: Danger Event (owner's mutant ant pack).** With a tier 2+ form, 30% of runs plan a mutant of
    the map's tribe in wave 2 or 3 (Mad from tier 3). It chases the robot from the farthest door; outrun it for half
    the pack's seconds and it leaves; caught, it is a 1v1 battle in a darker scene. The owner chose: a loss costs HP
    (back to 15%) and the run goes on; a win gives one whole rare part plus 20 Gear Coin. Never a Legendary Core,
    so option D (item 9) stays the bottleneck. The pack's class numbers set the battle: def divides the player's
    damage (1 + 0.25·(def − 1)), Berserk's atk range [2, 5] grows its power as its HP drops. The plan uses its own
    random stream, so runs without a mutant are unchanged. Bots (60 seeds a form): caught 0–59% by class, won
    42–67% of the duels they met; the run win rate stays about the same (62%).
14. **Added 2026-12-28: loot is banked when a run ends, and the save can leave the browser (owner, before the first
    real testers).** What the field finds stays in the field (`found`, `fragsFound`) and goes into the save in one
    step in `finish()`, won or lost; quitting or closing the page mid-run gives nothing, and the pause screen says
    so. Before, each pickup was saved at once, so leaving early kept the loot. Pouch items used in a run are still
    spent at once. The save stays in localStorage at version 2; a 💾 SAVE panel gives it as a code (`MEVO.` + base64
    of the JSON) to copy, load or wipe, with a second press to confirm. A loaded code goes through `readSave`, so
    nothing in it is trusted. Why a code and not a file: it works the same on a phone, pastes into a chat, and lets
    a tester send their save with a bug report; Safari also clears a site's storage after about a week unused.
    `test/save-ids.json` lists every id and key a save can hold; a test fails if one is removed or renamed without
    a migration. Not chosen yet: accounts and a cloud save (Firebase or a Google Sheet), until real testers have
    played.
7. **Added 2026-12-21: AUTO for the field only, earned per map and level by winning it by hand.** It farms parts.
   Battles stay manual, because that is where the choices and the battle ant's learning are. An AUTO run opens
   no new level, and the queen forgets what she learned in it, since it was not the player she fought.

## Not chosen

| Option | Why not |
|---|---|
| Random transformation chances (1/4/15/80%) | the concept's tree already gives a goal to collect for |
| Co-op, PvP, bot mode now | the solo loop must be fun first |
| Training queens offline now | the numbers of the game still move; a trained queen would go stale |

## Consequences

- Skill mastery, co-op, bot mode and PvP are not in the prototype.
- The lab may tune `QueenParams` in `game/evo/field.ts`, never `RULES`.
- Amounts of parts and all balance numbers are guesses checked with bots, not with people.
