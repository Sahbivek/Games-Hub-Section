// Synthesized crisp chess audio cues via Web Audio API (no audio files needed).
window.ChessSound = (function () {
  let ctx = null;
  let muted = localStorage.getItem("chessarena_muted") === "1";

  function ensureCtx() {
    if (muted) return null;
    if (!ctx) {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (AC) ctx = new AC();
    }
    if (ctx && ctx.state === "suspended") ctx.resume().catch(() => {});
    return ctx;
  }

  function tone(freq, dur, type = "sine", gainVal = 0.12, endFreq = null, delay = 0) {
    const c = ensureCtx();
    if (!c) return;
    const t = c.currentTime + delay;
    const osc = c.createOscillator();
    const gain = c.createGain();
    osc.type = type;
    osc.frequency.setValueAtTime(freq, t);
    if (endFreq) osc.frequency.exponentialRampToValueAtTime(endFreq, t + dur);
    gain.gain.setValueAtTime(0.001, t);
    gain.gain.linearRampToValueAtTime(gainVal, t + 0.01);
    gain.gain.exponentialRampToValueAtTime(0.001, t + dur);
    osc.connect(gain);
    gain.connect(c.destination);
    osc.start(t);
    osc.stop(t + dur + 0.02);
  }

  return {
    isMuted: () => muted,
    toggleMute: () => {
      muted = !muted;
      localStorage.setItem("chessarena_muted", muted ? "1" : "0");
      return muted;
    },
    move: () => {
      tone(220, 0.065, "triangle", 0.18, 120);
      tone(440, 0.03, "sine", 0.06, 260);
    },
    capture: () => {
      tone(170, 0.11, "sawtooth", 0.14, 70);
      tone(520, 0.045, "triangle", 0.09, 190);
    },
    castle: () => {
      tone(210, 0.06, "triangle", 0.15, 130, 0);
      tone(250, 0.06, "triangle", 0.15, 150, 0.085);
    },
    check: () => {
      tone(660, 0.09, "square", 0.08, 520, 0);
      tone(880, 0.12, "triangle", 0.1, 660, 0.06);
    },
    start: () => {
      tone(392, 0.1, "triangle", 0.12, 392, 0);
      tone(523, 0.16, "triangle", 0.12, 523, 0.09);
    },
    win: () => {
      tone(523, 0.12, "triangle", 0.14, 523, 0);
      tone(659, 0.12, "triangle", 0.14, 659, 0.1);
      tone(784, 0.25, "triangle", 0.16, 784, 0.2);
    },
    loss: () => {
      tone(330, 0.16, "triangle", 0.13, 294, 0);
      tone(262, 0.28, "sawtooth", 0.08, 196, 0.14);
    },
    draw: () => {
      tone(440, 0.12, "sine", 0.11, 440, 0);
      tone(440, 0.18, "sine", 0.11, 392, 0.14);
    },
    error: () => {
      tone(180, 0.12, "square", 0.08, 140);
    },
    notify: () => {
      tone(587, 0.1, "sine", 0.12, 784, 0);
      tone(784, 0.16, "sine", 0.12, 987, 0.09);
    },
  };
})();
