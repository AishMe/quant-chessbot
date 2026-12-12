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


def move_score(board: chess.Board, move: chess.Move) -> int:
    """Higher = search earlier. MVV-LVA for captures, then promotions."""
    if board.is_capture(move):
        victim = board.piece_type_at(move.to_square) or chess.PAWN  # en passant
        attacker = board.piece_type_at(move.from_square)
        return 10_000 + 10 * VALUES[victim] - VALUES[attacker]
    if move.promotion:
        return 9_000 + VALUES[move.promotion]
    return 0


def ordered_moves(board: chess.Board):
    return sorted(board.legal_moves, key=lambda m: move_score(board, m), reverse=True)


def negamax(board, depth, alpha, beta, ply):
    global _nodes
    _nodes += 1
    if _nodes & 31 == 0 and time.perf_counter() > _deadline:
        raise OutOfTime

    outcome = board.outcome()
    if outcome is not None:
        if outcome.winner is None:
            return 0
        return MATE - ply if outcome.winner == board.turn else -MATE + ply

    if depth == 0:
      return quiesce(board, alpha, beta, ply)

    best = -MATE
    for move in ordered_moves(board):
        board.push(move)
        score = -negamax(board, depth - 1, -beta, -alpha, ply + 1)
        board.pop()
        if score > best:
            best = score
        if best > alpha:
            alpha = best
        if alpha >= beta:
            break
    return best

def quiesce(board, alpha, beta, ply):
    global _nodes
    _nodes += 1
    if _nodes & 31 == 0 and time.perf_counter() > _deadline:
        raise OutOfTime

    outcome = board.outcome()
    if outcome is not None:
        if outcome.winner is None:
            return 0
        return MATE - ply if outcome.winner == board.turn else -MATE + ply

    if board.is_check():
        best = -MATE + ply                  # no standing pat while in check
        moves = ordered_moves(board)        # must consider every evasion
    else:
        best = evaluate(board)              # "stand pat": we may decline to capture
        if best >= beta:
            return best
        if best > alpha:
            alpha = best
        moves = [m for m in ordered_moves(board)
                 if board.is_capture(m) or m.promotion]

    for move in moves:
        board.push(move)
        score = -quiesce(board, -beta, -alpha, ply + 1)
        board.pop()
        if score > best:
            best = score
        if best > alpha:
            alpha = best
        if alpha >= beta:
            break
    return best





def get_move(board: chess.Board, time_limit: float) -> chess.Move:
    global _deadline, _nodes
    _deadline = time.perf_counter() + time_limit * 0.6   # generous safety margin
    _nodes = 0

    moves = ordered_moves(board)
    best_move = moves[0]            # always have a legal fallback

    try:
        for depth in range(1, 64):
            alpha, beta = -MATE, MATE
            depth_best, depth_score = None, -MATE - 1
            for move in moves:
                if time.perf_counter() > _deadline:
                    raise OutOfTime
                board.push(move)
                score = -negamax(board, depth - 1, -beta, -alpha, 1)
                board.pop()
                if score > depth_score:
                    depth_score, depth_best = score, move
                alpha = max(alpha, score)
            best_move = depth_best
            moves.remove(best_move)
            moves.insert(0, best_move)   # best move first next iteration
            if depth_score >= MATE - 100:
                break
    except OutOfTime:
        pass

    return best_move