# v1.2.0 — EXPLORATORY analysis (not pre-registered)

Metrics chosen after seeing the data. Treat every line as a hypothesis for the next
pre-registered experiment, not as a finding. Same paired t-test (alpha 0.05).

## Paired comparisons

| comparison | metric | treatment | control | mean change | t | p < 0.05 |
|---|---|---:|---:|---:|---:|:-:|
| E1_soldier0.1 vs E1_soldier0.0 | food_collected | 1,580 ± 243 | 1,194 ± 293 | +386 | +3.97 | yes |
| E1_soldier0.1 vs E1_soldier0.0 | population_end | 29 ± 37 | 39 ± 42 | -10 | -0.45 | no |
| E1_soldier0.1 vs E1_soldier0.0 | ticks | 6,305 ± 3,620 | 5,805 ± 4,442 | +500 | +0.24 | no |
| E1_soldier0.2 vs E1_soldier0.0 | food_collected | 1,910 ± 103 | 1,194 ± 293 | +716 | +7.94 | yes |
| E1_soldier0.2 vs E1_soldier0.0 | population_end | 16 ± 25 | 39 ± 42 | -23 | -1.65 | no |
| E1_soldier0.2 vs E1_soldier0.0 | ticks | 6,476 ± 2,969 | 5,805 ± 4,442 | +671 | +0.50 | no |
| E2_queen_on vs E2_queen_off | food_collected | 2,000 ± 0 | 1,660 ± 310 | +340 | +3.47 | yes |
| E2_queen_on vs E2_queen_off | population_end | 5 ± 6 | 28 ± 36 | -23 | -2.27 | yes |
| E2_queen_on vs E2_queen_off | ticks | 9,951 ± 155 | 6,548 ± 3,188 | +3,402 | +3.38 | yes |

## Per seed — predation conditions

| condition | s1 | s2 | s3 | s4 | s5 | s6 | s7 | s8 | s9 | s10 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| E1_soldier0.0 | 716/85 | 1131/96 | 816/63 | 1647/91 | 1351/†1223 | 1316/†1711 | 1140/49 | 1351/†1226 | 992/†2676 | 1484/†1210 |
| E1_soldier0.1 | 1258/†1759 | 2000/†2323 | 1350/†7670 | 1296/†4708 | 1744/65 | 1722/75 | 1623/83 | 1676/64 | 1393/†4748 | 1742/†1839 |
| E1_soldier0.2 | 1857/†6446 | 2000/†7354 | 1782/31 | 1899/63 | 2000/†7642 | 2000/†2840 | 1746/†3521 | 2000/†3522 | 2000/56 | 1821/†3430 |
| E2_queen_off | 1202/†6008 | 1832/58 | 1120/77 | 1857/†2648 | 2000/†4347 | 1821/69 | 1610/†2870 | 1792/74 | 1423/†6200 | 1939/†3412 |
| E2_queen_on | 2000/3 | 2000/12 | 2000/3 | 2000/2 | 2000/3 | 2000/2 | 2000/2 | 2000/21 | 2000/†9509 | 2000/2 |

Cell = food collected / ants alive at the end; †N = colony collapsed at tick N.
