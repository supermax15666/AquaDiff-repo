"""Recompute four sets of 57 water fluxes from D and membrane inputs (Note S4).

Uses only Python 3.10+ standard-library modules. With no arguments, reads
the sibling FO_flux_ABCE_57_conditions.csv. Use --out NEW.csv to export the
check without overwriting an existing file. The archived flux is consulted
only after solving the draw-side ECP equation. Numerical agreement tests
reproducibility under the stated physical assumptions.
"""
import argparse
import csv
from pathlib import Path
from math import exp, isfinite

DEFAULT = Path(__file__).with_name("FO_flux_ABCE_57_conditions.csv")
LIMIT_LMH = 1.8e-7
R = 0.08314462618  # L bar / (mol K)


def solve(row, arm):
    A, B, temp, c, cf, u, dh, length = (float(row[key]) for key in (
        "A_LMH_bar", "B_LMH", "T_K", "Cd_mol_L", "Cf_mol_L", "u_m_s", "dh_m", "L_m"))
    if cf != 0:
        raise ValueError("The reduction used here requires a pure-water feed.")
    D = float(row[f"D_{arm}_1e9_m2_s"]) * 1e-9  # m2/s
    S = float(row["S_um"]) * 1e-6  # m
    if not all(isfinite(x) and x > 0 for x in (A, B, temp, c, u, dh, length, D, S)):
        raise ValueError("Unexpected input in " + row["Condition_ID"])
    k = 1.85 * (u * dh**2 / (D * length))**0.33 * D / dh  # m/s
    drive = A * 2 * R * temp * c  # LMH

    def residual(J):
        j = J / 3.6e6  # LMH to m/s
        a = exp(-j * S / D)
        return J + B * (1 - a) - drive * exp(-j * (S / D + 1 / k))

    lo, hi = 0.0, drive
    if not (residual(lo) < 0 <= residual(hi)):
        raise ValueError("Unbracketed root")
    for _ in range(90):
        mid = (lo + hi) / 2
        if residual(mid) > 0:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2, k


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, nargs="?", default=DEFAULT)
    parser.add_argument("--out", type=Path, help="New CSV, never overwrites a file")
    args = parser.parse_args()
    with args.source.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    if len(rows) != 57 or len({r["Condition_ID"] for r in rows}) != 57:
        raise ValueError("Expected the 57 distinct conditions of the audited release.")
    checks = []
    for arm in "ABCE":
        for row in rows:
            flux, k = solve(row, arm)
            archived = float(row[f"Jw_{arm}_LMH"])
            if not all(isfinite(x) and x > 0 for x in (flux, archived)):
                raise ValueError("Invalid flux")
            checks.append(dict(condition=row["Condition_ID"], study=row["Study"],
                               arm=arm, k_m_s=k, archived_LMH=archived,
                               solved_LMH=flux, abs_diff_LMH=abs(flux-archived)))
    if args.out:
        with args.out.open("x", encoding="utf-8-sig", newline="") as dest:
            writer = csv.DictWriter(dest, fieldnames=list(checks[0]))
            writer.writeheader()
            writer.writerows(checks)
    for arm in "ABCE":
        errors = [r["abs_diff_LMH"] for r in checks if r["arm"] == arm]
        print(f"Arm {arm}: n={len(errors)}, max absolute difference {max(errors):.10g} LMH")
    worst = max(checks, key=lambda r: r["abs_diff_LMH"])
    passed = sum(r["abs_diff_LMH"] < LIMIT_LMH for r in checks)
    print(f"{passed}/{len(checks)} below {LIMIT_LMH:g} LMH, max {worst['abs_diff_LMH']:.10g} LMH")
    if passed != 228:
        raise SystemExit(f"Flux check failed. Largest discrepancy: {worst}")


if __name__ == "__main__":
    main()
