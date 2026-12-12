# Dev Log: Chessbot League 2026

One entry per technique: what we changed, what the numbers said, what went well, what went wrong, and how we fixed it.

**Test setup (unless stated otherwise):** Chess960, 0.25 s per move, same position played with both colours, opponents are the public house bots `level1` and `level2`, and practice Stockfish levels (not allowed in submissions).

**Reading the scores:** 10 games is very noisy (about plus or minus 150 Elo). Our own Step 1 showed 9-1 and then 6-4 against the same opponent with the same code. From Step 2 onward we use 20 games per house-bot opponent. Differences of one or two points between runs are not evidence.

---

## Results at a glance

| Step | Change | vs Level 1 | vs Level 2 | vs Stockfish 1320 | Timeouts | Avg time per move |
|---|---|---|---|---|---|---|
| 0 | Template bot (no search) | 0 – 4 | n/a | n/a | 0 | 0.002 s |
| 1 | Negamax + alpha-beta + iterative deepening, material eval, stop at 70% | 9 – 1, then 6 – 4 | 6 – 4 | n/a | 4 and 2 | 0.18 s |
| 1b + 2 | Clock check every 32 nodes, stop at 60%, MVV-LVA ordering | **19 – 1** | **15.5 – 4.5** | 0 – 6 (valid) | **0** | 0.15 s |
| 3 | Quiescence search | 18 – 2 | 13.5 – 6.5 | 1.5 – 8.5 | 1 (L2 game 1) | 0.15 s |
| 4 | Piece-square tables, bishop pair, repetition awareness, 50% cutoff | not recorded | 18.5 – 1.5 | 3.5 – 6.5 | 0 | about 0.12 s |
| 5 | Search speed: fast paths, killers, delta pruning, partial-depth results | not recorded | **20 – 0** | 3 – 7 | 0 | about 0.12 s |
| 6 | **Transposition table, null move, late-move reductions (submitted)** | not recorded | 2 – 0 (sanity) | **7 – 3** | 0 | about 0.12 s |
| 7 | Passed pawns, mop-up, history heuristic, adaptive time guard (**shelved**) | n/a | n/a | 6 – 4 | 0 | about 0.10 s |

**Level 2 record at Step 1b+2:** 12 wins, 7 draws, 1 loss in 20 games, a score of 77.5%. By the standard Elo formula that is roughly +215 points over level 2. This is only a relative measure against one opponent and says nothing about absolute rating.

---

## Stockfish calibration (practice opponents, 10 games each)

| Opponent | Bot version | Score | Notes |
|---|---|---|---|
| Stockfish 2800 | Step 1b+2 | 0 – 10 | |
| Stockfish 2100 | Step 1b+2 | 0 – 10 | |
| Stockfish 1500 | Step 1b+2 | 0 – 10 | One of the losses was our own timeout (game 9, ply 14, search max 0.259 s) |
| Stockfish 1320 | Step 1b+2 | logged 4 – 6, **real 0 – 6** | The 4 "wins" were *Stockfish* timeouts (practice harness), so they are void |
| Stockfish 1500 | Step 3 | 0 – 10 | Not re-run since |
| Stockfish 1320 | Step 3 | 1.5 – 8.5 | First points against any Stockfish level (3 draws, 7 losses) |
| Stockfish 1320 | Step 4 | 3.5 – 6.5 | About -108 Elo |
| Stockfish 1320 | Step 5 | 3 – 7 | About -147 Elo |
| Stockfish 1320 | Step 6 | **7 – 3** | About +147 Elo |
| Stockfish 1320 | Step 7 | 6 – 4 | About +70 Elo; no better than Step 6 |

**Reading this:** across Steps 4 to 7 the score against Stockfish 1320 moved between 30% and 70%. Each result is 10 games (plus or minus 150 Elo), so the swing from Step 5 to Step 6 is encouraging (depth did rise from about 2 to about 4) but is not proof on its own. Our best estimate puts the bot a little below Stockfish 1320 to a little above it on the kit's scale, roughly 1200 to 1450. That is very rough: Stockfish's ratings are calibrated at longer time controls. The kit says secret house level 3 is about even with Stockfish 1500, which we have not re-measured since Step 3 (0 – 10). We do not claim any rating against stronger levels. Stockfish 2100 and 2800 are far out of reach for pure Python at 0.25 s per move (they search millions of nodes in the time we search a few thousand), so we stopped testing against them.

**Harness note:** In the Step 1b+2 run against Stockfish 1320, the machine was clearly under load. Stockfish timed out four times and our own search showed max times of 0.29 s even though it aims to stop at 0.15 s. Do not read results from runs like that, and avoid running tests with other heavy apps open.

---

## Step 0: Baseline (template bot)

**What:** The unmodified template `get_move`.

**Result:** Lost 0-4 to level 1.

**What we noticed:** Thinking time was about 0.002 s out of 0.25 s. The bot was not searching at all, so the whole time budget was unused.

**Lesson:** Before improving anything, check whether the bot is using its time. This one wasn't.

`git commit -m "Step 0: template baseline"`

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

**Fixes:** Timeouts were fixed in Step 1b. Repetition draws were fixed by the evaluation work in Step 4.

**Lessons:**
- A timeout is a full loss, so safety margins matter more than squeezing out depth.
- 10 games is not enough to judge a change.

`git commit -m "Step 1: negamax + alpha-beta + iterative deepening, material eval"`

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

**Problems still open at the time:** repetition draws (7 of 20 against Level 2), one loss to Level 2 (position #543 as Black, probably the horizon effect), and thinking time of only about 0.15 s of 0.25 s.

**Lessons:**
- Move ordering costs almost nothing and gains a lot.
- Always keep the timing summary in mind: it excludes timed-out moves.

`git commit -m "Step 1b+2: safer time control, MVV-LVA move ordering"`

---

## Step 3: Quiescence search

**What:** At depth 0, instead of returning the static evaluation, keep searching captures and promotions (and all moves when in check) until the position is quiet. A "stand pat" score lets the side to move decline further captures.

**Results (20 games each):**
- vs Level 1: **18 – 2** (16 wins, 4 draws, 0 losses). Previous: 19 – 1.
- vs Level 2: **13.5 – 6.5** (8 wins, 11 draws, 1 loss). Previous: 15.5 – 4.5.
- vs Stockfish 1320: 1.5 – 8.5, vs Stockfish 1500: 0 – 10.

**What went well:**
- No tactical losses against either house bot in 40 games (the only loss was a timeout).
- First draws ever against a Stockfish level (1320).

**Problems:**
1. **No clear gain against the house bots.** The scores were 1 to 2 points lower than before, which is within the noise. Quiescence fixes tactics, and the house bots were rarely beating us tactically.
2. **More draws.** 15 of 40 games were drawn. A flat material-only evaluation can see tactics but has no idea how to make progress.
3. **One more timeout** (Level 2, game 1, ply 112). The reported max of 0.202 s excludes the move that timed out, so the real overrun is unknown.

**Lessons:**
- A fix for one weakness (tactics) does not show up in the score if a bigger weakness (evaluation) dominates.
- Stockfish matches give a better yardstick than house-bot scores once we beat the house bots most of the time.

`git commit -m "Step 3: quiescence search"`

---

## Step 4: Piece-square tables, repetition awareness, safer timing

**What changed:**
- **Piece-square tables** built from simple formulas at import time (centrality for knights, bishops and queen; advancement for pawns; 7th-rank bonus for rooks). Black uses the mirrored white table, and nothing assumes standard back-rank squares, so Chess960 is fine.
- **King tables:** middlegame (stay on the back rank, off the centre files) and endgame (walk to the centre), blended by how much non-pawn material is left.
- **Bishop pair** bonus of 30.
- **Repetition awareness:** `outcome()` only reports fivefold repetition, but the arena draws at threefold. The search now treats a repeated position as a draw, with a contempt of 20 so a draw ranks slightly below an equal position.
- **Timing:** search stops at 50% of the limit, and any move taking over 80% of the limit prints a `SLOW MOVE` line with the position.
- **DEBUG flag** prints depth reached and nodes per second after each move.

**Results:**
- vs Level 2: **18.5 – 1.5**, up from 13.5 – 6.5. The draws were mostly gone, so the evaluation and repetition awareness did their job. (We did not capture a Level 1 run.)
- vs Stockfish 1320: 3.5 – 6.5, up from 1.5 – 8.5.
- No `SLOW MOVE` lines and no timeouts in the logs we kept; max move time about 0.16 s.

**What the DEBUG output showed (the real bottleneck):** the bot reached only depth 1 or 2 on most moves, with about 1000 nodes per move, and several moves finished with depth 0, meaning not even a depth-1 search completed in the time budget and the bot played its first capture-ordered move without evaluating anything. Depth was the biggest lever left, so Step 5 was about speed.

**Lessons:** the evaluation fix was worth much more than quiescence had been. Printing depth and nodes per second made the next problem obvious.

`git commit -m "Step 4: piece-square tables, repetition awareness, 50% time cutoff"`

---

## Step 5: Search speed

**What changed:**
- **Cheaper quiescence (plain chess only).** It asks the board for captures only (`generate_legal_captures`) and generates all moves only when in check. Previously every quiescence node generated every legal move just to look at the captures. Profiling had pointed at python-chess's legal move generation as the largest cost.
- **Cheaper game-over checks.** "No legal moves" means mate or stalemate, instead of calling `board.outcome()` at every node.
- **Partial-depth results.** If time runs out mid-depth, the bot keeps the best move among the root moves it did finish at that depth, instead of discarding all of it. This removed most of the depth-0 cases.
- **Delta pruning** in quiescence (skip captures that cannot bring the score back up to alpha).
- **Killer moves** (a quiet move that caused a cutoff is tried early at sibling nodes).
- **Forced moves:** with only one legal move, return it immediately.
- **Time budget:** `min(0.7 * limit, limit - 0.125 s)`. At 0.25 s this is the same 0.125 s as before; at 1 s it becomes 0.7 s.
- **Variant safety:** the fast paths apply only when `type(board) is chess.Board`. Any variant takes the slow path through `board.legal_moves` and `board.outcome()`, so the board's own rules decide. Moves are never generated any other way.

**Results:**
- vs Level 2: **20 – 0** (every game a checkmate, 20 to 96 plies).
- vs Stockfish 1320: 3 – 7.
- Two `SLOW MOVE` lines (0.233 s and 0.229 s) with only 1568 and 2048 nodes searched. A search that slow for that few nodes means the process was paused by the operating system, not that the search was slow. No timeouts.

**Lesson:** a perfect score against level 2 does not mean we are strong: the same bot lost 3-7 to Stockfish 1320. Stalls are absolute (about 100 ms), not proportional to the budget, which is why we did not raise the 0.125 s deadline.

`git commit -m "Step 5: search speed"`

---

## Step 6: Transposition table, null-move pruning, late-move reductions (submitted)

**What changed (each behind a flag: `USE_TT`, `USE_NULL`, `USE_LMR`):**
- **Transposition table**, keyed by `board._transposition_key()`, storing depth, score, bound type (exact, lower, upper) and best move. It cuts off repeated searches and supplies a first move to try. Rules we followed: mate scores are never stored, entries are written only after a node finished normally (an interrupted search raises `OutOfTime` before the write, so a half-finished result can never enter the table), and the table is cleared at 100,000 entries to stay far under the 256 MB limit.
- **Null-move pruning** (reduction of 2 plies): skipped when in check, when the side to move has only pawns and king, and near mate scores.
- **Late-move reductions:** quiet moves after the fourth in the ordering are searched one ply shallower, and re-searched at full depth if they look better than expected. Checking moves are never reduced.
- `gc.disable()` at import, to remove garbage-collector pauses during a search.
- All three techniques apply only on a plain `chess.Board`. Variant boards keep the simple, rule-agnostic search, because a custom rule could change what a position's key or a null move means.

**Results:**
- vs Stockfish 1320: **7 – 3** (previous: 3 – 7). Middlegame depth reached 3 to 5 (it was 2 to 3), at about 20 to 30 thousand nodes per second.
- vs Level 2: 2 – 0 in a short sanity run with `--show`.
- Rule variants (4 games each against level 2): king of the hill 4 – 0, no-castling 4 – 0, **antichess 1 – 3**. No crashes, no illegal moves, worst move time 0.136 s.
- `python make_submission.py`: **PASSED** (structure, code scan, load in 0.2 s, edge cases, full games, 8 rule sets, peak memory 14 MB).
- No `SLOW MOVE` lines in the runs we kept.

**What went wrong:** antichess play is poor (1 – 3 against level 2). The evaluation rewards keeping material, but in antichess the goal is to lose your pieces. This only matters if the finals rule is antichess-like; a one-line sign flip exists in the shelved Step 7 code (see below) and scored 4 – 0 in 4 games, which is too small a sample to trust.

**Lesson:** a speed-up that measurably raises search depth is the most reliable kind of improvement we found. We still have no head-to-head result of Step 6 against Step 5 (only the noisy Stockfish scores), which we should have run.

`git commit -m "Step 6: transposition table, null-move pruning, late move reductions"`

---

## Step 7: Passed pawns, endgame mop-up, history heuristic, adaptive time guard (shelved, not submitted)

**What was tried:**
- Passed-pawn bonuses by rank.
- An endgame "mop-up" term: when clearly ahead in a low-material position, push the enemy king to the edge and bring ours closer.
- A history heuristic for quiet-move ordering.
- A self-calibrating deadline: after a move overran its budget, shrink the next deadlines by the observed overrun and recover slowly.
- A sign flip of the evaluation for antichess.

**Results:** head-to-head against the Step 6 bot, stopped after 10 of 40 planned games because the trend was clear: **3 – 7** (2 wins, 2 draws, 6 losses). Against Stockfish 1320: 6 – 4, no better than Step 6.

**Why it lost (from the logs):**
1. **The adaptive time guard handicapped the bot.** After one stall (a single move of 0.274 s), the next moves searched for only about 0.075 s, and the budget climbed back by roughly 1 ms per move over about 25 moves. The Step 6 opponent kept thinking for 0.126 s the whole time. One OS stall was treated as a systematic overrun. The idea of reacting to stalls was reasonable, but the decay was far too slow and it was never tested before use.
2. **The evaluation got slower.** Nodes per second dropped from about 20 to 30 thousand to about 12 to 17 thousand, and depth dropped by about one ply. We have no evidence the extra knowledge paid for that. (The two effects were not separated; we did not run each flag on its own.)
3. Step 7 also produced three slow moves in one run (0.274 s, 0.204 s, 0.201 s), each with only 100 to 800 nodes searched.

**Decision:** Step 7 is not submitted. The code is kept as `step7_bot.py` for the finals preparation.

**Lessons:**
- Never ship a change without a head-to-head test against the previous version. Stockfish scores of 10 games are too noisy to rank two close versions.
- A guard that reacts to rare events must not punish the common case. Test it by injecting a fake stall.
- Add one feature at a time behind a flag, so a failing run can be bisected.

(Not committed to the main branch; the work lives in `step7_bot.py`.)

---

## Plan for the finals (top 8 only, 24 hours after the rule is revealed)

1. Replace `core/variants.py` with the organisers' updated copy and run `python play_local.py --variant NAME` for many full games, watching for crashes, illegal moves and slow moves.
2. Check what the new rule does to the evaluation (as antichess does) and adjust it. Keep the rule-agnostic slow path for the new board class.
3. Re-test the Step 7 pieces one at a time against Step 6 (passed pawns, mop-up, history, a corrected time guard), 40 games each with a fixed seed. Keep only what wins.
4. Possible speed project: incremental evaluation (update the score on push and pop instead of scanning the board at every leaf). It could roughly double depth per second, but needs careful testing.
5. Re-run `python make_submission.py` and confirm `DEBUG = False`.

---

## Open issues tracker

| # | Issue | Seen in | Planned fix | Status |
|---|---|---|---|---|
| 1 | Repetition draws in equal or better positions | Level 1 and 2 until Step 3 | Piece-square tables, repetition awareness (Step 4) | **fixed against level 2** (20 – 0 at Step 5); some draws remain in Step 6 vs Step 7 games |
| 2 | Occasional tactical loss (horizon effect) | Level 2, position #543 | Quiescence search (Step 3) | fixed in practice |
| 3 | Time margin is conservative (about 0.12 s used of 0.25 s) | all runs | Kept on purpose: OS stalls of 0.1 s to 0.15 s have been seen, and the hard limit is 0.30 s | accepted |
| 4 | OS stalls: moves of 0.20 s to 0.27 s with only 100 to 800 nodes | Steps 5 and 7 (our laptop under load) | `gc.disable()` (Step 6); close other apps while testing; the arena machine may be quieter | open, watching |
| 5 | Evaluation lacks mobility, king safety, rook files, passed pawns | Step 1 onwards | Partly done in Step 4; passed pawns and mop-up tried in Step 7 without a measurable gain | open |
| 6 | `board.outcome()` called at every node was slow | suspected from a long-game timeout | Cheap "no legal moves" check on plain boards (Step 5) | fixed |
| 7 | Threefold repetition not seen by `outcome()` | many repetition draws | Repetition treated as a draw in search with contempt 20 (Step 4) | fixed |
| 8 | Self-calibrating time guard over-reacts to one stall | Step 7 | Removed; if retried, use a fast decay and test with an injected stall | closed (shelved) |
| 9 | Weak antichess play (1 – 3 vs level 2) | Step 6 variant test | Evaluation sign flip for antichess (in `step7_bot.py`); redo once the finals rule is known | open |
| 10 | Evaluation scans the whole board at every leaf (about 20 to 30 thousand nodes per second) | Step 6 profiling of the logs | Incremental evaluation | open, finals candidate |
| 11 | No head-to-head result for Step 6 vs Step 5 | Step 6 | Run 40 games with a fixed seed if time allows | open |