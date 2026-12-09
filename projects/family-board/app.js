/* 家庭桌面 app —— 时钟 + 未来几小时雨雪提示（直连 Open-Meteo，不依赖台式机） */

const el = (id) => document.getElementById(id);
const GEO_CACHE = 'famBoard.coord';
const WX_CACHE = 'famBoard.wx';
const WX_MAX_AGE = 30 * 60 * 1000; // 缓存半小时内可直接先用

/* ---------- 时钟 ---------- */
const WEEKDAYS = ['日', '一', '二', '三', '四', '五', '六'];

function tickClock() {
  const d = new Date();
  const hh = String(d.getHours()).padStart(2, '0');
  const mm = String(d.getMinutes()).padStart(2, '0');
  el('clock').textContent = `${hh}:${mm}`;
  el('date').textContent = `${d.getMonth() + 1}月${d.getDate()}日 星期${WEEKDAYS[d.getDay()]}`;
}
tickClock();
setInterval(tickClock, 1000);

/* ---------- 全屏 ---------- */
el('fsBtn').addEventListener('click', () => {
  if (document.fullscreenElement) document.exitFullscreen();
  else document.documentElement.requestFullscreen().catch(() => {});
});

/* 像桌面一样：第一次点页面任意位置自动进全屏（有手势才能进，浏览器要求） */
document.addEventListener('click', () => {
  if (!document.fullscreenElement) {
    document.documentElement.requestFullscreen().catch(() => {});
  }
}, { once: true });

/* ---------- WMO 天气码 → 中文/图标 ---------- */
const WMO = {
  0: ['晴', '☀️'], 1: ['大致晴朗', '🌤️'], 2: ['多云', '⛅'], 3: ['阴', '☁️'],
  45: ['雾', '🌫️'], 48: ['雾凇', '🌫️'],
  51: ['小毛毛雨', '🌦️'], 53: ['毛毛雨', '🌦️'], 55: ['大毛毛雨', '🌧️'],
  56: ['冻毛毛雨', '🌧️'], 57: ['冻毛毛雨', '🌧️'],
  61: ['小雨', '🌦️'], 63: ['中雨', '🌧️'], 65: ['大雨', '🌧️'],
  66: ['冻雨', '🌧️'], 67: ['冻雨', '🌧️'],
  71: ['小雪', '🌨️'], 73: ['中雪', '🌨️'], 75: ['大雪', '❄️'], 77: ['雪粒', '❄️'],
  80: ['小阵雨', '🌦️'], 81: ['阵雨', '🌧️'], 82: ['强阵雨', '⛈️'],
  85: ['小阵雪', '🌨️'], 86: ['阵雪', '❄️'],
  95: ['雷阵雨', '⛈️'], 96: ['雷雨伴冰雹', '⛈️'], 99: ['雷雨伴冰雹', '⛈️'],
};
const SNOW_CODES = new Set([71, 73, 75, 77, 85, 86]);
const RAIN_CODES = new Set([51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82, 95, 96, 99]);
const CLOUD_CODES = new Set([2, 3, 45, 48]);

function wmoInfo(code) {
  return WMO[code] || ['天气', '🌡️'];
}

/* ---------- 定位：缓存 → https 服务 → http 服务 → 默认长春 ---------- */
async function fetchJson(url, timeoutMs = 8000) {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), timeoutMs);
  try {
    const res = await fetch(url, { cache: 'no-store', signal: ctrl.signal });
    if (!res.ok) throw new Error('HTTP ' + res.status);
    return await res.json();
  } finally {
    clearTimeout(timer);
  }
}

async function getLocation() {
  try {
    const saved = JSON.parse(localStorage.getItem(GEO_CACHE) || 'null');
    if (saved && saved.lat != null && Date.now() - saved.t < 14 * 24 * 3600 * 1000) return saved;
  } catch (e) { /* 忽略缓存损坏 */ }

  const tries = [
    () => fetchJson('https://ipapi.co/json/').then((j) => {
      if (j.latitude == null || j.longitude == null) throw new Error('bad');
      return { lat: j.latitude, lon: j.longitude, city: j.city || '', t: Date.now() };
    }),
    () => fetchJson('https://ipwho.is/').then((j) => {
      if (!j.success || j.latitude == null) throw new Error('bad');
      return { lat: j.latitude, lon: j.longitude, city: j.city || '', t: Date.now() };
    }),
    () => fetchJson('http://ip-api.com/json/?fields=status,lat,lon,city').then((j) => {
      if (j.status !== 'success') throw new Error('bad');
      return { lat: j.lat, lon: j.lon, city: j.city || '', t: Date.now() };
    }),
  ];
  for (const tryFn of tries) {
    try {
      const loc = await tryFn();
      localStorage.setItem(GEO_CACHE, JSON.stringify(loc));
      return loc;
    } catch (e) { /* 试下一个 */ }
  }
  return { lat: 43.88, lon: 125.32, city: '长春', t: Date.now() }; // 兜底
}

/* ---------- 拉天气 ---------- */
async function fetchWeather(loc) {
  const url = 'https://api.open-meteo.com/v1/forecast'
    + `?latitude=${loc.lat}&longitude=${loc.lon}`
    + '&current=temperature_2m,apparent_temperature,weather_code,is_day'
    + '&hourly=temperature_2m,precipitation_probability,precipitation,weather_code'
    + '&forecast_hours=12&timezone=auto';
  return fetchJson(url, 12000);
}

/* 未来 6 小时（含当前小时）雨雪结论 */
function analyzeHours(data) {
  const times = (data.hourly && data.hourly.time) || [];
  const probs = (data.hourly && data.hourly.precipitation_probability) || [];
  const precip = (data.hourly && data.hourly.precipitation) || [];
  const codes = (data.hourly && data.hourly.weather_code) || [];
  const now = new Date();
  const p2 = (n) => String(n).padStart(2, '0');
  // Open-Meteo 在 timezone=auto 下返回当地时间，用本地时间拼 key 才能对上当前小时
  const nowKey = `${now.getFullYear()}-${p2(now.getMonth() + 1)}-${p2(now.getDate())}T${p2(now.getHours())}`;
  const startIdx = Math.max(0, times.findIndex((t) => t.slice(0, 13) === nowKey));
  const windowN = 6; // 未来 6 个小时档
  let snowAt = -1, rainAt = -1, rainHeavy = false, maxProb = 0;
  for (let i = startIdx; i < Math.min(times.length, startIdx + windowN); i++) {
    const c = codes[i];
    const p = precip[i] || 0;
    const prob = probs[i] || 0;
    maxProb = Math.max(maxProb, prob);
    if (SNOW_CODES.has(c) && snowAt < 0) snowAt = i;
    if ((RAIN_CODES.has(c) && p > 0.05) || prob >= 45) {
      if (rainAt < 0) rainAt = i;
      if (p >= 4 || c === 65 || c === 82 || c === 95) rainHeavy = true;
    }
  }
  return { snowAt, rainAt, rainHeavy, maxProb, startIdx, windowN };
}

/* ---------- 背景动效 ---------- */
let skyKind = '';

function buildSky(kind) {
  if (kind === skyKind) return;
  skyKind = kind;
  const sky = el('sky');
  sky.innerHTML = '';
  const rnd = (a, b) => a + Math.random() * (b - a);

  if (kind === 'sun') {
    const s = document.createElement('div');
    s.className = 'sun';
    sky.appendChild(s);
    for (let i = 0; i < 2; i++) {
      const c = document.createElement('div');
      c.className = 'cloud c' + (i + 1);
      sky.appendChild(c);
    }
  } else if (kind === 'rain') {
    for (let i = 0; i < 36; i++) {
      const d = document.createElement('div');
      d.className = 'drop';
      d.style.left = rnd(0, 100) + '%';
      d.style.animationDuration = rnd(0.7, 1.3) + 's';
      d.style.animationDelay = -rnd(0, 1.3) + 's';
      sky.appendChild(d);
    }
  } else if (kind === 'snow') {
    for (let i = 0; i < 28; i++) {
      const f = document.createElement('div');
      f.className = 'flake';
      f.textContent = '❄';
      f.style.left = rnd(0, 100) + '%';
      f.style.fontSize = rnd(14, 30) + 'px';
      f.style.animationDuration = rnd(6, 12) + 's';
      f.style.animationDelay = -rnd(0, 10) + 's';
      f.style.opacity = rnd(0.5, 1);
      sky.appendChild(f);
    }
  } else if (kind === 'cloud') {
    for (let i = 0; i < 3; i++) {
      const c = document.createElement('div');
      c.className = 'cloud c' + (i + 1);
      c.style.transform = `scale(${rnd(0.6, 1)})`;
      sky.appendChild(c);
    }
  }
}

/* ---------- 渲染 ---------- */
function renderWeather(data, loc, fromCache) {
  const cur = data.current || {};
  const [txt, icon] = wmoInfo(cur.weather_code);
  el('wIcon').textContent = icon;
  el('wTemp').textContent = (cur.temperature_2m == null ? '--' : Math.round(cur.temperature_2m)) + '°';
  const cityBit = loc && loc.city ? loc.city + ' · ' : '';
  el('wText').textContent = cityBit + txt + (cur.apparent_temperature != null ? `，体感 ${Math.round(cur.apparent_temperature)}°` : '');

  const a = analyzeHours(data);
  let rainMsg = '';
  if (a.snowAt >= 0) {
    rainMsg = '❄️ 未来几小时有雪，出门注意保暖';
  } else if (a.rainAt >= 0) {
    const h = new Date(data.hourly.time[a.rainAt]).getHours();
    const part = h < 6 ? '凌晨' : h < 12 ? '上午' : h < 18 ? '下午' : '晚上';
    const heavy = a.rainHeavy ? '雨较大，' : '';
    rainMsg = `🌧️ ${part} ${h} 点前后有雨，${heavy}出门记得带伞`;
  } else {
    rainMsg = `✅ 未来 6 小时不下雨（最大降水概率 ${a.maxProb}%）`;
  }
  el('wRain').textContent = rainMsg;

  const isNight = cur.is_day === 0;
  let kind = 'sun';
  if (a.snowAt >= 0) kind = 'snow';
  else if (a.rainAt >= 0) kind = 'rain';
  else if (CLOUD_CODES.has(cur.weather_code)) kind = 'cloud';

  const bgClass = kind === 'cloud' ? 'bg-cloudy' : 'bg-' + kind;
  document.body.className = isNight ? 'night ' + bgClass : bgClass;
  buildSky(kind);

  const updated = new Date();
  el('wUpdated').textContent =
    `${updated.getHours()}:${String(updated.getMinutes()).padStart(2, '0')} 更新` + (fromCache ? '（缓存）' : '');
}

/* ---------- 主流程 ---------- */
async function loadWeather() {
  const loc = await getLocation();
  let data = null;
  try {
    data = await fetchWeather(loc);
    localStorage.setItem(WX_CACHE, JSON.stringify({ t: Date.now(), loc, data }));
    renderWeather(data, loc, false);
    return;
  } catch (e) { /* 网络失败走缓存 */ }

  try {
    const saved = JSON.parse(localStorage.getItem(WX_CACHE) || 'null');
    if (saved && saved.data) {
      renderWeather(saved.data, saved.loc || loc, true);
      return;
    }
  } catch (e) { /* 无缓存 */ }

  el('wIcon').textContent = '📵';
  el('wText').textContent = '天气暂时拿不到';
  el('wRain').textContent = '稍后会自动重试';
}

loadWeather();
setInterval(loadWeather, 15 * 60 * 1000); // 每 15 分钟刷新
document.addEventListener('visibilitychange', () => {
  if (!document.hidden) {
    try {
      const saved = JSON.parse(localStorage.getItem(WX_CACHE) || 'null');
      if (!saved || Date.now() - saved.t > WX_MAX_AGE) loadWeather();
    } catch (e) { loadWeather(); }
  }
});
