/* Aletheia News — progressive enhancement. Pages read fully without JS. */
(function () {
  "use strict";
  var doc = document.documentElement;
  doc.classList.add("js");
  var L = window.ALETHEIA || {};
  function store(k, v) { try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch (e) { return null; } }

  // --- Pure Factual Mode (a per-reader convenience; never sent anywhere except as a chat flag)
  function setFactual(on) {
    doc.classList.toggle("factual", on);
    document.querySelectorAll("[data-factual-toggle]").forEach(function (b) { b.setAttribute("aria-pressed", on ? "true" : "false"); });
    store("aletheia-factual", on ? "1" : "0");
  }
  document.querySelectorAll("[data-factual-toggle]").forEach(function (b) {
    b.addEventListener("click", function () { setFactual(!doc.classList.contains("factual")); });
  });
  setFactual(store("aletheia-factual") === "1");

  // --- Country choice (D63): picking a country makes "/" open it next time. Only the country slug is kept.
  document.querySelectorAll(".paises a[href^='/']").forEach(function (a) {
    a.addEventListener("click", function () {
      var slug = a.getAttribute("href").split("/")[1];
      if (/^[a-z]{2}$/.test(slug)) document.cookie = "aletheia_sitio=" + slug + "; Max-Age=31536000; Path=/; SameSite=Lax";
    });
  });
  document.querySelectorAll("[data-leave-factual]").forEach(function (a) {
    a.addEventListener("click", function () { setFactual(false); });
  });

  // --- Engraved band: parallel cuts, one per row. A cut swells inside the letters and thins outside,
  // so the word shows only through line weight. It opens once, from left to right.
  function engrave(cv) {
    var word = cv.dataset.engrave, still = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;
    var ctx = cv.getContext("2d"), W, H, dpr, pitch, rows, step, tone, raf = 0, t0 = 0;
    function smooth(x) { x = Math.max(0, Math.min(1, x)); return x * x * (3 - 2 * x); }
    // The cuts follow a slow relief, like the ground of a plate; the letters are sampled along them.
    function wave(x, r) { return pitch * (1.5 * Math.sin(x / W * 9 + r * 0.11) + 0.8 * Math.sin(x / W * 17 - r * 0.19)); }
    function measure() {
      dpr = Math.min(window.devicePixelRatio || 1, 2); W = cv.clientWidth; H = cv.clientHeight;
      if (!W || !H) return false;
      cv.width = W * dpr; cv.height = H * dpr;
      rows = Math.round(Math.max(34, Math.min(58, H / 4.5))); pitch = H / rows; step = Math.max(1.5, W / 700);
      var m = document.createElement("canvas"); m.width = W; m.height = H;
      var g = m.getContext("2d", { willReadFrequently: true }), fam = getComputedStyle(doc).getPropertyValue("--head");
      g.font = "600 100px " + fam;
      var b = g.measureText(word), size = Math.min(100 * W * 0.9 / b.width, 100 * H * 0.7 / b.actualBoundingBoxAscent);
      g.font = "600 " + size + "px " + fam; g.textAlign = "center";
      var base = (H + b.actualBoundingBoxAscent * size / 100) / 2;
      g.lineWidth = size * 0.022; g.lineJoin = "round"; // hairlines must be wider than one cut
      g.fillText(word, W / 2, base); g.strokeText(word, W / 2, base);
      var px = g.getImageData(0, 0, W, H).data, n = Math.floor(W / step) + 1, r, i, d, sum;
      tone = [];
      for (r = 0; r < rows; r++) {
        var row = new Float32Array(n), y = (r + 0.5) * pitch, yy;
        for (i = 0; i < n; i++) {
          // Average a few pixels along the cut: the burin enters and leaves in a taper, never in a step.
          yy = Math.max(0, Math.min(H - 1, Math.round(y + wave(i * step, r))));
          for (sum = 0, d = -2; d <= 2; d++) sum += px[(yy * W + Math.max(0, Math.min(W - 1, Math.round(i * step + d * step * 0.6)))) * 4 + 3];
          row[i] = sum / 1275;
        }
        tone.push(row);
      }
      return true;
    }
    function draw(p) {
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, W, H);
      ctx.fillStyle = getComputedStyle(cv).color;
      var front = -0.15 + p * 1.3;
      tone.forEach(function (row, r) { // one closed shape per cut
        var y = (r + 0.5) * pitch, up = [], down = [], i, x, k, w, c;
        for (i = 0; i < row.length; i++) {
          x = i * step; k = row[i] * smooth((front - x / W) / 0.15 + 0.5);
          w = pitch * (0.13 + 0.07 * Math.sin(x / W * 5 + r * 0.16) + 0.6 * k) / 2;
          c = y + wave(x, r);
          up.push(x, c - w); down.push(x, c + w);
        }
        ctx.beginPath(); ctx.moveTo(up[0], up[1]);
        for (i = 2; i < up.length; i += 2) ctx.lineTo(up[i], up[i + 1]);
        for (i = down.length - 2; i >= 0; i -= 2) ctx.lineTo(down[i], down[i + 1]);
        ctx.fill();
      });
    }
    function frame(now) { t0 = t0 || now; var p = Math.min(1, (now - t0) / 1500); draw(p); raf = p < 1 ? requestAnimationFrame(frame) : 0; }
    function finish() { if (raf) { cancelAnimationFrame(raf); raf = 0; } if (measure()) draw(1); }
    if (measure()) { if (still) draw(1); else raf = requestAnimationFrame(frame); }
    var w0 = W;
    window.addEventListener("resize", function () { if (cv.clientWidth !== w0) { w0 = cv.clientWidth; finish(); } });
    if (window.matchMedia) matchMedia("(prefers-color-scheme: dark)").addEventListener("change", finish);
  }
  document.querySelectorAll("[data-engrave]").forEach(function (cv) {
    var go = function () { engrave(cv); };
    if (document.fonts && document.fonts.load) document.fonts.load('600 40px "Aletheia Display"').then(go, go); else go();
  });
  function circle(code) {
    var ns = "http://www.w3.org/2000/svg", s = document.createElementNS(ns, "svg"), p = document.createElementNS(ns, "path");
    s.setAttribute("viewBox", "0 0 100 40"); s.setAttribute("preserveAspectRatio", "none"); s.setAttribute("aria-hidden", "true");
    p.setAttribute("d", "M58 3C24 0 2 9 3 21c1 12 26 17 51 16 26-1 44-8 43-19C96 7 74 2 44 5"); p.setAttribute("pathLength", "1");
    s.appendChild(p); code.appendChild(s);
  }

  // --- Sentence -> sources
  document.querySelectorAll("details.src").forEach(function (d) { d.open = false; });
  document.querySelectorAll(".sent").forEach(function (s) {
    function go(ev) {
      if (ev.type === "keydown" && ev.key !== "Enter" && ev.key !== " ") return;
      ev.preventDefault();
      var det = document.getElementById(s.getAttribute("aria-controls"));
      var open = s.getAttribute("aria-expanded") === "true";
      document.querySelectorAll(".sent[aria-expanded=true]").forEach(function (x) { x.setAttribute("aria-expanded", "false"); });
      document.querySelectorAll(".code svg").forEach(function (x) { x.remove(); });
      det.querySelectorAll(".claim").forEach(function (c) { c.classList.remove("hit"); });
      if (open) { det.open = false; return; }
      s.setAttribute("aria-expanded", "true");
      det.open = true;
      var first = null;
      (s.dataset.claims || "").split(" ").forEach(function (id) {
        var c = det.querySelector('[data-claim="' + id + '"]');
        if (c) { c.classList.add("hit"); circle(c.querySelector(".code")); first = first || c; }
      });
      if (first) first.scrollIntoView({ block: "nearest" });
    }
    s.addEventListener("click", go); s.addEventListener("keydown", go);
  });

  // --- Axis switch (triptych + coverage) and measure switch
  function show(group, attr, value) {
    document.querySelectorAll("[data-" + group + "]").forEach(function (el) { el.hidden = el.getAttribute("data-" + group) !== value; });
  }
  var state = { axis: null, measure: "medios" };
  function applyCoverage() {
    document.querySelectorAll("figure[data-variants]").forEach(function (f) {
      f.querySelectorAll(".variant").forEach(function (v) {
        v.hidden = !(v.dataset.axis === state.axis && v.dataset.measure === state.measure);
      });
    });
  }
  document.querySelectorAll("[data-axis-btn]").forEach(function (b) {
    if (b.getAttribute("aria-pressed") === "true") state.axis = b.dataset.axisBtn;
    b.addEventListener("click", function () {
      state.axis = b.dataset.axisBtn;
      document.querySelectorAll("[data-axis-btn]").forEach(function (x) { x.setAttribute("aria-pressed", x === b ? "true" : "false"); });
      show("axis-view", "axis-view", state.axis); applyCoverage();
    });
  });
  document.querySelectorAll("[data-measure-btn]").forEach(function (b) {
    b.addEventListener("click", function () {
      state.measure = b.dataset.measureBtn;
      document.querySelectorAll("[data-measure-btn]").forEach(function (x) { x.setAttribute("aria-pressed", x.dataset.measureBtn === state.measure ? "true" : "false"); });
      applyCoverage();
    });
  });

  // --- Mobile tabs for the triptych (chronicle open by default)
  document.querySelectorAll(".tabs").forEach(function (tabs) {
    var root = tabs.nextElementSibling;
    tabs.querySelectorAll("[role=tab]").forEach(function (t) {
      t.addEventListener("click", function () {
        tabs.querySelectorAll("[role=tab]").forEach(function (x) { x.setAttribute("aria-selected", x === t ? "true" : "false"); });
        root.querySelectorAll("[data-pane]").forEach(function (p) { p.classList.toggle("active", p.dataset.pane === t.dataset.pane); });
      });
    });
  });

  // --- Chat
  var openBtn = document.getElementById("chat-open"), panel = document.getElementById("chat");
  if (!openBtn || !panel) return;
  var log = panel.querySelector(".log"), form = panel.querySelector("form"), ta = panel.querySelector("textarea");
  var sessionId = null, claims = null;
  function loadClaims() {
    if (claims) return Promise.resolve(claims);
    return fetch(L.claimsUrl).then(function (r) { return r.json(); }).then(function (j) { claims = j; return j; }).catch(function () { claims = {}; return claims; });
  }
  openBtn.addEventListener("click", function () { panel.hidden = false; openBtn.hidden = true; ta.focus(); });
  panel.querySelector("[data-close]").addEventListener("click", function () { panel.hidden = true; openBtn.hidden = false; openBtn.focus(); });
  panel.addEventListener("keydown", function (e) { if (e.key === "Escape") panel.querySelector("[data-close]").click(); });
  ta.addEventListener("keydown", function (e) { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); form.requestSubmit(); } });

  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text) e.textContent = text; return e; }
  function renderSegment(box, seg) {
    var lbl = L.segLabels[seg.tipo];
    if (lbl) box.appendChild(el("span", "seg-lbl", lbl + (seg.meta ? " · " + seg.meta : "")));
    var p = el("p", null, seg.texto);
    p.style.margin = "2px 0 6px";
    (seg.claim_ids || []).forEach(function (cid) {
      var b = el("button", "cite", cid); b.type = "button"; b.setAttribute("aria-expanded", "false");
      b.addEventListener("click", function () {
        var nxt = b.nextSibling;
        if (nxt && nxt.classList && nxt.classList.contains("cite-body")) { nxt.remove(); b.setAttribute("aria-expanded", "false"); return; }
        loadClaims().then(function (c) {
          var info = c[cid]; var body = el("span", "cite-body");
          if (info) {
            body.appendChild(el("span", null, info.texto + " "));
            var a = el("a", null, info.evento); a.href = info.url + "#" + cid; body.appendChild(a);
            body.appendChild(el("span", null, " · " + info.modo));
          } else { body.textContent = cid; }
          b.after(body); b.setAttribute("aria-expanded", "true");
        });
      });
      p.appendChild(b);
    });
    box.appendChild(p);
  }
  form.addEventListener("submit", function (e) {
    e.preventDefault();
    var q = ta.value.trim(); if (!q) return;
    ta.value = "";
    log.appendChild(el("div", "msg q", q));
    var ans = el("div", "msg a"); ans.setAttribute("aria-live", "polite");
    var wait = el("p", "muted small", L.verifying); ans.appendChild(wait); log.appendChild(ans);
    log.scrollTop = log.scrollHeight;
    fetch("/api/chat", {
      method: "POST", headers: { "Content-Type": "application/json", "Accept": "text/event-stream" },
      body: JSON.stringify({ pergunta: q, idioma: L.lang, pais: L.country || null, edicao: L.edition, evento: L.event || null,
                             modo_factual: doc.classList.contains("factual"), sessao: sessionId })
    }).then(function (r) {
      if (!r.ok || !r.body) throw new Error(r.status);
      var reader = r.body.getReader(), dec = new TextDecoder(), buf = "";
      function pump() {
        return reader.read().then(function (res) {
          if (res.done) return;
          buf += dec.decode(res.value, { stream: true });
          var parts = buf.split("\n\n"); buf = parts.pop();
          parts.forEach(function (chunk) {
            var ev = "message", data = "";
            chunk.split("\n").forEach(function (line) {
              if (line.indexOf("event:") === 0) ev = line.slice(6).trim();
              if (line.indexOf("data:") === 0) data += line.slice(5).trim();
            });
            if (!data) return;
            var obj = JSON.parse(data);
            if (ev === "session") sessionId = obj.sessao;
            if (ev === "segment") { if (wait.parentNode) wait.remove(); renderSegment(ans, obj); }
            if (ev === "error") { wait.textContent = obj.mensagem || L.unavailable; }
            log.scrollTop = log.scrollHeight;
          });
          return pump();
        });
      }
      return pump();
    }).catch(function () { wait.textContent = L.unavailable; });
  });
})();
