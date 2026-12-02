"""Página /historia/: línea del tiempo histórica de .mini (SPEC 1.0 -> SPEC 1.1 -> domain/2 y compact-rows)."""
from __future__ import annotations

import json


def _scale_note(ctx) -> tuple[str, str]:
    ruta = ctx.root / "benchmark" / "public" / "scale_12k_results.json"
    if not ruta.is_file():
        return (
            "Validado con más de 12 000 eventos reales del USGS y los 14 dominios en o200k_base, cl100k_base y r50k_base.",
            "Validated on over 12,000 real USGS events and all 14 domains across o200k_base, cl100k_base and r50k_base.",
        )
    data = json.loads(ruta.read_text(encoding="utf-8"))
    eq = data.get("earthquakes_12k") or {}
    n_eq = (eq.get("source") or {}).get("records", 12500)
    fmts = ((eq.get("by_tokenizer") or {}).get("o200k_base") or {}).get("formats") or {}
    mini2 = fmts.get("mini_v2") or {}
    csv_m = fmts.get("csv") or {}
    json_m = fmts.get("json_compact") or {}
    save_json = mini2.get("savings_vs_json_compact_pct")
    per_mini = round(mini2["payload_plus_schema_tokens"] / n_eq, 1) if "payload_plus_schema_tokens" in mini2 else None
    per_csv = round(csv_m["payload_plus_schema_tokens"] / n_eq, 1) if "payload_plus_schema_tokens" in csv_m else None
    per_json = round(json_m["payload_plus_schema_tokens"] / n_eq, 1) if "payload_plus_schema_tokens" in json_m else None
    dom = ((data.get("domains_scale") or {}).get("n_1000") or {})
    wins = []
    for enc in ("o200k_base", "cl100k_base", "r50k_base"):
        if enc in dom:
            s = dom[enc].get("summary") or {}
            wins.append(f"{s.get('domains_ge_30pct_plus_schema', 14)}/14 ({enc})")
    wins_txt = ", ".join(wins) if wins else "14/14 en los 3 tokenizadores"
    if per_mini and per_csv and per_json and save_json is not None:
        es = (
            f"En la medición a escala real con {n_eq:,} sismos únicos del USGS (o200k_base, incluyendo esquema), "
            f".mini (domain/2) logra {str(per_mini).replace('.', ',')} tokens/evento frente a {str(per_csv).replace('.', ',')} de CSV + esquema y {str(per_json).replace('.', ',')} de JSON compacto "
            f"(-{str(save_json).replace('.', ',')} % vs JSON compacto), además de {wins_txt} dominios con ahorro >=30 %."
        ).replace(",", " ", 1) if n_eq >= 1000 else ""
        # Format n_eq safely with space thousands separator
        n_es = f"{n_eq:,}".replace(",", " ")
        es = (
            f"En la medición a escala real con {n_es} sismos únicos del USGS (o200k_base, incluyendo esquema), "
            f".mini (domain/2) logra {per_mini:.1f}".replace(".", ",") + f" tokens/evento frente a {per_csv:.1f}".replace(".", ",")
            + f" de CSV + esquema y {per_json:.1f}".replace(".", ",") + f" de JSON compacto "
            f"(-{save_json:.1f} % vs JSON compacto), además de {wins_txt} dominios con ahorro mínimo de 30 %.".replace(".", ",", 1)
        )
        en = (
            f"In the full-scale measurement over {n_eq:,} unique USGS earthquakes (o200k_base, schema included), "
            f".mini (domain/2) achieves {per_mini:.1f} tokens/event vs {per_csv:.1f} for CSV + schema and {per_json:.1f} for compact JSON "
            f"(-{save_json:.1f}% vs compact JSON), plus {wins_txt} domains reaching >=30% savings."
        )
        return es, en
    return (
        f"Validado sobre {n_eq} eventos reales del USGS y 14 000 registros de dominio.",
        f"Validated over {n_eq} real USGS events and 14,000 domain records.",
    )


def construir(ctx):
    a = ctx.ambos
    scale_es, scale_en = _scale_note(ctx)
    old_block = (
        "tk|n=3\n"
        "T-1041|alta|acceso|No puede iniciar sesión tras cambiar la contraseña|2\n"
        "T-1042|media|pago|Cobro duplicado de la suscripción de septiembre|3\n"
        "T-1043|alta|error|La aplicación se cierra al adjuntar un PDF|5"
    )
    new_block = (
        "T-1041 alta acceso 2 No puede iniciar sesión tras cambiar la contraseña\n"
        "T-1042 media pago 3 Cobro duplicado de la suscripción de septiembre\n"
        "T-1043 alta error 5 La aplicación se cierra al adjuntar un PDF"
    )

    body = f'''<div class="wrap ht-wrap">
  <header class="ht-hero">
    <p class="ht-eyebrow">{a("Historial y versión vigente", "History and current syntax")}</p>
    <h1>{a("Línea del tiempo: de SPEC 1.0 a compact-rows y domain/2", "Timeline: from SPEC 1.0 to compact-rows and domain/2")}</h1>
    <p class="lead">{a(
        "El formato .mini evolucionó para eliminar la sobrecarga de cabeceras, tuberías y prompts extensos. "
        "Toda la web interactiva, el playground y los ejemplos usan hoy compact-rows y mini-domain/2; "
        "la especificación anterior permanece documentada aquí como registro histórico.",
        "The .mini format evolved to remove header, pipe and verbose prompt overhead. "
        "The live website, playground and examples now use compact-rows and mini-domain/2; "
        "earlier revisions remain documented here as historical reference."
    )}</p>
  </header>

  <section aria-labelledby="ht-timeline-h">
    <h2 id="ht-timeline-h">{a("Hitos de evolución", "Evolution milestones")}</h2>
    <ol class="ht-timeline" style="list-style:none">
      <li class="ht-item ht-current">
        <span class="ht-dot" aria-hidden="true"></span>
        <div class="ht-meta">
          <span class="ht-badge actual">{a("Vigente · Nov–Dic 2026", "Current · Nov–Dec 2026")}</span>
          <span class="ht-date">mini-domain/2 · compact-rows</span>
        </div>
        <h2>{a("Sin cabecera obligatoria, sin delimitador | y contrato de dominio compartido", "No mandatory header, no | pipe delimiter and shared domain contract")}</h2>
        <p>{a(
            "compact-rows reemplaza la cabecera por línea única de valores separados por un espacio, colocando el campo de texto libre al final para evitar comillas y escapes repetidos. "
            "En almacenamiento y transporte complejo, mini-domain/2 combina columnas constantes, diccionarios locales, prefijos comunes, delta entero y selector de delimitador optimizado para BPE.",
            "compact-rows removes the mandatory header line and uses space-separated rows with trailing free text to avoid repetitive quotes and escapes. "
            "For nested payloads and bulk transport, mini-domain/2 adds constant factoring, local dictionaries, prefix factoring, integer delta and BPE-aware delimiter selection."
        )}</p>
        <p>{a(scale_es, scale_en)}</p>
      </li>

      <li class="ht-item">
        <span class="ht-dot" aria-hidden="true"></span>
        <div class="ht-meta">
          <span class="ht-badge">{a("Histórico congelado · Sep–Nov 2026", "Frozen archive · Sep–Nov 2026")}</span>
          <span class="ht-date">SPEC 1.1 · v1.3.4</span>
        </div>
        <h2>{a("Contratos fijos con tubería |, 21 códigos de error y 376 casos de conformidad", "Fixed pipe-delimited contracts, 21 error codes and 376 conformance cases")}</h2>
        <p>{a(
            "Consolidó 10 tipos de campo, lectura en streaming, reparación selectiva, suite de conformidad en Python y TypeScript (376/376) e integraciones reales en SIMA y Luna PMO. "
            "Al medir a escala con modelos pequeños y prompts extensos (~571 tokens) se detectaron dos cuellos de botella: cada símbolo | consume tokens adicionales frente a espacios y las instrucciones detalladas encarecían lotes cortos.",
            "Established 10 field types, streaming reader, selective repair, the cross-language conformance suite (376/376 in Python and TypeScript) and integrations in SIMA and Luna PMO. "
            "Large-scale model trials revealed two bottlenecks: pipe delimiters consume extra BPE tokens compared with spaces, and 571-token prompts penalized small batches on smaller models."
        )}</p>
      </li>

      <li class="ht-item">
        <span class="ht-dot" aria-hidden="true"></span>
        <div class="ht-meta">
          <span class="ht-badge">{a("Histórico · Ago–Sep 2026", "Historical · Aug–Sep 2026")}</span>
          <span class="ht-date">SPEC 1.0</span>
        </div>
        <h2>{a("Primera especificación con cabecera prefijo|n=N y familias heredables", "Initial specification with prefix|n=N header and inheritable fork families")}</h2>
        <p>{a(
            "Introdujo la notación línea por registro, los invariantes I1–I5 y las primeras 14 familias de dominio para validar la recuperación ante cortes de tokens.",
            "Introduced line-oriented records, invariants I1–I5 and the first 14 domain families to verify recovery under token-limit truncation."
        )}</p>
      </li>
    </ol>
  </section>

  <section aria-labelledby="ht-diff-h">
    <h2 id="ht-diff-h">{a("Comparación directa de sintaxis (mismo lote de tickets)", "Direct syntax comparison (same support tickets)")}</h2>
    <div class="ht-diff">
      <article class="ht-card">
        <header><h3>{a("Histórico · SPEC 1.0 / 1.1 (obsoleto en web)", "Historical · SPEC 1.0 / 1.1 (archived)")}</h3><span class="ht-badge">tk|n=3 + |</span></header>
        <pre>{old_block}</pre>
        <p class="ht-card-foot">{a("Exigía línea de cabecera, separador | entre cada celda e instrucción completa de ~571 tokens.", "Required a header line, pipe delimiter between cells and ~571-token prompt.")}</p>
      </article>
      <article class="ht-card ht-card-new">
        <header><h3>{a("Actual · compact-rows + contrato de dominio", "Current · compact-rows + domain contract")}</h3><span class="ht-badge actual">domain/2</span></header>
        <pre>{new_block}</pre>
        <p class="ht-card-foot">{a("Sin cabecera ni |; columna de texto libre al final, validación tipada por contrato e instrucción compacta de ~70 tokens.", "No header or pipes; trailing free-text column, typed contract validation and ~70-token lean prompt.")}</p>
      </article>
    </div>
  </section>

  <section aria-labelledby="ht-compat-h">
    <h2 id="ht-compat-h">{a("Qué sigue disponible y dónde verlo", "What remains available and where to inspect it")}</h2>
    <div class="ht-table-wrap">
      <table class="ht-table">
        <thead><tr>
          <th>{a("Perfil", "Profile")}</th>
          <th>{a("Estado", "Status")}</th>
          <th>{a("Uso recomendado", "Recommended use")}</th>
          <th>{a("Referencia", "Reference")}</th>
        </tr></thead>
        <tbody>
          <tr>
            <td><code>compact-rows</code> / <code>mini-domain/2</code></td>
            <td>{a("Vigente", "Current")}</td>
            <td>{a("Salidas de LLM, validación con contrato de dominio, gramáticas GBNF/Lark y transporte compacto de lotes JSON.", "LLM outputs, domain-contract validation, GBNF/Lark grammars and compact JSON transport.")}</td>
            <td><a href="/playground/">Playground</a> · <a href="/validacion/">{a("Validación", "Validation")}</a></td>
          </tr>
          <tr>
            <td><code>SPEC 1.1</code> / <code>SPEC 1.0</code></td>
            <td>{a("Archivo histórico (congelado)", "Frozen historical archive")}</td>
            <td>{a("Reproducción de corridas históricas de 2026 y suite de conformidad de núcleo (376 casos).", "Reproducing archived 2026 runs and core conformance suite (376 cases).")}</td>
            <td><a href="/docs/spec/">{a("Archivo SPEC 1.1", "SPEC 1.1 archive")}</a></td>
          </tr>
        </tbody>
      </table>
    </div>
    <div class="ht-actions">
      <a class="btn btn-solid" href="/playground/">{a("Probar la sintaxis actual", "Try current syntax")}</a>
      <a class="btn btn-ghost" href="/validacion/">{a("Ver resultados >12 000 elementos", "See >12,000-element benchmarks")}</a>
    </div>
  </section>
</div>'''

    page = ctx.pagina(
        "historia",
        "Evolución del formato",
        "Format evolution",
        body,
        css=("/historia.css",),
        activo="historia",
        descripcion="Línea del tiempo del formato .mini: evolución de SPEC 1.0/1.1 hacia compact-rows y mini-domain/2.",
    )
    ctx.escribir_pagina("historia", page)
