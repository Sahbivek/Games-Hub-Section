// Interactive tactical puzzle solver.
(function () {
  const el = document.getElementById("puzzleBoard");
  if (!el || !window.PUZZLES_DATA) return;

  const puzzles = window.PUZZLES_DATA;
  let idx = 0;
  let solvedCount = 0;
  let streak = 0;
  let game = null;
  let lastMove = null;
  let currentSolved = false;

  const titleEl = document.getElementById("puzzleTitle");
  const metaEl = document.getElementById("puzzleMeta");
  const feedbackEl = document.getElementById("puzzleFeedback");
  const hintTextEl = document.getElementById("puzzleHintText");
  const solvedEl = document.getElementById("puzzleSolvedCount");
  const streakEl = document.getElementById("puzzleStreak");

  const board = new ChessBoardUI(el, {
    orientation: "w",
    onMove: handleAttempt,
  });

  function loadPuzzle(i) {
    if (!puzzles.length) return;
    idx = (i + puzzles.length) % puzzles.length;
    const p = puzzles[idx];
    game = new ChessLite(p.fen);
    lastMove = null;
    currentSolved = false;
    titleEl.textContent = p.title;
    metaEl.textContent = `${p.theme} • Rating ${p.rating} • ${p.difficulty}`;
    feedbackEl.className = "alert alert-info";
    feedbackEl.textContent = `${game.turn === "w" ? "White" : "Black"} to move — find the best move!`;
    hintTextEl.style.display = "none";
    hintTextEl.textContent = p.hint || "Look for checks, captures, and threats.";
    board.setOrientation(game.turn);
    board.setState({
      fen: game.fen(),
      legalMoves: game.legalMovesMap(),
      lastMove: null,
      checkSquare: game.checkSquare(),
      canMoveColor: game.turn,
    });
  }

  function handleAttempt(from, to, promo) {
    if (currentSolved) return;
    const p = puzzles[idx];
    const expected = (p.solution_uci || "").trim().split(/\s+/)[0];
    const tried = from + to + (promo || "");

    if (tried === expected || (from + to) === expected.slice(0, 4)) {
      const res = game.move(from, to, promo || expected[4] || "q");
      lastMove = { from, to };
      currentSolved = true;
      solvedCount++;
      streak++;
      solvedEl.textContent = solvedCount;
      streakEl.textContent = streak;
      feedbackEl.className = "alert";
      feedbackEl.textContent = `Correct! ${res ? res.san : ""} — Well played! 🎉`;
      ChessSound.win();
      board.setState({
        fen: game.fen(),
        legalMoves: {},
        lastMove,
        checkSquare: game.checkSquare(),
        canMoveColor: null,
      });
    } else {
      streak = 0;
      streakEl.textContent = streak;
      feedbackEl.className = "alert alert-error";
      feedbackEl.textContent = "Not quite the best move — try again!";
      ChessSound.error();
      board.setState({
        fen: game.fen(),
        legalMoves: game.legalMovesMap(),
        lastMove,
        checkSquare: game.checkSquare(),
        canMoveColor: game.turn,
      });
    }
  }

  document.getElementById("puzzleHintBtn")?.addEventListener("click", () => {
    hintTextEl.style.display = "block";
  });
  document.getElementById("puzzleNextBtn")?.addEventListener("click", () => loadPuzzle(idx + 1));
  document.getElementById("puzzlePrevBtn")?.addEventListener("click", () => loadPuzzle(idx - 1));
  document.getElementById("puzzleRetryBtn")?.addEventListener("click", () => loadPuzzle(idx));

  loadPuzzle(0);
})();
