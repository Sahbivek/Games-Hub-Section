// Real-time zero-delay WebSocket client for ChessArena online matches.
(function () {
  const cfg = window.GAME_CONFIG;
  if (!cfg) return;

  const board = new ChessBoardUI(document.getElementById("chessBoardContainer"), {
    orientation: cfg.viewerColor === "b" ? "b" : "w",
    interactive: !cfg.isSpectator,
    onMove: handlePlayerMove,
  });

  let ws = null;
  let state = null;
  let pingTimer = null;
  let clockTimer = null;
  let lastClockTick = performance.now();
  let viewPly = null; // null means live position
  let historyFens = [];
  let gameOverShown = false;
  let reconnectAttempts = 0;
  let timeoutClaimSentAt = 0;

  const els = {
    latency: document.getElementById("latencyPill"),
    waitingBanner: document.getElementById("waitingBanner"),
    topName: document.getElementById("topPlayerName"),
    topFlag: document.getElementById("topPlayerFlag"),
    topRating: document.getElementById("topPlayerRating"),
    topAvatar: document.getElementById("topPlayerAvatar"),
    topClock: document.getElementById("topClock"),
    topCaptures: document.getElementById("topCaptures"),
    topBar: document.getElementById("topPlayerBar"),
    botName: document.getElementById("botPlayerName"),
    botFlag: document.getElementById("botPlayerFlag"),
    botRating: document.getElementById("botPlayerRating"),
    botAvatar: document.getElementById("botPlayerAvatar"),
    botClock: document.getElementById("botClock"),
    botCaptures: document.getElementById("botCaptures"),
    botBar: document.getElementById("botPlayerBar"),
    movesTable: document.getElementById("movesTableBody"),
    movesScroll: document.getElementById("movesScroll"),
    chatMessages: document.getElementById("chatMessages"),
    chatForm: document.getElementById("chatForm"),
    chatInput: document.getElementById("chatInput"),
    drawBanner: document.getElementById("drawBanner"),
    drawBannerText: document.getElementById("drawBannerText"),
    gameOverModal: document.getElementById("gameOverModal"),
    goCard: document.getElementById("goCard"),
    goTitle: document.getElementById("goTitle"),
    goReason: document.getElementById("goReason"),
    goPlayers: document.getElementById("goPlayers"),
    goBadgeIcon: document.getElementById("goBadgeIcon"),
    goConfetti: document.getElementById("goConfetti"),
    turnPill: document.getElementById("turnIndicatorPill"),
    turnText: document.getElementById("turnIndicatorText"),
    checkBanner: document.getElementById("checkAlertBanner"),
    rematchBtn: document.getElementById("rematchBtn"),
    statusText: document.getElementById("gameStatusText"),
    muteBtn: document.getElementById("muteBtn"),
    resignBtn: document.getElementById("resignBtn"),
    drawBtn: document.getElementById("drawBtn"),
  };

  function safeUrl(raw, fallback) {
    const val = String(raw || "");
    if (val.startsWith("https://") || val.startsWith("/")) return val;
    return fallback;
  }

  function flagHtml(player, size = "sm") {
    if (!player || !player.country) return "";
    const rawCode = String(player.country).toLowerCase();
    if (!/^[a-z]{2}$/.test(rawCode)) return "";
    const c = escapeHtml(rawCode.toUpperCase());
    const name = escapeHtml(player.country_name || c);
    const url = escapeHtml(safeUrl(player.country_flag_url, `https://flagcdn.com/24x18/${rawCode}.png`));
    return `<span class="flag-wrap flag-${size}" title="${name}">
      <img src="${url}" alt="${c}" width="20" height="14" onerror="this.style.display='none';this.nextElementSibling.style.display='inline-flex';" />
      <span class="flag-fallback flag-${size}" style="display:none;">${c}</span>
    </span>`;
  }

  function formatClock(sec) {
    if (!state || state.time_control_seconds === 0) return "∞";
    const s = Math.max(0, Number(sec) || 0);
    if (s < 10 && s > 0) {
      const whole = Math.floor(s);
      const tenths = Math.floor((s - whole) * 10);
      return `0:0${whole}.${tenths}`;
    }
    const total = Math.ceil(s);
    const m = Math.floor(total / 60);
    const r = total % 60;
    const h = Math.floor(m / 60);
    if (h > 0) return `${h}:${String(m % 60).padStart(2, "0")}:${String(r).padStart(2, "0")}`;
    return `${m}:${String(r).padStart(2, "0")}`;
  }

  function parseLastMove(uci) {
    if (!uci || uci.length < 4) return null;
    return { from: uci.slice(0, 2), to: uci.slice(2, 4) };
  }

  function renderCaptures(el, list, adv) {
    if (!el) return;
    let html = (list || []).map((ch) => window.CHESS_PIECES.fromFenChar(ch)).join("");
    if (adv > 0) html += `<span class="mat-adv">+${adv}</span>`;
    el.innerHTML = html;
  }

  function renderPlayerBars() {
    if (!state) return;
    const flipped = board.orientation === "b";
    const topP = flipped ? state.white : state.black;
    const botP = flipped ? state.black : state.white;
    const topColor = flipped ? "w" : "b";
    const botColor = flipped ? "b" : "w";

    function fill(prefix, p, color) {
      const nameEl = els[prefix + "Name"];
      const flagEl = els[prefix + "Flag"];
      const ratEl = els[prefix + "Rating"];
      const avEl = els[prefix + "Avatar"];
      const barEl = els[prefix + "Bar"];
      const capEl = els[prefix + "Captures"];

      if (p) {
        nameEl.textContent = p.username;
        flagEl.innerHTML = flagHtml(p, "sm");
        ratEl.textContent = `(${p.rating}) • ${p.country_name} • ${p.wins}W/${p.losses}L`;
        avEl.textContent = p.initials;
        avEl.style.background = p.avatar_color;
      } else {
        nameEl.textContent = "Waiting for opponent...";
        flagEl.innerHTML = "";
        ratEl.textContent = "Share room code or invite link";
        avEl.textContent = "?";
        avEl.style.background = "#444";
      }

      barEl.classList.toggle("active-turn", state.status === "active" && state.turn === color);
      const cap = state.captured || {};
      if (color === "w") {
        renderCaptures(capEl, cap.captured_by_white, cap.white_adv);
      } else {
        renderCaptures(capEl, cap.captured_by_black, cap.black_adv);
      }
    }

    fill("top", topP, topColor);
    fill("bot", botP, botColor);
    updateClockDisplay();
  }

  function updateClockDisplay() {
    if (!state) return;
    const flipped = board.orientation === "b";
    const topVal = flipped ? state.white_time_left : state.black_time_left;
    const botVal = flipped ? state.black_time_left : state.white_time_left;
    const topColor = flipped ? "w" : "b";
    const botColor = flipped ? "b" : "w";

    els.topClock.textContent = formatClock(topVal);
    els.botClock.textContent = formatClock(botVal);

    const running = state.status === "active" && state.time_control_seconds > 0 && state.move_count > 0;
    els.topClock.classList.toggle("active", running && state.turn === topColor);
    els.botClock.classList.toggle("active", running && state.turn === botColor);
    els.topClock.classList.toggle("low-time", running && topVal < 15 && topVal > 0 && state.turn === topColor);
    els.botClock.classList.toggle("low-time", running && botVal < 15 && botVal > 0 && state.turn === botColor);
  }

  function startClockLoop() {
    if (clockTimer) clearInterval(clockTimer);
    lastClockTick = performance.now();
    clockTimer = setInterval(() => {
      if (!state || state.status !== "active" || state.time_control_seconds === 0 || state.move_count === 0) {
        lastClockTick = performance.now();
        return;
      }
      const now = performance.now();
      const dt = (now - lastClockTick) / 1000;
      lastClockTick = now;
      if (state.turn === "w") {
        state.white_time_left = Math.max(0, state.white_time_left - dt);
        if (state.white_time_left <= 0 && Date.now() - timeoutClaimSentAt > 2000) {
          timeoutClaimSentAt = Date.now();
          sendJson({ action: "claim_timeout" });
        }
      } else {
        state.black_time_left = Math.max(0, state.black_time_left - dt);
        if (state.black_time_left <= 0 && Date.now() - timeoutClaimSentAt > 2000) {
          timeoutClaimSentAt = Date.now();
          sendJson({ action: "claim_timeout" });
        }
      }
      updateClockDisplay();
    }, 100);
  }

  function renderMoves() {
    if (!state) return;
    const moves = state.moves_san || [];
    let html = "";
    for (let i = 0; i < moves.length; i += 2) {
      const num = Math.floor(i / 2) + 1;
      const wIdx = i + 1;
      const bIdx = i + 2;
      const activeW = (viewPly === wIdx || (viewPly === null && wIdx === moves.length)) ? "current" : "";
      const activeB = (viewPly === bIdx || (viewPly === null && bIdx === moves.length)) ? "current" : "";
      html += `<tr>
        <td class="move-num">${num}.</td>
        <td class="move-cell ${activeW}" data-ply="${wIdx}">${escapeHtml(moves[i] || "")}</td>
        <td class="move-cell ${activeB}" data-ply="${bIdx}">${escapeHtml(moves[i + 1] || "")}</td>
      </tr>`;
    }
    els.movesTable.innerHTML = html || `<tr><td colspan="3" style="text-align:center;color:#8b8984;padding:18px;">No moves yet — make the first move!</td></tr>`;
    els.movesTable.querySelectorAll("[data-ply]").forEach((td) => {
      td.addEventListener("click", () => {
        const p = parseInt(td.dataset.ply, 10);
        if (p === moves.length) viewPly = null;
        else viewPly = p;
        syncBoardFromState();
        renderMoves();
      });
    });
    if (viewPly === null && els.movesScroll) {
      els.movesScroll.scrollTop = els.movesScroll.scrollHeight;
    }
  }

  function renderChat(messages) {
    if (!els.chatMessages) return;
    els.chatMessages.innerHTML = "";
    (messages || []).forEach(appendChat);
  }

  function appendChat(m) {
    if (!els.chatMessages) return;
    const div = document.createElement("div");
    div.className = "chat-msg" + (m.is_system ? " system" : "");
    if (m.is_system) {
      div.textContent = m.text;
    } else {
      div.innerHTML = `<span class="chat-sender">${escapeHtml(m.sender)}</span><span>${escapeHtml(m.text)}</span>`;
    }
    els.chatMessages.appendChild(div);
    els.chatMessages.scrollTop = els.chatMessages.scrollHeight;
  }

  function escapeHtml(s) {
    return String(s || "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }

  function canPlayerMoveNow() {
    if (!state || state.status !== "active" || viewPly !== null) return null;
    if (!state.viewer_color) return null;
    if (state.viewer_color === state.turn) return state.viewer_color;
    return null;
  }

  function buildHistoryFens(movesUci) {
    if (typeof ChessLite === "undefined") return [];
    const sim = new ChessLite();
    const out = [{ fen: sim.fen(), lastMove: null, checkSquare: sim.checkSquare() }];
    for (const uci of movesUci || []) {
      const from = uci.slice(0, 2);
      const to = uci.slice(2, 4);
      const promo = uci.length > 4 ? uci[4] : "q";
      const ok = sim.move(from, to, promo);
      if (!ok) break;
      out.push({ fen: sim.fen(), lastMove: { from, to }, checkSquare: sim.checkSquare() });
    }
    return out;
  }

  function syncBoardFromState() {
    if (!state) return;
    if (viewPly !== null && historyFens[viewPly]) {
      const snap = historyFens[viewPly];
      board.setState({
        fen: snap.fen,
        legalMoves: {},
        lastMove: snap.lastMove,
        checkSquare: snap.checkSquare,
        canMoveColor: null,
      });
      return;
    }
    board.setState({
      fen: state.fen,
      legalMoves: state.legal_moves,
      lastMove: parseLastMove(state.last_move_uci),
      checkSquare: state.check_square,
      canMoveColor: canPlayerMoveNow(),
    });
  }

  function updateStatusAndControls() {
    if (!state) return;
    const isWaiting = state.status === "waiting";
    const isActive = state.status === "active";
    const isFinished = state.status === "finished";
    const isPlayer = !!state.viewer_color;

    if (els.waitingBanner) {
      els.waitingBanner.style.display = isWaiting ? "block" : "none";
    }
    if (els.statusText) {
      if (isWaiting) els.statusText.textContent = "Waiting for opponent…";
      else if (isActive) {
        const turnName = state.turn === "w" ? "White" : "Black";
        els.statusText.textContent = (state.viewer_color && state.viewer_color === state.turn)
          ? `Your turn (${turnName})`
          : `${turnName} to move`;
      } else {
        els.statusText.textContent = `Finished • ${state.result}`;
      }
    }

    // Prominent Turn Indicator Pill
    if (els.turnPill && els.turnText) {
      if (isWaiting) {
        els.turnPill.className = "turn-pill waiting";
        els.turnText.textContent = "Waiting for Opponent…";
      } else if (isActive) {
        const isMyTurn = !!(state.viewer_color && state.viewer_color === state.turn);
        const turnName = state.turn === "w" ? "White" : "Black";
        els.turnPill.className = `turn-pill ${state.turn === "w" ? "white" : "black"}${isMyTurn ? " is-you" : ""}`;
        els.turnText.textContent = isMyTurn ? `Your Turn (${turnName})` : `${turnName}'s Turn`;
      } else {
        els.turnPill.className = "turn-pill finished";
        els.turnText.textContent = `Game Over • ${state.result}`;
      }
    }

    // Prominent Check / Checkmate / Draw Alert Banner (update only on change to prevent flicker)
    if (els.checkBanner) {
      let nextCls = "check-alert-banner";
      let nextTxt = "";
      if (isFinished) {
        nextCls = "check-alert-banner show game-over";
        nextTxt = state.result === "1/2-1/2"
          ? `½ Draw — ${state.reason_label || state.result_reason}`
          : `♛ ${state.reason_label === "Checkmate" ? "CHECKMATE!" : (state.reason_label || "Game Over")} ${state.winner_username ? `• ${state.winner_username} Won` : ""}`;
      } else if (state.check_square) {
        const checkedMyKing = !!(state.viewer_color && state.viewer_color === state.turn);
        nextCls = "check-alert-banner show in-check";
        nextTxt = checkedMyKing
          ? "⚠ CHECK! Protect your King!"
          : `⚠ ${state.turn === "w" ? "White" : "Black"} King is in CHECK!`;
      }
      if (els.checkBanner.className !== nextCls) els.checkBanner.className = nextCls;
      if (els.checkBanner.textContent !== nextTxt) els.checkBanner.textContent = nextTxt;
    }

    if (els.resignBtn) els.resignBtn.disabled = !(isActive && isPlayer);
    if (els.drawBtn) els.drawBtn.disabled = !(isActive && isPlayer);

    // Draw offer banner
    if (els.drawBanner) {
      const offerBy = state.draw_offer_by_id;
      if (isActive && offerBy && isPlayer && offerBy !== cfg.currentUserId) {
        els.drawBanner.classList.add("show");
        els.drawBannerText.textContent = "Opponent offered a draw";
      } else {
        els.drawBanner.classList.remove("show");
      }
    }

    if (isFinished && !gameOverShown) {
      showGameOverModal();
    }
    if (isFinished && state.rematch_offer_by_id && els.rematchBtn) {
      if (state.rematch_offer_by_id === cfg.currentUserId) {
        els.rematchBtn.textContent = "Waiting for opponent...";
        els.rematchBtn.disabled = true;
      } else {
        els.rematchBtn.textContent = "Accept Rematch!";
        els.rematchBtn.disabled = false;
      }
    }
  }

  function showGameOverModal() {
    if (!state || !els.gameOverModal) return;
    gameOverShown = true;
    const isPlayer = !!state.viewer_color;
    const isDraw = state.result === "1/2-1/2";
    const iWon = isPlayer && state.winner_id && state.winner_id === cfg.currentUserId;

    let cls = "draw";
    let title = "Game Drawn";
    let icon = "🤝";
    if (isDraw) {
      cls = "draw";
      title = "Draw!";
      icon = "🤝";
      ChessSound.draw();
    } else if (isPlayer) {
      if (iWon) {
        cls = "win";
        title = "Victory!";
        icon = "🏆";
        ChessSound.win();
      } else {
        cls = "loss";
        title = "Defeat";
        icon = "♟";
        ChessSound.loss();
      }
    } else {
      cls = "win";
      title = `${state.winner_username || "Winner"} Won!`;
      icon = "👑";
      ChessSound.draw();
    }

    els.goCard.className = `game-over-card ${cls}`;
    if (els.goBadgeIcon) els.goBadgeIcon.textContent = icon;
    els.goTitle.className = `go-result-title ${cls}`;
    els.goTitle.textContent = title;
    els.goReason.textContent = `by ${state.reason_label || state.result_reason} (${state.result})`;

    if (els.goConfetti) {
      els.goConfetti.innerHTML = "";
      if (cls === "win") {
        const colors = ["#5e9e73", "#eab308", "#f5ebd6", "#3b82f6", "#ef4444", "#c99b3b"];
        for (let i = 0; i < 24; i++) {
          const piece = document.createElement("span");
          piece.className = "confetti-piece";
          piece.style.left = `${(i * 4.2 + Math.random() * 4) % 98}%`;
          piece.style.background = colors[i % colors.length];
          piece.style.animationDelay = `${(Math.random() * 0.6).toFixed(2)}s`;
          piece.style.animationDuration = `${(1.8 + Math.random() * 1.1).toFixed(2)}s`;
          els.goConfetti.appendChild(piece);
        }
      }
    }

    const w = state.white;
    const b = state.black;
    const fmtDelta = (d) => (d > 0 ? `<span class="delta-pos">+${d}</span>` : d < 0 ? `<span class="delta-neg">${d}</span>` : `<span class="delta-zero">0</span>`);
    els.goPlayers.innerHTML = `
      <div class="go-player">
        <div class="avatar" style="background:${w ? escapeHtml(w.avatar_color) : '#555'}">${w ? escapeHtml(w.initials) : '?'}</div>
        <div style="font-weight:800;font-size:14px;">${w ? escapeHtml(w.username) : '?'} ${flagHtml(w, 'sm')}</div>
        <div style="font-size:12px;color:#b0aea9;">${w ? escapeHtml(w.rating) : ''} ${fmtDelta(state.white_rating_change)}</div>
      </div>
      <div class="go-vs">VS</div>
      <div class="go-player">
        <div class="avatar" style="background:${b ? escapeHtml(b.avatar_color) : '#555'}">${b ? escapeHtml(b.initials) : '?'}</div>
        <div style="font-weight:800;font-size:14px;">${b ? escapeHtml(b.username) : '?'} ${flagHtml(b, 'sm')}</div>
        <div style="font-size:12px;color:#b0aea9;">${b ? escapeHtml(b.rating) : ''} ${fmtDelta(state.black_rating_change)}</div>
      </div>
    `;
    if (els.rematchBtn) {
      els.rematchBtn.style.display = isPlayer ? "inline-flex" : "none";
    }
    els.gameOverModal.classList.add("show");
  }

  function applyState(newState, eventType, meta) {
    const prevStatus = state ? state.status : null;
    state = newState;
    lastClockTick = performance.now();
    historyFens = buildHistoryFens(state.moves_uci);

    if (prevStatus === "waiting" && state.status === "active") {
      ChessSound.start();
    }

    if (eventType === "move_made" && meta) {
      viewPly = null;
      if (meta.is_checkmate) ChessSound.check();
      else if (meta.is_check) ChessSound.check();
      else if (meta.is_castle) ChessSound.castle();
      else if (meta.is_capture) ChessSound.capture();
      else ChessSound.move();
    }

    renderPlayerBars();
    syncBoardFromState();
    renderMoves();
    renderChat(state.chat);
    updateStatusAndControls();
  }

  function handlePlayerMove(from, to, promotion) {
    if (!state || state.status !== "active") return;
    // Instant send over WebSocket — zero HTTP overhead!
    sendJson({ action: "move", from, to, promotion });
  }

  function sendJson(payload) {
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify(payload));
    }
  }

  function connect() {
    const proto = window.location.protocol === "https:" ? "wss" : "ws";
    const url = `${proto}://${window.location.host}/ws/game/${cfg.code}/`;
    ws = new WebSocket(url);

    ws.onopen = () => {
      reconnectAttempts = 0;
      els.latency.classList.remove("offline");
      els.latency.textContent = "● Live";
      sendJson({ action: "ping", client_ts: Date.now() });
      if (pingTimer) clearInterval(pingTimer);
      pingTimer = setInterval(() => sendJson({ action: "ping", client_ts: Date.now() }), 5000);
    };

    ws.onmessage = (e) => {
      let data;
      try { data = JSON.parse(e.data); } catch { return; }

      if (data.type === "pong") {
        const rtt = Math.max(1, Date.now() - (data.client_ts || Date.now()));
        els.latency.classList.remove("offline");
        els.latency.textContent = `● ${rtt} ms`;
        return;
      }

      if (data.type === "game_state" || data.type === "player_joined" || data.type === "move_made" || data.type === "game_over" || data.type === "draw_offered" || data.type === "draw_declined" || data.type === "rematch_offered") {
        if (data.state) applyState(data.state, data.type, data.meta);
        return;
      }

      if (data.type === "move_rejected") {
        ChessSound.error();
        if (data.state) applyState(data.state, "sync", null);
        return;
      }

      if (data.type === "chat_message" && data.message) {
        appendChat(data.message);
        return;
      }

      if (data.type === "rematch_created" && data.url) {
        window.location.href = data.url;
        return;
      }
    };

    ws.onclose = () => {
      els.latency.classList.add("offline");
      els.latency.textContent = "● Reconnecting...";
      const delay = Math.min(4000, 500 * Math.pow(1.6, reconnectAttempts++));
      setTimeout(connect, delay);
    };
  }

  // Controls
  document.getElementById("flipBtn")?.addEventListener("click", () => {
    board.flip();
    renderPlayerBars();
  });

  // Move review navigation
  document.getElementById("navFirst")?.addEventListener("click", () => {
    if (!state || !state.moves_uci.length) return;
    viewPly = 0;
    syncBoardFromState();
    renderMoves();
  });
  document.getElementById("navPrev")?.addEventListener("click", () => {
    if (!state || !state.moves_uci.length) return;
    if (viewPly === null) viewPly = Math.max(0, state.moves_uci.length - 1);
    else viewPly = Math.max(0, viewPly - 1);
    syncBoardFromState();
    renderMoves();
  });
  document.getElementById("navNext")?.addEventListener("click", () => {
    if (!state || !state.moves_uci.length || viewPly === null) return;
    if (viewPly + 1 >= state.moves_uci.length) viewPly = null;
    else viewPly += 1;
    syncBoardFromState();
    renderMoves();
  });
  document.getElementById("navLast")?.addEventListener("click", () => {
    viewPly = null;
    syncBoardFromState();
    renderMoves();
  });

  els.muteBtn?.addEventListener("click", () => {
    const m = ChessSound.toggleMute();
    els.muteBtn.textContent = m ? "🔇" : "🔊";
  });
  if (els.muteBtn) els.muteBtn.textContent = ChessSound.isMuted() ? "🔇" : "🔊";

  els.resignBtn?.addEventListener("click", () => {
    if (confirm("Are you sure you want to resign this game?")) {
      sendJson({ action: "resign" });
    }
  });

  els.drawBtn?.addEventListener("click", () => {
    sendJson({ action: "offer_draw" });
  });

  document.getElementById("acceptDrawBtn")?.addEventListener("click", () => sendJson({ action: "accept_draw" }));
  document.getElementById("declineDrawBtn")?.addEventListener("click", () => sendJson({ action: "decline_draw" }));
  els.rematchBtn?.addEventListener("click", () => sendJson({ action: "rematch_offer" }));
  document.getElementById("closeModalBtn")?.addEventListener("click", () => els.gameOverModal.classList.remove("show"));

  // Copy link/code helpers
  document.getElementById("copyLinkBtn")?.addEventListener("click", function () {
    navigator.clipboard?.writeText(cfg.inviteUrl);
    this.textContent = "Copied!";
    setTimeout(() => (this.textContent = "Copy Link"), 1600);
  });

  // Tabs
  document.querySelectorAll(".panel-tab").forEach((tab) => {
    tab.addEventListener("click", () => {
      document.querySelectorAll(".panel-tab").forEach((t) => t.classList.remove("active"));
      tab.classList.add("active");
      const target = tab.dataset.tab;
      document.getElementById("movesPane").classList.toggle("active", target === "moves");
      document.getElementById("chatPane").classList.toggle("active", target === "chat");
    });
  });

  // Chat send
  els.chatForm?.addEventListener("submit", (e) => {
    e.preventDefault();
    const txt = els.chatInput.value.trim();
    if (!txt) return;
    sendJson({ action: "chat", text: txt });
    els.chatInput.value = "";
  });

  document.querySelectorAll("[data-quick-chat]").forEach((btn) => {
    btn.addEventListener("click", () => sendJson({ action: "chat", text: btn.dataset.quickChat }));
  });

  startClockLoop();
  connect();
})();
