"""
Chessbot League: your bot.

The arena imports this file and calls get_move() every time it is your turn.
Right now it plays a random legal move. Make it smarter!

Rules of the interface:
  * get_move(board, time_limit) must return a chess.Move from board.legal_moves.
  * You have `time_limit` seconds (0.25 s in Round 1, 0.5 s in Round 2, 1 s in the finals).
    Going over loses the game.
  * Submit ONE file, bot.py (at most 100 KB), using python-chess, numpy and the
    standard library. Only bot.py is used: no helper modules or data files.
    Memory: 256 MB, so keep big caches (transposition tables) bounded.
  * Global variables survive between moves of the same game, not between games.
  * Use python-chess for the rules (board.legal_moves, board.push(), board.pop(),
    board.is_game_over() ...). Never hard-code the rules of chess: later rounds
    may change them.

Docs: https://python-chess.readthedocs.io
"""

import time
import chess

VALUES = {chess.PAWN: 100, chess.KNIGHT: 320, chess.BISHOP: 330,
          chess.ROOK: 500, chess.QUEEN: 900, chess.KING: 0}
MATE = 100_000


class OutOfTime(Exception):
    pass


_deadline = 0.0
_nodes = 0


def evaluate(board: chess.Board) -> int:
    """Material balance from the point of view of the side to move."""
    score = 0
    for piece_type, value in VALUES.items():
        score += value * (len(board.pieces(piece_type, board.turn))
                          - len(board.pieces(piece_type, not board.turn)))
    return score


def negamax(board, depth, alpha, beta, ply):
    global _nodes
    _nodes += 1
    if _nodes & 255 == 0 and time.perf_counter() > _deadline:
        raise OutOfTime

    # Variant-agnostic game-over handling: ask the board, don't hard-code rules.
    outcome = board.outcome()
    if outcome is not None:
        if outcome.winner is None:
            return 0
        return MATE - ply if outcome.winner == board.turn else -MATE + ply

    if depth == 0:
        return evaluate(board)

    best = -MATE
    for move in board.legal_moves:
        board.push(move)
        score = -negamax(board, depth - 1, -beta, -alpha, ply + 1)
        board.pop()
        if score > best:
            best = score
        if best > alpha:
            alpha = best
        if alpha >= beta:
            break  # opponent would never allow this line
    return best


def get_move(board: chess.Board, time_limit: float) -> chess.Move:
    global _deadline, _nodes
    _deadline = time.perf_counter() + time_limit * 0.7   # safety margin
    _nodes = 0

    moves = list(board.legal_moves)
    best_move = moves[0]            # always have a legal fallback

    try:
        for depth in range(1, 64):
            alpha, beta = -MATE, MATE
            depth_best, depth_score = None, -MATE - 1
            for move in moves:
                board.push(move)
                score = -negamax(board, depth - 1, -beta, -alpha, 1)
                board.pop()
                if score > depth_score:
                    depth_score, depth_best = score, move
                alpha = max(alpha, score)
            best_move = depth_best  # only reached if the depth finished
            # search the best move first next iteration (free move ordering)
            moves.remove(best_move)
            moves.insert(0, best_move)
            if depth_score >= MATE - 100:
                break               # forced mate found
    except OutOfTime:
        pass  # unfinished depth is discarded; keep best_move from the last full one

    return best_move