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
    document.querySelectorAll("[data-factual-toggle]").forEach(function (b) { b.setAttribute("aria-checked", on ? "true" : "false"); });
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

  // --- Videos (D86): the player loads on the reader's click. Without JavaScript, or in a new tab, the link opens YouTube.
  document.querySelectorAll("a[data-video]").forEach(function (a) {
    a.addEventListener("click", function (e) {
      if (e.button || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
      var pic = a.querySelector(".vid-img");
      if (!pic) return; // already playing: the title opens YouTube
      e.preventDefault();
      var f = document.createElement("iframe");
      f.className = "vid-player";
      f.src = "https://www.youtube-nocookie.com/embed/" + a.getAttribute("data-video") + "?autoplay=1&rel=0";
      f.title = a.querySelector(".vid-t").textContent;
      f.allow = "autoplay; encrypted-media; picture-in-picture; fullscreen";
      f.allowFullscreen = true;
      f.referrerPolicy = "strict-origin-when-cross-origin";
      a.parentNode.insertBefore(f, a);
      pic.remove();
      f.focus();
    });
  });

  // --- The eye: fine strokes on the dark ground, as in the videos. It opens once and stays still.
  function eye(cv) {
    var still = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;
    var ctx = cv.getContext("2d"), W, H, dpr, A, R, iris, ground, t0 = 0, raf = 0;
    var CREAM = "233,223,200", GOLD = "196,170,126";
    function rng(seed) { return function () { seed = (seed * 16807) % 2147483647; return seed / 2147483647; }; } // same eye every time
    // Lid height at u in [-1, 1]; the peak sits slightly inward, as in a real eye.
    function lid(u, peak, k) { var v = u - peak * (1 - u * u); return Math.pow(Math.max(0, 1 - v * v), k); }
    function up(u, open) { return -A * 0.47 * open * lid(u, -0.1, 0.86) + A * 0.03 * u; }
    function low(u, open) { return A * (0.33 * open + 0.012 * (1 - open)) * lid(u, 0.12, 0.92) + A * 0.03 * u; }
    function line(c, pts, width, alpha, rgb) {
      c.beginPath(); c.moveTo(pts[0], pts[1]);
      for (var i = 2; i < pts.length; i += 2) c.lineTo(pts[i], pts[i + 1]);
      c.lineWidth = width; c.strokeStyle = typeof alpha === "number" ? "rgba(" + (rgb || CREAM) + "," + alpha + ")" : alpha; c.stroke();
    }
    function drawIris() {
      var o = document.createElement("canvas"), S = Math.ceil(R * 2.1), c = o.getContext("2d"), r = rng(7), i, j;
      o.width = o.height = S * dpr; c.scale(dpr, dpr); c.translate(S / 2, S / 2); c.lineCap = "round";
      var g = c.createRadialGradient(0, 0, R * 0.3, 0, 0, R);
      g.addColorStop(0, "rgba(" + GOLD + ",.30)"); g.addColorStop(0.55, "rgba(" + GOLD + ",.12)"); g.addColorStop(1, "rgba(" + GOLD + ",0)");
      c.fillStyle = g; c.beginPath(); c.arc(0, 0, R, 0, 7); c.fill();
      var n = Math.round(Math.min(1500, R * 7));
      for (i = 0; i < n; i++) {
        var a = i / n * Math.PI * 2 + (r() - 0.5) * 0.02, inner = r() < 0.4, from = R * (inner ? 0.37 : 0.5 + r() * 0.22),
            to = R * (inner ? 0.55 + r() * 0.2 : 0.86 + r() * 0.12), bend = (r() - 0.5) * 0.07, pts = [];
        for (j = 0; j <= 6; j++) {
          var f = j / 6, q = from + (to - from) * f, b = a + bend * Math.sin(f * Math.PI);
          pts.push(Math.cos(b) * q, Math.sin(b) * q);
        }
        line(c, pts, 0.45 + r() * 0.75, 0.16 + r() * 0.62, r() < 0.35 ? GOLD : CREAM);
      }
      c.beginPath(); c.arc(0, 0, R * 0.985, 0, 7); c.lineWidth = Math.max(1, R * 0.012); c.strokeStyle = "rgba(" + CREAM + ",.55)"; c.stroke();
      c.fillStyle = ground; c.beginPath(); c.arc(0, 0, R * 0.36, 0, 7); c.fill();
      // One soft light, up and to the left.
      c.beginPath(); c.arc(0, 0, R * 0.6, Math.PI * 1.12, Math.PI * 1.4); c.arc(R * 0.05, R * 0.05, R * 0.585, Math.PI * 1.4, Math.PI * 1.12, true); c.closePath();
      c.fillStyle = "rgba(250,246,236,.8)"; c.fill();
      return o;
    }
    function measure() {
      dpr = Math.min(window.devicePixelRatio || 1, 2); W = cv.clientWidth; H = cv.clientHeight;
      if (!W || !H) return false;
      cv.width = W * dpr; cv.height = H * dpr; A = W * 0.41; R = A * 0.375;
      ground = getComputedStyle(cv.closest(".night")).backgroundColor;
      iris = drawIris(); return true;
    }
    function draw(open) {
      var r = rng(11), u, i, pts, M = 90;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, W, H); ctx.translate(W / 2, H * 0.55); ctx.lineCap = "round";
      ctx.save(); ctx.beginPath();
      for (i = 0; i <= M; i++) { u = -1 + 2 * i / M; ctx.lineTo(u * A, up(u, open)); }
      for (i = M; i >= 0; i--) { u = -1 + 2 * i / M; ctx.lineTo(u * A, low(u, open)); }
      ctx.closePath(); ctx.clip();
      ctx.drawImage(iris, -R * 1.05, -R * 1.05 - A * 0.05, R * 2.1, R * 2.1);
      var sh = ctx.createLinearGradient(0, up(0, open), 0, up(0, open) + A * 0.2); // shadow of the upper lid
      sh.addColorStop(0, "rgba(8,10,11,.75)"); sh.addColorStop(1, "rgba(8,10,11,0)"); ctx.fillStyle = sh; ctx.fillRect(-A, -A, 2 * A, 2 * A);
      ctx.restore();
      function fade(alpha) { // the contours die out before the corners, where they would pile up
        var g = ctx.createLinearGradient(-A, 0, A, 0), c0 = "rgba(" + CREAM + ",";
        g.addColorStop(0, c0 + "0)"); g.addColorStop(0.3, c0 + alpha + ")"); g.addColorStop(0.7, c0 + alpha + ")"); g.addColorStop(1, c0 + "0)");
        return g;
      }
      function contour(fn, lift) {
        var p = [];
        for (var k = 0; k <= M; k++) { var v = -1 + 2 * k / M; p.push(v * A, fn(v, open) + lift * lid(v, 0, 0.7)); }
        return p;
      }
      // Lids: contour lines that open out and fade, the eye giving shape to what surrounds it.
      for (i = 1; i <= 26; i++) line(ctx, contour(up, -A * (0.012 * i + 0.00042 * i * i)), 0.8, fade(0.36 * Math.pow(1 - i / 27, 1.5)));
      for (i = 1; i <= 15; i++) line(ctx, contour(low, A * (0.012 * i + 0.0005 * i * i)), 0.8, fade(0.28 * Math.pow(1 - i / 16, 1.5)));
      for (i = 0; i < 190; i++) { // lashes: hair-thin, longer toward the outer corner
        u = -0.94 + 1.88 * (i + r() * 0.7) / 190; var x = u * A, y = up(u, open), len = A * (0.055 + 0.075 * (0.5 + u / 2)) * (0.6 + r() * 0.6), lean = u * 0.75 + (r() - 0.5) * 0.22;
        ctx.beginPath(); ctx.moveTo(x, y); ctx.quadraticCurveTo(x + lean * len * 0.35, y - len * 0.75, x + lean * len, y - len);
        ctx.lineWidth = 0.9; ctx.strokeStyle = "rgba(" + CREAM + "," + (0.3 + r() * 0.35) + ")"; ctx.stroke();
      }
      line(ctx, contour(up, 0), Math.max(1.4, A * 0.0065), 0.95); line(ctx, contour(low, 0), Math.max(1, A * 0.0035), 0.75);
    }
    function frame(now) {
      t0 = t0 || now; var p = Math.min(1, (now - t0) / 1600);
      draw(0.03 + 0.97 * (1 - Math.pow(1 - p, 4))); raf = p < 1 ? requestAnimationFrame(frame) : 0;
    }
    if (measure()) { if (still) draw(1); else raf = requestAnimationFrame(frame); }
    var w0 = W;
    window.addEventListener("resize", function () {
      if (cv.clientWidth === w0) return;
      w0 = cv.clientWidth; if (raf) { cancelAnimationFrame(raf); raf = 0; } if (measure()) draw(1);
    });
  }
  document.querySelectorAll("[data-eye]").forEach(eye);

  // --- Panels: sources and conversation. One at a time; Escape closes and gives the focus back.
  var still = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;
  var opener = null, onClose = [];
  function closePanels(refocus) {
    document.querySelectorAll(".pan.on").forEach(function (p) { p.classList.remove("on"); });
    doc.classList.remove("reading");
    onClose.forEach(function (f) { f(); });
    if (refocus && opener) opener.focus({ preventScroll: true });
  }
  function openPanel(p, from) {
    document.querySelectorAll(".pan.on").forEach(function (x) { if (x !== p) closePanels(false); });
    opener = from; p.classList.add("on"); doc.classList.add("reading");
  }
  document.querySelectorAll(".pan [data-close]").forEach(function (b) { b.addEventListener("click", function () { closePanels(true); }); });
  document.addEventListener("keydown", function (e) {
    if (e.key !== "Escape") return;
    var menu = document.querySelector(".menu[open]");
    if (menu) { menu.open = false; menu.querySelector("summary").focus(); } else if (document.querySelector(".pan.on")) closePanels(true);
  });
  document.addEventListener("click", function (e) {
    document.querySelectorAll(".menu[open]").forEach(function (m) { if (!m.contains(e.target)) m.open = false; });
  });

  // --- Sentence -> its sources, beside the text: nothing the reader is reading moves.
  (function () {
    var pan = document.getElementById("fuentes"), sents = Array.prototype.slice.call(document.querySelectorAll(".sent")), at = -1;
    if (!pan || !sents.length) return;
    var title = pan.querySelector("h2"), body = pan.querySelector(".pan-body"), pos = pan.querySelector("[data-pos]"),
        dispute = pan.querySelector("[data-dispute]"), disputeUrl = dispute.getAttribute("href"), steps = pan.querySelectorAll("[data-step]");
    onClose.push(function () { at = -1; sents.forEach(function (s) { s.setAttribute("aria-expanded", "false"); }); });
    function ids(s) { return (s.dataset.claims || "").split(" ").filter(Boolean); }
    function open(i, focus) {
      if (i === at) { closePanels(true); return; }
      var s = sents[i], n = +s.dataset.n, d = pan.dataset;
      openPanel(pan, s); at = i;
      sents.forEach(function (x) { x.setAttribute("aria-expanded", x === s ? "true" : "false"); });
      title.textContent = n === 0 ? d.none : n === 1 ? d.one : d.many.replace("{n}", n);
      body.textContent = "";
      ids(s).forEach(function (id) {
        var c = document.getElementById(id); if (!c) return;
        c = c.cloneNode(true); c.removeAttribute("id"); body.appendChild(c);
      });
      body.scrollTop = 0;
      pos.textContent = d.of.replace("{i}", i + 1).replace("{n}", sents.length);
      dispute.href = disputeUrl + "?ref=" + encodeURIComponent(ids(s)[0] || "");
      steps[0].disabled = i === 0; steps[1].disabled = i === sents.length - 1;
      // Only a sentence hidden by the bar or by the sheet makes the page scroll.
      var r = s.getBoundingClientRect(), limit = window.innerWidth < 1100 ? window.innerHeight * 0.38 : window.innerHeight;
      if (r.top < 72 || r.bottom > limit - 8) window.scrollBy({ top: r.top - Math.max(64, Math.min(96, limit - r.height - 8)), behavior: still ? "auto" : "smooth" });
      if (focus) title.focus({ preventScroll: true });
    }
    sents.forEach(function (s, i) {
      s.addEventListener("click", function () { open(i); });
      s.addEventListener("keydown", function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); open(i, true); } });
    });
    steps.forEach(function (b) {
      b.addEventListener("click", function () { open(at + +b.dataset.step); if (b.disabled) title.focus({ preventScroll: true }); });
    });
    // A link to a claim (tables, analysis, conversation, another page) opens the sentence that uses it.
    function goTo(hash) {
      var id = decodeURIComponent(hash.slice(1)), i = sents.findIndex(function (s) { return ids(s).indexOf(id) >= 0; });
      if (i >= 0 && i !== at) open(i, true);
      return i >= 0;
    }
    document.addEventListener("click", function (e) {
      var a = e.target.closest && e.target.closest('a[href*="#"]');
      if (a && a.pathname === location.pathname && a.host === location.host && a.hash && goTo(a.hash)) { e.preventDefault(); history.replaceState(null, "", a.hash); }
    });
    if (location.hash) goTo(location.hash);
  })();
  function openTarget() { var d = location.hash === "#historico" && document.getElementById("historico"); if (d) d.open = true; }
  window.addEventListener("hashchange", openTarget); openTarget();
  document.querySelectorAll('a[href="#historico"]').forEach(function (a) { a.addEventListener("click", function () { document.getElementById("historico").open = true; }); });

  // --- Axis switch (poles + coverage) and measure switch
  function show(group, value) {
    document.querySelectorAll("[data-" + group + "]").forEach(function (el) { el.toggleAttribute("data-off", el.getAttribute("data-" + group) !== value); });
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
      show("axis-view", state.axis); applyCoverage();
    });
  });
  document.querySelectorAll("[data-measure-btn]").forEach(function (b) {
    b.addEventListener("click", function () {
      state.measure = b.dataset.measureBtn;
      document.querySelectorAll("[data-measure-btn]").forEach(function (x) { x.setAttribute("aria-pressed", x.dataset.measureBtn === state.measure ? "true" : "false"); });
      applyCoverage();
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
  onClose.push(function () { openBtn.setAttribute("aria-expanded", "false"); });
  openBtn.addEventListener("click", function () {
    if (panel.classList.contains("on")) { closePanels(true); return; }
    openChat(openBtn);
  });
  function openChat(from) { openPanel(panel, from); openBtn.setAttribute("aria-expanded", "true"); ta.focus({ preventScroll: true }); }
  document.querySelectorAll("[data-chat-open]").forEach(function (b) { b.addEventListener("click", function () { openChat(b); }); });
  panel.querySelectorAll("[data-ask]").forEach(function (b) {
    b.addEventListener("click", function () { ta.value = b.textContent; form.requestSubmit(); ta.focus({ preventScroll: true }); });
  });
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
    if (!seg.pasajes || !seg.pasajes.length) return;
    var where = el("p", "pasajes");
    seg.pasajes.forEach(function (x) {
      var a = el("a", null, x.titulo); a.href = "#" + x.id;
      a.addEventListener("click", function (e) {
        var target = document.getElementById(x.id); if (!target) return;
        e.preventDefault();
        if (window.innerWidth < 1100) closePanels(false); // on a phone the sheet covers the text
        document.querySelectorAll(".citado").forEach(function (n) { n.classList.remove("citado"); });
        target.classList.add("citado"); target.setAttribute("tabindex", "-1"); target.focus({ preventScroll: true });
        target.scrollIntoView({ block: "center", behavior: still ? "auto" : "smooth" });
      });
      where.appendChild(a);
    });
    box.appendChild(where);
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
      body: JSON.stringify({ pergunta: q, idioma: L.lang, pais: L.country || null, edicao: L.edition, evento: L.event || null, caso: L.caso || null,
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
