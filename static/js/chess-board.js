// Reusable interactive ChessBoard renderer (drag-and-drop + click-to-move + clear step-by-step guide + promotion picker).
window.ChessBoardUI = class ChessBoardUI {
  constructor(containerEl, opts = {}) {
    this.el = containerEl;
    this.orientation = opts.orientation || "w"; // 'w' or 'b'
    this.interactive = opts.interactive !== false;
    this.showGuide = opts.showGuide !== undefined ? opts.showGuide : this.interactive;
    this.onMove = opts.onMove || (() => {});
    this.fen = opts.fen || "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";
    this.legalMoves = {};
    this.lastMove = null; // {from, to}
    this.checkSquare = null;
    this.selectedSq = null;
    this.hoverSq = null;
    this.pendingPromo = null;
    this.canMoveColor = opts.canMoveColor || null; // 'w', 'b', 'both', or null
    this.dragState = null;
    this.prevFen = this.fen;
    this.lastAnimatedKey = null;
    this._suppressNextClick = false;
    this._renderedFen = null;
    this._renderedOrientation = null;

    this._buildShell();
    this.render();
  }

  _buildShell() {
    this.el.classList.add("board-outer-wrap");
    this.el.innerHTML = `
      <div class="board-shell">
        <div class="chess-board" data-role="board"></div>
        <div class="promo-overlay" data-role="promo">
          <div class="promo-box">
            <h4>Promote Pawn</h4>
            <div class="promo-choices" data-role="promo-choices"></div>
          </div>
        </div>
      </div>
      ${this.showGuide ? `<div class="move-guide-bar" data-role="guide"></div>` : ""}
    `;
    this.boardShellEl = this.el.querySelector(".board-shell");
    this.boardEl = this.el.querySelector('[data-role="board"]');
    this.promoEl = this.el.querySelector('[data-role="promo"]');
    this.promoChoicesEl = this.el.querySelector('[data-role="promo-choices"]');
    this.guideEl = this.el.querySelector('[data-role="guide"]');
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

  _refreshSelectionOverlay(boardMap) {
    // Update selected square & step markers IN PLACE without destroying/recreating piece SVGs (zero blink!).
    const selTargets = this.selectedSq ? (this.legalMoves[this.selectedSq] || []) : [];
    const targetMap = {};
    selTargets.forEach((t) => { targetMap[t.to] = t; });

    this.boardEl.querySelectorAll(".sq").forEach((sqEl) => {
      const sq = sqEl.dataset.sq;
      sqEl.classList.toggle("selected", this.selectedSq === sq);
      sqEl.classList.remove(
        "step-target-move",
        "step-target-capture",
        "step-target-castle",
        "step-target-en-passant",
        "step-target-promo",
        "step-target-promo-capture"
      );
      sqEl.querySelectorAll(".legal-dot, .legal-ring, .legal-castle, .legal-ep, .legal-promo-star").forEach((n) => n.remove());

      const tInfo = targetMap[sq];
      if (tInfo) {
        const kind = this._classifyMove(tInfo, boardMap);
        sqEl.classList.add(`step-target-${kind}`);
        const marker = document.createElement("div");
        if (kind === "castle") {
          marker.className = "legal-castle";
          marker.title = "Castling move";
          marker.textContent = "⇄";
        } else if (kind === "en-passant") {
          marker.className = "legal-ep";
          marker.title = "En Passant capture";
          marker.textContent = "EP";
        } else if (kind === "promo" || kind === "promo-capture") {
          marker.className = kind === "promo-capture" ? "legal-ring promo" : "legal-dot promo";
          const badge = document.createElement("span");
          badge.className = "legal-promo-star";
          badge.textContent = "★";
          sqEl.appendChild(badge);
        } else if (kind === "capture") {
          marker.className = "legal-ring";
          marker.title = "Capture enemy piece";
        } else {
          marker.className = "legal-dot";
          marker.title = `Move to ${sq}`;
        }
        sqEl.appendChild(marker);
      }
    });
    this._renderGuide(boardMap);
  }

  setState({ fen, legalMoves, lastMove, checkSquare, canMoveColor, animate = true }) {
    const prevBoardMap = this.parseFenBoard(this.fen);
    const prevLastKey = this.lastMove ? `${this.lastMove.from}-${this.lastMove.to}` : null;
    const fenChanged = fen !== undefined && fen !== this.fen;

    if (fen !== undefined) this.fen = fen;
    if (legalMoves !== undefined) this.legalMoves = legalMoves || {};
    if (lastMove !== undefined) this.lastMove = lastMove;
    if (checkSquare !== undefined) this.checkSquare = checkSquare;
    if (canMoveColor !== undefined) this.canMoveColor = canMoveColor;
    this.selectedSq = null;
    this.hoverSq = null;

    // Update board IN PLACE whenever the grid already exists and orientation hasn't changed
    // so untouched squares, pieces, and check highlights NEVER blink or flash.
    if (this._renderedOrientation === this.orientation && this.boardEl.children.length === 64) {
      const boardMap = this.parseFenBoard(this.fen);
      this._renderedFen = this.fen;
      this.boardEl.querySelectorAll(".sq").forEach((sqEl) => {
        const sq = sqEl.dataset.sq;
        sqEl.classList.toggle("last-move", !!(this.lastMove && (this.lastMove.from === sq || this.lastMove.to === sq)));
        sqEl.classList.toggle("in-check", this.checkSquare === sq);

        const nextChar = boardMap[sq] || null;
        const prevEl = sqEl.querySelector(".piece-el");
        const prevChar = prevEl ? (prevEl.dataset.piece || null) : null;

        if (prevChar !== nextChar) {
          if (prevEl) prevEl.remove();
          if (nextChar) {
            const pEl = document.createElement("div");
            pEl.className = "piece-el" + (this._canPickPiece(nextChar) ? " movable" : "");
            pEl.dataset.piece = nextChar;
            pEl.innerHTML = window.CHESS_PIECES.fromFenChar(nextChar);
            const pInfo = window.CHESS_PIECES.getInfo ? window.CHESS_PIECES.getInfo(nextChar) : null;
            if (pInfo) {
              const pColor = nextChar === nextChar.toUpperCase() ? "White" : "Black";
              pEl.title = `${pColor} ${pInfo.name} (${pInfo.points}) — ${pInfo.direction}`;
            }
            sqEl.appendChild(pEl);
            if (this._canPickPiece(nextChar)) {
              pEl.addEventListener("pointerdown", (e) => this._startDrag(e, sq, nextChar, pEl));
            }
          }
        } else if (prevEl) {
          prevEl.classList.toggle("movable", this._canPickPiece(nextChar));
        }
      });
      this._refreshSelectionOverlay(boardMap);

      const nextLastKey = this.lastMove ? `${this.lastMove.from}-${this.lastMove.to}` : null;
      if (animate && fenChanged && this.lastMove && nextLastKey !== prevLastKey && nextLastKey !== this.lastAnimatedKey) {
        this.lastAnimatedKey = nextLastKey;
        const hadCapture = !!(prevBoardMap[this.lastMove.to]);
        this._animateMove(this.lastMove.from, this.lastMove.to, hadCapture);
      }
      return;
    }

    this.render();

    // Smooth slide animation for the newly moved piece
    const nextLastKey = this.lastMove ? `${this.lastMove.from}-${this.lastMove.to}` : null;
    if (animate && fenChanged && this.lastMove && nextLastKey !== prevLastKey && nextLastKey !== this.lastAnimatedKey) {
      this.lastAnimatedKey = nextLastKey;
      const hadCapture = !!(prevBoardMap[this.lastMove.to]);
      this._animateMove(this.lastMove.from, this.lastMove.to, hadCapture);
    }
  }

  _animateMove(fromSq, toSq, isCapture) {
    if (!this.boardEl) return;
    const fromEl = this.boardEl.querySelector(`[data-sq="${fromSq}"]`);
    const toEl = this.boardEl.querySelector(`[data-sq="${toSq}"]`);
    const pieceEl = toEl ? toEl.querySelector(".piece-el") : null;
    if (!fromEl || !toEl || !pieceEl) return;

    const fromRect = fromEl.getBoundingClientRect();
    const toRect = toEl.getBoundingClientRect();
    const dx = fromRect.left - toRect.left;
    const dy = fromRect.top - toRect.top;
    if (Math.abs(dx) < 1 && Math.abs(dy) < 1) return;

    pieceEl.style.transition = "none";
    pieceEl.style.transform = `translate3d(${dx}px, ${dy}px, 0) scale(1.06)`;
    pieceEl.style.zIndex = "12";
    // Force layout flush before triggering smooth slide
    void pieceEl.offsetWidth;
    pieceEl.style.transition = "transform 240ms cubic-bezier(0.22, 1, 0.36, 1)";
    pieceEl.style.transform = "translate3d(0, 0, 0) scale(1)";

    if (isCapture) {
      toEl.classList.add("capture-flash");
      setTimeout(() => toEl.classList.remove("capture-flash"), 320);
    }

    setTimeout(() => {
      pieceEl.style.transition = "";
      pieceEl.style.transform = "";
      pieceEl.style.zIndex = "";
    }, 260);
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
    this.hoverSq = null;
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
      btn.title = `Promote to ${o.label}`;
      btn.innerHTML = `${window.CHESS_PIECES.get(prefix + o.code.toUpperCase())}<span class="promo-lbl">${o.label}</span>`;
      btn.addEventListener("click", () => {
        this.promoEl.classList.remove("show");
        this.selectedSq = null;
        this.onMove(from, to, o.code);
      });
      this.promoChoicesEl.appendChild(btn);
    });
    this.promoEl.classList.add("show");
  }

  _classifyMove(tInfo, boardMap) {
    if (tInfo.is_castle) return "castle";
    if (tInfo.is_en_passant) return "en-passant";
    if (tInfo.is_promotion) return tInfo.is_capture || boardMap[tInfo.to] ? "promo-capture" : "promo";
    if (tInfo.is_capture || boardMap[tInfo.to]) return "capture";
    return "move";
  }

  _renderGuide(boardMap) {
    if (!this.guideEl) return;
    const focusSq = this.selectedSq || this.hoverSq;
    const focusChar = focusSq ? boardMap[focusSq] : null;
    const info = focusChar && window.CHESS_PIECES.getInfo ? window.CHESS_PIECES.getInfo(focusChar) : null;

    if (!focusSq || !info) {
      this.guideEl.innerHTML = `
        <div class="mg-default">
          <span class="mg-prompt">Select any piece to view its legal steps</span>
          <div class="mg-legend">
            <span class="mg-leg-item"><i class="mg-dot move"></i>Move</span>
            <span class="mg-leg-item"><i class="mg-dot capture"></i>Capture</span>
            <span class="mg-leg-item"><i class="mg-dot castle"></i>Castle</span>
            <span class="mg-leg-item"><i class="mg-dot ep"></i>En Passant</span>
            <span class="mg-leg-item"><i class="mg-dot promo"></i>Promote</span>
          </div>
        </div>
      `;
      return;
    }

    const targets = this.legalMoves[focusSq] || [];
    const colorName = focusChar === focusChar.toUpperCase() ? "White" : "Black";
    const pills = targets.slice(0, 12).map((t) => {
      const kind = this._classifyMove(t, boardMap);
      let prefix = "";
      let cls = "mg-pill move";
      let title = `Move to ${t.to}`;
      if (kind === "castle") {
        prefix = "⇄ ";
        cls = "mg-pill castle";
        title = `Castle to ${t.to}`;
      } else if (kind === "en-passant") {
        prefix = "EP ×";
        cls = "mg-pill ep";
        title = `En passant capture on ${t.to}`;
      } else if (kind === "promo-capture") {
        prefix = "★ ×";
        cls = "mg-pill promo";
        title = `Capture & promote on ${t.to}`;
      } else if (kind === "promo") {
        prefix = "★ ";
        cls = "mg-pill promo";
        title = `Promote on ${t.to}`;
      } else if (kind === "capture") {
        prefix = "×";
        cls = "mg-pill capture";
        title = `Capture on ${t.to}`;
      }
      return `<button type="button" class="${cls}" data-step-to="${t.to}" title="${title}">${prefix}${t.to}</button>`;
    }).join("");
    const extraCount = targets.length > 12 ? `<span class="mg-more">+${targets.length - 12} more</span>` : "";

    this.guideEl.innerHTML = `
      <div class="mg-active">
        <div class="mg-piece-icon">${window.CHESS_PIECES.fromFenChar(focusChar)}</div>
        <div class="mg-meta">
          <div class="mg-title">
            <strong>${colorName} ${info.name}</strong>
            <span class="mg-sq-badge">${focusSq}</span>
            <span class="mg-pts">${info.points}</span>
            <span class="mg-count">${targets.length} legal step${targets.length === 1 ? "" : "s"}</span>
          </div>
          <div class="mg-rule">${info.shortRule}</div>
          ${targets.length ? `<div class="mg-pills">${pills}${extraCount}</div>` : `<div class="mg-no-moves">No legal moves right now (blocked or protecting the King).</div>`}
        </div>
      </div>
    `;

    // Clicking a step pill executes that exact move directly when the piece is selected!
    if (this.selectedSq) {
      this.guideEl.querySelectorAll("[data-step-to]").forEach((btn) => {
        btn.addEventListener("click", () => {
          this._tryMove(this.selectedSq, btn.dataset.stepTo);
        });
      });
    }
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
    this._renderedFen = this.fen;
    this._renderedOrientation = this.orientation;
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
          const kind = this._classifyMove(tInfo, boardMap);
          sqEl.classList.add(`step-target-${kind}`);
          const marker = document.createElement("div");
          if (kind === "castle") {
            marker.className = "legal-castle";
            marker.title = "Castling move";
            marker.textContent = "⇄";
          } else if (kind === "en-passant") {
            marker.className = "legal-ep";
            marker.title = "En Passant capture";
            marker.textContent = "EP";
          } else if (kind === "promo" || kind === "promo-capture") {
            marker.className = kind === "promo-capture" ? "legal-ring promo" : "legal-dot promo";
            const badge = document.createElement("span");
            badge.className = "legal-promo-star";
            badge.textContent = "★";
            sqEl.appendChild(badge);
          } else if (kind === "capture") {
            marker.className = "legal-ring";
            marker.title = "Capture enemy piece";
          } else {
            marker.className = "legal-dot";
            marker.title = `Move to ${sq}`;
          }
          sqEl.appendChild(marker);
        }

        const pieceChar = boardMap[sq];
        if (pieceChar) {
          const pEl = document.createElement("div");
          pEl.className = "piece-el" + (this._canPickPiece(pieceChar) ? " movable" : "");
          pEl.dataset.piece = pieceChar;
          pEl.innerHTML = window.CHESS_PIECES.fromFenChar(pieceChar);
          const pInfo = window.CHESS_PIECES.getInfo ? window.CHESS_PIECES.getInfo(pieceChar) : null;
          if (pInfo) {
            const pColor = pieceChar === pieceChar.toUpperCase() ? "White" : "Black";
            pEl.title = `${pColor} ${pInfo.name} (${pInfo.points}) — ${pInfo.direction}`;
          }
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
    this._renderGuide(boardMap);
  }

  _handleSquareClick(sq, boardMap) {
    if (!this.interactive) return;
    if (this._suppressNextClick) {
      this._suppressNextClick = false;
      return;
    }
    if (this.selectedSq && this.selectedSq !== sq) {
      if (this._tryMove(this.selectedSq, sq)) return;
    }
    const ch = boardMap[sq];
    if (this._canPickPiece(ch) && this.legalMoves[sq]) {
      this.selectedSq = this.selectedSq === sq ? null : sq;
      this._refreshSelectionOverlay(boardMap);
    } else if (this.selectedSq) {
      this.selectedSq = null;
      this._refreshSelectionOverlay(boardMap);
    }
  }

  _startDrag(e, fromSq, fenChar) {
    if (e.button !== undefined && e.button !== 0) return;
    if (!this._canPickPiece(fenChar) || !this.legalMoves[fromSq]) return;
    e.preventDefault();

    const boardMap = this.parseFenBoard(this.fen);
    const wasSelected = this.selectedSq === fromSq;
    if (!wasSelected) {
      this.selectedSq = fromSq;
      this._refreshSelectionOverlay(boardMap);
    }

    const startX = e.clientX;
    const startY = e.clientY;
    let moved = false;
    let ghost = null;

    const onMove = (ev) => {
      if (!moved) {
        if (Math.hypot(ev.clientX - startX, ev.clientY - startY) < 5) return;
        moved = true;
        ghost = document.createElement("div");
        ghost.className = "drag-ghost";
        ghost.innerHTML = window.CHESS_PIECES.fromFenChar(fenChar);
        const rect = this.boardEl.getBoundingClientRect();
        const sqSize = rect.width / 8;
        ghost.style.width = `${sqSize * 0.98}px`;
        ghost.style.height = `${sqSize * 0.98}px`;
        document.body.appendChild(ghost);
      }
      ghost.style.left = `${ev.clientX}px`;
      ghost.style.top = `${ev.clientY}px`;
    };

    const onUp = (ev) => {
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("pointerup", onUp);
      if (ghost) ghost.remove();

      // Suppress the synthetic trailing click event so selection never double-toggles or blinks
      this._suppressNextClick = true;
      setTimeout(() => { this._suppressNextClick = false; }, 120);

      if (moved) {
        const elUnder = document.elementFromPoint(ev.clientX, ev.clientY);
        const targetSqEl = elUnder ? elUnder.closest("[data-sq]") : null;
        if (targetSqEl) {
          const toSq = targetSqEl.dataset.sq;
          if (toSq && toSq !== fromSq) {
            if (this._tryMove(fromSq, toSq)) return;
          }
        }
      } else if (wasSelected) {
        // Second click on same piece cleanly deselects without rebuilding piece SVGs
        this.selectedSq = null;
        this._refreshSelectionOverlay(boardMap);
      }
    };

    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", onUp);
  }
};
