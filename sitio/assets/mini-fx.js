/* mini-fx.js — Kinetic VFX, spring tabs, drafting grid & spotlights for .mini landing.
 * Reinterprets Sakuga VFX physics (damped springs, boundary-breaking canvas bursts)
 * and React Bits atmospheric layers with zero runtime dependencies. */
(function () {
  "use strict";

  var REDUCED_MQ = window.matchMedia ? window.matchMedia("(prefers-reduced-motion: reduce)") : null;
  var DARK_MQ = window.matchMedia ? window.matchMedia("(prefers-color-scheme: dark)") : null;
  var isReduced = REDUCED_MQ ? REDUCED_MQ.matches : false;

  function isDark() {
    var rootTheme = document.documentElement.getAttribute("data-theme");
    if (rootTheme === "dark") return true;
    if (rootTheme === "light") return false;
    return DARK_MQ ? DARK_MQ.matches : false;
  }

  function syncSakugaPalette() {
    var fx = window.SakugaFX;
    if (!fx || !fx.P) return;
    if (isDark()) {
      fx.P.fill = "#F4F1EA";
      fx.P.shade = "#2EE5A5";
      fx.P.line = "#14171F";
      fx.P.accent = "#FF6B4A";
      fx.P.ink = "#F4F1EA";
      fx.P.sfx = ["#2EE5A5", "#12151D"];
    } else {
      fx.P.fill = "#FFFDF8";
      fx.P.shade = "#9AE4C8";
      fx.P.line = "#14171F";
      fx.P.accent = "#D94426";
      fx.P.ink = "#14171F";
      fx.P.sfx = ["#14171F", "#FFFDF8"];
    }
  }

  function onThemeChange() {
    syncSakugaPalette();
  }
  REDUCED_MQ?.addEventListener?.("change", function (e) { isReduced = e.matches; });
  DARK_MQ?.addEventListener?.("change", onThemeChange);
  syncSakugaPalette();

  /* ---------------- Damped Spring (mirrors Sakuga physics) ---------------- */
  class MiniSpring {
    constructor(x, k, d) {
      this.x = x || 0;
      this.to = this.x;
      this.v = 0;
      this.k = k || 340;
      this.d = d || 24;
    }
    step(dt) {
      if (!(dt > 0)) return this.x;
      var steps = Math.ceil(dt / 0.008);
      var h = dt / steps;
      for (var i = 0; i < steps; i++) {
        this.v += (-this.k * (this.x - this.to) - this.d * this.v) * h;
        this.x += this.v * h;
      }
      return this.x;
    }
  }

  /* ---------------- Custom .mini Typographic Pop Stamp ---------------- */
  function stamp(label, x, y, opts) {
    var fx = window.SakugaFX;
    if (!fx || isReduced || !fx.persist) return;
    opts = opts || {};
    var tone = opts.tone || "emerald";
    var life = opts.life || 0.85;
    var rot = opts.rot !== undefined ? opts.rot : -0.09;
    var dark = isDark();
    var bg = tone === "vermilion" ? (dark ? "#FF6B4A" : "#D94426") : (dark ? "#2EE5A5" : "#0C8A61");
    var fg = tone === "vermilion" ? "#FFFDF8" : (dark ? "#0D1017" : "#FFFDF8");
    var ink = "#14171F";
    var pop = new MiniSpring(0.35, 520, 18);
    pop.to = 1;
    var lastT = 0;
    var t0 = 0;
    var handle = fx.persist(function (_, t, dt) {
      t0 += dt;
      var k = t0 / life;
      if (k >= 1) {
        handle.dead = true;
        return;
      }
      var sc = pop.step(Math.max(0.001, t0 - lastT));
      lastT = t0;
      var fade = k > 0.72 ? 1 - (k - 0.72) / 0.28 : 1;
      var lift = (1 - Math.pow(1 - Math.min(1, k * 2), 3)) * 18;
      var g = fx.g;
      if (!g) return;
      g.globalAlpha = Math.max(0, fade);
      g.translate(x, y - lift);
      g.rotate(rot + Math.sin(t0 * 14) * 0.025 * (1 - k));
      g.scale(sc, sc);
      g.font = '800 13px "Martian Mono", ui-monospace, monospace';
      var padX = 10;
      var w = g.measureText(label).width + padX * 2;
      var h = 24;
      // hard ink offset shadow
      g.fillStyle = ink;
      roundRectPath(g, -w / 2 + 2.5, -h / 2 + 2.5, w, h, 5);
      g.fill();
      // stamp body
      g.fillStyle = bg;
      roundRectPath(g, -w / 2, -h / 2, w, h, 5);
      g.fill();
      g.lineWidth = 1.8;
      g.strokeStyle = ink;
      g.stroke();
      g.fillStyle = fg;
      g.textAlign = "center";
      g.textBaseline = "middle";
      g.fillText(label, 0, 0.5);
    });
  }

  function roundRectPath(g, x, y, w, h, r) {
    g.beginPath();
    g.moveTo(x + r, y);
    g.lineTo(x + w - r, y);
    g.quadraticCurveTo(x + w, y, x + w, y + r);
    g.lineTo(x + w, y + h - r);
    g.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
    g.lineTo(x + r, y + h);
    g.quadraticCurveTo(x, y + h, x, y + h - r);
    g.lineTo(x, y + r);
    g.quadraticCurveTo(x, y, x + r, y);
    g.closePath();
  }

  function burstAt(el, opts) {
    var fx = window.SakugaFX;
    if (!fx || isReduced || !el) return;
    syncSakugaPalette();
    opts = opts || {};
    var prevAccent = fx.P.accent;
    var prevShade = fx.P.shade;
    if (opts.tone === "emerald") {
      fx.P.accent = isDark() ? "#2EE5A5" : "#0C8A61";
      fx.P.shade = "#9AE4C8";
    } else if (opts.tone === "vermilion") {
      fx.P.accent = isDark() ? "#FF6B4A" : "#D94426";
      fx.P.shade = "#F7B5A5";
    }
    var pt = fx.at(el, opts.fx !== undefined ? opts.fx : 0.5, opts.fy !== undefined ? opts.fy : 0.25);
    fx.ticks(pt.x, pt.y, { n: 4, r: 6, len: 14, dir: -Math.PI / 2, fan: 0.9, life: 0.36 });
    fx.shards(pt.x, pt.y, { n: 5, speed: 150, size: 4.5, life: 0.52, dir: -Math.PI / 2, arc: 2.2, grav: 320 });
    fx.puff(pt.x, pt.y + 6, { n: 4, size: 8, vx: 0, vy: -14, life: 0.45 });
    if (opts.label) {
      stamp(opts.label, pt.x + 8, pt.y - 18, { tone: opts.tone || "emerald" });
    }
    fx.later(20, function () {
      fx.P.accent = prevAccent;
      fx.P.shade = prevShade;
    });
  }

  /* ---------------- Spring-Gliding Tab Indicator ---------------- */
  function attachSpringTabs(container, opts) {
    if (!container) return null;
    opts = opts || {};
    var indicator = container.querySelector(opts.indicatorSelector || ".spring-pill");
    if (!indicator) return null;
    var getItems = function () {
      return Array.prototype.slice.call(container.querySelectorAll(opts.itemSelector || '[role="tab"]'));
    };
    var getActiveIndex = opts.activeIndex || function (items) {
      return Math.max(0, items.findIndex(function (el) {
        return el.getAttribute("aria-selected") === "true" || el.classList.contains("is-active");
      }));
    };

    var curIndex = getActiveIndex(getItems());
    var spring = new MiniSpring(0, 360, 26);
    var widthSpring = new MiniSpring(0, 360, 28);
    var rafId = 0;
    var lastTime = 0;

    function measure(index) {
      var items = getItems();
      var item = items[index];
      if (!item) return null;
      var cr = container.getBoundingClientRect();
      var ir = item.getBoundingClientRect();
      return { x: ir.left - cr.left, w: ir.width, item: item };
    }

    function snap(index) {
      var m = measure(index);
      if (!m || m.w <= 0) return;
      curIndex = index;
      spring.x = spring.to = m.x;
      spring.v = 0;
      widthSpring.x = widthSpring.to = m.w;
      widthSpring.v = 0;
      indicator.style.transform = "translateX(" + m.x.toFixed(2) + "px)";
      indicator.style.width = m.w.toFixed(2) + "px";
      indicator.style.opacity = "1";
    }

    function moveTo(index, emitVfx) {
      var m = measure(index);
      if (!m || m.w <= 0) return;
      curIndex = index;
      if (isReduced) {
        snap(index);
        return;
      }
      spring.to = m.x;
      widthSpring.to = m.w;
      if (emitVfx && window.SakugaFX && m.item) {
        var fx = window.SakugaFX;
        var pt = fx.at(m.item, 0.5, 0.1);
        fx.ticks(pt.x, pt.y, { n: 3, r: 4, len: 10, dir: -Math.PI / 2, fan: 0.7, life: 0.3 });
      }
      if (!rafId) {
        lastTime = performance.now();
        rafId = requestAnimationFrame(stepFrame);
      }
    }

    function stepFrame(now) {
      var dt = Math.min(0.034, Math.max(0.001, (now - lastTime) / 1000));
      lastTime = now;
      var x = spring.step(dt);
      var w = widthSpring.step(dt);
      var stretch = 1 + Math.min(0.12, Math.abs(spring.v) * 0.00035);
      indicator.style.transform = "translateX(" + x.toFixed(2) + "px) scaleX(" + stretch.toFixed(4) + ")";
      indicator.style.width = Math.max(20, w).toFixed(2) + "px";
      indicator.style.opacity = "1";
      var done = Math.abs(x - spring.to) < 0.25 && Math.abs(spring.v) < 2 && Math.abs(w - widthSpring.to) < 0.25;
      if (done) {
        rafId = 0;
        indicator.style.transform = "translateX(" + spring.to.toFixed(2) + "px)";
        indicator.style.width = widthSpring.to.toFixed(2) + "px";
        return;
      }
      rafId = requestAnimationFrame(stepFrame);
    }

    requestAnimationFrame(function () { snap(curIndex); });
    window.addEventListener("resize", function () { snap(curIndex); });

    return { snap: snap, moveTo: moveTo };
  }

  /* ---------------- Accessible Looseleaf Toast ---------------- */
  var toastRegion = null;
  var toastTimer = null;
  function ensureToastRegion() {
    if (toastRegion) return toastRegion;
    toastRegion = document.createElement("div");
    toastRegion.className = "mini-toast-region";
    toastRegion.setAttribute("role", "status");
    toastRegion.setAttribute("aria-live", "polite");
    document.body.appendChild(toastRegion);
    return toastRegion;
  }

  function showToast(esText, enText) {
    var lang = document.documentElement.lang === "en" ? "en" : "es";
    var text = lang === "en" && enText ? enText : esText;
    if (!text) return;
    var region = ensureToastRegion();
    region.innerHTML = "";
    var card = document.createElement("div");
    card.className = "mini-toast";
    card.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 6 9 17l-5-5"/></svg><span></span>';
    card.querySelector("span").textContent = text;
    region.appendChild(card);
    if (!isReduced && window.SakugaFX) {
      requestAnimationFrame(function () {
        var fx = window.SakugaFX;
        var pt = fx.at(card, 0.08, 0.85);
        fx.puff(pt.x, pt.y, { n: 4, size: 7, vx: -18, vy: -8, life: 0.4 });
      });
    }
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () {
      card.classList.add("is-leaving");
      setTimeout(function () {
        if (card.parentNode === region) region.removeChild(card);
      }, 240);
    }, 2600);
  }

  /* ---------------- Non-blocking Download Burst ---------------- */
  function attachDownloadBurst(selector) {
    document.querySelectorAll(selector).forEach(function (link) {
      link.addEventListener("click", function () {
        // Never preventDefault — download starts immediately!
        link.classList.add("is-pressed");
        setTimeout(function () { link.classList.remove("is-pressed"); }, 240);
        var file = (link.getAttribute("href") || "").split("/").pop() || "mini-format";
        burstAt(link, { tone: "emerald", label: "v1.3.4", fx: 0.2 });
        showToast("Descargando " + file, "Downloading " + file);
      });
    });
  }

  /* ---------------- React-Bits-style Drafting Dot Grid Canvas ---------------- */
  function initDraftingGrid(canvas) {
    if (!canvas || isReduced) return;
    var ctx = canvas.getContext("2d");
    if (!ctx) return;
    var parent = canvas.parentElement;
    var dpr = Math.min(2, window.devicePixelRatio || 1);
    var width = 0, height = 0;
    var mx = -9999, my = -9999, active = false, visible = false, raf = 0;

    function resize() {
      var rect = parent.getBoundingClientRect();
      width = Math.max(1, Math.floor(rect.width));
      height = Math.max(1, Math.floor(rect.height));
      dpr = Math.min(2, window.devicePixelRatio || 1);
      canvas.width = width * dpr;
      canvas.height = height * dpr;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      draw();
    }

    function draw() {
      ctx.clearRect(0, 0, width, height);
      var dark = canvas.dataset.gridSurface === "dark" || isDark();
      var baseColor = dark ? "rgba(244, 241, 234, 0.13)" : "rgba(20, 23, 31, 0.14)";
      var glowColor = dark ? [46, 229, 165] : [12, 138, 97];
      var step = 34;
      var radius = 175;
      for (var y = 18; y < height; y += step) {
        for (var x = 18; x < width; x += step) {
          var dist = active ? Math.hypot(x - mx, y - my) : 9999;
          if (dist < radius) {
            var k = 1 - dist / radius;
            var ease = k * k;
            ctx.fillStyle = "rgba(" + glowColor[0] + "," + glowColor[1] + "," + glowColor[2] + "," + (0.18 + ease * 0.72).toFixed(3) + ")";
            ctx.beginPath();
            ctx.arc(x, y, 1.15 + ease * 1.9, 0, Math.PI * 2);
            ctx.fill();
          } else {
            ctx.fillStyle = baseColor;
            ctx.fillRect(x - 0.75, y - 0.75, 1.5, 1.5);
          }
        }
      }
    }

    function loop() {
      draw();
      if (active && visible) raf = requestAnimationFrame(loop);
      else raf = 0;
    }

    parent.addEventListener("pointermove", function (e) {
      var rect = parent.getBoundingClientRect();
      mx = e.clientX - rect.left;
      my = e.clientY - rect.top;
      active = true;
      if (visible && !raf) raf = requestAnimationFrame(loop);
    });
    parent.addEventListener("pointerleave", function () {
      active = false;
      draw();
    });

    if ("IntersectionObserver" in window) {
      new IntersectionObserver(function (entries) {
        visible = entries[0].isIntersecting;
        if (visible) draw();
        else if (raf) { cancelAnimationFrame(raf); raf = 0; }
      }, { threshold: 0.05 }).observe(parent);
    } else {
      visible = true;
    }

    window.addEventListener("resize", resize);
    resize();
  }

  /* ---------------- React-Bits Spotlight Cards ---------------- */
  function initSpotlights(selector) {
    if (isReduced) return;
    document.querySelectorAll(selector).forEach(function (card) {
      card.addEventListener("pointermove", function (e) {
        var r = card.getBoundingClientRect();
        card.style.setProperty("--mx", (e.clientX - r.left).toFixed(1) + "px");
        card.style.setProperty("--my", (e.clientY - r.top).toFixed(1) + "px");
      });
    });
  }

  /* ---------------- Smooth Tabular Number Roll ---------------- */
  function animateCount(el, from, to, formatFn, ms) {
    if (!el) return;
    if (isReduced || from === to) {
      el.textContent = formatFn(to);
      return;
    }
    var dur = ms || 340;
    var start = performance.now();
    function frame(now) {
      var k = Math.min(1, (now - start) / dur);
      var eased = 1 - Math.pow(1 - k, 3);
      var val = Math.round(from + (to - from) * eased);
      el.textContent = formatFn(val);
      if (k < 1) requestAnimationFrame(frame);
    }
    requestAnimationFrame(frame);
  }

  /* ---------------- Desktop Top Nav Spring Pill ---------------- */
  function initNavSpring() {
    var nav = document.querySelector(".site-header .nav-links");
    if (!nav || nav.querySelector(".nav-spring-pill")) return;
    var items = Array.prototype.slice.call(nav.querySelectorAll("li:not(.nav-cta) > a"));
    if (!items.length) return;
    var pill = document.createElement("span");
    pill.className = "nav-spring-pill";
    pill.setAttribute("aria-hidden", "true");
    nav.appendChild(pill);

    var spring = new MiniSpring(0, 380, 27);
    var widthSpring = new MiniSpring(0, 380, 28);
    var rafId = 0;
    var lastTime = 0;
    var currentIdx = items.findIndex(function (a) { return a.hasAttribute("aria-current"); });

    function place(idx, instant) {
      if (window.innerWidth < 960 || idx < 0 || !items[idx]) {
        pill.classList.remove("is-visible");
        return;
      }
      var cr = nav.getBoundingClientRect();
      var ir = items[idx].getBoundingClientRect();
      var x = ir.left - cr.left;
      var w = ir.width;
      if (w <= 0) return;
      pill.classList.add("is-visible");
      if (instant || isReduced) {
        spring.x = spring.to = x; spring.v = 0;
        widthSpring.x = widthSpring.to = w; widthSpring.v = 0;
        pill.style.transform = "translateX(" + x.toFixed(2) + "px)";
        pill.style.width = w.toFixed(2) + "px";
        return;
      }
      spring.to = x;
      widthSpring.to = w;
      if (!rafId) {
        lastTime = performance.now();
        rafId = requestAnimationFrame(step);
      }
    }

    function step(now) {
      var dt = Math.min(0.034, Math.max(0.001, (now - lastTime) / 1000));
      lastTime = now;
      var x = spring.step(dt);
      var w = widthSpring.step(dt);
      pill.style.transform = "translateX(" + x.toFixed(2) + "px)";
      pill.style.width = Math.max(24, w).toFixed(2) + "px";
      if (Math.abs(x - spring.to) < 0.25 && Math.abs(spring.v) < 2 && Math.abs(w - widthSpring.to) < 0.25) {
        rafId = 0;
        pill.style.transform = "translateX(" + spring.to.toFixed(2) + "px)";
        pill.style.width = widthSpring.to.toFixed(2) + "px";
        return;
      }
      rafId = requestAnimationFrame(step);
    }

    items.forEach(function (a, i) {
      a.addEventListener("pointerenter", function () { place(i, false); });
      a.addEventListener("focus", function () { place(i, false); });
    });
    nav.addEventListener("pointerleave", function () { place(currentIdx, false); });
    window.addEventListener("resize", function () { place(currentIdx, true); });
    requestAnimationFrame(function () { place(currentIdx, true); });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initNavSpring);
  } else {
    initNavSpring();
  }

  window.MiniFX = {
    Spring: MiniSpring,
    syncPalette: syncSakugaPalette,
    stamp: stamp,
    burstAt: burstAt,
    attachSpringTabs: attachSpringTabs,
    attachDownloadBurst: attachDownloadBurst,
    showToast: showToast,
    initDraftingGrid: initDraftingGrid,
    initSpotlights: initSpotlights,
    initNavSpring: initNavSpring,
    animateCount: animateCount
  };
})();
