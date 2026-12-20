# Fortress game: does the call button matter?

2026-12-20 · `npx tsx fort/bots.ts 1001 1060` and `5001 5060` in `game/`. The numbers of the rules were set by hand while
looking at seeds 1001-1040 (one change: the time between calls went from 4 to 6 seconds). Seeds 5001-5060 were first run
after that. All bots walk alike and take a random card; they differ in when they call.

```
seeds 1001-1060
ready                    seconds: median   429  p10   194  p90   586  mean   408 | median cards 22, kills 565, calls 27
never calls              seconds: median   227  p10   151  p90   316  mean   233 | median cards 5, kills 73, calls 0
always calls             seconds: median   212  p10    42  p90   324  mean   188 | median cards 19, kills 399, calls 36
ready, stands still      seconds: median    71  p10    59  p90   101  mean    75 | median cards 1, kills 29, calls 3
ready, queen not learning seconds: median   481  p10   275  p90   620  mean   478 | median cards 26, kills 618, calls 33
seeds 5001-5060
ready                    seconds: median   351  p10   166  p90   618  mean   390 | median cards 17, kills 368, calls 20
never calls              seconds: median   227  p10   156  p90   304  mean   232 | median cards 5, kills 74, calls 0
always calls             seconds: median   196  p10    40  p90   356  mean   199 | median cards 17, kills 366, calls 33
ready, stands still      seconds: median    74  p10    40  p90   107  mean    75 | median cards 1, kills 29, calls 3
ready, queen not learning seconds: median   520  p10   256  p90   615  mean   482 | median cards 26, kills 686, calls 32
```

- Calling when the field is clear and the robot is healthy lasts longer than never calling, and than always calling.
- A queen that learns ends the game sooner than one that does not.
- Standing still ends quickly, so walking matters.

**Limits:** bots dodge well and choose cards badly. How long a person lasts, and whether it is fun, is not known.
