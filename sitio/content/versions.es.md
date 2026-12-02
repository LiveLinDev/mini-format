# Versiones y compatibilidad

mini-format **1.3.4** emplea actualmente el perfil **`mini-domain/2`** y la notación **`compact-rows`** (sin cabecera ni tuberías `|`), validados con **12 500 eventos reales del USGS** y **14/14 dominios** en los tres tokenizadores. Para reproducción histórica conserva también el archivo congelado `SPEC 1.1` / `SPEC 1.0` en el núcleo ([Evolución](/historia/)).

## compact-rows y mini-domain/2 (vigente)

En salidas generadas por LLM, **`compact-rows`** coloca una fila por línea separada por un espacio y deja la columna de texto libre al final para evitar comillas y escapes. En transporte y documentos completos o anidados, **`mini-domain/2`** aplica factorización constante (`d=`), diccionarios locales (`e=`), prefijos comunes (`p=`), codificación delta (`dt=`) y selector de delimitador adaptado a BPE (`s=sp`).

## Diagnósticos de dominio (`D_*`)

Los errores del contrato exponen código estable `D_*` (`D_ARITY`, `D_TYPE`, `D_ENUM`, `D_RANGE`, `D_UNIQUE`, `D_ESCAPE`, `D_EXPECTED_COUNT`), línea y ruta JSON. Esto permite conservar las filas válidas y dirigir la reparación solo a la línea rechazada.

## Archivo histórico SPEC 1.1 / 1.0

Las bibliotecas base conservan compatibilidad retroactiva con documentos `SPEC 1.1` / `SPEC 1.0` (cabecera `prefijo|n=` y delimitador `|`, códigos `E01–E21`) para reproducir las corridas archivadas de 2026. Puedes ver la comparativa completa en la [línea del tiempo](/historia/).

## Distribución

[Toolkit ZIP](/downloads/mini-format-1.3.4.zip), [wheel Python](/downloads/mini_format-1.3.4-py3-none-any.whl), [paquete TypeScript](/downloads/mini-format-core-1.3.4.tgz) y [código fuente](/downloads/mini-format-1.3.4-source.zip). Estas descargas no requieren una cuenta ni acceso a un repositorio privado.
