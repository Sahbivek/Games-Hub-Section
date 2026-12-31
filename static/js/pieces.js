// Premium 3D-carved Staunton SVG chess pieces + clear step-by-step movement metadata.
window.CHESS_PIECES = (function () {
  // Inject shared SVG gradients once into the DOM so every piece gets rich 3D ivory/obsidian shading
  // with zero duplicate gradient IDs.
  let defsInjected = false;
  function ensureDefs() {
    if (defsInjected || typeof document === "undefined" || !document.body) return;
    if (document.getElementById("ca-piece-defs")) {
      defsInjected = true;
      return;
    }
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("id", "ca-piece-defs");
    svg.setAttribute("aria-hidden", "true");
    svg.setAttribute("width", "0");
    svg.setAttribute("height", "0");
    svg.style.cssText = "position:absolute;width:0;height:0;overflow:hidden;pointer-events:none;";
    svg.innerHTML = `
      <defs>
        <linearGradient id="ca-w-body" x1="18%" y1="5%" x2="86%" y2="95%">
          <stop offset="0%" stop-color="#fffef9"/>
          <stop offset="38%" stop-color="#f9f1de"/>
          <stop offset="76%" stop-color="#e5d3b0"/>
          <stop offset="100%" stop-color="#cbb286"/>
        </linearGradient>
        <radialGradient id="ca-w-head" cx="35%" cy="30%" r="70%">
          <stop offset="0%" stop-color="#ffffff"/>
          <stop offset="55%" stop-color="#f6ebd3"/>
          <stop offset="100%" stop-color="#d2ba8f"/>
        </radialGradient>
        <linearGradient id="ca-w-gold" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stop-color="#f3d68b"/>
          <stop offset="50%" stop-color="#c99b3b"/>
          <stop offset="100%" stop-color="#9e7422"/>
        </linearGradient>

        <linearGradient id="ca-b-body" x1="16%" y1="6%" x2="88%" y2="96%">
          <stop offset="0%" stop-color="#585049"/>
          <stop offset="28%" stop-color="#36302b"/>
          <stop offset="68%" stop-color="#1e1916"/>
          <stop offset="100%" stop-color="#120f0d"/>
        </linearGradient>
        <radialGradient id="ca-b-head" cx="34%" cy="28%" r="72%">
          <stop offset="0%" stop-color="#695f56"/>
          <stop offset="48%" stop-color="#2e2824"/>
          <stop offset="100%" stop-color="#13100d"/>
        </radialGradient>
        <linearGradient id="ca-b-gold" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stop-color="#f5df9d"/>
          <stop offset="52%" stop-color="#cfa245"/>
          <stop offset="100%" stop-color="#8c6821"/>
        </linearGradient>
      </defs>`;
    document.body.appendChild(svg);
    defsInjected = true;
  }

  if (typeof document !== "undefined") {
    if (document.body) ensureDefs();
    else document.addEventListener("DOMContentLoaded", ensureDefs, { once: true });
  }

  const W_STROKE = "#2a1d13";
  const B_STROKE = "#0b0806";
  const wrap = (inner) =>
    `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 45 45" class="ca-goti">${inner}</svg>`;

  const pieces = {
    // ---------- WHITE PREMIUM IVORY & GOLD STAUNTON ----------
    wP: wrap(`
      <ellipse cx="22.5" cy="40.1" rx="12.2" ry="2.2" fill="rgba(26,18,11,0.22)"/>
      <path d="M11 39.2c0-2.6 1.8-5.1 4.4-6.8l2.2-1.4c-1.8-1.4-2.8-3.6-2.8-5.9 0-2.5 1.2-4.7 3.1-6.1-1.3-.9-2.1-2.3-2.1-4 0-2.7 2.2-4.9 4.9-4.9h3.6c2.7 0 4.9 2.2 4.9 4.9 0 1.7-.8 3.1-2.1 4 1.9 1.4 3.1 3.6 3.1 6.1 0 2.3-1 4.5-2.8 5.9l2.2 1.4c2.6 1.7 4.4 4.2 4.4 6.8H11z" fill="url(#ca-w-body)" stroke="${W_STROKE}" stroke-width="1.6" stroke-linejoin="round" stroke-linecap="round"/>
      <circle cx="22.5" cy="12.6" r="4.9" fill="url(#ca-w-head)" stroke="${W_STROKE}" stroke-width="1.6"/>
      <path d="M16.2 19.6h12.6a1.3 1.3 0 0 1 0 2.6H16.2a1.3 1.3 0 0 1 0-2.6z" fill="url(#ca-w-gold)" stroke="${W_STROKE}" stroke-width="1.1"/>
      <path d="M13 35.6h19" stroke="${W_STROKE}" stroke-width="1.2" stroke-opacity="0.65" stroke-linecap="round"/>
      <path d="M12.2 38.6h20.6" stroke="#b99038" stroke-width="1.4" stroke-linecap="round"/>
      <path d="M20.2 10.6c-.8.4-1.3 1.2-1.4 2.1" fill="none" stroke="#ffffff" stroke-width="1.35" stroke-linecap="round" opacity="0.9"/>
      <path d="M17.6 24.4c-.9 2-1 4.1-.4 5.9" fill="none" stroke="#ffffff" stroke-width="1.5" stroke-linecap="round" opacity="0.82"/>
      <path d="M14.2 34.8c-.6 1-1 2.2-1.1 3.3" fill="none" stroke="#ffffff" stroke-width="1.3" stroke-linecap="round" opacity="0.75"/>
    `),

    wR: wrap(`
      <ellipse cx="22.5" cy="40.3" rx="14.2" ry="2.2" fill="rgba(26,18,11,0.22)"/>
      <g stroke="${W_STROKE}" stroke-width="1.55" stroke-linejoin="round" stroke-linecap="round">
        <path d="M9.2 39.2h26.6v-3.1H9.2v3.1z" fill="url(#ca-w-body)"/>
        <path d="M12 36.1v-3.5h21v3.5H12z" fill="url(#ca-w-gold)"/>
        <path d="M14 29.8V17.4h17v12.4H14z" fill="url(#ca-w-body)"/>
        <path d="M14 29.8L12 32.6h21l-2-2.8H14z" fill="url(#ca-w-body)"/>
        <path d="M10.5 14.3l3.5 3.1h17l3.5-3.1H10.5z" fill="url(#ca-w-gold)"/>
        <path d="M10.5 14.3V8.6h4.6v2.6h4.8V8.6h5.2v2.6h4.8V8.6h4.6v5.7h-24z" fill="url(#ca-w-body)"/>
        <rect x="20.4" y="20.2" width="4.2" height="6.2" rx="2.1" fill="#8b6944" stroke="${W_STROKE}" stroke-width="1.15"/>
        <path d="M16.8 19v8.8" fill="none" stroke="#ffffff" stroke-width="1.5" opacity="0.82"/>
        <path d="M12.2 10.2v2.8" fill="none" stroke="#ffffff" stroke-width="1.3" opacity="0.85"/>
        <path d="M11.2 37.6h22.6" fill="none" stroke="#b99038" stroke-width="1.2"/>
      </g>
    `),

    wN: wrap(`
      <ellipse cx="22.5" cy="40.3" rx="13.8" ry="2.2" fill="rgba(26,18,11,0.22)"/>
      <g stroke="${W_STROKE}" stroke-width="1.55" stroke-linejoin="round" stroke-linecap="round">
        <path d="M11.8 39.2h24.8v-3.2c0-1.1-.8-2-1.8-2.2H13.6c-1 .2-1.8 1.1-1.8 2.2v3.2z" fill="url(#ca-w-gold)"/>
        <path d="M21.4 9.5c10.4.8 15.8 7.5 15.2 24.3H14.8c.2-8.2 9-6.6 7.5-18.8" fill="url(#ca-w-body)"/>
        <path d="M23.7 17.5c.35 2.75-5.1 6.9-7.6 8.5-2.6 1.7-2.6 3.9-4.7 3.7-1-.6 1.1-2.5-.1-2.6-.9-.1.1 1.1-.9 1.7-.9.1-3.8.6-3.7-3.6.1-1.9 5.8-11 5.8-11s1.8-1.9 1.9-3.4c-.7-.9-.4-1.9-.4-2.8 1-.9 2.9 2.3 2.9 2.3h2s.75-1.9 2.4-2.8c.9 0 .9 2.7.9 2.7" fill="url(#ca-w-head)"/>
        <path d="M23.8 10.6c5.3 1.4 9.8 6.4 10.8 20.6" fill="none" stroke="url(#ca-w-gold)" stroke-width="2.6" stroke-linecap="round"/>
        <circle cx="14.7" cy="14.7" r="1.25" fill="${W_STROKE}" stroke="none"/>
        <circle cx="14.3" cy="14.3" r="0.4" fill="#ffffff" stroke="none"/>
        <path d="M8.9 24.8c-.3.7-.7 1.3-1.3 1.4" fill="none" stroke="${W_STROKE}" stroke-width="1.3"/>
        <path d="M12.8 36.6h22.8" fill="none" stroke="#fff7e1" stroke-width="1.2" opacity="0.85"/>
        <path d="M14.2 18.6c-1.8 2.2-3.7 4.7-4.4 6.6" fill="none" stroke="#ffffff" stroke-width="1.35" opacity="0.78"/>
      </g>
    `),

    wB: wrap(`
      <ellipse cx="22.5" cy="40.3" rx="13.8" ry="2.2" fill="rgba(26,18,11,0.22)"/>
      <g stroke="${W_STROKE}" stroke-width="1.55" stroke-linejoin="round" stroke-linecap="round">
        <path d="M9.4 36.4c3.3-.95 9.8.4 13.1-1.9 3.3 2.3 9.8.95 13.1 1.9 0 0 1.6.5 2.9 1.9-.65.95-1.6.95-2.9.5-3.3-.95-9.8.45-13.1-1-3.3 1.45-9.8.05-13.1 1-1.3.45-2.25.45-2.9-.5 1.3-1.4 2.9-1.9 2.9-1.9z" fill="url(#ca-w-body)"/>
        <path d="M14.8 32.3c2.4 2.2 13 2.2 15.4 0 .45-1.4 0-2 0-2 0-2.4-2.4-3.9-2.4-3.9 5.3-1.5 5.8-11-5.3-15.1-11.1 4.1-10.6 13.6-5.3 15.1 0 0-2.4 1.5-2.4 3.9 0 0-.45.6 0 2z" fill="url(#ca-w-body)"/>
        <circle cx="22.5" cy="7.8" r="2.6" fill="url(#ca-w-gold)"/>
        <path d="M17.2 26.2h10.6" fill="none" stroke="url(#ca-w-gold)" stroke-width="2.1"/>
        <path d="M15.1 30.2h14.8" fill="none" stroke="${W_STROKE}" stroke-width="1.3"/>
        <path d="M22.5 14.8v5.8M19.6 17.7h5.8" fill="none" stroke="#8b6944" stroke-width="1.65" stroke-linecap="round"/>
        <path d="M18.4 14.2c-2.2 2.2-2.9 6.2-1.9 9.5" fill="none" stroke="#ffffff" stroke-width="1.45" opacity="0.82"/>
      </g>
    `),

    wQ: wrap(`
      <ellipse cx="22.5" cy="40.4" rx="14.2" ry="2.2" fill="rgba(26,18,11,0.22)"/>
      <g stroke="${W_STROKE}" stroke-width="1.5" stroke-linejoin="round" stroke-linecap="round">
        <path d="M8.8 26.2c8.6-1.5 21.2-1.5 27.4 0l2.1-12.3-7.1 11.1V10.7l-5.6 13.7-3.1-15.2-3.1 15.2-5.6-13.7V25L6.7 13.9l2.1 12.3z" fill="url(#ca-w-body)"/>
        <path d="M9 26.2c0 2 1.4 2.1 2.4 4.1 1 1.5 1 1.2.5 3.6-1.5 1.1-1.5 2.5-1.5 2.5-1.5 1.5.5 2.5.5 2.5 6.6 1.1 16.6 1.1 23.2 0 0 0 1.5-1 .1-2.5 0 0 .5-1.4-1-2.5-.5-2.4-.5-2.1.5-3.6 1-2 2.4-2.1 2.4-4.1-8.6-1.5-18.5-1.5-27.1 0z" fill="url(#ca-w-body)"/>
        <circle cx="6.2" cy="11.8" r="2.2" fill="url(#ca-w-gold)"/>
        <circle cx="13.8" cy="8.7" r="2.2" fill="url(#ca-w-gold)"/>
        <circle cx="22.5" cy="7.2" r="2.45" fill="url(#ca-w-gold)"/>
        <circle cx="31.2" cy="8.7" r="2.2" fill="url(#ca-w-gold)"/>
        <circle cx="38.8" cy="11.8" r="2.2" fill="url(#ca-w-gold)"/>
        <path d="M11.6 30.2c3.5-1.1 18.3-1.1 21.8 0" fill="none" stroke="url(#ca-w-gold)" stroke-width="2.1"/>
        <path d="M11.8 33.8c6-1 15.4-1 21.4 0M11.3 37.3c6.4-1 16-1 22.4 0" fill="none" stroke="${W_STROKE}" stroke-width="1.2" stroke-opacity="0.78"/>
        <path d="M11.5 18.5l1.2 5.4" fill="none" stroke="#ffffff" stroke-width="1.25" opacity="0.8"/>
      </g>
    `),

    wK: wrap(`
      <ellipse cx="22.5" cy="40.4" rx="14.2" ry="2.2" fill="rgba(26,18,11,0.22)"/>
      <g stroke="${W_STROKE}" stroke-width="1.55" stroke-linejoin="round" stroke-linecap="round">
        <path d="M22.5 11.4V5.1M19.5 7.7h6" fill="none" stroke="url(#ca-w-gold)" stroke-width="2.7"/>
        <path d="M22.5 11.4V5.1M19.5 7.7h6" fill="none" stroke="${W_STROKE}" stroke-width="0.9"/>
        <path d="M22.5 25.2s4.4-7.2 3-10.3c0 0-1-2.5-3-2.5s-3 2.5-3 2.5c-1.4 3.1 3 10.3 3 10.3" fill="url(#ca-w-head)"/>
        <path d="M11.2 37.4c5.6 3.2 17 3.2 22.6 0v-7.1s9-4.5 5.9-10.6c-4-6.4-13.5-3.4-16.2 4.1V27v-3.2c-2.7-7.5-12.2-10.5-16.2-4.1-3.1 6.1 3.9 10.6 3.9 10.6v7.1z" fill="url(#ca-w-body)"/>
        <path d="M11.3 30.2c5.6-2.9 16.8-2.9 22.4 0" fill="none" stroke="url(#ca-w-gold)" stroke-width="2.2"/>
        <path d="M11.3 33.7c5.6-2.8 16.8-2.8 22.4 0M11.3 37.1c5.6-2.6 16.8-2.6 22.4 0" fill="none" stroke="${W_STROKE}" stroke-width="1.25" stroke-opacity="0.78"/>
        <path d="M10.8 22.2c-.4 2.1.5 4.4 2.4 6.1" fill="none" stroke="#ffffff" stroke-width="1.45" opacity="0.82"/>
        <circle cx="22.5" cy="18.2" r="1.4" fill="url(#ca-w-gold)" stroke="${W_STROKE}" stroke-width="0.9"/>
      </g>
    `),

    // ---------- BLACK PREMIUM OBSIDIAN & BURNISHED GOLD STAUNTON ----------
    bP: wrap(`
      <ellipse cx="22.5" cy="40.1" rx="12.2" ry="2.2" fill="rgba(0,0,0,0.28)"/>
      <path d="M11 39.2c0-2.6 1.8-5.1 4.4-6.8l2.2-1.4c-1.8-1.4-2.8-3.6-2.8-5.9 0-2.5 1.2-4.7 3.1-6.1-1.3-.9-2.1-2.3-2.1-4 0-2.7 2.2-4.9 4.9-4.9h3.6c2.7 0 4.9 2.2 4.9 4.9 0 1.7-.8 3.1-2.1 4 1.9 1.4 3.1 3.6 3.1 6.1 0 2.3-1 4.5-2.8 5.9l2.2 1.4c2.6 1.7 4.4 4.2 4.4 6.8H11z" fill="url(#ca-b-body)" stroke="${B_STROKE}" stroke-width="1.6" stroke-linejoin="round" stroke-linecap="round"/>
      <circle cx="22.5" cy="12.6" r="4.9" fill="url(#ca-b-head)" stroke="${B_STROKE}" stroke-width="1.6"/>
      <path d="M16.2 19.6h12.6a1.3 1.3 0 0 1 0 2.6H16.2a1.3 1.3 0 0 1 0-2.6z" fill="url(#ca-b-gold)" stroke="${B_STROKE}" stroke-width="1.05"/>
      <path d="M13 35.6h19" stroke="#f0d998" stroke-width="1.05" stroke-opacity="0.58" stroke-linecap="round"/>
      <path d="M12.2 38.6h20.6" stroke="url(#ca-b-gold)" stroke-width="1.45" stroke-linecap="round"/>
      <path d="M20.2 10.6c-.8.4-1.3 1.2-1.4 2.1" fill="none" stroke="#ffffff" stroke-width="1.2" stroke-linecap="round" opacity="0.52"/>
      <path d="M17.8 24.4c-.9 2-1 4.1-.4 5.9" fill="none" stroke="#e8dfd2" stroke-width="1.2" stroke-linecap="round" opacity="0.34"/>
    `),

    bR: wrap(`
      <ellipse cx="22.5" cy="40.3" rx="14.2" ry="2.2" fill="rgba(0,0,0,0.28)"/>
      <g stroke="${B_STROKE}" stroke-width="1.55" stroke-linejoin="round" stroke-linecap="round">
        <path d="M9.2 39.2h26.6v-3.1H9.2v3.1z" fill="url(#ca-b-body)"/>
        <path d="M12 36.1v-3.5h21v3.5H12z" fill="url(#ca-b-gold)"/>
        <path d="M14 29.8V17.4h17v12.4H14z" fill="url(#ca-b-body)"/>
        <path d="M14 29.8L12 32.6h21l-2-2.8H14z" fill="url(#ca-b-body)"/>
        <path d="M10.5 14.3l3.5 3.1h17l3.5-3.1H10.5z" fill="url(#ca-b-gold)"/>
        <path d="M10.5 14.3V8.6h4.6v2.6h4.8V8.6h5.2v2.6h4.8V8.6h4.6v5.7h-24z" fill="url(#ca-b-body)"/>
        <rect x="20.4" y="20.2" width="4.2" height="6.2" rx="2.1" fill="#0d0a08" stroke="#d8b560" stroke-width="1.05"/>
        <path d="M16.8 19v8.8" fill="none" stroke="#e8dfd2" stroke-width="1.2" opacity="0.32"/>
        <path d="M14.2 29.8h16.6M11.2 37.6h22.6" fill="none" stroke="#f0d998" stroke-width="1" stroke-opacity="0.55"/>
      </g>
    `),

    bN: wrap(`
      <ellipse cx="22.5" cy="40.3" rx="13.8" ry="2.2" fill="rgba(0,0,0,0.28)"/>
      <g stroke="${B_STROKE}" stroke-width="1.55" stroke-linejoin="round" stroke-linecap="round">
        <path d="M11.8 39.2h24.8v-3.2c0-1.1-.8-2-1.8-2.2H13.6c-1 .2-1.8 1.1-1.8 2.2v3.2z" fill="url(#ca-b-gold)"/>
        <path d="M21.4 9.5c10.4.8 15.8 7.5 15.2 24.3H14.8c.2-8.2 9-6.6 7.5-18.8" fill="url(#ca-b-body)"/>
        <path d="M23.7 17.5c.35 2.75-5.1 6.9-7.6 8.5-2.6 1.7-2.6 3.9-4.7 3.7-1-.6 1.1-2.5-.1-2.6-.9-.1.1 1.1-.9 1.7-.9.1-3.8.6-3.7-3.6.1-1.9 5.8-11 5.8-11s1.8-1.9 1.9-3.4c-.7-.9-.4-1.9-.4-2.8 1-.9 2.9 2.3 2.9 2.3h2s.75-1.9 2.4-2.8c.9 0 .9 2.7.9 2.7" fill="url(#ca-b-head)"/>
        <path d="M23.8 10.6c5.3 1.4 9.8 6.4 10.8 20.6" fill="none" stroke="url(#ca-b-gold)" stroke-width="2.6" stroke-linecap="round"/>
        <circle cx="14.7" cy="14.7" r="1.25" fill="#f5df9d" stroke="none"/>
        <path d="M8.9 24.8c-.3.7-.7 1.3-1.3 1.4" fill="none" stroke="#e8dfd2" stroke-width="1.15" opacity="0.6"/>
        <path d="M14.2 18.6c-1.8 2.2-3.7 4.7-4.4 6.6" fill="none" stroke="#e8dfd2" stroke-width="1.1" opacity="0.34"/>
      </g>
    `),

    bB: wrap(`
      <ellipse cx="22.5" cy="40.3" rx="13.8" ry="2.2" fill="rgba(0,0,0,0.28)"/>
      <g stroke="${B_STROKE}" stroke-width="1.55" stroke-linejoin="round" stroke-linecap="round">
        <path d="M9.4 36.4c3.3-.95 9.8.4 13.1-1.9 3.3 2.3 9.8.95 13.1 1.9 0 0 1.6.5 2.9 1.9-.65.95-1.6.95-2.9.5-3.3-.95-9.8.45-13.1-1-3.3 1.45-9.8.05-13.1 1-1.3.45-2.25.45-2.9-.5 1.3-1.4 2.9-1.9 2.9-1.9z" fill="url(#ca-b-body)"/>
        <path d="M14.8 32.3c2.4 2.2 13 2.2 15.4 0 .45-1.4 0-2 0-2 0-2.4-2.4-3.9-2.4-3.9 5.3-1.5 5.8-11-5.3-15.1-11.1 4.1-10.6 13.6-5.3 15.1 0 0-2.4 1.5-2.4 3.9 0 0-.45.6 0 2z" fill="url(#ca-b-body)"/>
        <circle cx="22.5" cy="7.8" r="2.6" fill="url(#ca-b-gold)"/>
        <path d="M17.2 26.2h10.6" fill="none" stroke="url(#ca-b-gold)" stroke-width="2.1"/>
        <path d="M15.1 30.2h14.8" fill="none" stroke="#f0d998" stroke-width="1.15" stroke-opacity="0.6"/>
        <path d="M22.5 14.8v5.8M19.6 17.7h5.8" fill="none" stroke="#f5df9d" stroke-width="1.65" stroke-linecap="round"/>
        <path d="M18.4 14.2c-2.2 2.2-2.9 6.2-1.9 9.5" fill="none" stroke="#e8dfd2" stroke-width="1.2" opacity="0.34"/>
      </g>
    `),

    bQ: wrap(`
      <ellipse cx="22.5" cy="40.4" rx="14.2" ry="2.2" fill="rgba(0,0,0,0.28)"/>
      <g stroke="${B_STROKE}" stroke-width="1.5" stroke-linejoin="round" stroke-linecap="round">
        <path d="M8.8 26.2c8.6-1.5 21.2-1.5 27.4 0l2.1-12.3-7.1 11.1V10.7l-5.6 13.7-3.1-15.2-3.1 15.2-5.6-13.7V25L6.7 13.9l2.1 12.3z" fill="url(#ca-b-body)"/>
        <path d="M9 26.2c0 2 1.4 2.1 2.4 4.1 1 1.5 1 1.2.5 3.6-1.5 1.1-1.5 2.5-1.5 2.5-1.5 1.5.5 2.5.5 2.5 6.6 1.1 16.6 1.1 23.2 0 0 0 1.5-1 .1-2.5 0 0 .5-1.4-1-2.5-.5-2.4-.5-2.1.5-3.6 1-2 2.4-2.1 2.4-4.1-8.6-1.5-18.5-1.5-27.1 0z" fill="url(#ca-b-body)"/>
        <circle cx="6.2" cy="11.8" r="2.2" fill="url(#ca-b-gold)"/>
        <circle cx="13.8" cy="8.7" r="2.2" fill="url(#ca-b-gold)"/>
        <circle cx="22.5" cy="7.2" r="2.45" fill="url(#ca-b-gold)"/>
        <circle cx="31.2" cy="8.7" r="2.2" fill="url(#ca-b-gold)"/>
        <circle cx="38.8" cy="11.8" r="2.2" fill="url(#ca-b-gold)"/>
        <path d="M11.6 30.2c3.5-1.1 18.3-1.1 21.8 0" fill="none" stroke="url(#ca-b-gold)" stroke-width="2.1"/>
        <path d="M11.8 33.8c6-1 15.4-1 21.4 0M11.3 37.3c6.4-1 16-1 22.4 0" fill="none" stroke="#f0d998" stroke-width="1.1" stroke-opacity="0.58"/>
        <path d="M11.5 18.5l1.2 5.4" fill="none" stroke="#e8dfd2" stroke-width="1.1" opacity="0.32"/>
      </g>
    `),

    bK: wrap(`
      <ellipse cx="22.5" cy="40.4" rx="14.2" ry="2.2" fill="rgba(0,0,0,0.28)"/>
      <g stroke="${B_STROKE}" stroke-width="1.55" stroke-linejoin="round" stroke-linecap="round">
        <path d="M22.5 11.4V5.1M19.5 7.7h6" fill="none" stroke="url(#ca-b-gold)" stroke-width="2.7"/>
        <path d="M22.5 11.4V5.1M19.5 7.7h6" fill="none" stroke="${B_STROKE}" stroke-width="0.7"/>
        <path d="M22.5 25.2s4.4-7.2 3-10.3c0 0-1-2.5-3-2.5s-3 2.5-3 2.5c-1.4 3.1 3 10.3 3 10.3" fill="url(#ca-b-head)"/>
        <path d="M11.2 37.4c5.6 3.2 17 3.2 22.6 0v-7.1s9-4.5 5.9-10.6c-4-6.4-13.5-3.4-16.2 4.1V27v-3.2c-2.7-7.5-12.2-10.5-16.2-4.1-3.1 6.1 3.9 10.6 3.9 10.6v7.1z" fill="url(#ca-b-body)"/>
        <path d="M11.3 30.2c5.6-2.9 16.8-2.9 22.4 0" fill="none" stroke="url(#ca-b-gold)" stroke-width="2.2"/>
        <path d="M11.3 33.7c5.6-2.8 16.8-2.8 22.4 0M11.3 37.1c5.6-2.6 16.8-2.6 22.4 0" fill="none" stroke="#f0d998" stroke-width="1.15" stroke-opacity="0.58"/>
        <path d="M10.8 22.2c-.4 2.1.5 4.4 2.4 6.1" fill="none" stroke="#e8dfd2" stroke-width="1.2" opacity="0.34"/>
        <circle cx="22.5" cy="18.2" r="1.4" fill="url(#ca-b-gold)" stroke="${B_STROKE}" stroke-width="0.9"/>
      </g>
    `),
  };

  // Clear, accurate step definitions for every piece ("goti")
  const PIECE_INFO = {
    P: {
      name: "Pawn",
      points: "1 pt",
      direction: "Forward only • Captures diagonally",
      shortRule: "Moves 1 square forward (or 2 from its starting row). Captures 1 square diagonally forward.",
      steps: [
        "1 square straight forward if empty.",
        "2 squares forward on its very first move (if both squares are clear).",
        "Captures 1 square diagonally forward (including En Passant).",
        "Reaches the last row to Promote into a Queen, Rook, Bishop, or Knight.",
      ],
    },
    N: {
      name: "Knight",
      points: "3 pts",
      direction: "L-shape (2 + 1) • Jumps over pieces",
      shortRule: "Moves in an L-shape: 2 squares in one direction + 1 square sideways. Can jump over any piece.",
      steps: [
        "Moves 2 squares vertically + 1 horizontally, OR 2 horizontally + 1 vertically.",
        "The only piece that can jump over other pieces.",
        "Always lands on the opposite square color from where it started.",
        "Captures any enemy piece resting on its landing square.",
      ],
    },
    B: {
      name: "Bishop",
      points: "3 pts",
      direction: "Diagonals • Any open distance",
      shortRule: "Slides diagonally in any of the 4 directions across open squares. Cannot jump over pieces.",
      steps: [
        "Moves any number of empty squares diagonally.",
        "Stops immediately when blocked by your own piece or capturing an enemy.",
        "Each bishop stays on its starting color (light or dark) for the entire game.",
        "Strongest on open diagonals and in pairs.",
      ],
    },
    R: {
      name: "Rook",
      points: "5 pts",
      direction: "Straight lines (Ranks & Files)",
      shortRule: "Slides straight forward, backward, left, or right across open squares. Cannot jump over pieces.",
      steps: [
        "Moves any number of empty squares horizontally or vertically.",
        "Cannot jump over pieces; captures the first enemy in its path.",
        "Pairs with the King for the special Castling move.",
        "Dominates open files and the 7th rank.",
      ],
    },
    Q: {
      name: "Queen",
      points: "9 pts",
      direction: "Straight + Diagonal • All 8 directions",
      shortRule: "Combines Rook and Bishop power: slides any distance straight or diagonally through open squares.",
      steps: [
        "Moves any number of empty squares horizontally, vertically, or diagonally.",
        "Cannot jump over pieces; captures the first enemy in its path.",
        "Most powerful attacking and defending piece on the board.",
        "Protect her early—avoid trading her for a smaller piece.",
      ],
    },
    K: {
      name: "King",
      points: "Royal",
      direction: "1 square any direction • Castle with Rook",
      shortRule: "Moves 1 square in any direction into a safe square (never into check). Can castle once with an unmoved Rook.",
      steps: [
        "Moves exactly 1 square horizontally, vertically, or diagonally.",
        "Cannot step onto a square attacked by an enemy piece.",
        "Castling: moves 2 squares toward an unmoved Rook (Rook hops beside the King).",
        "If attacked with no legal escape, it is Checkmate and the game ends.",
      ],
    },
  };

  function fromFenChar(ch) {
    ensureDefs();
    if (!ch) return "";
    const color = ch === ch.toUpperCase() ? "w" : "b";
    return pieces[color + ch.toUpperCase()] || "";
  }

  function get(code) {
    ensureDefs();
    return pieces[code] || "";
  }

  function getInfo(ch) {
    if (!ch) return null;
    const key = String(ch).toUpperCase();
    return PIECE_INFO[key] || null;
  }

  return { get, fromFenChar, getInfo, ensureDefs, PIECE_INFO };
})();
