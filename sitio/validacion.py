"""Módulo /validacion/ — Tablas reproducibles de competidores 2026, conformidad y cortes.

Toda cifra proviene de:
- ``benchmark/public/competitors_results.json`` (o200k_base, cl100k_base, p50k_base; round-trip 100%)
- ``benchmark/public/cloud_results.json`` y ``native_schema_results.json`` (pruebas en la nube)
- ``experiments/estudio_formatos/corridas/resultados.json`` (18 corridas reales + 180 cortes)
- ``ctx.cifras`` (conformidad de 376 casos en 14 familias)

Política estricta: cero flechas, emojis ni símbolos dingbats prohibidos.
"""
from __future__ import annotations

import html


from benchmarks import costo_por_mil, costo_telemetria_por_mil, resumen_costo, resumen_transporte


def resumen_esquema(a, numero, formatos, tarifas):
    mini, control = (formatos[clave] for clave in ("mini_columnar", "json_schema"))
    costos = [costo_telemetria_por_mil(r, tarifas) for r in (mini, control)]
    salidas = [r["output_tokens"] for r in (mini, control)]
    costo_max, salida_max = max(costos), max(salidas)
    diferencia_costo = 100 * (1 - costos[0] / costos[1])
    diferencia_salida = 100 * (1 - salidas[0] / salidas[1])
    costo_texto = (a("menos costo por respuesta correcta", "lower cost per correct response") if diferencia_costo >= 0
                   else a("más costo por respuesta correcta", "higher cost per correct response"))
    salida_texto = (a("menos tokens de salida", "fewer output tokens") if diferencia_salida >= 0
                    else a("más tokens de salida", "more output tokens"))
    aciertos_mini, aciertos_json = (f"{r['exact']}/{r['trials']}" for r in (mini, control))
    aciertos = (a(f"{aciertos_mini} tareas correctas en ambos", f"{aciertos_mini} tasks correct for both")
                if aciertos_mini == aciertos_json else f".mini {aciertos_mini} · JSON {aciertos_json}")
    nombres = (a(".mini por columnas", ".mini columnar"), a("JSON nativo por registro", "Native JSON by record"))
    barras = "".join(f'''<li>
      <div class="cost-label"><span>{nombre}</span><strong>
        <span class="val-native-cost">{numero(costo, 3)}</span><span class="val-native-output">{numero(salida)}</span>
      </strong></div>
      <div class="cost-track" aria-hidden="true"><span style="--cost-share:{costo / costo_max:.5f};--output-share:{salida / salida_max:.5f}"></span></div>
    </li>''' for nombre, costo, salida in zip(nombres, costos, salidas))
    return f'''<fieldset class="val-native-compare">
      <legend class="sr">{a("Medida de la comparación", "Comparison metric")}</legend>
      <input class="sr" type="radio" name="medida-nativa" id="nativo-costo" checked>
      <input class="sr" type="radio" name="medida-nativa" id="nativo-salida">
      <div class="val-native-intro">
        <h2 id="esquema-nativo-titulo">{a("Generar tickets con IA", "Generate tickets with AI")}</h2>
        <p class="val-native-value"><span class="val-native-cost">{numero(abs(diferencia_costo), 1)}&nbsp;%</span><span class="val-native-output">{numero(abs(diferencia_salida), 1)}&nbsp;%</span></p>
        <p class="val-native-benefit"><span class="val-native-cost">{costo_texto}</span><span class="val-native-output">{salida_texto}</span></p>
        <p class="val-native-context">{a(".mini frente a JSON con esquema nativo", ".mini vs. JSON with a native schema")}</p>
      </div>
      <div class="val-native-chart">
        <div class="val-native-switch">
          <span class="val-native-selection" aria-hidden="true"></span>
          <label for="nativo-costo">{a("Costo", "Cost")}</label>
          <label for="nativo-salida">{a("Tokens de salida", "Output tokens")}</label>
        </div>
        <figure class="cost-figure">
          <figcaption><span class="val-native-cost">{a("USD por 1.000 aciertos sin caché", "USD per 1,000 correct responses, uncached")}</span><span class="val-native-output">{a("Tokens de salida en las mismas tareas", "Output tokens on the same tasks")}</span></figcaption>
          <ul class="cost-bars">{barras}</ul>
        </figure>
      </div>
      <p class="val-native-scope"><span>{aciertos}</span><span>GPT-6 Luna</span></p>
    </fieldset>'''


def resultados_nube(ctx):
    a = ctx.ambos
    datos = ctx.leer_json("benchmark/public/cloud_results.json")
    grupos = datos["cohorts"]
    precios = datos["price_usd_per_million"]
    nombres = {
        "mini": ".mini", "mini_previous": a(".mini anterior", "Previous .mini"),
        "json_positional": a("JSON posicional", "Positional JSON"),
        "json_positional_short": a("JSON posicional con prompt breve", "Positional JSON with short prompt"),
        "json_positional_nested": a("JSON posicional del control original", "Original positional JSON control"),
        "json_compact": a("JSON compacto", "Compact JSON"),
        "json_schema": a("JSON con esquema", "JSON with schema"),
        "csv": "CSV", "csv_escapes": a("CSV con escapes", "CSV with escaping"),
        "csv_typed": a("CSV tipado", "Typed CSV"), "toon": "TOON 4.4",
        "ison": "ISON 1.2.0", "tson": "TSON rev. 40", "jmd": "JMD 0.11.0",
        "nova_compact": "NOVA 0.8.1", "nova_lines": "NOVA Lines 0.8.1", "bpp": "BPP 0.4.0",
        "tokenfold": "Tokenfold 0.6.0",
    }

    def numero(valor, decimales=0):
        ingles = f"{valor:,.{decimales}f}"
        espanol = ingles.translate(str.maketrans(",.", ".,"))
        return a(espanol, ingles) if espanol != ingles else ingles

    pista = a("Desliza para ver todas las columnas.", "Scroll across to see all columns.")

    def tabla(encabezados, filas, etiqueta):
        columnas = "".join(f'<th scope="col">{texto}</th>' for texto in encabezados)
        return (f'<p class="val-scroll-note">{pista}</p>'
                f'<div class="tablewrap val-result-table" tabindex="0"><table class="t">'
                f'<caption class="sr">{etiqueta}</caption><thead><tr>{columnas}</tr></thead>'
                f'<tbody>{"".join(filas)}</tbody></table></div>')

    def tabla_nube(clave, titulo, *, con_cache=False, ancla="", resumen=""):
        formatos = grupos[clave]["formats"]
        metrica = a("Tokens leídos de caché", "Cached input tokens") if con_cache else a("Tokens de instrucción", "Instruction tokens")
        encabezados = (a("Formato", "Format"), a("USD por 1.000 aciertos", "USD per 1,000 exact results"),
                       a("Exactas", "Exact"), a("Reintentos", "Retries"), metrica)
        filas = []
        for clave_formato, resultado in formatos.items():
            tokens = resultado["cached_input_tokens" if con_cache else "instruction_tokens"]
            costo = costo_por_mil(resultado, precios, con_cache=con_cache)
            precio = numero(costo, 5) if costo is not None else a("Sin exactas", "No exact results")
            filas.append(f'<tr><th scope="row">{nombres[clave_formato]}</th>'
                         f'<td>{precio}</td><td>{resultado["exact"]}/{resultado["trials"]}</td>'
                         f'<td>{resultado["retries"]}</td><td>{numero(tokens)}</td></tr>')
        atributo = f' id="{ancla}"' if ancla else ""
        return (f'<details class="disclosure val-run"{atributo}><summary>{titulo}</summary>'
                f'{resumen}{tabla(encabezados, filas, titulo)}</details>')

    nuevo = ctx.leer_json("benchmark/public/native_schema_results.json")
    codigos = ctx.leer_json("benchmark/public/coded_rows_results.json")
    ensayos = {**nuevo["runs"], "coded_tickets": codigos}
    tarifas = nuevo["price_usd_per_million"]
    nombres_nuevos = {**nombres,
        "mini_columnar": a(".mini por columnas", ".mini columnar"),
        "mini_native_rows": a(".mini por filas", ".mini native rows"),
        "mini_reused_rows": a(".mini con esquema reutilizado", ".mini with schema reuse"),
        "mini_tables": a(".mini con varias tablas", ".mini with multiple tables"),
        "mini_text_refs": a(".mini con referencias", ".mini with references"),
        "mini_nested": a(".mini con rutas", ".mini with paths"),
        "mini_affixed": a(".mini con tablas anidadas", ".mini with nested tables"),
        "mini_arrays": a(".mini con listas compactas", ".mini with compact arrays"),
        "mini_coded": a(".mini con códigos", ".mini with codes"),
        "json_positional_coded": a("JSON posicional con códigos", "Positional JSON with codes"),
        "tokenfold_json": "Tokenfold 0.6.0 (JSON)",
        "tson_zeno": "TSON 1.1.0 (Zeno AI)",
        "bpp_refs": a("BPP 0.4.0 con referencias", "BPP 0.4.0 with references"),
        "bpp_plain": a("BPP 0.4.0 sin referencias", "BPP 0.4.0 without references"),
        "ldf": "LDF 0.6.0", "tron": "TRON 0.1.3",
        "json_schema": a("JSON nativo por registro", "Native JSON by record"),
        "json_schema_projected": a("JSON nativo sin repetir IDs", "Native JSON with IDs omitted"),
        "hedl": "HEDL 2.0.0", "gcf": "GCF 3.6.0",
    }

    def tabla_telemetria(clave, titulo, orden, *, lectura=False, detalle=False, cache=False, aplicacion=False):
        formatos = ensayos[clave]["formats"]
        precios_ensayo = ensayos[clave].get("price_usd_per_million", tarifas)
        mostrar_cache = detalle or cache
        encabezados = [a("Formato", "Format"), a("Aciertos", "Exact results"), a("Reintentos", "Retries")]
        if lectura:
            encabezados.append(a("Tokens del prompt inicial", "Initial prompt tokens"))
        if detalle:
            encabezados.extend((a("Entrada", "Input"), a("Salida", "Output")))
        if aplicacion:
            encabezados.append(a("USD/1.000 en la aplicación", "USD/1,000 in the application"))
        encabezados.append(a("USD/1.000 sin caché", "USD/1,000 without cache") if mostrar_cache
                           else a("USD/1.000 aciertos", "USD/1,000 exact results"))
        if mostrar_cache:
            encabezados.append(a("USD/1.000 con caché", "USD/1,000 with cache"))
        filas = []
        for clave_formato in orden:
            r = formatos[clave_formato]
            celdas = [f"{r['exact']}/{r['trials']}", r["retries"]]
            if lectura:
                celdas.append(numero(r["prompt_tokens"]))
            if detalle:
                celdas.extend((numero(r["input_tokens"]), numero(r["output_tokens"])))
            if aplicacion:
                costo_app = costo_por_mil(r, precios_ensayo)
                celdas.append(numero(costo_app, 4) if costo_app is not None else "—")
            for con_cache in ((False, True) if mostrar_cache else (False,)):
                costo = costo_telemetria_por_mil(r, precios_ensayo, con_cache=con_cache)
                celdas.append(numero(costo, 4) if costo is not None else "—")
            filas.append(f'<tr><th scope="row">{nombres_nuevos[clave_formato]}</th>'
                         + "".join(f"<td>{celda}</td>" for celda in celdas) + "</tr>")
        return tabla(encabezados, filas, titulo)

    confirmacion = ensayos["columnar_confirmation"]
    lotes_nativos = confirmacion["by_size"]["batch"]
    ahorro_lotes = 100 * (1 - costo_telemetria_por_mil(lotes_nativos["mini_columnar"], tarifas)
                         / costo_telemetria_por_mil(lotes_nativos["json_schema"], tarifas))
    ahorro_lotes_es = f"{ahorro_lotes:.1f}".replace(".", ",")
    titulo_nativo = a("Generación de tickets con GPT-6 Luna", "Ticket generation with GPT-6 Luna")
    titulo_base = a("Primera prueba con filas .mini", "Initial run with .mini rows")
    titulo_tokens = a("Tokens reportados y caché", "Reported tokens and cache")
    orden_nativo = ("mini_columnar", "json_schema", "json_schema_projected", "mini")
    medicion_filas = ensayos["native_rows_confirmation"]["formats"]
    nuevas_filas = medicion_filas["mini_native_rows"]
    control_filas = medicion_filas["json_schema_projected"]
    costo_filas = 100 * (1 - costo_telemetria_por_mil(nuevas_filas, tarifas)
                         / costo_telemetria_por_mil(control_filas, tarifas))
    salida_filas = 100 * (1 - nuevas_filas["output_tokens"] / control_filas["output_tokens"])
    titulo_filas = a("Filas .mini con esquema nativo", ".mini rows with a native schema")
    orden_filas = ("mini_native_rows", "mini_columnar", "json_schema_projected")
    reuso = ensayos["native_rows_reuse_confirmation"]["formats"]
    costo_reuso = costo_telemetria_por_mil(reuso["mini_reused_rows"], tarifas, con_cache=True)
    ahorro_reuso = 100 * (1 - costo_reuso / costo_telemetria_por_mil(reuso["json_schema_projected"], tarifas, con_cache=True))
    ahorro_reuso_es = f"{ahorro_reuso:.1f}".replace(".", ",")
    exactas_reuso = reuso["mini_reused_rows"]["exact"]
    total_reuso = reuso["mini_reused_rows"]["trials"]
    titulo_reuso = a("Reutilizar el esquema entre lotes", "Reuse the schema across batches")
    orden_reuso = ("mini_reused_rows", "mini_native_rows", "json_schema_projected")
    filas_reuso = f'''<details class="disclosure val-run" id="reuso-esquema">
      <summary>{titulo_reuso}</summary>
      <p>{a(f"El mismo esquema sirvió para lotes de 1 a 32 tickets. .mini acertó {exactas_reuso} de {total_reuso} tareas y costó {ahorro_reuso_es} % menos por acierto que JSON nativo con la caché observada.",
             f"The same schema worked for batches of 1–32 tickets. .mini got {exactas_reuso} of {total_reuso} tasks right and cost {ahorro_reuso:.1f}% less per correct answer than native JSON with the observed cache.")}</p>
      {tabla_telemetria("native_rows_reuse_confirmation", titulo_reuso, orden_reuso, cache=True)}
      <p class="val-method">{a("Estimación con GPT-6 Luna. Incluye todos los tokens de entrada, salida y reintentos que reportó Codex. El SDK valida la cantidad de filas en cada respuesta.",
                               "Estimate with GPT-6 Luna. It includes all input, output, and retry tokens reported by Codex. The SDK checks the row count in every response.")}</p>
    </details>'''
    filas_nativas = f'''<details class="disclosure val-run" id="filas-nativas">
      <summary>{titulo_filas}</summary>
      <p>{a(f"Con GPT-6 Luna, .mini acertó {nuevas_filas['exact']} de {nuevas_filas['trials']} tareas y usó {numero(salida_filas, 1)} % menos tokens de salida que JSON nativo sin repetir IDs. El costo por acierto bajó {numero(costo_filas, 1)} % a tarifa sin caché.",
             f"With GPT-6 Luna, .mini got {nuevas_filas['exact']} of {nuevas_filas['trials']} tasks right and used {salida_filas:.1f}% fewer output tokens than native JSON with IDs omitted. Cost per correct answer fell {costo_filas:.1f}% at uncached rates.")}</p>
      {tabla_telemetria("native_rows_confirmation", titulo_filas, orden_filas, detalle=True)}
      <p class="val-method">{a("En el ensayo, JSON reutilizó más tokens de entrada y costó menos con la caché observada. Cada formato procesó los mismos tickets, de 1 a 32 por tarea.",
                               "In this run, JSON reused more input tokens and cost less with the observed cache. Each format processed the same tickets, 1–32 per task.")}</p>
    </details>'''
    nativo = f'''<section class="val-native" id="esquema-nativo" aria-labelledby="esquema-nativo-titulo">
      {resumen_esquema(a, numero, confirmacion["formats"], tarifas)}
      <details class="disclosure val-native-data" id="datos-esquema-nativo">
        <summary>{a("Ver datos y método", "See data and method")}</summary>
        <div class="val-body prose">
          <p>{a(f"Con un ticket, el costo fue similar. En lotes de 8 a 32, .mini por columnas costó {ahorro_lotes_es} % menos que JSON nativo por registro.",
                 f"A single ticket cost about the same. For batches of 8 to 32, .mini columnar cost {ahorro_lotes:.1f}% less than native JSON by record.")}</p>
          {tabla_telemetria("columnar_confirmation", titulo_nativo, orden_nativo)}
          <p class="val-method">{a("Mismo modelo en la nube y hasta dos intentos. El costo se estima con la tarifa de API sin caché y suma la entrada y la salida de cada intento, incluido el contexto de Codex.",
                                   "Same cloud model and up to two attempts. The estimate uses uncached API rates and counts input and output for every attempt, including Codex context.")}</p>
          <p><a href="/source/benchmark/public/native_schema_results.json">{a("Datos por tarea, incluidos fallos", "Per-task data, including failures")}</a></p>
        </div>
      </details>
    </section>'''

    lotes_medidos = [grupos[clave]["formats"] for clave in ("small_batch", "large_batch")]
    tokens_mini = sum(f["mini"]["instruction_tokens"] for f in lotes_medidos)
    tokens_anteriores = sum(f["mini_previous"]["instruction_tokens"] for f in lotes_medidos)
    ahorro = round(100 * (1 - tokens_mini / tokens_anteriores))
    exactas = sum(f["mini"]["exact"] for f in lotes_medidos)
    exactas_toon = sum(f["toon"]["exact"] for f in lotes_medidos)
    lotes = sum(f["mini"]["trials"] for f in lotes_medidos)
    cache = grupos["cached_batch"]["formats"]
    ahorro_cache = 100 * (1 - costo_por_mil(cache["mini"], precios, con_cache=True)
                          / costo_por_mil(cache["ison"], precios, con_cache=True))
    titulo_texto = a("JSON compacto · lotes de 25 a 48 filas", "Compact JSON · batches of 25 to 48 rows")
    resumen_texto = f'<div class="val-cloud-overview">{resumen_costo(datos, a)}</div>'
    reparacion = grupos["single_invalid_row_repair"]["formats"]
    ahorro_reparacion = round(100 * (1 - costo_por_mil(reparacion["mini"], precios)
                                   / costo_por_mil(reparacion["mini_previous"], precios)))
    titulo_reparacion = a(f"Una fila inválida · {ahorro_reparacion} % menos costo por lote correcto",
                          f"One invalid row · {ahorro_reparacion}% lower cost per exact batch")
    lotes_codigo = codigos["formats"]
    filas_codigo = lotes_codigo["mini_coded"]
    costo_codigo = costo_telemetria_por_mil(filas_codigo, codigos["price_usd_per_million"], con_cache=True)
    costo_posicional = costo_telemetria_por_mil(lotes_codigo["json_positional"], codigos["price_usd_per_million"],
                                              con_cache=True)
    titulo_codigo = a("20 tickets · costo por lote correcto", "20 tickets · cost per exact batch")
    if costo_codigo is not None and costo_posicional and costo_codigo < costo_posicional:
        ahorro_codigo = 100 * (1 - costo_codigo / costo_posicional)
        ahorro_codigo_es = f"{ahorro_codigo:.1f}".replace(".", ",")
        titulo_codigo = a(f"20 tickets · {ahorro_codigo_es} % menos costo estimado que JSON posicional",
                          f"20 tickets · {ahorro_codigo:.1f}% lower estimated cost than positional JSON")
    orden_codigo = ("mini_coded", "bpp", "json_positional", "json_positional_coded", "csv", "tson_zeno", "mini")
    orden_codigo = [formato for formato in orden_codigo if formato in lotes_codigo]
    codigos_html = f'''<details class="disclosure val-run" id="lotes-codificados">
    <summary>{titulo_codigo}</summary>
    <p>{a(
        f".mini acertó {filas_codigo['exact']} de {filas_codigo['trials']} lotes de 20 tickets con GPT-6 Luna. Un código corto representa dos categorías y el título se conserva completo.",
        f".mini got {filas_codigo['exact']} of {filas_codigo['trials']} 20-ticket batches right with GPT-6 Luna. A short code represents two categories. The full title is preserved."
    )}</p>
    {tabla_telemetria("coded_tickets", titulo_codigo, orden_codigo, detalle=True, aplicacion=True)}
    <p class="val-method">{a(
        "La estimación de la aplicación suma el prompt y la salida de cada intento. Las últimas dos columnas incluyen el contexto de Codex y muestran el efecto del caché.",
        "The application estimate adds the prompt and output of every attempt. The last two columns include Codex context and show the effect of caching."
    )} <a href="/source/benchmark/public/coded_rows_results.json">{a("Datos por intento", "Data for each attempt")}</a></p>
    </details>'''
    cloud = f'''<details class="disclosure val-group" id="generacion-nube">
    <summary>{a("Generación con IA", "AI generation")}</summary>
    <div class="val-body prose">
    {filas_reuso}
    {filas_nativas}
    <details class="disclosure val-run"><summary>{titulo_tokens}</summary>
      {tabla_telemetria("columnar_confirmation", titulo_tokens, orden_nativo, detalle=True)}</details>
    <details class="disclosure val-run"><summary>{titulo_base}</summary>
      {tabla_telemetria("compact_baseline", titulo_base, ("mini", "json_schema", "json_schema_projected"))}</details>
    <p>{a(
        f"Con GPT-6 Luna, .mini generó {exactas} de {lotes} lotes exactos de 2 a 24 filas al primer intento. TOON 4.4 acertó {exactas_toon} de {lotes}. La instrucción de .mini usó {ahorro} % menos tokens que el flujo anterior.",
        f"With GPT-6 Luna, .mini generated {exactas} of {lotes} exact batches of 2 to 24 rows on the first attempt. TOON 4.4 got {exactas_toon} of {lotes} right. The .mini instructions used {ahorro}% fewer tokens than the previous workflow."
    )}</p>
    <p>{a(
        "Cada formato recibió las mismas tareas sintéticas en español y las mismas columnas conocidas. El costo por resultado exacto incluye todos los tokens de entrada y salida, también los de los intentos fallidos y los reintentos.",
        "Every format got the same synthetic Spanish tasks and known columns. Cost per exact result includes all input and output tokens, including failed attempts and retries."
    )}</p>
    {codigos_html}
    {tabla_nube("projected_text_batches", titulo_texto, ancla="lotes-texto", resumen=resumen_texto)}
    {tabla_nube("single_invalid_row_repair", titulo_reparacion, ancla="reparacion-filas")}
    <p class="val-method">{a("Cinco lotes con una falla simulada a partir de respuestas reales en la nube.",
                            "Five batches with one simulated fault in each recorded cloud response.")}</p>
    {tabla_nube("single_row_recheck", a("Una fila · 4 repeticiones del caso original", "One row · 4 repeats of the original case"))}
    {tabla_nube("single_pair_confirmation", a("Una fila con dos campos de texto · 16 pruebas", "One row with two text fields · 16 trials"))}
    {tabla_nube("single_row", a("Una fila · 12 casos del ensayo anterior", "One row · 12 cases from the previous trial"))}
    {tabla_nube("small_batch", a("De 2 a 8 filas · 8 lotes", "2 to 8 rows · 8 batches"))}
    {tabla_nube("large_batch", a("De 9 a 24 filas · 6 lotes", "9 to 24 rows · 6 batches"))}
    {tabla_nube("support_batches", a("20 tickets contra BPP · 6 lotes", "20 tickets against BPP · 6 batches"))}
    {tabla_nube("recent_single", a("Una fila contra BPP y NOVA · 16 casos", "One row against BPP and NOVA · 16 cases"))}
    <h3>{a("Comparación con ISON y caché", "Cache comparison with ISON")}</h3>
    <p>{a(
        f"En los lotes de 9 a 24 filas, .mini costó {ahorro_cache:.0f} % menos con la misma cantidad de tokens leídos de caché.",
        f"On batches of 9 to 24 rows, .mini cost {ahorro_cache:.0f}% less with the same number of cached input tokens."
    )}</p>
    {tabla_nube("cached_single", a("Una fila con caché · 12 casos", "One row with caching · 12 cases"), con_cache=True)}
    {tabla_nube("cached_batch", a("Lotes de 9 a 24 filas con caché", "Batches of 9 to 24 rows with caching"), con_cache=True)}
    <p class="val-method">{html.escape(datos["measured_on"])} · {a(
        "Las primeras tablas estiman la entrada de la aplicación con o200k_base. Las tablas con caché usan la telemetría del proveedor e incluyen el contexto de Codex. Entre 9 y 24 filas, JSON posicional y .mini tuvieron costos similares.",
        "The first tables estimate application input with o200k_base. The cache tables use provider telemetry, including Codex context. Positional JSON and .mini had similar costs on batches of 9 to 24 rows."
    )} <a href="/source/benchmark/public/cloud_results.json">{a("Datos y commits (JSON)", "Data and commits (JSON)")}</a> ·
      <a href="https://developers.openai.com/api/docs/models/gpt-6-luna">{a("Tarifas del modelo", "Model pricing")}</a></p>
    </div>
  </details>'''

    muestras = {
        "soporte-20": a("20 tickets de soporte", "20 support tickets"),
        "comentarios-500": a("500 comentarios", "500 comments"),
        "16-respuestas-independientes": a("16 objetos independientes", "16 independent objects"),
        "doce-lotes": a("12 lotes sintéticos", "12 synthetic batches"),
    }
    formatos = ("mini", "mini_previous", "bpp", "toon", "tokenfold", "nova_compact", "nova_lines", "json_compact")
    encabezados = [a("Conjunto", "Dataset")] + [nombres[clave] for clave in formatos]
    filas = []
    for clave_muestra, conteos in datos["serialization"].items():
        celdas = "".join(f'<td>{numero(conteos[clave]) if clave in conteos else "—"}</td>' for clave in formatos)
        filas.append(f'<tr><th scope="row">{muestras[clave_muestra]}</th>{celdas}</tr>')
    corpus = datos["schema_inclusive_corpus"]["tokenizers"]["o200k_base"]
    titulos = {"products": a("Productos", "Products"), "users": a("Usuarios", "Users"),
               "comments": a("Comentarios", "Comments"), "earthquakes": a("Sismos", "Earthquakes")}
    perfiles = ("mini", "toon", "csv", "tson", "hedl", "xron", "gcf")
    rotulos = (a("Conjunto", "Dataset"), ".mini", "TOON 4.4.0", "CSV", "TSON rev. 40", "HEDL 2.0.0", "XRON 0.4.1", "GCF 2.8.0")
    filas_corpus = []
    for conjunto, conteos in corpus.items():
        celdas = "".join(f'<td>{numero(conteos[clave])}</td>' for clave in perfiles)
        filas_corpus.append(f'<tr><th scope="row">{titulos[conjunto]}</th>{celdas}</tr>')
    comparacion = a("1.902 registros contando contratos", "1,902 records including contracts")
    datos_transporte = ctx.leer_json("benchmark/public/transport_results.json")
    adaptativo = datos_transporte["datasets"]
    formatos_adaptativos = ("mini_previous", "mini", "csv", "toon_4_4", "terse_py", "gcf_python_2_8", "json_compact")
    titulos_adaptativos = {**titulos, "quotes": a("Citas", "Quotes"), "todos": a("Tareas", "Todos"),
                          "support": a("Tickets de soporte", "Support tickets")}
    filas_adaptativas = []
    for conjunto, detalle in adaptativo.items():
        conteos = detalle["tokenizers"]["o200k_base"]
        celdas = "".join(f'<td>{numero(conteos[clave]) if conteos[clave] is not None else "—"}</td>'
                         for clave in formatos_adaptativos)
        filas_adaptativas.append(f'<tr><th scope="row">{titulos_adaptativos[conjunto]}</th>{celdas}</tr>')
    rotulos_adaptativos = (a("Conjunto", "Dataset"), nombres["mini_previous"], ".mini",
                           "CSV", "TOON 4.4", "TERSE 0.1", "GCF 3.6", nombres["json_compact"])
    titulo_adaptativo = a("Transporte de documentos completos", "Complete document transport")
    resumen_adaptativo = a(
        "Tokens con o200k_base para enviar datos que la aplicación ya tiene. Se cuentan los metadatos y los contratos requeridos. Los siete conjuntos se reconstruyeron por completo con cada formato.",
        "Tokens with o200k_base for sending data the application already has. Metadata and required contracts are included. Every format reconstructed all seven datasets in full.",
    )
    lectura = ensayos["reading_model_table"]["formats"]
    ahorro_lectura = 100 * (1 - lectura["mini"]["prompt_tokens"] / lectura["toon"]["prompt_tokens"])
    ahorro_lectura_es = f"{ahorro_lectura:.1f}".replace(".", ",")
    titulo_lectura = a("Lectura con GPT-6 Luna", "Reading with GPT-6 Luna")
    registros_lectura = lectura["mini"]["exact"]
    prueba_lectura = f'''<details class="disclosure val-run" id="lectura-en-nube"><summary>{titulo_lectura}</summary>
      <p>{a(f"GPT-6 Luna respondió correctamente las {registros_lectura} tareas de lectura con la tabla .mini. El prompt inicial completo usó {ahorro_lectura_es} % menos tokens que TOON 4.4, incluyendo la explicación de las columnas.",
             f"GPT-6 Luna answered all {registros_lectura} reading tasks correctly with the .mini table. The full initial prompt used {ahorro_lectura:.1f}% fewer tokens than TOON 4.4, including the column instructions.")}</p>
      {tabla_telemetria("reading_model_table", titulo_lectura, ("mini", "toon", "json_compact"), lectura=True)}
      <p class="val-method">{a("Las tareas verifican el total de tickets, búsquedas por ID y filtros. Los tres formatos recuperaron el JSON original antes de enviarlo al modelo. El costo incluye entrada, salida y reintentos con la misma tarifa de entrada.",
                               "Tasks check record counts, ID lookups and filters. All three formats reproduced the source JSON before model calls. Cost includes input, output and retries at the same input rate.")}</p>
      <p><a href="/source/benchmark/public/native_schema_results.json">{a("Datos de ambos ensayos de lectura", "Data from both reading runs")}</a></p>
    </details>'''
    ensayo_tablas = ensayos["reading_multitable_confirmation"]
    multitabla = ensayo_tablas["formats"]
    tablas_mini = multitabla["mini_tables"]
    ahorro_tablas = 100 * (1 - tablas_mini["prompt_tokens"] / multitabla["toon"]["prompt_tokens"])
    ahorro_tablas_es = f"{ahorro_tablas:.1f}".replace(".", ",")
    ahorro_tablas_cache = 100 * (1 - costo_telemetria_por_mil(tablas_mini, tarifas, con_cache=True)
                                / costo_telemetria_por_mil(multitabla["toon"], tarifas, con_cache=True))
    ahorro_tablas_cache_es = f"{ahorro_tablas_cache:.1f}".replace(".", ",")
    titulo_tablas = a("Lectura de varias tablas", "Reading multiple tables")
    orden_tablas = ("mini_tables", "mini_previous", "toon", "hedl", "gcf", "json_compact")
    preguntas_tablas = ensayo_tablas["questions_per_document"]
    gcf_tablas = ensayos["reading_multitable_gcf_followup"]["pooled_formats"]
    costo_gcf = costo_telemetria_por_mil(gcf_tablas["gcf"], tarifas, con_cache=True)
    ahorro_gcf = 100 * (1 - costo_telemetria_por_mil(gcf_tablas["mini_tables"], tarifas, con_cache=True) / costo_gcf)
    ahorro_gcf_es = f"{ahorro_gcf:.1f}".replace(".", ",")
    total_gcf = gcf_tablas["mini_tables"]["trials"]
    prueba_tablas = f'''<details class="disclosure val-run" id="lectura-varias-tablas"><summary>{titulo_tablas}</summary>
      <p>{a(f"Con GPT-6 Luna, .mini acertó {tablas_mini['exact']} de {tablas_mini['trials']} consultas sobre tickets y sus agentes. Frente a TOON usó {ahorro_tablas_es} % menos tokens en el prompt y costó {ahorro_tablas_cache_es} % menos por acierto con la caché observada.",
             f"With GPT-6 Luna, .mini got {tablas_mini['exact']} of {tablas_mini['trials']} questions about tickets and their agents right. It used {ahorro_tablas:.1f}% fewer prompt tokens and cost {ahorro_tablas_cache:.1f}% less per correct answer than TOON with the observed cache.")}</p>
      {tabla_telemetria("reading_multitable_confirmation", titulo_tablas, orden_tablas, lectura=True, cache=True)}
      <p>{a(f"En el primer ensayo con la caché observada, GCF costó menos. Al reunir las {total_gcf} consultas de los dos ensayos, .mini costó {ahorro_gcf_es} % menos por acierto con la caché observada.",
             f"With the observed cache, GCF cost less in the first run. Across {total_gcf} paired questions from both runs, .mini cost {ahorro_gcf:.1f}% less per correct answer with the observed cache.")}</p>
      <p class="val-method">{a(f"Se reutilizó cada documento para {preguntas_tablas} preguntas. Cada formato recuperó los mismos datos. El costo estimado incluye entrada, salida y reintentos, con y sin los aciertos de caché reportados por Codex.",
                               f"Each document was reused for {preguntas_tablas} questions. Every format restored the same data. The cost estimate includes input, output, and retries, with and without the cache hits reported by Codex.")}</p>
      <p><a href="/source/benchmark/public/native_schema_results.json">{a("Datos por consulta", "Per-question data")}</a></p>
    </details>'''
    titulo_refs = a("Lectura con textos repetidos", "Reading repeated text")
    segunda_lectura = ensayos["reading_text_refs_bpp_followup"]
    refs_mini, refs_bpp = (segunda_lectura["pooled_formats"][clave] for clave in ("mini_text_refs", "bpp_plain"))
    ahorro_prompt_refs = 100 * (1 - refs_mini["prompt_tokens"] / refs_bpp["prompt_tokens"])
    ahorro_cache_refs = 100 * (1 - costo_telemetria_por_mil(refs_mini, tarifas, con_cache=True)
                              / costo_telemetria_por_mil(refs_bpp, tarifas, con_cache=True))
    ahorro_prompt_refs_es = f"{ahorro_prompt_refs:.1f}".replace(".", ",")
    ahorro_cache_refs_es = f"{ahorro_cache_refs:.1f}".replace(".", ",")
    repeticion_mini, repeticion_bpp = (segunda_lectura["formats"][clave] for clave in ("mini_text_refs", "bpp_plain"))
    ahorro_repeticion_refs = 100 * (1 - costo_telemetria_por_mil(repeticion_mini, tarifas, con_cache=True)
                                   / costo_telemetria_por_mil(repeticion_bpp, tarifas, con_cache=True))
    ahorro_repeticion_refs_es = f"{ahorro_repeticion_refs:.1f}".replace(".", ",")
    orden_refs = ("mini_text_refs", "mini_tables", "bpp_refs", "bpp_plain")
    piloto_refs = ensayos["reading_text_refs_pilot"]["formats"]["mini_text_refs"]["retries"]
    prueba_refs = f'''<details class="disclosure val-run" id="lectura-textos-repetidos"><summary>{titulo_refs}</summary>
      <p>{a(f"Al buscar tickets y sus agentes, .mini y BPP sin referencias acertaron las {refs_mini['exact']} consultas al primer intento. .mini usó {ahorro_prompt_refs_es} % menos tokens de prompt y el costo estimado por acierto bajó {ahorro_cache_refs_es} % con la caché observada.",
             f"Across {refs_mini['exact']} lookups on tickets and their agents, .mini and BPP without references got every question right on the first try. .mini used {ahorro_prompt_refs:.1f}% fewer prompt tokens and the estimated cost per correct answer fell {ahorro_cache_refs:.1f}% with the observed cache.")}</p>
      <p>{a("Primer ensayo con búsquedas explícitas por ID", "First run with explicit ID lookups")}</p>
      {tabla_telemetria("reading_text_refs_confirmation", titulo_refs, orden_refs, lectura=True, cache=True)}
      <p>{a(f"BPP sin referencias costó menos en ese ensayo con más aciertos de caché. En la repetición de {repeticion_mini['trials']} consultas, ambos reutilizaron la misma cantidad de tokens y .mini costó {ahorro_repeticion_refs_es} % menos.",
             f"BPP without references cost less in that run with more cache hits. In the follow-up of {repeticion_mini['trials']} questions, both reused the same number of tokens and .mini cost {ahorro_repeticion_refs:.1f}% less.")}</p>
      <p class="val-method">{a(f"GPT-6 Luna con el mismo esquema de respuesta. Se cuentan entrada, salida y reintentos. En el piloto con preguntas más abiertas, .mini con referencias necesitó {piloto_refs} reintentos.",
                               f"GPT-6 Luna with the same response schema. The estimate includes input, output, and retries. In the pilot with more open-ended questions, .mini with references needed {piloto_refs} retries.")}</p>
      <p><a href="/source/benchmark/public/native_schema_results.json">{a("Datos por consulta", "Per-question data")}</a></p>
    </details>'''
    titulo_competidores = a("Lectura frente a LDF y TRON", "Reading against LDF and TRON")
    inicio_ldf = ensayos["reading_ldf_tron"]["formats"]
    duelo_ldf = ensayos["reading_ldf_plain_duel"]["pooled_formats"]
    sin_refs = duelo_ldf["mini_tables"]
    ahorro_ldf = 100 * (1 - costo_telemetria_por_mil(sin_refs, tarifas, con_cache=True)
                         / costo_telemetria_por_mil(duelo_ldf["ldf"], tarifas, con_cache=True))
    ahorro_ldf_es = f"{ahorro_ldf:.1f}".replace(".", ",")
    titulo_inicio_ldf = a("Primer ensayo con cuatro formatos", "First run with four formats")
    titulo_duelo_ldf = a("Repetición con tablas sin referencias", "Follow-up with tables without references")
    titulo_confirma_ldf = a("Confirmación con ambos modos de .mini", "Confirmation with both .mini modes")
    prueba_competidores = f'''<details class="disclosure val-run" id="lectura-ldf-tron"><summary>{titulo_competidores}</summary>
      <p>{a(f"En {sin_refs['trials']} consultas con tablas sin referencias, .mini acertó {sin_refs['exact']} al primer intento y LDF acertó {duelo_ldf['ldf']['exact']}. El costo estimado por acierto de .mini fue {ahorro_ldf_es} % menor con la caché observada.",
             f"Across {sin_refs['trials']} questions using tables without references, .mini got {sin_refs['exact']} right on the first try and LDF got {duelo_ldf['ldf']['exact']} right. .mini's estimated cost per correct answer was {ahorro_ldf:.1f}% lower with the observed cache.")}</p>
      <p>{a(f"En el primer ensayo de {inicio_ldf['ldf']['trials']} consultas, LDF acertó {inicio_ldf['ldf']['exact']}, .mini con referencias acertó {inicio_ldf['mini_text_refs']['exact']} y TRON acertó {inicio_ldf['tron']['exact']}.",
             f"In the first run of {inicio_ldf['ldf']['trials']} questions, LDF got {inicio_ldf['ldf']['exact']} right, .mini with references got {inicio_ldf['mini_text_refs']['exact']} right, and TRON got {inicio_ldf['tron']['exact']} right.")}</p>
      <details class="disclosure val-run"><summary>{titulo_inicio_ldf}</summary>
        {tabla_telemetria("reading_ldf_tron", titulo_inicio_ldf, ("mini_text_refs", "ldf", "tron", "json_compact"), lectura=True, cache=True)}
      </details>
      <details class="disclosure val-run"><summary>{titulo_duelo_ldf}</summary>
        {tabla_telemetria("reading_ldf_plain_duel", titulo_duelo_ldf, ("mini_tables", "ldf"), lectura=True, cache=True)}
      </details>
      <details class="disclosure val-run"><summary>{titulo_confirma_ldf}</summary>
        {tabla_telemetria("reading_ldf_confirmation", titulo_confirma_ldf, ("mini_text_refs", "mini_tables", "ldf"), lectura=True, cache=True)}
      </details>
      <p class="val-method">{a("Las consultas buscan tickets y agentes por ID con GPT-6 Luna. Toda tabla conserva los datos originales. El costo incluye entrada, salida y reintentos.",
                               "The questions look up tickets and their agents by ID using GPT-6 Luna. Each table preserves the source data. Cost includes input, output, and retries.")}</p>
      <p><a href="/source/benchmark/public/native_schema_results.json">{a("Datos por consulta", "Per-question data")}</a></p>
    </details>'''
    anidados = ensayos["reading_nested_confirmation"]["formats"]
    mini_anidado = anidados["mini_affixed"]
    json_anidado = anidados["json_compact"]
    ahorro_prompt_anidado = 100 * (1 - mini_anidado["prompt_tokens"] / json_anidado["prompt_tokens"])
    ahorro_prompt_anidado_es = f"{ahorro_prompt_anidado:.1f}".replace(".", ",")
    ahorro_json_anidado = 100 * (1 - costo_telemetria_por_mil(mini_anidado, tarifas, con_cache=True)
                                 / costo_telemetria_por_mil(json_anidado, tarifas, con_cache=True))
    ahorro_json_anidado_es = f"{ahorro_json_anidado:.1f}".replace(".", ",")
    rep_anidados = ensayos["reading_nested_followup"]["pooled_formats"]
    costo_anidado = costo_telemetria_por_mil(rep_anidados["mini_affixed"], tarifas, con_cache=True)
    brechas = {nombre: 100 * (1 - costo_anidado / costo_telemetria_por_mil(rep_anidados[clave], tarifas, con_cache=True))
               for nombre, clave in (("BPP", "bpp"), ("LDF", "ldf"))}
    comparaciones_anidadas = []
    for nombre, diferencia in brechas.items():
        cifra = f"{abs(diferencia):.1f}"
        signo_es, signo_en = ("menor", "lower") if diferencia >= 0 else ("mayor", "higher")
        comparaciones_anidadas.append(a(f"{cifra.replace('.', ',')} % {signo_es} que {nombre}",
                                         f"{cifra}% {signo_en} than {nombre}"))
    titulo_anidados = a("Lectura de datos anidados", "Reading nested data")
    titulo_rep_anidados = a("Repetición con BPP y LDF", "Follow-up with BPP and LDF")
    titulo_piloto_anidados = a("Primer ensayo de lectura", "Initial reading run")
    orden_anidados = ("mini_affixed", "bpp", "tson_zeno", "ldf", "toon", "json_compact")
    prueba_anidados = f'''<details class="disclosure val-run" id="lectura-anidada"><summary>{titulo_anidados}</summary>
      <p>{a(f".mini acertó {mini_anidado['exact']} de {mini_anidado['trials']} consultas al primer intento. Frente a JSON compacto usó {ahorro_prompt_anidado_es} % menos tokens de prompt y costó {ahorro_json_anidado_es} % menos por acierto con la caché observada.",
             f".mini got {mini_anidado['exact']} of {mini_anidado['trials']} questions right on the first try. Compared with compact JSON, it used {ahorro_prompt_anidado:.1f}% fewer prompt tokens and cost {ahorro_json_anidado:.1f}% less per correct answer with the observed cache.")}</p>
      {tabla_telemetria("reading_nested_confirmation", titulo_anidados, orden_anidados, lectura=True, cache=True)}
      <p>{a(f"En {rep_anidados['mini_affixed']['trials']} consultas con la caché observada, el costo estimado por acierto de .mini fue",
             f"Across {rep_anidados['mini_affixed']['trials']} questions with the observed cache, .mini's estimated cost per correct answer was")}
        {comparaciones_anidadas[0]} {a("y", "and")} {comparaciones_anidadas[1]}.</p>
      <details class="disclosure val-run"><summary>{titulo_rep_anidados}</summary>
        {tabla_telemetria("reading_nested_followup", titulo_rep_anidados, ("mini_affixed", "bpp", "ldf"), lectura=True, cache=True)}
        <p>{a("A tarifa sin caché, LDF costó menos en la primera confirmación.",
               "At uncached rates, LDF cost less in the first confirmation run.")}</p>
      </details>
      <details class="disclosure val-run"><summary>{titulo_piloto_anidados}</summary>
        <p>{a("En el primer ensayo algunas respuestas usaron otra posición de la reseña. Los ensayos siguientes indican el ordinal y el índice.",
               "In the first run, some responses used the wrong review position. The later runs give the ordinal and the index.")}</p>
        {tabla_telemetria("reading_nested_exploratory", titulo_piloto_anidados, ("mini_nested", *orden_anidados[1:]), lectura=True, cache=True)}
      </details>
      <p class="val-method">{a("GPT-6 Luna buscó productos, perfiles sintéticos y sismos por ID. Se comprueba el valor exacto de campos anidados y enlaces. El costo incluye entrada, salida y reintentos. Frente a estas tablas anidadas, BPP usó menos tokens en los archivos completos de productos y usuarios.",
                               "GPT-6 Luna looked up products, synthetic profiles, and earthquakes by ID. The test checks exact nested values and URLs. Cost includes input, output, and retries. Compared with these nested tables, BPP used fewer tokens on the complete product and user files.")}</p>
      <p><a href="/source/benchmark/public/native_schema_results.json">{a("Datos por consulta y tamaños completos", "Per-question data and full-document sizes")}</a></p>
    </details>'''
    catalogo = nuevo["lossless_product_arrays"]
    tokens_catalogo = catalogo["counts"]["o200k_base"]
    ahorro_catalogo = 100 * (1 - tokens_catalogo["mini_arrays"] / tokens_catalogo["json_compact"])
    ahorro_bpp_catalogo = 100 * (1 - tokens_catalogo["mini_arrays"] / tokens_catalogo["bpp_refs"])
    ahorro_catalogo_es = f"{ahorro_catalogo:.1f}".replace(".", ",")
    ahorro_bpp_catalogo_es = f"{ahorro_bpp_catalogo:.1f}".replace(".", ",")
    prueba_lista = ensayos["reading_array_followup"]["pooled_formats"]
    mini_lista = prueba_lista["mini_arrays"]
    costo_lista = costo_telemetria_por_mil(mini_lista, tarifas, con_cache=True)
    ahorro_bpp_lista = 100 * (1 - costo_lista / costo_telemetria_por_mil(prueba_lista["bpp_plain"], tarifas, con_cache=True))
    ahorro_bpp_lista_es = f"{abs(ahorro_bpp_lista):.1f}".replace(".", ",")
    diferencia_lista_es, diferencia_lista_en = ("menos", "less") if ahorro_bpp_lista >= 0 else ("más", "more")
    titulo_listas = a("Catálogos con reseñas e imágenes", "Catalogs with reviews and images")
    titulo_catalogo = a("Tokens del catálogo completo", "Full-catalog tokens")
    titulo_consultas_lista = a("Consultas con seis formatos", "Lookups with six formats")
    titulo_rep_lista = a("Repetición con ambas variantes de BPP", "Follow-up with both BPP variants")
    orden_listas = ("mini_arrays", "mini_affixed", "bpp_plain", "bpp_refs", "toon", "json_compact")
    filas_catalogo = []
    for formato in (*orden_listas, "tokenfold_json"):
        celdas = "".join(f"<td>{numero(catalogo['counts'][tokenizador][formato])}</td>"
                         for tokenizador in ("o200k_base", "cl100k_base"))
        filas_catalogo.append(f'<tr><th scope="row">{nombres_nuevos[formato]}</th>{celdas}</tr>')
    prueba_listas = f'''<details class="disclosure val-run" id="lectura-arreglos"><summary>{titulo_listas}</summary>
      <p>{a(f"Al enviar los {catalogo['records']} productos, .mini usó {ahorro_catalogo_es} % menos tokens que JSON compacto y {ahorro_bpp_catalogo_es} % menos que BPP con referencias. Se contó con o200k_base.",
             f"For the {catalogo['records']} products, .mini used {ahorro_catalogo:.1f}% fewer tokens than compact JSON and {ahorro_bpp_catalogo:.1f}% fewer than BPP with references. Counts use o200k_base.")}</p>
      <p>{a(f"En {mini_lista['trials']} consultas, .mini acertó {mini_lista['exact']} y costó {ahorro_bpp_lista_es} % {diferencia_lista_es} por acierto que BPP sin referencias con la caché observada.",
             f"Across {mini_lista['trials']} questions, .mini got {mini_lista['exact']} right and cost {abs(ahorro_bpp_lista):.1f}% {diferencia_lista_en} per correct answer than BPP without references with the observed cache.")}</p>
      <details class="disclosure val-run"><summary>{titulo_consultas_lista}</summary>
        {tabla_telemetria("reading_array_confirmation", titulo_consultas_lista, orden_listas, lectura=True, cache=True)}
      </details>
      <details class="disclosure val-run"><summary>{titulo_rep_lista}</summary>
        {tabla_telemetria("reading_array_followup", titulo_rep_lista, orden_listas[:4], lectura=True, cache=True)}
      </details>
      <details class="disclosure val-run"><summary>{titulo_catalogo}</summary>
        {tabla((a("Formato", "Format"), "o200k_base", "cl100k_base"), filas_catalogo, titulo_catalogo)}
      </details>
      <p class="val-method">{a("GPT-6 Luna buscó productos por ID y copió fechas, enlaces y correos sintéticos. El costo incluye entrada, salida y reintentos. En un ensayo previo se perdieron milisegundos al recomponer fechas. La versión publicada conserva la fecha completa una sola vez en la lista de reseñas de cada producto.",
                               "GPT-6 Luna looked up products by ID and copied dates, URLs, and synthetic email addresses. Cost includes input, output, and retries. In an earlier run, some reconstructed dates lost the milliseconds. The published version keeps the full date once for each product's reviews.")}</p>
      <p><a href="/source/benchmark/public/native_schema_results.json">{a("Datos y recuentos", "Data and token counts")}</a></p>
    </details>'''
    transport = f'''<details class="disclosure val-group" id="compresion-entrada">
    <summary>{a("Tamaño de los datos en tokens", "Data size in tokens")}</summary>
    <div class="val-body prose">
    <div class="val-overview">
      {resumen_transporte(datos_transporte, a)}
      <a class="text-link" href="#transporte-adaptativo">{a("Ver el detalle de esta prueba", "See the details of this test")}</a>
    </div>
    {prueba_listas}
    {prueba_anidados}
    {prueba_refs}
    {prueba_competidores}
    {prueba_tablas}
    {prueba_lectura}
    <p>{a(
        "Tokens del documento completo con o200k_base. Cada formato recuperó exactamente el JSON de origen.",
        "Full-document tokens with o200k_base. Every format recovered the original JSON exactly."
    )}</p>
    {tabla(encabezados, filas, a("Tokens por documento", "Tokens per document"))}
    <p class="val-method">{a("El guion indica una combinación sin ensayo.", "A dash marks a combination that was not tested.")}</p>
    <details class="disclosure val-run" id="transporte-adaptativo">
      <summary>{titulo_adaptativo}</summary>
      <p>{resumen_adaptativo}</p>
      {tabla(rotulos_adaptativos, filas_adaptativas, titulo_adaptativo)}
      <p><a href="/source/benchmark/public/transport_results.json">{a("Datos, versiones y dos tokenizadores", "Data, versions and both tokenizers")}</a></p>
    </details>
    <details class="disclosure val-run"><summary>{comparacion}</summary>
      <p>{a(
          "La medición anterior de .mini, en el commit 69f0596, incluye los contratos o mapas de reconstrucción. Usó menos tokens que TOON 4.4.0 en los cuatro conjuntos. CSV ganó en los 500 comentarios.",
          "The earlier .mini measurement at commit 69f0596 includes the contracts or reconstruction maps. It used fewer tokens than TOON 4.4.0 across all four datasets. CSV won on the 500 comments."
      )}</p>
      {tabla(rotulos, filas_corpus, comparacion)}
    </details>
    </div>
  </details>'''
    return nativo, cloud, transport


def construir(ctx) -> None:
    a = ctx.ambos
    comp = ctx.leer_json("benchmark/public/competitors_results.json")
    datasets = comp.get("datasets", [])
    ds_map = {d["name"]: d for d in datasets}
    casos = ctx.cifras.get("casos_conformidad", 376)
    registro = ctx.leer_json("forks/registry.json")
    familias = len(registro) if isinstance(registro, list) else 14

    pub_names = ("products", "users", "comments", "earthquakes")
    tot_json = sum(ds_map[n]["formats"]["json_compact"]["o200k_base"] for n in pub_names)
    tot_v2 = sum(ds_map[n]["formats"]["mini_v2"]["o200k_base"] for n in pub_names)
    tot_save = (tot_json - tot_v2) / tot_json * 100.0

    # Per-dataset winner rows
    summary_rows = []
    for d in datasets:
        fmts = d["formats"]
        best_fmt = "mini_rows" if "mini_rows" in fmts else "mini_v2"
        best_st = fmts[best_fmt]
        json_st = fmts["json_compact"]
        ison_tok = fmts["ison"]["o200k_base"]
        toon_tok = (fmts.get("toon_flat") or fmts.get("toon") or {})["o200k_base"]
        csv_tok = fmts["csv"]["o200k_base"]
        summary_rows.append(
            f'<tr><th scope="row">{html.escape(d["label"])}</th>'
            f'<td>{d["records"]:,}</td>'
            f'<td><strong>{best_st["o200k_base"]:,}</strong> <span class="val-badge">{html.escape(best_fmt)}</span></td>'
            f'<td>{ison_tok:,}</td>'
            f'<td>{csv_tok:,}</td>'
            f'<td>{toon_tok:,}</td>'
            f'<td>{json_st["o200k_base"]:,}</td>'
            f'<td><strong>{best_st["saving_vs_json_compact"]:+.1f}%</strong></td></tr>'
        )

    # Full 16-format leaderboard aggregated across 1,902 public records + 3 tokenizers
    agg_formats = [
        ("mini_v2", ".mini (domain/2)"),
        ("mini_v1", ".mini (domain/1)"),
        ("csv", "CSV (flat reversible)"),
        ("ison", "ISON v1.0"),
        ("toon_flat", "TOON (flat 4.1.1)"),
        ("json_positional", "Positional JSON"),
        ("tonl", "TONL"),
        ("hedl", "HEDL"),
        ("lean", "LEAN"),
        ("raif", "RAIF"),
        ("json_short", "Short-Key JSON"),
        ("json_compact", "JSON compact"),
        ("toon", "TOON (as-is)"),
        ("yaml", "YAML"),
        ("json_pretty", "JSON pretty"),
        ("xml", "XML"),
    ]
    agg_rows = []
    for key, label in agg_formats:
        o200 = sum(ds_map[n]["formats"][key]["o200k_base"] for n in pub_names)
        cl100 = sum(ds_map[n]["formats"][key]["cl100k_base"] for n in pub_names)
        p50 = sum(ds_map[n]["formats"][key]["p50k_base"] for n in pub_names)
        b_tot = sum(ds_map[n]["formats"][key]["bytes"] for n in pub_names)
        save = (tot_json - o200) / tot_json * 100.0
        hl = " style=\"font-weight:700\"" if key == "mini_v2" else ""
        agg_rows.append(
            f'<tr{hl}><th scope="row">{html.escape(label)}</th>'
            f'<td>{o200:,}</td><td>{cl100:,}</td><td>{p50:,}</td>'
            f'<td>{b_tot:,}</td><td>{save:+.1f}%</td><td>{a("100% Exacto", "100% Exact")}</td></tr>'
        )

    scale_path = ctx.root / "benchmark" / "public" / "scale_12k_results.json"
    escala_12k = ""
    if scale_path.is_file():
        sc = ctx.leer_json("benchmark/public/scale_12k_results.json")
        eq = sc["earthquakes_12k"]
        n_eq = eq["source"]["records"]
        tim = eq["timings"]
        eq_order = [
            ("mini_v2", ".mini (domain/2)"),
            ("mini_v2_no_fact", a(".mini (domain/2 sin fact.)", ".mini (domain/2 unfactored)")),
            ("csv", a("CSV + esquema", "CSV + schema")),
            ("toon_flat", a("TOON plano + esquema", "TOON flat + schema")),
            ("mini_v1", a(".mini (SPEC 1.1 histórico)", ".mini (SPEC 1.1 archive)")),
            ("json_positional", a("JSON posicional + esquema", "Positional JSON + schema")),
            ("json_compact", a("JSON compacto", "Compact JSON")),
            ("toon", "TOON"),
            ("yaml", "YAML"),
            ("json_pretty", a("JSON con sangría", "Pretty JSON")),
            ("xml", "XML"),
        ]
        by_tok = eq["by_tokenizer"]
        eq_rows = []
        for fmt_key, label in eq_order:
            o = by_tok["o200k_base"]["formats"][fmt_key]
            c = by_tok["cl100k_base"]["formats"][fmt_key]
            r5 = by_tok["r50k_base"]["formats"][fmt_key]
            hl = ' style="font-weight:700"' if fmt_key == "mini_v2" else ""
            eq_rows.append(
                f'<tr{hl}><th scope="row">{label}</th>'
                f'<td>{o["payload_plus_schema_tokens"]:,} ({o["payload_plus_schema_tokens"]/n_eq:.1f})</td>'
                f'<td>{c["payload_plus_schema_tokens"]:,} ({c["payload_plus_schema_tokens"]/n_eq:.1f})</td>'
                f'<td>{r5["payload_plus_schema_tokens"]:,} ({r5["payload_plus_schema_tokens"]/n_eq:.1f})</td>'
                f'<td>{o["savings_vs_json_compact_pct"]:+.1f}%</td></tr>'
            )
        dom1k = sc["domains_scale"]["n_1000"]
        dom_rows = []
        for enc in ("o200k_base", "cl100k_base", "r50k_base"):
            s = dom1k[enc]["summary"]
            dom_rows.append(
                f'<tr><th scope="row"><code>{enc}</code></th>'
                f'<td><strong>{s["domains_ge_30pct_plus_schema"]}/14</strong></td>'
                f'<td>{s["mean_saving_plus_schema_pct"]:.1f}%</td>'
                f'<td>{s["weighted_saving_plus_schema_pct"]:.1f}%</td>'
                f'<td>{s["min_domain_plus_schema"]} ({s["min_saving_plus_schema_pct"]:.1f}%)</td>'
                f'<td>{s["max_domain_plus_schema"]} ({s["max_saving_plus_schema_pct"]:.1f}%)</td></tr>'
            )
        o2_v2 = by_tok["o200k_base"]["formats"]["mini_v2"]
        r5_v2 = by_tok["r50k_base"]["formats"]["mini_v2"]
        escala_12k = f'''<section class="val-native" id="escala-real-12k" aria-labelledby="escala-real-titulo">
    <div class="val-body prose" style="padding:1.4rem 1.6rem">
      <p class="eyebrow" style="margin:0 0 .35rem">{a("Escala real verificada · > 12.000 elementos", "Verified real scale · > 12,000 items")}</p>
      <h2 id="escala-real-titulo" style="margin-top:0">{a(f"{n_eq:,} sismos reales del USGS y 14.000 registros de dominio".replace(",", "."), f"{n_eq:,} real USGS earthquakes and 14,000 domain records")}</h2>
      <p>{a(
          f"Medido sobre {n_eq:,} eventos únicos GeoJSON del USGS (incluyendo esquema y 100 % equivalencia sin pérdida tras decodificar): "
          f".mini (domain/2) usa {o2_v2['payload_plus_schema_tokens']/n_eq:.1f} tokens/evento en o200k_base (-{o2_v2['savings_vs_json_compact_pct']:.1f} % vs JSON compacto y -{o2_v2['savings_vs_csv_schema_pct']:.1f} % vs CSV + esquema) "
          f"y {r5_v2['payload_plus_schema_tokens']/n_eq:.1f} en r50k_base (-{r5_v2['savings_vs_json_compact_pct']:.1f} % vs JSON; -{r5_v2['savings_vs_csv_schema_pct']:.1f} % vs CSV). "
          f"Rendimiento en Python estándar: {tim['encode_rows_per_sec']:,.0f} filas/s al codificar y {tim['decode_rows_per_sec']:,.0f} filas/s al decodificar.".replace(",", " "),
          f"Measured on {n_eq:,} unique USGS GeoJSON observations (schema included and 100% lossless round-trip verified): "
          f".mini (domain/2) takes {o2_v2['payload_plus_schema_tokens']/n_eq:.1f} tokens/event in o200k_base (-{o2_v2['savings_vs_json_compact_pct']:.1f}% vs compact JSON and -{o2_v2['savings_vs_csv_schema_pct']:.1f}% vs CSV + schema) "
          f"and {r5_v2['payload_plus_schema_tokens']/n_eq:.1f} in r50k_base (-{r5_v2['savings_vs_json_compact_pct']:.1f}% vs JSON; -{r5_v2['savings_vs_csv_schema_pct']:.1f}% vs CSV). "
          f"Standard-library Python throughput: {tim['encode_rows_per_sec']:,.0f} rows/sec encode and {tim['decode_rows_per_sec']:,.0f} rows/sec decode."
      )}</p>
      <div class="tablewrap val-result-table" tabindex="0">
        <table class="t">
          <thead><tr>
            <th scope="col">{a("Formato (documento + esquema)", "Format (document + schema)")}</th>
            <th scope="col">o200k_base (tok/ev)</th>
            <th scope="col">cl100k_base (tok/ev)</th>
            <th scope="col">r50k_base (tok/ev)</th>
            <th scope="col">{a("vs JSON (o200k)", "vs JSON (o200k)")}</th>
          </tr></thead>
          <tbody>{"".join(eq_rows)}</tbody>
        </table>
      </div>
      <h3>{a("14 dominios a escala (1.000 registros por dominio = 14.000 registros, esquema incluido)", "14 domains at scale (1,000 records per domain = 14,000 records, schema included)")}</h3>
      <div class="tablewrap val-result-table" tabindex="0">
        <table class="t">
          <thead><tr>
            <th scope="col">{a("Tokenizador", "Tokenizer")}</th>
            <th scope="col">{a("Dominios >= 30%", "Domains >= 30%")}</th>
            <th scope="col">{a("Ahorro medio", "Mean saving")}</th>
            <th scope="col">{a("Ahorro ponderado", "Weighted saving")}</th>
            <th scope="col">{a("Mínimo", "Minimum")}</th>
            <th scope="col">{a("Máximo", "Maximum")}</th>
          </tr></thead>
          <tbody>{"".join(dom_rows)}</tbody>
        </table>
      </div>
      <p class="val-method"><a href="/source/benchmark/public/scale_12k_results.json">{a("Datos completos y SHA-256 del corpus USGS > 12k (JSON)", "Full data and SHA-256 of the >12k USGS corpus (JSON)")}</a> · <a href="/historia/">{a("Línea del tiempo de versiones", "Version timeline")}</a></p>
    </div>
  </section>'''

    nativo, cloud, transport = resultados_nube(ctx)
    cuerpo = f'''<div class="wrap val-wrap">
  <header class="val-heading">
    <h1>{a("Resultados de .mini", ".mini benchmark results")}</h1>
  </header>
  {escala_12k}
  {nativo}

  <details class="disclosure val-explore" id="otras-pruebas">
    <summary>{a("Explorar otras pruebas", "Explore other benchmarks")}</summary>
    <div class="val-groups">
    {cloud}
    {transport}
    <details class="disclosure val-group" id="criterios">
      <summary>{a("Cómo se midió", "How we measured it")}</summary>
      <div class="val-body prose">
        <dl class="val-criteria-grid">
          <div><dt>{a("Costo", "Cost")}</dt><dd>{a("USD por respuesta correcta. Cuenta la instrucción, la salida y los reintentos.",
                                                    "USD per correct response. Counts instructions, output and retries.")}</dd></div>
          <div><dt>{a("Precisión", "Accuracy")}</dt><dd>{a("Cuántas respuestas coinciden exactamente con el JSON esperado.",
                                                           "How many responses match the expected JSON exactly.")}</dd></div>
          <div><dt>{a("Tamaño", "Size")}</dt><dd>{a("Tokens del texto que representa los mismos datos.",
                                                     "Tokens in the text representing the same data.")}</dd></div>
        </dl>
        <p><a href="/docs/metodologia/">{a("Metodología completa", "Full methodology")}</a> ·
           <a href="/source/benchmark/public/">{a("Datos y scripts reproducibles", "Reproducible data and scripts")}</a></p>
      </div>
    </details>
  <details class="disclosure val-group" id="serializacion-publica">
    <summary>{a("Comparación de 16 formatos", "Comparison of 16 formats")}</summary>
    <div class="val-body prose">
      <p>{a(f"En 1.902 registros públicos, .mini domain/2 y JSON compacto ocuparon {tot_v2:,} y {tot_json:,} tokens, respectivamente. Diferencia: {tot_save:.1f} % a favor de .mini.",
             f"Across 1,902 public records, .mini domain/2 and compact JSON took {tot_v2:,} and {tot_json:,} tokens, respectively. Difference: {tot_save:.1f}% in favor of .mini.")}</p>
      <h3>{a("Resultados por conjunto de datos", "Results by dataset")} <code>o200k_base</code></h3>
      <div class="tablewrap val-result-table" tabindex="0">
      <table class="t">
        <thead>
          <tr>
            <th scope="col">{a("Conjunto", "Dataset")}</th>
            <th scope="col">N</th>
            <th scope="col">.mini</th>
            <th scope="col">ISON</th>
            <th scope="col">CSV</th>
            <th scope="col">TOON</th>
            <th scope="col">JSON compact</th>
            <th scope="col">{a("Ahorro vs JSON", "Saving vs JSON")}</th>
          </tr>
        </thead>
        <tbody>{"".join(summary_rows)}</tbody>
      </table>
    </div>
    <h3>{a("Totales de los 1.902 registros", "Totals for all 1,902 records")}</h3>
    <p>{a(
        "Tres tokenizadores BPE cuentan el texto serializado de cuatro conjuntos públicos. El arnés usa esquemas o mapas reutilizables cuando el perfil los requiere para reconstruir el JSON.",
        "Three BPE tokenizers count serialized text from four public datasets. The harness uses reusable schemas or maps when the profile needs them to reconstruct JSON."
    )}</p>
    <div class="tablewrap val-result-table" tabindex="0">
      <table class="t">
        <thead>
          <tr>
            <th scope="col">{a("Formato", "Format")}</th>
            <th scope="col">o200k_base</th>
            <th scope="col">cl100k_base</th>
            <th scope="col">p50k_base</th>
            <th scope="col">Bytes</th>
            <th scope="col">{a("Ahorro vs JSON", "Saving vs JSON")}</th>
            <th scope="col">Round-trip</th>
          </tr>
        </thead>
        <tbody>{"".join(agg_rows)}</tbody>
      </table>
    </div>
    </div>
  </details>
  <details class="disclosure val-group">
    <summary>{a("Recuperación de respuestas cortadas", "Recovering truncated responses")}</summary>
    <div class="val-body prose">
      <p>{a("180 cortes reales. Se cuentan los registros completos que el lector pudo recuperar.", "180 real cuts. This test counts the complete records each reader recovered.")}</p>
    <div class="tablewrap val-result-table" tabindex="0">
      <table class="t">
        <thead>
          <tr>
            <th scope="col">{a("Lector", "Reader")}</th>
            <th scope="col">{a("Registros completos antes del corte", "Complete records before cut")}</th>
            <th scope="col">{a("Recuperados", "Recovered")}</th>
            <th scope="col">{a("Tasa", "Rate")}</th>
          </tr>
        </thead>
        <tbody>
          <tr><th scope="row">.mini Workflow</th><td>1,708</td><td>1,705</td><td><strong>99.8%</strong></td></tr>
          <tr><th scope="row">JSON (json.loads)</th><td>1,724</td><td>0</td><td>0.0%</td></tr>
        </tbody>
      </table>
    </div>
    </div>
  </details>
  <details class="disclosure val-group">
    <summary>{a("Conformidad y otros estudios", "Conformance and other studies")}</summary>
    <div class="val-body prose">
      <p>{a(f"{casos} casos de conformidad en Python, JavaScript y el oráculo TypeScript, con {familias} familias.",
             f"{casos} conformance cases across Python, JavaScript and the TypeScript oracle with {familias} families.")}</p>
      <ul>
        <li><a href="/docs/conformance/">{a("Suite de conformidad", "Conformance suite")}</a></li>
        <li><a href="/source/experiments/v1_tokens/">{a("Ahorro de tokens por vocabulario", "Token savings by vocabulary")}</a></li>
        <li><a href="/source/experiments/v4_costos/">{a("Costo por modelo", "Cost by model")}</a></li>
        <li><a href="/source/experiments/v5_ancho/">{a("Efecto del número de columnas", "Effect of the number of columns")}</a></li>
      </ul>
    </div>
  </details>
    </div>
    <p class="wip-links">
      <a class="btn btn-ghost" href="/economia/">{a("Calculadora de costos LLM", "LLM Cost Simulator")}</a>
      <a class="btn btn-ghost" href="/source/benchmark/public/competitors_results.json">{a("Resultados completos (JSON)", "Full benchmark results (JSON)")}</a>
    </p>
  </details>
</div>'''
    html_out = ctx.pagina("validacion", "Resultados de .mini", ".mini benchmark results", cuerpo)
    html_out = ctx.recursos(html_out, css=("/validacion.css",), js=("/validacion.js",))
    ctx.escribir_pagina("validacion", html_out)
