"""Compare a compact .mini code table with other 20-ticket reply formats."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import datetime, timezone
from hashlib import sha256
from importlib.metadata import version
from io import StringIO
from itertools import product
import json
from pathlib import Path
import re
from subprocess import TimeoutExpired

import bpp
import tiktoken

from minifmt import domain
from minifmt.workflow import Workflow, WorkflowError
from run_native_schema import ATTEMPTS, Cloud, MODEL, PRICES, compact, summarize


ROOT = Path(__file__).resolve().parents[2]
NAMES = ("categoria", "prioridad", "titulo")
FIELD_CODES = {
    "categoria": dict(zip("afrcinbhp", ("acceso", "facturacion", "rendimiento", "cuenta", "informes",
                                      "notificaciones", "busqueda", "archivos", "aplicacion"))),
    "prioridad": {"a": "alta", "m": "media", "b": "baja"},
}
CODEBOOK = {
    left + right: (category, priority)
    for (left, category), (right, priority) in product(*[book.items() for book in FIELD_CODES.values()])
}
SPECIAL = ('"Error" de acceso', r"Q\A", "Avisos\ny alertas", "  Informe  ", "~", "", "Área 🌐", "?")
FORMATS = ("mini_coded", "mini", "bpp", "json_positional", "json_positional_coded", "csv", "tson_zeno")
TITLES = (
    "Al abrir la aplicación el menú desaparece",
    "Revisar el importe del mes de octubre",
    'Se muestra "pendiente" en la confirmación',
    "Faltan dos respuestas del equipo de archivos",
    "Renovar contraseña sin perder el acceso",
    "Adjuntar el comprobante y avisar a la oficina",
    "Verifica el estado de la cuenta de empresa",
    "El sistema no carga tras elegir la opción nocturna",
)


def fixture(source, case):
    if case < 4:
        records = source
    elif case == 4:
        stress = {2: SPECIAL[0], 6: SPECIAL[1], 7: SPECIAL[2], 11: SPECIAL[3],
                  15: SPECIAL[4], 17: SPECIAL[5], 18: SPECIAL[6]}
        records = [dict(row, titulo=stress.get(index, row["titulo"])) for index, row in enumerate(source)]
    elif case == 5:
        records = source[7:] + source[:7]
    else:
        records = []
        categories = list(FIELD_CODES["categoria"].values())
        priorities = list(FIELD_CODES["prioridad"].values())
        for index in range(len(source)):
            title = (SPECIAL if index % 5 == 0 else TITLES)[(7 * index + case) % len(TITLES)]
            records.append({"id": case * 100 + index, "categoria": categories[(4 * index + case) % len(categories)],
                            "prioridad": priorities[(index // 2 + 2 * case) % len(priorities)], "titulo": title})
    if 9 <= case < 12:
        levels = {"alta": "hoy", "media": "esta semana", "baja": "sin fecha"}
        rules = ("Copia tema a categoria y asunto a titulo. Convierte urgencia en prioridad: "
                 "hoy=alta, esta semana=media, sin fecha=baja.")
    else:
        levels = {priority: priority for priority in FIELD_CODES["prioridad"].values()}
        rules = "Copia tema a categoria, urgencia a prioridad y asunto a titulo."
    prompt = ("Devuelve los tickets en orden. " + rules + " Conserva espacios, signos y caracteres de control. Omite id.\n"
              + "\n".join(compact({"tema": row["categoria"], "urgencia": levels[row["prioridad"]], "asunto": row["titulo"]})
                          for row in records))
    return records, [{"id": row["id"]} for row in records], prompt


def control_header(arm, matrix_prompt):
    if arm == "bpp":
        sample = [{"categoria": "acceso", "prioridad": "media", "titulo": ' A\\B\t" '}]
        example = bpp.dumps(sample).replace("[1]", "[20]", 1).strip()
        return ("Devuelve 20 filas BPP en orden. Conserva las cabeceras. Texto simple sin comillas, "
                "incluyendo el texto final con espacios. Para casos especiales usa cadenas JSON. Ejemplos:\n"
                + example + "\nacceso media Revisar cuenta")
    if arm == "csv":
        return ("CSV sin cabecera. 20 filas: categoria,prioridad,titulo. Comillas CSV según RFC 4180. "
                "Duplica comillas internas. Conserva barras inversas y saltos en texto de forma literal.")
    if arm == "tson_zeno":
        import tson

        examples = [{"categoria": "acceso", "prioridad": "media", "titulo": "Revisar cuenta"},
                    {"categoria": "pago", "prioridad": "alta", "titulo": ' "A"\\B\n '}]
        return ("Responde solo en TSON, empezando con {@categoria,prioridad,titulo#20|. "
                "Separa filas por | y columnas por comas. Cita cadenas especiales con escapes JSON. "
                "Copia el texto literal. Ejemplo de dos filas:\n" + tson.dumps(examples))
    if arm == "json_positional":
        return "JSON compacto de 20 arrays [categoria,prioridad,titulo], solo valores, dentro de un array exterior."
    if arm == "json_positional_coded":
        table = matrix_prompt.split("\n")[1:-2]
        return ("JSON compacto de 20 arrays de valores [código,titulo], dentro de un array exterior. "
                "Cruza categoria (fila) con prioridad (columna) para el código:\n" + "\n".join(table))
    raise ValueError(arm)


def parse_control(reply, arm, known):
    wire = reply.removeprefix("\ufeff").strip("\r\n")
    fence = re.fullmatch(r"\x60{3}(?:bpp|csv|json|text|tson)?[ \t]*\r?\n([\s\S]*?)\r?\n\x60{3}", wire)
    if fence:
        wire = fence[1]
    if arm == "bpp":
        if not wire.startswith("bpp4\n"):
            raise ValueError("BPP requires the bpp4 header")
        rows = bpp.loads(wire)
    elif arm == "tson_zeno":
        import tson

        rows = tson.loads(wire)
    else:
        if arm == "csv":
            tuples = list(csv.reader(StringIO(wire, newline=""), strict=True))
        else:
            tuples = domain._reply_json_array(wire)
        count = 2 if arm == "json_positional_coded" else 3
        if not isinstance(tuples, list) or any(type(row) is not list or len(row) != count for row in tuples):
            raise ValueError(f"Each row requires exactly {count} fields")
        if arm == "json_positional_coded":
            tuples = [(*CODEBOOK[code], title) for code, title in tuples]
        rows = [dict(zip(NAMES, row)) for row in tuples]
    if not isinstance(rows, list) or len(rows) != len(known):
        raise ValueError("Expected exactly 20 rows")
    if any(not isinstance(row, dict) or row.keys() != set(NAMES)
           or any(type(value) is not str for value in row.values()) for row in rows):
        raise ValueError("Rows must contain exactly the three string fields")
    return [{**key, **row} for key, row in zip(known, rows)]


def trial(cloud, bundle, tokenize, source, arm, case):
    expected, known, task = fixture(source, case)
    attempts = []
    flow = Workflow(bundle, lang="es")
    options = {"expected_records": len(expected), "known_rows": known, "last_text_field": "titulo"}
    coded_prompt = flow.rows_prompt("", field_codes=FIELD_CODES, **options)
    if arm == "mini_coded":
        options["field_codes"] = FIELD_CODES

    def ask(prompt):
        answer = cloud.complete(f"tickets-{case}-{arm}-{len(attempts) + 1}", prompt)
        answer["application_input_tokens"] = tokenize(prompt)
        attempts.append(answer)
        return answer["reply"]

    result = {"case": case, "rows": len(expected), "format": arm, "exact": False, "attempts": attempts}
    parsed = None
    try:
        if arm in ("mini_coded", "mini"):
            parsed = flow.run(ask, task, max_repairs=ATTEMPTS - 1, **options)
        else:
            request = control_header(arm, coded_prompt) + "\n\n" + task
            for retry in range(ATTEMPTS):
                wire = ask(request if not retry else request + "\nRevisa el formato y devuelve las 20 filas.")
                try:
                    parsed = parse_control(wire, arm, known)
                    break
                except (ValueError, TypeError, KeyError, bpp.BppError, csv.Error) as error:
                    attempts[-1]["invalid"] = str(error)
    except WorkflowError as error:
        result["invalid"] = error.report.get("diagnostics")
    except (RuntimeError, OSError, TimeoutExpired) as error:
        result["transport_error"] = str(error)

    result["exact"] = parsed == expected
    result["correct_rows"] = sum(a == b for a, b in zip(parsed or [], expected))
    if parsed is not None and not result["exact"]:
        result["first_difference"] = next({"received": a, "expected": b} for a, b in zip(parsed, expected) if a != b)
    return result


def run_trials(cloud, bundle, tokenize, source, arms, cases, workers, name):
    schedule = [(case, arm) for case in cases for arm in arms[case % len(arms):] + arms[:case % len(arms)]]
    results = []
    with ThreadPoolExecutor(max_workers=workers) as pool, (cloud.folder.parent / name).open("w", encoding="utf-8") as log:
        futures = (pool.submit(trial, cloud, bundle, tokenize, source, arm, case) for case, arm in schedule)
        for job in list(futures):
            result = job.result()
            log.write(compact(result) + "\n")
            log.flush()
            results.append(result)
            print(result["case"], result["format"], result["exact"], result.get("transport_error", ""), flush=True)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--arms", nargs="+", choices=FORMATS, default=list(FORMATS[:-1]))
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--cases", type=int, default=12)
    parser.add_argument("--warmup", type=int, default=2)
    parser.add_argument("--workers", type=int, default=3)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    cloud = Cloud(args.out / "cloud")
    source_path = ROOT / "examples/flujo-soporte/expected.json"
    source = json.loads(source_path.read_bytes())
    evidence = [source_path, Path(__file__), *(ROOT / f"src/minifmt/{name}"
                for name in ("domain.py", "workflow.py", "workflow.mjs"))]
    source_sha = {path.relative_to(ROOT).as_posix(): sha256(path.read_bytes()).hexdigest() for path in evidence}
    kit = args.out / "kit"
    domain.build_bundle([source], "tickets", kit, lang="es")
    tokenizer = tiktoken.get_encoding("o200k_base")

    def count(text):
        return len(tokenizer.encode(text))

    run_trials(cloud, kit, count, source, args.arms, range(1000, 1000 + args.warmup), args.workers, "warmup.jsonl")
    trials = run_trials(cloud, kit, count, source, args.arms, range(args.start, args.start + args.cases),
                        args.workers, "trials.jsonl")
    formats = summarize(trials)
    for arm, summary in formats.items():
        group = [row for row in trials if row["format"] == arm]
        summary["application_input_tokens"] = sum(a["application_input_tokens"] for row in group for a in row["attempts"])
        summary["correct_rows"] = sum(row["correct_rows"] for row in group)
        summary["retries"] = sum(max(0, len(row["attempts"]) - 1) for row in group)
        summary["transport_errors"] = sum("transport_error" in row for row in group)
    result = {
        "measured_on": datetime.now(timezone.utc).date().isoformat(),
        "model": MODEL, "price_usd_per_million": PRICES, "bpp": bpp.__version__, "tokenizer": "o200k_base",
        "source_sha256": source_sha,
        "formats": formats, "fields": FIELD_CODES, "warmup_per_format": args.warmup, "trials": trials,
    }
    if "tson_zeno" in args.arms:
        result["tson_zeno"] = version("tson")
    (args.out / "summary.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(formats, indent=2), flush=True)


if __name__ == "__main__":
    main()
