// Play vs AI Bot page logic (instant offline play with Easy/Medium/Hard bots).
(function () {
  const el = document.getElementById("trainBoard");
  if (!el) return;

  let game = new ChessLite();
  let playerColor = "w";
  let difficulty = 1; // 0 = Easy, 1 = Medium, 2 = Hard
  let moves = [];
  let lastMove = null;
  let thinking = false;

  const statusEl = document.getElementById("trainStatus");
  const movesEl = document.getElementById("trainMoves");

  const board = new ChessBoardUI(el, {
    orientation: "w",
    onMove: onPlayerMove,
  });

  function renderMoves() {
    let html = "";
    for (let i = 0; i < moves.length; i += 2) {
      html += `<tr><td class="move-num">${Math.floor(i / 2) + 1}.</td><td class="move-cell">${moves[i] || ""}</td><td class="move-cell">${moves[i + 1] || ""}</td></tr>`;
    }
    movesEl.innerHTML = html || `<tr><td colspan="3" style="text-align:center;color:#8b8984;padding:16px;">Make your first move!</td></tr>`;
  }

  function sync() {
    const st = game.status();
    board.setState({
      fen: game.fen(),
      legalMoves: st.over ? {} : game.legalMovesMap(),
      lastMove,
      checkSquare: game.checkSquare(),
      canMoveColor: (!st.over && !thinking && game.turn === playerColor) ? playerColor : null,
    });
    renderMoves();

    if (st.over) {
      if (st.result === "1/2-1/2") {
        statusEl.textContent = `Draw by ${st.reason}!`;
        ChessSound.draw();
      } else {
        const iWon = (st.result === "1-0" && playerColor === "w") || (st.result === "0-1" && playerColor === "b");
        statusEl.textContent = iWon ? `You Won! (${st.reason}) 🏆` : `Bot Won (${st.reason})`;
        if (iWon) ChessSound.win();
        else ChessSound.loss();
      }
    } else if (thinking) {
      statusEl.textContent = "Bot is thinking...";
    } else {
      statusEl.textContent = game.turn === playerColor ? "Your turn!" : "Bot's turn...";
    }
  }

  function playSound(info) {
    if (info.is_checkmate || info.is_check) ChessSound.check();
    else if (info.is_castle) ChessSound.castle();
    else if (info.is_capture) ChessSound.capture();
    else ChessSound.move();
  }

  function onPlayerMove(from, to, promo) {
    const res = game.move(from, to, promo);
    if (!res) return;
    moves.push(res.san);
    lastMove = { from, to };
    playSound(res);
    sync();

    if (!game.status().over) {
      thinking = true;
      sync();
      setTimeout(() => {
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
      }, 280);
    }
  }

  function restart() {
    game = new ChessLite();
    moves = [];
    lastMove = null;
    thinking = false;
    board.setOrientation(playerColor);
    ChessSound.start();
    sync();
    if (playerColor === "b") {
      thinking = true;
      sync();
      setTimeout(() => {
        const mv = game.bestMove(difficulty);
        if (mv) {
          const bRes = game.move(mv.from, mv.to, "q");
          moves.push(bRes.san);
          lastMove = { from: mv.from, to: mv.to };
          playSound(bRes);
        }
        thinking = false;
        sync();
      }, 300);
    }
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

  document.getElementById("trainRestartBtn")?.addEventListener("click", restart);
  document.getElementById("trainFlipBtn")?.addEventListener("click", () => board.flip());

  sync();
})();
