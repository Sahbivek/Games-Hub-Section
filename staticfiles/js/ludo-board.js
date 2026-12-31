/* Deluxe Royal 15x15 SVG Ludo Board Renderer — 4 Themes + Country Logos inside Yards */
(function () {
  const CELL = 40;
  const SIZE = 15 * CELL; // 600
  const NS = "http://www.w3.org/2000/svg";
  const XLINK_NS = "http://www.w3.org/1999/xlink";

  const THEMES = {
    walnut: {
      name: "Royal Walnut",
      boardBg: "#fffdf8",
      yardInner: "#fffdf9",
      trackBg: "#fffdf8",
      trackStroke: "#d8d1c5",
      starCell: "#fdf6e3",
      starRing: "#fef3c7",
      starStroke: "#f59e0b",
      starFill: "#d97706",
      outerBorder: "#3a261b",
      colors: {
        red:    { main: "#dc2626", bright: "#f87171", deep: "#7f1d1d", dark: "#991b1b", light: "#fef2f2", ring: "#fca5a5" },
        green:  { main: "#16a34a", bright: "#4ade80", deep: "#14532d", dark: "#166534", light: "#f0fdf4", ring: "#86efac" },
        yellow: { main: "#eab308", bright: "#fde047", deep: "#713f12", dark: "#a16207", light: "#fefce8", ring: "#fde68a" },
        blue:   { main: "#2563eb", bright: "#60a5fa", deep: "#1e3a8a", dark: "#1e40af", light: "#eff6ff", ring: "#93c5fd" },
      },
    },
    emerald: {
      name: "Midnight Emerald",
      boardBg: "#0f2419",
      yardInner: "#143022",
      trackBg: "#183929",
      trackStroke: "#2b5941",
      starCell: "#214b36",
      starRing: "#3f2e0b",
      starStroke: "#fbbf24",
      starFill: "#fbbf24",
      outerBorder: "#fbbf24",
      colors: {
        red:    { main: "#e11d48", bright: "#fb7185", deep: "#881337", dark: "#9f1239", light: "#3b1320", ring: "#fda4af" },
        green:  { main: "#10b981", bright: "#6ee7b7", deep: "#064e3b", dark: "#047857", light: "#0e3326", ring: "#6ee7b7" },
        yellow: { main: "#f59e0b", bright: "#fde68a", deep: "#78350f", dark: "#b45309", light: "#3a2709", ring: "#fcd34d" },
        blue:   { main: "#0ea5e9", bright: "#7dd3fc", deep: "#0c4a6e", dark: "#0369a1", light: "#0d2e42", ring: "#7dd3fc" },
      },
    },
    sapphire: {
      name: "Ocean Sapphire",
      boardBg: "#f2f6fa",
      yardInner: "#ffffff",
      trackBg: "#f7fafd",
      trackStroke: "#cbd5e1",
      starCell: "#e0f2fe",
      starRing: "#bae6fd",
      starStroke: "#0284c7",
      starFill: "#0369a1",
      outerBorder: "#1e3a5f",
      colors: {
        red:    { main: "#f43f5e", bright: "#fda4af", deep: "#881337", dark: "#be123c", light: "#fff1f2", ring: "#fecdd3" },
        green:  { main: "#14b8a6", bright: "#5eead4", deep: "#134e4a", dark: "#0f766e", light: "#f0fdfa", ring: "#99f6e4" },
        yellow: { main: "#f59e0b", bright: "#fcd34d", deep: "#78350f", dark: "#b45309", light: "#fffbeb", ring: "#fde68a" },
        blue:   { main: "#3b82f6", bright: "#93c5fd", deep: "#1e3a8a", dark: "#1d4ed8", light: "#eff6ff", ring: "#bfdbfe" },
      },
    },
    maharaja: {
      name: "Golden Maharaja",
      boardBg: "#fbf3e0",
      yardInner: "#fffaf0",
      trackBg: "#fdf7e9",
      trackStroke: "#d8c39b",
      starCell: "#f8e4b5",
      starRing: "#fef08a",
      starStroke: "#b45309",
      starFill: "#92400e",
      outerBorder: "#78350f",
      colors: {
        red:    { main: "#b91c1c", bright: "#ef4444", deep: "#450a0a", dark: "#7f1d1d", light: "#fee2e2", ring: "#fca5a5" },
        green:  { main: "#15803d", bright: "#4ade80", deep: "#052e16", dark: "#14532d", light: "#dcfce7", ring: "#86efac" },
        yellow: { main: "#ca8a04", bright: "#facc15", deep: "#422006", dark: "#854d0e", light: "#fef9c3", ring: "#fde047" },
        blue:   { main: "#4338ca", bright: "#818cf8", deep: "#1e1b4b", dark: "#312e81", light: "#e0e7ff", ring: "#a5b4fc" },
      },
    },
  };

  const TRACK = [
    [1,6],[2,6],[3,6],[4,6],[5,6],
    [6,5],[6,4],[6,3],[6,2],[6,1],[6,0],
    [7,0],[8,0],
    [8,1],[8,2],[8,3],[8,4],[8,5],
    [9,6],[10,6],[11,6],[12,6],[13,6],[14,6],
    [14,7],[14,8],
    [13,8],[12,8],[11,8],[10,8],[9,8],
    [8,9],[8,10],[8,11],[8,12],[8,13],[8,14],
    [7,14],[6,14],
    [6,13],[6,12],[6,11],[6,10],[6,9],
    [5,8],[4,8],[3,8],[2,8],[1,8],[0,8],
    [0,7],[0,6],
  ];

  const START_INDEX = { red: 0, green: 13, yellow: 26, blue: 39 };
  const STAR_SQUARES = new Set([8, 21, 34, 47]);

  const HOME_COLS = {
    red:    [[1,7],[2,7],[3,7],[4,7],[5,7]],
    green:  [[7,1],[7,2],[7,3],[7,4],[7,5]],
    yellow: [[13,7],[12,7],[11,7],[10,7],[9,7]],
    blue:   [[7,13],[7,12],[7,11],[7,10],[7,9]],
  };

  const YARD_ORIGIN = {
    red:    [0, 0],
    green:  [9 * CELL, 0],
    yellow: [9 * CELL, 9 * CELL],
    blue:   [0, 9 * CELL],
  };

  const YARD_CENTERS = {
    red:    [[76,76],[164,76],[76,164],[164,164]],
    green:  [[436,76],[524,76],[436,164],[524,164]],
    yellow: [[436,436],[524,436],[436,524],[524,524]],
    blue:   [[76,436],[164,436],[76,524],[164,524]],
  };

  const GOAL_CENTERS = {
    red:    [[254,284],[254,316],[274,292],[274,308]],
    green:  [[284,254],[316,254],[292,274],[308,274]],
    yellow: [[346,284],[346,316],[326,292],[326,308]],
    blue:   [[284,346],[316,346],[292,326],[308,326]],
  };

  const ENTRY_ARROWS = [
    { col: 0, row: 7, key: "red", rot: 0 },
    { col: 7, row: 0, key: "green", rot: 90 },
    { col: 14, row: 7, key: "yellow", rot: 180 },
    { col: 7, row: 14, key: "blue", rot: -90 },
  ];

  function el(tag, attrs = {}, parent = null) {
    const node = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, String(v));
    if (parent) parent.appendChild(node);
    return node;
  }

  function starPath(cx, cy, outerR, innerR) {
    const pts = [];
    for (let i = 0; i < 10; i++) {
      const r = i % 2 === 0 ? outerR : innerR;
      const a = (Math.PI / 5) * i - Math.PI / 2;
      pts.push(`${(cx + r * Math.cos(a)).toFixed(1)},${(cy + r * Math.sin(a)).toFixed(1)}`);
    }
    return `M${pts.join("L")}Z`;
  }

  function cellCenter(col, row) {
    return [col * CELL + CELL / 2, row * CELL + CELL / 2];
  }

  class LudoBoardUI {
    constructor(container, options = {}) {
      this.container = container;
      this.onTokenClick = options.onTokenClick || null;
      this.themeName = options.theme || localStorage.getItem("ludo_board_theme") || "walnut";
      if (!THEMES[this.themeName]) this.themeName = "walnut";
      this.countryBadges = options.countryBadges || {}; // { red: { code, flag_url, label } }
      this.svg = el("svg", { viewBox: `0 0 ${SIZE} ${SIZE}`, role: "img", "aria-label": "Royal Ludo Board" });
      this.tokenLayer = null;
      this.countryLayer = null;
      this._buildStaticBoard();
      this.container.innerHTML = "";
      this.container.appendChild(this.svg);
    }

    setTheme(themeName) {
      if (!THEMES[themeName]) return;
      this.themeName = themeName;
      localStorage.setItem("ludo_board_theme", themeName);
      this._buildStaticBoard();
      this._renderCountryBadges();
      if (this._lastBoardState) {
        this.render(this._lastBoardState, this._lastInteractiveColor, this.countryBadges);
      }
    }

    setCountryBadges(badges) {
      this.countryBadges = badges || {};
      this._renderCountryBadges();
    }

    _buildStaticBoard() {
      const th = THEMES[this.themeName] || THEMES.walnut;
      const PALETTE = th.colors;
      this.svg.innerHTML = "";
      const svg = this.svg;
      const defs = el("defs", {}, svg);

      const pShadow = el("filter", { id: "pawnShadow", x: "-50%", y: "-50%", width: "200%", height: "200%" }, defs);
      el("feDropShadow", { dx: "0", dy: "2.8", stdDeviation: "2.2", "flood-color": "#0b0806", "flood-opacity": "0.4" }, pShadow);

      const yShadow = el("filter", { id: "yardShadow", x: "-15%", y: "-15%", width: "130%", height: "130%" }, defs);
      el("feDropShadow", { dx: "0", dy: "3", stdDeviation: "3.5", "flood-color": "#000000", "flood-opacity": "0.22" }, yShadow);

      // Clip path for round country flag emblems in yard centers
      el("clipPath", { id: "flagCircleClip" }, defs);

      for (const [color, pal] of Object.entries(PALETTE)) {
        const g = el("linearGradient", { id: `yardGrad_${color}`, x1: "0%", y1: "0%", x2: "100%", y2: "100%" }, defs);
        el("stop", { offset: "0%", "stop-color": pal.bright, "stop-opacity": "0.95" }, g);
        el("stop", { offset: "45%", "stop-color": pal.main }, g);
        el("stop", { offset: "100%", "stop-color": pal.dark }, g);

        const pg = el("radialGradient", { id: `pawnGrad_${color}`, cx: "35%", cy: "30%", r: "70%" }, defs);
        el("stop", { offset: "0%", "stop-color": pal.bright }, pg);
        el("stop", { offset: "55%", "stop-color": pal.main }, pg);
        el("stop", { offset: "100%", "stop-color": pal.deep }, pg);
      }

      // Base
      el("rect", { x: 0, y: 0, width: SIZE, height: SIZE, fill: th.boardBg }, svg);

      // 4 Deluxe Corner Yards
      const yards = [
        ["red", 0, 0, "RED"],
        ["green", 9 * CELL, 0, "GREEN"],
        ["yellow", 9 * CELL, 9 * CELL, "YELLOW"],
        ["blue", 0, 9 * CELL, "BLUE"],
      ];
      for (const [color, x, y, label] of yards) {
        const pal = PALETTE[color];
        el("rect", { x, y, width: 6 * CELL, height: 6 * CELL, fill: `url(#yardGrad_${color})` }, svg);
        el("rect", {
          x: x + 26, y: y + 26, width: 6 * CELL - 52, height: 6 * CELL - 52,
          rx: 20, fill: th.yardInner, stroke: pal.dark, "stroke-width": 2, filter: "url(#yardShadow)",
        }, svg);
        el("circle", {
          cx: x + 120, cy: y + 120, r: 68, fill: "none", stroke: pal.ring,
          "stroke-width": 1.2, "stroke-dasharray": "4 4", opacity: "0.75",
        }, svg);
        for (const [cx, cy] of YARD_CENTERS[color]) {
          el("circle", { cx, cy, r: 23, fill: pal.light, stroke: pal.main, "stroke-width": 2.4 }, svg);
          el("circle", { cx, cy, r: 16, fill: th.yardInner, stroke: pal.ring, "stroke-width": 1.2 }, svg);
        }
        const tx = x + 120;
        const ty = y === 0 ? y + 17 : y + 6 * CELL - 8;
        const t = el("text", {
          x: tx, y: ty, "text-anchor": "middle", fill: "rgba(255,255,255,0.92)",
          "font-size": "10", "font-weight": "800", "letter-spacing": "2",
          "font-family": "Inter, system-ui, sans-serif",
        }, svg);
        t.textContent = label;
      }

      // 52 Shared Track Squares
      TRACK.forEach(([col, row], idx) => {
        let fill = th.trackBg;
        let starFill = null;
        if (idx === START_INDEX.red) { fill = PALETTE.red.main; starFill = "#ffffff"; }
        else if (idx === START_INDEX.green) { fill = PALETTE.green.main; starFill = "#ffffff"; }
        else if (idx === START_INDEX.yellow) { fill = PALETTE.yellow.main; starFill = "#ffffff"; }
        else if (idx === START_INDEX.blue) { fill = PALETTE.blue.main; starFill = "#ffffff"; }
        else if (STAR_SQUARES.has(idx)) { fill = th.starCell; starFill = th.starFill; }

        el("rect", {
          x: col * CELL, y: row * CELL, width: CELL, height: CELL,
          fill, stroke: th.trackStroke, "stroke-width": 1.1,
        }, svg);

        if (starFill) {
          const [cx, cy] = cellCenter(col, row);
          if (STAR_SQUARES.has(idx)) {
            el("circle", { cx, cy, r: 13.5, fill: th.starRing, stroke: th.starStroke, "stroke-width": 1.1 }, svg);
          }
          el("path", { d: starPath(cx, cy, 10.5, 4.6), fill: starFill }, svg);
        }
      });

      // Home Columns
      for (const [color, cells] of Object.entries(HOME_COLS)) {
        for (const [col, row] of cells) {
          el("rect", {
            x: col * CELL, y: row * CELL, width: CELL, height: CELL,
            fill: `url(#yardGrad_${color})`, stroke: th.boardBg, "stroke-width": 1.5,
          }, svg);
        }
      }

      // Directional Entry Arrows
      for (const a of ENTRY_ARROWS) {
        const [cx, cy] = cellCenter(a.col, a.row);
        el("path", {
          d: "M-6,-5 L5,0 L-6,5 L-3,0 Z",
          fill: PALETTE[a.key].bright, opacity: "0.95",
          transform: `translate(${cx},${cy}) rotate(${a.rot})`,
        }, svg);
      }

      // Center Goal Triangles
      const cx0 = 6 * CELL, cy0 = 6 * CELL, cs = 3 * CELL, mid = 7.5 * CELL;
      el("polygon", { points: `${cx0},${cy0} ${cx0},${cy0 + cs} ${mid},${mid}`, fill: "url(#yardGrad_red)", stroke: th.boardBg, "stroke-width": 2 }, svg);
      el("polygon", { points: `${cx0},${cy0} ${cx0 + cs},${cy0} ${mid},${mid}`, fill: "url(#yardGrad_green)", stroke: th.boardBg, "stroke-width": 2 }, svg);
      el("polygon", { points: `${cx0 + cs},${cy0} ${cx0 + cs},${cy0 + cs} ${mid},${mid}`, fill: "url(#yardGrad_yellow)", stroke: th.boardBg, "stroke-width": 2 }, svg);
      el("polygon", { points: `${cx0},${cy0 + cs} ${cx0 + cs},${cy0 + cs} ${mid},${mid}`, fill: "url(#yardGrad_blue)", stroke: th.boardBg, "stroke-width": 2 }, svg);

      // Center Trophy Medallion
      el("circle", { cx: mid, cy: mid, r: 21, fill: "#fffbeb", stroke: "#d97706", "stroke-width": 3, filter: "url(#yardShadow)" }, svg);
      el("circle", { cx: mid, cy: mid, r: 16, fill: "#fef3c7", stroke: "#f59e0b", "stroke-width": 1 }, svg);
      el("path", { d: starPath(mid, mid, 10.5, 4.8), fill: "#b45309" }, svg);

      // Outer rim
      el("rect", { x: 0.75, y: 0.75, width: SIZE - 1.5, height: SIZE - 1.5, fill: "none", stroke: th.outerBorder, "stroke-width": 2 }, svg);

      this.countryLayer = el("g", { class: "ludo-country-layer" }, svg);
      this.tokenLayer = el("g", { class: "ludo-token-layer" }, svg);
    }

    _renderCountryBadges() {
      if (!this.countryLayer) return;
      this.countryLayer.innerHTML = "";
      const th = THEMES[this.themeName] || THEMES.walnut;
      for (const [color, badge] of Object.entries(this.countryBadges || {})) {
        if (!badge || !YARD_ORIGIN[color]) continue;
        const [ox, oy] = YARD_ORIGIN[color];
        const cx = ox + 120;
        const cy = oy + 120;
        const pal = th.colors[color];
        // Clean country emblem pill right in the heart of each corner yard
        const g = el("g", { filter: "url(#yardShadow)" }, this.countryLayer);
        el("rect", {
          x: cx - 34, y: cy - 13, width: 68, height: 26, rx: 13,
          fill: "#ffffff", stroke: pal.main, "stroke-width": 1.8,
        }, g);
        if (badge.flag_url) {
          const img = el("image", {
            x: cx - 26, y: cy - 7.5, width: 22, height: 15,
            href: badge.flag_url, preserveAspectRatio: "xMidYMid slice",
          }, g);
          img.setAttributeNS(XLINK_NS, "xlink:href", badge.flag_url);
        }
        const txt = el("text", {
          x: badge.flag_url ? cx + 11 : cx, y: cy + 4,
          "text-anchor": "middle", fill: "#1f2937",
          "font-size": "10.5", "font-weight": "900",
          "font-family": "Inter, system-ui, sans-serif",
        }, g);
        txt.textContent = (badge.code || "").toUpperCase();
      }
    }

    _coordForToken(color, relPos, tokenIndex) {
      if (relPos === -1) return { key: `yard_${color}_${tokenIndex}`, xy: YARD_CENTERS[color][tokenIndex] };
      if (relPos === 56) return { key: `goal_${color}_${tokenIndex}`, xy: GOAL_CENTERS[color][tokenIndex] };
      if (relPos >= 51 && relPos <= 55) {
        const [col, row] = HOME_COLS[color][relPos - 51];
        return { key: `home_${color}_${relPos}`, xy: cellCenter(col, row) };
      }
      const absIdx = (START_INDEX[color] + relPos) % 52;
      const [col, row] = TRACK[absIdx];
      return { key: `track_${absIdx}`, xy: cellCenter(col, row) };
    }

    render(boardState, interactiveColor = null, countryBadges = null) {
      this._lastBoardState = boardState;
      this._lastInteractiveColor = interactiveColor;
      if (countryBadges) {
        this.countryBadges = countryBadges;
        this._renderCountryBadges();
      }
      if (!this.tokenLayer) return;
      this.tokenLayer.innerHTML = "";
      if (!boardState || !boardState.tokens) return;

      const th = THEMES[this.themeName] || THEMES.walnut;
      const PALETTE = th.colors;
      const isMovePhase = boardState.phase === "move";
      const turnColor = boardState.colors[boardState.turn_index];
      const legalSet = new Set(boardState.legal_tokens || []);

      const buckets = {};
      for (const color of boardState.colors) {
        (boardState.tokens[color] || []).forEach((pos, idx) => {
          const { key, xy } = this._coordForToken(color, pos, idx);
          if (!buckets[key]) buckets[key] = [];
          const canMove = Boolean(
            isMovePhase && interactiveColor && color === interactiveColor && color === turnColor && legalSet.has(idx)
          );
          buckets[key].push({ color, idx, pos, xy, canMove });
        });
      }

      const drawList = [];
      for (const group of Object.values(buckets)) {
        const n = group.length;
        group.forEach((item, gi) => {
          let [x, y] = item.xy;
          let r = 14;
          if (n === 2) { x += gi === 0 ? -7.5 : 7.5; r = 10.6; }
          else if (n === 3) {
            const off = [[-8, -5], [8, -5], [0, 7]];
            x += off[gi][0]; y += off[gi][1]; r = 9.4;
          } else if (n >= 4) {
            const off = [[-8, -8], [8, -8], [-8, 8], [8, 8]];
            x += off[gi % 4][0]; y += off[gi % 4][1]; r = 8.4;
          }
          drawList.push({ ...item, x, y, r });
        });
      }

      drawList.sort((a, b) => Number(a.canMove) - Number(b.canMove));

      for (const t of drawList) {
        const pal = PALETTE[t.color];
        const g = el("g", { class: `ludo-token ${t.canMove ? "movable" : ""}` }, this.tokenLayer);

        if (t.canMove) {
          el("circle", {
            cx: t.x, cy: t.y, r: t.r + 3, fill: "none", stroke: "#f59e0b",
            "stroke-width": 3, class: "token-pulse-ring",
          }, g);
        }

        const body = el("g", { class: "token-body", filter: "url(#pawnShadow)" }, g);
        el("circle", {
          cx: t.x, cy: t.y, r: t.r, fill: "#ffffff",
          stroke: t.canMove ? "#f59e0b" : pal.dark,
          "stroke-width": t.canMove ? 2.6 : 1.6,
        }, body);
        el("circle", { cx: t.x, cy: t.y, r: t.r * 0.8, fill: `url(#pawnGrad_${t.color})` }, body);
        el("circle", { cx: t.x, cy: t.y, r: t.r * 0.34, fill: "#ffffff", opacity: "0.35" }, body);
        el("ellipse", {
          cx: t.x - t.r * 0.24, cy: t.y - t.r * 0.28,
          rx: t.r * 0.28, ry: t.r * 0.16, fill: "#ffffff", opacity: "0.85",
        }, body);

        if (t.canMove && this.onTokenClick) {
          g.addEventListener("click", () => this.onTokenClick(t.idx));
        }
      }
    }
  }

  const DICE_MAP = {
    1: [4],
    2: [0, 8],
    3: [0, 4, 8],
    4: [0, 2, 6, 8],
    5: [0, 2, 4, 6, 8],
    6: [0, 2, 3, 5, 6, 8],
  };

  function renderDiceFace(diceEl, value) {
    if (!diceEl) return;
    const on = new Set(DICE_MAP[value] || [4]);
    const isRed = value === 1 || value === 6;
    diceEl.innerHTML = "";
    for (let i = 0; i < 9; i++) {
      const pip = document.createElement("span");
      pip.className = "dice-pip" + (on.has(i) ? " on" : "") + (isRed ? " red-pip" : "");
      diceEl.appendChild(pip);
    }
  }

  function launchConfetti(containerEl) {
    const colors = ["#dc2626", "#16a34a", "#eab308", "#2563eb", "#f59e0b", "#ec4899"];
    const wrap = document.createElement("div");
    wrap.className = "ludo-confetti-layer";
    for (let i = 0; i < 55; i++) {
      const piece = document.createElement("span");
      piece.className = "confetti-piece";
      piece.style.left = Math.random() * 100 + "%";
      piece.style.background = colors[i % colors.length];
      piece.style.animationDelay = (Math.random() * 0.7).toFixed(2) + "s";
      piece.style.animationDuration = (2.1 + Math.random() * 1.4).toFixed(2) + "s";
      piece.style.transform = `rotate(${Math.floor(Math.random() * 360)}deg)`;
      wrap.appendChild(piece);
    }
    (containerEl || document.body).appendChild(wrap);
    setTimeout(() => wrap.remove(), 4200);
  }

  window.LUDO_THEMES = THEMES;
  window.LudoBoardUI = LudoBoardUI;
  window.renderLudoDice = renderDiceFace;
  window.launchLudoConfetti = launchConfetti;
})();
