import time
import chess

# ------------------------------------------------------------------ settings
VALUES = {chess.PAWN: 100, chess.KNIGHT: 320, chess.BISHOP: 330,
          chess.ROOK: 500, chess.QUEEN: 900, chess.KING: 0}
PHASE = {chess.PAWN: 0, chess.KNIGHT: 1, chess.BISHOP: 1, chess.ROOK: 2, chess.QUEEN: 4}
MATE = 100_000
BISHOP_PAIR = 30
CONTEMPT = 20          # a draw counts as slightly worse than an equal position
TIME_FRACTION = 0.5    # use at most this share of time_limit
DEBUG = True        # True: print depth and nodes/second after every move


# ------------------------------------------------- piece-square tables (built
# from simple formulas at import time, so every number can be explained)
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


class OutOfTime(Exception):
    pass


_deadline = 0.0
_nodes = 0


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


def quiesce(board, alpha, beta, ply):
    global _nodes
    _nodes += 1
    if _nodes & 31 == 0 and time.perf_counter() > _deadline:
        raise OutOfTime

    outcome = board.outcome()
    if outcome is not None:
        if outcome.winner is None:
            return draw_score(ply)
        return MATE - ply if outcome.winner == board.turn else -MATE + ply

    if board.is_check():
        best = -MATE + ply                   # no standing pat while in check
        moves = ordered_moves(board)
    else:
        best = evaluate(board)               # stand pat: we may decline to capture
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


def negamax(board, depth, alpha, beta, ply):
    global _nodes
    _nodes += 1
    if _nodes & 31 == 0 and time.perf_counter() > _deadline:
        raise OutOfTime

    outcome = board.outcome()
    if outcome is not None:
        if outcome.winner is None:
            return draw_score(ply)
        return MATE - ply if outcome.winner == board.turn else -MATE + ply

    # outcome() only reports FIVEfold repetition, but the arena draws at threefold.
    # Treat any repeated position as a draw so we avoid repeating when ahead
    # and can steer for it when behind. (A repetition needs 4+ reversible plies.)
    if board.halfmove_clock >= 4 and board.is_repetition(2):
        return draw_score(ply)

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


def get_move(board: chess.Board, time_limit: float) -> chess.Move:
    global _deadline, _nodes
    start = time.perf_counter()
    _deadline = start + time_limit * TIME_FRACTION
    _nodes = 0
    root_fen = board.fen()           # the board is left dirty if we run out of time

    moves = ordered_moves(board)
    best_move = moves[0]             # always have a legal fallback
    reached = 0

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
        pass

    elapsed = time.perf_counter() - start
    if DEBUG:
        print(f"depth={reached} nodes={_nodes} nps={int(_nodes / max(elapsed, 1e-9))} t={elapsed:.3f}s")
    if elapsed > time_limit * 0.8:
        print(f"SLOW MOVE {elapsed:.3f}s of {time_limit}s, nodes={_nodes}, fen={root_fen}")
    return best_move