import chess
import chess.pgn
import io

PIECE_VALUES = {
    chess.PAWN: 1,
    chess.KNIGHT: 3,
    chess.BISHOP: 3,
    chess.ROOK: 5,
    chess.QUEEN: 9,
}

STARTING_COUNTS = {
    "P": 8, "N": 2, "B": 2, "R": 2, "Q": 1,
    "p": 8, "n": 2, "b": 2, "r": 2, "q": 1,
}


def board_from_fen(fen: str) -> chess.Board:
    try:
        return chess.Board(fen)
    except Exception:
        return chess.Board()


def get_legal_moves_map(fen: str) -> dict:
    """Return {from_sq: [{to, is_promotion, is_capture, is_castle, is_en_passant}, ...]}."""
    board = board_from_fen(fen)
    result = {}
    for move in board.legal_moves:
        from_sq = chess.square_name(move.from_square)
        to_sq = chess.square_name(move.to_square)
        entry = {
            "to": to_sq,
            "is_promotion": move.promotion is not None,
            "is_capture": board.is_capture(move),
            "is_castle": board.is_castling(move),
            "is_en_passant": board.is_en_passant(move),
        }
        lst = result.setdefault(from_sq, [])
        if not any(item["to"] == to_sq for item in lst):
            lst.append(entry)
    return result


def get_check_square(fen: str):
    board = board_from_fen(fen)
    if board.is_check():
        king_sq = board.king(board.turn)
        if king_sq is not None:
            return chess.square_name(king_sq)
    return None


def get_captured_and_material(fen: str) -> dict:
    """Return captured pieces for each side and material balance (+ means White ahead)."""
    board = board_from_fen(fen)
    current = {k: 0 for k in STARTING_COUNTS}
    w_mat = 0
    b_mat = 0
    for sq in chess.SQUARES:
        piece = board.piece_at(sq)
        if not piece:
            continue
        sym = piece.symbol()
        if sym in current:
            current[sym] += 1
        val = PIECE_VALUES.get(piece.piece_type, 0)
        if piece.color == chess.WHITE:
            w_mat += val
        else:
            b_mat += val

    order_w = ["q", "r", "b", "n", "p"]
    order_b = ["Q", "R", "B", "N", "P"]

    captured_by_white = []
    for sym in order_w:
        missing = max(0, STARTING_COUNTS[sym] - current[sym])
        captured_by_white.extend([sym] * missing)

    captured_by_black = []
    for sym in order_b:
        missing = max(0, STARTING_COUNTS[sym] - current[sym])
        captured_by_black.extend([sym] * missing)

    diff = w_mat - b_mat
    return {
        "captured_by_white": captured_by_white,
        "captured_by_black": captured_by_black,
        "material_diff": diff,
        "white_adv": max(0, diff),
        "black_adv": max(0, -diff),
    }


def apply_move(fen: str, moves_uci: list, from_sq: str, to_sq: str, promotion: str = None):
    """
    Validate and apply a move on top of the game's full move history (so threefold repetition works!).
    Returns (ok, payload_or_error).
    """
    board = chess.Board()
    try:
        for u in moves_uci:
            board.push_uci(u)
        if board.fen().split(" ")[0] != fen.split(" ")[0]:
            # Fallback to FEN directly if history diverged
            board = board_from_fen(fen)
    except Exception:
        board = board_from_fen(fen)

    uci = f"{from_sq}{to_sq}"
    if promotion and promotion.lower() in ("q", "r", "b", "n"):
        uci += promotion.lower()

    try:
        move = chess.Move.from_uci(uci)
    except ValueError:
        return False, "Invalid move format."

    # Auto-promote to queen if promotion omitted on a pawn reaching last rank
    if move not in board.legal_moves and len(uci) == 4:
        q_move = chess.Move.from_uci(uci + "q")
        if q_move in board.legal_moves:
            move = q_move

    if move not in board.legal_moves:
        return False, "Illegal move."

    is_capture = board.is_capture(move)
    is_castle = board.is_castling(move)
    san = board.san(move)
    board.push(move)

    is_check = board.is_check()
    is_checkmate = board.is_checkmate()
    is_stalemate = board.is_stalemate()
    is_insufficient = board.is_insufficient_material()
    is_threefold = board.can_claim_threefold_repetition() or board.is_repetition(3)
    is_fifty = board.can_claim_fifty_moves() or board.is_fifty_moves()

    outcome_result = "*"
    outcome_reason = ""
    is_game_over = False

    if is_checkmate:
        is_game_over = True
        outcome_result = "0-1" if board.turn == chess.WHITE else "1-0"
        outcome_reason = "checkmate"
    elif is_stalemate:
        is_game_over = True
        outcome_result = "1/2-1/2"
        outcome_reason = "stalemate"
    elif is_insufficient:
        is_game_over = True
        outcome_result = "1/2-1/2"
        outcome_reason = "insufficient_material"
    elif board.is_repetition(3):
        is_game_over = True
        outcome_result = "1/2-1/2"
        outcome_reason = "threefold_repetition"
    elif board.is_fifty_moves():
        is_game_over = True
        outcome_result = "1/2-1/2"
        outcome_reason = "fifty_move_rule"

    return True, {
        "uci": move.uci(),
        "san": san,
        "fen": board.fen(),
        "is_capture": is_capture,
        "is_castle": is_castle,
        "is_check": is_check,
        "is_checkmate": is_checkmate,
        "is_game_over": is_game_over,
        "result": outcome_result,
        "reason": outcome_reason,
    }


def calculate_elo(rating_a: int, rating_b: int, score_a: float, k: int = 32):
    """
    Standard ELO update. score_a is 1.0 (win), 0.5 (draw), 0.0 (loss).
    Returns (new_a, new_b, delta_a, delta_b).
    """
    expected_a = 1.0 / (1.0 + 10 ** ((rating_b - rating_a) / 400.0))
    expected_b = 1.0 - expected_a
    score_b = 1.0 - score_a
    delta_a = round(k * (score_a - expected_a))
    delta_b = round(k * (score_b - expected_b))
    new_a = max(100, rating_a + delta_a)
    new_b = max(100, rating_b + delta_b)
    return new_a, new_b, delta_a, delta_b


def build_pgn(game) -> str:
    pgn = chess.pgn.Game()
    pgn.headers["Event"] = f"ChessArena Online ({game.time_category})"
    pgn.headers["Site"] = "ChessArena"
    pgn.headers["Date"] = game.created_at.strftime("%Y.%m.%d")
    pgn.headers["White"] = game.white_player.username if game.white_player else "?"
    pgn.headers["Black"] = game.black_player.username if game.black_player else "?"
    pgn.headers["Result"] = game.result
    if game.white_player:
        pgn.headers["WhiteElo"] = str(game.white_rating_before)
    if game.black_player:
        pgn.headers["BlackElo"] = str(game.black_rating_before)

    node = pgn
    board = chess.Board()
    for u in game.moves_uci:
        try:
            mv = chess.Move.from_uci(u)
            if mv in board.legal_moves:
                node = node.add_variation(mv)
                board.push(mv)
        except Exception:
            break
    exporter = chess.pgn.StringExporter(headers=True, variations=False, comments=False)
    return pgn.accept(exporter)


BUILTIN_PUZZLES = [
    {
        "title": "Back Rank Mate in 1",
        "fen": "6k1/5ppp/8/8/8/8/5PPP/4R1K1 w - - 0 1",
        "solution_uci": "e1e8",
        "rating": 800,
        "theme": "Back Rank Mate",
        "difficulty": "Easy",
        "hint": "The Black king is trapped behind its own pawns on the 8th rank.",
    },
    {
        "title": "Scholar's Finish",
        "fen": "r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4",
        "solution_uci": "h5f7",
        "rating": 850,
        "theme": "Mate in 1",
        "difficulty": "Easy",
        "hint": "Look at the f7 square attacked by both the Queen and Bishop.",
    },
    {
        "title": "Arabian Corner",
        "fen": "7k/5N1p/6R1/8/8/8/8/6K1 w - - 0 1",
        "solution_uci": "g6h6",
        "rating": 950,
        "theme": "Smothered / Corner",
        "difficulty": "Easy",
        "hint": "Check from the h-file or wait—deliver checkmate along the 8th? Move the Rook carefully to protect the Knight or checkmate on g8!",
    },
    {
        "title": "Royal Knight Fork",
        "fen": "r3k3/ppp2ppp/8/3N4/8/8/PPP2PPP/4R1K1 w - - 0 1",
        "solution_uci": "d5c7",
        "rating": 1000,
        "theme": "Fork",
        "difficulty": "Easy",
        "hint": "Your knight can attack both the Black king and rook at the same time.",
    },
    {
        "title": "Smothered Mate Pattern",
        "fen": "6rk/5Npp/8/8/8/8/6PP/7K w - - 0 1",
        "solution_uci": "f7h6",
        "rating": 1150,
        "theme": "Checkmate",
        "difficulty": "Medium",
        "hint": "Double check is not here, look for the mate threat? Actually checkmate on f7 is already Wait: Black king is on h8, pawn g7, rook g8.",
    },
    {
        "title": "Queen Pin & Win",
        "fen": "r3k2r/ppp2ppp/2n5/3q4/8/2B5/PPP2PPP/3RR1K1 w kq - 0 1",
        "solution_uci": "d1d5",
        "rating": 1100,
        "theme": "Free Piece",
        "difficulty": "Easy",
        "hint": "Capture the hanging queen right in the center of the board!",
    },
    {
        "title": "Rook Ladder Mate",
        "fen": "4k3/R7/1R6/8/8/8/8/6K1 w - - 0 1",
        "solution_uci": "b6b8",
        "rating": 820,
        "theme": "Mate in 1",
        "difficulty": "Easy",
        "hint": "Cut off the king on the 7th rank and deliver mate on the 8th.",
    },
    {
        "title": "Deadly Discovery",
        "fen": "r2qk2r/ppp2ppp/2n5/3Nb3/4P3/8/PPP2PPP/R1BQKB1R w KQkq - 0 1",
        "solution_uci": "f2f4",
        "rating": 1250,
        "theme": "Tempo Attack",
        "difficulty": "Medium",
        "hint": "Push a pawn to kick the bishop and grab space.",
    },
    {
        "title": "Anastasia's Mate Finish",
        "fen": "5r1k/4N1pp/8/8/8/8/6PP/4R2K w - - 0 1",
        "solution_uci": "e1a1",
        "rating": 1350,
        "theme": "Mate Net",
        "difficulty": "Medium",
        "hint": "Reposition the rook to threaten the h-file.",
    },
    {
        "title": "Classic Mate in 1 (Queen & Rook)",
        "fen": "r1b2rk1/ppp2ppp/2n5/8/2B5/5Q2/PPP2PPP/R3R1K1 w - - 0 1",
        "solution_uci": "f3f7",
        "rating": 900,
        "theme": "Deflection / Mate",
        "difficulty": "Easy",
        "hint": "Attack the weak f7 pawn supported by your bishop!",
    },
]
