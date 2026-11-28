"""Choose a reversible representation for JSON before sending it to a model.

This self-contained transport is opt-in. The classic and domain .mini
parsers continue to use their existing wire formats.
"""
from __future__ import annotations

import argparse
import csv
from io import StringIO
from itertools import groupby
import json
from os.path import commonprefix
from pathlib import Path
import re
import sys

from . import _model_arrays, domain

_TYPES = ("string", "integer", "number", "boolean", "json", "object", "array")
_KEY = re.compile(r"[A-Za-z_][A-Za-z_0-9./-]*")
_INTEGER = re.compile(r"0|-?[1-9][0-9]*")
_TREE = {"|\n", "\t\n", "1|\n", "1\t\n"}
_SERIES_FIELD = re.compile(rf"({_KEY.pattern})(?:=({_INTEGER.pattern}):({_INTEGER.pattern}))?")
_TABLE_TYPES = {"s": "string", "i": "integer", "n": "number", "b": "boolean"}
_TABLE_HEAD = re.compile(rf"({_KEY.pattern})\[(0|[1-9][0-9]*)\] (.+)")
_TABLE_FIELD = re.compile(rf"({_KEY.pattern})(?::([sinbr]))?")
_PATH_KEY = _model_arrays.KEY
_PATH_FIELD = re.compile(rf"({_PATH_KEY}(?:\.{_PATH_KEY})*)(?:\[((?:{_PATH_KEY}(?:,{_PATH_KEY})*)?)\])?(?:([=^!])(.+))?")


def _schema_wire(node):
    kind = node["type"]
    code = _TYPES.index(kind)
    if node.get("nullable"):
        code = ~code
    if kind == "array":
        return [code, _schema_wire(node["items"])]
    if kind == "object":
        fields = [[f["name"], _schema_wire(f["schema"])] + ([1] if f["optional"] else [])
                  for f in node["fields"]]
        return [code, *fields]
    return code


def _schema_node(wire):
    code, *details = wire if isinstance(wire, list) else [wire]
    if type(code) is not int or not -len(_TYPES) <= code < len(_TYPES):
        raise ValueError("invalid schema type")
    kind = _TYPES[~code if code < 0 else code]
    node = {"type": kind}
    if kind == "array":
        child, = details
        node["items"] = _schema_node(child)
    elif kind == "object":
        fields = []
        names = set()
        for name, child, *optional in details:
            if (not isinstance(name, str) or name in names
                    or (optional and (len(optional) != 1 or type(optional[0]) is not int or optional[0] != 1))):
                raise ValueError("invalid schema field")
            fields.append({"name": name, "optional": bool(optional), "schema": _schema_node(child)})
            names.add(name)
        node["fields"] = fields
    elif details:
        raise ValueError("unexpected scalar schema arguments")
    if code < 0:
        node["nullable"] = True
    return node


def _schema_contract(data):
    prefix, path, schema = data
    if not isinstance(prefix, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]*", prefix):
        raise ValueError("invalid contract prefix")
    if path is not None and (not isinstance(path, list) or any(not isinstance(key, str) for key in path)):
        raise ValueError("invalid record path")
    contract = {"profile": domain.PROFILE, "version": 1, "prefix": prefix,
                "record_path": path, "schema": _schema_node(schema)}
    contract["schema_id"] = domain._fingerprint(contract)
    return contract


def _csv_rows(rows, delimiter):
    handle = StringIO(newline="")
    writer = csv.writer(handle, delimiter=delimiter, lineterminator="\r\n")
    writer.writerows(rows)
    return handle.getvalue()[:-2]


def _integer_sequence(items):
    if all(_INTEGER.fullmatch(item) and len(item) <= 32 for item in items):
        nums = list(map(int, items))
        start, step = nums[0], nums[1] - nums[0]
        if step and all(num == start + i * step for i, num in enumerate(nums)):
            return [start, step]
    return None


def _column_patterns(items):
    if (sequence := _integer_sequence(items)) is not None:
        yield "s", sequence
    runs = [[sum(1 for _ in group), item] for item, group in groupby(items)]
    if len(runs) * 3 < len(items):
        yield "g", runs
    prefix = commonprefix(items)
    if len(prefix) >= 3:
        yield "p", prefix
    suffix = commonprefix([item[::-1] for item in items])[::-1]
    if len(suffix) >= 3:
        yield "a", suffix


def _rows_wire(sidecar, header, columns, delimiter, changes):
    visible = []
    for index, col in enumerate(columns):
        method, extra = changes.get(index, (None, None))
        if method == "p":
            col = [item[len(extra):] for item in col]
        elif method == "a":
            col = [item[:-len(extra)] for item in col]
        elif method in ("s", "g"):
            continue
        visible.append(col)
    marker = [sidecar, header, len(columns), delimiter, changes]
    return ":" + domain._json(marker) + "\n" + _csv_rows(zip(*visible), delimiter)


def _best_rows(sidecar, mini, score):
    header, *body = mini.split("\n")
    if len(body) < 2:
        return None
    rows = [domain._split(line, number) for number, line in enumerate(body, 2)]
    columns = list(zip(*rows))
    if not columns or any(len(row) != len(columns) for row in rows):
        return None
    plain = {delimiter: _rows_wire(sidecar, header, columns, delimiter, {}) for delimiter in (",", "\t", "|")}
    delimiter = min(plain, key=lambda key: score(plain[key]))
    best = plain[delimiter]
    best_score = score(best)
    changes = {}
    for index, column in enumerate(columns):
        for method, value in _column_patterns(column):
            proposed = dict(changes)
            proposed[index] = (method, value)
            if sum(rule[0] in ("s", "g") for rule in proposed.values()) == len(columns):
                continue
            wire = _rows_wire(sidecar, header, columns, delimiter, proposed)
            wire_score = score(wire)
            if wire_score < best_score:
                best, best_score, changes = wire, wire_score, proposed
    return best


def _restore_rows(metadata, body):
    sidecar, header, width, delimiter, raw_changes = metadata
    if delimiter not in (",", "\t", "|") or type(width) is not int or width < 1:
        raise ValueError("invalid table metadata")
    changes = {}
    for key, rule in raw_changes.items():
        if not re.fullmatch(r"0|[1-9][0-9]*", key) or int(key) >= width:
            raise ValueError("invalid table column index")
        changes[int(key)] = rule
    removed = sum(rule[0] in ("s", "g") for rule in changes.values())
    rows = list(csv.reader(StringIO(body, newline=""), delimiter=delimiter, strict=True))
    if width <= removed or not rows or any(len(row) != width - removed for row in rows):
        raise ValueError("invalid table width or missing rows")
    visible = iter(zip(*rows))
    columns = []
    for index in range(width):
        method, value = changes.get(index, (None, None))
        if method == "s":
            start, step = value
            if type(start) is not int or type(step) is not int or not step:
                raise ValueError("invalid integer sequence")
            col = [str(start + i * step) for i in range(len(rows))]
        elif method == "g":
            if any(type(n) is not int or n < 1 or not isinstance(cell, str) for n, cell in value):
                raise ValueError("invalid table run")
            if sum(n for n, _ in value) != len(rows):
                raise ValueError("table run count does not match rows")
            col = [cell for n, cell in value for _ in range(n)]
        else:
            col = next(visible)
            if method == "p":
                col = [value + cell for cell in col]
            elif method == "a":
                col = [cell + value for cell in col]
            elif method is not None:
                raise ValueError("unknown table column rule")
        columns.append(col)
    mini = "\n".join([header, *("|".join(map(domain._escape, row)) for row in zip(*columns))])
    return domain.decode(mini, _schema_contract(sidecar))


def _scalar(value):
    if not isinstance(value, str):
        return domain._json(value)
    if (not value or value != value.strip(" ") or value.startswith(('"', "[", "{"))
            or any(ord(c) < 32 for c in value)):
        return domain._json(value)
    try:
        domain._strict_json(value)
    except ValueError:
        return value
    return domain._json(value)


def _read_scalar(value):
    try:
        return domain._strict_json(value)
    except ValueError:
        return value


def _table_fields(value):
    if not isinstance(value, list) or len(value) < 2 or not all(isinstance(row, dict) for row in value):
        return None
    fields = list(value[0])
    if fields and all(_KEY.fullmatch(key) for key in fields) and all(row.keys() == value[0].keys() for row in value):
        return fields
    return None


def _series_rows(value):
    fields = _table_fields(value)
    if not fields or any(isinstance(cell, (list, dict)) for row in value for cell in row.values()):
        return None
    columns = {key: [row[key] for row in value] for key in fields}
    tail = max(reversed(fields), key=lambda key: sum(isinstance(cell, str) and " " in cell for cell in columns[key]))
    fields.remove(tail)
    fields.append(tail)
    header, visible = [], []
    for field in fields:
        atoms = [_scalar(cell) for cell in columns[field]]
        sequence = _integer_sequence(atoms) if field != tail else None
        if sequence:
            start, step = sequence
            header.append(f"{field}={start}:{step}")
        else:
            header.append(field)
            if field != tail:
                atoms = [domain._json(cell) if isinstance(cell, str) and " " in cell else atom
                         for cell, atom in zip(columns[field], atoms)]
            visible.append(atoms)
    if len(visible) == len(fields):
        return None
    return "^" + " ".join(header) + "\n" + "\n".join(" ".join(row) for row in zip(*visible))


def _read_series(header, body):
    matches = [_SERIES_FIELD.fullmatch(part) for part in header.split(" ")]
    if any(match is None for match in matches):
        raise ValueError("invalid sequence table column")
    fields = [match[1] for match in matches]
    sequences = {match[1]: (int(match[2]), int(match[3])) for match in matches if match[2] is not None}
    if (len(set(fields)) != len(fields) or not sequences or fields[-1] in sequences
            or any(step == 0 for _, step in sequences.values())):
        raise ValueError("invalid sequence table layout")
    visible = [field for field in fields if field not in sequences]
    lines = body.split("\n")
    if len(lines) < 2:
        raise ValueError("a sequence table requires at least two rows")

    def scalar(text):
        if not text or text.startswith(("[", "{")):
            raise ValueError("expected a scalar value")
        return domain._strict_json(text) if text.startswith('"') else _read_scalar(text)

    rows = []
    for position, line in enumerate(lines):
        if "\r" in line:
            raise ValueError("encode carriage returns as a JSON escape")
        row = {name: start + position * step for name, (start, step) in sequences.items()}
        index = 0
        for field in visible[:-1]:
            match = domain._ROW_ATOM.match(line, index)
            if match is None or match.end() == len(line):
                raise ValueError("sequence table row is missing a column")
            row[field] = scalar(match[0].rstrip(" \t"))
            index = match.end()
        row[visible[-1]] = scalar(line[index:])
        rows.append({field: row[field] for field in fields})
    return rows


def _tree_table(name, rows, fields, sep, pad, score):
    encoded = [{key: _scalar(row[key]) for key in fields} for row in rows]
    if any(sep in cell for row in encoded for cell in row.values()):
        return None

    def emit(defaults):
        columns = [key + "=" + defaults[key] if key in defaults else key for key in fields]
        return [pad + name + "[" + sep.join(columns) + "]",
                *(pad + " " + sep.join(row[key] for key in fields if key not in defaults) for row in encoded)]

    defaults, best = {}, emit({})
    for key in fields:
        if len(defaults) + 1 == len(fields):
            break
        if all(row[key] == encoded[0][key] for row in encoded[1:]):
            candidate = {**defaults, key: encoded[0][key]}
            lines = emit(candidate)
            if score("\n".join(lines)) < score("\n".join(best)):
                defaults, best = candidate, lines
    return best


def _tree(value, sep, score):
    def visit(obj, level):
        pad = " " * level
        lines = []
        for key, item in obj.items():
            name = key if _KEY.fullmatch(key) else domain._json(key)
            leaf = [pad + name + " " + _scalar(item)]
            candidate = None
            if isinstance(item, dict) and item:
                candidate = [pad + name + ":", *visit(item, level + 1)]
            elif fields := _table_fields(item):
                candidate = _tree_table(name, item, fields, sep, pad, score)
            if candidate is not None and score("\n".join(candidate)) < score("\n".join(leaf)):
                leaf = candidate
            lines.extend(leaf)
        return lines

    wrapped = not isinstance(value, dict)
    source = {"_": value} if wrapped else value
    return ("1" if wrapped else "") + sep + "\n" + "\n".join(visit(source, 0))


def _read_tree(head, body):
    wrapped, sep = head.startswith("1"), head[-1]
    lines = body.split("\n") if body else []

    def visit(start, level):
        obj = {}
        pad = " " * level
        while start < len(lines) and lines[start].startswith(pad) and lines[start][level:level+1] != " ":
            line = lines[start][level:]
            if line.startswith('"'):
                key, end = json.JSONDecoder().raw_decode(line)
            else:
                match = _KEY.match(line)
                if not match:
                    raise ValueError("invalid section key")
                key, end = match.group(), match.end()
            tail = line[end:]
            start += 1
            if tail == ":":
                value, start = visit(start, level + 1)
            elif tail.startswith("[") and tail.endswith("]"):
                cols = [col.partition("=") for col in tail[1:-1].split(sep)]
                names = [name for name, _, _ in cols]
                if any(not _KEY.fullmatch(name) for name in names) or len(set(names)) != len(names):
                    raise ValueError("invalid table field")
                active = [name for name, eq, _ in cols if not eq]
                const = {name: _read_scalar(cell) for name, eq, cell in cols if eq}
                value = []
                while start < len(lines) and lines[start].startswith(pad + " "):
                    row = lines[start][level+1:].split(sep)
                    if len(row) != len(active):
                        raise ValueError("table row does not match its fields")
                    value.append({**const, **dict(zip(active, map(_read_scalar, row)))})
                    start += 1
            elif tail.startswith(" "):
                value = _read_scalar(tail[1:])
            else:
                raise ValueError("invalid section row")
            if key in obj:
                raise ValueError("duplicate section key")
            obj[key] = value
        return obj, start

    result, end = visit(0, 0)
    if end != len(lines) or (wrapped and result.keys() != {"_"}):
        raise ValueError("invalid section layout")
    return result["_"] if wrapped else result


def _encode(value, contract, score, sections=True):
    sidecar = [contract["prefix"], contract["record_path"], _schema_wire(contract["schema"])]
    schema_text = domain._json(sidecar) + "\n"
    contract = _schema_contract(sidecar)
    mini = domain.encode(value, contract)
    positional = domain._json(domain._pack(value, contract["schema"]))
    options = [domain._json(value), "=" + schema_text + mini, "~" + schema_text + positional]
    if contract["record_path"]:
        adaptive = domain.encode_v2(value, contract, token_counter=score)
        options.append("=" + schema_text + adaptive)
    if (rows := _best_rows(sidecar, mini, score)) is not None:
        options.append(rows)
    if (series := _series_rows(value)) is not None:
        options.append(series)
    options.extend(_tree(value, sep, score) for sep in ("\t", "|"))
    if sections and isinstance(value, dict):
        keys = [key for key, item in value.items() if _table_fields(item)]
        parts = []
        if len(keys) >= 2:
            parts = [(key, _encode(value[key], domain.infer_contract([value[key]], prefix="rows"), score, False))
                     for key in keys]
        elif keys and (series := _series_rows(value[keys[0]])) is not None:
            parts.append((keys[0], series))
        if parts:
            section_keys = {key for key, _ in parts}
            base = {key: item for key, item in value.items() if key not in section_keys}
            header = [base, [[key, len(part)] for key, part in parts]]
            options.append("#" + domain._json(header) + "\n" + "".join(part for _, part in parts))
    return min(options, key=score)


def _model_table(name, rows, *, reference_field=None):
    if not _KEY.fullmatch(name) or not _table_fields(rows):
        return None
    contract = domain.infer_contract([rows], prefix="rows")
    tail = reference_field or domain._recommend_compact_tail([rows], contract)
    if tail is None:
        return None
    fields = domain._compact_fields(contract, tail)
    codes = {kind: code for code, kind in _TABLE_TYPES.items()}
    headings = " ".join(f"{field['name']}:{'r' if field['name'] == reference_field else codes[field['schema']['type']]}"
                        for field in fields)
    encoded = domain.encode_rows(rows, contract, last_text_field=tail)
    # A table with one text column can contain literal Markdown fence lines.
    if encoded.startswith("```") and encoded.endswith("\n```"):
        first, _, rest = encoded.partition("\n")
        encoded = f"{domain._json(first)}\n{rest}"
    return f"{name}[{len(rows)}] {headings}\n{encoded}"


def _compact_model_block(body):
    header, _, rows = body.partition("\n")
    name, *fields = header.split(" ")
    headings = " ".join(field.removesuffix(":s") for field in fields)
    return f"{name} {headings}\n " + rows.replace("\n", "\n ")


def _reference_tables(document, tables, blocks, metadata):
    for name in blocks:
        rows = document[name]
        tail = tables[name].split("\n", 1)[0].rsplit(" ", 1)[1].removesuffix(":s")
        values = list(dict.fromkeys(row[tail] for row in rows))
        if len(values) == len(rows):
            continue
        codes = {value: chr(ord("A") + i) if i < 26 else str(i) for i, value in enumerate(values)}
        legend = [f"@refs[{len(codes)}] ref text"]
        legend.extend(f" {code} {domain._compact_text_cell(value, is_tail=True)}" for value, code in codes.items())
        coded = [dict(row, **{tail: codes[row[tail]]}) for row in rows]
        table = _compact_model_block(_model_table(name, coded, reference_field=tail))
        parts = (table if key == name else block for key, block in blocks.items())
        yield f"+++{metadata}\n" + "\n".join(legend) + "\n\n" + "\n\n".join(parts)


def _read_model_block(body, *, implicit_strings=False, references=None):
    header, _, table = body.partition("\n")
    match = _TABLE_HEAD.fullmatch(header)
    if match is None:
        raise ValueError("invalid model table header")
    name, count, headings = match.groups()
    fields = [_TABLE_FIELD.fullmatch(cell) for cell in headings.split(" ")]
    if any(field is None or (not implicit_strings and field.group(2) is None) for field in fields):
        raise ValueError("invalid model table field")
    entries = [field.groups() for field in fields]
    reference_field = entries[-1][0] if entries[-1][1] == "r" else None
    if any(code == "r" for _, code in entries[:-1]) or (reference_field is not None and references is None):
        raise ValueError("text references require a dictionary and the final column")
    wire = [6, [5, *[[key, _TYPES.index(_TABLE_TYPES[code if code and code != "r" else "s"])] for key, code in entries]]]
    contract = _schema_contract(["rows", [], wire])
    rows = domain.decode_rows(table, contract, last_text_field=entries[-1][0], expected_records=int(count))
    if reference_field is not None:
        for row in rows:
            code = row[reference_field]
            if code not in references:
                raise ValueError(f"unknown text reference {code!r}")
            row[reference_field] = references[code]
    return name, rows


def _read_model_table(metadata, body):
    metadata = metadata.removesuffix("\r")
    name, rows = _read_model_block(body.replace("\r\n", "\n"))
    if metadata == "":
        return rows
    root = domain._strict_json(metadata)
    if not isinstance(root, dict) or name in root:
        raise ValueError("invalid model table metadata")
    return {**root, name: rows}


def _read_text_references(legend):
    if not legend.startswith("@refs["):
        raise ValueError("expected a text reference dictionary")
    _, rows = _read_model_block(legend[1:], implicit_strings=True)
    if not rows:
        raise ValueError("empty text reference dictionary")
    references = {}
    for row in rows:
        if (row.keys() != {"ref", "text"} or not all(isinstance(cell, str) for cell in row.values())
                or row["ref"] in references):
            raise ValueError("invalid or duplicate text reference")
        references[row["ref"]] = row["text"]
    return references


def _read_model_tables(metadata, body, *, with_references=False):
    array_root = with_references and metadata == ""
    root = {} if array_root else domain._strict_json(metadata)
    if not isinstance(root, dict):
        raise ValueError("invalid model table metadata")
    blocks = body.replace("\r\n", "\n").rstrip("\n").split("\n\n")
    if len(blocks) < 2:
        raise ValueError("expected at least two model tables")
    references = _read_text_references(blocks.pop(0)) if with_references else None
    for block in blocks:
        name, rows = _read_model_block(block, implicit_strings=True, references=references)
        if name in root:
            raise ValueError("duplicate model table")
        root[name] = rows
    if array_root:
        if root.keys() != {"records"}:
            raise ValueError("expected a single records table")
        return root["records"]
    return root


def _model_paths(row, prefix=""):
    for key, value in row.items():
        if not re.fullmatch(_PATH_KEY, key):
            raise ValueError("path tables require simple field names")
        path = prefix + key
        if isinstance(value, dict) and value:
            yield from _model_paths(value, path + ".")
        else:
            yield path, value


def _path_array_fields(values):
    if any(value is not None and not isinstance(value, list) for value in values):
        return None
    items = [item for value in values if value is not None for item in value]
    if not items or not isinstance(items[0], dict) or not items[0]:
        return None
    names = list(items[0])
    if (all(re.fullmatch(_PATH_KEY, name) for name in names)
            and all(isinstance(item, dict) and item.keys() == items[0].keys() for item in items)):
        return names
    return None


def _model_path_column(path, values, cells, score, compact_arrays):
    options = [(path, cells)]
    fields = _path_array_fields(values)
    if fields:
        packed = [domain._json([[item[field] for field in fields] for item in value]) if value is not None else "null"
                  for value in values]
        options.append((f"{path}[{','.join(fields)}]", packed))
    if edges := _model_arrays.text_edges(values, 8):
        prefix, suffix = edges
        options.append((path + "^" + domain._json(edges),
                        [_scalar(value[len(prefix):].removesuffix(suffix)) for value in values]))
    if compact_arrays and (candidate := _model_arrays.encode_column(path, fields, values)) is not None:
        options.append(candidate)
    if len(options) == 1:
        return options[0]
    return min(options, key=lambda option: score(option[0] + "\n" + "\n".join(option[1])))


def _model_path_table(name, rows, score, compact_arrays=False):
    if (not _KEY.fullmatch(name) or not isinstance(rows, list) or len(rows) < 2
            or not all(isinstance(row, dict) for row in rows)):
        return None
    try:
        flat = [dict(_model_paths(row)) for row in rows]
    except ValueError:
        return None
    paths = tuple(dict.fromkeys(path for row in flat for path in row))
    if not paths:
        return None
    headings, fixed, columns = [], [], {}
    for path in paths:
        values = [row[path] for row in flat if path in row]
        cells = [_scalar(value) for value in values]
        if len(values) == len(rows) and len(set(cells)) == 1 and len(paths) - len(fixed) > 1:
            fixed.append(f"{path}={cells[0]}")
        else:
            heading, cells = _model_path_column(path, values, cells, score, compact_arrays)
            headings.append(heading)
            columns[path] = iter(cells)
    header = f"{name}[{len(rows)}] " + "\t".join(headings + fixed)
    data = [" " + "\t".join(next(cells) if path in row else "" for path, cells in columns.items()) for row in flat]
    return "\n".join((header, *data))


def _read_path_cell(text):
    if text.startswith(('"', "[", "{")):
        return domain._strict_json(text)
    return _read_scalar(text)


def _read_path_column(label):
    match = _PATH_FIELD.fullmatch(label)
    if match is None:
        raise ValueError("invalid path table column")
    path, members, marker, rule = match.groups()
    fields = (members.split(",") if members else []) if members is not None else None
    if fields and len(set(fields)) != len(fields):
        raise ValueError("invalid array column names")
    if marker == "^":
        if fields:
            raise ValueError("invalid text array column")
        rule = _model_arrays.read_edges(domain._strict_json(rule))
    elif marker == "!":
        rule = _model_arrays.read_group_rule(fields, domain._strict_json(rule))
    elif fields is not None and (marker is not None or not fields):
        raise ValueError("invalid array column names")
    return path, fields, marker, rule


def _restore_path_cell(text, fields, marker, rule):
    value = _read_path_cell(text)
    if marker == "^":
        return (_model_arrays.restore_text_array(value, rule) if fields is not None
                else _model_arrays.restore_text(value, rule))
    if marker == "!":
        return _model_arrays.restore_group(value, fields, rule)
    if fields is not None and value is not None:
        if not isinstance(value, list) or any(not isinstance(item, list) or len(item) != len(fields) for item in value):
            raise ValueError("invalid nested array row")
        return [dict(zip(fields, item)) for item in value]
    return value


def _restore_paths(cells):
    row = {}
    for path, value in cells.items():
        target = row
        *parents, leaf = path.split(".")
        prefix = ""
        for parent in parents:
            prefix += parent
            if prefix in cells:
                raise ValueError("overlapping path table values")
            prefix += "."
            target = target.setdefault(parent, {})
        target[leaf] = value
    return row


def _read_model_path_table(metadata, body):
    header, _, data = body.replace("\r\n", "\n").removesuffix("\n").partition("\n")
    match = _TABLE_HEAD.fullmatch(header)
    if match is None:
        raise ValueError("invalid path table header")
    name, count, headings = match.groups()
    lines = data.split("\n") if data else []
    if count != str(len(lines)) or len(lines) < 2:
        raise ValueError("path table row count mismatch")
    columns = [_read_path_column(label) for label in headings.split("\t")]
    if len({path for path, _, _, _ in columns}) != len(columns):
        raise ValueError("duplicate path table column")
    active = [column for column in columns if column[2] != "="]
    fixed = [(path, rule) for path, _, marker, rule in columns if marker == "="]
    if not active:
        raise ValueError("expected a visible path table column")
    rows = []
    for line in lines:
        cells = line[1:].split("\t")
        if not line.startswith(" ") or "\r" in line or len(cells) != len(active):
            raise ValueError("invalid path table row")
        values = {path: _restore_path_cell(cell, fields, marker, rule)
                  for (path, fields, marker, rule), cell in zip(active, cells) if cell != ""}
        values.update((path, _read_path_cell(text)) for path, text in fixed)
        rows.append(_restore_paths(values))
    metadata = metadata.removesuffix("\r")
    if metadata == "" and name == "records":
        return rows
    root = domain._strict_json(metadata)
    if not isinstance(root, dict) or name in root:
        raise ValueError("invalid path table metadata")
    return {**root, name: rows}


def dumps(value, contract=None, *, count=None, for_model=False, text_refs=False, nested_tables=False, compact_arrays=False):
    """Encode JSON losslessly, with optional tables for model input."""
    if count is None:
        count = lambda text: len(text.encode("utf-8"))
    contract = domain.infer_contract([value]) if contract is None else domain._contract(contract)
    if for_model or text_refs or nested_tables or compact_arrays:
        domain._pack(value, contract["schema"])
        options = [domain._json(value)]
        object_root = isinstance(value, dict)
        document = value if object_root else {"records": value}
        tables = {}
        for name, rows in document.items():
            candidate = _model_table(name, rows)
            nested = _model_path_table(name, rows, count, compact_arrays) if nested_tables or compact_arrays else None
            if candidate is None and nested is None:
                continue
            metadata = domain._json({key: cell for key, cell in document.items() if key != name}) if object_root else ""
            if candidate is not None:
                tables[name] = candidate
                options.append(f"+{metadata}\n{candidate}")
            if nested is not None:
                options.append(f"++++{metadata}\n{nested}")
        if len(tables) > 1 or (text_refs and tables):
            metadata = domain._json({key: cell for key, cell in document.items() if key not in tables}) if object_root else ""
            names = sorted(tables, key=lambda name: (len(document[name]), name))
            blocks = {name: _compact_model_block(tables[name]) for name in names}
            if len(tables) > 1:
                options.append(f"++{metadata}\n" + "\n\n".join(blocks.values()))
            if text_refs:
                options.extend(_reference_tables(document, tables, blocks, metadata))
        return min(options, key=count)
    return _encode(value, contract, count)


def _decode(text):
    header, newline, body = text.partition("\n")
    if header + newline in _TREE:
        return _read_tree(header, body)
    if header.startswith("="):
        return domain.decode(body, _schema_contract(domain._strict_json(header[1:])))
    if header.startswith("~"):
        schema = _schema_contract(domain._strict_json(header[1:]))["schema"]
        return domain._unpack(domain._strict_json(body), schema)
    if header.startswith(":"):
        return _restore_rows(domain._strict_json(header[1:]), body)
    if header.startswith("^"):
        return _read_series(header[1:], body)
    if header.startswith("++++"):
        return _read_model_path_table(header[4:], body)
    if header.startswith("+++"):
        return _read_model_tables(header[3:].removesuffix("\r"), body, with_references=True)
    if header.startswith("++"):
        return _read_model_tables(header[2:], body)
    if header.startswith("+"):
        return _read_model_table(header[1:], body)
    if header.startswith("#"):
        base, descriptors = domain._strict_json(header[1:])
        if not isinstance(base, dict):
            raise ValueError("invalid document envelope")
        size = 0
        for key, count in descriptors:
            if not isinstance(key, str) or key in base or type(count) is not int or not 0 < count <= len(body) - size:
                raise ValueError("invalid document section")
            base[key] = _decode(body[size:size+count])
            size += count
        if size != len(body):
            raise ValueError("trailing content after document sections")
        return base
    return domain._strict_json(text)


def loads(text, contract=None):
    """Read transport text and optionally validate the result against a domain contract."""
    try:
        data = _decode(text)
        domain._check_json(data)
        if contract is not None:
            domain._pack(data, domain._contract(contract)["schema"])
        return data
    except domain.DomainError:
        raise
    except (ValueError, TypeError, IndexError, KeyError, AttributeError, csv.Error, RecursionError) as error:
        raise domain.DomainError("D_VALUE", f"invalid transport: {error}") from error


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("encode", "decode"))
    parser.add_argument("file", help="UTF-8 file or - for stdin")
    parser.add_argument("--tokenizer", help="use an installed tokenizer instead of UTF-8 byte size")
    parser.add_argument("--for-model", action="store_true", help="encode a table with explicit IDs and row counts")
    parser.add_argument("--text-refs", action="store_true", help="allow a text dictionary in model tables")
    parser.add_argument("--nested-tables", action="store_true", help="allow model tables with nested paths and arrays")
    parser.add_argument("--compact-arrays", action="store_true", help="share repeated values inside nested model arrays")
    args = parser.parse_args(argv)
    text = sys.stdin.buffer.read().decode("utf-8") if args.file == "-" else Path(args.file).read_bytes().decode("utf-8")
    try:
        if args.operation == "encode":
            count = None
            if args.tokenizer:
                from .tokens import get_tokenizer
                tokenizer = get_tokenizer(args.tokenizer)
                if tokenizer.backend != "tiktoken":
                    raise ValueError("an exact token count requires tiktoken")
                count = tokenizer.count
            output = dumps(domain._strict_json(text), count=count, for_model=args.for_model,
                           text_refs=args.text_refs, nested_tables=args.nested_tables, compact_arrays=args.compact_arrays)
        else:
            output = domain._json(loads(text))
    except ValueError as error:
        parser.exit(1, f"{error}\n")
    sys.stdout.buffer.write(output.encode("utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
