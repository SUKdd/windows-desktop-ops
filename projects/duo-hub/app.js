/* MacBook Duo Windows — hinge-angle liquid glass preview */
const $ = (id) => document.getElementById(id);

const state = {
  angle: 0,
  endAngle: Number(localStorage.getItem('duo.endAngle') || 130),
  depth: 1.0,
  frost: 0.70,
  bright: 1.05,
  compare: false,
  uiHidden: false,
  hasImage: false,
  camOn: false,
  camDriving: false,
  camMetric: null,
  camMetricEma: null,
  camOpenRef: Number(localStorage.getItem('duo.camOpen') || ''),
  camClosedRef: Number(localStorage.getItem('duo.camClosed') || ''),
};

const els = {
  bg: $('bg'),
  glass: $('glass'),
  scene: $('scene'),
  panel: $('panel'),
  welcome: $('welcome'),
  controls: $('controls'),
  fileInput: $('fileInput'),
  angle: $('angle'),
  endAngle: $('endAngle'),
  depth: $('depth'),
  frost: $('frost'),
  bright: $('bright'),
  angleVal: $('angleVal'),
  endVal: $('endVal'),
  depthVal: $('depthVal'),
  frostVal: $('frostVal'),
  brightVal: $('brightVal'),
  hudAngle: $('hudAngle'),
  hudEnd: $('hudEnd'),
  hudMode: $('hudMode'),
  importHint: $('importHint'),
  compareVeil: $('compareVeil'),
  camVideo: $('camVideo'),
  camCanvas: $('camCanvas'),
  camDebug: $('camDebug'),
  camStatus: $('camStatus'),
  btnCam: $('btnCam'),
  btnCamCalOpen: $('btnCamCalOpen'),
  btnCamCalClosed: $('btnCamCalClosed'),
};

function clamp(n, a, b) { return Math.max(a, Math.min(b, n)); }

/** 0° = almost closed (minimal glass), toward endAngle = fully open (max glass) */
function openRatio() {
  const end = Math.max(1, state.endAngle);
  return clamp(state.angle / end, 0, 1.25);
}

function applyEffect() {
  const t = openRatio();
  const depth = state.depth;
  const frost = state.frost;

  // Perspective “lid opening”: more open => flatter; closed => more foreshortened.
  // Map so 0° feels nearly flat/closed with almost no floating glass,
  // and full open shows strong liquid-glass layering.
  const tilt = (1 - clamp(t, 0, 1)) * 42 * depth; // deg
  const scale = 0.92 + clamp(t, 0, 1) * 0.08;
  const lift = (1 - clamp(t, 0, 1)) * 18 * depth;

  els.bg.style.transform =
    `translateY(${lift * 0.15}px) scale(${scale}) rotateX(${tilt}deg) translateZ(0)`;
  els.bg.style.filter =
    `brightness(${(0.92 + t * 0.12).toFixed(3)}) contrast(${(0.98 + t * 0.08).toFixed(3)}) saturate(${(1 + t * 0.15).toFixed(3)})`;

  const glassOpacity = state.compare ? 0 : clamp(t * 1.05, 0, 1) * (0.35 + frost * 0.65);
  const blurPx = state.compare ? 0 : frost * 18 * clamp(t, 0, 1);
  const glassTilt = tilt * 0.18;

  els.glass.style.opacity = String(glassOpacity);
  els.glass.style.backdropFilter = `blur(${blurPx.toFixed(1)}px) saturate(1.25) brightness(${state.bright})`;
  els.glass.style.webkitBackdropFilter = `blur(${blurPx.toFixed(1)}px) saturate(1.25) brightness(${state.bright})`;
  els.glass.style.transform = `translateZ(40px) rotateX(${glassTilt * 0.25}deg)`;
  els.glass.style.background = `
    linear-gradient(180deg,
      rgba(255,255,255,${0.02 + t * 0.08}) 0%,
      rgba(255,255,255,${0.05 + t * 0.12}) 35%,
      rgba(170,220,255,${0.08 + t * 0.18}) 60%,
      rgba(255,255,255,${0.02 + t * 0.06}) 100%),
    radial-gradient(120% 80% at 50% 0%, rgba(255,255,255,${0.08 + t * 0.18}), transparent 55%)`;

  // Floating “function layer” sheen — stronger when open
  els.scene.style.boxShadow = `
    0 ${20 + t * 20}px ${40 + t * 40}px rgba(0,0,0,${0.35 + t * 0.15}),
    0 0 0 1px rgba(255,255,255,${0.08 + t * 0.08}) inset`;

  els.hudAngle.textContent = `${Math.round(state.angle)}°`;
  els.hudEnd.textContent = `${Math.round(state.endAngle)}°`;
  els.hudMode.textContent = state.compare
    ? '原图'
    : (state.camDriving ? '摄像头' : '液态玻璃');

  els.angleVal.textContent = `${Math.round(state.angle)}°`;
  els.endVal.textContent = `${Math.round(state.endAngle)}°`;
  els.depthVal.textContent = state.depth.toFixed(2);
  els.frostVal.textContent = state.frost.toFixed(2);
  els.brightVal.textContent = state.bright.toFixed(2);

  els.compareVeil.classList.toggle('hidden', !state.compare);
}

function loadImageFromFile(file) {
  if (!file) return;
  const url = URL.createObjectURL(file);
  els.bg.onload = () => {
    state.hasImage = true;
    els.welcome.classList.add('hidden');
    els.controls.classList.remove('hidden');
    els.importHint.textContent = `已载入：${file.name}`;
    applyEffect();
  };
  els.bg.src = url;
}

function loadDemoDesktop() {
  // Procedural “desktop” so the demo works with no image file.
  const c = document.createElement('canvas');
  c.width = 1600;
  c.height = 1000;
  const g = c.getContext('2d');
  const grad = g.createLinearGradient(0, 0, 1600, 1000);
  grad.addColorStop(0, '#0b1c33');
  grad.addColorStop(0.45, '#143356');
  grad.addColorStop(1, '#1d4f7a');
  g.fillStyle = grad;
  g.fillRect(0, 0, 1600, 1000);

  // soft blobs
  for (const [x, y, r, a] of [[300, 200, 280, 0.18], [1200, 700, 320, 0.14], [900, 180, 200, 0.12]]) {
    const rg = g.createRadialGradient(x, y, 0, x, y, r);
    rg.addColorStop(0, `rgba(140, 220, 255, ${a})`);
    rg.addColorStop(1, 'rgba(140, 220, 255, 0)');
    g.fillStyle = rg;
    g.fillRect(0, 0, 1600, 1000);
  }

  // fake windows
  const windows = [
    [120, 140, 700, 480, '浏览器'],
    [520, 260, 760, 520, '代码编辑器'],
    [980, 180, 480, 360, '终端'],
  ];
  for (const [x, y, w, h, title] of windows) {
    g.fillStyle = 'rgba(18, 24, 36, 0.88)';
    g.strokeStyle = 'rgba(255,255,255,0.12)';
    roundRect(g, x, y, w, h, 18);
    g.fill();
    g.stroke();
    g.fillStyle = 'rgba(255,255,255,0.08)';
    roundRect(g, x, y, w, 42, 18);
    g.fill();
    g.fillStyle = '#dbe7f5';
    g.font = '600 18px Segoe UI, sans-serif';
    g.fillText(title, x + 18, y + 28);
  }

  // taskbar
  g.fillStyle = 'rgba(8, 12, 18, 0.75)';
  g.fillRect(0, 940, 1600, 60);
  for (let i = 0; i < 10; i++) {
    g.fillStyle = `rgba(255,255,255,${0.15 + (i % 3) * 0.08})`;
    roundRect(g, 40 + i * 70, 952, 48, 36, 10);
    g.fill();
  }

  els.bg.onload = () => {
    state.hasImage = true;
    els.welcome.classList.add('hidden');
    els.controls.classList.remove('hidden');
    els.importHint.textContent = '已载入演示桌面';
    applyEffect();
  };
  els.bg.src = c.toDataURL('image/png');
}

function roundRect(ctx, x, y, w, h, r) {
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.arcTo(x + w, y, x + w, y + h, r);
  ctx.arcTo(x + w, y + h, x, y + h, r);
  ctx.arcTo(x, y + h, x, y, r);
  ctx.arcTo(x, y, x + w, y, r);
  ctx.closePath();
}

function setUiHidden(hidden) {
  state.uiHidden = hidden;
  document.body.classList.toggle('ui-hidden', hidden);
}

function saveEndFromAngle() {
  state.endAngle = Math.max(30, Math.round(state.angle) || state.endAngle);
  if (state.angle < 30) state.endAngle = Math.max(30, Math.round(state.endAngle));
  els.endAngle.value = String(state.endAngle);
  localStorage.setItem('duo.endAngle', String(state.endAngle));
  applyEffect();
}

function bindRange(input, key, map) {
  input.addEventListener('input', () => {
    const raw = Number(input.value);
    state[key] = map ? map(raw) : raw;
    if (key === 'angle') state.camDriving = false;
    applyEffect();
  });
}

// ---------- Camera hinge estimation (laptop webcam) ----------
let camStream = null;
let camRaf = 0;
const camCtx = els.camCanvas ? els.camCanvas.getContext('2d', { willReadFrequently: true }) : null;

function isSkin(r, g, b) {
  // Simple RGB skin heuristic + mild lighting robustness.
  if (r < 40 || g < 25 || b < 15) return false;
  if (r <= g || r <= b) return false;
  if (r - b < 12) return false;
  const mx = Math.max(r, g, b);
  const mn = Math.min(r, g, b);
  if (mx - mn > 95) return false;
  return r > 95 && g > 35 && b > 20 && (r - g) > 12;
}

function sampleCameraFrame() {
  if (!camStream || !camCtx || !els.camVideo || els.camVideo.readyState < 2) return null;
  const w = els.camCanvas.width;
  const h = els.camCanvas.height;
  camCtx.drawImage(els.camVideo, 0, 0, w, h);
  const data = camCtx.getImageData(0, 0, w, h).data;

  let count = 0;
  let sumX = 0;
  let sumY = 0;
  let minX = w, maxX = 0, minY = h, maxY = 0;

  for (let y = 0; y < h; y += 2) {
    for (let x = 0; x < w; x += 2) {
      const i = (y * w + x) * 4;
      const r = data[i], g = data[i + 1], b = data[i + 2];
      if (!isSkin(r, g, b)) continue;
      count++;
      sumX += x;
      sumY += y;
      if (x < minX) minX = x;
      if (x > maxX) maxX = x;
      if (y < minY) minY = y;
      if (y > maxY) maxY = y;
    }
  }

  const total = (w / 2) * (h / 2);
  const area = count / total; // 0..1
  if (count < 20 || area < 0.008) {
    return { found: false, area, cy: 0.5, cx: 0.5 };
  }
  return {
    found: true,
    area,
    cx: (sumX / count) / w,
    cy: (sumY / count) / h,
    bboxH: (maxY - minY) / h,
  };
}

/**
 * Map camera metric to angle:
 * - more face near center + larger area  => lid more open
 * - face high / small / missing          => lid more closed
 * Uses calibrated open/closed refs when available.
 */
function metricToAngle(sample) {
  if (!sample) return null;
  if (!sample.found) {
    // No face: ease toward closed.
    return state.camClosedRef != null && !Number.isNaN(state.camClosedRef)
      ? Math.max(0, state.endAngle * 0.08)
      : state.angle * 0.7;
  }

  // openness score: area + how centered vertically the face is
  const centerScore = 1 - Math.abs(sample.cy - 0.45) / 0.55; // 0..1
  const areaScore = clamp(sample.area / 0.12, 0, 1);
  const openScore = clamp(0.45 * centerScore + 0.55 * areaScore, 0, 1);

  if (state.camOpenRef != null && !Number.isNaN(state.camOpenRef)
      && state.camClosedRef != null && !Number.isNaN(state.camClosedRef)
      && state.camOpenRef !== state.camClosedRef) {
    // calibrated score band
    const a = state.camClosedRef;
    const b = state.camOpenRef;
    const t = clamp((openScore - a) / (b - a), 0, 1);
    return t * state.endAngle;
  }

  // default heuristic: openScore maps into 0..endAngle
  return openScore * state.endAngle;
}

function camTick() {
  if (!state.camOn) return;
  const sample = sampleCameraFrame();
  if (sample) {
    state.camMetric = sample;
    const rawScore = sample.found
      ? clamp(
          0.45 * (1 - Math.abs(sample.cy - 0.45) / 0.55) +
          0.55 * clamp(sample.area / 0.12, 0, 1),
          0, 1)
      : 0;
    state.camMetricEma = state.camMetricEma == null
      ? rawScore
      : state.camMetricEma * 0.82 + rawScore * 0.18;

    let target;
    if (!sample.found) {
      target = state.camClosedRef != null && !Number.isNaN(state.camClosedRef)
        ? state.endAngle * 0.08
        : state.angle * 0.7;
    } else if (
      state.camOpenRef != null && !Number.isNaN(state.camOpenRef) &&
      state.camClosedRef != null && !Number.isNaN(state.camClosedRef) &&
      state.camOpenRef !== state.camClosedRef
    ) {
      const t = clamp(
        (state.camMetricEma - state.camClosedRef) /
        (state.camOpenRef - state.camClosedRef),
        0, 1);
      target = t * state.endAngle;
    } else {
      target = state.camMetricEma * state.endAngle;
    }

    state.angle = state.angle * 0.75 + target * 0.25;
    els.angle.value = String(Math.round(state.angle));
    state.camDriving = true;
    applyEffect();

    if (els.camDebug) {
      els.camDebug.textContent = sample.found
        ? `检出人脸 · Y=${sample.cy.toFixed(2)} · 面积=${(sample.area * 100).toFixed(1)}% · 评分=${state.camMetricEma.toFixed(2)} · 角度≈${Math.round(state.angle)}°`
        : `未检出人脸 · 角度≈${Math.round(state.angle)}°（缓慢回落）`;
    }
  }
  camRaf = requestAnimationFrame(() => {
    setTimeout(camTick, 50);
  });
}

async function startCamera() {
  if (state.camOn) {
    stopCamera();
    return;
  }
  try {
    camStream = await navigator.mediaDevices.getUserMedia({
      video: { facingMode: 'user', width: { ideal: 640 }, height: { ideal: 480 } },
      audio: false,
    });
  } catch (err) {
    if (els.camStatus) els.camStatus.textContent = '权限失败';
    if (els.camDebug) els.camDebug.textContent = `无法打开摄像头：${err && err.message ? err.message : err}`;
    return;
  }
  els.camVideo.srcObject = camStream;
  await els.camVideo.play().catch(() => {});
  state.camOn = true;
  document.body.classList.add('cam-on');
  els.btnCam.textContent = '关闭摄像头';
  els.camStatus.textContent = '运行中';
  els.btnCamCalOpen.disabled = false;
  els.btnCamCalClosed.disabled = false;
  camTick();
}

function stopCamera() {
  state.camOn = false;
  state.camDriving = false;
  document.body.classList.remove('cam-on');
  if (camRaf) cancelAnimationFrame(camRaf);
  if (camStream) {
    camStream.getTracks().forEach((t) => t.stop());
    camStream = null;
  }
  if (els.camVideo) els.camVideo.srcObject = null;
  els.btnCam.textContent = '开启摄像头';
  els.camStatus.textContent = '未开启';
  els.btnCamCalOpen.disabled = true;
  els.btnCamCalClosed.disabled = true;
  if (els.camDebug) els.camDebug.textContent = '摄像头已关闭，可用滑杆控制';
  applyEffect();
}

function calibrateCam(openSide) {
  const score = state.camMetricEma;
  if (score == null) {
    if (els.camDebug) els.camDebug.textContent = '请先开启摄像头并让画面稳定 1–2 秒';
    return;
  }
  if (openSide) {
    state.camOpenRef = score;
    localStorage.setItem('duo.camOpen', String(score));
  } else {
    state.camClosedRef = score;
    localStorage.setItem('duo.camClosed', String(score));
  }
  if (els.camDebug) {
    const names = [
      state.camOpenRef != null ? `全开=${state.camOpenRef.toFixed(2)}` : '全开=—',
      state.camClosedRef != null ? `全关=${state.camClosedRef.toFixed(2)}` : '全关=—',
    ].join(' · ');
    els.camDebug.textContent = `已校准（${openSide ? '全开' : '全关'}）· ${names}`;
  }
}

els.btnCam && els.btnCam.addEventListener('click', startCamera);
els.btnCamCalOpen && els.btnCamCalOpen.addEventListener('click', () => calibrateCam(true));
els.btnCamCalClosed && els.btnCamCalClosed.addEventListener('click', () => calibrateCam(false));

els.fileInput.addEventListener('change', (e) => loadImageFromFile(e.target.files[0]));
$('btnDemo').addEventListener('click', loadDemoDesktop);
$('btnReselect').addEventListener('click', () => {
  els.welcome.classList.remove('hidden');
  els.controls.classList.add('hidden');
});
$('btnCompare').addEventListener('click', () => {
  state.compare = !state.compare;
  applyEffect();
});
$('btnResetAngle').addEventListener('click', () => {
  state.angle = 0;
  els.angle.value = '0';
  applyEffect();
});
$('btnHide').addEventListener('click', () => setUiHidden(true));
$('btnFullscreen').addEventListener('click', async () => {
  try {
    if (!document.fullscreenElement) await document.documentElement.requestFullscreen();
    else await document.exitFullscreen();
  } catch (_) { /* ignore */ }
});

bindRange(els.angle, 'angle');
bindRange(els.endAngle, 'endAngle', (v) => {
  localStorage.setItem('duo.endAngle', String(v));
  return v;
});
bindRange(els.depth, 'depth', (v) => v / 100);
bindRange(els.frost, 'frost', (v) => v / 100);
bindRange(els.bright, 'bright', (v) => v / 100);

// restore saved end angle
els.endAngle.value = String(state.endAngle);

window.addEventListener('keydown', (e) => {
  if (e.target && /input|textarea/i.test(e.target.tagName) && e.key !== 'Escape') return;
  const k = e.key.toLowerCase();
  if (k === 'h') {
    e.preventDefault();
    setUiHidden(!state.uiHidden);
  } else if (k === 'escape') {
    e.preventDefault();
    setUiHidden(false);
  } else if (k === 'k') {
    e.preventDefault();
    saveEndFromAngle();
  } else if (k === 'b') {
    e.preventDefault();
    state.compare = !state.compare;
    applyEffect();
  } else if (e.key === 'ArrowLeft') {
    state.angle = clamp(state.angle - (e.shiftKey ? 10 : 2), 0, 180);
    els.angle.value = String(state.angle);
    applyEffect();
  } else if (e.key === 'ArrowRight') {
    state.angle = clamp(state.angle + (e.shiftKey ? 10 : 2), 0, 180);
    els.angle.value = String(state.angle);
    applyEffect();
  }
});

// drag-and-drop image
window.addEventListener('dragover', (e) => e.preventDefault());
window.addEventListener('drop', (e) => {
  e.preventDefault();
  const f = e.dataTransfer.files && e.dataTransfer.files[0];
  if (f) loadImageFromFile(f);
});

applyEffect();
