import time
import chess

# ------------------------------------------------------------------ settings
VALUES = {chess.PAWN: 100, chess.KNIGHT: 320, chess.BISHOP: 330,
          chess.ROOK: 500, chess.QUEEN: 900, chess.KING: 0}
PHASE = {chess.PAWN: 0, chess.KNIGHT: 1, chess.BISHOP: 1, chess.ROOK: 2, chess.QUEEN: 4}
MATE = 100_000
BISHOP_PAIR = 30
CONTEMPT = 20          # a draw counts as slightly worse than an equal position
DELTA = 200            # quiescence: skip captures that cannot get back to alpha
MAX_PLY = 128
DEBUG = True          # True: print depth and nodes/second after every move


# ------------------------------------------------- piece-square tables (built
# from simple formulas at import time, so every number can be explained)

import gc
gc.disable()                 # no GC pauses mid-search (SLOW MOVE stalls)

USE_TT, USE_NULL, USE_LMR = True, True, True
TT = {}                      # key -> (depth, score, flag, best_move)
TT_MAX = 100_000             # cleared when full (keeps memory well under 256 MB)
EXACT, LOWER, UPPER = 0, 1, 2

def _build_tables():
    adv = [0, 0, 5, 10, 20, 35, 60, 0]               # pawn bonus by rank
    centre_file = [-5, 0, 5, 10, 10, 5, 0, -5]       # pawn bonus by file (ranks 3-5)
    pst = {chess.WHITE: {}, chess.BLACK: {}}
    king_mg_w, king_eg_w = [0] * 64, [0] * 64

    for sq in range(64):
        f, r = sq & 7, sq >> 3
        cent = 14 - abs(2 * f - 7) - abs(2 * r - 7)  # 0 (corner) .. 12 (centre)
        king_mg_w[sq] = -20 * r + 3 * abs(2 * f - 7)  # stay home, off the centre files
        king_eg_w[sq] = 5 * cent - 30                 # walk to the centre

    for pt in (chess.PAWN, chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN):
        white = [0] * 64
        for sq in range(64):
            f, r = sq & 7, sq >> 3
            cent = 14 - abs(2 * f - 7) - abs(2 * r - 7)
            if pt == chess.PAWN:
                bonus = adv[r] + (centre_file[f] if 2 <= r <= 4 else 0)
            elif pt == chess.KNIGHT:
                bonus = 4 * cent - 24
            elif pt == chess.BISHOP:
                bonus = 2 * cent - 12
            elif pt == chess.ROOK:
                bonus = (15 if r == 6 else 0) + (4 if f in (3, 4) else 0)
            else:
                bonus = cent - 6
            white[sq] = VALUES[pt] + bonus
        pst[chess.WHITE][pt] = white
        pst[chess.BLACK][pt] = [white[chess.square_mirror(sq)] for sq in range(64)]

    king_mg = {chess.WHITE: king_mg_w,
               chess.BLACK: [king_mg_w[chess.square_mirror(sq)] for sq in range(64)]}
    king_eg = {chess.WHITE: king_eg_w,
               chess.BLACK: [king_eg_w[chess.square_mirror(sq)] for sq in range(64)]}
    return pst, king_mg, king_eg


PST, KING_MG, KING_EG = _build_tables()

KILLERS = [[None, None] for _ in range(MAX_PLY)]   # quiet moves that caused cutoffs


class OutOfTime(Exception):
    pass


_deadline = 0.0
_nodes = 0
_FAST = True     # True only for plain chess.Board; any variant takes the slow, safe path


def _budget(time_limit: float) -> float:
    """Seconds we allow ourselves: keep at least 30% or 125 ms spare, whichever is larger."""
    return max(0.02, min(0.7 * time_limit, time_limit - 0.125))


def evaluate(board: chess.Board) -> int:
    """Static score from the point of view of the side to move."""
    score = 0      # White minus Black
    phase = 0      # 24 = full board, 0 = bare kings and pawns
    for pt in (chess.PAWN, chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN):
        tw, tb = PST[chess.WHITE][pt], PST[chess.BLACK][pt]
        nw = nb = 0
        for sq in chess.scan_forward(board.pieces_mask(pt, chess.WHITE)):
            score += tw[sq]
            nw += 1
        for sq in chess.scan_forward(board.pieces_mask(pt, chess.BLACK)):
            score -= tb[sq]
            nb += 1
        phase += PHASE[pt] * (nw + nb)
        if pt == chess.BISHOP:
            if nw >= 2:
                score += BISHOP_PAIR
            if nb >= 2:
                score -= BISHOP_PAIR

    if phase > 24:
        phase = 24
    for color, sign in ((chess.WHITE, 1), (chess.BLACK, -1)):
        ksq = board.king(color)          # can be None in some variants
        if ksq is not None:
            k = (KING_MG[color][ksq] * phase + KING_EG[color][ksq] * (24 - phase)) // 24
            score += sign * k

    return score if board.turn == chess.WHITE else -score


def draw_score(ply: int) -> int:
    """Score of a draw for the side to move at this ply (root side moves at even plies)."""
    return -CONTEMPT if ply % 2 == 0 else CONTEMPT


def _probe(board, ply):
    """Is the game over here? Returns (score, moves). score is None if play continues.

    Plain chess uses cheap checks (no legal moves = mate or stalemate). Any variant
    goes through board.outcome(), so whatever the rules say is what we believe."""
    if _FAST:
        moves = list(board.legal_moves)
        if not moves:
            return ((-MATE + ply) if board.is_check() else draw_score(ply)), moves
        if board.is_insufficient_material():
            return draw_score(ply), moves
    else:
        outcome = board.outcome()
        if outcome is not None:
            if outcome.winner is None:
                return draw_score(ply), None
            return ((MATE - ply) if outcome.winner == board.turn else (-MATE + ply)), None
        moves = list(board.legal_moves)
    if board.halfmove_clock >= 100:      # 50-move rule
        return draw_score(ply), moves
    return None, moves


def order_moves(board, moves, ply):
    """Best-first: captures (MVV-LVA), promotions, killer moves, then the rest."""
    their = board.occupied_co[not board.turn]
    if ply < MAX_PLY:
        k0, k1 = KILLERS[ply]
    else:
        k0 = k1 = None
    scored = []
    for i, m in enumerate(moves):
        to = m.to_square
        if their & (1 << to):
            s = 10_000 + 10 * VALUES[board.piece_type_at(to)] - VALUES[board.piece_type_at(m.from_square)]
        elif m.promotion:
            s = 9_000 + VALUES[m.promotion]
        elif m == k0:
            s = 8_000
        elif m == k1:
            s = 7_000
        else:
            s = 0
        scored.append((-s, i, m))
    scored.sort()
    return [t[2] for t in scored]


def noisy_moves(board, moves, need):
    """Captures and queen promotions worth a look in quiescence, best first.
    need = how much more than the static score we must gain to reach alpha."""
    their = board.occupied_co[not board.turn]
    scored = []
    for i, m in enumerate(moves):
        to = m.to_square
        if their & (1 << to):
            victim = VALUES[board.piece_type_at(to)]
            if victim + DELTA < need:
                continue                      # even winning this piece would not help
            s = 10 * victim - VALUES[board.piece_type_at(m.from_square)]
        elif m.promotion == chess.QUEEN:
            s = 900
        else:
            continue
        scored.append((-s, i, m))
    scored.sort()
    return [t[2] for t in scored]


def quiesce(board, alpha, beta, ply):
    global _nodes
    _nodes += 1
    if _nodes & 31 == 0 and time.perf_counter() > _deadline:
        raise OutOfTime

    if _FAST:
        # Plain chess: do not generate every legal move just to look at the captures.
        if board.halfmove_clock >= 100 or board.is_insufficient_material():
            return draw_score(ply)
        if board.is_check():
            moves = list(board.legal_moves)
            if not moves:
                return -MATE + ply           # checkmate
            best = -MATE + ply               # no standing pat while in check
            cand = order_moves(board, moves, ply)
        else:
            stand = evaluate(board)          # stand pat: we may decline to capture
            if stand >= beta:
                return stand
            need = alpha - stand
            if stand > alpha:
                alpha = stand
            best = stand
            cand = noisy_moves(board, list(board.generate_legal_captures()), need)
    else:
        # Any variant: ask the board for everything, so its own rules decide.
        score, moves = _probe(board, ply)
        if score is not None:
            return score
        if board.is_check():
            best = -MATE + ply
            cand = order_moves(board, moves, ply)
        else:
            stand = evaluate(board)
            if stand >= beta:
                return stand
            need = alpha - stand
            if stand > alpha:
                alpha = stand
            best = stand
            cand = noisy_moves(board, moves, need)

    for move in cand:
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


def negamax(board, depth, alpha, beta, ply, allow_null=True):
    global _nodes
    _nodes += 1
    if _nodes & 31 == 0 and time.perf_counter() > _deadline:
        raise OutOfTime

    if board.halfmove_clock >= 4 and board.is_repetition(2):
        return draw_score(ply)

    if depth <= 0:
        return quiesce(board, alpha, beta, ply)

    score, moves = _probe(board, ply)
    if score is not None:
        return score

    alpha0 = alpha
    tt_move = None
    key = None
    use_tt = USE_TT and _FAST
    if use_tt:
        key = board._transposition_key()
        e = TT.get(key)
        if e is not None:
            e_depth, e_score, e_flag, tt_move = e
            if e_depth >= depth:
                if e_flag == EXACT:
                    return e_score
                if e_flag == LOWER and e_score >= beta:
                    return e_score
                if e_flag == UPPER and e_score <= alpha:
                    return e_score

    in_check = board.is_check()

    # Null move: if passing still beats beta, this node is too good for the opponent.
    if (USE_NULL and _FAST and allow_null and depth >= 3 and not in_check
            and beta < MATE - 200
            and board.occupied_co[board.turn] & ~(board.pawns | board.kings)):
        board.push(chess.Move.null())
        s = -negamax(board, depth - 3, -beta, -beta + 1, ply + 1, False)
        board.pop()
        if s >= beta:
            return beta

    ordered = order_moves(board, moves, ply)
    if tt_move is not None and tt_move in ordered:
        ordered.remove(tt_move)
        ordered.insert(0, tt_move)

    their = board.occupied_co[not board.turn]
    best = -MATE
    best_move = None
    for i, move in enumerate(ordered):
        quiet = not (their & (1 << move.to_square)) and not move.promotion
        board.push(move)
        reduce = USE_LMR and _FAST and i >= 4 and depth >= 3 and quiet and not in_check
        if reduce and board.is_check():      # never reduce a checking move
            reduce = False
        if reduce:
            score = -negamax(board, depth - 2, -alpha - 1, -alpha, ply + 1)
            if score > alpha:                # looked better than expected: full re-search
                score = -negamax(board, depth - 1, -beta, -alpha, ply + 1)
        else:
            score = -negamax(board, depth - 1, -beta, -alpha, ply + 1)
        board.pop()
        if score > best:
            best, best_move = score, move
        if best > alpha:
            alpha = best
        if alpha >= beta:
            if quiet and ply < MAX_PLY:
                k = KILLERS[ply]
                if k[0] != move:
                    k[1] = k[0]
                    k[0] = move
            break

    # Only reached if the search was NOT interrupted (OutOfTime skips this).
    if use_tt and abs(best) < MATE - 200:    # never cache mate scores
        flag = UPPER if best <= alpha0 else (LOWER if best >= beta else EXACT)
        if len(TT) >= TT_MAX:
            TT.clear()
        TT[key] = (depth, best, flag, best_move if flag != UPPER else None)
    return best


def get_move(board: chess.Board, time_limit: float) -> chess.Move:
    global _deadline, _nodes, _FAST
    start = time.perf_counter()
    _deadline = start + _budget(time_limit)
    _nodes = 0
    _FAST = type(board) is chess.Board
    for k in KILLERS:
        k[0] = k[1] = None
    root_fen = board.fen()           # the board is left dirty if we run out of time

    moves = list(board.legal_moves)
    if len(moves) == 1:
        return moves[0]              # forced move: nothing to think about
    moves = order_moves(board, moves, 0)
    best_move = moves[0]             # always have a legal fallback
    reached = 0
    partial = False
    depth_best = None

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
            reached = depth
            moves.remove(best_move)
            moves.insert(0, best_move)   # best move first next iteration
            if depth_score >= MATE - 100:
                break
    except OutOfTime:
        # A half-finished depth still proved something: its best finished move
        # was compared fairly against the earlier ones at the same depth.
        if depth_best is not None:
            best_move = depth_best
            partial = True

    elapsed = time.perf_counter() - start
    if DEBUG:
        print(f"depth={reached}{'+' if partial else ''} nodes={_nodes} "
              f"nps={int(_nodes / max(elapsed, 1e-9))} t={elapsed:.3f}s fast={_FAST}")
    if elapsed > time_limit * 0.8:
        print(f"SLOW MOVE {elapsed:.3f}s of {time_limit}s, nodes={_nodes}, fen={root_fen}")
    return best_move