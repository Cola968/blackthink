"""Reference 768-feature piece-square encoding for a possible first NNUE.
No trained weights or C++ search integration. Both perspectives use relative colors
and ranks oriented toward the perspective's opponent (black mirrors ranks).
"""
import chess

FEATURES = 768


def feature_index(piece, square, perspective):
    relative_color = 0 if piece.color == perspective else 1
    oriented = square if perspective == chess.WHITE else chess.square_mirror(square)
    return (relative_color * 6 + piece.piece_type - 1) * 64 + oriented


def encode(board, perspective):
    if board.chess960 or not board.is_valid():
        raise ValueError("only valid standard chess positions are supported")
    return sorted(feature_index(p, sq, perspective) for sq, p in board.piece_map().items())


def encode_fen(fen):
    board = chess.Board(fen)
    # Side-to-move perspective first, as proposed for the first network.
    return encode(board, board.turn), encode(board, not board.turn)


def delta(board, move, perspective):
    """Reference changed feature columns after a legal move, at fixed perspective.

    Intended as correctness oracle for a future incremental accumulator, not as
    a fast search component. Uses independent before/after board snapshots.
    """
    if not board.is_legal(move):
        raise ValueError("illegal move")
    original = set(encode(board, perspective))
    after = board.copy(stack=False)
    after.push(move)
    updated = set(encode(after, perspective))
    return sorted(original - updated), sorted(updated - original)
