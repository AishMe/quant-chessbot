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
| 3 | Quiescence search | to do | to do | | |
| 4 | Piece-square tables + better eval | to do | to do | | |
| 5 | Transposition table | to do | to do | | |
| 6 | Variant stress tests | to do | to do | | |

**Level 2 record at Step 1b+2:** 12 wins, 7 draws, 1 loss in 20 games, a score of 77.5%. By the standard Elo formula that is roughly +215 points over level 2. This is only a relative measure against one opponent and says nothing about absolute rating.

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

## Step 3: Quiescence search (next)

**Plan:** At depth 0, instead of returning the static evaluation, keep searching captures and promotions (and all moves when in check) until the position is quiet. A "stand pat" score lets the side to move decline further captures.

**What we expect:** fewer blunders from the horizon effect, so fewer losses like #543. Search depth may drop slightly because each leaf now does more work.

**To record after testing:** scores vs Level 1 and 2 (20 games each), timeouts, average thinking time, and whether the Level 2 loss rate falls.

---

## Step 4: Piece-square tables and richer evaluation (planned)

**Plan:** Reward pieces for good placement (knights toward the centre, rooks on open files, king safe), plus a small mobility term. In Chess960 the back rank is shuffled, so tables must not assume standard starting squares.

**Target problem:** the repetition draws.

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
| 2 | Occasional tactical loss (horizon effect) | Level 2, position #543 | Quiescence search (Step 3) | open |
| 3 | Time margin is conservative (about 0.15 s used of 0.25 s) | all runs | Re-tune after Step 3 and test on slower hardware | open |
| 4 | Timeouts | Step 1 | Clock check every 32 nodes, 60% cutoff | **fixed** |
| 5 | Material-only eval, so no preference among quiet moves | Step 1 | Step 4 | open |