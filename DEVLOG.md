# Dev Log: Chessbot League 2026

One entry per technique: what we changed, what the numbers said, what went well, what went wrong, and how we fixed it.

**Test setup (unless stated otherwise):** Chess960, 0.25 s per move, same position played with both colours, opponents are the public house bots `level1` and `level2`.

**Reading the scores:** 10 games is very noisy. Our own Step 1 showed 9-1 and then 6-4 against the same opponent with the same code. From Step 2 onward we use 20 games per opponent.

---

## Results at a glance

| Step | Change | vs Level 1 | vs Level 2 | Timeouts | Avg time per move |
|---|---|---|---|---|---|
| 0 | Template bot (no search) | 0 – 4 | n/a | 0 | 0.002 s |
| 1 | Negamax + alpha-beta + iterative deepening, material eval, stop at 70% of limit | 9 – 1, then 6 – 4 | 6 – 4 | 4 and 2 | 0.18 s |
| 1b + 2 | Clock check every 32 nodes, stop at 60%, MVV-LVA move ordering | **19 – 1** | **15.5 – 4.5** | **0** | 0.15 s |
| 3 | Quiescence search | 18 – 2 | 13.5 – 6.5 | 1 (L2 game 1) | 0.15 s |
| 4 | Piece-square tables, bishop pair, repetition awareness, 50% time cutoff | in progress | in progress | | |
| 5 | Transposition table | to do | to do | | |
| 6 | Variant stress tests | to do | to do | | |

**Level 2 record at Step 1b+2:** 12 wins, 7 draws, 1 loss in 20 games, a score of 77.5%. By the standard Elo formula that is roughly +215 points over level 2. This is only a relative measure against one opponent and says nothing about absolute rating.

---

## Stockfish calibration (practice opponents, 10 games each)

| Opponent | Bot version | Score | Notes |
|---|---|---|---|
| Stockfish 2800 | Step 1b+2 | 0 – 10 | |
| Stockfish 2100 | Step 1b+2 | 0 – 10 | |
| Stockfish 1500 | Step 1b+2 | 0 – 10 | One of the losses was our own timeout (game 9, ply 14, search max 0.259 s) |
| Stockfish 1320 | Step 1b+2 | logged 4 – 6, **real 0 – 6** | The 4 "wins" were *Stockfish* timeouts (practice harness), so they are void |
| Stockfish 1500 | Step 3 | 0 – 10 | |
| Stockfish 1320 | Step 3 | 1.5 – 8.5 | First points against any Stockfish level (3 draws, 7 losses) |

**Reading this:** 15% against Stockfish 1320 is about -300 Elo, so on the kit's scale the bot is somewhere around 1000. That is very rough: 10 games is tiny, and Stockfish's ratings are calibrated at longer time controls. The kit says secret house level 3 is about even with Stockfish 1500, so the bot is probably below level 3.

**Harness note:** In the Step 1b+2 run against Stockfish 1320, the machine was clearly under load. Stockfish timed out four times and our own search showed max times of 0.29 s even though it aims to stop at 0.15 s. Do not read results from runs like that, and avoid running tests with other heavy apps open.

---

## Step 0: Baseline (template bot)

**What:** The unmodified template `get_move`.

**Result:** Lost 0-4 to level 1.

**What we noticed:** Thinking time was about 0.002 s out of 0.25 s. The bot was not searching at all, so the whole time budget was unused.

**Lesson:** Before improving anything, check whether the bot is using its time. This one wasn't.

---

## Step 1: Negamax, alpha-beta, iterative deepening, material evaluation

**What:**
- *Evaluation:* material count (pawn 100, knight 320, bishop 330, rook 500, queen 900).
- *Negamax:* minimax written so one function serves both sides.
- *Alpha-beta:* skips branches that cannot change the result.
- *Iterative deepening:* search depth 1, 2, 3, ... and play the best move of the last completed depth.
- Game over is detected with `board.outcome()` rather than hard-coded rules, so a new win condition in the finals is still scored.

**Results:**
- vs Level 1: 9-1, then 6-4 (same code, two runs)
- vs Level 2: 6-4 (4 wins, 4 draws, 2 losses)

**What went well:**
- The bot jumped from 0-4 to winning most games. Just using the time budget made the difference.
- Thinking times were stable at about 0.18 s.

**Problems:**
1. **Timeouts.** All 4 losses in the second Level 1 run and both losses against Level 2 were `timeout ... no move within 0.30s`. Some came as early as ply 5 to 12, when nothing dramatic was happening.
   - *Cause:* the clock was only checked every 256 nodes. Each Python node (outcome check, move generation, push, pop) is slow, so 256 nodes could overrun the budget. The stop point (70% of the limit) also left little margin.
   - *Why the stats hid it:* the timing summary leaves out the move that timed out, so the average and max looked healthy.
2. **Repetition draws.** Against Level 2 the bot drew every game as White.
   - *Cause:* with a material-only evaluation, every quiet move scores the same. The bot picks the first move in its list and shuffles pieces back and forth.

**Fixes:** Timeouts were fixed in Step 1b. Repetition draws are targeted by the evaluation work in Step 4.

**Lessons:**
- A timeout is a full loss, so safety margins matter more than squeezing out depth.
- 10 games is not enough to judge a change.

---

## Step 1b + 2: Safer timing and MVV-LVA move ordering

**What:**
- Clock checked every **32 nodes** instead of 256, and also between root moves.
- Search stops at **60%** of the limit instead of 70%.
- **MVV-LVA ordering:** captures are tried first, ranked by most valuable victim and least valuable attacker (pawn takes queen before queen takes pawn). Promotions come next, then quiet moves.
- Alpha-beta prunes the most when the best move is searched first, so ordering lets the bot search deeper in the same time.

**Results (20 games each):**
- vs Level 1: **19 – 1** (18 wins, 2 draws, 0 losses; both draws were repetitions with the bot as Black)
- vs Level 2: **15.5 – 4.5** (12 wins, 7 draws, 1 loss)
- Timeouts: **0** in 40 games
- Average thinking time about 0.15 s, max about 0.16 s (one outlier at 0.22 s)

**What went well:**
- Timeouts disappeared completely.
- The Level 1 score rose from a noisy 6-4 to 19-1.
- Level 2 now loses to us in most games, and we win with both colours.

**Problems still open:**
1. **Repetition draws remain.** 7 of 20 games against Level 2 were drawn (6 by repetition, 1 by the 200-ply limit), several of them in positions we probably should have won. Material-only evaluation has no reason to prefer progress over shuffling.
2. **One loss to Level 2 (position #543 as Black, 51 plies).** The likely cause is the horizon effect: at the last searched ply the bot cannot see a recapture, so it can grab "free" material or miss a tactic. Quiescence search should address this. The game should be replayed with `--pgn` to confirm.
3. **Thinking time is only about 0.15 s of 0.25 s.** This is the price of the safety margin. If timeouts stay at zero, we may nudge the cutoff toward 65% later, but only after testing on a slower machine.

**Lessons:**
- Move ordering costs almost nothing and gains a lot.
- Always keep the timing summary in mind: it excludes timed-out moves.

---

## Step 3: Quiescence search

**Plan:** At depth 0, instead of returning the static evaluation, keep searching captures and promotions (and all moves when in check) until the position is quiet. A "stand pat" score lets the side to move decline further captures.

**What we expect:** fewer blunders from the horizon effect, so fewer losses like #543. Search depth may drop slightly because each leaf now does more work.

**Results (20 games each):**
- vs Level 1: **18 – 2** (16 wins, 4 draws, 0 losses). Previous: 19 – 1.
- vs Level 2: **13.5 – 6.5** (8 wins, 11 draws, 1 loss). Previous: 15.5 – 4.5.
- vs Stockfish 1320: 1.5 – 8.5, vs Stockfish 1500: 0 – 10 (see calibration table).
- Average thinking time about 0.15 s.

**What went well:**
- No tactical losses against either house bot in 40 games (the only loss was a timeout).
- First draws ever against a Stockfish level (1320).

**Problems:**
1. **No clear gain against the house bots.** The scores are 1 to 2 points lower than before, but with 20 games the noise is about plus or minus 2 points, so this proves nothing in either direction. Quiescence fixes tactics, and the house bots were rarely beating us tactically.
2. **More draws.** 15 of 40 games were drawn (9 of 40 before). That fits a flat material-only evaluation: the bot can see tactics but has no idea how to make progress.
3. **One more timeout** (Level 2, game 1, ply 112). The reported max of 0.202 s excludes the move that timed out, so the real overrun is unknown. Possible causes: a machine stall, or search slowing down in long games (see issue 6 below).

**Lessons:**
- A fix for one weakness (tactics) does not show up in the score if a bigger weakness (evaluation) dominates.
- Stockfish matches give a better yardstick than house-bot scores once we beat the house bots most of the time.

---

## Step 4: Piece-square tables, repetition awareness, safer timing (in progress)

**What changed:**
- **Piece-square tables** built from simple formulas at import time (centrality for knights, bishops and queen; advancement for pawns; 7th-rank bonus for rooks). Black uses the mirrored white table, and nothing assumes standard back-rank squares, so Chess960 is fine.
- **King tables:** middlegame (stay on the back rank, off the centre files) and endgame (walk to the centre), blended by how much non-pawn material is left.
- **Bishop pair** bonus of 30.
- **Repetition awareness:** `outcome()` only reports fivefold repetition, but the arena draws at threefold. The search now treats a repeated position as a draw, with a contempt of 20 so a draw ranks slightly below an equal position.
- **Timing:** search stops at 50% of the limit (was 60%), and any move taking over 80% of the limit prints a `SLOW MOVE` line with the position.
- **DEBUG flag** prints depth reached and nodes per second after each move.

**Target problems:** repetition draws (issues 5 and 7), plus rare timeouts (issue 4).

**Sanity checks done before testing:** evaluation is colour-symmetric, 6 test games against random play produced only legal moves with a worst move time of 0.128 s, and the bot converts K+Q vs K without repeating.

**To record after testing:** scores vs Level 1 and 2 (20 games each), draw count, timeouts, any `SLOW MOVE` lines, depth and nodes per second from a DEBUG game, and Stockfish 1320 (10 games).

---

## Step 5: Transposition table (planned)

**Plan:** Cache searched positions by hash so repeated positions are not searched again. Needs care with mate scores and with the time cutoff, because an interrupted search must never write a half-finished result.

---

## Step 6: Variant stress tests (planned)

**Plan:** Play games with `--variant` options from `python play_local.py --list-variants` and confirm there are no crashes, illegal moves, or hard-coded assumptions about standard chess. Check `validate.py` and `make_submission.py` pass.

---

## Open issues tracker

| # | Issue | Seen in | Planned fix | Status |
|---|---|---|---|---|
| 1 | Repetition draws in equal or better positions | Level 1 and 2, every run | Piece-square tables, mobility (Step 4); possibly avoid repetition when ahead | open |
| 2 | Occasional tactical loss (horizon effect) | Level 2, position #543 | Quiescence search (Step 3) | added; no tactical losses in 40 games, needs more data |
| 3 | Time margin is conservative (about 0.15 s used of 0.25 s) | all runs | Re-tune after Step 3 and test on slower hardware | open |
| 4 | Timeouts | Step 1; again 2 in about 100 games (SF1500 game 9, L2 game 1) | 32-node clock check; cutoff lowered to 50% and slow-move logging added (Step 4) | mitigated, watching |
| 5 | Material-only eval, so no preference among quiet moves | Step 1 | Step 4 | in progress |
| 6 | `board.outcome()` is called at every node and python-chess scans the whole move history each time, so nodes may get slower as the game gets longer | suspected from the long-game timeout | Measure nodes per second early vs late in a game (DEBUG flag); consider a cheaper game-over check, kept variant-safe | open |
| 7 | Search does not know threefold repetition is a draw: `outcome()` only reports fivefold | all runs with many repetition draws | Treat a repeated position as a draw inside the search, with a small contempt value (Step 4) | in progress |