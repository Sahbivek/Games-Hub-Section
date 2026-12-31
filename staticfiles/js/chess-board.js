// Reusable interactive ChessBoard renderer (drag-and-drop + click-to-move + promotion picker).
window.ChessBoardUI = class ChessBoardUI {
  constructor(containerEl, opts = {}) {
    this.el = containerEl;
    this.orientation = opts.orientation || "w"; // 'w' or 'b'
    this.interactive = opts.interactive !== false;
    this.onMove = opts.onMove || (() => {});
    this.fen = opts.fen || "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";
    this.legalMoves = {};
    this.lastMove = null; // {from, to}
    this.checkSquare = null;
    this.selectedSq = null;
    this.pendingPromo = null;
    this.canMoveColor = opts.canMoveColor || null; // 'w', 'b', 'both', or null
    this.dragState = null;

    this._buildShell();
    this.render();
  }

  _buildShell() {
    this.el.classList.add("board-shell");
    this.el.innerHTML = `
      <div class="chess-board" data-role="board"></div>
      <div class="promo-overlay" data-role="promo">
        <div class="promo-box">
          <h4>Promote Pawn</h4>
          <div class="promo-choices" data-role="promo-choices"></div>
        </div>
      </div>
    `;
    this.boardEl = this.el.querySelector('[data-role="board"]');
    this.promoEl = this.el.querySelector('[data-role="promo"]');
    this.promoChoicesEl = this.el.querySelector('[data-role="promo-choices"]');
  }

  parseFenBoard(fen) {
    const map = {};
    const rows = (fen || "").split(" ")[0].split("/");
    for (let r = 0; r < 8; r++) {
      let f = 0;
      const row = rows[r] || "";
      for (const ch of row) {
        if (ch >= "1" && ch <= "8") {
          f += parseInt(ch, 10);
        } else {
          const sq = "abcdefgh"[f] + (8 - r);
          map[sq] = ch;
          f++;
        }
      }
    }
    return map;
  }

  setOrientation(color) {
    this.orientation = color === "b" ? "b" : "w";
    this.render();
  }

  flip() {
    this.orientation = this.orientation === "w" ? "b" : "w";
    this.render();
  }

  setState({ fen, legalMoves, lastMove, checkSquare, canMoveColor }) {
    if (fen !== undefined) this.fen = fen;
    if (legalMoves !== undefined) this.legalMoves = legalMoves || {};
    if (lastMove !== undefined) this.lastMove = lastMove;
    if (checkSquare !== undefined) this.checkSquare = checkSquare;
    if (canMoveColor !== undefined) this.canMoveColor = canMoveColor;
    this.selectedSq = null;
    this.render();
  }

  _canPickPiece(fenChar) {
    if (!this.interactive || !fenChar) return false;
    const isWhitePiece = fenChar === fenChar.toUpperCase();
    const pieceColor = isWhitePiece ? "w" : "b";
    if (this.canMoveColor === "both") return true;
    if (this.canMoveColor === pieceColor) return true;
    return false;
  }

  _tryMove(from, to) {
    const targets = this.legalMoves[from] || [];
    const match = targets.find((m) => m.to === to);
    if (!match) return false;

    if (match.is_promotion) {
      this._openPromoPicker(from, to, this.parseFenBoard(this.fen)[from]);
      return true;
    }

    this.selectedSq = null;
    this.onMove(from, to, null);
    return true;
  }

  _openPromoPicker(from, to, fenChar) {
    const isWhite = fenChar === fenChar.toUpperCase();
    const prefix = isWhite ? "w" : "b";
    const opts = [
      { code: "q", label: "Queen" },
      { code: "r", label: "Rook" },
      { code: "b", label: "Bishop" },
      { code: "n", label: "Knight" },
    ];
    this.promoChoicesEl.innerHTML = "";
    opts.forEach((o) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "promo-btn";
      btn.title = o.label;
      btn.innerHTML = window.CHESS_PIECES.get(prefix + o.code.toUpperCase());
      btn.addEventListener("click", () => {
        this.promoEl.classList.remove("show");
        this.selectedSq = null;
        this.onMove(from, to, o.code);
      });
      this.promoChoicesEl.appendChild(btn);
    });
    this.promoEl.classList.add("show");
  }

  render() {
    const boardMap = this.parseFenBoard(this.fen);
    const ranks = this.orientation === "w" ? [8, 7, 6, 5, 4, 3, 2, 1] : [1, 2, 3, 4, 5, 6, 7, 8];
    const files = this.orientation === "w"
      ? ["a", "b", "c", "d", "e", "f", "g", "h"]
      : ["h", "g", "f", "e", "d", "c", "b", "a"];

    const selTargets = this.selectedSq ? (this.legalMoves[this.selectedSq] || []) : [];
    const targetMap = {};
    selTargets.forEach((t) => { targetMap[t.to] = t; });

    const frag = document.createDocumentFragment();
    ranks.forEach((rank, rIdx) => {
      files.forEach((file, fIdx) => {
        const sq = file + rank;
        const fileNum = file.charCodeAt(0) - 97;
        const isLight = (fileNum + rank) % 2 === 0;
        const sqEl = document.createElement("div");
        sqEl.className = `sq ${isLight ? "light" : "dark"}`;
        sqEl.dataset.sq = sq;

        if (this.lastMove && (this.lastMove.from === sq || this.lastMove.to === sq)) {
          sqEl.classList.add("last-move");
        }
        if (this.selectedSq === sq) {
          sqEl.classList.add("selected");
        }
        if (this.checkSquare === sq) {
          sqEl.classList.add("in-check");
        }

        if (fIdx === 0) {
          const rLbl = document.createElement("span");
          rLbl.className = "sq-coord-rank";
          rLbl.textContent = rank;
          sqEl.appendChild(rLbl);
        }
        if (rIdx === 7) {
          const fLbl = document.createElement("span");
          fLbl.className = "sq-coord-file";
          fLbl.textContent = file;
          sqEl.appendChild(fLbl);
        }

        const tInfo = targetMap[sq];
        if (tInfo) {
          const marker = document.createElement("div");
          marker.className = tInfo.is_capture || boardMap[sq] ? "legal-ring" : "legal-dot";
          sqEl.appendChild(marker);
        }

        const pieceChar = boardMap[sq];
        if (pieceChar) {
          const pEl = document.createElement("div");
          pEl.className = "piece-el";
          pEl.innerHTML = window.CHESS_PIECES.fromFenChar(pieceChar);
          sqEl.appendChild(pEl);

          if (this._canPickPiece(pieceChar)) {
            pEl.addEventListener("pointerdown", (e) => this._startDrag(e, sq, pieceChar, pEl));
          }
        }

        sqEl.addEventListener("click", () => this._handleSquareClick(sq, boardMap));
        frag.appendChild(sqEl);
      });
    });

    this.boardEl.innerHTML = "";
    this.boardEl.appendChild(frag);
  }

  _handleSquareClick(sq, boardMap) {
    if (!this.interactive) return;
    if (this.selectedSq && this.selectedSq !== sq) {
      if (this._tryMove(this.selectedSq, sq)) return;
    }
    const ch = boardMap[sq];
    if (this._canPickPiece(ch) && this.legalMoves[sq]) {
      this.selectedSq = this.selectedSq === sq ? null : sq;
      this.render();
    } else if (this.selectedSq) {
      this.selectedSq = null;
      this.render();
    }
  }

  _startDrag(e, fromSq, fenChar, pieceEl) {
    if (e.button !== undefined && e.button !== 0) return;
    if (!this.legalMoves[fromSq]) return;
    e.preventDefault();
    this.selectedSq = fromSq;
    this.render();

    const ghost = document.createElement("div");
    ghost.className = "drag-ghost";
    ghost.innerHTML = window.CHESS_PIECES.fromFenChar(fenChar);
    const rect = this.boardEl.getBoundingClientRect();
    const sqSize = rect.width / 8;
    ghost.style.width = `${sqSize * 0.95}px`;
    ghost.style.height = `${sqSize * 0.95}px`;
    ghost.style.left = `${e.clientX}px`;
    ghost.style.top = `${e.clientY}px`;
    document.body.appendChild(ghost);

    const onMove = (ev) => {
      ghost.style.left = `${ev.clientX}px`;
      ghost.style.top = `${ev.clientY}px`;
    };

    const onUp = (ev) => {
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("pointerup", onUp);
      ghost.remove();

      const elUnder = document.elementFromPoint(ev.clientX, ev.clientY);
      const targetSqEl = elUnder ? elUnder.closest("[data-sq]") : null;
      if (targetSqEl) {
        const toSq = targetSqEl.dataset.sq;
        if (toSq && toSq !== fromSq) {
          if (this._tryMove(fromSq, toSq)) return;
        }
      }
      this.render();
    };

    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", onUp);
  }
};
