# Versions and compatibility

mini-format **1.3.4** currently uses the **`mini-domain/2`** profile and **`compact-rows`** notation (no mandatory header or `|` pipe delimiter), validated on **12,500 real USGS events** and **14/14 domains** across all three tokenizers. For historical reproducibility, the core also retains the frozen `SPEC 1.1` / `SPEC 1.0` archive ([Timeline](/historia/)).

## compact-rows and mini-domain/2 (current)

For LLM outputs, **`compact-rows`** writes one space-separated row per line with a trailing free-text column to avoid quotes and escapes. For nested payloads and bulk transport, **`mini-domain/2`** adapts to BPE tokenization with constant column factoring (`d=`), local dictionaries (`e=`), common prefix factoring (`p=`), integer delta (`dt=`) and delimiter selection (`s=sp`).

## Domain diagnostics (`D_*`)

Contract validation emits stable `D_*` codes (`D_ARITY`, `D_TYPE`, `D_ENUM`, `D_RANGE`, `D_UNIQUE`, `D_ESCAPE`, `D_EXPECTED_COUNT`), physical line numbers and JSON paths, allowing applications to keep valid rows and retry only failing lines.

## Historical SPEC 1.1 / 1.0 archive

The base packages retain backward compatibility with archived `SPEC 1.1` / `SPEC 1.0` pipe-delimited documents (`prefix|n=` header and `E01–E21` codes) to reproduce 2026 baseline runs. See the side-by-side comparison on the [Timeline page](/historia/).

## Distribution

[Toolkit ZIP](/downloads/mini-format-1.3.4.zip), [Python wheel](/downloads/mini_format-1.3.4-py3-none-any.whl), [TypeScript package](/downloads/mini-format-core-1.3.4.tgz) and [source code](/downloads/mini-format-1.3.4-source.zip). Downloads require neither an account nor access to a private repository.
