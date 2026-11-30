/* site-fx.js — Shared Sakuga VFX, spotlight surfaces, download bursts & copy affordances across all subpages. */
(function () {
  "use strict";

  var isLanding = document.body && document.body.classList.contains("landing");
  if (isLanding) return;

  var doc = document.documentElement;
  var lang = doc.getAttribute("lang") || "es";
  var isEn = lang.toLowerCase().indexOf("en") === 0;
  var mqReduce = window.matchMedia ? window.matchMedia("(prefers-reduced-motion: reduce)") : null;
  var reduced = mqReduce ? mqReduce.matches : false;
  mqReduce?.addEventListener?.("change", function (e) { reduced = e.matches; });

  var fx = window.SakugaFX || null;
  var mini = window.MiniFX || null;

  if (mini && mini.syncPalette) mini.syncPalette();

  /* React Bits viewport drafting dot grid (subtle, reduced-motion & pointer safe) */
  (function initViewportGrid() {
    if (reduced) return;
    if (window.matchMedia && window.matchMedia("(pointer: coarse)").matches) return;
    var canvas = document.createElement("canvas");
    canvas.className = "sub-grid-canvas";
    canvas.setAttribute("aria-hidden", "true");
    document.body.prepend(canvas);
    var ctx = canvas.getContext("2d");
    if (!ctx) return;

    var w = 0, h = 0, dpr = 1, mx = -9999, my = -9999, active = false, raf = 0;
    function dark() {
      var rt = doc.getAttribute("data-theme");
      if (rt === "dark") return true;
      if (rt === "light") return false;
      return window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
    }
    function draw() {
      ctx.clearRect(0, 0, w, h);
      var isD = dark();
      var base = isD ? "rgba(244, 241, 234, 0.08)" : "rgba(20, 23, 31, 0.08)";
      var glow = isD ? [46, 229, 165] : [12, 138, 97];
      var step = 44, rad = 180;
      for (var y = 22; y < h; y += step) {
        for (var x = 22; x < w; x += step) {
          var dist = active ? Math.hypot(x - mx, y - my) : 9999;
          if (dist < rad) {
            var k = 1 - dist / rad;
            var e = k * k;
            ctx.fillStyle = "rgba(" + glow[0] + "," + glow[1] + "," + glow[2] + "," + (0.14 + e * 0.52).toFixed(3) + ")";
            ctx.beginPath();
            ctx.arc(x, y, 1.1 + e * 1.6, 0, Math.PI * 2);
            ctx.fill();
          } else {
            ctx.fillStyle = base;
            ctx.fillRect(x - 0.6, y - 0.6, 1.2, 1.2);
          }
        }
      }
    }
    function resize() {
      w = window.innerWidth;
      h = window.innerHeight;
      dpr = Math.min(2, window.devicePixelRatio || 1);
      canvas.width = w * dpr;
      canvas.height = h * dpr;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      draw();
    }
    window.addEventListener("pointermove", function (e) {
      mx = e.clientX;
      my = e.clientY;
      active = true;
      if (!raf) raf = requestAnimationFrame(function () { raf = 0; draw(); });
    }, { passive: true });
    window.addEventListener("pointerleave", function () { active = false; draw(); }, { passive: true });
    window.addEventListener("resize", resize);
    resize();
  })();

  /* Line Art Animation signal ribbon after primary page heading */
  (function injectLineArtRibbon() {
    var host = document.querySelector(".pg-intro, .val-heading, .ej-hero, .docs-article > .prose > h1, .story > h1, .eco-wrap > h1, .wip > h1, main h1");
    if (!host || document.querySelector(".mini-art-ribbon")) return;
    var ribbon = document.createElement("div");
    ribbon.className = "mini-art-ribbon";
    ribbon.setAttribute("aria-hidden", "true");
    ribbon.innerHTML =
      '<svg viewBox="0 0 420 24" preserveAspectRatio="xMidYMid meet">' +
      '<path class="mar-line" d="M16 12 H346"/>' +
      '<circle class="mar-node" cx="16" cy="12" r="4"/>' +
      '<text x="27" y="9">.mini</text>' +
      '<circle class="mar-node" cx="180" cy="12" r="4"/>' +
      '<text x="191" y="9">' + (isEn ? "validate" : "validar") + '</text>' +
      '<circle class="mar-node is-end" cx="346" cy="12" r="4"/>' +
      '<text x="357" y="9">JSON</text>' +
      '</svg>';
    if (host.matches(".pg-intro, .val-heading, .ej-hero")) {
      host.insertAdjacentElement("afterend", ribbon);
    } else {
      host.insertAdjacentElement("afterend", ribbon);
    }
  })();

  /* Playground desktop Sakuga spring indicator */
  (function initPgSpring() {
    var pgNav = document.querySelector(".pg-nav nav");
    if (!pgNav || pgNav.querySelector(".pg-spring-pill") || !mini || !mini.attachSpringTabs) return;
    var pill = document.createElement("span");
    pill.className = "pg-spring-pill";
    pill.setAttribute("aria-hidden", "true");
    pgNav.appendChild(pill);
    var btns = Array.prototype.slice.call(pgNav.querySelectorAll("button[data-tab]"));
    var spring = mini.attachSpringTabs(pgNav, {
      indicatorSelector: ".pg-spring-pill",
      itemSelector: "button[data-tab]",
      activeIndex: function (items) {
        return Math.max(0, items.findIndex(function (b) { return b.classList.contains("active"); }));
      }
    });
    if (!spring) return;
    pgNav.addEventListener("click", function (e) {
      var b = e.target.closest("button[data-tab]");
      if (!b) return;
      var i = btns.indexOf(b);
      if (i >= 0) spring.moveTo(i, !reduced);
    });
  })();

  /* Add React Bits spotlight class to subpage cards & panels */
  var cardSelectors = ".panel, .card, .eco-card, .cost-figure, .val-group, .story-before, .ej-own, .dl-item";
  var spotTargets = document.querySelectorAll(cardSelectors);
  spotTargets.forEach(function (el) { el.classList.add("spotlight-card"); });
  if (mini && mini.initSpotlights) {
    mini.initSpotlights(".spotlight-card");
  }

  /* Download sparks + toast */
  if (mini && mini.attachDownloadBurst) {
    mini.attachDownloadBurst('a[download]');
  }

  /* Primary interactive controls -> Sakuga micro-kick + burst */
  var actionSelector = [
    ".btn-solid",
    ".btn-accent",
    "button.primary",
    "#breakIt",
    "#toMini",
    "#story-run",
    "#story-next",
    "#ecoSim",
    "#sm-enviar",
    "#sm-pagar",
    ".pg-nav nav button",
    ".seg button",
    ".docs-side a"
  ].join(", ");

  document.addEventListener("click", function (e) {
    var btn = e.target.closest(actionSelector);
    if (!btn) return;
    if (reduced) return;

    if (fx) {
      if (fx.ticks && fx.at) {
        var pt = fx.at(btn, 0.5, 0.2);
        fx.ticks(pt.x, pt.y, { n: 3, r: 7, len: 10, dir: -Math.PI / 2, fan: 0.8, life: 0.28 });
      }
      if (fx.wob && btn.matches(".btn-solid, .btn-accent, button.primary, #story-run, #story-next, #ecoSim, #sm-enviar, #toMini")) {
        fx.wob(btn, 0.9);
      }
    }

    if (mini && mini.burstAt) {
      if (btn.matches("#breakIt")) {
        mini.burstAt(btn, { tone: "vermilion", label: "E01" });
      } else if (btn.matches("#toMini, #story-next, #ecoSim")) {
        mini.burstAt(btn, { tone: "emerald" });
      } else if (btn.matches(".btn-solid, .btn-accent, button.primary")) {
        mini.burstAt(btn, { tone: "emerald" });
      }
    }
  }, { passive: true });

  /* Theme button on Playground -> re-sync SakugaFX ink colors */
  var themeBtn = document.getElementById("themeBtn");
  if (themeBtn && mini && mini.syncPalette) {
    themeBtn.addEventListener("click", function () {
      setTimeout(function () {
        mini.syncPalette();
        if (fx && fx.ticks && fx.at && !reduced) {
          var pt = fx.at(themeBtn, 0.5, 0.5);
          fx.ticks(pt.x, pt.y, { n: 4, r: 10, len: 10, life: 0.3 });
        }
      }, 20);
    });
  }

  /* Disclosure toggle subtle tick */
  document.addEventListener("toggle", function (e) {
    var det = e.target;
    if (!det || det.tagName !== "DETAILS" || !det.open || reduced) return;
    if (fx && fx.ticks && fx.at) {
      var sum = det.querySelector("summary") || det;
      var pt = fx.at(sum, 0.08, 0.5);
      fx.ticks(pt.x, pt.y, { n: 3, r: 8, len: 9, life: 0.26 });
    }
  }, true);

  /* Copy buttons for standalone documentation <pre> blocks */
  var copyLabel = isEn ? "Copy" : "Copiar";
  var copiedLabel = isEn ? "Copied" : "Copiado";
  document.querySelectorAll(".prose pre").forEach(function (pre) {
    if (pre.closest(".guide-commands")) return;
    if (pre.parentElement && pre.parentElement.classList.contains("pre-copy-wrap")) return;
    var text = (pre.textContent || "").trim();
    if (!text) return;

    var wrap = document.createElement("div");
    wrap.className = "pre-copy-wrap";
    pre.parentNode.insertBefore(wrap, pre);
    wrap.appendChild(pre);

    var btn = document.createElement("button");
    btn.type = "button";
    btn.className = "pre-copy-btn";
    btn.textContent = copyLabel;
    btn.setAttribute("aria-label", copyLabel);
    wrap.appendChild(btn);

    btn.addEventListener("click", function () {
      if (!navigator.clipboard || !navigator.clipboard.writeText) return;
      navigator.clipboard.writeText(text).then(function () {
        btn.setAttribute("data-done", "1");
        btn.textContent = copiedLabel;
        if (!reduced && mini && mini.burstAt) {
          mini.burstAt(btn, { tone: "emerald" });
        }
        if (mini && mini.showToast) {
          mini.showToast(isEn ? "Snippet copied to clipboard" : "Fragmento copiado al portapapeles");
        }
        setTimeout(function () {
          btn.removeAttribute("data-done");
          btn.textContent = copyLabel;
        }, 1600);
      }).catch(function () {});
    });
  });

  /* Command block copy feedback in Base (.cmd .copy) */
  document.addEventListener("click", function (e) {
    var copyBtn = e.target.closest(".cmd .copy, .guide-copy");
    if (!copyBtn || reduced) return;
    if (mini && mini.burstAt) mini.burstAt(copyBtn, { tone: "emerald" });
  }, { passive: true });
})();
