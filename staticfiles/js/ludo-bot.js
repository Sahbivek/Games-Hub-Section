/* Deluxe Practice vs AI — 2P/4P Mode, AI Difficulty, Country Logos, Themes, Auto-Move & Confetti */
(function () {
  const boardEl = document.getElementById("botBoard");
  if (!boardEl) return;

  const START_INDEX = { red: 0, green: 13, yellow: 26, blue: 39 };
  const SAFE = new Set([0, 8, 13, 21, 26, 34, 39, 47]);
  const HEX = { red: "#dc2626", green: "#16a34a", yellow: "#eab308", blue: "#2563eb" };
  const LABEL = { red: "RED", green: "GREEN", yellow: "YELLOW", blue: "BLUE" };
  const AI_COUNTRIES = [
    { code: "IN", name: "India" },
    { code: "JP", name: "Japan" },
    { code: "NO", name: "Norway" },
    { code: "GB", name: "United Kingdom" },
    { code: "US", name: "United States" },
    { code: "BR", name: "Brazil" },
  ];

  const board = new window.LudoBoardUI(boardEl, {
    onTokenClick(idx) {
      if (state.phase === "move" && currentColor() === "red" && state.legal_tokens.includes(idx)) {
        doMove("red", idx);
      }
    },
  });

  const diceEl = document.getElementById("botDice");
  const rollBtn = document.getElementById("botRollBtn");
  const statusEl = document.getElementById("botStatus");
  const dotEl = document.getElementById("botTurnDot");
  const restartBtn = document.getElementById("botRestartBtn");
  const rollStrip = document.getElementById("botRollHistory");
  const moveLogEl = document.getElementById("botMoveLog");
  const seatsContainer = document.getElementById("botSeatsList");
  const modeSelect = document.getElementById("botModeSelect");
  const diffSelect = document.getElementById("botDiffSelect");
  const countrySelect = document.getElementById("botCountrySelect");
  const autoMoveToggle = document.getElementById("botAutoMoveToggle");
  const muteBtn = document.getElementById("botMuteBtn");
  const reactToast = document.getElementById("botReactToast");
  const winBanner = document.getElementById("botWinBanner");
  const winText = document.getElementById("botWinText");

  let state;
  let rolls = [];
  let logs = [];
  let captures = {};
  let seatMeta = {}; // color -> { name, code, flag_url, isHuman }

  function flagUrl(code) {
    return `https://flagcdn.com/w40/${(code || "un").toLowerCase()}.png`;
  }

  function selectedPlayerCountry() {
    const code = (countrySelect?.value || "NP").toUpperCase();
    const opt = countrySelect?.options[countrySelect.selectedIndex];
    const name = opt ? opt.dataset.name || code : code;
    return { code, name, flag_url: flagUrl(code) };
  }

  function buildSeatMeta(colors) {
    const me = selectedPlayerCountry();
    const others = AI_COUNTRIES.filter((c) => c.code !== me.code);
    const meta = {};
    colors.forEach((c, idx) => {
      if (c === "red") {
        meta[c] = { name: "You", code: me.code, countryName: me.name, flag_url: me.flag_url, isHuman: true };
      } else {
        const opp = others[(idx - 1) % others.length];
        meta[c] = {
          name: colors.length === 2 ? "Computer AI" : `Bot ${LABEL[c][0]}${LABEL[c].slice(1).toLowerCase()}`,
          code: opp.code,
          countryName: opp.name,
          flag_url: flagUrl(opp.code),
          isHuman: false,
        };
      }
    });
    return meta;
  }

  function init() {
    const mode = modeSelect?.value || "2p";
    const colors = mode === "4p" ? ["red", "green", "yellow", "blue"] : ["red", "yellow"];
    const tokens = {};
    captures = {};
    colors.forEach((c) => {
      tokens[c] = [-1, -1, -1, -1];
      captures[c] = 0;
    });
    seatMeta = buildSeatMeta(colors);
    state = {
      colors,
      tokens,
      turn_index: 0,
      phase: "roll",
      last_dice: 6,
      legal_tokens: [],
      finish_order: [],
    };
    rolls = [];
    logs = [{ color: "red", text: `${mode === "4p" ? "4-Player Classic" : "2-Player Duel"} started — Red rolls first!` }];
    if (winBanner) winBanner.style.display = "none";
    render(`Your turn (${seatMeta.red.code}) — roll the dice to begin!`);
  }

  function currentColor() { return state.colors[state.turn_index]; }

  function legalMoves(color, dice) {
    const res = [];
    state.tokens[color].forEach((p, i) => {
      if (p === 56) return;
      if (p === -1) { if (dice === 6) res.push(i); }
      else if (p + dice <= 56) res.push(i);
    });
    return res;
  }

  function addLog(color, text) {
    logs.unshift({ color, text });
    if (logs.length > 22) logs.pop();
  }

  function renderSeats() {
    if (!seatsContainer) return;
    const turnColor = currentColor();
    seatsContainer.innerHTML = "";
    state.colors.forEach((c) => {
      const m = seatMeta[c];
      const homeCount = state.tokens[c].filter((p) => p === 56).length;
      const card = document.createElement("div");
      card.className = "ludo-seat-card" + (turnColor === c && state.phase !== "finished" ? " active-turn" : "");

      const chip = document.createElement("div");
      chip.className = `seat-color-chip ${c}`;
      card.appendChild(chip);

      const info = document.createElement("div");
      info.style.flex = "1";
      info.style.minWidth = "0";

      const titleRow = document.createElement("div");
      titleRow.style.cssText = "display:flex;align-items:center;gap:6px;flex-wrap:wrap;";
      const nameSpan = document.createElement("span");
      nameSpan.style.cssText = "font-weight:800;font-size:13.5px;";
      nameSpan.textContent = m.name;
      titleRow.appendChild(nameSpan);

      const cl = document.createElement("span");
      cl.className = "country-logo country-logo-sm";
      cl.title = `${m.countryName} (${m.code})`;
      cl.innerHTML = `<span class="cl-flag"><img src="${m.flag_url}" alt="${m.code}" width="18" height="13"></span><span class="cl-code">${m.code}</span>`;
      titleRow.appendChild(cl);
      info.appendChild(titleRow);

      const sub = document.createElement("div");
      sub.style.cssText = "font-size:11px;color:var(--text-muted);margin-top:2px;";
      sub.textContent = `${LABEL[c]} • Home ${homeCount}/4 • Captures: ${captures[c] || 0}`;
      info.appendChild(sub);

      const dots = document.createElement("div");
      dots.className = "pawn-dots";
      state.tokens[c].forEach((p) => {
        const d = document.createElement("span");
        d.className = "pawn-dot " + (p === 56 ? `home ${c}` : p >= 0 ? `active ${c}` : "");
        dots.appendChild(d);
      });
      info.appendChild(dots);
      card.appendChild(info);

      if (turnColor === c && state.phase !== "finished") {
        const badge = document.createElement("span");
        badge.className = "score-pill win";
        badge.textContent = "TURN";
        card.appendChild(badge);
      }
      seatsContainer.appendChild(card);
    });
  }

  function render(msg) {
    const c = currentColor();
    const myTurn = c === "red" && state.phase !== "finished";
    board.render(state, myTurn ? "red" : null, seatMeta);
    window.renderLudoDice(diceEl, state.last_dice || 6);
    if (dotEl) dotEl.style.background = HEX[c] || "#9ca3af";
    if (statusEl) statusEl.textContent = msg;

    const canRoll = myTurn && state.phase === "roll";
    if (rollBtn) {
      rollBtn.disabled = !canRoll;
      rollBtn.textContent = canRoll
        ? "Roll Dice"
        : myTurn && state.phase === "move"
        ? "Select Glowing Pawn"
        : state.phase === "finished"
        ? "Match Finished"
        : `${seatMeta[c]?.name || "AI"} Thinking...`;
    }
    diceEl?.classList.toggle("can-roll", canRoll);
    diceEl?.classList.toggle("disabled", !canRoll);

    renderSeats();

    if (rollStrip) {
      rollStrip.innerHTML = '<span class="roll-history-label">Rolls:</span>';
      if (!rolls.length) {
        const em = document.createElement("span");
        em.style.cssText = "font-size:11px;color:var(--text-muted);";
        em.textContent = "None yet";
        rollStrip.appendChild(em);
      } else {
        rolls.slice(0, 7).forEach((r) => {
          const chip = document.createElement("span");
          chip.className = `roll-chip ${r.color}`;
          chip.textContent = String(r.value);
          rollStrip.appendChild(chip);
        });
      }
    }

    if (moveLogEl) {
      moveLogEl.innerHTML = "";
      logs.forEach((item) => {
        const row = document.createElement("div");
        row.className = "ludo-log-item";
        const sw = document.createElement("span");
        sw.className = "log-swatch";
        sw.style.background = HEX[item.color] || "#9ca3af";
        const txt = document.createElement("span");
        txt.textContent = item.text;
        row.appendChild(sw);
        row.appendChild(txt);
        moveLogEl.appendChild(row);
      });
    }
  }

  function nextTurn() {
    state.turn_index = (state.turn_index + 1) % state.colors.length;
    state.phase = "roll";
    state.legal_tokens = [];
    const nxt = currentColor();
    if (!seatMeta[nxt]?.isHuman) {
      setTimeout(botTurn, 580);
    }
  }

  function chooseAIMove(color, legal, dice) {
    const diff = diffSelect?.value || "smart";
    if (diff === "easy") {
      return legal[Math.floor(Math.random() * legal.length)];
    }
    let best = legal[0];
    let bestScore = -999;
    for (const i of legal) {
      const oldPos = state.tokens[color][i];
      const np = oldPos === -1 ? 0 : oldPos + dice;
      let score = np;
      if (oldPos === -1) score += diff === "master" ? 45 : 30;
      if (np === 56) score += 90;
      if (np >= 51) score += 25;
      if (np >= 0 && np <= 50) {
        const absSq = (START_INDEX[color] + np) % 52;
        if (SAFE.has(absSq) && diff === "master") score += 20;
        if (!SAFE.has(absSq)) {
          for (const opp of state.colors) {
            if (opp === color) continue;
            for (const op of state.tokens[opp]) {
              if (op >= 0 && op <= 50 && (START_INDEX[opp] + op) % 52 === absSq) {
                score += diff === "master" ? 130 : 85;
              }
            }
          }
        }
      }
      if (score > bestScore) { bestScore = score; best = i; }
    }
    return best;
  }

  function doRoll(color) {
    const dice = Math.floor(Math.random() * 6) + 1;
    state.last_dice = dice;
    rolls.unshift({ color, value: dice });
    diceEl?.classList.remove("rolling");
    void diceEl?.offsetWidth;
    diceEl?.classList.add("rolling");
    window.LudoSound?.dice();

    const who = seatMeta[color].name;
    const legal = legalMoves(color, dice);
    if (!legal.length) {
      addLog(color, `${who} (${seatMeta[color].code}) rolled ${dice} — no moves.`);
      render(`${who} rolled ${dice} — no legal moves. Turn passes.`);
      nextTurn();
      return;
    }

    state.phase = "move";
    state.legal_tokens = legal;
    if (seatMeta[color].isHuman) {
      if (autoMoveToggle?.checked && legal.length === 1) {
        render(`You rolled ${dice} — auto-moving your only legal pawn!`);
        setTimeout(() => doMove(color, legal[0]), 380);
        return;
      }
      addLog(color, `You rolled ${dice} — select a glowing pawn.`);
      render(`You rolled ${dice}! Click a glowing Red pawn.`);
    } else {
      addLog(color, `${who} (${seatMeta[color].code}) rolled ${dice}.`);
      render(`${who} rolled ${dice}...`);
      setTimeout(() => doMove(color, chooseAIMove(color, legal, dice)), 540);
    }
  }

  function doMove(color, idx) {
    const dice = state.last_dice;
    const who = seatMeta[color].name;
    const oldPos = state.tokens[color][idx];
    const newPos = oldPos === -1 ? 0 : oldPos + dice;
    state.tokens[color][idx] = newPos;
    let captured = false;

    if (newPos >= 0 && newPos <= 50) {
      const absSq = (START_INDEX[color] + newPos) % 52;
      if (!SAFE.has(absSq)) {
        for (const opp of state.colors) {
          if (opp === color) continue;
          state.tokens[opp].forEach((op, oi) => {
            if (op >= 0 && op <= 50 && (START_INDEX[opp] + op) % 52 === absSq) {
              state.tokens[opp][oi] = -1;
              captured = true;
              captures[color] = (captures[color] || 0) + 1;
            }
          });
        }
      }
    }

    if (captured) {
      window.LudoSound?.capture();
      addLog(color, `${who} captured an opponent pawn! Extra roll.`);
    } else if (newPos === 56) {
      window.LudoSound?.goal();
      addLog(color, `${who} brought pawn #${idx + 1} HOME! Extra roll.`);
    } else if (oldPos === -1) {
      window.LudoSound?.hop();
      addLog(color, `${who} entered pawn #${idx + 1} onto the board.`);
    } else {
      window.LudoSound?.hop();
      addLog(color, `${who} moved pawn #${idx + 1} forward by ${dice}.`);
    }

    if (state.tokens[color].every((p) => p === 56)) {
      state.phase = "finished";
      state.legal_tokens = [];
      window.LudoSound?.win();
      window.launchLudoConfetti?.(document.body);
      const winMsg = seatMeta[color].isHuman
        ? `Victory for ${seatMeta[color].countryName} (${seatMeta[color].code})! Play online to earn Organization Gift points.`
        : `${who} (${seatMeta[color].code}) won! Try another rematch.`;
      if (winText) winText.textContent = winMsg;
      if (winBanner) winBanner.style.display = "flex";
      render(winMsg);
      return;
    }

    const extra = dice === 6 || captured || newPos === 56;
    if (extra) {
      state.phase = "roll";
      state.legal_tokens = [];
      render(`${who} earned an extra roll!`);
      if (!seatMeta[color].isHuman) setTimeout(botTurn, 580);
    } else {
      nextTurn();
      const nc = currentColor();
      render(seatMeta[nc].isHuman ? `Your turn (${seatMeta[nc].code}) — roll the dice!` : `${seatMeta[nc].name}'s turn...`);
    }
  }

  function botTurn() {
    const c = currentColor();
    if (state.phase === "roll" && !seatMeta[c]?.isHuman) doRoll(c);
  }

  function updateMuteLabel() {
    if (!muteBtn) return;
    const muted = window.LudoSound?.isMuted?.() || false;
    muteBtn.textContent = muted ? "Sound: Off" : "Sound: On";
  }

  // Event listeners
  rollBtn?.addEventListener("click", () => {
    if (state.phase === "roll" && currentColor() === "red") doRoll("red");
  });
  diceEl?.addEventListener("click", () => {
    if (state.phase === "roll" && currentColor() === "red") doRoll("red");
  });
  restartBtn?.addEventListener("click", init);
  modeSelect?.addEventListener("change", init);
  countrySelect?.addEventListener("change", () => {
    seatMeta = buildSeatMeta(state.colors);
    render(statusEl?.textContent || "Country logo updated!");
  });
  muteBtn?.addEventListener("click", () => {
    window.LudoSound?.toggleMute?.();
    updateMuteLabel();
  });

  // Theme switcher buttons
  document.querySelectorAll("[data-ludo-theme]").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.ludoTheme === board.themeName);
    btn.addEventListener("click", () => {
      const th = btn.dataset.ludoTheme;
      board.setTheme(th);
      document.querySelectorAll("[data-ludo-theme]").forEach((b) => {
        b.classList.toggle("active", b.dataset.ludoTheme === th);
      });
    });
  });

  // Quick emoji reactions
  document.querySelectorAll("[data-react]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const txt = btn.dataset.react;
      window.LudoSound?.react?.();
      if (reactToast) {
        reactToast.textContent = `${seatMeta.red?.code || "YOU"}: ${txt}`;
        reactToast.classList.add("show");
        setTimeout(() => reactToast.classList.remove("show"), 1800);
      }
      addLog("red", `You reacted: ${txt}`);
      render(statusEl?.textContent || "");
    });
  });

  updateMuteLabel();
  init();
})();
