"""Reproducible >12,000-element scale benchmark for .mini (domain/2) vs baselines.

Executes two real scale workloads across all three OpenAI BPE vocabularies
(``o200k_base``, ``cl100k_base``, ``r50k_base``) using the vendored rank files
in ``benchmark/vocab``:

1. ``earthquakes_12k``: 12,500 real, chronological, unique USGS earthquake
   observations cached in ``output/earthquakes_12k.json`` (gitignored), compared
   against CSV+schema, official TOON v4.1.1 (raw and flattened+schema), JSON
   (compact, pretty, positional), YAML, XML, .mini SPEC 1.1, and .mini domain/2
   (with and without document-level factoring), plus real encode/decode timings.
2. ``domains_scale``: all 14 domains from ``benchmark/domains.py`` expanded to
   ``n=1000`` (14,000 total records) and ``n=100`` (1,400 total records).

Every format and domain/tokenizer pair undergoes a mandatory 100% lossless
``equivalent()`` round-trip assertion BEFORE any token count is recorded.

Run with:
    .venv\\Scripts\\python.exe benchmark/public/run_scale_12k.py
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import shutil
import sys
import time
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path
from urllib.request import Request, urlopen

import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "benchmark"))
sys.path.insert(0, str(ROOT))

import competitors  # noqa: E402
import domains as domain_defs  # noqa: E402
import vocab_local  # noqa: E402
from benchmark.public.baselines import (  # noqa: E402
    compact,
    csv_decode,
    csv_encode,
    equivalent,
    flatten,
    toon_batch,
    unflatten,
    xml_decode,
    xml_encode,
)
from minifmt.domain import decode, encode, encode_v2, infer_contract  # noqa: E402
from minifmt.tokens import get_tokenizer  # noqa: E402

USGS_12K_URL = (
    "https://earthquake.usgs.gov/fdsnws/event/1/query"
    "?format=geojson&starttime=2025-01-01&endtime=2025-02-10&limit=12500&orderby=time-asc"
)
DEFAULT_CACHE_PATH = ROOT / "output" / "earthquakes_12k.json"
DEFAULT_OUT_PATH = HERE / "scale_12k_results.json"
TOKENIZER_NAMES = ("o200k_base", "cl100k_base", "r50k_base")


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_or_fetch_usgs_12k(cache_path: Path) -> tuple[dict, dict]:
    """Load cached USGS 12,500 GeoJSON or download it; always validate."""
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    meta_path = cache_path.with_suffix(".meta.json")

    if cache_path.exists():
        raw = cache_path.read_bytes()
        if meta_path.exists():
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            fetched_at_utc = meta.get("fetched_at_utc") or datetime.fromtimestamp(
                cache_path.stat().st_mtime, timezone.utc
            ).isoformat()
            expected_sha = meta.get("sha256")
            actual_sha = hashlib.sha256(raw).hexdigest()
            if expected_sha and actual_sha != expected_sha:
                raise ValueError(
                    f"Checksum mismatch for {cache_path}: expected {expected_sha}, got {actual_sha}"
                )
        else:
            fetched_at_utc = datetime.fromtimestamp(
                cache_path.stat().st_mtime, timezone.utc
            ).isoformat()
    else:
        request = Request(
            USGS_12K_URL,
            headers={"User-Agent": "mini-format-reproducible-benchmark/1.0"},
        )
        with urlopen(request, timeout=120) as response:
            raw = response.read()
        cache_path.write_bytes(raw)
        fetched_at_utc = datetime.now(timezone.utc).isoformat()

    digest = hashlib.sha256(raw).hexdigest()
    document = json.loads(raw)
    features = document.get("features")
    if not isinstance(features, list) or len(features) < 12500:
        raise ValueError(
            f"Expected >= 12500 features in {cache_path}, got {len(features) if isinstance(features, list) else type(features)}"
        )
    ids = [feature["id"] for feature in features]
    unique_ids = len(set(ids))
    if unique_ids != len(features):
        raise ValueError(f"Duplicate feature IDs in {cache_path}: {unique_ids} != {len(features)}")

    if not meta_path.exists():
        meta_path.write_text(
            json.dumps(
                {
                    "url": USGS_12K_URL,
                    "fetched_at_utc": fetched_at_utc,
                    "sha256": digest,
                    "bytes": len(raw),
                    "records": len(features),
                    "unique_ids": unique_ids,
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )

    info = {
        "id": "earthquakes_12k",
        "title": "USGS earthquake observations (>12k real GeoJSON)",
        "url": USGS_12K_URL,
        "cache_path": cache_path.relative_to(ROOT).as_posix(),
        "fetched_at_utc": fetched_at_utc,
        "sha256": digest,
        "bytes": len(raw),
        "records": len(features),
        "unique_ids": unique_ids,
    }
    return document, info


def _pct_saving(candidate: int, baseline: int) -> float:
    return round(100.0 * (1.0 - candidate / baseline), 2)


def _summarize_v2_header(header_line: str) -> dict:
    parts = header_line.split("|")
    flags = {}
    for cell in parts[1:]:
        k, _, v = cell.partition("=")
        if k in ("s", "tl", "b", "z"):
            flags[k] = v
        elif k in ("d", "p", "dt", "e"):
            flags[f"{k}_count"] = len(json.loads(v))
    return {"header_bytes": len(header_line.encode("utf-8")), "flags": flags}


def benchmark_earthquakes_12k(
    document: dict,
    source_info: dict,
    tokenizers: dict,
    node_bin: str | None,
) -> dict:
    n_records = source_info["records"]
    contract = infer_contract([document], prefix="earthquakes_12k")
    mini_schema = compact(contract)

    # Flattening variants (exact same logic as benchmark/public/run.py)
    flat_variants = {
        "arrays_as_json_cells": flatten(document, "features"),
        "arrays_as_indexed_columns": flatten(document, "features", expand_arrays=True),
    }

    csv_variants: dict[str, str] = {}
    for name, (flat_doc, schema) in flat_variants.items():
        csv_text = csv_encode(flat_doc, schema)
        restored_csv = csv_decode(csv_text, schema)
        assert equivalent(document, restored_csv), f"CSV ({name}) round-trip failed on earthquakes_12k"
        csv_variants[name] = csv_text

    # Official TOON v4.1.1 via node bridge (one document per call to keep stdin bounded)
    toon_raw_text = None
    toon_flat_variants: dict[str, str] = {}
    bridge = HERE / "toon.mjs"
    if node_bin and bridge.is_file():
        res_raw = toon_batch([document], bridge, node_bin)[0]
        assert equivalent(document, res_raw["decoded"]), "Official TOON (raw) round-trip failed on earthquakes_12k"
        toon_raw_text = res_raw["text"]
        for name, (flat_doc, schema) in flat_variants.items():
            res_flat = toon_batch([flat_doc], bridge, node_bin)[0]
            assert equivalent(
                document, unflatten(res_flat["decoded"], schema)
            ), f"Official TOON flat ({name}) round-trip failed on earthquakes_12k"
            toon_flat_variants[name] = res_flat["text"]

    # Shared lossless standard baselines (validated BEFORE counting tokens)
    json_compact_text = compact(document)
    assert equivalent(document, json.loads(json_compact_text)), "json_compact round-trip failed"

    json_pretty_text = json.dumps(document, ensure_ascii=False, indent=2, allow_nan=False)
    assert equivalent(document, json.loads(json_pretty_text)), "json_pretty round-trip failed"

    yaml_text = yaml.safe_dump(
        document, allow_unicode=True, sort_keys=False, default_flow_style=False, width=10**6
    ).rstrip("\n")
    assert equivalent(document, yaml.safe_load(yaml_text)), "yaml round-trip failed"

    xml_text = xml_encode(document)
    assert equivalent(document, xml_decode(xml_text)), "xml round-trip failed"

    mini_v1_text = encode(document, contract, version=1)
    assert equivalent(document, decode(mini_v1_text, contract)), "mini_v1 round-trip failed"

    json_pos_text = competitors.json_positional_encode(document, "earthquakes_12k")
    assert equivalent(
        document, competitors.json_positional_decode(json_pos_text, "earthquakes_12k", document)
    ), "json_positional round-trip failed"

    # Real Python timings for .mini (domain/2) using primary o200k_base tokenizer
    primary_tok = tokenizers["o200k_base"]
    t_enc_start = time.perf_counter()
    v2_primary_text = encode_v2(document, contract, token_counter=primary_tok.count)
    encode_v2_ms = (time.perf_counter() - t_enc_start) * 1000.0

    t_dec_start = time.perf_counter()
    v2_primary_restored = decode(v2_primary_text, contract)
    decode_v2_ms = (time.perf_counter() - t_dec_start) * 1000.0
    assert equivalent(document, v2_primary_restored), "mini_v2 primary round-trip failed"

    timings = {
        "encode_v2_ms": round(encode_v2_ms, 2),
        "decode_v2_ms": round(decode_v2_ms, 2),
        "encode_rows_per_sec": round(n_records / (encode_v2_ms / 1000.0), 1),
        "decode_rows_per_sec": round(n_records / (decode_v2_ms / 1000.0), 1),
    }

    by_tokenizer: dict[str, dict] = {}
    for tok_name, tok in tokenizers.items():
        # Adaptive .mini (domain/2) for this vocabulary
        if tok_name == "o200k_base":
            mini_v2_text = v2_primary_text
        else:
            mini_v2_text = encode_v2(document, contract, token_counter=tok.count)
            assert equivalent(document, decode(mini_v2_text, contract)), f"mini_v2 ({tok_name}) round-trip failed"

        mini_v2_nofact_text = encode_v2(
            document, contract, shared=False, dictionaries=False, token_counter=tok.count
        )
        assert equivalent(
            document, decode(mini_v2_nofact_text, contract)
        ), f"mini_v2_no_fact ({tok_name}) round-trip failed"

        chosen_csv = min(csv_variants, key=lambda name: tok.count(csv_variants[name]))
        csv_schema_text = compact(flat_variants[chosen_csv][1])

        formats_spec: list[tuple[str, str, str]] = [
            ("mini_v2", mini_v2_text, mini_schema),
            ("mini_v2_no_fact", mini_v2_nofact_text, mini_schema),
            ("mini_v1", mini_v1_text, mini_schema),
            ("csv", csv_variants[chosen_csv], csv_schema_text),
            ("json_positional", json_pos_text, mini_schema),
            ("json_compact", json_compact_text, ""),
            ("json_pretty", json_pretty_text, ""),
            ("yaml", yaml_text, ""),
            ("xml", xml_text, ""),
        ]

        chosen_toon = None
        if toon_flat_variants:
            chosen_toon = min(toon_flat_variants, key=lambda name: tok.count(toon_flat_variants[name]))
            sel_schema = flat_variants[chosen_toon][1]
            toon_schema = {
                **sel_schema,
                "columns": [
                    {k: v for k, v in col.items() if k != "csv_type"}
                    for col in sel_schema["columns"]
                ],
            }
            formats_spec.append(("toon_flat", toon_flat_variants[chosen_toon], compact(toon_schema)))
        if toon_raw_text is not None:
            formats_spec.append(("toon", toon_raw_text, ""))

        raw_counts = {}
        for fmt_name, text, schema_text in formats_spec:
            p_tok = tok.count(text)
            s_tok = tok.count(schema_text) if schema_text else 0
            ps_tok = tok.count(schema_text + "\n" + text) if schema_text else p_tok
            raw_counts[fmt_name] = {
                "payload_tokens": p_tok,
                "shared_schema_tokens": s_tok,
                "payload_plus_schema_tokens": ps_tok,
                "bytes": len(text.encode("utf-8")),
                "tokens_per_event": round(p_tok / n_records, 4),
                "roundtrip": True,
            }

        json_base = raw_counts["json_compact"]["payload_tokens"]
        csv_plus_schema_base = raw_counts["csv"]["payload_plus_schema_tokens"]
        for fmt_name, metrics in raw_counts.items():
            metrics["savings_vs_json_compact_pct"] = _pct_saving(metrics["payload_tokens"], json_base)
            metrics["savings_vs_csv_schema_pct"] = _pct_saving(
                metrics["payload_plus_schema_tokens"], csv_plus_schema_base
            )

        v2_p = raw_counts["mini_v2"]["payload_tokens"]
        v2_ps = raw_counts["mini_v2"]["payload_plus_schema_tokens"]
        mini_v2_savings = {
            f"vs_{fmt_name}_pct": _pct_saving(v2_p, m["payload_tokens"])
            for fmt_name, m in raw_counts.items()
            if fmt_name != "mini_v2"
        }
        mini_v2_savings["vs_csv_plus_schema_pct"] = _pct_saving(v2_ps, csv_plus_schema_base)
        if "toon_flat" in raw_counts:
            mini_v2_savings["vs_toon_flat_plus_schema_pct"] = _pct_saving(
                v2_ps, raw_counts["toon_flat"]["payload_plus_schema_tokens"]
            )

        by_tokenizer[tok_name] = {
            "selected_csv_variant": chosen_csv,
            "selected_toon_variant": chosen_toon,
            "mini_v2_header": _summarize_v2_header(mini_v2_text.split("\n", 1)[0]),
            "formats": raw_counts,
            "mini_v2_savings": mini_v2_savings,
        }
        print(
            f"[earthquakes_12k/{tok_name}] mini_v2={v2_p:,} ({v2_p / n_records:.2f} tok/event, "
            f"{mini_v2_savings['vs_json_compact_pct']:+.2f}% vs JSON compact, "
            f"{mini_v2_savings['vs_csv_plus_schema_pct']:+.2f}% vs CSV+schema)",
            flush=True,
        )

    return {
        "source": source_info,
        "schema_id": contract["schema_id"],
        "record_fields": len(contract["record_fields"]),
        "timings": timings,
        "all_roundtrips_passed": True,
        "by_tokenizer": by_tokenizer,
    }


def benchmark_domains_scale(tokenizers: dict, scales: tuple[int, ...] = (100, 1000)) -> dict:
    prefixes = list(domain_defs.BASE.keys())
    results_by_scale: dict[str, dict] = {}

    for n in scales:
        per_tokenizer: dict[str, dict] = {}
        for tok_name, tok in tokenizers.items():
            domain_rows: dict[str, dict] = {}
            total_json = 0
            total_v2 = 0
            total_v2_schema = 0

            for prefix in prefixes:
                doc = domain_defs.expand(prefix, n)
                contract = infer_contract([doc], prefix=prefix)
                schema_text = compact(contract)
                json_text = compact(doc)
                v2_text = encode_v2(doc, contract, token_counter=tok.count)
                restored = decode(v2_text, contract)
                assert equivalent(doc, restored), f"Domain {prefix} (n={n}, {tok_name}) round-trip failed"

                j_tok = tok.count(json_text)
                v2_tok = tok.count(v2_text)
                s_tok = tok.count(schema_text)
                v2_ps_tok = tok.count(schema_text + "\n" + v2_text)

                total_json += j_tok
                total_v2 += v2_tok
                total_v2_schema += v2_ps_tok

                if n == 100:
                    domain_rows[prefix] = {
                        "json_compact_tokens": j_tok,
                        "mini_v2_tokens": v2_tok,
                        "saving_pct": _pct_saving(v2_tok, j_tok),
                        "saving_plus_schema_pct": _pct_saving(v2_ps_tok, j_tok),
                        "roundtrip": True,
                    }
                else:
                    domain_rows[prefix] = {
                        "json_compact_tokens": j_tok,
                        "mini_v2_tokens": v2_tok,
                        "shared_schema_tokens": s_tok,
                        "mini_v2_plus_schema_tokens": v2_ps_tok,
                        "saving_pct": _pct_saving(v2_tok, j_tok),
                        "saving_plus_schema_pct": _pct_saving(v2_ps_tok, j_tok),
                        "roundtrip": True,
                    }

            savings_list = [(p, d["saving_pct"]) for p, d in domain_rows.items()]
            savings_ps_list = [(p, d["saving_plus_schema_pct"]) for p, d in domain_rows.items()]
            min_dom, min_sav = min(savings_list, key=lambda item: item[1])
            max_dom, max_sav = max(savings_list, key=lambda item: item[1])
            min_ps_dom, min_ps_sav = min(savings_ps_list, key=lambda item: item[1])
            max_ps_dom, max_ps_sav = max(savings_ps_list, key=lambda item: item[1])

            summary = {
                "domains_count": len(prefixes),
                "records_per_domain": n,
                "total_records": len(prefixes) * n,
                "all_roundtrips_passed": True,
                "total_json_compact_tokens": total_json,
                "total_mini_v2_tokens": total_v2,
                "total_mini_v2_plus_schema_tokens": total_v2_schema,
                "weighted_saving_pct": _pct_saving(total_v2, total_json),
                "weighted_saving_plus_schema_pct": _pct_saving(total_v2_schema, total_json),
                "mean_saving_pct": round(sum(s for _, s in savings_list) / len(savings_list), 2),
                "mean_saving_plus_schema_pct": round(
                    sum(s for _, s in savings_ps_list) / len(savings_ps_list), 2
                ),
                "min_domain": min_dom,
                "min_saving_pct": min_sav,
                "max_domain": max_dom,
                "max_saving_pct": max_sav,
                "min_domain_plus_schema": min_ps_dom,
                "min_saving_plus_schema_pct": min_ps_sav,
                "max_domain_plus_schema": max_ps_dom,
                "max_saving_plus_schema_pct": max_ps_sav,
                "domains_ge_30pct": sum(1 for _, s in savings_list if s >= 30.0),
                "domains_ge_30pct_plus_schema": sum(1 for _, s in savings_ps_list if s >= 30.0),
            }
            per_tokenizer[tok_name] = {"summary": summary, "domains": domain_rows}
            print(
                f"[domains n={n}/{tok_name}] total_records={summary['total_records']:,} "
                f"weighted={summary['weighted_saving_pct']:+.2f}% mean={summary['mean_saving_pct']:+.2f}% "
                f"min={min_dom}({min_sav:+.2f}%) max={max_dom}({max_sav:+.2f}%) "
                f">=30%: {summary['domains_ge_30pct']}/14",
                flush=True,
            )

        results_by_scale[f"n_{n}"] = per_tokenizer

    return results_by_scale


def _is_flat_scalar_dict(obj: object) -> bool:
    return (
        isinstance(obj, dict)
        and 0 < len(obj) <= 9
        and all(not isinstance(v, (dict, list)) for v in obj.values())
    )


def _format_json(obj: object, level: int = 0) -> str:
    if _is_flat_scalar_dict(obj):
        return json.dumps(obj, ensure_ascii=False)
    if isinstance(obj, dict):
        if not obj:
            return "{}"
        pad = "  " * (level + 1)
        items = [
            f"{pad}{json.dumps(k, ensure_ascii=False)}: {_format_json(v, level + 1)}"
            for k, v in obj.items()
        ]
        return "{\n" + ",\n".join(items) + "\n" + ("  " * level) + "}"
    if isinstance(obj, list):
        return json.dumps(obj, ensure_ascii=False)
    return json.dumps(obj, ensure_ascii=False)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=DEFAULT_CACHE_PATH)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT_PATH)
    parser.add_argument("--node", default="node")
    args = parser.parse_args()

    vocab_local.preparar_cache(list(TOKENIZER_NAMES))
    tokenizers = {name: get_tokenizer(name) for name in TOKENIZER_NAMES}
    node_bin = shutil.which(args.node)
    if not node_bin:
        raise RuntimeError(f"Node executable '{args.node}' not found; required for official TOON benchmark")

    document, source_info = load_or_fetch_usgs_12k(args.cache)
    eq_report = benchmark_earthquakes_12k(document, source_info, tokenizers, node_bin)
    domains_report = benchmark_domains_scale(tokenizers, scales=(100, 1000))

    report = {
        "methodology_version": 1,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "python": platform.python_version(),
        "tiktoken": version("tiktoken"),
        "tokenizers": {name: tok.backend for name, tok in tokenizers.items()},
        "toon": {"implementation": "official vendored reference", "package_version": "4.1.1", "spec_version": "4.1"},
        "implementation_sha256": {
            "run_scale_12k.py": file_sha256(Path(__file__)),
            "baselines.py": file_sha256(HERE / "baselines.py"),
            "domains.py": file_sha256(ROOT / "benchmark" / "domains.py"),
            "src/minifmt/domain.py": file_sha256(ROOT / "src" / "minifmt" / "domain.py"),
        },
        "earthquakes_12k": eq_report,
        "domains_scale": domains_report,
    }

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(_format_json(report) + "\n", encoding="utf-8")
    print(f"Wrote {args.out} ({args.out.stat().st_size:,} bytes)", flush=True)


if __name__ == "__main__":
    main()
