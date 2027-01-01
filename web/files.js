// File contents never enter the media socket. Only display peer text as text.
const filePanel = (() => {
  const el = id => document.getElementById(id);
  let socket, token, selected, outgoing, incoming, chunks = [], offset = 0, download;
  const status = text => { el("fileStatus").textContent = text; };
  const visible = (...ids) => {
    for (const id of ["picker", "offer", "accept", "decline", "fileProgress", "save", "cancelFile"])
      el(id).hidden = !ids.includes(id);
  };

  function clear() {
    URL.revokeObjectURL(download);
    download = null;
    el("save").removeAttribute("href");
    el("save").removeAttribute("download");
    el("save").textContent = "Save file";
    el("picker").value = "";
    el("fileProgress").value = 0;
    selected = outgoing = incoming = null;
    offset = 0;
    chunks = [];
  }

  function reset(reason) {
    clear();
    visible("picker", "offer", "cancelFile");
    status(reason);
  }

  function close() {
    const previous = socket;
    socket = null;
    token = null;
    previous?.close();
    clear();
    visible();
    status("");
    el("transfer").hidden = true;
  }

  function unavailable(reason) {
    clear();
    visible();
    el("transfer").hidden = false;
    status(reason);
  }

  function send(text) {
    if (socket?.readyState === WebSocket.OPEN) socket.send(text);
  }

  function connect(key) {
    if (!key) return close();
    if (key === token) return;
    close();
    token = key;
    el("transfer").hidden = false;
    status("Waiting for the other browser…");
    visible("cancelFile");
    const scheme = location.protocol === "https:" ? "wss://" : "ws://";
    const ws = socket = new WebSocket(scheme + location.host + "/files");
    ws.binaryType = "arraybuffer";
    ws.onopen = () => { if (ws === socket) ws.send(key); };
    ws.onclose = () => {
      if (ws !== socket) return;
      socket = null;
      unavailable("File channel closed. Pair again for another transfer.");
    };
    ws.onmessage = e => {
      if (ws !== socket) return;
      if (e.data === "ready") {
        reset("Choose a file to offer or wait for an offer.");
        const early = el("earlyPicker");
        if (early?.files.length) {
          // The input's FileList can change when the original field is cleared.
          selected = early.files[0];
          early.value = "";
          status("Selected · " + selected.name);
        }
        return;
      }
      if (e.data === "declined") return reset("The recipient declined.");
      if (e.data === "done") return reset("Received by the other browser.");
      if (e.data === "next" && outgoing) {
        const block = outgoing.slice(offset, offset + 65536);
        offset += block.size;
        status("Sending " + outgoing.name);
        send(block);
        el("fileProgress").value = offset;
        return;
      }
      if (e.data instanceof ArrayBuffer && incoming) {
        chunks.push(e.data);
        offset += e.data.byteLength;
        el("fileProgress").value = offset;
        if (offset === incoming.size) {
          const name = incoming.name;
          const blob = new Blob(chunks, {type: "application/octet-stream"});
          clear();
          download = URL.createObjectURL(blob);
          el("save").download = name;
          el("save").href = download;
          el("save").textContent = "Save " + name;
          visible("save", "cancelFile");
          status("Received. Save or close before ending the session.");
        }
        send("received");
        return;
      }
      if (typeof e.data === "string" && e.data.startsWith("{")) {
        if (download || outgoing) {
          send("decline");
          return;
        }
        incoming = JSON.parse(e.data);
        status("Incoming file · " + incoming.name + " · " + incoming.size + " bytes");
        visible("accept", "decline", "cancelFile");
      }
    };
  }

  el("picker").onchange = () => {
    selected = el("picker").files[0];
    status(selected ? "Selected · " + selected.name : "Choose a file to offer or wait for an offer.");
  };
  el("offer").onclick = () => {
    const file = selected;
    if (!file || file.size < 1 || file.size > 32 * 1024 * 1024)
      return status("Choose a nonempty file up to 32 MiB.");
    outgoing = file;
    el("fileProgress").max = file.size;
    visible("fileProgress", "cancelFile");
    status("Waiting for approval · " + file.name);
    send(JSON.stringify({name: file.name, size: file.size}));
  };
  el("accept").onclick = () => {
    el("fileProgress").max = incoming.size;
    status("Receiving " + incoming.name);
    visible("fileProgress", "cancelFile");
    send("accept");
  };
  el("decline").onclick = () => { send("decline"); reset("Declined."); };
  el("save").onclick = () => {
    // Leave the blob URL available until the browser starts the download.
    const saved = download;
    setTimeout(() => { if (download === saved) reset("Save requested."); }, 1500);
  };
  el("cancelFile").onclick = () => socket?.close();
  window.addEventListener("pagehide", close);
  return {connect, close, unavailable};
})();
