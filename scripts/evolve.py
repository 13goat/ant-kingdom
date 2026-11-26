"""Evolve the colony's behaviour settings, with random search as the control (ADR 0022).

One call runs, on the TRAINING seeds:
  1. evolution (selection + mutation), and
  2. random search with exactly the same number of simulation runs,
then scores the best genome of every generation on the VALIDATION seeds, which
neither search ever saw. Test seeds (401+) are locked and cannot be reached from here.

Usage:
    uv run python scripts/evolve.py --seed 1                 # ~1 hour on 10 cores
    uv run python scripts/evolve.py --seed 1 --population 6 --generations 2 --seeds 2 \
        --ticks 300 --out runs/evolution/smoke                # a quick smoke run

Writes <out>/steps.csv, genomes.csv, best.json, summary.md and curve.html.
"""

from __future__ import annotations

import argparse
import csv
import html
import json
import time
from pathlib import Path

from antkingdom import __version__
from antkingdom.cli import _git_commit
from antkingdom.config import load_config
from antkingdom.evolution import E1_GENES, Evaluator, Genome
from antkingdom.evolution.evolve import EvolutionSettings, evolve, random_search
from antkingdom.stats import mean_sd, paired

BASE = "configs/default.toml"
TICKS = 1200  # episode length (ADR 0021 rev 1)
NAMES = [g.path.split(".")[1] for g in E1_GENES.genes]
METHODS = {"evolution": "Evolution", "random": "Random search"}


def main() -> None:
    """Run both searches, validate, write the report."""
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--seed", type=int, required=True, help="the search's own random stream")
    p.add_argument("--population", type=int, default=20)
    p.add_argument("--parents", type=int, default=5)
    p.add_argument("--generations", type=int, default=12)
    p.add_argument("--sigma", type=float, default=0.15)
    p.add_argument("--sigma-decay", type=float, default=0.9)
    p.add_argument("--seeds", type=int, default=10, help="training and validation seeds each")
    p.add_argument("--ticks", type=int, default=TICKS)
    p.add_argument("--workers", type=int, default=10)
    p.add_argument("--out", default=None)
    args = p.parse_args()

    settings = EvolutionSettings(
        args.population, args.parents, args.generations, args.sigma, args.sigma_decay, args.seed
    )
    train = list(range(201, 201 + args.seeds))
    validation = list(range(301, 301 + args.seeds))
    out = Path(args.out or f"runs/evolution/seed{args.seed}")
    out.mkdir(parents=True, exist_ok=True)
    base = load_config(BASE)
    hand = E1_GENES.read(base)
    started = time.perf_counter()

    def evaluator() -> Evaluator:
        return Evaluator(E1_GENES, base, args.ticks, workers=args.workers)

    with evaluator() as ev:
        steps = {"evolution": evolve(ev, train, settings)}
        budget = ev.runs
        print(f"evolution: {budget} runs, {time.perf_counter() - started:.0f} s", flush=True)
    with evaluator() as ev:
        # Same stream as evolution, so both searches start from the same random genomes.
        steps["random"] = random_search(ev, train, budget, args.population, args.seed)
        spent = {"evolution": budget, "random": ev.runs}
        print(f"random search: {ev.runs} runs, {time.perf_counter() - started:.0f} s", flush=True)
    with evaluator() as ev:  # scoring only: never fed back into either search
        bests = list(dict.fromkeys([hand, *(s.best for m in steps for s in steps[m])]))
        on_train = dict(zip(bests, ev.episodes(bests, train), strict=True))
        on_val = dict(zip(bests, ev.episodes(bests, validation), strict=True))
    wall = time.perf_counter() - started

    def food(episodes: list) -> list[float]:
        return [float(e.food_collected) for e in episodes]

    def mean(values: list[float]) -> float:
        return sum(values) / len(values)

    # ------------------------------------------------------------------ files
    with (out / "steps.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(
            [
                "method",
                "step",
                "runs",
                "sigma",
                "mean_train_of_step",
                "best_train",
                "best_validation",
                "best_validation_alive",
                *NAMES,
            ]
        )
        for method, rows in steps.items():
            for s in rows:
                val = on_val[s.best]
                w.writerow(
                    [
                        method,
                        s.index,
                        s.runs,
                        f"{s.sigma:.4f}",
                        f"{s.mean_fitness:.1f}",
                        f"{s.best_fitness:.1f}",
                        f"{mean(food(val)):.1f}",
                        f"{mean([e.alive for e in val]):.1f}",
                        *s.best.values,
                    ]
                )
    with (out / "genomes.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["method", "step", "train_fitness", *NAMES])
        for method, rows in steps.items():
            for s in rows:
                for genome, fitness in s.scored:
                    w.writerow([method, s.index, f"{fitness:.1f}", *genome.values])

    finals: dict[str, Genome] = {"hand": hand} | {m: steps[m][-1].best for m in steps}
    (out / "best.json").write_text(
        json.dumps({k: E1_GENES.to_dict(g) for k, g in finals.items()}, indent=2) + "\n",
        encoding="utf-8",
    )

    lines = [
        f"# Evolution run, search seed {args.seed} (development run, ADR 0022)",
        "",
        f"antkingdom {__version__} · commit {_git_commit()} · base `{BASE}` · episode "
        f"{args.ticks:,} ticks · training seeds {train[0]}-{train[-1]} · validation seeds "
        f"{validation[0]}-{validation[-1]} · population {settings.population}, parents "
        f"{settings.parents}, generations {settings.generations}, sigma {settings.sigma} "
        f"x{settings.sigma_decay}/generation · budget {spent['evolution']:,} runs (evolution), "
        f"{spent['random']:,} (random search) · {wall / 60:.0f} min on {args.workers} workers",
        "",
        "Fitness = mean food collected at the end of an episode. Validation maps were never "
        "used for selection. No test seed was touched.",
        "",
        "## Final genomes",
        "",
        "| genome | " + " | ".join(NAMES) + " | train | validation | validation vs hand-set "
        "(paired) | workers alive (validation) |",
        "|---|" + "---:|" * (len(NAMES) + 4),
    ]
    for name, genome in finals.items():
        tr, va = food(on_train[genome]), food(on_val[genome])
        if name == "hand":
            versus = "—"
        else:
            r = paired(va, food(on_val[hand]))
            versus = f"{r.mean_diff:+.0f} (t = {r.t:+.2f}, {r.worsened}/{r.n} higher)"
        m, sd, _ = mean_sd(va)
        lines.append(
            f"| {name} | " + " | ".join(str(v) for v in genome.values) + f" | {mean(tr):,.0f} | "
            f"{m:,.0f} ± {sd:,.0f} | {versus} | {mean([e.alive for e in on_val[genome]]):.0f} |"
        )
    lines += [
        "",
        "## Learning curve",
        "",
        "| method | step | runs spent | mean of step (train) | best (train) | "
        "best on validation | best genome |",
        "|---|---:|---:|---:|---:|---:|---|",
    ]
    for method, rows in steps.items():
        for s in rows:
            lines.append(
                f"| {method} | {s.index} | {s.runs:,} | {s.mean_fitness:,.0f} | "
                f"{s.best_fitness:,.0f} | {mean(food(on_val[s.best])):,.0f} | {s.best.values} |"
            )
    (out / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    panels = {
        f"Training maps ({train[0]}-{train[-1]})": (
            {m: [(s.runs, s.best_fitness) for s in steps[m]] for m in steps},
            mean(food(on_train[hand])),
        ),
        f"Validation maps ({validation[0]}-{validation[-1]}), never used for selection": (
            {m: [(s.runs, mean(food(on_val[s.best]))) for s in steps[m]] for m in steps},
            mean(food(on_val[hand])),
        ),
    }
    title = f"Best genome so far vs simulation runs spent (search seed {args.seed})"
    (out / "curve.html").write_text(render(title, panels), encoding="utf-8")
    print("\n".join(lines[6 : 12 + len(finals)]))
    print(f"\n-> {out}")


# ---------------------------------------------------------------------- chart

CSS = """
.viz-root{color-scheme:light;--surface:#ffffff;--text:#191919;--text2:#666666;--grid:#e8e8e8;
--s1:#257de0;--s2:#f47230;--ref:#8a8a8a;background:var(--surface);color:var(--text);
font:14px/1.4 system-ui,sans-serif;padding:16px;max-width:1100px;margin:auto}
@media (prefers-color-scheme:dark){.viz-root{color-scheme:dark;--surface:#191919;--text:#efefef;
--text2:#9c9c9c;--grid:#333333;--s1:#338ced;--s2:#e76624;--ref:#8a8a8a}}
h1{font-size:16px;margin:0 0 4px}h2{font-size:13px;font-weight:600;margin:0 0 4px}
.sub,.legend,table{color:var(--text2);font-size:12px}.legend{display:flex;gap:16px;margin:8px 0}
.key{display:inline-block;width:14px;height:0;border-top:2px solid;vertical-align:middle;
margin-right:6px}.panels{display:grid;grid-template-columns:repeat(auto-fit,minmax(420px,1fr));
gap:16px}svg{width:100%;height:auto;display:block}svg text{fill:var(--text2);font-size:11px}
svg .val{fill:var(--text)}.line{fill:none;stroke-width:2;stroke-linejoin:round;
stroke-linecap:round}.dot{stroke:var(--surface);stroke-width:2}
.hit{fill:transparent}#tip{position:fixed;pointer-events:none;background:var(--surface);
color:var(--text);border:1px solid var(--grid);border-radius:6px;padding:6px 8px;font-size:12px;
display:none;box-shadow:0 2px 8px rgba(0,0,0,.15)}details{margin-top:12px}
td,th{padding:2px 10px;text-align:right}th:first-child,td:first-child{text-align:left}
"""

JS = """
const tip=document.getElementById('tip');
document.querySelectorAll('.hit').forEach(c=>{
 c.addEventListener('mousemove',e=>{tip.style.display='block';tip.textContent=c.dataset.tip;
  tip.style.left=(e.clientX+12)+'px';tip.style.top=(e.clientY+12)+'px';});
 c.addEventListener('mouseleave',()=>{tip.style.display='none';});});
"""


def render(title: str, panels: dict[str, tuple[dict[str, list[tuple[int, float]]], float]]) -> str:
    """A small-multiples line chart as one self-contained HTML page (shared y scale)."""
    values = [v for series, ref in panels.values() for pts in series.values() for _, v in pts]
    values += [ref for _, ref in panels.values()]
    lo, hi = min(values), max(values)
    pad = max(1.0, (hi - lo) * 0.08)
    lo, hi = lo - pad, hi + pad
    x_max = max(x for series, _ in panels.values() for pts in series.values() for x, _ in pts)
    width, height, left, right, top, bottom = 520, 300, 48, 96, 12, 34

    def sx(x: float) -> float:
        return left + (width - left - right) * x / x_max

    def sy(y: float) -> float:
        return top + (height - top - bottom) * (hi - y) / (hi - lo)

    tick = next(t for t in (10, 20, 50, 100, 200, 500, 1000) if (hi - lo) / t <= 6)
    y_ticks = [t for t in range(int(lo // tick) * tick, int(hi) + tick, tick) if lo <= t <= hi]
    x_ticks = [round(x_max * i / 4) for i in range(5)]
    colours = {"evolution": "var(--s1)", "random": "var(--s2)"}

    parts = []
    for heading, (series, ref) in panels.items():
        svg = [
            f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="{html.escape(heading)}">'
        ]
        for t in y_ticks:
            svg.append(
                f'<line x1="{left}" x2="{width - right}" y1="{sy(t):.1f}" y2="{sy(t):.1f}" '
                f'stroke="var(--grid)"/><text x="{left - 6}" y="{sy(t) + 4:.1f}" '
                f'text-anchor="end">{t:,}</text>'
            )
        for t in x_ticks:
            svg.append(
                f'<text x="{sx(t):.1f}" y="{height - bottom + 16}" text-anchor="middle">'
                f"{t:,}</text>"
            )
        svg.append(
            f'<text x="{(left + width - right) / 2}" y="{height - 4}" text-anchor="middle">'
            "simulation runs spent</text>"
        )
        svg.append(
            f'<line x1="{left}" x2="{width - right}" y1="{sy(ref):.1f}" y2="{sy(ref):.1f}" '
            f'stroke="var(--ref)" stroke-width="1"/>'
        )
        ends = [("hand-set", ref, "var(--ref)")]
        for method, pts in series.items():
            path = " ".join(
                f"{'M' if i == 0 else 'L'}{sx(x):.1f},{sy(y):.1f}" for i, (x, y) in enumerate(pts)
            )
            svg.append(f'<path class="line" d="{path}" stroke="{colours[method]}"/>')
            for x, y in pts:
                svg.append(
                    f'<circle class="dot" cx="{sx(x):.1f}" cy="{sy(y):.1f}" r="4" '
                    f'fill="{colours[method]}"/>'
                )
            ends.append((METHODS[method], pts[-1][1], colours[method]))
        # direct labels at the right edge, pushed apart so they never overlap
        ends.sort(key=lambda e: -e[1])
        y_last = -1e9
        for name, value, colour in ends:
            y = max(sy(value), y_last + 26)
            y_last = y
            x0 = width - right + 8
            svg.append(
                f'<line x1="{x0}" x2="{x0 + 10}" y1="{y:.1f}" y2="{y:.1f}" stroke="{colour}" '
                f'stroke-width="2"/><text class="val" x="{x0 + 14}" y="{y + 4:.1f}">'
                f"{value:,.0f}</text>"
                f'<text x="{x0 + 14}" y="{y + 16:.1f}">{name}</text>'
            )
        for method, pts in series.items():  # hover targets, larger than the marks
            for x, y in pts:
                svg.append(
                    f'<circle class="hit" cx="{sx(x):.1f}" cy="{sy(y):.1f}" r="10" '
                    f'data-tip="{METHODS[method]}: {y:,.0f} food after {x:,} runs"/>'
                )
        svg.append("</svg>")
        parts.append(f"<section><h2>{html.escape(heading)}</h2>{''.join(svg)}</section>")

    rows = []
    for heading, (series, ref) in panels.items():
        for method, pts in series.items():
            rows += [
                f"<tr><td>{html.escape(heading)}</td><td>{METHODS[method]}</td><td>{x:,}</td>"
                f"<td>{y:,.0f}</td><td>{ref:,.0f}</td></tr>"
                for x, y in pts
            ]
    return (
        '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
        f"<title>{html.escape(title)}</title><style>{CSS}</style></head>"
        f'<body class="viz-root"><h1>{html.escape(title)}</h1>'
        '<div class="sub">Mean food collected per episode by the best genome found so far. '
        "Higher is better. Both panels share one scale.</div>"
        '<div class="legend"><span><i class="key" style="border-color:var(--s1)"></i>'
        "Evolution</span>"
        '<span><i class="key" style="border-color:var(--s2)"></i>Random search</span>'
        '<span><i class="key" style="border-color:var(--ref);border-top-width:1px"></i>'
        "Hand-set genome (v1.3.0)</span></div>"
        f'<div class="panels">{"".join(parts)}</div>'
        "<details><summary>Table view</summary><table><tr><th>panel</th><th>method</th>"
        "<th>runs spent</th><th>best so far</th><th>hand-set</th></tr>"
        f"{''.join(rows)}</table></details>"
        f'<div id="tip"></div><script>{JS}</script></body></html>\n'
    )


if __name__ == "__main__":
    main()
