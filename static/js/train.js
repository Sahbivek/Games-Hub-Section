// Play vs AI Bot page logic with smooth animations, turn pill, check alerts, captured pieces, timer, and win/loss modal.
(function () {
  const el = document.getElementById("trainBoard");
  if (!el) return;

  const START_COUNTS = { P: 8, N: 2, B: 2, R: 2, Q: 1, p: 8, n: 2, b: 2, r: 2, q: 1 };
  const PIECE_VAL = { p: 1, n: 3, b: 3, r: 5, q: 9 };
  const LEVEL_NAMES = ["Easy • Random AI", "Medium • Tactical AI", "Hard • Deep AI"];

  let game = new ChessLite();
  let playerColor = "w";
  let difficulty = 1; // 0 = Easy, 1 = Medium, 2 = Hard
  let timeLimit = 0; // seconds (0 = unlimited)
  let whiteTime = 0;
  let blackTime = 0;
  let clockTimer = null;
  let lastTick = performance.now();
  let moves = [];
  let lastMove = null;
  let thinking = false;
  let forcedResult = null; // { result, reason }
  let modalShown = false;

  const statusEl = document.getElementById("trainStatus");
  const botMetaEl = document.getElementById("trainBotMeta");
  const movesEl = document.getElementById("trainMoves");
  const turnPill = document.getElementById("trainTurnPill");
  const turnText = document.getElementById("trainTurnText");
  const checkBanner = document.getElementById("trainCheckBanner");
  const botBar = document.getElementById("trainBotBar");
  const youBar = document.getElementById("trainYouBar");
  const botCapEl = document.getElementById("trainBotCaptures");
  const youCapEl = document.getElementById("trainYouCaptures");
  const botClockEl = document.getElementById("trainBotClock");
  const youClockEl = document.getElementById("trainYouClock");
  const modalEl = document.getElementById("trainGameOverModal");
  const goCard = document.getElementById("trainGoCard");
  const goIcon = document.getElementById("trainGoIcon");
  const goTitle = document.getElementById("trainGoTitle");
  const goReason = document.getElementById("trainGoReason");
  const goConfetti = document.getElementById("trainGoConfetti");

  const board = new ChessBoardUI(el, {
    orientation: "w",
    onMove: onPlayerMove,
  });

  function formatClock(sec) {
    if (timeLimit === 0) return "∞";
    const s = Math.max(0, Number(sec) || 0);
    if (s < 10 && s > 0) {
      const whole = Math.floor(s);
      const tenths = Math.floor((s - whole) * 10);
      return `0:0${whole}.${tenths}`;
    }
    const total = Math.ceil(s);
    const m = Math.floor(total / 60);
    const r = total % 60;
    return `${m}:${String(r).padStart(2, "0")}`;
  }

  function updateClocks() {
    const botTime = playerColor === "w" ? blackTime : whiteTime;
    const youTime = playerColor === "w" ? whiteTime : blackTime;
    if (botClockEl) {
      botClockEl.textContent = formatClock(botTime);
      const active = timeLimit > 0 && !getOutcome().over && moves.length > 0 && game.turn !== playerColor;
      botClockEl.classList.toggle("active", active);
      botClockEl.classList.toggle("low-time", active && botTime < 15 && botTime > 0);
    }
    if (youClockEl) {
      youClockEl.textContent = formatClock(youTime);
      const active = timeLimit > 0 && !getOutcome().over && moves.length > 0 && game.turn === playerColor;
      youClockEl.classList.toggle("active", active);
      youClockEl.classList.toggle("low-time", active && youTime < 15 && youTime > 0);
    }
  }

  function startClockLoop() {
    if (clockTimer) clearInterval(clockTimer);
    lastTick = performance.now();
    clockTimer = setInterval(() => {
      const out = getOutcome();
      if (timeLimit === 0 || out.over || moves.length === 0) {
        lastTick = performance.now();
        updateClocks();
        return;
      }
      const now = performance.now();
      const dt = (now - lastTick) / 1000;
      lastTick = now;
      if (game.turn === "w") {
        whiteTime = Math.max(0, whiteTime - dt);
        if (whiteTime <= 0) {
          forcedResult = { result: "0-1", reason: "timeout" };
          sync();
        }
      } else {
        blackTime = Math.max(0, blackTime - dt);
        if (blackTime <= 0) {
          forcedResult = { result: "1-0", reason: "timeout" };
          sync();
        }
      }
      updateClocks();
    }, 100);
  }

  function getOutcome() {
    if (forcedResult) return { over: true, result: forcedResult.result, reason: forcedResult.reason };
    return game.status();
  }

  function computeCaptures() {
    const counts = {};
    let wMat = 0, bMat = 0;
    for (let r = 0; r < 8; r++) {
      for (let c = 0; c < 8; c++) {
        const ch = game.board[r][c];
        if (!ch) continue;
        counts[ch] = (counts[ch] || 0) + 1;
        const val = PIECE_VAL[ch.toLowerCase()] || 0;
        if (ch === ch.toUpperCase()) wMat += val;
        else bMat += val;
      }
    }
    const orderW = ["q", "r", "b", "n", "p"];
    const orderB = ["Q", "R", "B", "N", "P"];
    const byWhite = [], byBlack = [];
    orderW.forEach((sym) => {
      const miss = Math.max(0, START_COUNTS[sym] - (counts[sym] || 0));
      for (let i = 0; i < miss; i++) byWhite.push(sym);
    });
    orderB.forEach((sym) => {
      const miss = Math.max(0, START_COUNTS[sym] - (counts[sym] || 0));
      for (let i = 0; i < miss; i++) byBlack.push(sym);
    });
    const diff = wMat - bMat;
    return {
      byWhite,
      byBlack,
      whiteAdv: Math.max(0, diff),
      blackAdv: Math.max(0, -diff),
    };
  }

  function renderCaptureStrip(targetEl, list, adv) {
    if (!targetEl) return;
    let html = list.map((ch) => window.CHESS_PIECES.fromFenChar(ch)).join("");
    if (adv > 0) html += `<span class="mat-adv">+${adv}</span>`;
    targetEl.innerHTML = html;
  }

  const youCapListEl = document.getElementById("trainYouCapList");
  const botCapListEl = document.getElementById("trainBotCapList");
  const PIECE_NAMES = { p: "Pawn", n: "Knight", b: "Bishop", r: "Rook", q: "Queen" };

  function renderCapturedPanel(listEl, list, adv) {
    if (!listEl) return;
    let nextHtml = "";
    if (!list || list.length === 0) {
      nextHtml = `<span class="captured-empty">No pieces cut out yet</span>`;
    } else {
      nextHtml = list.map((ch) => {
        const name = PIECE_NAMES[ch.toLowerCase()] || "Piece";
        return `<span class="captured-chip">${window.CHESS_PIECES.fromFenChar(ch)}<span>${name}</span></span>`;
      }).join("");
      if (adv > 0) nextHtml += `<span class="mat-adv">+${adv}</span>`;
    }
    if (listEl.innerHTML !== nextHtml) listEl.innerHTML = nextHtml;
  }

  function renderMoves() {
    const cap = computeCaptures();
    if (playerColor === "w") {
      renderCapturedPanel(youCapListEl, cap.byWhite, cap.whiteAdv);
      renderCapturedPanel(botCapListEl, cap.byBlack, cap.blackAdv);
    } else {
      renderCapturedPanel(youCapListEl, cap.byBlack, cap.blackAdv);
      renderCapturedPanel(botCapListEl, cap.byWhite, cap.whiteAdv);
    }
  }

  function spawnConfetti() {
    if (!goConfetti) return;
    goConfetti.innerHTML = "";
    const colors = ["#5e9e73", "#eab308", "#f5ebd6", "#3b82f6", "#ef4444", "#c99b3b"];
    for (let i = 0; i < 24; i++) {
      const piece = document.createElement("span");
      piece.className = "confetti-piece";
      piece.style.left = `${(i * 4.2 + Math.random() * 4) % 98}%`;
      piece.style.background = colors[i % colors.length];
      piece.style.animationDelay = `${(Math.random() * 0.6).toFixed(2)}s`;
      piece.style.animationDuration = `${(1.8 + Math.random() * 1.1).toFixed(2)}s`;
      goConfetti.appendChild(piece);
    }
  }

  function showModal(out) {
    if (!modalEl || modalShown) return;
    modalShown = true;
    const isDraw = out.result === "1/2-1/2";
    const iWon = (out.result === "1-0" && playerColor === "w") || (out.result === "0-1" && playerColor === "b");

    let cls = "draw", title = "Draw!", icon = "🤝";
    if (!isDraw) {
      if (iWon) {
        cls = "win";
        title = "Victory!";
        icon = "🏆";
        ChessSound.win();
        spawnConfetti();
      } else {
        cls = "loss";
        title = "Defeat";
        icon = "♟";
        if (goConfetti) goConfetti.innerHTML = "";
        ChessSound.loss();
      }
    } else {
      if (goConfetti) goConfetti.innerHTML = "";
      ChessSound.draw();
    }
    goCard.className = `game-over-card ${cls}`;
    goIcon.textContent = icon;
    goTitle.className = `go-result-title ${cls}`;
    goTitle.textContent = title;
    const reasonLabel = out.reason === "timeout" ? "Time expired" : out.reason;
    goReason.textContent = `by ${reasonLabel} (${out.result})`;
    modalEl.classList.add("show");
  }

  function sync(opts = {}) {
    const out = getOutcome();
    const checkSq = game.checkSquare();
    if (!opts.statusOnly) {
      board.setState({
        fen: game.fen(),
        legalMoves: out.over ? {} : game.legalMovesMap(),
        lastMove,
        checkSquare: checkSq,
        canMoveColor: (!out.over && !thinking && game.turn === playerColor) ? playerColor : null,
      });
    } else {
      board.canMoveColor = (!out.over && !thinking && game.turn === playerColor) ? playerColor : null;
    }
    renderMoves();

    // Captures & material advantage
    const cap = computeCaptures();
    if (playerColor === "w") {
      renderCaptureStrip(youCapEl, cap.byWhite, cap.whiteAdv);
      renderCaptureStrip(botCapEl, cap.byBlack, cap.blackAdv);
    } else {
      renderCaptureStrip(youCapEl, cap.byBlack, cap.blackAdv);
      renderCaptureStrip(botCapEl, cap.byWhite, cap.whiteAdv);
    }

    if (botMetaEl) botMetaEl.textContent = LEVEL_NAMES[difficulty] || "Tactical AI";
    if (botBar) botBar.classList.toggle("active-turn", !out.over && game.turn !== playerColor);
    if (youBar) youBar.classList.toggle("active-turn", !out.over && game.turn === playerColor);

    if (turnPill && turnText) {
      if (out.over) {
        turnPill.className = "turn-pill finished";
        turnText.textContent = `Game Over • ${out.result}`;
      } else {
        const isYou = game.turn === playerColor;
        const turnName = game.turn === "w" ? "White" : "Black";
        turnPill.className = `turn-pill ${game.turn === "w" ? "white" : "black"}${isYou ? " is-you" : ""}`;
        turnText.textContent = isYou ? `Your Turn (${turnName})` : `Bot's Turn (${turnName})`;
      }
    }

    if (checkBanner) {
      let nextCls = "check-alert-banner";
      let nextTxt = "";
      if (out.over) {
        nextCls = "check-alert-banner show game-over";
        nextTxt = out.result === "1/2-1/2"
          ? `½ Draw — ${out.reason}`
          : (out.reason === "checkmate" ? "♛ CHECKMATE!" : `Game Over (${out.reason})`);
      } else if (checkSq) {
        nextCls = "check-alert-banner show in-check";
        nextTxt = game.turn === playerColor
          ? "⚠ CHECK! Protect your King!"
          : "⚠ CHECK! Bot King is under attack!";
      }
      if (checkBanner.className !== nextCls) checkBanner.className = nextCls;
      if (checkBanner.textContent !== nextTxt) checkBanner.textContent = nextTxt;
    }

    if (out.over) {
      if (out.result === "1/2-1/2") statusEl.textContent = `Draw by ${out.reason}!`;
      else {
        const iWon = (out.result === "1-0" && playerColor === "w") || (out.result === "0-1" && playerColor === "b");
        statusEl.textContent = iWon ? `You Won! (${out.reason}) 🏆` : `Bot Won (${out.reason})`;
      }
      showModal(out);
    } else if (thinking) {
      statusEl.textContent = "Bot is thinking…";
    } else {
      statusEl.textContent = game.turn === playerColor ? "Your turn!" : "Bot's turn…";
    }
    updateClocks();
  }

  function playSound(info) {
    if (info.is_checkmate || info.is_check) ChessSound.check();
    else if (info.is_castle) ChessSound.castle();
    else if (info.is_capture) ChessSound.capture();
    else ChessSound.move();
  }

  function botTurn() {
    if (getOutcome().over) return;
    thinking = true;
    sync({ statusOnly: true });
    setTimeout(() => {
      if (getOutcome().over) {
        thinking = false;
        sync();
        return;
      }
      const mv = game.bestMove(difficulty);
      if (mv) {
        const bRes = game.move(mv.from, mv.to, "q");
        if (bRes) {
          moves.push(bRes.san);
          lastMove = { from: mv.from, to: mv.to };
          playSound(bRes);
        }
      }
      thinking = false;
      sync();
    }, 340);
  }

  function onPlayerMove(from, to, promo) {
    if (getOutcome().over || thinking) return;
    const res = game.move(from, to, promo);
    if (!res) return;
    moves.push(res.san);
    lastMove = { from, to };
    playSound(res);
    if (!getOutcome().over) {
      thinking = true;
      sync(); // renders player move ONCE (smooth slide animation, zero blink!)
      setTimeout(() => {
        if (getOutcome().over) {
          thinking = false;
          sync({ statusOnly: true });
          return;
        }
        const mv = game.bestMove(difficulty);
        if (mv) {
          const bRes = game.move(mv.from, mv.to, "q");
          if (bRes) {
            moves.push(bRes.san);
            lastMove = { from: mv.from, to: mv.to };
            playSound(bRes);
          }
        }
        thinking = false;
        sync(); // renders bot move ONCE (smooth slide animation, zero blink!)
      }, 340);
    } else {
      sync();
    }
  }

  function restart() {
    game = new ChessLite();
    moves = [];
    lastMove = null;
    thinking = false;
    forcedResult = null;
    modalShown = false;
    whiteTime = timeLimit;
    blackTime = timeLimit;
    if (modalEl) modalEl.classList.remove("show");
    board.setOrientation(playerColor);
    ChessSound.start();
    sync();
    if (playerColor === "b") botTurn();
  }

  document.querySelectorAll("[data-bot-level]").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("[data-bot-level]").forEach((b) => b.classList.remove("selected"));
      btn.classList.add("selected");
      difficulty = parseInt(btn.dataset.botLevel, 10);
      restart();
    });
  });

  document.querySelectorAll("[data-bot-color]").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("[data-bot-color]").forEach((b) => b.classList.remove("selected"));
      btn.classList.add("selected");
      playerColor = btn.dataset.botColor;
      restart();
    });
  });

  document.querySelectorAll("[data-bot-time]").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("[data-bot-time]").forEach((b) => b.classList.remove("selected"));
      btn.classList.add("selected");
      timeLimit = parseInt(btn.dataset.botTime, 10) || 0;
      restart();
    });
  });

  document.getElementById("trainRestartBtn")?.addEventListener("click", restart);
  document.getElementById("trainFlipBtn")?.addEventListener("click", () => board.flip());
  document.getElementById("trainModalRematch")?.addEventListener("click", restart);
  document.getElementById("trainModalReview")?.addEventListener("click", () => modalEl?.classList.remove("show"));

  startClockLoop();
  sync();
})();
