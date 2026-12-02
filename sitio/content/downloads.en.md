# Download mini-format 1.3.4

The toolkit includes everything needed to build your own format from a data file or by defining fields in the interactive guide. MIT licensed; no account or private repository access required.

[Download the complete package (.zip)](/downloads/mini-format-1.3.4.zip). It includes the installer and a test with 20 sample tickets.

## First run

<video class="guide-video" controls playsinline preload="none" width="1920" height="1080" poster="/assets/primera-prueba.webp" aria-label="First run of .mini on Windows">
  <source src="/assets/primera-prueba.mp4" type="video/mp4">
  <track kind="subtitles" label="English" srclang="en" src="/assets/primera-prueba.en.vtt" default>
  <track kind="captions" label="Español" srclang="es" src="/assets/primera-prueba.es.vtt">
  <a href="/assets/primera-prueba.mp4">Watch the first-run video</a>
</video>

The video has Spanish narration and English subtitles. On Windows, [install Python](https://www.python.org/downloads/windows/) if needed. Use version 3.9 or later. Extract the ZIP and open PowerShell in the folder that contains `INSTALL.txt`.

<div class="guide-commands">
  <button class="guide-copy" type="button" data-copied="Commands copied" aria-live="polite" hidden>Copy the 3 commands</button>
  <pre><code class="language-powershell">py -m venv .venv
.\.venv\Scripts\python.exe -m pip install --no-index .\mini_format-1.3.4-py3-none-any.whl
.\.venv\Scripts\python.exe .\examples\flujo-soporte\run.py</code></pre>
</div>

When you see `OK: 20 tickets`, open `output/soporte/result.json`. The test replays bundled answers and runs without an AI key.

<details><summary>Other packages and technical reference</summary>

| Download | Contents |
|---|---|
| [Complete toolkit .zip](/downloads/mini-format-1.3.4.zip) | Python package, Node package, integration examples, specifications and guides. |
| [Python .whl](/downloads/mini_format-1.3.4-py3-none-any.whl) | `mini` CLI, base profile and toolkit builder. Python 3.9+. |
| [Node / TypeScript .tgz](/downloads/mini-format-core-1.3.4.tgz) | Base-profile parser, validator, serializer and streaming. Node 22.6+. |
| [14 sample families .zip](/downloads/mini-format-1.3.4-example-families.zip) | Optional contracts and fixtures to study or adapt. Not bundled with Python or Node. |
| [Source code .zip](/downloads/mini-format-1.3.4-source.zip) | Implementations, tests, contracts and reproducible public benchmark. |

</details>

## Install Python

```bash
python -m pip install https://mini-format.pmoluna.com/downloads/mini_format-1.3.4-py3-none-any.whl
mini setup
```

`mini` starts the interactive guide: it accepts JSON, CSV, TSV and XML, or lets you define fields without a file. It creates a folder with `GUIA.md`, examples, prompts, converter and validator. To install offline, run this from the extracted directory:

```bash
python -m pip install --no-index mini_format-1.3.4-py3-none-any.whl
```

### Install by name from the site index

The site publishes a pip-compatible package index ([/simple/](/simple/)). Install by name, without typing the file URL; pip checks the SHA-256 hash while downloading:

```bash
python -m pip install mini-format --index-url https://mini-format.pmoluna.com/simple/
```

In a `requirements.txt`, write `--index-url https://mini-format.pmoluna.com/simple/` on the first line and then `mini-format==1.3.4`. The package has no dependencies, so this index is enough.

## Install Node

Download the `.tgz` or extract it from the toolkit, then run:

```bash
npm install ./mini-format-core-1.3.4.tgz
```

Import the library with `import { Registry, parse } from '@mini-format/core'` (includes SPEC 1.1 backward-compatibility archive; the current LLM output and transport profile is `compact-rows` / `mini-domain/2`). Node `Workflow` bridges via `workflow.mjs`.

## Verify your download

[SHA256SUMS.txt](/downloads/SHA256SUMS.txt) lists hashes for all five packages. The [JSON manifest](/downloads/manifest.json) includes the version, file sizes and SHA-256 hashes.

In PowerShell: `Get-FileHash .\mini-format-1.3.4.zip -Algorithm SHA256`. On Linux: `sha256sum mini-format-1.3.4.zip`. On macOS: `shasum -a 256 mini-format-1.3.4.zip`. Compare the result with the checksum file.

Continue with [Quickstart](/docs/quickstart/) or [Build your toolkit](/docs/build/). To use the optional families, see [how to load them](/docs/forks/).
