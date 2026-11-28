import json
from random import Random
import subprocess
import sys

import pytest

from minifmt import domain, transport


def test_adaptive_transport_restores_values_and_types():
    source = [
        {"id": 8, "desc": "one\r\ntwo", "flag": False, "price": 2.5},
        {"id": 10, "desc": "true", "flag": True, "price": 0, "tags": [None, "a|b"]},
        {"id": 12, "desc": "  leading and trailing  ", "flag": False, "price": None},
        {"id": 14, "desc": 'literal "quote"', "flag": True, "price": 3.25},
    ]
    scorer = lambda text: len(text.encode("utf-8"))
    docs = (None, False, [], {}, "1\t\n", source, {"rows": source, "other": [{"v": 1}, {"v": 2}]})
    for doc in docs:
        encoded = transport.dumps(doc, count=scorer)
        assert scorer(encoded) <= scorer(domain._json(doc))
        restored = transport.loads(encoded)
        assert json.dumps(restored, sort_keys=True) == json.dumps(doc, sort_keys=True)
    assert type(transport.loads(transport.dumps(source))[0]["flag"]) is bool


def test_table_factoring_checks_all_reconstructed_dimensions():
    rows = [{"id": i * 3 + 5, "group": i // 8, "file": f"report_2026_{i}.html",
             "long": f"Valor {i}, incluye\r\n dos líneas y | delimitador"} for i in range(72)]
    contract = domain.infer_contract([rows], prefix="records")
    sidecar = ["records", [], transport._schema_wire(contract["schema"])]
    text = transport._best_rows(sidecar, domain.encode(rows, contract), len)
    assert text.startswith(":") and transport.loads(text, contract) == rows
    metadata = json.loads(text.split("\n", 1)[0][1:])
    methods = {rule[0] for rule in metadata[-1].values()}
    assert {"s", "g"} <= methods
    with pytest.raises(domain.DomainError):
        transport.loads(text.split("\n", 1)[0] + "\n")


def test_separate_tables_decode_with_no_out_of_band_state():
    doc = {"effect": True, "first": [{"a": i, "value": str(i)} for i in range(2, 28)],
           "second": [{"x": i, "note": "middle"} for i in range(50)]}
    def prefer_sections(text):
        return -1 if text.startswith("#") else len(text.encode("utf-8"))
    wire = transport.dumps(doc, count=prefer_sections)
    assert wire.startswith("#") and transport.loads(wire) == doc
    for bad in (wire[:-1], wire+"x", '#[{},[["repeat",1],["repeat",1]]]\n11',
                '|\na 1\na 2', '|\nrows[id|id]\n 1|2'):
        with pytest.raises(domain.DomainError):
            transport.loads(bad)


def test_transport_can_preserve_a_single_table_and_its_metadata_with_both_codecs():
    rows = [{"id": 13 + index * 3, "owner": "Equipo norte", "text": f"Tarea de revisión {index}"}
            for index in range(8)]
    source = {"entries": rows, "skip": 12, "total": 30, "complete": False}
    contract = domain.infer_contract([source])

    def prefer_adaptive(text):
        return 0 if text.startswith("=") and "|v=2.0|" in text.split("\n", 2)[1] else len(text)

    adaptive = transport.dumps(source, contract, count=prefer_adaptive)
    sections = transport.dumps(source, contract, count=lambda text: 0 if text.startswith("#") else len(text))
    assert adaptive.startswith("=") and "|v=2.0|" in adaptive.splitlines()[1]
    assert sections.startswith("#") and "^id=13:3 " in sections.splitlines()[1]
    assert transport.loads(adaptive, contract) == transport.loads(sections, contract) == source


def test_sequence_table_is_self_contained_and_keeps_scalar_types():
    rows = [{"sequence": 10 - index * 3, "note": note, "other": other, "flag": bool(index % 2)}
            for index, (note, other) in enumerate((
                ("two simple words", "123"), (' Lead\r\n"tail" ', 123), ("", "a b"), ("[literal]", None),
                ("do not split here", "A\\B\tC"), ("repeated words", "true"),
            ))]
    wire = transport.dumps(rows, count=lambda text: 0 if text.startswith("^") else len(text))
    assert wire.startswith("^sequence=10:-3 ") and wire.split("\n", 1)[0].endswith(" note")
    assert json.dumps(transport.loads(wire), sort_keys=True) == json.dumps(rows, sort_keys=True)
    for bad in ("^id=0:0 value\na\nb", "^id=1:1 id value\n1 a\n2 b", "^id=1:1 value\na",
                '^id=1:1 tag value\n"broken\na b', '^id=1:1 value\n"pending\nb'):
        with pytest.raises(domain.DomainError):
            transport.loads(bad)


def test_well_typed_json_controls_stay_lossless_when_compacted():
    rng = Random(20261127)
    values = ["", '"text', "a=val", "false", "null", "a,b", "c | d", "x\tz", "E\u2028F", None, True, 4, 4.5]
    for _ in range(60):
        def block():
            return [{"id": i, "a": rng.choice(values), "b": {"k": rng.choice(values)}} for i in range(5)]
        source = {"two words": "yes", "x": block(), "y": block()}
        contract = domain.infer_contract([source])
        for separator in ("|", "\t"):
            wire = transport._tree(source, separator, len)
            assert transport.loads(wire, contract) == source
        assert transport.loads(transport.dumps(source, contract), contract) == source
    with pytest.raises(domain.DomainError, match="expected"):
        transport.loads('{"two words":0,"x":[],"y":[]}', contract)


def test_transport_cli_keeps_unicode_under_a_pipe():
    source = '{"id":23,"title":"Café \u2615"}'.encode()
    pack = subprocess.run([sys.executable, "-m", "minifmt.transport", "encode", "-"],
                          input=source, check=True, capture_output=True).stdout
    restored = subprocess.run([sys.executable, "-m", "minifmt.transport", "decode", "-"],
                              input=pack, check=True, capture_output=True).stdout
    assert restored == source


def test_model_table_has_explicit_ids_counts_and_lossless_text():
    rows = [{"id": 9 + index * 3, "ok": index % 2 == 0, "note": note}
            for index, note in enumerate(("Café listo", 'La pantalla muestra "error"', "", " línea\nsegunda ",
                                           "true", "<html>", "texto más largo", "último\r\ncaso"))]
    doc = {"team": "norte", "tickets": rows, "page": 2}
    wire = transport.dumps(doc, for_model=True)
    assert wire.startswith('+{"team":"norte","page":2}\ntickets[8] id:i ok:b note:s\n9 true Café listo')
    assert transport.loads(wire) == doc
    assert transport.loads(wire.replace("\n", "\r\n")) == doc
    array_wire = transport.dumps(rows, text_refs=True)
    assert array_wire.startswith("+\n")
    assert transport.loads(array_wire) == rows
    assert transport.loads(array_wire.replace("\n", "\r\n")) == rows
    for wrong in (wire.replace("tickets[8]", "tickets[7]"), wire.replace("ok:b", "id:b"),
                  wire.replace('"page":2', '"tickets":2')):
        with pytest.raises(domain.DomainError):
            transport.loads(wrong)


def test_model_table_falls_back_to_complete_json_for_nested_rows():
    doc = {"rows": [{"id": 1, "info": {"x": None}}, {"id": 2, "info": {"x": 4}}]}
    assert transport.dumps(doc, for_model=True) == domain._json(doc)


def test_model_transport_keeps_two_readable_tables_and_document_metadata():
    doc = {
        "team": "soporte", "page": {"limit": 20},
        "tickets": [{"id": i, "agent": f"A{i % 4}", "note": f'Ticket {i} con "detalle"\n\nCafé'} for i in range(12)],
        "agents": [{"id": f"A{i}", "active": bool(i % 2), "name": f"Soporte norte {i}"} for i in range(8)],
    }
    wire = transport.dumps(doc, for_model=True)
    assert wire.startswith('++{"team":"soporte","page":{"limit":20}}\nagents[8] id active:b name\n A0')
    assert "\n\ntickets[12] id:i agent note\n " in wire
    assert transport.loads(wire, domain.infer_contract([doc])) == doc
    assert transport.loads(wire.replace("\n", "\r\n")) == doc
    for invalid in (
        wire.replace("agents[8]", "agents[9]"),
        wire.replace("agents[8]", "tickets[8]"),
        wire.replace('"team":"soporte"', '"agents":[]'),
        "++[]\n" + wire.split("\n", 1)[1],
        wire.split("\n\n", 1)[0],
        wire + "\ntrailing content",
    ):
        with pytest.raises(domain.DomainError):
            transport.loads(invalid)


def test_model_table_does_not_treat_literal_backticks_as_a_fence():
    doc = [{"note": "```mini"}, {"note": "literal"}, {"note": "```"}]
    wire = transport.dumps(doc, for_model=True, count=lambda text: 0 if text.startswith("+\n") else len(text))
    assert '"```mini"\nliteral\n```' in wire
    assert transport.loads(wire) == doc


def test_model_text_references_restore_literal_values_for_arrays_and_objects():
    titles = ['La pantalla muestra "error"\n\nSegunda línea', "", "  Café y tabulador\t '  ", "A"]
    rows = [{"id": i, "note": titles[i % len(titles)]} for i in range(36)]
    doc = {"refs": "campo de la aplicación", "tickets": rows,
           "agents": [{"id": "B", "text": "Soporte norte"}, {"id": "C", "text": "Soporte sur"}]}
    for source in (doc, rows):
        wire = transport.dumps(source, text_refs=True)
        assert wire.startswith("+++") and "\n@refs[4] ref text\n A " in wire
        assert "note:r" in wire and transport.loads(wire) == source
        assert transport.loads(wire.replace("\n", "\r\n"), domain.infer_contract([source])) == source
        assert not transport.dumps(source, for_model=True).startswith("+++")

    unique = [{"id": i, "note": f"Documento {i}"} for i in range(12)]
    assert transport.dumps(unique, text_refs=True) == transport.dumps(unique, for_model=True)


def test_model_text_references_reject_bad_dictionaries_and_missing_codes():
    wire = '+++{}\n@refs[2] ref text\n A Primero\n B Segundo\n\nitems[2] id:i note:r\n 1 A\n 2 B'
    assert transport.loads(wire) == {"items": [{"id": 1, "note": "Primero"}, {"id": 2, "note": "Segundo"}]}
    for bad in (
        wire.replace(" B Segundo", " A Segundo"),
        wire.replace(" 2 B", " 2 Z"),
        wire.replace("id:i note:r", "id:r note"),
        wire.replace("@refs[2]", "refs[2]"),
        wire.replace("@refs[2] ref text\n A Primero\n B Segundo", "@refs[0] ref text"),
        wire.replace("2] ref text", "2] ref value"),
        wire.replace("+++{}", "+++"),
        wire.replace("+++{}", "++{}"),
        wire.replace("@refs[2] ref text\n A Primero\n B Segundo\n\n", ""),
    ):
        with pytest.raises(domain.DomainError):
            transport.loads(bad)


def test_transport_cli_text_references_include_numeric_codes_after_letters():
    source = [{"id": i, "note": f"Clave {i % 28} con un título largo que se repite"} for i in range(112)]
    command = [sys.executable, "-m", "minifmt.transport"]
    encoded = subprocess.run(command + ["encode", "-", "--text-refs"], input=domain._json(source).encode(),
                             check=True, capture_output=True).stdout
    assert encoded.startswith(b"+++\n@refs[28] ref text\n") and b"\n 26 Clave 26 " in encoded
    decoded = subprocess.run(command + ["decode", "-"], input=encoded, check=True, capture_output=True).stdout
    assert json.loads(decoded) == source


def test_nested_model_table_preserves_objects_arrays_and_optional_fields():
    notes = ("", "null", None, "Café\tcon salto\r\nde línea", '"cita"', " … ")
    rows = []
    for i in range(22):
        row = {"id": i, "group": "tienda", "meta": {},
               "url": f"https://examples.test/front/detail?event={i}&format=json",
               "reviews": [{"rating": i % 6, "comment": notes[i % len(notes)]}, {"comment": "extra", "rating": 1}]}
        if i % 3:
            row["meta"]["note"] = notes[i % len(notes)]
        if i == 4:
            row["reviews"] = []
        if i == 7:
            row["reviews"] = None
        if i == 12:
            del row["reviews"]
        rows.append(row)
    for doc in (rows, {"source": {"page": 2}, "products": rows, "extra": [True, False]}):
        wire = transport.dumps(doc, nested_tables=True)
        assert wire.startswith("++++")
        assert "reviews[rating,comment]" in wire and 'url^["https://examples.test/front/detail?event=","&format=json"]' in wire
        assert "group=tienda" in wire and "meta.note" in wire
        assert len(wire) < len(transport.dumps(doc, for_model=True))
        restored = transport.loads(wire.replace("\n", "\r\n"), domain.infer_contract([doc]))
        assert restored == doc

    literal_path = [{"id": i, "meta.note": "valor aislado"} for i in range(4)]
    wire = transport.dumps(literal_path, nested_tables=True)
    assert not wire.startswith("++++") and transport.loads(wire) == literal_path


def test_nested_model_table_rejects_inconsistent_widths_and_shapes():
    wire = ('++++{}\nproducts[2] id\tinfo\tinfo.x\titems[a,b]\turl^["inicio","fin"]\n'
            ' 1\t{}\t\t[[10,20]]\tA\n 2\t\ttrue\t[[11,21]]\tB')
    assert transport.loads(wire) == {"products": [
        {"id": 1, "info": {}, "items": [{"a": 10, "b": 20}], "url": "inicioAfin"},
        {"id": 2, "info": {"x": True}, "items": [{"a": 11, "b": 21}], "url": "inicioBfin"}]}
    for bad in (wire.replace("products[2]", "products[3]"), wire.replace("info.x", "info"),
                wire.replace("{}\t\t[[10,20]]", "{}\t1\t[[10,20]]"), wire.replace("items[a,b]", "items[a,a]"),
                wire.replace("[[10,20]]", "[[10]]"), wire.replace('^["inicio","fin"]', '^"prefijo"'),
                wire.replace("\tB", "\t40"), wire.replace("\tB", ""), wire.replace("\n 2", "\n2"), wire.replace("\tB", "\tB\tC")):
        with pytest.raises(domain.DomainError):
            transport.loads(bad)


def test_nested_model_table_cli_roundtrips_documents_with_literal_url_components():
    doc = {"items": [{"id": i, "address": {"city": "Lima", "zone": "norte"},
                      "url": f"https://examples.test/api/tickets/{i}?format=json"} for i in range(20)]}
    command = [sys.executable, "-m", "minifmt.transport"]
    packed = subprocess.run(command + ["encode", "-", "--nested-tables"], input=domain._json(doc).encode(),
                            check=True, capture_output=True).stdout
    assert packed.startswith(b"++++{}\nitems[20] ")
    restored = subprocess.run(command + ["decode", "-"], input=packed, check=True, capture_output=True).stdout
    assert json.loads(restored) == doc


def test_compact_arrays_recover_shared_values_and_full_strings_without_mutable_aliases():
    rows = []
    for i in range(24):
        row = {"id": i, "images": [f"https://examples.test/store/product-{i}/{n}.webp" for n in range(3)],
               "reviews": [{"rating": n, "date": f"2026-11-{1 + i:02d}T08:40:30.101Z",
                            "profile": {"group": i % 3}, "email": f"síntesis-{n}-{i}@examples.test"} for n in range(3)]}
        if i == 4:
            row["images"] = None
            row["reviews"] = []
        if i == 6:
            row["images"] = []
            del row["reviews"]
        if i == 9:
            row["reviews"] = None
            del row["images"]
        rows.append(row)
    for source in (rows, {"products": rows, "page": 1}):
        regular = transport.dumps(source, nested_tables=True)
        wire = transport.dumps(source, compact_arrays=True)
        assert wire.startswith("++++") and len(wire) < len(regular)
        assert "]!" not in regular and "[]^" not in regular
        assert 'reviews[rating,email]!{"shared":["date","profile"]' in wire
        assert '"date":[' not in wire and '"2026-11-01T08:40:30.101Z"' in wire
        assert 'images[]^["https://examples.test/store/product-",".webp"]' in wire
        result = transport.loads(wire.replace("\n", "\r\n"), domain.infer_contract([source]))
        assert result == source
        first = (result["products"] if isinstance(result, dict) else result)[0]["reviews"]
        assert first[0]["profile"] is not first[1]["profile"]


def test_compact_array_decoder_validates_row_widths_and_shared_fields():
    wire = ('++++\nrecords[2] id\tlinks[]^["start/",".jpg"]\tdata[key]!{"shared":["flag"],"affix":{}}\n'
            ' 1\t["a","b"]\t[true,[["x"],["y"]]]\n 2\tnull\t[]')
    assert transport.loads(wire) == [
        {"id": 1, "links": ["start/a.jpg", "start/b.jpg"], "data": [{"flag": True, "key": "x"}, {"flag": True, "key": "y"}]},
        {"id": 2, "links": None, "data": []},
    ]
    for bad in (wire.replace("links[]^", "links[key]^"), wire.replace('links[]^', 'links^'),
                wire.replace('["start/",".jpg"]', '[".jpg"]'), wire.replace('["a","b"]', '[1,"b"]'),
                wire.replace('data[key]!', 'data!'), wire.replace('"flag"]', '"key"]'),
                wire.replace('"flag"]', '["flag"]]'), wire.replace('"affix":{}', '"affix":{"extra":["a","b"]}'),
                wire.replace('"affix":{}', '"affix":{"key":["a",false]}'), wire.replace('[["x"],["y"]]', '[["x",7],["y"]]'),
                wire.replace('[true,[["x"],["y"]]]', '[true,[]]'), wire.replace('[true,[["x"],["y"]]]', 'true')):
        with pytest.raises(domain.DomainError):
            transport.loads(bad)

    all_shared = ('++++{}\nitems[2] data[]!{"shared":["flag"],"affix":{}}\n'
                  ' [false,[[],[]]]\n [true,[[]]]')
    assert transport.loads(all_shared) == {"items": [{"data": [{"flag": False}, {"flag": False}]}, {"data": [{"flag": True}]}]}


def test_compact_arrays_cli_recovers_all_urls_from_compact_cells():
    source = {"images": [{"id": i, "urls": [f"https://examples.test/store/{i}/gallery/large-{n}.webp" for n in range(4)]}
                         for i in range(16)]}
    command = [sys.executable, "-m", "minifmt.transport"]
    wire = subprocess.run(command + ["encode", "-", "--compact-arrays"], input=domain._json(source).encode(),
                          check=True, capture_output=True).stdout
    assert b"urls[]^" in wire
    decoded = subprocess.run(command + ["decode", "-"], input=wire, check=True, capture_output=True).stdout
    assert json.loads(decoded) == source
