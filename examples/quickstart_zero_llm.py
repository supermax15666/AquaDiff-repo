"""Zero-LLM quickstart demonstrating all canonical AquaDiff-Bench v1.1 routes."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from aquadiff import Tools, evaluate_structured


CASES = [
    ("1. Curated DB Hit (unit conversion °C -> K)", "NaCl-H2O", 25.0, "C", 1.0, "mol/L"),
    ("2. Frozen ML In-Domain Prediction", "NaCl-H2O", 50.0, "C", 1.5, "mol/L"),
    ("3. Supersaturation Clamp -> Frozen ML", "KCl-H2O", 298.15, "K", 6.0, "mol/L"),
    ("4. Metastable Supersaturated DB Hit (unclamped)", "KCl-H2O", 293.0, "K", 4.45, "mol/L"),
    ("5. Out-of-Domain Structured Refusal", "LiCl-H2O", 250.0, "K", 2.0, "mol/L"),
    ("6. Density-Dependent Unit Refusal (wt%)", "NaCl-H2O", 298.15, "K", 10.0, "wt_percent"),
]


def main() -> None:
    tools = Tools()
    try:
        for title, sysid, T, Tu, c, cu in CASES:
            res = evaluate_structured(tools, sysid, T, c, temperature_unit=Tu, concentration_unit=cu)
            route = (res.get("route_result") or {}).get("route", "unknown")
            f = res["final"]
            print(f"\n=== {title} ===")
            print(f"  Route  : {route} ({res['latency_ms']} ms)")
            if f["answer_type"] == "value":
                print(f"  Result : D = {f['diffusion_1e9_m2_s']} x 10^-9 m^2/s")
                print(f"  Source : [{f['source_type']}] {f['source_reference']}")
            else:
                print(f"  Result : {f['answer_type'].upper()}")
            if f.get("notes"):
                print(f"  Notes  : {f['notes']}")
    finally:
        tools.close()


if __name__ == "__main__":
    main()
