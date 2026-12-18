"""Unified command-line interface for AquaDiff-Bench v1.1."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

from . import __version__
from .core import Tools, evaluate_batch, evaluate_structured, get_system_catalog


def _cmd_info(_args: argparse.Namespace) -> int:
    tools = Tools()
    try:
        cat = get_system_catalog(tools, include_points=False)
        print(f"AquaDiff-Bench v{__version__}")
        print(f"  Database   : {tools.db_path}")
        print(f"  Solubility : {tools.sat_path}")
        print(f"  Registry   : {cat['registry_fp']} ({tools.registry_dir})")
        print(f"  Records    : {cat['total_records']} records across {cat['total_lineages']} lineages")
        print("-" * 76)
        for s in cat["systems"]:
            print(
                f"  {s['system']:<10} | n={s['n_records']:>3} ({s['n_lineages']:>2} lin) "
                f"| T=[{s['domain_T'][0]}, {s['domain_T'][1]}] K "
                f"| c=[{s['domain_c'][0]}, {s['domain_c'][1]}] M "
                f"| {s['model']} (CV MdAPE {s['cv_mdape_percent']}%)"
            )
    finally:
        tools.close()
    return 0


def _cmd_query(args: argparse.Namespace) -> int:
    tools = Tools()
    try:
        res = evaluate_structured(
            tools,
            system=args.system,
            temperature=args.T,
            concentration=args.c,
            temperature_unit=args.T_unit,
            concentration_unit=args.c_unit,
        )
        if args.json:
            print(json.dumps(res, indent=2, ensure_ascii=False))
            return 0
        f = res["final"]
        route = (res.get("route_result") or {}).get("route", "unknown")
        print(f"System : {args.system}  |  Input: T={args.T} {args.T_unit}, c={args.c} {args.c_unit}")
        print(f"Route  : {route}  ({res['latency_ms']} ms)")
        if f["answer_type"] == "value":
            print(f"Value  : D = {f['diffusion_1e9_m2_s']} x 10^-9 m^2/s")
            print(f"Source : [{f['source_type']}] {f['source_reference']}")
        else:
            print(f"Result : {f['answer_type'].upper()}")
        if f.get("notes"):
            print(f"Notes  : {f['notes']}")
    finally:
        tools.close()
    return 0


def _cmd_batch(args: argparse.Namespace) -> int:
    in_path = Path(args.input)
    with open(in_path, encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
    tools = Tools()
    try:
        out = evaluate_batch(tools, rows)
    finally:
        tools.close()

    summary = out["summary"]
    print(
        f"Evaluated {summary['total']} conditions in {summary['runtime_ms']} ms | "
        f"DB hit: {summary['db_hit']}, ML: {summary['ml']}, "
        f"Sat-clamped: {summary['saturation_clamp']}, Refusal: {summary['refusal']}"
    )
    if args.output:
        out_path = Path(args.output)
        if out_path.suffix.lower() == ".json":
            out_path.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
        else:
            fieldnames = [
                "id",
                "system",
                "temperature_K",
                "concentration_mol_L",
                "route",
                "answer_type",
                "diffusion_1e9_m2_s",
                "source_type",
                "source_reference",
                "saturation_clamped",
                "supersaturation_advisory",
                "notes",
            ]
            with open(out_path, "w", encoding="utf-8", newline="") as fh:
                writer = csv.DictWriter(fh, fieldnames=fieldnames)
                writer.writeheader()
                for r in out["results"]:
                    writer.writerow({k: r.get(k, "") for k in fieldnames})
        print(f"Saved output to {out_path}")
    return 0


def _cmd_web(args: argparse.Namespace) -> int:
    from .web.server import run_server

    run_server(
        host=args.host,
        port=args.port,
        base_url=args.base_url,
        model=args.model,
        api_key=args.api_key,
        open_browser=not args.no_browser,
    )
    return 0


def _cmd_desktop(args: argparse.Namespace) -> int:
    from .desktop import launch_desktop

    return launch_desktop(
        base_url=args.base_url,
        model=args.model,
        api_key=args.api_key,
        self_test=args.self_test,
    )


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="aquadiff",
        description="AquaDiff-Bench v1.1 — Auditable aqueous electrolyte diffusion CLI & Web Workbench.",
    )
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = ap.add_subparsers(dest="command", required=True)

    p_info = sub.add_parser("info", help="Display frozen database, solubility, and ML registry metadata.")
    p_info.set_defaults(func=_cmd_info)

    p_q = sub.add_parser("query", help="Run a zero-LLM deterministic diffusion query.")
    p_q.add_argument("--system", "-s", required=True, help="Electrolyte system (NaCl-H2O, KCl-H2O, LiCl-H2O, CaCl2-H2O).")
    p_q.add_argument("--T", type=float, required=True, help="Temperature value.")
    p_q.add_argument("--T-unit", default="K", help="Temperature unit: K, C, or F (default: K).")
    p_q.add_argument("--c", type=float, required=True, help="Concentration value.")
    p_q.add_argument("--c-unit", default="mol/L", help="Concentration unit: mol/L, mmol/L, g/L, etc. (default: mol/L).")
    p_q.add_argument("--json", action="store_true", help="Emit full structured audit JSON.")
    p_q.set_defaults(func=_cmd_query)

    p_b = sub.add_parser("batch", help="Evaluate a CSV table of conditions through the deterministic router.")
    p_b.add_argument("input", help="Input CSV path (columns: system/Salt, T_K or T_C, c_mol_L or Cd_mol_L).")
    p_b.add_argument("-o", "--output", default=None, help="Output CSV or JSON path.")
    p_b.set_defaults(func=_cmd_batch)

    p_w = sub.add_parser("web", help="Launch the AquaDiff-Bench interactive Web Workbench.")
    p_w.add_argument("--host", default="127.0.0.1")
    p_w.add_argument("--port", type=int, default=8317)
    p_w.add_argument("--base-url", default="http://127.0.0.1:1234/v1")
    p_w.add_argument("--model", default="qwen3-4b-instruct-2507")
    p_w.add_argument("--api-key", default=None)
    p_w.add_argument("--no-browser", action="store_true")
    p_w.set_defaults(func=_cmd_web)

    p_d = sub.add_parser("desktop", help="Launch AquaDiff-Bench in a standalone native desktop window.")
    p_d.add_argument("--base-url", default="http://127.0.0.1:1234/v1")
    p_d.add_argument("--model", default="qwen3-4b-instruct-2507")
    p_d.add_argument("--api-key", default=None)
    p_d.add_argument("--self-test", action="store_true")
    p_d.set_defaults(func=_cmd_desktop)

    return ap


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


def web_main() -> int:
    return main(["web", *sys.argv[1:]])


if __name__ == "__main__":
    raise SystemExit(main())
