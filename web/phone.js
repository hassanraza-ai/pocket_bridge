const $ = id => document.getElementById(id);
const statusText = text => { $("status").textContent = text; };
const preview = $("preview");
let current;
$("display").checked = $("game").checked = false;
for (const mode of ["display", "game"]) {
  $(mode).onchange = () => {
    $(mode === "game" ? "display" : "game").checked = false;
    $("peripherals").hidden = $(mode).checked;
  };
}
$("files").checked = false;
$("files").onchange = () => {
  $("chooseEarly").hidden = !$("files").checked;
  if (!$("files").checked) $("earlyPicker").value = "";
};
$("geo").checked = $("precise").checked = $("battery").checked = false;
$("geo").disabled = !navigator.geolocation;
$("geo").onchange = () => {
  $("precise").disabled = !$("geo").checked;
  if (!$("geo").checked) $("precise").checked = false;
};
$("battery").disabled = !navigator.getBattery;
$("batteryNote").hidden = !!navigator.getBattery;

function stop(reason) {
  const s = current;
  if (!s) return;
  current = null;
  mirror.close();
  clearInterval(s.reports);
  $("game").checked = false;
  $("controller").hidden = true;
  resetController();
  $("display").checked = $("peripherals").hidden = false;
  filePanel.close();
  $("files").checked = false;
  $("chooseEarly").hidden = true;
  $("earlyPicker").value = "";
  $("pad").hidden = $("controlStatus").hidden = true;
  $("precise").disabled = true;
  $("touch").checked = false;
  resetPad();
  clearTimeout(s.deadline);
  clearInterval(s.frames);
  clearInterval(s.powerTimer);
  if (s.watchId !== undefined) navigator.geolocation.clearWatch(s.watchId);
  $("geo").checked = $("precise").checked = $("battery").checked = false;
  clearInterval(s.keepalive);
  if (s.sensor) window.removeEventListener("devicemotion", s.sensor);
  s.stream?.getTracks().forEach(track => track.stop());
  s.context?.close();
  s.socket?.close();
  preview.srcObject = null;
  preview.hidden = true;
  $("settings").hidden = $("start").hidden = false;
  $("active").hidden = true;
  $("stop").hidden = true;
  statusText(reason);
}

function send(s, kind, payload) {
  if (s === current && s.socket.readyState === WebSocket.OPEN &&
      s.socket.bufferedAmount < 128 * 1024) {
    s.socket.send(new Blob([new Uint8Array([kind]), payload]));
  }
}

async function camera(s) {
  preview.srcObject = s.stream;
  preview.hidden = false;
  await preview.play();
  if (current !== s) return;
  const canvas = document.createElement("canvas");
  const hd = $("quality").value === "hd";
  const width = canvas.width = hd ? 1280 : 640;
  const height = canvas.height = hd ? 720 : 480;
  const ctx = canvas.getContext("2d");
  const profile = $("quality").value;
  let quality = { hd: 0.68, auto: 0.74, low: 0.48, high: 0.88 }[profile];
  let clearFrames = 0;
  let busy = false;
  s.frames = setInterval(() => {
    const w = preview.videoWidth, h = preview.videoHeight;
    if (!w || !h) return;
    if (busy || s.socket.bufferedAmount > 32768) {
      // Drop stale frames instead of adding delay to audio and motion.
      if (hd || profile === "auto") quality = Math.max(0.38, quality - 0.08);
      clearFrames = 0;
      return;
    }
    if ((hd || profile === "auto") && ++clearFrames >= 30) {
      quality = Math.min(0.8, quality + 0.03);
      clearFrames = 0;
    }
    const scale = Math.min(width / w, height / h);
    ctx.fillStyle = "black";
    ctx.fillRect(0, 0, width, height);
    ctx.drawImage(preview, (width - w * scale) / 2, (height - h * scale) / 2,
                  w * scale, h * scale);
    busy = true;
    canvas.toBlob(blob => {
      busy = false;
      if (blob && blob.size <= 512 * 1024) send(s, 1, blob);
      else {
        clearFrames = 0;
        quality = Math.max(0.32, quality - 0.12);
      }
    }, "image/jpeg", quality);
  }, 1000 / (hd ? 30 : profile === "low" ? 8 : 15));
}

async function capture(s, video, audio, motion) {
  if (motion) {
    let last = -100;
    s.sensor = e => {
      const now = performance.now();
      if (now - last < 20) return;
      last = now;
      const a = e.accelerationIncludingGravity, r = e.rotationRate;
      send(s, 3, JSON.stringify([now, a?.x, a?.y, a?.z, r?.alpha, r?.beta, r?.gamma]));
    };
    window.addEventListener("devicemotion", s.sensor);
  }
  if (video || audio) {
    const hd = $("quality").value === "hd";
    const stream = await navigator.mediaDevices.getUserMedia({
      video: video && { facingMode: $("lens").value, width: hd ? 1280 : 640,
                        height: hd ? 720 : 480, frameRate: hd ? 30 : 15 },
      audio: audio && { channelCount: 1 }
    });
    if (s !== current) {
      stream.getTracks().forEach(track => track.stop());
      return;
    }
    s.stream = stream;
    stream.getTracks().forEach(track => {
      track.onended = () => { if (s === current) stop("Capture interrupted."); };
    });
    if (video) await camera(s);
    if (audio && current === s) {
      await s.context.audioWorklet.addModule("/pcm.js");
      if (s !== current) return;
      const pcm = new AudioWorkletNode(s.context, "pcm");
      // Keep the processing graph active without monitoring the microphone.
      const silent = s.context.createGain();
      silent.gain.value = 0;
      pcm.connect(silent).connect(s.context.destination);
      pcm.port.onmessage = e => send(s, 2, e.data);
      s.source = s.context.createMediaStreamSource(stream);
      s.source.connect(pcm);
      s.pcm = pcm;
    }
  }
  if (s === current) statusText("Sharing with your computer");
}

$("start").onclick = async () => {
  const code = $("code").value.replace(/\s/g, "").toLowerCase();
  const display = $("display").checked;
  const game = $("game").checked;
  const selected = id => !display && !game && $(id).checked;
  const video = selected("camera"), audio = selected("mic"), motion = selected("motion");
  if (!/^[a-f0-9]{16}$/.test(code)) return statusText("Enter all 16 characters of the code.");
  const files = selected("files");
  const touch = selected("touch"), geo = selected("geo"), battery = selected("battery");
  if (files && touch) return statusText("Use separate sessions for file transfer and pointer control.");
  if (!video && !audio && !motion && !touch && !geo && !battery && !files && !display && !game) return statusText("Choose at least one item.");
  const precise = geo && $("precise").checked;
  const s = current = { touch };
  $("settings").hidden = $("start").hidden = true;
  $("active").textContent = [game && "Gamepad", display && "Receive from PC", video && "Camera", audio && "Microphone", motion && "Motion", touch && "Touchpad",
    geo && (precise ? "Precise location requested" : "Approximate location"), battery && "Battery", files && "Files"]
    .filter(Boolean).join(" · ");
  $("active").hidden = false;
  $("stop").hidden = false;
  statusText("Connecting…");
  try {
    if (motion && !window.DeviceMotionEvent) throw Error("Motion sensors unavailable.");
    const permission = motion && window.DeviceMotionEvent.requestPermission?.();
    if (audio) s.context = new AudioContext({ sampleRate: 48000 });
    const [decision] = await Promise.all([permission, s.context?.resume()]);
    if (permission && decision !== "granted") throw Error("Motion access denied.");
    if (s !== current) return;
    const ws = s.socket = new WebSocket("wss://" + location.host + "/ws");
    const armDeadline = () => {
      clearTimeout(s.deadline);
      s.deadline = setTimeout(() => {
        if (s === current) stop("Connection lost. Sharing stopped.");
      }, 15000);
    };
    armDeadline();
    ws.onopen = () => { if (current === s) ws.send(code); };
    ws.onmessage = async e => {
      if (s !== current) return;
      if (game && e.data === "game:off") return stop("Start the receiver with --gamepad first.");
      if (game && e.data === "game:on") {
        statusText("Gamepad connected");
        $("controller").hidden = false;
        s.reports = setInterval(() => reportController(s), 50);
        reportController(s);
        return;
      }
      if (display && typeof e.data === "string" && e.data.startsWith("display:")) {
        if (e.data === "display:off") return stop("Enable --display on the receiver first.");
        if (e.data.startsWith("display:offer:")) {
          await mirror.receive(ws, e.data.slice(14), statusText, stop);
        }
        return;
      }
      if (files && typeof e.data === "string" && e.data.startsWith("files:")) {
        if (e.data === "files:off") {
          filePanel.unavailable("File transfers are disabled on this PC.");
          if (!video && !audio && !motion && !geo && !battery) stop("Start the receiver with --files first.");
        } else filePanel.connect(e.data.slice(6));
        return;
      }
      if (touch && (e.data === "touch:on" || e.data === "touch:off")) {
        resetPad();
        s.granted = e.data === "touch:on";
        $("pad").hidden = !s.granted;
        $("controlStatus").textContent = s.granted ? "Pointer control enabled" : "Pointer control unavailable or revoked.";
        if (!s.granted && !video && !audio && !motion && !geo && !battery) stop("Touchpad disabled, denied or revoked.");
        return;
      }
      if (e.data === "pong" && s.keepalive) {
        armDeadline();
        return;
      }
      if (e.data !== "ready" || s.keepalive) return;
      armDeadline();
      $("code").value = "";
      s.keepalive = setInterval(() => {
        if (ws.readyState === WebSocket.OPEN) ws.send("ping");
      }, 5000);
      try {
        if (game) {
          statusText("Allow gamepad input on the computer to continue.");
          ws.send("game:request");
          return;
        }
        if (display) {
          statusText("Choose what to share on the computer.");
          ws.send("display:request");
          return;
        }
        await capture(s, video, audio, motion);
        if (files && s === current) ws.send("files:request");
        if (geo && s === current) {
          s.watchId = navigator.geolocation.watchPosition(({ coords }) => {
            const { latitude, longitude, accuracy } = coords;
            const fix = precise ? [latitude, longitude, accuracy] :
              [Math.round(latitude * 100) / 100, Math.round(longitude * 100) / 100, Math.max(1000, accuracy)];
            send(s, 5, JSON.stringify(fix));
          }, () => {
            if (current === s) stop("Location unavailable or denied. Uncheck it to try again.");
          }, { maximumAge: 0, enableHighAccuracy: precise });
        }
        if (battery && s === current) {
          const power = await navigator.getBattery();
          if (s !== current) return;
          const report = () => send(s, 6, new Uint8Array([Math.round(power.level * 100), +power.charging]));
          report();
          s.powerTimer = setInterval(report, 15000);
        }
        if (touch && s === current) {
          $("controlStatus").hidden = false;
          $("controlStatus").textContent = "Allow pointer control on the PC to continue.";
          ws.send("touch:request");
        }
      } catch (err) {
        if (s === current) stop("Capture failed. " + err.message);
      }
    };
    ws.onclose = e => {
      if (s === current && game && s.keepalive) return stop("Gamepad disconnected, unavailable or denied.");
      if (s === current) stop(e.code === 1008 ? "Check the current pairing code." : "Disconnected.");
    };
  } catch (err) {
    if (current === s) stop(err.message);
  }
};

$("stop").onclick = () => stop("Sharing stopped.");
window.addEventListener("pagehide", () => stop("Sharing stopped."));
document.addEventListener("visibilitychange", () => {
  if (document.hidden) stop("Sharing stopped while hidden.");
});

const fingers = new Map();
let scrollY = 0, lastScroll = -Infinity, residualX = 0, residualY = 0;
const surface = $("surface");
$("padSpeed").oninput = () => { $("speedValue").value = $("padSpeed").value + "×"; };
$("deadZone").oninput = () => { $("deadValue").value = $("deadZone").value + "%"; };
$("padSpeed").oninput();
$("deadZone").oninput();

function resetPad() {
  fingers.clear();
  scrollY = residualX = residualY = 0;
  lastScroll = -Infinity;
}

function pointer(action, x = 0, y = 0) {
  if (current?.granted) send(current, 4, new Int8Array([action, x, y]));
}

surface.oncontextmenu = e => e.preventDefault();
surface.onpointerdown = e => {
  if (!current?.granted || fingers.size >= 2) return;
  e.currentTarget.setPointerCapture(e.pointerId);
  fingers.set(e.pointerId, {x: e.clientX, y: e.clientY});
  scrollY = residualX = residualY = 0;
};
surface.onpointermove = e => {
  const point = fingers.get(e.pointerId);
  if (!point || !current?.granted) return;
  const dx = e.clientX - point.x, dy = e.clientY - point.y;
  point.x = e.clientX;
  point.y = e.clientY;
  if (fingers.size === 2) {
    scrollY += dy / 2;
    const now = performance.now();
    if (Math.abs(scrollY) >= 24 && now - lastScroll >= 90) {
      pointer(1, 0, -Math.sign(scrollY));
      lastScroll = now;
      scrollY = 0;
    }
    return;
  }
  const speed = $("padSpeed").valueAsNumber;
  const step = value => Math.max(-80, Math.min(80, Math.trunc(value)));
  residualX += dx * speed;
  residualY += dy * speed;
  const x = step(residualX), y = step(residualY);
  residualX %= 1;
  residualY %= 1;
  if (x || y) pointer(0, x, y);
};
surface.onpointerup = surface.onpointercancel = surface.onlostpointercapture = e => {
  if (fingers.has(e.pointerId)) resetPad();
};
$("left").onclick = () => pointer(2);
$("right").onclick = () => pointer(3);
$("up").onclick = () => pointer(1, 0, 1);
$("down").onclick = () => pointer(1, 0, -1);


const held = new Map();
const stick = $("stick");
let stickPointer, axisX = 0, axisY = 0;
function reportController(s) {
  if (!s?.reports || current !== s) return;
  let mask = 0;
  for (const key of held.values()) mask |= Number(key.dataset.key);
  if (s.socket.bufferedAmount > 512) return stop("Gamepad connection stalled.");
  send(s, 7, new Int8Array([mask, axisX, axisY]));
}

function resetController() {
  for (const key of held.values()) key.classList.remove("held");
  held.clear();
  stickPointer = undefined;
  axisX = axisY = 0;
  stick.firstElementChild.style.transform = "";
}

$("controller").oncontextmenu = e => e.preventDefault();
for (const key of document.querySelectorAll("[data-key]")) {
  key.onpointerdown = e => {
    if (!current?.reports) return;
    key.setPointerCapture(e.pointerId);
    held.set(e.pointerId, key);
    key.classList.add("held");
    reportController(current);
  };
  key.onlostpointercapture = key.onpointerup = key.onpointercancel = e => {
    if (!held.delete(e.pointerId)) return;
    if (![...held.values()].includes(key)) key.classList.remove("held");
    reportController(current);
  };
}
stick.onpointerdown = e => {
  if (stickPointer !== undefined || !current?.reports) return;
  stick.setPointerCapture(e.pointerId);
  stickPointer = e.pointerId;
  stick.onpointermove(e);
  reportController(current);
};
stick.onpointermove = e => {
  if (e.pointerId !== stickPointer) return;
  const box = stick.getBoundingClientRect();
  const radius = box.width * .32;
  const x = e.clientX - box.left - box.width / 2;
  const y = e.clientY - box.top - box.height / 2;
  const distance = Math.hypot(x, y);
  const threshold = $("deadZone").valueAsNumber / 100;
  const magnitude = Math.min(1, Math.max(0, (distance / Math.max(radius, 1) - threshold) / (1 - threshold)));
  const scale = distance ? magnitude / distance : 0;
  axisX = Math.round(127 * x * scale);
  axisY = Math.round(127 * y * scale);
  stick.firstElementChild.style.transform = "translate(" + (radius * x * scale) + "px," + (radius * y * scale) + "px)";
};
stick.onlostpointercapture = stick.onpointerup = stick.onpointercancel = e => {
  if (e.pointerId !== stickPointer) return;
  stickPointer = undefined;
  axisX = axisY = 0;
  stick.firstElementChild.style.transform = "";
  reportController(current);
};
window.addEventListener("blur", () => {
  if (current?.reports) {
    resetController();
    reportController(current);
  }
});
