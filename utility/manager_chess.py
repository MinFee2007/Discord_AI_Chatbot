import chess, math, time
import chess.svg
import chess.polyglot
import cairosvg
import io

PIECE_VALUES = {
    chess.PAWN: 100,
    chess.KNIGHT: 320,
    chess.BISHOP: 330,
    chess.ROOK: 500,
    chess.QUEEN: 900,
    chess.KING: 0
}
PAWN_PST:list[list[int]] = [
    [0,0,0,0,0,0,0,0],
    [50,50,50,50,50,50,50,50],
    [10,10,20,30,30,20,10,10],
    [5,5,10,25,25,10,5,5],
    [0,0,0,20,20,0,0,0],
    [5,-5,-10,0,0,-10,-5,5],
    [5,10,10,-20,-20,10,10,5],
    [0,0,0,0,0,0,0,0]
]
KNIGHT_PST:list[list[int]] = [
    [-20,-10,-10,-10,-10,-10,-10,-20],
    [-10,-5,-5,-5,-5,-5,-5,-10],
    [-10,-5,15,15,15,15,-5,-10],
    [-10,-5,15,20,20,15,-5,-10],
    [-10,-5,15,20,20,15,-5,-10],
    [-10,-5,15,15,15,15,-5,-10],
    [-10,-5,-5,-5,-5,-5,-5,-10],
    [-20,-10,-10,-10,-10,-10,-10,-20]
]
BISHOP_PST:list[list[int]] = [
    [-20,-10,-10,-10,-10,-10,-10,-20],
    [-10,0,0,0,0,0,0,-10],
    [-10,0,5,10,10,5,0,-10],
    [-10,5,5,10,10,5,5,-10],
    [-10,0,10,10,10,10,0,-10],
    [-10,10,10,10,10,10,10,-10],
    [-10,5,0,0,0,0,5,-10],
    [-20,-10,-10,-10,-10,-10,-10,-20]
]
ROOK_PST:list[list[int]] = [
    [0,0,0,0,0,0,0,0],
    [5,10,10,10,10,10,10,5],
    [-5,0,0,0,0,0,0,-5],
    [-5,0,0,0,0,0,0,-5],
    [-5,0,0,0,0,0,0,-5],
    [-5,0,0,0,0,0,0,-5],
    [-5,0,0,0,0,0,0,-5],
    [0,0,0,5,5,0,0,0]
]
QUEEN_PST:list[list[int]] = [
    [-20,-10,-10,-5,-5,-10,-10,-20],
    [-10,0,0,0,0,0,0,-10],
    [-10,0,5,5,5,5,0,-10],
    [-5,0,5,5,5,5,0,-5],
    [0,0,5,5,5,5,0,-5],
    [-10,5,5,5,5,5,0,-10],
    [-10,0,5,0,0,0,0,-10],
    [-20,-10,-10,-5,-5,-10,-10,-20]
]
KING_MG_PST:list[list[int]] = [
    [-30,-40,-40,-50,-50,-40,-40,-30],
    [-30,-40,-40,-50,-50,-40,-40,-30],
    [-30,-40,-40,-50,-50,-40,-40,-30],
    [-30,-40,-40,-50,-50,-40,-40,-30],
    [-20,-30,-30,-40,-40,-30,-30,-20],
    [-10,-20,-20,-20,-20,-20,-20,-10],
    [20,20,0,0,0,0,20,20],
    [20,30,10,0,0,10,30,20]
]
KING_EG_PST:list[list[int]] = [
    [-50,-40,-30,-20,-20,-30,-40,-50],
    [-30,-20,-10,0,0,-10,-20,-30],
    [-30,-10,20,30,30,20,-10,-30],
    [-30,-10,30,40,40,30,-10,-30],
    [-30,-10,30,40,40,30,-10,-30],
    [-30,-10,20,30,30,20,-10,-30],
    [-30,-30,0,0,0,0,-30,-30],
    [-50,-30,-30,-30,-30,-30,-30,-50]
]

# Flag for Transposition Table
TT_EXACT = 0 # Exact point when score is in (alpha, beta)
TT_LOWERBOUND = 1 # Lower bound when score >= beta
TT_UPPERBOUND = 2 # Upper bound when score <= alpha
MAX_TT_SIZE = 500_000

MATE_SCORE = 100000.0 # Score for checkmate
MATE_THRESHOLD = 90000.0
ENDGAME_EVALUATOR = 2000 # A value to be compared with total pieces value on the chess board to determines whether the chess game is in end game state

# Transposition Table Entry
class TTEntry:
    __slots__ = ("depth", "score", "flag", "best_move")
    def __init__(self, depth: int, score: float, flag: int, best_move: chess.Move | None):
        self.depth: int = depth
        self.score: float = score
        self.flag: int = flag
        self.best_move: chess.Move | None = best_move

# Chess Manager
class ChessManager:
    def __init__(self, max_depth:int = 10, time_limit_ns:int = 1_000_000_000, max_qs_depth:int = 5):
        self.board = chess.Board()
        self.max_depth = max_depth
        self.time_limit_ns = time_limit_ns
        self.max_quiescence_search_depth = max_qs_depth
        self.tt: dict[int, TTEntry] = {} # Transposition Table

    def render_board_image(self, last_move: chess.Move | None = None, player_color: chess.Color = chess.WHITE) -> io.BytesIO:
        """Render the current board state into PNG bytes stream to send onto Discord"""
        svg_data = chess.svg.board(
            board=self.board,
            lastmove=last_move,
            orientation=player_color, # Rotate the img if the player is playing as black side
            size=400
        )
        png_bytes = cairosvg.svg2png(bytestring=svg_data.encode("utf-8"))
        return io.BytesIO(png_bytes)
    
    def create_board(self):
        """Create a casual chess board"""
        self.board = chess.Board()
        self.tt.clear()
        return self.board
    
    def fen_to_board(self, board:chess.Board|None, fen:str):
        """Return a board set up using FEN string"""
        self.tt.clear()
        if board:
            board.set_fen(fen)
            return
        self.board = chess.Board(fen)
        return self.board

    def board_to_fen(self, board:chess.Board|None):
        """Return the state of the board in FEN format"""
        if board:
            return board.fen()
        return self.board.fen()
    
    def get_legal_moves(self):
        return list(self.board.legal_moves)

    def is_checkmate(self):
        return self.board.is_checkmate()

    def is_stalemate(self):
        return self.board.is_stalemate()

    def get_outcome(self) -> chess.Outcome:
        return self.board.outcome(claim_draw=True)

    def get_last_move(self, board:chess.Board|None=None) -> chess.Move:
        """Get the last move on the board"""
        try:
            if board:
                last_move: chess.Move = board.peek()
            else:
                last_move: chess.Move = self.board.peek()
            return last_move
        except IndexError:
            return None

    def make_move(self,move_str:str):
        """Make a chess move on the board, process the move in SAN format first then UCI"""
        move_str = move_str.strip()
        try:
            move = self.board.parse_san(move_str)
        except ValueError:
            move = chess.Move.from_uci(move_str.lower())
        if move in self.board.legal_moves:
            self.board.push(move)
            return move
        raise ValueError(f"Illegal move: {move_str}")

    def is_terminal(self, board_state:chess.Board | None = None):
        """Return True on terminal board state, else return False"""
        if board_state is None:
            board_state = self.board
        return board_state.is_game_over()

    def get_pst_score(self, piece_type:chess.PieceType, col:int, row:int, is_white:bool, is_end_game:bool) -> int:
        """Get score of a piece based on its piece-square table (PST)"""
        # "Rotate the board" if it is black turn
        if not is_white:
            row = 7 - row

        if piece_type == chess.PAWN:
            return PAWN_PST[row][col]
        elif piece_type == chess.KNIGHT:
            return KNIGHT_PST[row][col]
        elif piece_type == chess.BISHOP:
            return BISHOP_PST[row][col]
        elif piece_type == chess.ROOK:
            return ROOK_PST[row][col]
        elif piece_type == chess.QUEEN:
            return QUEEN_PST[row][col]
        elif piece_type == chess.KING:
            if is_end_game:
                return KING_EG_PST[row][col]
            else:
                return KING_MG_PST[row][col]

    def evaluate(self, board_state:chess.Board, ply:int=0):
        """
        Utility function for Minimax + Alpha-Beta Pruning
        Positive score favors WHITE, negative score favors BLACK
        """
        if board_state.is_checkmate():
            # Victory checking
            return (-MATE_SCORE + ply) if board_state.turn == chess.WHITE else (MATE_SCORE - ply)
        if board_state.is_repetition(2) or board_state.is_game_over() or board_state.is_insufficient_material() or board_state.is_stalemate():
            # Draw and other condition (victory not included) checking
            return 0.0

        total_value = (
            len(board_state.pieces(chess.QUEEN, chess.WHITE)) * PIECE_VALUES[chess.QUEEN] +
            len(board_state.pieces(chess.ROOK,chess.WHITE)) * PIECE_VALUES[chess.ROOK] +
            len(board_state.pieces(chess.KNIGHT,chess.WHITE)) * PIECE_VALUES[chess.KNIGHT] +
            len(board_state.pieces(chess.BISHOP,chess.WHITE)) * PIECE_VALUES[chess.BISHOP] +
            len(board_state.pieces(chess.QUEEN, chess.BLACK)) * PIECE_VALUES[chess.QUEEN] +
            len(board_state.pieces(chess.ROOK,chess.BLACK)) * PIECE_VALUES[chess.ROOK] +
            len(board_state.pieces(chess.KNIGHT,chess.BLACK)) * PIECE_VALUES[chess.KNIGHT] +
            len(board_state.pieces(chess.BISHOP,chess.BLACK)) * PIECE_VALUES[chess.BISHOP]
        )
        is_end_game = total_value <= ENDGAME_EVALUATOR
        score = 0

        for piece_type in [chess.PAWN, chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN, chess.KING]:
            for sq in board_state.pieces(piece_type, chess.WHITE): # Maximizing player
                row = 7 - chess.square_rank(sq)
                col = chess.square_file(sq)
                score += (PIECE_VALUES[piece_type] + self.get_pst_score(piece_type, col, row, True, is_end_game))
            for sq in board_state.pieces(piece_type, chess.BLACK):
                row = 7 - chess.square_rank(sq)
                col = chess.square_file(sq)
                score -= (PIECE_VALUES[piece_type] + self.get_pst_score(piece_type, col, row, False, is_end_game))
        return score

    def order_moves(self, board_state: chess.Board, moves:list[chess.Move], tt_move:chess.Move|None=None):
        def move_priority(move: chess.Move):
            if tt_move is not None and move == tt_move:
                return 1_000_000
            score = 0
            # Promotion priority
            if move.promotion:
                score += PIECE_VALUES[move.promotion] * 10
            # Capturing high value piece with low value piece priority (MVV-LVA)
            if board_state.is_capture(move):
                victim = board_state.piece_at(move.to_square)
                attacker = board_state.piece_at(move.from_square)
                victim_val = PIECE_VALUES[victim.piece_type] if victim else PIECE_VALUES[chess.PAWN] # If no victim piece at move.to_square then the only possible capture is En passant
                attacker_val = PIECE_VALUES[attacker.piece_type] if attacker else PIECE_VALUES[chess.PAWN] # En passant consists of 2 pawns as attacker and victim
                score += 10 * victim_val - attacker_val # Prioritize capturing by multiply victim_val with 10
            return score

        return sorted(moves, key=move_priority, reverse=True)

    def _store_tt(self, zobrist_key: int, depth: int, score: float, flag: int, best_move: chess.Move | None, ply: int):
        """Save the state to TT and normalize the checkmate position"""
        # Normalize mate scores before saving so they are independent of the current depth
        if score > MATE_THRESHOLD:
            score += ply
        elif score < -MATE_THRESHOLD:
            score -= ply

        # Add new state if it isn't already in TT or overwrite only if the new depth >= the old depth
        existing = self.tt.get(zobrist_key)
        if existing is None or depth >= existing.depth:
            if len(self.tt) >= MAX_TT_SIZE and existing is None:
                # Remove the oldest element (FIFO in Python 3.7+ dicts)
                self.tt.pop(next(iter(self.tt)))
            self.tt[zobrist_key] = TTEntry(depth, score, flag, best_move)

    def quiescence_search(self, board_state:chess.Board, alpha:float, beta:float, maximizing_player:bool, end_time_ns:int, ply:int, qs_depth:int=0):
        """Quiescence search after reaching depth 0 of Minimax + Alpha-Beta Pruning algorithm"""
        # Handle edge case
        if end_time_ns != -1 and end_time_ns <= time.perf_counter_ns():
            raise TimeoutError()
        if board_state.is_checkmate():
            # Victory checking
            return (-MATE_SCORE + ply) if board_state.turn == chess.WHITE else (MATE_SCORE - ply)
        if board_state.is_game_over():
            # Draw checking
            return 0.0

        # Check if the player is in check
        in_check = board_state.is_check()

        if not in_check:
            # If not in check then check if the static score (stand_pat) is already good enough to cause a beta cutoff or is better than alpha, the side to move can stop searching further captures and use that score as a baseline
            stand_pat = self.evaluate(board_state, ply)
            if maximizing_player:
                if stand_pat >= beta:
                    return beta
                alpha = max(alpha, stand_pat)
            else:
                if stand_pat <= alpha:
                    return alpha
                beta = min(beta, stand_pat)

            # Limit quiescence depth to prevent branch explosion
            if qs_depth <= 0:
                return stand_pat

            # If not being in check and have not reached depth limit then only process capture or promotion move
            tatical_moves = [m for m in board_state.legal_moves if board_state.is_capture(m) or m.promotion]
            moves = self.order_moves(board_state, tatical_moves)
        else:
            # If in check then try to escape (must not use stand_pat) by expanding the leaf node with secondary condition qs_depth <= -2
            if qs_depth <= -2:
                return self.evaluate(board_state, ply)
            
            # If in check then only process legal moves
            moves = self.order_moves(board_state, board_state.legal_moves)

        # Classic Alpha-Beta Pruning again
        if maximizing_player:
            for move in moves:
                board_state.push(move)
                score = self.quiescence_search(board_state, alpha, beta, not maximizing_player, end_time_ns, ply+1, qs_depth-1)
                board_state.pop()
                alpha = max(alpha, score)
                if alpha >= beta:
                    break
            return alpha
        else:
            for move in moves:
                board_state.push(move)
                score = self.quiescence_search(board_state, alpha, beta, not maximizing_player, end_time_ns, ply+1, qs_depth-1)
                board_state.pop()
                beta = min(beta, score)
                if alpha >= beta:
                    break
            return beta

    def alpha_beta(self, board_state:chess.Board, depth=4, alpha=-math.inf, beta=math.inf, maximizing_player=True, end_time_ns:int=-1, ply:int=0):
        """Minimax + Alpha-Beta Pruning for finding the best move"""
        if end_time_ns != -1 and end_time_ns <= time.perf_counter_ns():
            raise TimeoutError()

        if ply > 0 and (board_state.is_repetition(2) or board_state.is_fifty_moves()): # Draw check
            return 0.0, None

        alpha_orig = alpha
        beta_orig = beta

        # Search up Transposition Table using Zobrist Hash
        zobrist_key = chess.polyglot.zobrist_hash(board_state)
        tt_entry = self.tt.get(zobrist_key)
        tt_move: chess.Move | None = None

        if tt_entry is not None:
            tt_move = tt_entry.best_move
            if tt_entry.depth >= depth:
                tt_score = tt_entry.score
                # Restore mate score by current ply
                if tt_score > MATE_THRESHOLD:
                    tt_score -= ply
                elif tt_score < -MATE_THRESHOLD:
                    tt_score += ply

                if tt_entry.flag == TT_EXACT:
                    return tt_score, tt_move
                elif tt_entry.flag == TT_LOWERBOUND:
                    alpha = max(alpha, tt_score)
                elif tt_entry.flag == TT_UPPERBOUND:
                    beta = min(beta, tt_score)

                if alpha >= beta:
                    return tt_score, tt_move

        if self.is_terminal(board_state):
            # Terminal state, the chess game ends whether it is victory, draw or others
            return self.evaluate(board_state, ply), None

        if depth <= 0:
            # Reached Alpha-Beta Pruning depth limit, start quiescence search until stable board state is reached
            return self.quiescence_search(board_state, alpha, beta, maximizing_player, end_time_ns, ply, self.max_quiescence_search_depth), None

        # Classic Alpha-Beta Pruning
        legal_moves = self.order_moves(board_state, board_state.legal_moves, tt_move)
        best_move: chess.Move | None = None
        if maximizing_player:
            max_score = -math.inf
            for next_move in legal_moves:
                board_state.push(next_move)
                score, _ = self.alpha_beta(board_state, depth-1, alpha, beta, False, end_time_ns, ply+1)
                board_state.pop()
                if score > max_score:
                    max_score = score
                    alpha = max(alpha, score)
                    best_move = next_move
                if alpha >= beta:
                    break
            # return max_score, best_move
        else:
            min_score = math.inf
            for next_move in legal_moves:
                board_state.push(next_move)
                score, _ = self.alpha_beta(board_state, depth-1, alpha, beta, True, end_time_ns, ply+1)
                board_state.pop()
                if score < min_score:
                    min_score = score
                    beta = min(beta, score)
                    best_move = next_move
                if alpha >= beta:
                    break
            # return min_score, best_move

        # Determine flag and save state to transposition table
        best_score = max_score if maximizing_player else min_score
        if best_score <= alpha_orig:
            flag = TT_UPPERBOUND
        elif best_score >= beta_orig:
            flag = TT_LOWERBOUND
        else:
            flag = TT_EXACT
        self._store_tt(zobrist_key, depth, best_score, flag, best_move, ply)
        return best_score, best_move

    def get_best_move(self, time_limit_ns:int|None=None, top_k:int=3) -> list[tuple[chess.Move, float]]:
        """Get best move for the next turn using iterative deepening with a limit of thinking time"""
        board_state = self.board.copy()
        if self.is_terminal(board_state): return []
        is_white_turn = (board_state.turn == chess.WHITE)
        if time_limit_ns == None:
            time_limit_ns = self.time_limit_ns
        end_time = time.perf_counter_ns() + time_limit_ns

        # Prioritize moves previously stored in the transposition table at the root if available
        root_key = chess.polyglot.zobrist_hash(board_state)
        root_tt = self.tt.get(root_key)
        ordered_moves: list[chess.Move] = self.order_moves(board_state, board_state.legal_moves, root_tt.best_move if root_tt else None)
        
        best_top_moves: list[tuple[chess.Move, float]] = []

        for depth in range(1, self.max_depth+1):
            current_end_time = -1 if depth == 1 else end_time # Avoid timeout while analyzing at depth == 1 leading to empty best_top_moves list
            current_scored_moves: list[tuple[chess.Move, float]] = []
            try:
                for move in ordered_moves:
                    board_state.push(move)
                    score, _ = self.alpha_beta(board_state, depth-1, -math.inf, math.inf, not is_white_turn, current_end_time, ply=1)
                    board_state.pop()
                    current_scored_moves.append((move, score))

                current_scored_moves.sort(key=lambda x: x[1], reverse=is_white_turn)
                best_top_moves = current_scored_moves[:top_k]
                ordered_moves = [m for m,_ in current_scored_moves]

                # Save root state into TT
                if best_top_moves:
                    self._store_tt(root_key, depth, best_top_moves[0][1], TT_EXACT, best_top_moves[0][0], ply=0)

                # Stop early if a forced checkmate sequence has been found at first position
                if abs(best_top_moves[0][1]) > MATE_THRESHOLD:
                    break

            except TimeoutError:
                break

        return best_top_moves