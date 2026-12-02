/* mini-format — controles de la portada, laboratorios interactivos y animación con Sakuga VFX. */
(function () {
  "use strict";
  var preferenciaMovimiento = window.matchMedia("(prefers-reduced-motion: reduce)");
  var sinMovimiento = preferenciaMovimiento.matches;
  var efectos = window.SakugaFX;
  var miniFx = window.MiniFX;
  var IS_EN = document.documentElement.lang === "en";
  preferenciaMovimiento.addEventListener?.("change", function (event) { sinMovimiento = event.matches; });

  /* ---------------- 1. Hero Workbench + Sakuga Button + Spring Indicator ---------------- */
  var nextExample = document.querySelector("[data-example-next]");
  if (nextExample) {
    var example = nextExample.closest("fieldset");
    var stages = Array.from(example.querySelectorAll('input[name="example-format"]'));
    var animatedNext = window.customElements?.get("sakuga-button") ? document.createElement("sakuga-button") : null;
    var activeNext = nextExample;
    var flowNodes = example.querySelector(".flow-nodes");
    var flowSpring = miniFx && flowNodes ? miniFx.attachSpringTabs(flowNodes, {
      indicatorSelector: ".flow-indicator",
      itemSelector: "label.flow-node",
      activeIndex: function () { return Math.max(0, stages.findIndex(function (s) { return s.checked; })); }
    }) : null;

    function advanceExample(event) {
      var current = stages.findIndex(function (stage) { return stage.checked; });
      var following = stages[(current + 1) % stages.length];
      following.click();
      if (following.id === "view-json") event.currentTarget.done?.();
    }

    function showExampleButton() {
      var button = !sinMovimiento && animatedNext ? animatedNext : nextExample;
      button.hidden = false;
      if (button !== activeNext) {
        var transferFocus = document.activeElement === activeNext;
        button.append(...activeNext.childNodes);
        activeNext.replaceWith(button);
        activeNext = button;
        if (transferFocus) button.focus();
      }
    }

    nextExample.addEventListener("click", advanceExample);
    if (animatedNext) {
      animatedNext.className = nextExample.className;
      animatedNext.dataset.exampleNext = "";
      animatedNext.addEventListener("click", advanceExample);
    }
    showExampleButton();
    preferenciaMovimiento.addEventListener?.("change", showExampleButton);

    example.addEventListener("change", function (event) {
      if (event.target.name !== "example-format") return;
      var idx = stages.findIndex(function (s) { return s.id === event.target.id; });
      if (flowSpring && idx >= 0) flowSpring.moveTo(idx, !sinMovimiento);
      if (!efectos || sinMovimiento) return;
      var label = example.querySelector('label[for="' + event.target.id + '"]');
      if (!label) return;
      var point = efectos.at(label, .78, .12);
      efectos.ticks(point.x, point.y, { n: 3, r: 4, len: 12, dir: -.95, life: .34 });
    });
  }

  /* ---------------- 2. Atmosphere, Spotlights & Download Burst ---------------- */
  if (miniFx) {
    miniFx.initDraftingGrid(document.getElementById("hero-grid"));
    miniFx.initDraftingGrid(document.getElementById("install-grid"));
    miniFx.initSpotlights(".spotlight-card");
    miniFx.attachDownloadBurst("a[data-download-fx]");
  }

  /* ---------------- 3. Copy Commands + Sakuga Glint & Toast ---------------- */
  document.querySelectorAll(".cmd .copy").forEach(function (btn) {
    var reset;
    btn.addEventListener("click", function () {
      var code = btn.parentElement.querySelector("code");
      if (!code || !navigator.clipboard) return;
      navigator.clipboard.writeText(code.textContent.trim()).then(function () {
        btn.dataset.done = "1";
        clearTimeout(reset);
        reset = setTimeout(function () { delete btn.dataset.done; }, 1600);
        if (efectos && !sinMovimiento) {
          var point = efectos.at(btn, .72, .24);
          efectos.kira(point.x, point.y, { r: 11, life: .45 });
        }
        miniFx?.showToast("Comando copiado", "Command copied");
      }).catch(function () {});
    });
  });

  document.querySelectorAll("#flujo-animado > summary, #prueba-tokens > summary").forEach(function (summary) {
    summary.addEventListener("click", function () {
      if (!efectos || sinMovimiento || summary.parentElement.open) return;
      var point = efectos.at(summary.querySelector(".run-play") || summary, .12, .35);
      efectos.ticks(point.x, point.y, { n: 3, r: 4, len: 15, dir: -1.05, life: .42 });
    });
  });

  /* ---------------- 4. Token X-Ray Compactor (#lab-xray) ---------------- */
  var XRAY_DATA = {
    tickets: {
      json: 443,
      mini: 182,
      saveEs: "-58,9 % tokens",
      saveEn: "-58.9% tokens",
      noiseEs: "Claves repetidas ×20",
      noiseEn: "Repeated keys ×20",
      scopeEs: "Solo salida (182 tok en .mini rows; 185 con cabecera).",
      scopeEn: "Output only (182 tok in .mini rows; 185 with header).",
      jsonHtml: '<span class="xn">[</span>\n  <span class="xn">{"</span><span class="xk">id</span><span class="xn">":</span>1<span class="xn">,"</span><span class="xk">categoria</span><span class="xn">":"</span>acceso<span class="xn">","</span><span class="xk">prioridad</span><span class="xn">":"</span>alta<span class="xn">","</span><span class="xk">titulo</span><span class="xn">":"</span>Error al iniciar sesión<span class="xn">"},</span>\n  <span class="xn">{"</span><span class="xk">id</span><span class="xn">":</span>2<span class="xn">,"</span><span class="xk">categoria</span><span class="xn">":"</span>facturacion<span class="xn">","</span><span class="xk">prioridad</span><span class="xn">":"</span>alta<span class="xn">","</span><span class="xk">titulo</span><span class="xn">":"</span>Cobro duplicado<span class="xn">"}</span>\n<span class="xn">]</span>',
      miniHtml: '<span class="xm-val">1</span> <span class="xm-enum">alta</span> <span class="xm-key">acceso</span> Error al iniciar sesión\n<span class="xm-val">2</span> <span class="xm-enum">alta</span> <span class="xm-key">facturacion</span> Cobro duplicado'
    },
    products: {
      json: 89310,
      mini: 60659,
      saveEs: "-32,1 % tokens",
      saveEn: "-32.1% tokens",
      noiseEs: "Claves y URLs ×194",
      noiseEn: "Keys & URLs ×194",
      scopeEs: "Documento completo con esquema (194 productos DummyJSON).",
      scopeEn: "Complete document with schema (194 DummyJSON products).",
      jsonHtml: '<span class="xn">{"</span><span class="xk">id</span><span class="xn">":</span>1<span class="xn">,"</span><span class="xk">title</span><span class="xn">":"</span>Essence Mascara<span class="xn">","</span><span class="xk">price</span><span class="xn">":</span>9.99<span class="xn">,"</span><span class="xk">qr</span><span class="xn">":"</span>https://cdn.dummyjson.com/...<span class="xn">"}</span>',
      miniHtml: '<span class="xm-key">products|v=2.0|n=194|s=sp|z=1|p=[[24,"https://cdn.dummyjson.com/"]]</span>\n<span class="xm-val">1</span> <span class="xm-enum">9.99</span> Essence Mascara'
    },
    users: {
      json: 91251,
      mini: 38442,
      saveEs: "-57,9 % tokens",
      saveEn: "-57.9% tokens",
      noiseEs: "Esquema repetido ×208",
      noiseEn: "Repeated schema ×208",
      scopeEs: "Documento completo con esquema (208 usuarios DummyJSON).",
      scopeEn: "Complete document with schema (208 DummyJSON users).",
      jsonHtml: '<span class="xn">{"</span><span class="xk">id</span><span class="xn">":</span>1<span class="xn">,"</span><span class="xk">country</span><span class="xn">":"</span>United States<span class="xn">","</span><span class="xk">coin</span><span class="xn">":"</span>Bitcoin<span class="xn">","</span><span class="xk">role</span><span class="xn">":"</span>admin<span class="xn">"}</span>',
      miniHtml: '<span class="xm-key">users|v=2.0|n=208|s=sp|d=[[26,"United States"],[48,"Bitcoin"]]</span>\n<span class="xm-val">1</span> <span class="xm-enum">admin</span> ...'
    },
    earthquakes12k: {
      json: 3151154,
      mini: 1444726,
      saveEs: "-54,2 % tokens",
      saveEn: "-54.2% tokens",
      noiseEs: "30 claves repetidas ×12.500",
      noiseEn: "30 repeated keys ×12,500",
      scopeEs: "12.500 sismos reales USGS + esquema (115,6 vs 252,1 tok/evento).",
      scopeEn: "12,500 real USGS quakes + schema (115.6 vs 252.1 tok/event).",
      jsonHtml: '<span class="xn">{"</span><span class="xk">type</span><span class="xn">":"</span>Feature<span class="xn">","</span><span class="xk">properties</span><span class="xn">":{"</span><span class="xk">mag</span><span class="xn">":</span>1.2<span class="xn">,"</span><span class="xk">place</span><span class="xn">":"</span>38 km SSE of Goldfield, NV<span class="xn">"}}</span>',
      miniHtml: '<span class="xm-key">earthquakes|v=2.0|n=12500|s=sp|z=1|dt=[2,3]|e=[...]</span>\n<span class="xm-val">0</span> <span class="xm-enum">1.2</span> ... 38 km SSE of Goldfield, NV'
    }
  };

  var xrayRoot = document.getElementById("lab-xray");
  if (xrayRoot) {
    var xrayStage = xrayRoot.querySelector(".xray-stage");
    var xrayPresetsWrap = xrayRoot.querySelector(".xray-presets");
    var xrayBtns = Array.from(xrayRoot.querySelectorAll("[data-xray-preset]"));
    var xrayToggle = document.getElementById("xray-toggle");
    var xrayCountEl = xrayRoot.querySelector("[data-xray-count]");
    var xrayLabelEl = xrayRoot.querySelector("[data-xray-label]");
    var xrayBadgeEl = xrayRoot.querySelector("[data-xray-badge]");
    var xrayScopeEl = xrayRoot.querySelector("[data-xray-scope]");
    var xrayJsonEl = xrayRoot.querySelector("[data-xray-json]");
    var xrayMiniEl = xrayRoot.querySelector("[data-xray-mini]");
    var xrayJsonPre = xrayJsonEl?.querySelector("code");
    var xrayMiniPre = xrayMiniEl?.querySelector("code");
    var xrayCur = "tickets";
    var xrayMode = "json";
    var xrayDisplayed = XRAY_DATA.tickets.json;

    var xraySpring = miniFx && xrayPresetsWrap ? miniFx.attachSpringTabs(xrayPresetsWrap, {
      indicatorSelector: ".spring-pill",
      itemSelector: "[data-xray-preset]",
      activeIndex: function (items) { return Math.max(0, items.findIndex(function (b) { return b.getAttribute("aria-pressed") === "true"; })); }
    }) : null;

    function fmtNum(n) {
      return new Intl.NumberFormat(IS_EN ? "en-US" : "es-ES").format(n);
    }

    function renderXray(animate) {
      var d = XRAY_DATA[xrayCur];
      var isMini = xrayMode === "mini";
      var target = isMini ? d.mini : d.json;
      xrayStage.setAttribute("data-xray-mode", xrayMode);
      xrayJsonEl.hidden = isMini;
      xrayMiniEl.hidden = !isMini;
      if (xrayJsonPre) xrayJsonPre.innerHTML = d.jsonHtml;
      if (xrayMiniPre) xrayMiniPre.innerHTML = d.miniHtml;
      xrayToggle.setAttribute("aria-pressed", String(isMini));
      xrayToggle.querySelector(".toggle-to-mini").hidden = isMini;
      xrayToggle.querySelector(".toggle-to-json").hidden = !isMini;
      if (xrayLabelEl) {
        xrayLabelEl.textContent = isMini
          ? (IS_EN ? ".mini compact" : ".mini compacto")
          : (IS_EN ? "Compact JSON" : "JSON compacto");
      }
      if (xrayBadgeEl) {
        xrayBadgeEl.className = "delta-badge " + (isMini ? "is-saved" : "is-noise");
        xrayBadgeEl.textContent = isMini ? (IS_EN ? d.saveEn : d.saveEs) : (IS_EN ? d.noiseEn : d.noiseEs);
      }
      if (xrayScopeEl) xrayScopeEl.textContent = IS_EN ? d.scopeEn : d.scopeEs;
      if (animate && miniFx) miniFx.animateCount(xrayCountEl, xrayDisplayed, target, fmtNum, 320);
      else xrayCountEl.textContent = fmtNum(target);
      xrayDisplayed = target;
    }

    xrayBtns.forEach(function (btn, idx) {
      btn.addEventListener("click", function () {
        xrayCur = btn.dataset.xrayPreset;
        xrayBtns.forEach(function (b) {
          var on = b === btn;
          b.setAttribute("aria-pressed", String(on));
          b.classList.toggle("is-active", on);
        });
        xraySpring?.moveTo(idx, !sinMovimiento);
        renderXray(true);
      });
    });

    xrayToggle.addEventListener("click", function () {
      xrayMode = xrayMode === "json" ? "mini" : "json";
      renderXray(true);
      if (miniFx) {
        var d = XRAY_DATA[xrayCur];
        miniFx.burstAt(xrayToggle, {
          tone: xrayMode === "mini" ? "emerald" : "vermilion",
          label: xrayMode === "mini" ? (IS_EN ? d.saveEn.replace(" tokens", "") : d.saveEs.replace(" tokens", "")) : "JSON"
        });
      }
    });
  }

  /* ---------------- 5. max_tokens Cutoff Simulator (#lab-cutoff) ---------------- */
  var cutoffRange = document.getElementById("cutoff-range");
  if (cutoffRange) {
    var pctOut = document.getElementById("cutoff-pct");
    var jsonStat = document.getElementById("cutoff-json-stat");
    var miniStat = document.getElementById("cutoff-mini-stat");
    var jsonNote = document.getElementById("cutoff-json-note");
    var miniNote = document.getElementById("cutoff-mini-note");
    var jsonStrip = document.getElementById("cutoff-json-strip");
    var miniStrip = document.getElementById("cutoff-mini-strip");
    var lastPuffAt = 0;

    function renderCutoff() {
      var pct = Number(cutoffRange.value);
      var total = 20;
      var complete = pct === 100 ? 20 : Math.floor((pct * total) / 100);
      var hasCut = pct < 100;
      if (pctOut) pctOut.textContent = pct + "%";

      if (jsonStrip) {
        jsonStrip.innerHTML = "";
        for (var i = 0; i < total; i++) {
          var cell = document.createElement("span");
          if (!hasCut) cell.className = "ticket-cell is-ok";
          else if (i < complete) cell.className = "ticket-cell is-lost";
          else if (i === complete) cell.className = "ticket-cell is-cut";
          else cell.className = "ticket-cell";
          jsonStrip.appendChild(cell);
        }
      }
      if (miniStrip) {
        miniStrip.innerHTML = "";
        for (var j = 0; j < total; j++) {
          var mcell = document.createElement("span");
          if (j < complete) mcell.className = "ticket-cell is-ok";
          else if (hasCut && j === complete) mcell.className = "ticket-cell is-cut";
          else mcell.className = "ticket-cell";
          miniStrip.appendChild(mcell);
        }
      }

      if (jsonStat) {
        jsonStat.textContent = (hasCut ? "0" : "20") + " / 20";
        jsonStat.className = "lane-stat " + (hasCut ? "is-bad" : "is-good");
      }
      if (miniStat) {
        miniStat.textContent = complete + " / 20";
      }
      if (jsonNote) {
        jsonNote.textContent = hasCut
          ? (IS_EN ? "SyntaxError at tail: all " + complete + " valid records lost." : "SyntaxError al final: pierdes los " + complete + " válidos.")
          : (IS_EN ? "Complete JSON: 20 of 20 records parsed." : "JSON completo: 20 de 20 registros leídos.");
      }
      if (miniNote) {
        var missing = total - complete;
        miniNote.textContent = hasCut
          ? (IS_EN ? "Keeps " + complete + "; requests only " + missing + " missing." : "Conserva " + complete + "; pide solo " + missing + " faltantes.")
          : (IS_EN ? "All 20 rows verified and delivered." : "Las 20 filas validadas y entregadas.");
      }
    }

    cutoffRange.addEventListener("input", function () {
      renderCutoff();
      if (efectos && !sinMovimiento && performance.now() - lastPuffAt > 140) {
        lastPuffAt = performance.now();
        var ratio = (Number(cutoffRange.value) - 30) / 70;
        var pt = efectos.at(cutoffRange, 0.06 + ratio * 0.88, 0.4);
        efectos.puff(pt.x, pt.y, { n: 3, size: 6, vx: 0, vy: -12, life: 0.35 });
      }
    });
    cutoffRange.addEventListener("change", function () {
      var pct = Number(cutoffRange.value);
      if (miniFx && !sinMovimiento) {
        miniFx.burstAt(cutoffRange, {
          tone: pct === 100 ? "emerald" : "vermilion",
          label: pct === 100 ? "20/20" : Math.floor(pct * 20 / 100) + "/20"
        });
      }
    });
    renderCutoff();
  }

  /* ---------------- 6. Accessible Tablists + Spring Pills ---------------- */
  document.querySelectorAll('[role="tablist"]').forEach(function (list) {
    var tabs = Array.prototype.slice.call(list.querySelectorAll('[role="tab"]'));
    var spring = miniFx ? miniFx.attachSpringTabs(list, {
      indicatorSelector: ".spring-pill",
      itemSelector: '[role="tab"]'
    }) : null;

    function activar(tab, emitVfx) {
      tabs.forEach(function (t, idx) {
        var on = t === tab;
        t.setAttribute("aria-selected", String(on));
        t.tabIndex = on ? 0 : -1;
        var panel = document.getElementById(t.dataset.panel);
        if (panel) panel.hidden = !on;
        if (on && spring) spring.moveTo(idx, emitVfx);
      });
    }
    tabs.forEach(function (t) { t.tabIndex = t.getAttribute("aria-selected") === "true" ? 0 : -1; });
    list.addEventListener("click", function (e) {
      var t = e.target.closest('[role="tab"]');
      if (t) activar(t, !sinMovimiento);
    });
    list.addEventListener("keydown", function (e) {
      var i = tabs.indexOf(document.activeElement);
      if (i < 0) return;
      var j = e.key === "ArrowRight" ? (i + 1) % tabs.length
        : e.key === "ArrowLeft" ? (i + tabs.length - 1) % tabs.length
        : e.key === "Home" ? 0
        : e.key === "End" ? tabs.length - 1
        : null;
      if (j === null) return;
      e.preventDefault();
      tabs[j].focus();
      activar(tabs[j], !sinMovimiento);
    });
  });

  /* ---------------- 7. Reveal on Scroll ---------------- */
  var obs = document.querySelectorAll(".js-chart, .rv, .landing-proof .cost-overview");
  if (sinMovimiento || !("IntersectionObserver" in window)) {
    obs.forEach(function (el) { el.classList.add("reveal", "in"); });
  } else {
    var io = new IntersectionObserver(function (es) {
      es.forEach(function (en) {
        if (en.isIntersecting) {
          en.target.classList.add("reveal", "in");
          io.unobserve(en.target);
        }
      });
    }, { threshold: 0.2, rootMargin: "0px 0px -6% 0px" });
    obs.forEach(function (el) { io.observe(el); });
  }

  /* ---------------- 8. Recorded 20-Ticket Workflow Player ---------------- */
  var DV_PLAYGROUND = IS_EN ? [
    {
      "titulo": "01 · AI emits .mini",
      "dur": 6000,
      "cap": "1 · Lean prompt requests space-separated compact-rows with no header or pipe delimiters.",
      "lineas": [
        { "tag": "Valid rows", "tone": "ok", "code": "1 acceso alta Error al iniciar sesión\n2 facturacion alta Cobro duplicado", "hl": "1 acceso alta", "hint": "No header line, no pipes and zero repeated JSON keys — trailing text stays unquoted." },
        { "tag": "Typo in row 3", "tone": "err", "code": "tres rendimiento media Panel lento", "hl": "tres", "hint": "ID must be an integer, but the model wrote \"tres\"." }
      ]
    },
    {
      "titulo": "02 · Validator inspects",
      "dur": 6000,
      "cap": "2 · Before touching your DB, .mini checks markdown wrappers and domain contract types.",
      "lineas": [
        { "tag": "What happened", "tone": "err", "code": "Markdown wrapper detected: ```mini ... ```", "hl": "```mini", "hint": "The AI wrapped its reply in markdown code fences — normalized safely by Repair." },
        { "tag": "App safety", "tone": "info", "code": "0 unverified records passed to your app", "hl": "0 unverified", "hint": "Nothing is saved until row count and every field type match contract.json." }
      ]
    },
    {
      "titulo": "03 · Local Repair cleans fences",
      "dur": 6000,
      "cap": "3 · Local rules strip formatting noise cleanly with zero extra API calls.",
      "lineas": [
        { "tag": "Local cleanup", "tone": "fix", "code": "Strip ```mini / ``` fences + normalize line endings", "hl": "```mini / ```", "hint": "Mechanical cleanup runs locally in <1ms without inventing values." },
        { "tag": "Pinned fault", "tone": "err", "code": "Line 3 [D_TYPE] field `id`: \"tres\" is not integer", "hl": "\"tres\"", "hint": "19 rows pass immediately. Only row 3 needs the AI to clarify." }
      ]
    },
    {
      "titulo": "04 · Targeted AI correction",
      "dur": 6000,
      "cap": "4 · Instead of regenerating all 20 items, the model replaces only line 3.",
      "lineas": [
        { "tag": "Corrected row", "tone": "ok", "code": "3 rendimiento media Panel lento", "hl": "3 rendimiento", "hint": "Replaced \"tres\" with integer 3; category & priority match allowed enums." },
        { "tag": "Batch diff", "tone": "info", "code": "19 unchanged tickets kept · 1 ticket patched", "hl": "1 ticket patched", "hint": "Minimizes latency and avoids introducing new errors in rows that already passed." }
      ]
    },
    {
      "titulo": "05 · Final contract verification",
      "dur": 6000,
      "cap": "5 · Second validation confirms schema, enum values, and expected count (20/20).",
      "lineas": [
        { "tag": "Contract passed", "tone": "ok", "code": "20 / 20 valid tickets · 0 contract errors", "hl": "20 / 20", "hint": "Exact match on domain contract rules, row count and every field type." }
      ]
    },
    {
      "titulo": "06 · Deliver typed JSON",
      "dur": 6000,
      "cap": "6 · The parser returns the normal JSON objects your application code already expects.",
      "lineas": [
        { "tag": "App output", "tone": "ok", "code": "JSON ready to store and assign\n[{\"id\": 1, \"titulo\": \"…\", \"categoria\": \"acceso\", \"prioridad\": \"alta\"}, …]", "hl": "JSON ready to store", "hint": "Typed objects ready for DB insert, routing, or UI state — plus full trace." }
      ]
    }
  ] : [
    {
      "titulo": "01 · La IA genera .mini",
      "dur": 6000,
      "cap": "1 · El contrato pide filas compact-rows separadas por espacios, sin cabecera ni '|'.",
      "lineas": [
        { "tag": "Filas válidas", "tone": "ok", "code": "1 acceso alta Error al iniciar sesión\n2 facturacion alta Cobro duplicado", "hl": "1 acceso alta", "hint": "Sin cabecera, sin tuberías ni claves JSON repetidas; el título al final va sin comillas." },
        { "tag": "Fallo en fila 3", "tone": "err", "code": "tres rendimiento media Panel lento", "hl": "tres", "hint": "El campo id exige número entero, pero la IA escribió \"tres\"." }
      ]
    },
    {
      "titulo": "02 · Validar",
      "dur": 6000,
      "cap": "2 · El validador revisa formato, cantidad esperada y tipos antes de pasar datos a tu app.",
      "lineas": [
        { "tag": "Envoltorio Markdown", "tone": "err", "code": "Las marcas ```mini y ``` envuelven los datos", "hl": "```mini", "hint": "Muchas IA responden dentro de bloques Markdown; Repair los limpia en local." },
        { "tag": "App protegida", "tone": "info", "code": "0 registros sin validar entregados a tu app", "hl": "0 registros", "hint": "Tu base de datos no recibe nada hasta que los 20 tickets cumplan contract.json." }
      ]
    },
    {
      "titulo": "03 · Repair local",
      "dur": 6000,
      "cap": "3 · Repair limpia envoltorios mecánicos al instante, sin gastar otra llamada ni inventar datos.",
      "lineas": [
        { "tag": "Limpieza local", "tone": "fix", "code": "Quita ```mini / ``` y normaliza saltos de línea", "hl": "```mini / ```", "hint": "Solo retira ruido sintáctico determinista; nunca rellena campos faltantes." },
        { "tag": "Error aislado", "tone": "err", "code": "Línea 3 [D_TYPE] · campo `id`: \"tres\" no es entero", "hl": "\"tres\"", "hint": "19 filas ya pasaron; solo se señala la línea exacta que falla." }
      ]
    },
    {
      "titulo": "04 · Corregir solo 1 línea",
      "dur": 6000,
      "cap": "4 · En vez de rehacer los 20 tickets, la IA corrige únicamente la línea rechazada.",
      "lineas": [
        { "tag": "Línea corregida", "tone": "ok", "code": "3 rendimiento media Panel lento", "hl": "3 rendimiento", "hint": "Sustituye \"tres\" por 3 y mantiene válidos categoría y prioridad." },
        { "tag": "Resultado parcial", "tone": "info", "code": "19 tickets conservados · 1 ticket corregido", "hl": "1 ticket corregido", "hint": "Menos tokens de corrección y cero riesgo de romper lo que ya estaba bien." }
      ]
    },
    {
      "titulo": "05 · Volver a validar",
      "dur": 6000,
      "cap": "5 · Segunda validación: los 20 registros cumplen tipo, enum y recuento esperado (20/20).",
      "lineas": [
        { "tag": "Contrato cumplido", "tone": "ok", "code": "20 tickets válidos · 0 errores", "hl": "20 tickets válidos", "hint": "Verifica tipos, enumeraciones, cantidad esperada (20) y texto final." }
      ]
    },
    {
      "titulo": "06 · Entregar JSON",
      "dur": 6000,
      "cap": "6 · El parser entrega los objetos JSON normales que tu aplicación ya sabe usar.",
      "lineas": [
        { "tag": "Salida para tu app", "tone": "ok", "code": "JSON listo para guardar y asignar\n[{\"id\": 1, \"titulo\": \"…\", \"categoria\": \"acceso\", \"prioridad\": \"alta\"}, …]", "hl": "JSON listo para guardar", "hint": "Objetos listos para guardar en BD o enrutar — con traza completa del proceso." }
      ]
    }
  ];

  function dvInit(id, ESCENAS, bucle) {
    var dv = document.getElementById(id);
    if (!dv) return;
    var cuerpo = dv.querySelector("[data-dv-body]"), titulo = dv.querySelector("[data-dv-title]"),
        tiempo = dv.querySelector("[data-dv-time]"), cap = dv.querySelector("[data-dv-cap]"),
        fill = dv.querySelector("[data-dv-fill]"), toggle = dv.querySelector("[data-dv-toggle]"),
        restart = dv.querySelector("[data-dv-restart]"),
        dots = Array.prototype.slice.call(dv.querySelectorAll("[data-dv-goto]"));
    var total = ESCENAS.reduce(function (a, s) { return a + s.dur; }, 0);
    var actual = 0, vistos = 0, t0 = 0, base = 0, lineaT = null, escenaT = null,
        reloj = null, sonando = false, fin = false;

    function formato(ms) { var s = Math.floor(ms / 1000); return Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0"); }
    function inicio(i) { var a = 0; for (var j = 0; j < i; j++) a += ESCENAS[j].dur; return a; }
    function transcurrido() { return Math.min(base + (sonando ? Date.now() - t0 : 0), total); }
    function pintarReloj() {
      var e = transcurrido();
      tiempo.textContent = formato(e) + " / " + formato(total);
      fill.style.transform = "scaleX(" + e / total + ")";
    }
    function appendHighlight(codeEl, text, hl) {
      if (!hl) { codeEl.textContent = text; return; }
      var pos = text.indexOf(hl);
      if (pos < 0) { codeEl.textContent = text; return; }
      if (pos > 0) codeEl.appendChild(document.createTextNode(text.slice(0, pos)));
      var mark = document.createElement("mark");
      mark.className = "dv-hl";
      mark.textContent = hl;
      codeEl.appendChild(mark);
      var rest = text.slice(pos + hl.length);
      if (rest) codeEl.appendChild(document.createTextNode(rest));
    }
    function pintarLinea(item) {
      var card = document.createElement("div");
      card.className = "dv-item" + (item.tone ? " is-" + item.tone : "");
      if (item.tag) {
        var tag = document.createElement("span");
        tag.className = "dv-tag";
        tag.textContent = item.tag;
        card.appendChild(tag);
      }
      if (item.code) {
        var code = document.createElement("code");
        code.className = "dv-code";
        appendHighlight(code, item.code, item.hl);
        card.appendChild(code);
      }
      if (item.hint) {
        var row = document.createElement("div");
        row.className = "dv-hint-row";
        var svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
        svg.setAttribute("class", "dv-ptr");
        svg.setAttribute("viewBox", "0 0 16 16");
        svg.setAttribute("aria-hidden", "true");
        var path = document.createElementNS("http://www.w3.org/2000/svg", "path");
        path.setAttribute("d", "M4 2v7h8M9 6l3 3-3 3");
        svg.appendChild(path);
        var hint = document.createElement("p");
        hint.className = "dv-hint";
        hint.textContent = item.hint;
        row.appendChild(svg);
        row.appendChild(hint);
        card.appendChild(row);
      }
      cuerpo.appendChild(card);
    }
    function revelar() {
      clearTimeout(lineaT);
      var esc = ESCENAS[actual];
      var paso = Math.min(580, (esc.dur * 0.48) / Math.max(esc.lineas.length, 1));
      (function sig() {
        if (vistos >= esc.lineas.length) return;
        pintarLinea(esc.lineas[vistos++]);
        lineaT = setTimeout(sig, paso);
      })();
    }
    function programarAvance() {
      clearTimeout(escenaT);
      if (!sonando) return;
      var espera = Math.max(inicio(actual) + ESCENAS[actual].dur - transcurrido(), 0);
      escenaT = setTimeout(function () {
        if (actual + 1 < ESCENAS.length) irA(actual + 1);
        else if (bucle) irA(0);
        else terminar();
      }, espera);
    }
    function irA(i) {
      clearTimeout(lineaT); clearTimeout(escenaT);
      actual = i; fin = false;
      var esc = ESCENAS[i];
      titulo.textContent = esc.titulo;
      cap.textContent = esc.cap;
      cuerpo.textContent = "";
      dots.forEach(function (d, k) { d.setAttribute("aria-current", String(k === i)); });
      base = inicio(i);
      if (sonando) t0 = Date.now();
      else toggle.setAttribute("aria-label", IS_EN ? "Play video" : "Reproducir el vídeo");
      if (sinMovimiento || !sonando) { esc.lineas.forEach(pintarLinea); vistos = esc.lineas.length; }
      else { vistos = 0; revelar(); }
      programarAvance();
      pintarReloj();
    }
    function reproducir() {
      if (fin) { irA(0); cuerpo.textContent = ""; vistos = 0; }
      sonando = true; t0 = Date.now();
      dv.dataset.playing = "1";
      toggle.setAttribute("aria-label", IS_EN ? "Pause video" : "Pausar el vídeo");
      if (!sinMovimiento) revelar();
      programarAvance();
      clearInterval(reloj); reloj = setInterval(pintarReloj, 150);
      pintarReloj();
    }
    function pausar() {
      base = transcurrido();
      sonando = false;
      delete dv.dataset.playing;
      toggle.setAttribute("aria-label", IS_EN ? "Play video" : "Reproducir el vídeo");
      clearTimeout(lineaT); clearTimeout(escenaT); clearInterval(reloj);
      pintarReloj();
    }
    function terminar() { pausar(); fin = true; toggle.setAttribute("aria-label", IS_EN ? "Replay video" : "Volver a reproducir el vídeo"); }
    toggle.addEventListener("click", function () { if (sonando) pausar(); else reproducir(); });
    restart.addEventListener("click", function () { var s = sonando; pausar(); irA(0); if (s) { cuerpo.textContent = ""; vistos = 0; reproducir(); } });
    dots.forEach(function (d) {
      d.addEventListener("click", function () {
        var idx = Number(d.dataset.dvGoto);
        irA(idx);
        if (!sinMovimiento) {
          if (efectos) {
            var pt = efectos.at(d, 0.5, 0.2);
            efectos.ticks(pt.x, pt.y, { n: 3, r: 8, len: 10, dir: -Math.PI / 2, fan: 0.8, life: 0.3 });
            efectos.wob(d, 0.9);
          }
          if (miniFx && idx === 5) {
            miniFx.burstAt(d, { tone: "emerald", label: "20/20 JSON" });
          } else if (miniFx && idx === 1) {
            miniFx.burstAt(d, { tone: "vermilion" });
          }
        }
      });
    });
    irA(0);
    var auto = !sinMovimiento, empezo = false, fuera = false;
    if ("IntersectionObserver" in window) {
      new IntersectionObserver(function (es) {
        es.forEach(function (en) {
          if (en.isIntersecting) {
            if (!empezo && auto) { empezo = true; reproducir(); }
            else if (fuera && auto) { fuera = false; reproducir(); }
          } else if (sonando) { fuera = true; pausar(); }
        });
      }, { threshold: 0.35 }).observe(dv);
    } else if (auto) { empezo = true; reproducir(); }
  }
  dvInit("demo-playground", DV_PLAYGROUND, true);

  /* atajo "/" → documentación */
  document.addEventListener("keydown", function (e) {
    if (e.key !== "/" || e.metaKey || e.ctrlKey) return;
    var t = e.target.tagName; if (t === "INPUT" || t === "TEXTAREA" || e.target.isContentEditable) return;
    e.preventDefault(); window.location.href = "/docs/";
  });
})();
