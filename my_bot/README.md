# Team name: AishMe
 
**Members:** Aishwarya
 
## Our approach
 
- **Evaluation:** material (pawn 100, knight 320, bishop 330, rook 500, queen 900) plus piece-square tables built from simple formulas at import time (centrality, pawn advancement, rook on the 7th), a bishop-pair bonus, and king tables that blend from "stay home" to "walk to the centre" as material comes off. Nothing assumes the standard back rank, so Chess960 is handled.
- **Search:** iterative-deepening negamax with alpha-beta, a quiescence search (captures and promotions, all moves when in check, stand-pat and delta pruning), a transposition table, null-move pruning and late-move reductions. Moves are ordered by transposition-table move, MVV-LVA captures, promotions, killer moves, then the rest.
- **Repetition:** the arena draws at threefold repetition, so the search treats any repeated position as a draw, scored slightly below equal (contempt 20) so the bot avoids shuffling when it is better.
- **Time:** the search stops at min(70% of the limit, limit minus 0.125 s), which is 0.125 s at 0.25 s per move. The clock is checked every 32 nodes and between root moves. If time runs out mid-depth, the best move among the root moves already finished at that depth is played, and the unfinished work is never written into the table. A legal fallback move is always stored first.
- **Rule-agnostic:** the fast paths (cheap game-over test, capture-only quiescence move generation, transposition table, null move, reductions) are used only when the board is exactly `chess.Board`. Any variant board takes a slow path that asks `board.legal_moves` and `board.outcome()` for everything, so whatever rules the board implements are the rules the bot believes.
- Everything is in one file: standard library plus `python-chess`. No engines, books, threads or external data.
 
## AI tools used: ClaudeAI
 
Claude was used as a coding and review assistant . Every change was measured with our own local games (see DEVLOG.md in the repository), and a change that did not help was dropped.