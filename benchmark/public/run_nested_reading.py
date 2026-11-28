"""Cloud reading of matching nested records with the official rival encoders."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from importlib.metadata import version as package_version
import json
from pathlib import Path

from minifmt import transport
from minifmt.tokens import get_tokenizer

from run_cloud_reading import encode_toon
from run_multitable_reading import reference_codec
from run_native_schema import ATTEMPTS, COMMON, Cloud, MODEL, PRICES, compact, object_schema, summarize


DATA = Path(__file__).resolve().with_name("data")
ORDER = ("mini_affixed", "bpp", "tson_zeno", "ldf", "toon", "json_compact")
HINTS = {
    "mini_affixed": "En .mini, las columnas de la cabecera siguen el orden de los valores separados por tabuladores. a.b es un campo anidado. a[b,c] contiene filas con los campos b,c en orden. Una columna con = tiene un valor común. Una celda vacía indica un campo ausente.",
    "ldf": "En LDF, la cabecera @ indica el orden de las columnas. Una tabla hija enlaza con la primera columna del padre y :t da su número de filas. Una columna x:[a,b] guarda filas con campos a,b en orden. Una celda vacía indica un campo ausente.",
    "tson_zeno": "En TSON, @ declara los campos en orden. Después de #, el número cuenta las filas separadas por |. Los campos anidados se leen en el orden declarado entre paréntesis.",
    "toon": "En TOON, [n] indica la cantidad de filas. En una tabla, las columnas se ordenan como en la cabecera entre llaves.",
    "bpp": "En BPP, nombre[n] indica la cantidad de filas. Las columnas siguen los nombres entre llaves. &n define un texto y *n recupera ese texto.",
    "json_compact": "",
}
TABLE = {"products": "products", "earthquakes": "features", "users": "users"}
CASES = {
    "piloto": (("products", 25, 18), ("earthquakes", 233, 21), ("users", 83, 20)),
    "confirmacion": (("products", 68, 28), ("earthquakes", 532, 37), ("users", 132, 34),
                    ("products", 114, 32), ("earthquakes", 718, 41), ("users", 11, 31)),
    "repeticion": (("products", 1, 22), ("earthquakes", 782, 34), ("users", 46, 30),
                   ("products", 151, 38), ("earthquakes", 324, 42), ("users", 169, 37)),
}
STRING = {"type": "string"}
NUMBER = {"type": "number"}
NULL_NUMBER = {"type": ["number", "null"]}
INTEGER = {"type": "integer"}
SCHEMAS = {
    "products": object_schema({"titulo": STRING, "alto": NUMBER, "puntuacion": INTEGER, "comentario": STRING}),
    "earthquakes": object_schema({"lugar": STRING, "magnitud": NULL_NUMBER, "profundidad": NUMBER, "sistema": STRING}),
    "users": object_schema({"nombre": STRING, "ciudad": STRING, "departamento": STRING, "latitud": NUMBER}),
}
USERS_FIELDS = ("id", "firstName", "lastName", "age", "hair", "address", "company", "role")
AFFIX_HINT = ' En campo^["inicio","fin"], lee el valor como inicio + celda + fin.'
LINKS = {"products": ("thumbnail", "miniatura"), "earthquakes": ("properties.url", "enlace")}


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def codec_wires(doc, arms, count, ldf_parser, toon_wire):
    wires = {}
    if "mini_affixed" in arms:
        wire = transport.dumps(doc, nested_tables=True, count=count)
        assert wire.startswith("++++") and canonical(transport.loads(wire)) == canonical(doc)
        wires["mini_affixed"] = wire
    if "tson_zeno" in arms:
        import tson

        wires["tson_zeno"] = tson.dumps(doc)
        if canonical(tson.loads(wires["tson_zeno"])) != canonical(doc):
            raise ValueError("The official TSON decoder changed the document")
    if "bpp" in arms:
        import bpp

        choices = [bpp.dumps(doc, refs=refs) for refs in (False, True)]
        wires["bpp"] = min(choices, key=count)
        assert canonical(bpp.loads(wires["bpp"])) == canonical(doc)
    if "ldf" in arms:
        wires["ldf"] = min((reference_codec(ldf_parser, compact(doc), option) for option in ("regular", "hoist")), key=count)
    if toon_wire is not None:
        wires["toon"] = toon_wire
    if "json_compact" in arms:
        wires["json_compact"] = compact(doc)
    assert set(wires) == set(arms)
    return wires


def sample(source, name, start, size):
    key = TABLE[name]
    rows = source[name][key][start:start + size]
    if name == "users":
        rows = [{field: row[field] for field in USERS_FIELDS} for row in rows]
    assert len(rows) == size
    return {"fuente": name, key: rows}


def task(name, target, number):
    instruction = f"Localiza el registro cuyo id es exactamente {target['id']}. "
    if name == "products":
        index = number % len(target["reviews"])
        review = target["reviews"][index]
        ordinal = ("primera", "segunda", "tercera")[index]
        instruction += (f"Devuelve titulo de title y alto de dimensions.height. Usa la {ordinal} entrada de reviews "
                        f"(índice {index}, empieza en 0). Copia rating en puntuacion y comment completo en comentario.")
        return instruction, {"titulo": target["title"], "alto": target["dimensions"]["height"],
                             "puntuacion": review["rating"], "comentario": review["comment"]}
    if name == "earthquakes":
        prop = target["properties"]
        instruction += ("Devuelve lugar de properties.place, magnitud de properties.mag y sistema de properties.net. "
                        "Devuelve profundidad con el tercer número de geometry.coordinates. Copia valores exactos.")
        return instruction, {"lugar": prop["place"], "magnitud": prop["mag"], "profundidad": target["geometry"]["coordinates"][2],
                             "sistema": prop["net"]}
    instruction += ("Copia nombre de firstName, ciudad de address.city, departamento de company.department "
                    "y latitud de address.coordinates.lat. Usa address del usuario para ciudad y latitud.")
    return instruction, {"nombre": target["firstName"], "ciudad": target["address"]["city"],
                         "departamento": target["company"]["department"], "latitud": target["address"]["coordinates"]["lat"]}


def trial(case, question, name, doc, fmt, wire, context, cloud, count):
    rows = doc[TABLE[name]]
    target = rows[len(rows) * (2 * question + 1) // 6]
    prompt, expected = task(name, target, question)
    schema = SCHEMAS[name]
    if question == 1 and name in LINKS:
        path, key = LINKS[name]
        value = target
        for field in path.split("."):
            value = value[field]
        prompt += f" Copia {path} completo en {key}."
        expected[key] = value
        schema = object_schema({**schema["properties"], key: STRING})
    attempts = []
    exact = False
    for retry in range(ATTEMPTS):
        correction = "\nComprueba el id exacto, las rutas y la posición de la reseña o coordenada solicitada." if retry else ""
        answer = cloud.complete(f"{question}-{fmt}-{retry + 1}", prompt + correction, schema)
        attempts.append(answer)
        try:
            exact = json.loads(answer["reply"]) == expected
        except ValueError:
            pass
        if exact:
            break
    return {"case": case, "question": question, "dataset": name, "format": fmt, "rows": len(rows),
            "exact": exact, "expected": expected, "payload_tokens": count(wire),
            "prompt_tokens": count(context + prompt), "attempts": attempts}


def aggregate(rows):
    formats = summarize(rows)
    for fmt, result in formats.items():
        for key in ("payload_tokens", "prompt_tokens"):
            result[key] = sum(row[key] for row in rows if row["format"] == fmt)
    return formats


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--cohort", choices=CASES, default="confirmacion")
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--ldf-parser", type=Path)
    cli.add_argument("--toon-module", type=Path)
    cli.add_argument("--full-documents", action="store_true", help="only count tokens of the complete public snapshots")
    cli.add_argument("--questions", type=int, choices=range(1, 4), default=3)
    cli.add_argument("--arms", choices=ORDER, nargs="+", default=ORDER)
    args = cli.parse_args()
    arms = tuple(dict.fromkeys(args.arms))
    for name, flag, value in (("toon", "--toon-module", args.toon_module), ("ldf", "--ldf-parser", args.ldf_parser)):
        if name in arms and value is None:
            cli.error(f"{flag} is required for {name}")
    tokenizer = get_tokenizer("o200k_base")
    if tokenizer.backend != "tiktoken":
        cli.error("the benchmark requires tiktoken")
    count = tokenizer.count
    out = args.out
    out.mkdir(parents=True)
    source = {name: json.loads((DATA / f"{name}.json").read_bytes()) for name in TABLE}
    cases = CASES[args.cohort]
    docs = list(source.values()) if args.full_documents else [sample(source, *case) for case in cases]
    toon, toon_version = encode_toon(docs, args.toon_module) if "toon" in arms else ([None] * len(docs), None)
    versions = {arm: package_version(distribution) for arm, distribution in (("bpp", "bpp-format"), ("tson_zeno", "tson"))
                if arm in arms}
    if toon_version:
        versions["toon"] = toon_version
    if "ldf" in arms:
        versions["ldf"] = "0.6.0"
    if args.full_documents:
        totals = {name: {key: count(wire) for key, wire in codec_wires(doc, arms, count, args.ldf_parser, toon_wire).items()}
                  for (name, doc), toon_wire in zip(source.items(), toon)}
        report = {"tokenizer": "o200k_base", "format_versions": versions, "datasets": totals}
        (out / "summary.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(report), flush=True)
        return

    def run_case(entry):
        index, (doc, toon_wire) = entry
        name, start, size = cases[index]
        case = f"{name}-{start}-{size}"
        wires = codec_wires(doc, arms, count, args.ldf_parser, toon_wire)
        clouds = {fmt: Cloud(out / case / fmt) for fmt in arms}
        prefixes = {}
        for fmt in arms:
            label = ".mini" if fmt == "mini_affixed" else fmt
            hint = HINTS[fmt]
            if fmt == "mini_affixed" and "^[" in wires[fmt].split("\n", 2)[1]:
                hint += AFFIX_HINT
            prefixes[fmt] = f"Documento {label}:\n" + (hint + "\n" if hint else "") + wires[fmt] + "\n\n"
            (clouds[fmt].folder / "instructions.txt").write_text(COMMON + "\n\n" + prefixes[fmt], encoding="utf-8")
        rows = []
        for question in range(args.questions):
            shift = (index + question) % len(arms)
            for fmt in arms[shift:] + arms[:shift]:
                rows.append(trial(case, question, name, doc, fmt, wires[fmt], prefixes[fmt], clouds[fmt], count))
        return rows

    trials = []
    with (out / "trials.jsonl").open("w", encoding="utf-8") as ledger, ThreadPoolExecutor(3) as pool:
        for rows in pool.map(run_case, enumerate(zip(docs, toon))):
            for row in rows:
                print(row["case"], row["question"], row["format"], row["exact"], len(row["attempts"]), flush=True)
                ledger.write(compact(row) + "\n")
            ledger.flush()
            trials.extend(rows)
    summary = {"model": MODEL, "prices": PRICES, "cases": cases, "format_versions": versions, "formats": aggregate(trials),
               "by_dataset": {name: aggregate([row for row in trials if row["dataset"] == name]) for name in TABLE}}
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary["formats"]), flush=True)


if __name__ == "__main__":
    main()
