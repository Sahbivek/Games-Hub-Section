// Lightweight self-contained chess rules engine for Train vs AI, Puzzles, and Move Review.
window.ChessLite = class ChessLite {
  constructor(fen) {
    this.START_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";
    this.load(fen || this.START_FEN);
  }

  static sqToRC(sq) {
    return [8 - parseInt(sq[1], 10), sq.charCodeAt(0) - 97];
  }
  static rcToSq(r, c) {
    return "abcdefgh"[c] + (8 - r);
  }
  static isWhite(ch) {
    return ch && ch === ch.toUpperCase();
  }
  static colorOf(ch) {
    if (!ch) return null;
    return ch === ch.toUpperCase() ? "w" : "b";
  }

  load(fen) {
    const parts = (fen || this.START_FEN).trim().split(/\s+/);
    const rows = parts[0].split("/");
    this.board = Array.from({ length: 8 }, () => Array(8).fill(null));
    for (let r = 0; r < 8; r++) {
      let c = 0;
      for (const ch of rows[r] || "") {
        if (ch >= "1" && ch <= "8") c += parseInt(ch, 10);
        else { this.board[r][c] = ch; c++; }
      }
    }
    this.turn = parts[1] === "b" ? "b" : "w";
    this.castling = parts[2] || "-";
    this.ep = parts[3] && parts[3] !== "-" ? parts[3] : null;
    this.halfmove = parseInt(parts[4] || "0", 10);
    this.fullmove = parseInt(parts[5] || "1", 10);
  }

  clone() {
    const c = new ChessLite();
    c.board = this.board.map((row) => row.slice());
    c.turn = this.turn;
    c.castling = this.castling;
    c.ep = this.ep;
    c.halfmove = this.halfmove;
    c.fullmove = this.fullmove;
    return c;
  }

  fen() {
    const rows = [];
    for (let r = 0; r < 8; r++) {
      let s = "";
      let empty = 0;
      for (let c = 0; c < 8; c++) {
        if (!this.board[r][c]) empty++;
        else { if (empty) { s += empty; empty = 0; } s += this.board[r][c]; }
      }
      if (empty) s += empty;
      rows.push(s);
    }
    return `${rows.join("/")} ${this.turn} ${this.castling || "-"} ${this.ep || "-"} ${this.halfmove} ${this.fullmove}`;
  }

  findKing(color) {
    const target = color === "w" ? "K" : "k";
    for (let r = 0; r < 8; r++) {
      for (let c = 0; c < 8; c++) {
        if (this.board[r][c] === target) return [r, c];
      }
    }
    return null;
  }

  isAttacked(r, c, byColor) {
    // Pawns
    const pChar = byColor === "w" ? "P" : "p";
    const pr = byColor === "w" ? r + 1 : r - 1;
    if (pr >= 0 && pr < 8) {
      if (c > 0 && this.board[pr][c - 1] === pChar) return true;
      if (c < 7 && this.board[pr][c + 1] === pChar) return true;
    }
    // Knights
    const nChar = byColor === "w" ? "N" : "n";
    for (const [dr, dc] of [[-2,-1],[-2,1],[-1,-2],[-1,2],[1,-2],[1,2],[2,-1],[2,1]]) {
      const nr = r + dr, nc = c + dc;
      if (nr >= 0 && nr < 8 && nc >= 0 && nc < 8 && this.board[nr][nc] === nChar) return true;
    }
    // King
    const kChar = byColor === "w" ? "K" : "k";
    for (let dr = -1; dr <= 1; dr++) {
      for (let dc = -1; dc <= 1; dc++) {
        if (!dr && !dc) continue;
        const nr = r + dr, nc = c + dc;
        if (nr >= 0 && nr < 8 && nc >= 0 && nc < 8 && this.board[nr][nc] === kChar) return true;
      }
    }
    // Diagonals (B/Q)
    const bChar = byColor === "w" ? "B" : "b";
    const qChar = byColor === "w" ? "Q" : "q";
    for (const [dr, dc] of [[-1,-1],[-1,1],[1,-1],[1,1]]) {
      let nr = r + dr, nc = c + dc;
      while (nr >= 0 && nr < 8 && nc >= 0 && nc < 8) {
        const ch = this.board[nr][nc];
        if (ch) { if (ch === bChar || ch === qChar) return true; break; }
        nr += dr; nc += dc;
      }
    }
    // Straights (R/Q)
    const rChar = byColor === "w" ? "R" : "r";
    for (const [dr, dc] of [[-1,0],[1,0],[0,-1],[0,1]]) {
      let nr = r + dr, nc = c + dc;
      while (nr >= 0 && nr < 8 && nc >= 0 && nc < 8) {
        const ch = this.board[nr][nc];
        if (ch) { if (ch === rChar || ch === qChar) return true; break; }
        nr += dr; nc += dc;
      }
    }
    return false;
  }

  inCheck(color) {
    const k = this.findKing(color || this.turn);
    if (!k) return false;
    return this.isAttacked(k[0], k[1], (color || this.turn) === "w" ? "b" : "w");
  }

  checkSquare() {
    if (!this.inCheck(this.turn)) return null;
    const k = this.findKing(this.turn);
    return k ? ChessLite.rcToSq(k[0], k[1]) : null;
  }

  _pseudoMoves() {
    const moves = [];
    const me = this.turn;
    const opp = me === "w" ? "b" : "w";

    for (let r = 0; r < 8; r++) {
      for (let c = 0; c < 8; c++) {
        const ch = this.board[r][c];
        if (!ch || ChessLite.colorOf(ch) !== me) continue;
        const type = ch.toUpperCase();
        const from = ChessLite.rcToSq(r, c);

        if (type === "P") {
          const dir = me === "w" ? -1 : 1;
          const startRank = me === "w" ? 6 : 1;
          const promoRank = me === "w" ? 0 : 7;
          const nr = r + dir;
          if (nr >= 0 && nr < 8) {
            if (!this.board[nr][c]) {
              moves.push({ from, to: ChessLite.rcToSq(nr, c), is_promotion: nr === promoRank, is_capture: false });
              if (r === startRank && !this.board[r + 2 * dir][c]) {
                moves.push({ from, to: ChessLite.rcToSq(r + 2 * dir, c), is_promotion: false, is_capture: false, doublePawn: true });
              }
            }
            for (const dc of [-1, 1]) {
              const nc = c + dc;
              if (nc < 0 || nc > 7) continue;
              const targetSq = ChessLite.rcToSq(nr, nc);
              const target = this.board[nr][nc];
              if (target && ChessLite.colorOf(target) === opp) {
                moves.push({ from, to: targetSq, is_promotion: nr === promoRank, is_capture: true });
              } else if (this.ep === targetSq) {
                moves.push({ from, to: targetSq, is_promotion: false, is_capture: true, ep: true });
              }
            }
          }
        } else if (type === "N") {
          for (const [dr, dc] of [[-2,-1],[-2,1],[-1,-2],[-1,2],[1,-2],[1,2],[2,-1],[2,1]]) {
            const nr = r + dr, nc = c + dc;
            if (nr < 0 || nr > 7 || nc < 0 || nc > 7) continue;
            const t = this.board[nr][nc];
            if (!t || ChessLite.colorOf(t) === opp) {
              moves.push({ from, to: ChessLite.rcToSq(nr, nc), is_promotion: false, is_capture: !!t });
            }
          }
        } else if (type === "B" || type === "R" || type === "Q") {
          const dirs = [];
          if (type === "B" || type === "Q") dirs.push([-1,-1],[-1,1],[1,-1],[1,1]);
          if (type === "R" || type === "Q") dirs.push([-1,0],[1,0],[0,-1],[0,1]);
          for (const [dr, dc] of dirs) {
            let nr = r + dr, nc = c + dc;
            while (nr >= 0 && nr < 8 && nc >= 0 && nc < 8) {
              const t = this.board[nr][nc];
              if (!t) moves.push({ from, to: ChessLite.rcToSq(nr, nc), is_promotion: false, is_capture: false });
              else {
                if (ChessLite.colorOf(t) === opp) moves.push({ from, to: ChessLite.rcToSq(nr, nc), is_promotion: false, is_capture: true });
                break;
              }
              nr += dr; nc += dc;
            }
          }
        } else if (type === "K") {
          for (let dr = -1; dr <= 1; dr++) {
            for (let dc = -1; dc <= 1; dc++) {
              if (!dr && !dc) continue;
              const nr = r + dr, nc = c + dc;
              if (nr < 0 || nr > 7 || nc < 0 || nc > 7) continue;
              const t = this.board[nr][nc];
              if (!t || ChessLite.colorOf(t) === opp) {
                moves.push({ from, to: ChessLite.rcToSq(nr, nc), is_promotion: false, is_capture: !!t });
              }
            }
          }
          // Castling
          if (me === "w" && r === 7 && c === 4 && !this.isAttacked(7, 4, "b")) {
            if (this.castling.includes("K") && !this.board[7][5] && !this.board[7][6] && !this.isAttacked(7, 5, "b") && !this.isAttacked(7, 6, "b")) {
              moves.push({ from: "e1", to: "g1", is_promotion: false, is_capture: false, castle: "K" });
            }
            if (this.castling.includes("Q") && !this.board[7][3] && !this.board[7][2] && !this.board[7][1] && !this.isAttacked(7, 3, "b") && !this.isAttacked(7, 2, "b")) {
              moves.push({ from: "e1", to: "c1", is_promotion: false, is_capture: false, castle: "Q" });
            }
          }
          if (me === "b" && r === 0 && c === 4 && !this.isAttacked(0, 4, "w")) {
            if (this.castling.includes("k") && !this.board[0][5] && !this.board[0][6] && !this.isAttacked(0, 5, "w") && !this.isAttacked(0, 6, "w")) {
              moves.push({ from: "e8", to: "g8", is_promotion: false, is_capture: false, castle: "k" });
            }
            if (this.castling.includes("q") && !this.board[0][3] && !this.board[0][2] && !this.board[0][1] && !this.isAttacked(0, 3, "w") && !this.isAttacked(0, 2, "w")) {
              moves.push({ from: "e8", to: "c8", is_promotion: false, is_capture: false, castle: "q" });
            }
          }
        }
      }
    }
    return moves;
  }

  _applyRaw(m, promo) {
    const [fr, fc] = ChessLite.sqToRC(m.from);
    const [tr, tc] = ChessLite.sqToRC(m.to);
    const piece = this.board[fr][fc];
    const me = ChessLite.colorOf(piece);
    const captured = this.board[tr][tc];
    this.board[fr][fc] = null;

    if (m.ep) {
      this.board[fr][tc] = null;
    }
    if (m.castle === "K") { this.board[7][5] = "R"; this.board[7][7] = null; }
    if (m.castle === "Q") { this.board[7][3] = "R"; this.board[7][0] = null; }
    if (m.castle === "k") { this.board[0][5] = "r"; this.board[0][7] = null; }
    if (m.castle === "q") { this.board[0][3] = "r"; this.board[0][0] = null; }

    let placed = piece;
    if (m.is_promotion) {
      const p = (promo || "q").toLowerCase();
      placed = me === "w" ? p.toUpperCase() : p;
    }
    this.board[tr][tc] = placed;

    // Castling rights update
    if (piece === "K") this.castling = this.castling.replace("K", "").replace("Q", "");
    if (piece === "k") this.castling = this.castling.replace("k", "").replace("q", "");
    if (m.from === "a1" || m.to === "a1") this.castling = this.castling.replace("Q", "");
    if (m.from === "h1" || m.to === "h1") this.castling = this.castling.replace("K", "");
    if (m.from === "a8" || m.to === "a8") this.castling = this.castling.replace("q", "");
    if (m.from === "h8" || m.to === "h8") this.castling = this.castling.replace("k", "");
    if (!this.castling) this.castling = "-";

    if (m.doublePawn) {
      const epR = (fr + tr) / 2;
      this.ep = ChessLite.rcToSq(epR, fc);
    } else {
      this.ep = null;
    }

    this.halfmove = (piece.toUpperCase() === "P" || m.is_capture) ? 0 : this.halfmove + 1;
    if (me === "b") this.fullmove++;
    this.turn = me === "w" ? "b" : "w";
    return captured;
  }

  legalMoves() {
    const me = this.turn;
    return this._pseudoMoves().filter((m) => {
      const copy = this.clone();
      copy._applyRaw(m, "q");
      return !copy.inCheck(me);
    });
  }

  legalMovesMap() {
    const map = {};
    this.legalMoves().forEach((m) => {
      const entry = Object.assign({}, m, {
        is_castle: !!m.castle,
        is_en_passant: !!m.ep,
      });
      (map[m.from] = map[m.from] || []).push(entry);
    });
    return map;
  }

  move(from, to, promo) {
    const legal = this.legalMoves();
    const m = legal.find((x) => x.from === from && x.to === to);
    if (!m) return null;
    const [fr, fc] = ChessLite.sqToRC(from);
    const piece = this.board[fr][fc];
    const pLetter = piece.toUpperCase();
    const isCap = m.is_capture;
    this._applyRaw(m, promo || "q");
    const check = this.inCheck(this.turn);
    const nextLegal = this.legalMoves();
    const mate = check && nextLegal.length === 0;

    let san = "";
    if (m.castle === "K" || m.castle === "k") san = "O-O";
    else if (m.castle === "Q" || m.castle === "q") san = "O-O-O";
    else {
      if (pLetter !== "P") san += pLetter;
      else if (isCap) san += from[0];
      if (isCap) san += "x";
      san += to;
      if (m.is_promotion) san += "=" + (promo || "q").toUpperCase();
    }
    if (mate) san += "#";
    else if (check) san += "+";

    return {
      uci: from + to + (m.is_promotion ? (promo || "q").toLowerCase() : ""),
      san,
      is_capture: isCap,
      is_castle: !!m.castle,
      is_check: check,
      is_checkmate: mate,
      is_stalemate: !check && nextLegal.length === 0,
    };
  }

  status() {
    const legal = this.legalMoves();
    if (legal.length === 0) {
      if (this.inCheck(this.turn)) {
        return { over: true, result: this.turn === "w" ? "0-1" : "1-0", reason: "Checkmate" };
      }
      return { over: true, result: "1/2-1/2", reason: "Stalemate" };
    }
    return { over: false };
  }

  evaluate() {
    const vals = { P: 100, N: 320, B: 330, R: 500, Q: 900, K: 20000 };
    let score = 0;
    for (let r = 0; r < 8; r++) {
      for (let c = 0; c < 8; c++) {
        const ch = this.board[r][c];
        if (!ch) continue;
        const t = ch.toUpperCase();
        const v = vals[t] || 0;
        const centerBonus = (3.5 - Math.abs(r - 3.5)) + (3.5 - Math.abs(c - 3.5));
        const pos = t === "P" || t === "N" || t === "B" ? Math.round(centerBonus * 4) : 0;
        score += ChessLite.isWhite(ch) ? (v + pos) : -(v + pos);
      }
    }
    return score;
  }

  bestMove(depth = 2) {
    const maximizing = this.turn === "w";
    const moves = this.legalMoves();
    if (!moves.length) return null;

    // Shuffle slightly for variety
    moves.sort((a, b) => (b.is_capture ? 1 : 0) - (a.is_capture ? 1 : 0) + (Math.random() - 0.5) * 0.4);

    if (depth === 0) {
      return moves[Math.floor(Math.random() * moves.length)];
    }

    const minimax = (node, d, alpha, beta, isMax) => {
      const st = node.status();
      if (st.over) {
        if (st.result === "1-0") return 99999 + d;
        if (st.result === "0-1") return -99999 - d;
        return 0;
      }
      if (d === 0) return node.evaluate();

      const mList = node.legalMoves();
      mList.sort((a, b) => (b.is_capture ? 1 : 0) - (a.is_capture ? 1 : 0));

      if (isMax) {
        let best = -Infinity;
        for (const m of mList) {
          const child = node.clone();
          child._applyRaw(m, "q");
          const val = minimax(child, d - 1, alpha, beta, false);
          if (val > best) best = val;
          if (val > alpha) alpha = val;
          if (beta <= alpha) break;
        }
        return best;
      } else {
        let best = Infinity;
        for (const m of mList) {
          const child = node.clone();
          child._applyRaw(m, "q");
          const val = minimax(child, d - 1, alpha, beta, true);
          if (val < best) best = val;
          if (val < beta) beta = val;
          if (beta <= alpha) break;
        }
        return best;
      }
    };

    let bestMove = moves[0];
    let bestScore = maximizing ? -Infinity : Infinity;
    for (const m of moves) {
      const child = this.clone();
      child._applyRaw(m, "q");
      const val = minimax(child, depth - 1, -Infinity, Infinity, !maximizing);
      if (maximizing ? val > bestScore : val < bestScore) {
        bestScore = val;
        bestMove = m;
      }
    }
    return bestMove;
  }
};
