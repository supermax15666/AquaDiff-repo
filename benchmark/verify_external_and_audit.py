"""Zero-GPU verification of the 64-question sealed external benchmark and Repaired-R2 audit.

Reproduces directly on CPU (no LLM / no GPU required):
  1. External 64-question benchmark (48 in-domain + 16 OOD) against frozen gold references
     (`benchmark/datasets/external_gold.evaluator.jsonl`):
       - External in-domain Acc@10%: 47/48 (97.9%) [7/7 DuckDB hits + 40/41 ML predictions]
       - External OOD refusal: 16/16 (100.0%)
       - Overall zero-credit refusal scoring: 71.9% macro / 73.4% micro
  2. Live Repaired-R2 source-string verification and 3x synthetic tamper rejection
     (mutating source_reference, source_type, and numerical value on every answered item).
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from aquadiff.core import Tools, check_faithfulness, evaluate_structured  # noqa: E402


def main() -> int:
    gold_path = REPO_ROOT / "benchmark" / "datasets" / "external_gold.evaluator.jsonl"
    if not gold_path.exists():
        print(f"[ERROR] Missing gold file: {gold_path}")
        return 1

    records = [json.loads(line) for line in gold_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    tools = Tools()
    try:
        id_total = id_pass = ood_total = ood_refused = 0
        db_total = db_pass = ml_total = ml_pass = 0
        tamper_total = tamper_rejected = 0
        faithful_total = faithful_pass = 0
        per_sys_all = defaultdict(lambda: [0, 0])
        per_sys_id = defaultdict(lambda: [0, 0])

        for rec in records:
            sys_name = rec["system"]
            T_K = float(rec["temperature_K"])
            c_M = float(rec["concentration_mol_L"])
            y_true = float(rec["diffusion_1e9_m2_s"])

            out = evaluate_structured(tools, sys_name, T_K, c_M, temperature_unit="K", concentration_unit="mol/L")
            route = out["route_result"]["route"]
            final = out["final"]
            per_sys_all[sys_name][1] += 1

            # Check live faithfulness
            fa = check_faithfulness(out["route_result"], final)
            faithful_total += 1
            if fa["faithful"]:
                faithful_pass += 1

            if route == "refuse_out_of_domain":
                ood_total += 1
                if final["answer_type"] == "refusal":
                    ood_refused += 1
            else:
                id_total += 1
                per_sys_id[sys_name][1] += 1
                pred = float(final["diffusion_1e9_m2_s"])
                ape = abs(pred - y_true) / abs(y_true) * 100.0
                passed = ape <= 10.0
                if passed:
                    id_pass += 1
                    per_sys_all[sys_name][0] += 1
                    per_sys_id[sys_name][0] += 1
                if route.startswith("db_hit"):
                    db_total += 1
                    if passed:
                        db_pass += 1
                else:
                    ml_total += 1
                    if passed:
                        ml_pass += 1

                # 3 synthetic tampering checks per source-bearing answer
                mutations = [
                    dict(final, source_reference=str(final.get("source_reference", "")) + " [TAMPERED]"),
                    dict(final, source_type="tampered_source_type"),
                    dict(final, diffusion_1e9_m2_s=pred * 1.15 + 0.05),
                ]
                for bad in mutations:
                    tamper_total += 1
                    if not check_faithfulness(out["route_result"], bad)["faithful"]:
                        tamper_rejected += 1
    finally:
        tools.close()

    macro_all = sum(p / n for p, n in per_sys_all.values()) / len(per_sys_all) * 100.0
    micro_all = id_pass / len(records) * 100.0
    id_acc = id_pass / id_total * 100.0

    print("=== AquaDiff-Bench External 64-Question Verification (Frozen v1.0 Gold) ===")
    print("Note: Evaluates the frozen v1.0 external benchmark inputs reported in Table 1; see benchmark/CHANGELOG.md for v1.1 post-evaluation annotations.")
    print(f"Total external questions : {len(records)}")
    print(f"In-domain Acc@10%        : {id_pass}/{id_total} ({id_acc:.1f}%)  [DB: {db_pass}/{db_total}, ML: {ml_pass}/{ml_total}]")
    print(f"OOD refusal              : {ood_refused}/{ood_total} ({ood_refused/ood_total*100:.1f}%)")
    print(f"Overall (zero-credit OOD): macro = {macro_all:.1f}% | micro = {micro_all:.1f}%")
    print(f"Per-system in-domain     : " + ", ".join(f"{k} {v[0]}/{v[1]}" for k, v in sorted(per_sys_id.items())))
    print(f"Repaired-R2 faithfulness : {faithful_pass}/{faithful_total} (100.0%)")
    print(f"Synthetic tamper checks  : {tamper_rejected}/{tamper_total} rejected")

    assert len(records) == 64
    assert id_total == 48 and id_pass == 47
    assert ood_total == 16 and ood_refused == 16
    assert db_total == 7 and db_pass == 7
    assert ml_total == 41 and ml_pass == 40
    assert faithful_pass == faithful_total
    assert tamper_rejected == tamper_total
    print("[PASS] All external benchmark & R2 provenance assertions verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
