# Descargar mini-format 1.3.4

El toolkit incluye todo lo necesario para crear un formato propio desde un archivo de datos o definiendo campos en el asistente. Licencia MIT; sin cuenta ni conexión a un repositorio privado.

[Descarga el paquete completo (.zip)](/downloads/mini-format-1.3.4.zip). Incluye el instalador y una prueba con 20 tickets de muestra.

## Primera prueba

<video class="guide-video" controls playsinline preload="none" width="1920" height="1080" poster="/assets/primera-prueba.webp" aria-label="Primera prueba de .mini en Windows">
  <source src="/assets/primera-prueba.mp4" type="video/mp4">
  <track kind="captions" label="Español" srclang="es" src="/assets/primera-prueba.es.vtt">
  <track kind="subtitles" label="English" srclang="en" src="/assets/primera-prueba.en.vtt">
  <a href="/assets/primera-prueba.mp4">Ver el video de la primera prueba</a>
</video>

En Windows, [instala Python](https://www.python.org/downloads/windows/) si aún no lo tienes. Necesitas la versión 3.9 o posterior. Extrae el ZIP y abre PowerShell en la carpeta que contiene `INSTALL.txt`.

<div class="guide-commands">
  <button class="guide-copy" type="button" data-copied="Comandos copiados" aria-live="polite" hidden>Copiar los 3 comandos</button>
  <pre><code class="language-powershell">py -m venv .venv
.\.venv\Scripts\python.exe -m pip install --no-index .\mini_format-1.3.4-py3-none-any.whl
.\.venv\Scripts\python.exe .\examples\flujo-soporte\run.py</code></pre>
</div>

Si ves `OK: 20 tickets`, abre `output/soporte/result.json`. La prueba usa respuestas incluidas en el paquete y funciona sin clave de IA.

<details><summary>Otros paquetes y referencia técnica</summary>

| Descarga | Contenido |
|---|---|
| [Toolkit completo .zip](/downloads/mini-format-1.3.4.zip) | Paquete Python, paquete Node, ejemplos de integración, especificaciones y guías. |
| [Python .whl](/downloads/mini_format-1.3.4-py3-none-any.whl) | CLI `mini`, perfil base y constructor de toolkits. Python 3.9+. |
| [Node / TypeScript .tgz](/downloads/mini-format-core-1.3.4.tgz) | Parser, validador, serializador y streaming del perfil base. Node 22.6+. |
| [14 familias de muestra .zip](/downloads/mini-format-1.3.4-example-families.zip) | Opcionales: contratos y fixtures para estudiar o adaptar. No van en los paquetes Python y Node. |
| [Código fuente .zip](/downloads/mini-format-1.3.4-source.zip) | Implementaciones, pruebas, contratos y benchmark público reproducible. |

</details>

## Instalar Python

```bash
python -m pip install https://mini-format.pmoluna.com/downloads/mini_format-1.3.4-py3-none-any.whl
mini setup
```

`mini setup` abre el asistente: acepta JSON, CSV, TSV y XML, o te deja definir campos sin archivo. Genera una carpeta con `GUIA.md`, ejemplos, prompt, conversor y validador. Para instalar sin conexión, desde la carpeta extraída:

```bash
python -m pip install --no-index mini_format-1.3.4-py3-none-any.whl
```

### Instalar por nombre desde el índice del sitio

El sitio publica un índice de paquetes compatible con pip ([/simple/](/simple/)). Instala por nombre, sin escribir la URL del archivo, y pip comprueba la huella SHA-256 al descargar:

```bash
python -m pip install mini-format --index-url https://mini-format.pmoluna.com/simple/
```

En un `requirements.txt`, la primera línea `--index-url https://mini-format.pmoluna.com/simple/` y después `mini-format==1.3.4`. El paquete no tiene dependencias, así que basta con este índice.

## Instalar Node

Descarga el `.tgz` o extráelo del toolkit y ejecuta:

```bash
npm install ./mini-format-core-1.3.4.tgz
```

Importa la biblioteca con `import { Registry, parse } from '@mini-format/core'` (soporte de archivo SPEC 1.1; el perfil vigente de salida LLM y transporte es `compact-rows` / `mini-domain/2`). El flujo de dominio de Node (`Workflow`) se conecta mediante `workflow.mjs`.

## Verificar la descarga

[SHA256SUMS.txt](/downloads/SHA256SUMS.txt) contiene las huellas de los cinco paquetes. El [manifiesto JSON](/downloads/manifest.json) incluye versión, tamaño y SHA-256.

En PowerShell: `Get-FileHash .\mini-format-1.3.4.zip -Algorithm SHA256`. En Linux: `sha256sum mini-format-1.3.4.zip`. En macOS: `shasum -a 256 mini-format-1.3.4.zip`. Compara el resultado con el archivo de huellas.

Continúa con [Inicio rápido](/docs/quickstart/) o consulta [Crear tu toolkit](/docs/build/). Si quieres probar las familias opcionales, lee [cómo cargarlas](/docs/forks/).
