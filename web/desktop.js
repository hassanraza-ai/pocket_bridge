const $ = id => document.getElementById(id);
const socket = new WebSocket("ws://" + location.host + "/ws");
let frame, request, control;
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

let lastDevices;
function clearPreview() {
  lastDevices = undefined;
  clearTraces();
  $("deviceStatus").hidden = true;
  $("systemStatus").hidden = true;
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
    $("setup").textContent = (event.setup || []).join(" ");
    $("setup").hidden = !event.setup?.length;
    filePanel.connect(event.fileToken);
    mirror.present(socket, event.display);
    control = event.game ? "game" : "touch";
    const grant = event.game || event.touch;
    const allowed = grant === "active";
    request = allowed ? null : grant;
    $("consent").hidden = !grant;
    $("prompt").textContent = event.game
      ? (allowed ? "Gamepad connected" : "Allow a virtual gamepad?")
      : (allowed ? "Phone controls the pointer" : "Allow touchpad control?");
    $("scope").textContent = event.game
      ? "The phone can control apps that accept gamepad input. Close this tab to revoke access."
      : "This lets the paired phone move, scroll and click anywhere on this computer.";
    $("allow").hidden = allowed;
    $("deny").textContent = allowed ? "Revoke control" : "Deny";
    $("pair").hidden = !idle;
    $("live").hidden = idle || event.standby || !!event.display || !!event.game;
    $("stop").hidden = idle;
    const tether = event.transport === "tether";
    $("stop").textContent = event.standby ? "Disconnect" : "Stop sharing";
    const wired = event.transport === "usb";
    $("route").textContent = tether ? "USB TETHER" : wired ? "DIRECT USB" : "LOCAL NETWORK";
    $("medium").textContent = tether ? "ANDROID  /  USB TETHERING" : wired ? "ANDROID  /  USB CABLE" : "TETHERING  /  WI-FI";
    $("scanTip").textContent = tether
      ? "Scan with PocketBridge on Android. Enter the code and enable automatic reconnect to remember this PC."
      : wired
      ? "Open PocketBridge USB Test on Android and tap Scan computer QR."
      : "Use Scan computer QR in the app, or open the address in a browser with trusted HTTPS.";
    $("usbTip").hidden = !wired && !tether;
    $("connectionTip").textContent = tether
      ? "Leave USB tethering on for mobile internet. No USB debugging or ADB required."
      : "Keep the cable connected. Choose devices on the phone and tap Start sharing.";
    $("status").classList.toggle("error", !!event.rejected && idle);
    $("status").textContent = event.standby ? "Phone connected · Choose what to share on Android" : !idle ? "Phone connected" : event.rejected
      ? "Phone reached this PC. Pairing failed. Enter the current code and retry."
      : tether ? (event.remembered ? "Waiting for your trusted phone · Open PocketBridge" : "USB tether ready · Pair your phone")
      : wired ? "USB tunnel ready · Waiting for phone" : "Waiting for phone";
    $("url").hidden = wired;
    $("url").textContent = wired ? "" : event.url;
    $("manual").hidden = !event.pairing?.match(/\/#(?:pb1|usb1|pbt1)=/);
    $("payload").value = event.pairing ?? "";
    if (!idle) $("manual").open = false;
    $("copy").textContent = "Copy pairing address";
    $("code").textContent = idle ? event.code.match(/.{4}/g).join(" ") : "";
    resetCounters();
    $("fps").textContent = $("rate").textContent = $("hz").textContent = "—";
    if (idle) clearPreview();
  }
  if (event.answer) mirror.answer(event.displayId, event.answer);
  if (event.displayError) mirror.close();
  if (event.deviceDrops) {
    const {video, audio} = event.deviceDrops;
    const active = [];
    const elapsed = event.measuredAt - lastDevices?.measuredAt;
    const rate = (channel, unit) => {
      if (!(elapsed > 0) || event.delivered[channel] < lastDevices.delivered[channel]) return " starting";
      const count = event.delivered[channel] - lastDevices.delivered[channel];
      return count ? " " + (count / elapsed).toFixed(1) + " " + unit : " waiting";
    };
    if (event.delivered?.video && !event.unavailable.includes("video"))
      active.push("Virtual camera" + rate("video", "fps"));
    if (event.delivered?.audio && !event.unavailable.includes("audio"))
      active.push("Microphone output" + rate("audio", "blocks/s"));
    lastDevices = event;
    $("systemStatus").textContent = active.join(" · ");
    $("systemStatus").hidden = !active.length;
    const warnings = [];
    if (event.unavailable.length) warnings.push("Reconnect to retry " + event.unavailable.join(" and ") + " output.");
    if (video || audio) warnings.push("Slow device skipped " + video + " frames and " + audio + " audio blocks.");
    $("deviceStatus").textContent = warnings.join(" ");
    $("deviceStatus").hidden = !warnings.length;
  }
  if ("peak" in event) $("level").value = event.peak;
  if (event.sensorOff === "location" || event.sensorOff === "battery") clearReading(event.sensorOff);
  if (event.sensorOff === "motion") {
    clearTraces();
    $("acc").textContent = $("rot").textContent = "—";
  }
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
    if (historyPoints.length === 512) historyPoints.shift();
    historyPoints.push({ time: performance.now(), values: event.motion });
    $("traces").hidden = false;
    $("acc").textContent = axes(event.motion.slice(1, 4));
    $("rot").textContent = axes(event.motion.slice(4));
  }
};

$("stop").onclick = () => { mirror.close(); socket.send("stop"); };
socket.onclose = () => {
  mirror.close();
  filePanel.close();
  clearPreview();
  $("consent").hidden = true;
  $("pair").hidden = $("live").hidden = $("stop").hidden = true;
  $("status").textContent = "Receiver unavailable. Restart it and refresh.";
};

$("allow").onclick = () => {
  if (request) socket.send(control + ":allow:" + request);
};
$("deny").onclick = () => socket.send(control + ":deny");

// Use reception time for the horizontal axis. Phone timestamps use another clock.
const historyPoints = [];
const plot = $("plot");
const ctx = plot.getContext("2d");
const colors = ["#72e6c3", "#ffbd79", "#a9b9ff"];

function clearTraces() {
  historyPoints.length = 0;
  $("traces").hidden = true;
  $("acc").textContent = $("rot").textContent = "—";
  ctx.clearRect(0, 0, plot.width, plot.height);
}

function drawTraces() {
  if (!historyPoints.length) return;
  const now = performance.now();
  while (historyPoints.length && now - historyPoints[0].time > 5000) historyPoints.shift();
  if (!historyPoints.length) return clearTraces();
  const offset = Number($("traceMode").value);
  const labels = offset === 1 ? ["X", "Y", "Z"] : ["Alpha", "Beta", "Gamma"];
  const { width, height } = plot;
  let bound = offset === 1 ? 12 : 90;
  for (const point of historyPoints) {
    for (let i = 0; i < 3; ++i) {
      bound = Math.max(bound, Math.ceil(Math.abs(point.values[offset + i] ?? 0)));
    }
  }
  $("range").textContent = "±" + bound + (offset === 1 ? " m/s²" : " °/s");
  ctx.clearRect(0, 0, width, height);
  ctx.fillStyle = "#314158";
  ctx.fillRect(0, height / 2, width, 2);
  for (let i = 1; i <= 4; i++) ctx.fillRect(i * width / 5, 0, 2, height);
  for (let i = 0; i < 3; ++i) {
    $("axis" + i).textContent = labels[i];
    ctx.strokeStyle = colors[i];
    ctx.lineWidth = 4;
    ctx.beginPath();
    let lastTime = -Infinity;
    for (const { time, values } of historyPoints) {
      const value = values[offset + i];
      if (value === null) {
        lastTime = -Infinity;
        continue;
      }
      const x = width * (1 - (now - time) / 5000);
      const y = height * (0.5 - 0.46 * value / bound);
      if (time - lastTime > 250) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
      lastTime = time;
    }
    ctx.stroke();
  }
}
setInterval(drawTraces, 100);

$("copy").onclick = async () => {
  const field = $("payload");
  if (!field.value) return;
  try {
    await navigator.clipboard.writeText(field.value);
    $("copy").textContent = "Address copied";
  } catch {
    field.select();
    $("copy").textContent = "Selected · Copy manually";
  }
};
