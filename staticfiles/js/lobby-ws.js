// Real-time Lobby WebSocket for instant Quick Matchmaking & live Challenge notifications.
(function () {
  if (!window.CURRENT_USER_ID) return;

  let ws = null;
  let selectedTc = 300;
  let selectedInc = 3;

  function connect() {
    const proto = window.location.protocol === "https:" ? "wss" : "ws";
    ws = new WebSocket(`${proto}://${window.location.host}/ws/lobby/`);

    ws.onmessage = (e) => {
      let data;
      try { data = JSON.parse(e.data); } catch { return; }

      if (data.type === "match_found" && data.url) {
        if (window.ChessSound) ChessSound.start();
        window.location.href = data.url;
      } else if (data.type === "queue_joined") {
        document.getElementById("queueBanner")?.classList.add("show");
      } else if (data.type === "queue_left") {
        document.getElementById("queueBanner")?.classList.remove("show");
      } else if (data.type === "challenge_received") {
        if (window.ChessSound) ChessSound.notify();
        const toast = document.getElementById("challengeToast");
        const txt = document.getElementById("challengeToastText");
        const btn = document.getElementById("challengeAcceptBtn");
        if (toast && txt && btn) {
          txt.textContent = `${data.from_username} (${data.from_country}) challenged you to a ${data.time_label} game!`;
          btn.href = data.url;
          toast.classList.add("show");
        }
      }
    };

    ws.onclose = () => setTimeout(connect, 2500);
  }

  // Time control buttons on Play Lobby
  document.querySelectorAll(".tc-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".tc-btn").forEach((b) => b.classList.remove("selected"));
      btn.classList.add("selected");
      selectedTc = parseInt(btn.dataset.seconds, 10);
      selectedInc = parseInt(btn.dataset.increment, 10);
      document.querySelectorAll('input[name="time_control"]').forEach((i) => (i.value = selectedTc));
      document.querySelectorAll('input[name="increment"]').forEach((i) => (i.value = selectedInc));
    });
  });

  document.getElementById("quickPlayBtn")?.addEventListener("click", () => {
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify({ action: "join_queue", time_control: selectedTc, increment: selectedInc }));
    }
  });

  document.getElementById("cancelQueueBtn")?.addEventListener("click", () => {
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify({ action: "leave_queue" }));
    }
  });

  connect();
})();
