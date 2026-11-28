"""Column rules for compact arrays in model input tables."""
from copy import deepcopy
from os.path import commonprefix
import re

from . import domain


KEY = r"[A-Za-z_][A-Za-z_0-9-]*"


def text_edges(values, minimum):
    if len(values) < 2 or not all(isinstance(value, str) for value in values):
        return None
    start = commonprefix(values)
    end = commonprefix([value[len(start):][::-1] for value in values])[::-1]
    return (start, end) if len(start) + len(end) >= minimum else None


def _trim(value, edges):
    if edges is None:
        return value
    start, end = edges
    return value[len(start):].removesuffix(end)


def restore_text(value, edges):
    if not isinstance(value, str):
        raise ValueError("expected a text fragment")
    start, end = edges
    return start + value + end


def read_edges(value):
    if not isinstance(value, list) or len(value) != 2 or not all(isinstance(part, str) for part in value):
        raise ValueError("invalid shared text affixes")
    return value


def _encode_records(path, fields, values, items):
    shared = []
    affixes = {}
    for name in fields:
        if all(all(domain._json(obj[name]) == domain._json(array[0][name]) for obj in array[1:])
               for array in values if array):
            shared.append(name)
        elif edges := text_edges([obj[name] for obj in items], 10):
            affixes[name] = edges
    if not shared and not affixes:
        return None
    active = [name for name in fields if name not in shared]
    rules = {"shared": shared, "affix": affixes}
    heading = f"{path}[{','.join(active)}]!" + domain._json(rules)
    packed = []
    for array in values:
        if not array:
            packed.append(domain._json(array))
            continue
        common = [array[0][name] for name in shared]
        elements = [[_trim(obj[name], affixes.get(name)) for name in active] for obj in array]
        packed.append(domain._json([*common, elements]))
    return heading, packed


def encode_column(path, fields, values):
    if any(value is not None and not isinstance(value, list) for value in values):
        return None
    items = [item for array in values if array for item in array]
    if not items:
        return None
    if fields:
        return _encode_records(path, fields, values, items)
    if edges := text_edges(items, 1):
        shortened = [domain._json([_trim(item, edges) for item in value]) if value is not None else "null" for value in values]
        return f"{path}[]^" + domain._json(edges), shortened
    return None


def read_group_rule(fields, raw):
    if fields is None or not isinstance(raw, dict) or raw.keys() != {"shared", "affix"}:
        raise ValueError("invalid array group rule")
    shared, affixes = raw["shared"], raw["affix"]
    if (not isinstance(shared, list) or not all(isinstance(name, str) and re.fullmatch(KEY, name) for name in shared)
            or not isinstance(affixes, dict) or len(set(shared + fields)) != len(shared) + len(fields)
            or not affixes.keys() <= set(fields) or not (shared or affixes)):
        raise ValueError("invalid array group fields")
    return shared, {name: read_edges(edges) for name, edges in affixes.items()}


def restore_text_array(value, edges):
    if value is None:
        return None
    if not isinstance(value, list):
        raise ValueError("expected an array of text fragments")
    return [restore_text(item, edges) for item in value]


def restore_group(value, fields, rule):
    if value is None or value == []:
        return value
    shared, affixes = rule
    if (not isinstance(value, list) or len(value) != len(shared) + 1 or not isinstance(value[-1], list)
            or not value[-1] or any(not isinstance(item, list) or len(item) != len(fields) for item in value[-1])):
        raise ValueError("invalid grouped array row")

    def decoded(names, cells):
        return {name: restore_text(cell, affixes[name]) if name in affixes else cell for name, cell in zip(names, cells)}

    common = dict(zip(shared, value[:-1]))
    return [{**deepcopy(common), **decoded(fields, item)} for item in value[-1]]
