(function () {
  "use strict";

  var LS_KEY = "keypool.v1";
  var now = function () { return Date.now(); };

  /* ---------------- 状态 ---------------- */
  var state = {
    keys: [],
    accessKey: "",
    strategy: "weighted",
    coolSec: 20,
    maxRetry: 3,
    stats: { req: 0, swap: 0, hit: 0 },
    rr: 0
  };

  function uid() {
    return "k" + Math.random().toString(36).slice(2, 8);
  }
  function randKey() {
    var s = "";
    var abc = "abcdefghijklmnopqrstuvwxyz0123456789";
    for (var i = 0; i < 24; i++) s += abc[Math.floor(Math.random() * abc.length)];
    return "sk-pool-" + s;
  }

  function seed() {
    return [
      { id: uid(), name: "示例 · 上海实验室 4.1", baseUrl: "https://api.deepseek.com/v1",
        model: "deepseek-v4.1-flash", secret: "<REDACTED>", weight: 10, quota: 24,
        ok: 0, fail: 0, state: "ok", coolUntil: 0, lastUsed: 0, enabled: true },
      { id: uid(), name: "示例 · 上海实验室 4.0", baseUrl: "https://api.deepseek.com/v1",
        model: "deepseek-v4.0-flash", secret: "<REDACTED>", weight: 6, quota: 12,
        ok: 0, fail: 0, state: "ok", coolUntil: 0, lastUsed: 0, enabled: true },
      { id: uid(), name: "示例 · 备用池", baseUrl: "https://api.siliconflow.cn/v1",
        model: "deepseek-ai/DeepSeek-V3", secret: "<REDACTED>", weight: 4, quota: 40,
        ok: 0, fail: 0, state: "ok", coolUntil: 0, lastUsed: 0, enabled: true }
    ];
  }

  function load() {
    try {
      var raw = localStorage.getItem(LS_KEY);
      if (!raw) throw 0;
      var o = JSON.parse(raw);
      state.keys = o.keys || [];
      state.accessKey = o.accessKey || randKey();
      state.strategy = o.strategy || "weighted";
      state.coolSec = o.coolSec || 20;
      state.maxRetry = o.maxRetry || 3;
      state.stats = o.stats || { req: 0, swap: 0, hit: 0 };
    } catch (e) {
      state.keys = seed();
      state.accessKey = randKey();
    }
  }
  function save() {
    try {
      localStorage.setItem(LS_KEY, JSON.stringify({
        keys: state.keys, accessKey: state.accessKey, strategy: state.strategy,
        coolSec: state.coolSec, maxRetry: state.maxRetry, stats: state.stats
      }));
    } catch (e) {}
  }

  /* ---------------- 工具 ---------------- */
  function $(s, r) { return (r || document).querySelector(s); }
  function $$(s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); }
  function esc(s) {
    return String(s).replace(/[&<>"]/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c];
    });
  }
  function mask(secret) {
    if (secret.length <= 10) return secret;
    return secret.slice(0, 6) + "••••••" + secret.slice(-4);
  }
  function alive(k) { return k.enabled && k.state === "ok"; }
  function coolLeft(k) { return k.state === "cool" ? Math.max(0, Math.ceil((k.coolUntil - now()) / 1000)) : 0; }

  function copy(text, btn) {
    var done = function () {
      if (!btn) return;
      var t = btn.textContent;
      btn.textContent = "已复制";
      setTimeout(function () { btn.textContent = t; }, 1200);
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done, function () { fallback(); });
    } else fallback();
    function fallback() {
      var ta = document.createElement("textarea");
      ta.value = text; document.body.appendChild(ta); ta.select();
      try { document.execCommand("copy"); } catch (e) {}
      document.body.removeChild(ta); done();
    }
  }

  /* ---------------- 调度 ---------------- */
  function pick(cands) {
    if (!cands.length) return null;
    if (state.strategy === "least") {
      return cands.slice().sort(function (a, b) {
        var d = (a.ok + a.fail) - (b.ok + b.fail);
        return d !== 0 ? d : b.weight - a.weight;
      })[0];
    }
    if (state.strategy === "rr") {
      var k = cands[state.rr % cands.length];
      state.rr++;
      return k;
    }
    // weighted
    var total = cands.reduce(function (s, k) { return s + Math.max(1, k.weight); }, 0);
    var r = Math.random() * total;
    for (var i = 0; i < cands.length; i++) {
      r -= Math.max(1, cands[i].weight);
      if (r <= 0) return cands[i];
    }
    return cands[cands.length - 1];
  }

  function markCool(k, sec) {
    k.state = "cool";
    k.coolUntil = now() + sec * 1000;
  }

  /* ---------------- 日志 ---------------- */
  var logEl = null;
  function log(html, cls) {
    if (!logEl) logEl = $("#log");
    var line = document.createElement("div");
    var t = document.createElement("span");
    t.className = "t";
    t.textContent = new Date().toLocaleTimeString("zh-CN", { hour12: false });
    line.appendChild(t);
    var body = document.createElement("span");
    if (cls) body.className = cls;
    body.innerHTML = "&nbsp;&nbsp;" + html;
    line.appendChild(body);
    logEl.appendChild(line);
    while (logEl.children.length > 240) logEl.removeChild(logEl.firstChild);
    logEl.scrollTop = logEl.scrollHeight;
  }

  /* ---------------- 渲染 ---------------- */
  function renderStats() {
    var ok = 0, cool = 0, off = 0;
    state.keys.forEach(function (k) {
      if (!k.enabled) { off++; return; }
      if (k.state === "ok") ok++;
      else if (k.state === "cool") cool++;
      else off++;
    });
    $("#gOk").textContent = ok;
    $("#gCool").textContent = cool;
    $("#gOff").textContent = off;
    $("#poolSize").textContent = state.keys.length + " 个 key";
    $("#liveTxt").textContent = ok + " 个可用";
    $("#usageTag").textContent = "总请求 " + state.stats.req + " · 换人 " + state.stats.swap + " 次";

    var dots = $("#poolDots");
    dots.innerHTML = state.keys.map(function (k) {
      var c = !k.enabled ? "off" : (k.state === "cool" ? "cool" : (k.state === "off" ? "off" : ""));
      return '<i class="' + c + '"></i>';
    }).join("");

    $("#live").style.opacity = ok ? 1 : .5;
  }

  function renderRows() {
    var tb = $("#rows");
    if (!state.keys.length) {
      tb.innerHTML = '<tr><td colspan="9" style="color:#9aa2ad;padding:22px 8px">池子还是空的，点右上角「添加 key」。</td></tr>';
      return;
    }
    tb.innerHTML = state.keys.map(function (k) {
      var left = coolLeft(k);
      var badge;
      if (!k.enabled) badge = '<span class="badge off"><i class="dot off"></i>已停用</span>';
      else if (k.state === "cool") badge = '<span class="badge cool"><i class="dot cool"></i>冷却 ' + left + "s</span>";
      else if (k.state === "off") badge = '<span class="badge off"><i class="dot off"></i>额度用尽</span>';
      else badge = '<span class="badge ok"><i class="dot ok"></i>可用</span>';

      var quotaCls = k.quota <= 0 ? 'style="color:#dc2626"' : (k.quota < 8 ? 'style="color:#d97706"' : "");
      var dead = (!k.enabled || k.state === "off") ? ' class="dead"' : "";

      return '<tr data-id="' + k.id + '"' + dead + ">" +
        '<td><span class="dot ' + (k.enabled ? (k.state === "ok" ? "ok" : (k.state === "cool" ? "cool" : "off")) : "off") + '"></span></td>' +
        '<td><span class="kname">' + esc(k.name) + '</span><span class="kmeta">' + esc(k.model) + "</span></td>" +
        '<td><span class="kmeta">' + esc(k.baseUrl.replace(/^https?:\/\//, "")) + "</span></td>" +
        '<td><span class="secret" data-reveal="' + k.id + '">' + esc(mask(k.secret)) + "</span></td>" +
        '<td class="num">' + k.weight + "</td>" +
        '<td class="num" ' + quotaCls + ">" + k.quota + "</td>" +
        '<td class="num">' + k.ok + " / " + k.fail + "</td>" +
        "<td>" + badge + "</td>" +
        '<td class="num">' +
          '<button class="icon-btn" data-act="toggle" data-id="' + k.id + '">' + (k.enabled ? "停用" : "启用") + "</button>" +
          '<button class="icon-btn" data-act="refill" data-id="' + k.id + '">+50</button>' +
          '<button class="icon-btn danger" data-act="del" data-id="' + k.id + '">删除</button>' +
        "</td></tr>";
    }).join("");
  }

  function render() { renderStats(); renderRows(); save(); }

  /* ---------------- 请求模拟 ---------------- */
  function flashRow(id) {
    var tr = $('tr[data-id="' + id + '"]');
    if (!tr) return;
    tr.classList.add("flash");
    setTimeout(function () { tr.classList.remove("flash"); }, 420);
  }

  function oneRequest(silent) {
    var tries = 0;
    var max = state.maxRetry;
    var chain = [];

    while (tries < max) {
      var cands = state.keys.filter(alive);
      if (!cands.length) {
        if (!silent) log("<b>池子空了</b>：没有可用的 key，请求挂起等冷却。<span class='dim'>（这也是为什么要有备用 key）</span>", "bad");
        break;
      }
      var k = pick(cands);
      tries++;

      var latency = 90 + Math.floor(Math.random() * 240);
      k.quota = Math.max(0, k.quota - 1);
      k.lastUsed = now();

      var limited = Math.random() < 0.12;
      chain.push(k.name);

      flashRow(k.id);
      var gw = $("#gwPick");
      if (gw) gw.textContent = k.name;
      var b1 = $("#beat"), b2 = $("#beat2");
      [b1, b2].forEach(function (b) {
        if (!b) return;
        b.classList.remove("go");
        void b.offsetWidth;
        b.classList.add("go");
      });

      if (limited) {
        k.fail++;
        markCool(k, state.coolSec);
        if (!silent) log("命中 <span class='hit'>" + esc(k.name) + "</span> → <span class='bad'>429 限流</span>，冷却 " + state.coolSec + "s，换下一个", "warn");
        continue;
      }

      k.ok++;
      state.stats.req++;
      state.stats.hit += 1;
      state.stats.swap += (tries - 1);
      var exhaustNote = "";
      if (k.quota <= 0) {
        k.state = "off";
        exhaustNote = " · <span class='bad'>额度见底，退出池子</span>";
      }
      if (!silent) {
        log("命中 <span class='hit'>" + esc(k.name) + "</span> → <span class='ok'>200 OK</span> · " +
          latency + " ms · 剩余 " + k.quota + exhaustNote +
          (tries > 1 ? " · <span class='warn'>第 " + tries + " 次才成</span>" : ""), "");
      }
      render();
      return { ok: true, key: k, tries: tries };
    }

    state.stats.req++;
    state.stats.swap += Math.max(0, tries - 1);
    render();
    return { ok: false, tries: tries, chain: chain };
  }

  function burst(n, gap) {
    var i = 0;
    var timer = setInterval(function () {
      oneRequest(true);
      i++;
      if (i % 3 === 0 || i === n) render();
      if (i >= n) clearInterval(timer);
    }, gap || 160);
  }

  function burn() {
    var guard = 0;
    log("<span class='dim'>开始把池子跑空 —— 看它怎么一个个退场。</span>", "");
    var timer = setInterval(function () {
      oneRequest(true);
      guard++;
      render();
      var left = state.keys.filter(alive).length;
      if (!left || guard > 240) {
        clearInterval(timer);
        log("池子里没有可用 key 了。<span class='dim'>点「+50」给任意 key 补额度，它会立刻回池。</span>", "bad");
      }
    }, 60);
  }

  /* ---------------- 导出 ---------------- */
  function workerCode() {
    var pool = state.keys.map(function (k, i) {
      return "    { name: " + JSON.stringify(k.name) +
        ", base: " + JSON.stringify(String(k.baseUrl).replace(/\/+$/, "")) +
        ", model: " + JSON.stringify(k.model) +
        ", weight: " + k.weight +
        ",\n      key: (env && env.POOL_" + (i + 1) + ") || " + JSON.stringify(k.secret) + " }";
    }).join(",\n");

    return [
      "// 号池网关 · Cloudflare Worker",
      "// 部署：Workers 面板 → 新建 Worker → 粘贴本文件 → 部署 → 绑域名",
      "// 建议：把 key 挪到 Settings → Variables and Secrets（POOL_1、POOL_2…），",
      "//      再把下面 poolFrom 里的字面量删掉，只留 env.POOL_n。",
      "",
      "const ACCESS_KEY = " + JSON.stringify(state.accessKey) + ";   // 发给别人用的那把",
      "const COOL_SEC = " + state.coolSec + ";",
      "const MAX_RETRY = " + state.maxRetry + ";",
      "const STRATEGY = " + JSON.stringify(state.strategy) + ";  // weighted | rr",
      "",
      "function poolFrom(env) {",
      "  return [",
      pool,
      "  ];",
      "}",
      "",
      "// 冷却表放模块级：同一 isolate 内复用。换 isolate 会重置，属正常现象。",
      "const cooling = new Map();",
      "",
      "function pick(list) {",
      "  if (!list.length) return null;",
      "  if (STRATEGY === 'rr') return list[0];",
      "  let total = 0;",
      "  for (const k of list) total += Math.max(1, k.weight || 1);",
      "  let r = Math.random() * total;",
      "  for (const k of list) { r -= Math.max(1, k.weight || 1); if (r <= 0) return k; }",
      "  return list[list.length - 1];",
      "}",
      "",
      "function json(body, status) {",
      "  return new Response(JSON.stringify(body), {",
      "    status: status || 200,",
      "    headers: { 'content-type': 'application/json; charset=utf-8' }",
      "  });",
      "}",
      "",
      "export default {",
      "  async fetch(request, env) {",
      "    const url = new URL(request.url);",
      "    const auth = (request.headers.get('authorization') || '').replace(/^Bearer\\s+/i, '').trim();",
      "    const myKey = (env && env.ACCESS_KEY) || ACCESS_KEY;",
      "    if (auth && auth !== myKey) return json({ error: { message: 'invalid access key' } }, 401);",
      "",
      "    const pool = poolFrom(env).filter(k => k.key);",
      "    if (!pool.length) return json({ error: { message: 'pool is empty' } }, 503);",
      "",
      "    if (url.pathname.endsWith('/models')) {",
      "      return json({ object: 'list', data: pool.map(k => ({",
      "        id: k.model, object: 'model', owned_by: 'keypool' })) });",
      "    }",
      "",
      "    const raw = request.method === 'GET' ? '' : await request.text();",
      "    let body = {};",
      "    try { body = raw ? JSON.parse(raw) : {}; } catch (e) {}",
      "",
      "    const t = Date.now() / 1000;",
      "    let cands = pool.filter(k => (cooling.get(k.name) || 0) <= t);",
      "    if (body.model) {",
      "      const exact = cands.filter(k => k.model === body.model);",
      "      if (exact.length) cands = exact;",
      "    }",
      "    if (!cands.length) return json({ error: { message: 'all keys are cooling down' } }, 503);",
      "",
      "    const path = url.pathname.replace(/^\\/v1/, '');",
      "    let last = null;",
      "",
      "    for (let i = 0; i < MAX_RETRY && cands.length; i++) {",
      "      const k = pick(cands);",
      "      cands = cands.filter(x => x !== k);",
      "",
      "      let res;",
      "      try {",
      "        res = await fetch(k.base + path + url.search, {",
      "          method: request.method,",
      "          headers: { 'content-type': 'application/json', authorization: '<REDACTED>' + k.key },",
      "          body: request.method === 'GET' ? undefined : raw",
      "        });",
      "      } catch (e) {",
      "        cooling.set(k.name, Date.now() / 1000 + COOL_SEC);",
      "        continue;",
      "      }",
      "",
      "      if (res.status === 401 || res.status === 403 || res.status === 429 || res.status >= 500) {",
      "        cooling.set(k.name, Date.now() / 1000 + COOL_SEC);",
      "        last = res;",
      "        continue;",
      "      }",
      "      return res;   // 2xx 与普通 4xx 原样透传，流式照常",
      "    }",
      "",
      "    if (last) return last;",
      "    return json({ error: { message: 'upstream failed on every key' } }, 502);",
      "  }",
      "};",
      ""
    ].join("\n");
  }

  /* ---------------- 绑定 ---------------- */
  function bind() {
    // 复制
    $$("[data-copy]").forEach(function (b) {
      b.addEventListener("click", function () {
        copy($("#" + b.dataset.copy).textContent.trim(), b);
      });
    });

    // 换 AccessKey
    $("#rotKey").addEventListener("click", function () {
      state.accessKey = randKey();
      $("#accessKey").textContent = state.accessKey;
      renderCurl();
      save();
      log("AccessKey 已轮换。<span class='dim'>旧的那把立刻失效。</span>", "warn");
    });

    // 策略
    $$("#strategy button").forEach(function (b) {
      b.addEventListener("click", function () {
        $$("#strategy button").forEach(function (x) { x.classList.remove("on"); });
        b.classList.add("on");
        state.strategy = b.dataset.v;
        $("#strategyHint").textContent = {
          weighted: "加权轮询：权重高的接得多，权重低的接得少，按比例分，不是严格排队。",
          least: "最少使用：谁这次接得少就派给谁，新加的 key 会先被用起来。",
          rr: "固定顺序：按列表从上往下发，到末尾回到开头。主备切换、复现问题都方便。"
        }[state.strategy];
        save();
      });
    });

    $("#coolSec").addEventListener("change", function () {
      state.coolSec = Math.max(3, Math.min(600, parseInt(this.value, 10) || 20));
      this.value = state.coolSec; save(); renderDirty();
    });
    $("#maxRetry").addEventListener("change", function () {
      state.maxRetry = Math.max(1, Math.min(6, parseInt(this.value, 10) || 3));
      this.value = state.maxRetry; save(); renderDirty();
    });

    // 添加
    $("#clearDemo").addEventListener("click", function () {
      var n = state.keys.filter(function (k) { return k.secret.indexOf("sk-demo-") === 0; }).length;
      state.keys = state.keys.filter(function (k) { return k.secret.indexOf("sk-demo-") !== 0; });
      render();
      log("已清空 " + n + " 条示例数据，池子现在是空的。", "warn");
    });

    $("#addBtn").addEventListener("click", function () {
      var f = $("#addForm");
      f.hidden = !f.hidden;
      if (!f.hidden) $("#fName").focus();
    });
    $("#cancelAdd").addEventListener("click", function () {
      $("#addForm").hidden = true;
    });
    $("#addForm").addEventListener("submit", function (e) {
      e.preventDefault();
      var k = {
        id: uid(),
        name: $("#fName").value.trim(),
        baseUrl: $("#fBase").value.trim().replace(/\/+$/, ""),
        secret: $("#fKey").value.trim(),
        model: $("#fModel").value.trim(),
        weight: Math.max(1, parseInt($("#fWeight").value, 10) || 10),
        quota: Math.max(0, parseInt($("#fQuota").value, 10) || 100),
        ok: 0, fail: 0, state: "ok", coolUntil: 0, lastUsed: 0, enabled: true
      };
      state.keys.push(k);
      this.reset();
      $("#fWeight").value = 10; $("#fQuota").value = 100;
      $("#addForm").hidden = true;
      render();
      log("已加入 <span class='hit'>" + esc(k.name) + "</span>，权重 " + k.weight + "，额度 " + k.quota + "。", "");
    });

    // 行内操作
    $("#rows").addEventListener("click", function (e) {
      var rev = e.target.closest("[data-reveal]");
      if (rev) {
        var kk = state.keys.find(function (x) { return x.id === rev.dataset.reveal; });
        if (kk) rev.textContent = rev.textContent.indexOf("•") >= 0 ? kk.secret : mask(kk.secret);
        return;
      }
      var btn = e.target.closest("[data-act]");
      if (!btn) return;
      var id = btn.dataset.id;
      var k = state.keys.find(function (x) { return x.id === id; });
      if (!k) return;
      if (btn.dataset.act === "toggle") {
        k.enabled = !k.enabled;
        if (k.enabled) { k.state = k.quota > 0 ? "ok" : "off"; k.coolUntil = 0; }
      } else if (btn.dataset.act === "refill") {
        k.quota += 50;
        if (k.state === "off") k.state = "ok";
        k.coolUntil = 0;
      } else if (btn.dataset.act === "del") {
        state.keys = state.keys.filter(function (x) { return x.id !== id; });
      }
      render();
    });

    // 模拟
    $("#sim1").addEventListener("click", function () { oneRequest(false); });
    $("#sim10").addEventListener("click", function () { burst(10); });
    $("#simBurn").addEventListener("click", burn);
    $("#simReset").addEventListener("click", function () {
      state.stats = { req: 0, swap: 0, hit: 0 };
      $("#log").innerHTML = "";
      state.keys.forEach(function (k) {
        k.ok = 0; k.fail = 0;
        if (k.state === "cool") { k.state = "ok"; k.coolUntil = 0; }
      });
      render();
      log("<span class='dim'>记录清空，计数归零。</span>", "");
    });

    // 导出
    $("#exportBtn").addEventListener("click", function () {
      $("#workerCode").textContent = workerCode();
      $("#modal").hidden = false;
    });
    $("#closeModal").addEventListener("click", function () { $("#modal").hidden = true; });
    $("#modal").addEventListener("click", function (e) {
      if (e.target === $("#modal")) $("#modal").hidden = true;
    });
    $("#copyCode").addEventListener("click", function () {
      copy($("#workerCode").textContent, this);
    });
    $("#dlCode").addEventListener("click", function () {
      var blob = new Blob([$("#workerCode").textContent], { type: "text/javascript" });
      var a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = "keypool-worker.js";
      a.click();
      setTimeout(function () { URL.revokeObjectURL(a.href); }, 2000);
    });

    $("#helpBtn").addEventListener("click", function () {
      document.getElementById("howto").scrollIntoView({ behavior: "smooth", block: "start" });
    });

    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape") $("#modal").hidden = true;
    });
  }

  function renderCurl() {
    var model = (state.keys[0] && state.keys[0].model) || "deepseek-v4.1-flash";
    $("#curlBox").textContent =
      'curl https://api.your-domain.com/v1/chat/completions \\\n' +
      '  -H "Authorization: Bearer ' + state.accessKey + '" \\\n' +
      '  -H "Content-Type: application/json" \\\n' +
      "  -d '{\"model\":\"" + model + "\",\"messages\":[{\"role\":\"user\",\"content\":\"ping\"}]}'";
  }

  var dirty = false;
  function renderDirty() { if (!dirty) { dirty = true; requestAnimationFrame(function () { dirty = false; renderStats(); }); } }

  /* ---------------- 冷却计时 ---------------- */
  function tick() {
    var changed = false;
    state.keys.forEach(function (k) {
      if (k.state === "cool" && k.coolUntil <= now()) {
        k.state = "ok"; k.coolUntil = 0; changed = true;
      }
    });
    if (changed) render();
    else renderStats();
  }

  /* ---------------- 启动 ---------------- */
  load();
  $("#accessKey").textContent = state.accessKey;
  $("#baseUrl").textContent = "https://api.your-domain.com/v1";
  $("#coolSec").value = state.coolSec;
  $("#maxRetry").value = state.maxRetry;
  $$("#strategy button").forEach(function (b) {
    b.classList.toggle("on", b.dataset.v === state.strategy);
  });
  $("#strategyHint").textContent = {
    weighted: "加权轮询：权重高的接得多，权重低的接得少，按比例分，不是严格排队。",
    least: "最少使用：谁这次接得少就派给谁，新加的 key 会先被用起来。",
    rr: "固定顺序：按列表从上往下发，到末尾回到开头。主备切换、复现问题都方便。"
  }[state.strategy];

  renderCurl();
  render();
  bind();
  log("<span class='dim'>就绪：3 个 key 在池，策略「" + $("#strategy .on").textContent + "」。点「发 1 次」看它挑谁。</span>", "");
  setInterval(tick, 1000);
})();
