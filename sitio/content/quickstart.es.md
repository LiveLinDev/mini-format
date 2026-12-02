# De tu JSON a un flujo con .mini

Una empresa recibe quejas y consultas. Su aplicación pide a la IA que interprete cada mensaje y cree un **ticket**: un objeto con asunto, categoría y prioridad. Necesita recibir esos objetos en **JSON** para guardarlos y asignarlos.

`.mini` cambia cómo escribe la IA esos datos. Un **contrato** declara los campos, su orden y sus tipos. Un **prompt** es el texto de instrucciones que enseña ese formato a la IA. El **workflow** es el código que valida su respuesta, usa Repair y devuelve el mismo JSON para la aplicación.

[Mira primero el caso de 20 tickets](/flujo/). Puedes repetirlo sin API key y ver qué se validó y reparó.

## 1. Instala y abre el asistente

[Descarga el paquete](/downloads/mini-format-1.3.4.zip) y extráelo. Desde esa carpeta:

```sh
python -m pip install --no-index mini_format-1.3.4-py3-none-any.whl
mini setup
```

El asistente pregunta primero **español o inglés**. Después puedes elegir un JSON que tu IA ya haya generado, definir tus campos o usar el ejemplo de tickets. Tu muestra debe incluir los campos y tipos que espera la aplicación; añade muestras si tienes campos opcionales o estructuras diferentes.

Elige un nombre y una carpeta nueva, por ejemplo `.mini`. El contrato define los campos y tipos; el prompt indica a la IA cómo devolverlos. No necesitas escribir ninguno a mano.

## 2. Prueba antes de integrar

Abre `.mini/try-prompt.md` y copia su **contenido** a tu IA. Ya incluye el formato en el idioma elegido y pide 20 registros ficticios del mismo caso. Una ruta sola no enseña las instrucciones a la IA.

Guarda la respuesta como `response.mini`. Compruébala:

```sh
python .mini/validator.py response.mini
```

Puede salir bien a la primera. Si hay errores, Repair elimina envoltorios Markdown, BOM y saltos de línea de Windows. Para un tipo incorrecto o datos ausentes, hay que pedir una corrección a la IA.

```sh
python .mini/repair.py response.mini --out corrected.mini
```

Si Repair informa de errores pendientes, revisa sus diagnósticos: no ha producido una respuesta utilizable. [El ejemplo completo](/flujo/) muestra cómo el flujo pide a la IA sólo la línea incorrecta y comprueba otra vez el resultado.

## 3. Conecta el flujo de tu aplicación

En `mini setup` tienes tres opciones: **Todavía no tengo un flujo**, **Elegir mi archivo** o **Buscar en mi proyecto**. Elige el archivo donde tu código llama a la IA. Setup prepara las instrucciones de integración y, para Python compatible, te ofrece revisar o aplicar el cambio con una copia del original.

Si todavía no tienes ese código, conserva el kit. El comando para retomarlo queda en `README.md` y `GUIA.md`. Cuando tengas el archivo, sustituye su ruta en:

```sh
mini integrate ruta/a/tu/app.py --bundle .mini --lang es
```

Localiza la llamada que pide JSON. Prepara `integration/INTEGRATE.md` con las rutas del contrato y del prompt y, si el código es compatible, un diff. Para aplicar uno de los patrones Python compatibles, añade `--apply`; conserva una copia del archivo original. Son compatibles el SDK de OpenAI (`chat.completions.create` seguido de `json.loads`) y una llamada `requests.post` o `httpx.post` a un endpoint de chat que pide `response_format` JSON, como la API de DeepSeek. En ese caso solo cambia la llamada: la aplicación conserva su URL, cabeceras, manejo de errores y lectura del JSON. Si la respuesta se corta por el límite de tokens, se conservan los registros completos y solo se piden los que faltan.

Para otros SDK, código asíncrono o lenguajes, entrega la guía a tu IA de código. Debe leer el prompt generado, cambiar el formato de salida de la llamada y conectar el callback a `Workflow.run`. Si tu API fuerza respuestas JSON, desactiva ese modo para recibir .mini.

**El recorrido completo:** tu tarea → IA → .mini → validar → Repair → corrección de IA si hace falta → volver a validar → JSON. La aplicación recibe datos sólo si la respuesta entera es válida. Puedes exigir el número de registros esperado para bloquear lotes incompletos.

[Ver código de integración](/docs/build/).

## 4. Repite una ejecución completa

Desde la carpeta del paquete:

```sh
python examples/flujo-soporte/run.py
```

Hay 20 mensajes, una respuesta .mini guardada y una corrección de una línea. El flujo real entrega `output/soporte/result.json` y guarda `history.json`. Las respuestas son ilustrativas, escritas por Muse; los fallos se introdujeron para enseñar Repair, no para medir la fiabilidad de una IA.

Para el formulario local con modo grabado y modo IA real:

```sh
python examples/flujo-soporte/run.py --serve
```

Abre la dirección que imprime. El formulario pide API key y modelo sólo al elegir una IA real. La clave se usa en memoria y no va al historial. Las llamadas reales y las correcciones tienen coste. Puedes conservar tu proveedor al integrar tu propia función.

## ¿Ya describes tus datos con JSON Schema o Pydantic?

No necesitas reunir muestras: el contrato se genera desde el esquema que ya usa tu sistema.

```sh
mini from-schema ticket.schema.json -p tk --out contract.json
mini prompt --contract contract.json --lang es
```

Con un modelo Pydantic: `mini from-schema -p tk --pydantic app.modelos:Ticket --out contract.json`. En tu aplicación, la instrucción se genera desde el contrato y la respuesta se valida y se repara antes de entregar el JSON:

```python
from minifmt import Contract, spec_block, parse
from minifmt.ai import repair_request, merge_repair

contrato = Contract.load("contract.json")
sistema = spec_block(contrato, "es")                  # mensaje de sistema de tu llamada a la IA
texto = llamar_a_tu_ia(sistema, tarea)                # tu proveedor, sin cambios
doc = parse(texto, contrato, strict=False)            # registros válidos + errores con su línea
if doc.errors:
    pedido = repair_request(texto, contrato, "es")    # solo las líneas inválidas
    arreglo = merge_repair(texto, llamar_a_tu_ia(pedido.system, pedido.user), contrato, pedido)
    doc = arreglo.document
tickets = doc.to_canonical()["records"]               # el JSON que espera tu aplicación
```

## ¿Y el ahorro?

Los **tokens** son fragmentos de texto que la API cuenta para cobrar. Con el mismo modelo y tarifa, menos tokens en la respuesta significa menos coste de salida. El coste total también suma las instrucciones que envías y las correcciones.

El resultado de estos 20 tickets usa 443 tokens JSON, 304 TOON y **182 tokens `.mini` (`compact-rows`, −58,9 %)** con `o200k_base`. El prompt compacto `.mini` tiene apenas **70 tokens**; los reintentos se cuentan aparte. En volumen real (`12 500` sismos USGS), `.mini` (`domain/2`) promedia `115,6` tokens/evento frente a `252,1` de JSON compacto y `170,7` de CSV + esquema. [Explorar validación a escala](/validacion/) y [Evolución](/historia/).

<details><summary>Ya conozco .mini: alternativas por comando y referencias</summary>

`mini build muestra.json --prefix ticket --out .mini --lang es` crea el mismo toolkit sin asistente. Puedes pasar varias muestras. Si ya tienes un JSON Schema, consulta `mini from-schema --help` y el [perfil `domain/2` y `compact-rows`](/docs/profile/).

Las [14 familias de muestra históricas (SPEC 1.1)](/docs/forks/) son opcionales. El [playground](/playground/) sirve para practicar el formato actual (`compact-rows`). El toolkit generado usa Python; [Node/TypeScript](/docs/typescript/) y [la evolución del formato](/historia/) documentan el paso desde SPEC 1.1 hasta `domain/2`.

</details>
