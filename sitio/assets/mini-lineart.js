/* mini-lineart.js — Living Line-Art SVG Architecture Pipeline.
 * Inspired by JDhruv14/line-art-animation: crisp ink strokes, paper bands,
 * damped Spring & Pendulum physics, and selective Repair routing. */
(function () {
  "use strict";

  var svg = document.getElementById("pipeline-lineart");
  if (!svg) return;

  var REDUCED_MQ = window.matchMedia ? window.matchMedia("(prefers-reduced-motion: reduce)") : null;
  var reduced = REDUCED_MQ ? REDUCED_MQ.matches : false;
  REDUCED_MQ?.addEventListener?.("change", function (e) { reduced = e.matches; });

  var packetsGroup = svg.querySelector("#pipe-packets");
  var chipsGroup = svg.querySelector("#pipe-chips");
  var needle = svg.querySelector("#pipe-pendulum");
  var stampArm = svg.querySelector("#pipe-stamp-arm");
  var stageNodes = Array.prototype.slice.call(svg.querySelectorAll("[data-svg-stage]"));
  var stageButtons = Array.prototype.slice.call(document.querySelectorAll("[data-pipe-stage]"));
  var detailBox = document.getElementById("pipe-detail");

  /* Physics solvers adapted from line-art-animation motion primitives */
  function Spring(val, k, d) {
    this.x = val;
    this.to = val;
    this.v = 0;
    this.k = k || 220;
    this.d = d || 18;
  }
  Spring.prototype.step = function (dt) {
    var f = -this.k * (this.x - this.to) - this.d * this.v;
    this.v += f * dt;
    this.x += this.v * dt;
    return this.x;
  };

  function Pendulum(angle, omega, gLen, damp) {
    this.a = angle || 0;
    this.to = 0;
    this.w = omega || 0;
    this.g = gLen || 140;
    this.d = damp || 8.5;
  }
  Pendulum.prototype.step = function (dt) {
    var f = -this.g * Math.sin(this.a - this.to) - this.d * this.w;
    this.w += f * dt;
    this.a += this.w * dt;
    return this.a;
  };

  var pendulum = new Pendulum(0, 0, 180, 9.5);
  var stampSpring = new Spring(0, 280, 16);
  var selectedStage = 0;

  var STAGE_COPY = {
    es: [
      "contract.json + schema.json: infiere tipos, enums y orden desde tus muestras JSON o Pydantic.",
      "prompt.lean.es.md: 68–100 tokens con prefijo KV-cache en byte 0; la IA emite .mini sin claves repetidas.",
      "repair.py + E01–E21: limpia Markdown/BOM/CRLF y aísla solo la línea inválida; conserva el resto intacto.",
      "doc.to_canonical(): restaura los objetos JSON originales sin coerción de tipos."
    ],
    en: [
      "contract.json + schema.json: infers types, enums, and field order from JSON samples or Pydantic.",
      "prompt.lean.en.md: 68–100 tokens with KV-cache prefix at byte 0; AI emits .mini without repeated keys.",
      "repair.py + E01–E21: strips Markdown/BOM/CRLF and isolates only the invalid line, preserving valid rows.",
      "doc.to_canonical(): restores the exact original JSON objects with zero type coercion."
    ]
  };

  function selectStage(idx, withBurst) {
    selectedStage = idx;
    var lang = document.documentElement.lang === "en" ? "en" : "es";
    stageNodes.forEach(function (g, i) { g.classList.toggle("is-active", i === idx); });
    stageButtons.forEach(function (btn, i) {
      btn.setAttribute("aria-pressed", String(i === idx));
      btn.classList.toggle("is-active", i === idx);
    });
    if (detailBox) {
      detailBox.textContent = STAGE_COPY[lang][idx] || "";
    }
    if (withBurst && window.MiniFX && stageButtons[idx]) {
      window.MiniFX.burstAt(stageButtons[idx], { tone: idx === 2 ? "vermilion" : "emerald", fx: 0.5, fy: 0.15 });
    }
  }

  stageButtons.forEach(function (btn) {
    btn.addEventListener("click", function () {
      selectStage(Number(btn.dataset.pipeStage), true);
    });
  });
  stageNodes.forEach(function (node) {
    node.style.cursor = "pointer";
    node.addEventListener("click", function () {
      selectStage(Number(node.dataset.svgStage), true);
    });
  });

  function elSvg(tag, attrs) {
    var n = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (var k in attrs) n.setAttribute(k, attrs[k]);
    return n;
  }

  /* Static crisp state for reduced-motion or initial frame */
  function renderStatic() {
    if (!packetsGroup || !chipsGroup) return;
    packetsGroup.innerHTML = "";
    chipsGroup.innerHTML = "";
    // 1. Bulky JSON card entering compactor
    var jCard = elSvg("g", { transform: "translate(232, 92)" });
    jCard.appendChild(elSvg("rect", { x: -24, y: -15, width: 48, height: 30, rx: 4, class: "la-pkt-json" }));
    jCard.appendChild(elSvg("path", { d: "M-14 -4h28M-14 4h18", class: "la-pkt-ink" }));
    packetsGroup.appendChild(jCard);

    // 2. Ejected syntax noise chips
    ["{", "}", '""'].forEach(function (sym, i) {
      var t = elSvg("text", { x: 356 + i * 16, y: 52 - i * 8, class: "la-chip-txt" });
      t.textContent = sym;
      chipsGroup.appendChild(t);
    });

    // 3. Compact .mini row passing gate + 1 routed through Repair loop
    var mCard = elSvg("g", { transform: "translate(495, 92)" });
    mCard.appendChild(elSvg("rect", { x: -16, y: -7, width: 32, height: 14, rx: 3, class: "la-pkt-mini" }));
    packetsGroup.appendChild(mCard);

    var rCard = elSvg("g", { transform: "translate(625, 166)" });
    rCard.appendChild(elSvg("rect", { x: -18, y: -8, width: 36, height: 16, rx: 3, class: "la-pkt-err" }));
    packetsGroup.appendChild(rCard);

    // 4. Validated JSON arriving
    var outCard = elSvg("g", { transform: "translate(772, 92)" });
    outCard.appendChild(elSvg("rect", { x: -20, y: -12, width: 40, height: 24, rx: 4, class: "la-pkt-ok" }));
    outCard.appendChild(elSvg("path", { d: "M-6 0l4 4 9-9", class: "la-pkt-check" }));
    packetsGroup.appendChild(outCard);
  }

  /* Live animation loop (pauses offscreen) */
  var packets = [];
  var chips = [];
  var spawnTimer = 0;
  var seq = 0;
  var visible = false;
  var raf = 0;
  var lastTs = 0;

  function spawnPacket() {
    seq += 1;
    var isRepair = seq % 4 === 0;
    packets.push({ t: 0, dur: isRepair ? 4.4 : 3.6, repair: isRepair, ejected: false, flagged: false });
    stampSpring.v = -160;
  }

  function spawnChips() {
    ["{", '"', "}"].forEach(function (sym, idx) {
      chips.push({
        sym: sym,
        x: 352 + idx * 7,
        y: 86,
        vx: -14 + idx * 18,
        vy: -54 - idx * 14,
        t: 0,
        life: 0.72
      });
    });
  }

  function pointOnPipeline(p) {
    // Pipeline rails across viewBox 0..920 x 0..210
    // Stations: [110,92], [355,92], [625,92], [835,92]
    var u = Math.min(1, p.t / p.dur);
    if (!p.repair) {
      return { x: 145 + u * 655, y: 92, phase: u < 0.32 ? "json" : u < 0.75 ? "mini" : "out" };
    }
    // Repair packet dips along lower bypass arc between x=540..710
    var x = 145 + u * 655;
    if (u < 0.32) return { x: x, y: 92, phase: "json" };
    if (u < 0.54) return { x: x, y: 92, phase: "mini" };
    if (u < 0.80) {
      var k = (u - 0.54) / 0.26;
      var arc = Math.sin(k * Math.PI);
      return { x: x, y: 92 + arc * 74, phase: k < 0.55 ? "err" : "repaired" };
    }
    return { x: x, y: 92, phase: "out" };
  }

  function tick(now) {
    var dt = Math.min(0.034, Math.max(0.001, (now - lastTs) / 1000));
    lastTs = now;

    spawnTimer += dt;
    if (spawnTimer >= 1.15) {
      spawnTimer = 0;
      spawnPacket();
    }

    var anyErr = false;
    packets = packets.filter(function (p) {
      p.t += dt;
      var u = p.t / p.dur;
      if (!p.ejected && u >= 0.32) {
        p.ejected = true;
        spawnChips();
      }
      if (p.repair && !p.flagged && u >= 0.54) {
        p.flagged = true;
        pendulum.w += 5.2;
      }
      if (p.repair && u >= 0.54 && u <= 0.76) anyErr = true;
      return u < 1;
    });

    pendulum.to = anyErr ? 0.55 : -0.06;
    var pAngle = pendulum.step(dt) * (180 / Math.PI);
    if (needle) {
      needle.setAttribute("transform", "rotate(" + pAngle.toFixed(2) + " 625 60)");
      needle.classList.toggle("is-alert", anyErr);
    }

    var armY = stampSpring.step(dt);
    if (stampArm) {
      stampArm.setAttribute("transform", "translate(0 " + Math.max(-7, Math.min(4, armY * 0.04)).toFixed(2) + ")");
    }

    chips = chips.filter(function (c) {
      c.t += dt;
      c.x += c.vx * dt;
      c.y += c.vy * dt;
      c.vy += 120 * dt;
      return c.t < c.life;
    });

    if (packetsGroup && chipsGroup) {
      packetsGroup.innerHTML = "";
      packets.forEach(function (p) {
        var pos = pointOnPipeline(p);
        var g = elSvg("g", { transform: "translate(" + pos.x.toFixed(1) + "," + pos.y.toFixed(1) + ")" });
        if (pos.phase === "json") {
          g.appendChild(elSvg("rect", { x: -20, y: -13, width: 40, height: 26, rx: 4, class: "la-pkt-json" }));
          g.appendChild(elSvg("path", { d: "M-11 -3h22M-11 4h14", class: "la-pkt-ink" }));
        } else if (pos.phase === "mini" || pos.phase === "repaired") {
          g.appendChild(elSvg("rect", { x: -14, y: -6.5, width: 28, height: 13, rx: 3, class: "la-pkt-mini" }));
        } else if (pos.phase === "err") {
          g.appendChild(elSvg("rect", { x: -16, y: -7.5, width: 32, height: 15, rx: 3, class: "la-pkt-err" }));
        } else {
          g.appendChild(elSvg("rect", { x: -16, y: -10, width: 32, height: 20, rx: 4, class: "la-pkt-ok" }));
          g.appendChild(elSvg("path", { d: "M-5 0l3.5 3.5L7 -4.5", class: "la-pkt-check" }));
        }
        packetsGroup.appendChild(g);
      });

      chipsGroup.innerHTML = "";
      chips.forEach(function (c) {
        var alpha = Math.max(0, 1 - c.t / c.life);
        var txt = elSvg("text", {
          x: c.x.toFixed(1),
          y: c.y.toFixed(1),
          class: "la-chip-txt",
          opacity: alpha.toFixed(2)
        });
        txt.textContent = c.sym;
        chipsGroup.appendChild(txt);
      });
    }

    if (visible && !reduced) {
      raf = requestAnimationFrame(tick);
    } else {
      raf = 0;
    }
  }

  selectStage(0, false);
  renderStatic();

  if (!reduced && "IntersectionObserver" in window) {
    new IntersectionObserver(function (entries) {
      visible = entries[0].isIntersecting;
      if (visible && !raf) {
        if (!packets.length) spawnPacket();
        lastTs = performance.now();
        raf = requestAnimationFrame(tick);
      } else if (!visible && raf) {
        cancelAnimationFrame(raf);
        raf = 0;
      }
    }, { threshold: 0.1 }).observe(svg);
  }
})();
