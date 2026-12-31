/* Real-Time Authenticated WebSocket Client for Online Ludo — Country Logos, Themes & Confetti */
(function () {
  const cfg = window.LUDO_ROOM_CONFIG;
  if (!cfg) return;

  const board = new window.LudoBoardUI(document.getElementById("ludoBoard"), {
    onTokenClick(tokenIndex) {
      sendAction({ action: "move_token", token_index: tokenIndex });
    },
  });

  const diceEl = document.getElementById("ludoDice");
  const rollBtn = document.getElementById("ludoRollBtn");
  const statusText = document.getElementById("ludoStatusText");
  const turnDot = document.getElementById("ludoTurnDot");
  const seatsList = document.getElementById("ludoSeatsList");
  const timerEl = document.getElementById("ludoTurnTimer");
  const chatBox = document.getElementById("ludoChatBox");
  const chatForm = document.getElementById("ludoChatForm");
  const chatInput = document.getElementById("ludoChatInput");
  const forfeitBtn = document.getElementById("ludoForfeitBtn");
  const winnerModal = document.getElementById("ludoWinnerModal");
  const winnerResults = document.getElementById("ludoWinnerResults");
  const winnerHeadline = document.getElementById("ludoWinnerHeadline");
  const wsBadge = document.getElementById("ludoWsBadge");
  const muteBtn = document.getElementById("ludoMuteBtn");

  const COLOR_HEX = { red: "#dc2626", green: "#16a34a", yellow: "#eab308", blue: "#2563eb" };

  let gameState = cfg.initialGame;
  let timerHandle = null;
  let socket = null;
  let modalShown = false;

  function mySeat() {
    if (!gameState || !gameState.seats) return null;
    return gameState.seats.find((s) => s.player_id === cfg.currentUserId) || null;
  }

  function buildCountryBadges() {
    const badges = {};
    if (gameState && gameState.seats) {
      gameState.seats.forEach((s) => {
        badges[s.color] = {
          code: s.country || "UN",
          flag_url: s.country_flag_url || "",
          label: s.username,
        };
      });
    }
    return badges;
  }

  function renderUI(eventInfo = null, settlement = null) {
    if (!gameState) return;
    const seat = mySeat();
    const bs = gameState.board_state || {};
    const isActive = gameState.status === "active";
    const turnColor = isActive && bs.colors ? bs.colors[bs.turn_index] : null;
    const isMyTurn = Boolean(isActive && seat && !seat.forfeited && turnColor === seat.color);
    const canRoll = Boolean(isMyTurn && bs.phase === "roll");

    board.render(
      isActive || gameState.status === "finished" ? bs : null,
      isMyTurn ? seat.color : null,
      buildCountryBadges()
    );

    window.renderLudoDice(diceEl, bs.last_dice || 6);
    diceEl.classList.toggle("can-roll", canRoll);
    diceEl.classList.toggle("disabled", !canRoll);
    if (rollBtn) {
      rollBtn.disabled = !canRoll;
      rollBtn.textContent = canRoll
        ? "Roll Dice Now"
        : isMyTurn && bs.phase === "move"
        ? "Click a Glowing Pawn"
        : gameState.status === "waiting"
        ? "Waiting for Players..."
        : gameState.status === "finished"
        ? "Match Finished"
        : `Waiting for ${turnColor ? turnColor.toUpperCase() : "..."}`;
    }

    if (turnDot) turnDot.style.background = turnColor ? COLOR_HEX[turnColor] : "#9ca3af";
    if (statusText) {
      if (gameState.status === "waiting") {
        const needed = gameState.max_players - (gameState.seats ? gameState.seats.length : 0);
        statusText.textContent = `Waiting for ${needed} more player(s) to join room #${gameState.code}...`;
      } else if (gameState.status === "finished") {
        statusText.textContent = (bs.last_event && bs.last_event.message) || "Match finished!";
      } else if (eventInfo && eventInfo.message) {
        statusText.textContent = eventInfo.message;
      } else if (bs.last_event && bs.last_event.message) {
        statusText.textContent = bs.last_event.message;
      } else {
        statusText.textContent = isMyTurn ? "It's YOUR turn!" : `${turnColor.toUpperCase()}'s turn`;
      }
    }

    if (seatsList && gameState.seats) {
      seatsList.innerHTML = "";
      gameState.seats.forEach((s) => {
        const card = document.createElement("div");
        card.className = "ludo-seat-card" + (isActive && turnColor === s.color ? " active-turn" : "");

        const chip = document.createElement("div");
        chip.className = `seat-color-chip ${s.color}`;
        card.appendChild(chip);

        const info = document.createElement("div");
        info.style.flex = "1";
        info.style.minWidth = "0";

        const nameLine = document.createElement("div");
        nameLine.style.cssText = "display:flex;align-items:center;gap:6px;flex-wrap:wrap;font-weight:800;font-size:13.5px;";
        const nm = document.createElement("span");
        nm.textContent = `${s.username}${s.player_id === cfg.currentUserId ? " (You)" : ""}${s.verified ? " ✓" : ""}`;
        nameLine.appendChild(nm);

        const cl = document.createElement("span");
        cl.className = "country-logo country-logo-sm";
        cl.innerHTML = `<span class="cl-flag"><img src="${s.country_flag_url}" alt="${s.country}" width="18" height="13"></span><span class="cl-code">${s.country}</span>`;
        nameLine.appendChild(cl);
        info.appendChild(nameLine);

        const sub = document.createElement("div");
        sub.style.cssText = "font-size:11.5px;color:var(--text-muted);margin-top:2px;";
        const homeCount = bs.tokens && bs.tokens[s.color] ? bs.tokens[s.color].filter((p) => p === 56).length : 0;
        sub.textContent = `${s.color.toUpperCase()} • ${s.points} pts • Home ${homeCount}/4`;
        info.appendChild(sub);

        card.appendChild(info);

        if (isActive && turnColor === s.color) {
          const badge = document.createElement("span");
          badge.className = "score-pill win";
          badge.textContent = "TURN";
          card.appendChild(badge);
        } else if (s.placement) {
          const badge = document.createElement("span");
          badge.className = "score-pill " + (s.points_delta >= 0 ? "win" : "loss");
          badge.textContent = `#${s.placement} (${s.points_delta >= 0 ? "+" : ""}${s.points_delta})`;
          card.appendChild(badge);
        }
        seatsList.appendChild(card);
      });
    }

    if (forfeitBtn) {
      forfeitBtn.style.display = isActive && seat && !seat.forfeited ? "inline-flex" : "none";
    }

    if (eventInfo && window.LudoSound) {
      if (eventInfo.type === "rolled" || eventInfo.type === "no_moves" || eventInfo.type === "three_sixes") {
        diceEl.classList.remove("rolling");
        void diceEl.offsetWidth;
        diceEl.classList.add("rolling");
        window.LudoSound.dice();
      } else if (eventInfo.type === "capture") window.LudoSound.capture();
      else if (eventInfo.type === "goal") window.LudoSound.goal();
      else if (eventInfo.type === "win" || eventInfo.type === "forfeit_win") {
        window.LudoSound.win();
        window.launchLudoConfetti?.(document.body);
      } else if (eventInfo.type === "move" || eventInfo.type === "exit_yard" || eventInfo.type === "move_extra") {
        window.LudoSound.hop();
      }
    }

    if (timerHandle) clearInterval(timerHandle);
    if (isActive && gameState.turn_deadline && timerEl) {
      const updateTimer = () => {
        const secs = Math.max(0, Math.floor((new Date(gameState.turn_deadline).getTime() - Date.now()) / 1000));
        timerEl.textContent = `⏱ ${secs}s`;
      };
      updateTimer();
      timerHandle = setInterval(updateTimer, 500);
    } else if (timerEl) {
      timerEl.textContent = "";
    }

    if (gameState.status === "finished" && !modalShown) {
      modalShown = true;
      showWinnerModal(settlement);
    }
  }

  function showWinnerModal(settlement) {
    if (!winnerModal || !winnerResults) return;
    const rows = settlement && settlement.length ? settlement : gameState.seats.slice().sort((a, b) => (a.placement || 9) - (b.placement || 9));
    const winner = rows[0];
    if (winnerHeadline && winner) {
      winnerHeadline.textContent =
        winner.player_id === cfg.currentUserId ? "Victory! You Won!" : `${winner.username} Won the Match!`;
    }
    winnerResults.innerHTML = "";
    rows.forEach((r) => {
      const row = document.createElement("div");
      row.style.cssText = "display:flex;justify-content:space-between;align-items:center;padding:10px 12px;border-radius:10px;background:#f8f5ef;margin-bottom:8px;font-weight:700;";
      const left = document.createElement("span");
      left.textContent = `#${r.placement || "-"} ${r.username} (${(r.color || "").toUpperCase()})`;
      const right = document.createElement("span");
      const delta = r.points_delta || 0;
      right.className = "score-pill " + (delta >= 0 ? "win" : "loss");
      right.textContent = `${delta >= 0 ? "+" : ""}${delta} pts`;
      row.appendChild(left);
      row.appendChild(right);
      winnerResults.appendChild(row);
    });
    winnerModal.classList.add("open");
  }

  function appendChat(username, message) {
    if (!chatBox) return;
    const div = document.createElement("div");
    div.className = "ludo-chat-msg";
    const strong = document.createElement("strong");
    strong.textContent = username + ": ";
    const span = document.createElement("span");
    span.textContent = message;
    div.appendChild(strong);
    div.appendChild(span);
    chatBox.appendChild(div);
    chatBox.scrollTop = chatBox.scrollHeight;
  }

  function sendAction(payload) {
    if (socket && socket.readyState === WebSocket.OPEN) {
      socket.send(JSON.stringify(payload));
    }
  }

  function connectWS() {
    const scheme = window.location.protocol === "https:" ? "wss" : "ws";
    const url = `${scheme}://${window.location.host}/ws/ludo/${cfg.roomCode}/`;
    socket = new WebSocket(url);

    socket.onopen = () => {
      if (wsBadge) {
        wsBadge.textContent = "● Live Secure Socket";
        wsBadge.style.color = "#16a34a";
      }
    };
    socket.onmessage = (evt) => {
      try {
        const data = JSON.parse(evt.data);
        if (data.type === "state" || data.type === "update") {
          gameState = data.game;
          renderUI(data.event || null, data.settlement || null);
        } else if (data.type === "chat") {
          appendChat(data.username, data.message);
        } else if (data.type === "error" && statusText) {
          statusText.textContent = "⚠ " + data.message;
        }
      } catch (_) {}
    };
    socket.onclose = () => {
      if (wsBadge) {
        wsBadge.textContent = "○ Reconnecting...";
        wsBadge.style.color = "#d97706";
      }
      setTimeout(connectWS, 2200);
    };
  }

  diceEl?.addEventListener("click", () => {
    if (!diceEl.classList.contains("disabled")) sendAction({ action: "roll_dice" });
  });
  rollBtn?.addEventListener("click", () => sendAction({ action: "roll_dice" }));
  forfeitBtn?.addEventListener("click", () => {
    if (confirm("Forfeit this match? You will receive a -50 point fair-play penalty.")) {
      sendAction({ action: "forfeit" });
    }
  });
  chatForm?.addEventListener("submit", (e) => {
    e.preventDefault();
    const msg = (chatInput.value || "").trim();
    if (!msg) return;
    sendAction({ action: "chat", message: msg });
    chatInput.value = "";
  });
  document.querySelectorAll("[data-ludo-theme]").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.ludoTheme === board.themeName);
    btn.addEventListener("click", () => {
      board.setTheme(btn.dataset.ludoTheme);
      document.querySelectorAll("[data-ludo-theme]").forEach((b) => {
        b.classList.toggle("active", b.dataset.ludoTheme === btn.dataset.ludoTheme);
      });
    });
  });
  document.querySelectorAll("[data-react]").forEach((btn) => {
    btn.addEventListener("click", () => sendAction({ action: "chat", message: btn.dataset.react }));
  });
  if (muteBtn) {
    const syncMute = () => { muteBtn.textContent = window.LudoSound?.isMuted?.() ? "Sound: Off" : "Sound: On"; };
    syncMute();
    muteBtn.addEventListener("click", () => { window.LudoSound?.toggleMute?.(); syncMute(); });
  }

  renderUI();
  connectWS();
})();
