# ♟ Chessbot League 2026: Our Bot

A chess engine written from scratch in Python for the **Chessbot League 2026**, hosted by Quant Club, IIT Bombay. It plays **Chess960 (Fischer Random)**, makes every decision in a fraction of a second, and has to survive a surprise rule change in the finals.

The project is built on the organisers' starter kit (referee, house bots, local test harness). The bot itself is a single file: [`my_bot/bot.py`](my_bot/bot.py).

> **Status:** work in progress. We add one technique at a time, measure it, and write down what happened in [`DEVLOG.md`](DEVLOG.md).

---

## How the bot thinks

Every move, the bot runs a time-limited search and returns the best move it has found so far.

| Component | What it does | Status |
|---|---|---|
| **Material evaluation** | Scores a position by counting pieces (pawn 100, knight 320, bishop 330, rook 500, queen 900) | ✅ done |
| **Negamax + alpha-beta** | Looks ahead, assuming the opponent replies well, and prunes lines that cannot matter | ✅ done |
| **Iterative deepening** | Searches depth 1, 2, 3, ... and always keeps the last fully finished result | ✅ done |
| **Time guard** | Checks the clock every 32 nodes and stops at 60% of the move limit, so it never forfeits on time | ✅ done |
| **Move ordering (MVV-LVA)** | Tries "pawn takes queen" before "queen takes pawn", so pruning cuts more | ✅ done |
| **Quiescence search** | Keeps resolving captures at the end of the search so it stops hanging pieces | ✅ done |
| **Piece-square tables, mobility, king safety** | A richer evaluation, and a cure for aimless shuffling | 🔜 next |
| **Transposition table** | Remembers positions already searched | ⏳ planned |
| **Variant stress tests** | Makes sure nothing in the bot assumes standard chess rules | ⏳ planned |

### Design choices

- **No hard-coded chess rules.** The finals change the rules, so game-over detection goes through `board.outcome()` and all move generation through `board.legal_moves`. Whatever the board reports is what the bot believes.
- **Always a legal fallback.** The first ordered legal move is stored before searching begins. If the clock runs out mid-search, the unfinished depth is discarded and the last complete result is played.
- **One file, standard library plus `python-chess`.** No engines, opening books, threads or external data.

---

## Results so far

Games are played at the Round 1 limit of **0.25 s per move**, on random Chess960 start positions, with both colours.

| Version | vs House Level 1 | vs House Level 2 | Notes |
|---|---|---|---|
| Baseline (template) | 0 – 4 | n/a | Played without searching (about 0.002 s per move) |
| Negamax + alpha-beta + iterative deepening | 9 – 1, then 6 – 4 | 6 – 4 | Several losses were timeouts (clock checked too rarely) |
| + safer timing + MVV-LVA ordering | 19 – 1 | 15.5 – 4.5 | No timeouts; thinking time about 0.15 s per move |
| **+ quiescence search** | **18 – 2** | **13.5 – 6.5** | No clear change within noise; first draws against Stockfish 1320 (1.5 – 8.5) |

The full story behind each row, including what broke and how it was fixed, is in [`DEVLOG.md`](DEVLOG.md).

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
python play_local.py --variant threecheck       # try the bot under different rules
```

To package the bot: `python make_submission.py` builds `submission.zip` and validates it with the same checks the arena uses.

---

## Repository layout

```
my_bot/
  bot.py          the engine (the only file that runs in the arena)
  README.md       short description of the approach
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
- 1 CPU core, 256 MB RAM, no network
- 0.25 s per move in Round 1, 0.5 s in Round 2, 1 s in Round 3
- A timeout, crash or illegal move loses the game instantly, so the bot spends time cautiously rather than greedily

---

## Credits

- Starter kit, referee and house bots: Quant Club, IIT Bombay
- Chess programming theory: the [Chess Programming Wiki](https://www.chessprogramming.org) and the [python-chess docs](https://python-chess.readthedocs.io)