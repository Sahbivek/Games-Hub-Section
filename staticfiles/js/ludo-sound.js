/* Lightweight Web Audio sound effects for Ludo Arena with Mute toggle */
(function () {
  let ctx = null;
  const MUTE_KEY = "ludo_sound_muted";

  function isMuted() {
    return localStorage.getItem(MUTE_KEY) === "1";
  }

  function getCtx() {
    if (isMuted()) return null;
    if (!ctx) {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return null;
      ctx = new AC();
    }
    if (ctx.state === "suspended") ctx.resume().catch(() => {});
    return ctx;
  }

  function tone(freq, dur, type = "sine", vol = 0.08, delay = 0) {
    const c = getCtx();
    if (!c) return;
    const osc = c.createOscillator();
    const gain = c.createGain();
    osc.type = type;
    osc.frequency.setValueAtTime(freq, c.currentTime + delay);
    gain.gain.setValueAtTime(vol, c.currentTime + delay);
    gain.gain.exponentialRampToValueAtTime(0.001, c.currentTime + delay + dur);
    osc.connect(gain);
    gain.connect(c.destination);
    osc.start(c.currentTime + delay);
    osc.stop(c.currentTime + delay + dur);
  }

  window.LudoSound = {
    isMuted,
    toggleMute() {
      const next = !isMuted();
      localStorage.setItem(MUTE_KEY, next ? "1" : "0");
      return next;
    },
    dice() {
      for (let i = 0; i < 4; i++) {
        tone(280 + i * 70 + Math.random() * 60, 0.045, "triangle", 0.06, i * 0.055);
      }
    },
    hop() {
      tone(520, 0.08, "sine", 0.08, 0);
      tone(680, 0.06, "sine", 0.05, 0.05);
    },
    capture() {
      tone(240, 0.14, "sawtooth", 0.08, 0);
      tone(150, 0.18, "sawtooth", 0.07, 0.08);
    },
    goal() {
      tone(523.25, 0.12, "triangle", 0.09, 0);
      tone(659.25, 0.12, "triangle", 0.09, 0.1);
      tone(783.99, 0.22, "triangle", 0.1, 0.2);
    },
    win() {
      const notes = [523.25, 659.25, 783.99, 1046.5];
      notes.forEach((f, idx) => tone(f, 0.26, "triangle", 0.1, idx * 0.12));
    },
    react() {
      tone(660, 0.07, "sine", 0.05, 0);
      tone(880, 0.09, "sine", 0.05, 0.06);
    },
  };
})();
