"""Reproduce all verified 57-condition FO water-flux metrics and cross-check live Arm E routing."""

from __future__ import annotations

import csv
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from aquadiff import Tools, evaluate_structured


def _metrics(preds: list[float], refs: list[float]) -> dict[str, float]:
    n = len(preds)
    abs_err = [abs(p - r) for p, r in zip(preds, refs)]
    rel_err = [abs(p - r) / abs(r) * 100.0 for p, r in zip(preds, refs)]
    mae = sum(abs_err) / n
    rmse = math.sqrt(sum(e * e for e in abs_err) / n)
    acc10 = sum(1 for e in rel_err if e <= 10.0) / n * 100.0
    s_rel = sorted(rel_err)
    mdape = s_rel[n // 2] if n % 2 else 0.5 * (s_rel[n // 2 - 1] + s_rel[n // 2])
    return {"MAE": mae, "RMSE": rmse, "MdAPE": mdape, "Acc10": acc10}


def main() -> None:
    csv_path = Path(__file__).resolve().parent / "FO_flux_ABCE_57_conditions.csv"
    with open(csv_path, encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))

    print(f"Loaded {len(rows)} finalized FO conditions from {csv_path.name}")
    jw_exp = [float(r["Jw_Exp_LMH"]) for r in rows]

    print("\n--- Water Flux Jw vs. Experimental Jw_exp (All 57 Conditions) ---")
    for arm, col in [("Arm A (Qwen3.6-27B)", "Jw_A_LMH"),
                     ("Arm B (kimi-k3)", "Jw_B_LMH"),
                     ("Arm C (Qwen3-8B LoRA)", "Jw_C_LMH"),
                     ("Arm E (AquaDiff-Bench R2)", "Jw_E_LMH")]:
        m = _metrics([float(r[col]) for r in rows], jw_exp)
        print(f"  {arm:<28} | MAE={m['MAE']:5.2f} LMH | RMSE={m['RMSE']:5.2f} LMH | MdAPE={m['MdAPE']:5.2f}% | Acc@10%={m['Acc10']:5.1f}%")

    wang = [r for r in rows if r["Study"] == "Wang2019"]
    print(f"\n--- Wang et al. (2019) Subset ({len(wang)} Conditions) ---")
    for arm, col in [("Arm A", "Jw_A_LMH"), ("Arm B", "Jw_B_LMH"), ("Arm C", "Jw_C_LMH"), ("Arm E", "Jw_E_LMH")]:
        m = _metrics([float(r[col]) for r in wang], [float(r["Jw_Exp_LMH"]) for r in wang])
        hits = sum(1 for r in wang if abs(float(r[col]) - float(r["Jw_Exp_LMH"])) / float(r["Jw_Exp_LMH"]) <= 0.10)
        print(f"  {arm:<8} | RMSE={m['RMSE']:5.2f} LMH | Acc@10%={m['Acc10']:5.1f}% ({hits}/{len(wang)})")

    # Cross-check live AquaDiff-Bench deterministic router against archived D_E_1e9_m2_s
    tools = Tools()
    try:
        max_diff = 0.0
        db_hits = 0
        ml_hits = 0
        for r in rows:
            res = evaluate_structured(
                tools,
                system=f"{r['Salt']}-H2O",
                temperature=float(r["T_K"]),
                concentration=float(r["Cd_mol_L"]),
            )
            route = res["route_result"]["route"]
            if route.startswith("db_hit"):
                db_hits += 1
            elif route == "ml":
                ml_hits += 1
            d_live = float(res["final"]["diffusion_1e9_m2_s"])
            d_arch = float(r["D_E_1e9_m2_s"])
            max_diff = max(max_diff, abs(d_live - d_arch))
        print(f"\n--- Live v1.1 Router Cross-Check vs. Archived Arm E D Values ---")
        print(f"  Routes: {db_hits} DuckDB hits, {ml_hits} frozen ML predictions (total {db_hits + ml_hits}/{len(rows)})")
        print(f"  Max |D_live - D_archived| = {max_diff:.2e} x 10^-9 m^2/s")
    finally:
        tools.close()


if __name__ == "__main__":
    main()
