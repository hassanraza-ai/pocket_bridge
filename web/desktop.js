const $ = id => document.getElementById(id);
const socket = new WebSocket("ws://" + location.host + "/ws");
let frame;

function clearPreview() {
  URL.revokeObjectURL(frame);
  $("preview").hidden = true;
  $("preview").removeAttribute("src");
  $("level").value = 0;
  $("acc").textContent = $("rot").textContent = "—";
}

const axes = values => values.map(v => v == null ? "—" : v.toFixed(2)).join("  ");

socket.onmessage = ({ data }) => {
  if (data instanceof Blob) {
    URL.revokeObjectURL(frame);
    frame = URL.createObjectURL(data.slice(0, data.size, "image/jpeg"));
    $("preview").src = frame;
    $("preview").hidden = false;
    return;
  }
  const event = JSON.parse(data);
  if ("code" in event) {
    const idle = !!event.code;
    $("pair").hidden = !idle;
    $("live").hidden = $("stop").hidden = idle;
    $("status").textContent = idle ? "Waiting for phone" : "Phone connected";
    $("url").textContent = event.url;
    $("code").textContent = idle ? event.code.match(/.{4}/g).join(" ") : "";
    if (idle) clearPreview();
  }
  if ("peak" in event) $("level").value = event.peak;
  if (event.motion) {
    $("acc").textContent = axes(event.motion.slice(1, 4));
    $("rot").textContent = axes(event.motion.slice(4));
  }
};

$("stop").onclick = () => socket.send("stop");
socket.onclose = () => {
  clearPreview();
  $("pair").hidden = $("live").hidden = $("stop").hidden = true;
  $("status").textContent = "Receiver unavailable. Restart it and refresh.";
};
