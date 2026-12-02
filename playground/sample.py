"""One self-contained help-desk example in compact-rows syntax for the playground."""
from __future__ import annotations

import json
from pathlib import Path


def _to_compact_line(rec: dict) -> str:
    return f"{rec['id']} {rec['prioridad']} {rec['categoria']} {rec['horas']} {rec['resumen']}"


def sample_forks(root: Path) -> list[dict]:
    base = root / "examples" / "mesa-de-ayuda"
    schema = json.loads((base / "ticket.schema.json").read_text(encoding="utf-8"))
    ok_data = json.loads((base / "grabaciones" / "json" / "ok.json").read_text(encoding="utf-8"))["tickets"]
    req = set(schema.get("required") or [])
    props = schema.get("properties") or {}
    columns = []
    for name, prop in props.items():
        if name == "resumen":
            continue
        col = {
            "name": name,
            "type": "enum" if "enum" in prop else prop.get("type", "string"),
            "optional": name not in req,
            "desc": prop.get("description", ""),
        }
        if "enum" in prop:
            col["values"] = list(prop["enum"])
        if "minimum" in prop:
            col["min"] = prop["minimum"]
        if "maximum" in prop:
            col["max"] = prop["maximum"]
        columns.append(col)
    if "resumen" in props:
        columns.append({
            "name": "resumen",
            "type": "string",
            "optional": False,
            "trailing": True,
            "desc": props["resumen"].get("description", ""),
        })

    contract = {
        "profile": "compact-rows",
        "prefix": "tk",
        "name": schema.get("title", "Tickets de soporte"),
        "domain": "helpdesk",
        "records_key": "records",
        "last_text_field": "resumen",
        "expected_records": len(ok_data),
        "columns": columns,
    }
    example = "\n".join(_to_compact_line(r) for r in ok_data)
    escaping = "\n".join([
        'T-2001 alta acceso 2 "  espacio al inicio y al final  "',
        'T-2002 media "cobro urgente" 3 Incluye comillas "dobles" en texto final sin escapar',
        'T-2003 baja consulta 1 Línea normal sin comillas ni separador |',
    ])
    return [{"prefix": "tk", "contract": contract, "example": example, "escaping": escaping}]
