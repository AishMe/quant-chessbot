# ♟ Chessbot League 2026: Our Bot (team AishMe)

A chess engine written from scratch in Python for the **Chessbot League 2026**, hosted by Quant Club, IIT Bombay. It plays **Chess960 (Fischer Random)**, makes every decision in a fraction of a second, and has to survive a surprise rule change in the finals.

The project is built on the organisers' starter kit (referee, house bots, local test harness). The bot itself is a single file: [`my_bot/bot.py`](my_bot/bot.py).

> **Status:** the submitted build is **Step 6**. A Step 7 evaluation experiment was measured, lost to Step 6, and was shelved. Every step, including the failures, is written up in [`DEVLOG.md`](DEVLOG.md).

---

## How the bot thinks

Every move, the bot runs a time-limited search and returns the best move it has found so far.

| Component | What it does | Status |
|---|---|---|
| **Material evaluation** | Counts pieces (pawn 100, knight 320, bishop 330, rook 500, queen 900) | ✅ done |
| **Piece-square tables, bishop pair, king tables** | Formula-built tables reward centralised pieces, advanced pawns and a safe king that walks to the centre in the endgame | ✅ done |
| **Negamax + alpha-beta** | Looks ahead, assuming the opponent replies well, and prunes lines that cannot matter | ✅ done |
| **Iterative deepening** | Searches depth 1, 2, 3, ... and keeps the last finished result (plus finished root moves of an interrupted depth) | ✅ done |
| **Time guard** | Checks the clock every 32 nodes; stops at min(70% of the limit, limit minus 0.125 s) | ✅ done |
| **Move ordering** | Transposition-table move, MVV-LVA captures, promotions, killer moves | ✅ done |
| **Quiescence search** | Resolves captures at the end of the search, with stand-pat and delta pruning | ✅ done |
| **Repetition awareness** | Treats a repeated position as a draw (the arena draws at threefold), with a small contempt value | ✅ done |
| **Fast paths** | Cheaper game-over checks and capture-only quiescence generation, used only on a plain `chess.Board` | ✅ done |
| **Transposition table** | Remembers positions already searched; never stores mate scores or half-finished searches | ✅ done |
| **Null-move pruning, late-move reductions** | Search less where a position looks clearly good or a move is late in the ordering | ✅ done |
| **Variant stress tests** | King of the hill, antichess, no-castling and others: no crashes or illegal moves | ✅ done (antichess play is weak, see below) |
| **Passed pawns, endgame mop-up, history heuristic, adaptive time guard** | Tried as Step 7 | ❌ shelved: lost 3 – 7 head-to-head against Step 6 |

### Design choices

- **No hard-coded chess rules.** The finals change the rules. On any board that is not exactly `chess.Board`, the bot uses `board.legal_moves` and `board.outcome()` for everything, so whatever the board reports is what the bot believes. The speed shortcuts apply only to plain chess.
- **Always a legal fallback.** The first ordered legal move is stored before searching begins. If the clock runs out mid-search, unfinished work is never written to the transposition table, and the best finished result is played.
- **Safety over depth.** A timeout, crash or illegal move loses the game instantly, so the search stops at 0.125 s of a 0.25 s limit. Stalls of 0.2 s or more have been seen on our laptop with only a few hundred nodes searched (the operating system pausing the process), so a bigger budget would forfeit games.
- **One file, standard library plus `python-chess`.** No engines, opening books, threads or external data.

---

## Results so far

Games are played at the Round 1 limit of **0.25 s per move**, on random Chess960 start positions, with both colours. Scores are noisy: 10 games is about plus or minus 150 Elo.

| Version | vs House Level 1 | vs House Level 2 | vs Stockfish 1320 | Notes |
|---|---|---|---|---|
| Baseline (template) | 0 – 4 | n/a | n/a | Played without searching (about 0.002 s per move) |
| Negamax + alpha-beta + iterative deepening | 9 – 1, then 6 – 4 | 6 – 4 | n/a | Several losses were timeouts (clock checked too rarely) |
| + safer timing + MVV-LVA ordering | 19 – 1 | 15.5 – 4.5 | 0 – 6 (valid games) | No timeouts |
| + quiescence search | 18 – 2 | 13.5 – 6.5 | 1.5 – 8.5 | First draws against Stockfish |
| + piece-square tables, repetition awareness | not recorded | 18.5 – 1.5 | 3.5 – 6.5 | Repetition draws mostly gone |
| + search speed (fast paths, killers, delta pruning) | not recorded | **20 – 0** | 3 – 7 | Depth rose from 1–2 to 2–3 |
| **+ transposition table, null move, LMR (submitted)** | not recorded | 2 – 0 (sanity run) | **7 – 3** | Depth 3–5 in the middlegame; validator passed |
| Step 7 experiment (shelved) | n/a | n/a | 6 – 4 | Lost 3 – 7 head-to-head against Step 6 |

The full story behind each row, including what broke and how it was fixed, is in [`DEVLOG.md`](DEVLOG.md).

**Honest limits:** against Stockfish 1320 the bot scores about 30% to 70% depending on the run, so we place it in the low-to-mid 1000s to 1400s on the kit's scale. It scored 0 – 10 against Stockfish 1500 at the quiescence step and has not been re-measured since.

---

## Running it

```bash
git clone <this repo's URL>
cd chessbot-league-starter-kit

python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt

python play_local.py --vs level1 --games 20     # play 20 games against house level 1
python play_local.py --vs level2 --games 20     # ...against level 2
python play_local.py --vs level2 --pgn g.pgn    # save games, replay them at lichess.org/paste
python play_local.py --variant kingofthehill    # try the bot under different rules
python play_local.py --me my_bot/bot.py --vs my_bot/old_bot.py --games 40   # A/B test two versions
```

To package the bot: `python make_submission.py` builds `submission.zip` and validates it with the same checks the arena uses. Set `DEBUG = False` in `bot.py` before packaging.

---

## Repository layout

```
my_bot/
  bot.py          the engine (the only file that runs in the arena): Step 6
  README.md       short description of the approach (goes into the submission zip)
DEVLOG.md         experiment log: results, problems, fixes, lessons
examples/         starter bots (random, greedy)
house_bots/       house opponents (levels 1 and 2 are public)
core/             the referee and rule variants from the starter kit
play_local.py     play bot vs bot, or bot vs human
validate.py       arena-equivalent submission checker
make_submission.py
```

---

## Constraints the bot is built around

- Python, standard library, `python-chess` and `numpy` only
- 1 CPU core, 256 MB RAM, no network (the bot's peak memory in the validator was 14 MB)
- 0.25 s per move in Round 1, 0.5 s in Round 2, 1 s in Round 3, plus a 50 ms tolerance
- A timeout, crash or illegal move loses the game instantly, so the bot spends time cautiously rather than greedily

---

## Credits

- Starter kit, referee and house bots: Quant Club, IIT Bombay
- Chess programming theory: the [Chess Programming Wiki](https://www.chessprogramming.org) and the [python-chess docs](https://python-chess.readthedocs.io)
 