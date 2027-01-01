// Local WebRTC. No external gathering or relay services.
const mirror = (() => {
  const el = id => document.getElementById(id);
  let active = null;
  const release = stream => stream?.getTracks().forEach(track => track.stop());

  function close() {
    const s = active;
    active = null;
    if (!s) return;
    clearTimeout(s.timer);
    release(s.stream);
    s.pc?.close();
    if (s.panel) s.panel.hidden = true;
    if (s.player) {
      s.player.srcObject = null;
      s.player.muted = true;
      el("sound").hidden = el("expand").hidden = el("volumePanel").hidden = true;
      el("volume").oninput = null;
      s.player.controls = false;
      el("sound").textContent = "Enable sound";
    }
  }

  function finish(s) {
    if (active !== s) return;
    close();
    if (s.stop) s.stop("PC stream ended. Pair again to retry.");
    else if (s.ws.readyState === WebSocket.OPEN) s.ws.send("stop");
  }

  function createPeer(s) {
    const pc = s.pc = new RTCPeerConnection({iceServers: []});
    s.timer = setTimeout(() => finish(s), 25000);
    pc.onconnectionstatechange = () => {
      if (pc.connectionState === "connected") clearTimeout(s.timer);
      if (["failed", "closed", "disconnected"].includes(pc.connectionState)) finish(s);
    };
    return pc;
  }

  async function localDescription(pc, description) {
    await pc.setLocalDescription(description);
    if (pc.iceGatheringState !== "complete") {
      await new Promise((resolve, reject) => {
        const timer = setTimeout(() => reject(Error("No local route")), 8000);
        pc.onicegatheringstatechange = () => {
          if (pc.iceGatheringState === "complete") {
            clearTimeout(timer);
            resolve();
          }
        };
      });
    }
    return pc.localDescription.sdp;
  }

  function present(ws, id) {
    if (!id) return close();
    if (active?.id === id) return;
    close();
    const s = active = {ws, id, panel: el("present")};
    const choose = el("chooseDisplay"), mode = el("displayMode"), note = el("displayStatus");
    s.panel.hidden = false;
    mode.value = "video";
    mode.disabled = choose.disabled = false;
    note.textContent = "Only choose content you want the paired phone to see or hear.";
    if (!navigator.mediaDevices?.getDisplayMedia || !window.RTCPeerConnection) {
      note.textContent = "This browser cannot share the display.";
      choose.disabled = true;
      return;
    }
    choose.onclick = async () => {
      if (active !== s) return;
      const option = mode.value;
      mode.disabled = choose.disabled = true;
      try {
        const stream = await navigator.mediaDevices.getDisplayMedia({
          video: { frameRate: {ideal: 24}, width: {ideal: 1280} },
          audio: option !== "video"
        });
        if (active !== s) return release(stream);
        s.stream = stream;
        for (const track of stream.getTracks()) {
          if ((track.kind === "video" && option === "audio") ||
              (track.kind === "audio" && option === "video")) {
            track.stop();
            stream.removeTrack(track);
          }
        }
        const tracks = stream.getTracks().filter(t => t.readyState === "live");
        if (!tracks.length || (option !== "video" && !stream.getAudioTracks().length)) {
          release(stream);
          note.textContent = "No shared audio. Choose a tab with audio enabled, or select screen only.";
          mode.disabled = choose.disabled = false;
          return;
        }
        const pc = createPeer(s);
        for (const track of tracks) {
          track.onended = () => finish(s);
          pc.addTransceiver(track, {direction: "sendonly", streams: [stream]});
        }
        const sdp = await localDescription(pc, await pc.createOffer());
        if (s !== active) return;
        ws.send("display:offer:" + id + ":" + sdp);
        note.textContent = "Connecting…";
        pc.oniceconnectionstatechange = () => {
          if (active === s && ["connected", "completed"].includes(pc.iceConnectionState)) {
            note.textContent = "Sharing " + tracks.map(t => t.kind).join(" and ") + " with your phone.";
          }
        };
      } catch (error) {
        if (s !== active) return;
        release(s.stream);
        if (s.pc) return finish(s);
        mode.disabled = choose.disabled = false;
        note.textContent = "No source shared. Choose a source to try again.";
      }
    };
  }

  async function answer(id, sdp) {
    const s = active;
    if (!s?.pc || s.id !== id) return;
    try { await s.pc.setRemoteDescription({type: "answer", sdp}); }
    catch { finish(s); }
  }

  async function receive(ws, sdp, status, stop) {
    close();
    const player = el("remote");
    const s = active = {ws, player, stop, panel: el("watch"), stream: new MediaStream()};
    s.panel.hidden = false;
    player.muted = true;
    const volume = el("volume");
    volume.value = "60";
    function applyVolume() {
      const desired = volume.valueAsNumber / 100;
      try { player.volume = desired; } catch { /* Hardware-only volume on some phones. */ }
      el("volumeValue").textContent = Math.round(player.volume * 100) + "%";
      el("volumePanel").hidden = !s.stream.getAudioTracks().length ||
        Math.abs(player.volume - desired) > .01;
    }
    volume.oninput = applyVolume;
    player.srcObject = s.stream;
    status("Connecting to the PC stream…");
    try {
      const pc = createPeer(s);
      pc.ontrack = event => {
        if (active !== s) return;
        s.stream.addTrack(event.track);
        event.track.onended = () => finish(s);
        player.hidden = !s.stream.getVideoTracks().length;
        el("expand").hidden = player.hidden || !(player.requestFullscreen || player.webkitEnterFullscreen);
        el("sound").hidden = !s.stream.getAudioTracks().length;
        applyVolume();
        event.track.onunmute = () => {
          if (active === s) status("Receiving from your computer");
        };
        player.play().catch(() => {
          if (active === s) player.controls = true;
        });
      };
      el("sound").onclick = async () => {
        player.muted = !player.muted;
        try { await player.play(); } catch { player.muted = true; }
        el("sound").textContent = player.muted ? "Enable sound" : "Mute";
      };
      el("expand").onclick = () => {
        if (player.requestFullscreen) player.requestFullscreen().catch(() => {});
        else player.webkitEnterFullscreen?.();
      };
      await pc.setRemoteDescription({type: "offer", sdp});
      const response = await localDescription(pc, await pc.createAnswer());
      if (active === s) ws.send("display:answer:" + response);
    } catch { finish(s); }
  }

  window.addEventListener("pagehide", close);
  return {present, answer, receive, close};
})();
