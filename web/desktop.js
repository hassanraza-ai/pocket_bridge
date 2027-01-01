const $ = id => document.getElementById(id);
const socket = new WebSocket("ws://" + location.host + "/ws");
let frame, request;
let videoCount = 0, jpegBytes = 0, motionCount = 0, last = performance.now();

function resetCounters() {
  videoCount = jpegBytes = motionCount = 0;
  last = performance.now();
}

setInterval(() => {
  if ($("live").hidden) return;
  const seconds = (performance.now() - last) / 1000;
  if (seconds < 0.5) return;
  $("fps").textContent = (videoCount / seconds).toFixed(1);
  $("rate").textContent = (jpegBytes * 8 / 1e6 / seconds).toFixed(2);
  $("hz").textContent = (motionCount / seconds).toFixed(1);
  resetCounters();
}, 1000);

const expiry = new Map();

function clearReading(id) {
  clearTimeout(expiry.get(id));
  $(id).textContent = "";
  $(id + "Row").hidden = true;
}

function showReading(id, text) {
  clearReading(id);
  $(id).textContent = text;
  $(id + "Row").hidden = false;
  expiry.set(id, setTimeout(() => clearReading(id), 60000));
}

function clearPreview() {
  clearReading("location");
  clearReading("battery");
  URL.revokeObjectURL(frame);
  $("preview").hidden = true;
  $("preview").removeAttribute("src");
  $("level").value = 0;
  $("acc").textContent = $("rot").textContent = "—";
}

const axes = values => values.map(v => v == null ? "—" : v.toFixed(2)).join("  ");

socket.onmessage = ({ data }) => {
  if (data instanceof Blob) {
    videoCount++;
    jpegBytes += data.size;
    URL.revokeObjectURL(frame);
    frame = URL.createObjectURL(data.slice(0, data.size, "image/jpeg"));
    $("preview").src = frame;
    $("preview").hidden = false;
    return;
  }
  const event = JSON.parse(data);
  if ("code" in event) {
    const idle = !!event.code;
    const allowed = event.touch === "active";
    request = allowed ? null : event.touch;
    $("consent").hidden = !event.touch;
    $("prompt").textContent = allowed ? "Phone controls the pointer" : "Allow touchpad control?";
    $("allow").hidden = allowed;
    $("deny").textContent = allowed ? "Revoke control" : "Deny";
    $("pair").hidden = !idle;
    $("live").hidden = $("stop").hidden = idle;
    $("status").textContent = idle ? "Waiting for phone" : "Phone connected";
    $("url").textContent = event.url;
    $("code").textContent = idle ? event.code.match(/.{4}/g).join(" ") : "";
    resetCounters();
    $("fps").textContent = $("rate").textContent = $("hz").textContent = "—";
    if (idle) clearPreview();
  }
  if ("peak" in event) $("level").value = event.peak;
  if (event.location) {
    const [lat, lon, accuracy] = event.location;
    showReading("location", lat.toFixed(5) + ", " + lon.toFixed(5) + " · ±" + Math.ceil(accuracy) + " m");
  }
  if (event.battery) {
    const [level, charging] = event.battery;
    showReading("battery", level + "% · " + (charging ? "Charging" : "On battery"));
  }
  if (event.motion) {
    motionCount++;
    $("acc").textContent = axes(event.motion.slice(1, 4));
    $("rot").textContent = axes(event.motion.slice(4));
  }
};

$("stop").onclick = () => socket.send("stop");
socket.onclose = () => {
  clearPreview();
  $("consent").hidden = true;
  $("pair").hidden = $("live").hidden = $("stop").hidden = true;
  $("status").textContent = "Receiver unavailable. Restart it and refresh.";
};

$("allow").onclick = () => {
  if (request) socket.send("touch:allow:" + request);
};
$("deny").onclick = () => socket.send("touch:deny");
