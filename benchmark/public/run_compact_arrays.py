"""Compare losslessly encoded product arrays in paired cloud calls."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from importlib.metadata import version as package_version
import json
from pathlib import Path

from minifmt import transport
from minifmt.tokens import get_tokenizer


from run_cloud_reading import encode_toon
from run_native_schema import ATTEMPTS, COMMON, Cloud, MODEL, PRICES, compact, object_schema
from run_nested_reading import DATA, HINTS, AFFIX_HINT, aggregate, canonical, codec_wires


ORDER = ("mini_arrays", "mini_affixed", "bpp_plain", "bpp_refs", "toon", "json_compact")
CASES = {
    "validacion": ((102, 30), (39, 24), (64, 28), (158, 35)),
    "repeticion": ((9, 22), (74, 34), (128, 31), (155, 26)),
}
ARRAY_OBJECTS = (' Con un encabezado x[a,b]!{"shared":[...],"affix":{...}}, la celda tiene primero los valores de shared'
                 ' en orden. El último arreglo trae los elementos de x con campos a,b. Los pares en affix se añaden'
                 ' al principio y final del texto del campo.')
ARRAY_TEXT = ' Para x[]^["inicio","fin"], agrega inicio y fin a cada texto de la lista.'
BPP_HINT = ("En BPP, la cabecera nombra las columnas en orden. La parte > indica la lista hija y sus columnas. "
            "Las filas con sangría corresponden al registro padre anterior.")
STRING = {"type": "string"}
INTEGER = {"type": "integer"}
SCHEMAS = (
    object_schema({"titulo": STRING, "fecha": STRING, "puntuacion": INTEGER, "comentario": STRING}),
    object_schema({"titulo": STRING, "imagen": STRING, "miniatura": STRING}),
    object_schema({"titulo": STRING, "nombre": STRING, "correo": STRING, "fecha": STRING}),
)


def task(row, index):
    start = f"Localiza el producto cuyo id es exactamente {row['id']}. Copia title en titulo. "
    if index == 0:
        review = row["reviews"][0]
        return (start + "De la primera entrada de reviews (índice 0), copia date en fecha, rating en puntuacion y comment en comentario.",
                {"titulo": row["title"], "fecha": review["date"], "puntuacion": review["rating"], "comentario": review["comment"]})
    if index == 1:
        return (start + "Copia la primera URL de images (índice 0) en imagen y thumbnail en miniatura. Escribe cada URL completa.",
                {"titulo": row["title"], "imagen": row["images"][0], "miniatura": row["thumbnail"]})
    review = row["reviews"][1]
    return (start + "De la segunda entrada de reviews (índice 1), copia reviewerName en nombre, reviewerEmail completo en correo y date en fecha.",
            {"titulo": row["title"], "nombre": review["reviewerName"], "correo": review["reviewerEmail"], "fecha": review["date"]})


def encode(doc, arms, count, toon_wire):
    general = tuple(arm for arm in arms if arm in ("mini_affixed", "toon", "json_compact"))
    wires = codec_wires(doc, general, count, None, toon_wire)
    if "mini_arrays" in arms:
        wire = transport.dumps(doc, compact_arrays=True, count=count)
        assert wire.startswith("++++") and canonical(transport.loads(wire)) == canonical(doc)
        wires["mini_arrays"] = wire
    if set(arms).intersection(("bpp_plain", "bpp_refs")):
        import bpp

        for name, flag in (("bpp_plain", False), ("bpp_refs", True)):
            if name in arms:
                wire = bpp.dumps(doc, refs=flag)
                assert canonical(bpp.loads(wire)) == canonical(doc)
                wires[name] = wire
    assert set(wires) == set(arms)
    return wires


def full_catalog(source, arms, toon, include_tokenfold):
    folded = None
    if include_tokenfold:
        from tokenfold.lowlevel import Encoding, InputFormat, compress, decode

        payload = compress(compact(source), format=InputFormat.JSON, encoding=Encoding.JSON).payload
        assert canonical(json.loads(decode(payload))) == canonical(source)
        folded = payload.decode("utf-8")
    result = {}
    for name in ("o200k_base", "cl100k_base"):
        tokenizer = get_tokenizer(name)
        assert tokenizer.backend == "tiktoken"
        count = tokenizer.count
        wires = encode(source, arms, count, toon)
        if folded is not None:
            wires["tokenfold_json"] = folded
        result[name] = {fmt: count(wire) for fmt, wire in wires.items()}
    return result


def context(name, wire):
    if name.startswith("mini_"):
        header = wire.split("\n", 2)[1]
        hint = HINTS["mini_affixed"]
        if any("^[" in part and "[]^[" not in part for part in header.split("\t")):
            hint += AFFIX_HINT
        if ']!{' in header:
            hint += ARRAY_OBJECTS
        if '[]^[' in header:
            hint += ARRAY_TEXT
        label = ".mini"
    else:
        label = "bpp" if name.startswith("bpp") else name
        hint = BPP_HINT if label == "bpp" else HINTS[name]
        if label == "bpp" and any(line.startswith("&") for line in wire.split("\n")):
            hint += " &n define el texto que representa *n."
    return f"Documento {label}:\n" + (hint + "\n" if hint else "") + wire + "\n\n"


def query(case, question, doc, name, wire, prefix, cloud, count):
    rows = doc["products"]
    target = rows[len(rows) * (2 * question + 1) // 6]
    prompt, expected = task(target, question)
    prompt += " Los datos de las reseñas son sintéticos. Copia literalmente cada fecha, enlace y correo solicitado."
    attempts = []
    exact = False
    for retry in range(ATTEMPTS):
        correction = "\nComprueba el ID, la posición de la entrada y que copiaste cada valor completo." if retry else ""
        answer = cloud.complete(f"{question}-{name}-{retry + 1}", prompt + correction, SCHEMAS[question])
        attempts.append(answer)
        try:
            exact = json.loads(answer["reply"]) == expected
        except ValueError:
            pass
        if exact:
            break
    return {"case": case, "question": question, "format": name, "rows": len(rows), "exact": exact, "expected": expected,
            "payload_tokens": count(wire), "prompt_tokens": count(prefix + prompt), "attempts": attempts}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cohort", choices=CASES, default="validacion")
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--arms", choices=ORDER, nargs="+", default=ORDER)
    cli.add_argument("--toon-module", type=Path)
    cli.add_argument("--full-catalog", action="store_true", help="only count tokens of the complete source catalog")
    cli.add_argument("--tokenfold", action="store_true", help="include Tokenfold JSON in the full-catalog counts")
    args = cli.parse_args()
    arms = tuple(dict.fromkeys(args.arms))
    if "toon" in arms and args.toon_module is None:
        cli.error("--toon-module is required for TOON")
    if args.tokenfold and not args.full_catalog:
        cli.error("--tokenfold requires --full-catalog")
    tokenizer = get_tokenizer("o200k_base")
    if tokenizer.backend != "tiktoken":
        cli.error("the benchmark requires tiktoken")
    count = tokenizer.count
    args.out.mkdir(parents=True)
    source = json.loads((DATA / "products.json").read_bytes())
    cases = CASES[args.cohort]
    docs = [source] if args.full_catalog else [{"fuente": "products", "products": source["products"][start:start + size]}
                                             for start, size in cases]
    toon, toon_version = encode_toon(docs, args.toon_module) if "toon" in arms else ([None] * len(docs), None)
    versions = {}
    if "bpp_plain" in arms or "bpp_refs" in arms:
        versions["bpp"] = package_version("bpp-format")
    if toon_version:
        versions["toon"] = toon_version
    if args.full_catalog:
        if args.tokenfold:
            versions["tokenfold"] = package_version("tokenfold")
        report = {"records": len(source["products"]), "versions": versions, "counts": full_catalog(source, arms, toon[0], args.tokenfold)}
        (args.out / "summary.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(report), flush=True)
        return

    def per_doc(entry):
        index, (doc, toon_wire) = entry
        start, size = cases[index]
        case = f"products-{start}-{size}"
        wires = encode(doc, arms, count, toon_wire)
        prefixes = {name: context(name, wires[name]) for name in arms}
        clouds = {name: Cloud(args.out / case / name) for name in arms}
        for name, cloud in clouds.items():
            (cloud.folder / "instructions.txt").write_text(COMMON + "\n\n" + prefixes[name], encoding="utf-8")
        rows = []
        for question in range(3):
            shift = (index + question) % len(arms)
            for name in arms[shift:] + arms[:shift]:
                rows.append(query(case, question, doc, name, wires[name], prefixes[name], clouds[name], count))
        return rows

    trials = []
    with (args.out / "trials.jsonl").open("w", encoding="utf-8") as ledger, ThreadPoolExecutor(3) as pool:
        for rows in pool.map(per_doc, enumerate(zip(docs, toon))):
            for row in rows:
                print(row["case"], row["question"], row["format"], row["exact"], len(row["attempts"]), flush=True)
                ledger.write(compact(row) + "\n")
            ledger.flush()
            trials.extend(rows)
    report = {"model": MODEL, "prices": PRICES, "cases": cases, "format_versions": versions, "formats": aggregate(trials)}
    (args.out / "summary.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report["formats"]), flush=True)


if __name__ == "__main__":
    main()
