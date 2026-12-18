# AquaDiff-Bench Benchmark Data Sets

This directory contains the frozen, FAIR-compliant benchmark question suites,
anti-contamination manifests, and solubility reference tables accompanying
**AquaDiff-Bench v1.1** (licensed under [CC BY 4.0](../DATA_LICENSE.md)).

## Benchmark Tiers

| Tier | File(s) | Conditions | Purpose |
|---|---|---|---|
| **Curated Experimental Archive** | `../assets/db/experimental_records.duckdb` | 785 records (45 lineages, 4 systems) | Primary literature truth table (`NaCl–H2O`, `KCl–H2O`, `LiCl–H2O`, `CaCl2–H2O`) |
| **In-Pool Benchmark Suite** | `four_system_all_questions.jsonl`, `four_system_questions.jsonl` | 642 full / 240 sensitivity | Cross-arm accuracy, calibration, and repeat-stability evaluation |
| **External Prospective Sealed Set** | `external_questions.jsonl`, `external_audit_log.csv`, `SEAL.md` | 64 (48 in-domain + 16 OOD) | Prospective generalization & out-of-domain refusal test from post-freeze primary sources |
| **Adversarial & Edge-Case Challenge Suite** | `challenge_set_v2_frozen.json` | 54 | Unit conversion, density-dependent unit refusal, unsupported salts, supersaturation clamping, and metastable disclosure |
| **Downstream FO Engineering Case Study** | `../examples/fo_case_study/FO_flux_ABCE_57_conditions.csv` | 57 (49 Wang 2019 + 8 Ma 2023) | End-to-end forward-osmosis water-flux propagation ($J_w$) across Arms A, B, C, and E |
| **Equilibrium Solubility Anchor Table** | `solubility_CRC92_v2.csv` / `../assets/solubility/solubility_frozen.json` | 48 anchor points (273.15–373.15 K) | Equilibrium saturation $c_{\text{sat}}(T)$ interpolation ($\tau = 1\%$) |
| **Frozen Prompt Families** | `prompt_families_frozen.json` | 5 families | Reproducible prompt templates used across Arms A–C |

## Integrity & Anti-Contamination

- SHA-256 checksums for every frozen dataset and model file are recorded in [`../SHA256SUMS.txt`](../SHA256SUMS.txt).
- In accordance with [`datasets/SEAL.md`](datasets/SEAL.md), external prospective gold labels are kept sealed from training pipelines and verified strictly through frozen manifests (`external_manifest.json` and `external_audit_log.csv`).

## External input versions

| Version | Inputs in `datasets/` | Use |
|---|---|---|
| v1.0 | `external_questions.jsonl`, `external_audit_log.csv`, `external_manifest.json`, `analysis_sets_external.json` and `SEAL.md` | Unchanged historical 64-question evaluation of A, C, D and E. Arm B did not participate in the external evaluation. |
| v1.1 | `external_questions_v1.1.jsonl`, `external_audit_log_v1.1.csv`, `external_manifest_v1.1.json` and `analysis_sets_external_v1.1.json` | Post-evaluation input correction and documented concentration bases. Baseline for future extensions and external validation. |

Dataset versions are separate from software releases and the Frozen v1 / Repaired R2 pipeline labels. Do not overwrite previous inputs. Create a new numbered file set with parent hashes, a changelog entry and new checksums. Pin the dataset version for every evaluation. Keep reference answers in a separate evaluator and join by the version-specific question ID. The old-to-new ID map is in the audit CSV. Do not present v1.1 as a new prospective evaluation or silently reuse an old prediction for a changed input.

`concentration_basis` is `c20` for the 20 fixed-density reference conditions, `source_table_molarity` for the corrected NaCl condition and `source_reported_molarity` for the other 43. `reference_temp_C` is 20 for c20 and otherwise unset (JSON null or blank CSV). Measurement temperature is always `temperature_K`. No conversion to measurement-temperature molarity was inferred. The original prompts are retained except for the single NaCl correction. Read the structured metadata when interpreting concentrations.

See [the revision log](CHANGELOG.md) and [checksums](../SHA256SUMS.txt). The near-duplicate thresholds in the historical manifest are dataset-screening criteria. Online DuckDB routing uses exact equality on system, temperature and molarity after unit conversion.
