# Forward Osmosis (FO) Downstream Engineering Case Study (57 Conditions)

This directory contains the finalized 57-condition Forward Osmosis water-flux
validation dataset (`FO_flux_ABCE_57_conditions.csv`) and two verification scripts.

- **49 NaCl–H₂O conditions** from Wang et al. (*Desalination*, 2019; 18–50 °C, 0.5–5.0 mol L⁻¹)
- **8 NaCl–H₂O / KCl–H₂O conditions** from Ma et al. (*Ind. Eng. Chem. Res.*, 2023; 21.85 °C, 0.5–2.0 mol L⁻¹, digitized from Fig. 4)

Four property-query arms are compared:
- **Arm A**: Local base SLM (`Qwen3.6-27B` Q4_K_M)
- **Arm B**: Frontier cloud LLM (`kimi-k3`, 3 repeats per condition; 164/171 valid calls)
- **Arm C**: Domain-fine-tuned LoRA SLM (`Qwen3-8B-Instruct` LoRA r=64)
- **Arm E**: **AquaDiff-Bench Repaired R2** (`Qwen3-4B-Instruct-2507` + deterministic router: 19 DuckDB hits, 38 frozen ML predictions, 100% valid)

Run:
```bash
python examples/fo_case_study/verify_fo_metrics.py
python examples/fo_case_study/verify_fo_equations.py
```

## Reproducing Section S4

The metrics script checks the 57 live Arm E diffusivities and calculates summary errors from archived fluxes. The equations script independently solves the draw-side external concentration polarization model by bisection for each of 228 input rows (57 states × 4 arms). Run it with `--out comparison.csv` to save a new comparison table. It exits with an error if any absolute flux difference is at least 1.8 × 10⁻⁷ LMH. This is a numerical reproduction tolerance, not an experimental uncertainty.

With pure water feed, no hydraulic pressure difference and ideal draw pressure, the residual in LMH is

`J + B (1 − exp(−j S/D)) − A (2 R T c_d) exp(−j (S/D + 1/k))`.

- `J` and `B` are in LMH, `j = J / 3,600,000` in m/s and `A` in LMH/bar.
- `R = 0.08314462618 L bar/(mol K)`, `T` in K and `c_d` in mol/L. The van ’t Hoff factor is 2.
- Convert `D` to m²/s and `S` to m. For velocity `u` in m/s and hydraulic diameter `d_h` and length `L` in m, use `Sh = 1.85 (u d_h²/(D L))^0.33` and `k = Sh D/d_h`. Each arm uses its own diffusivity for both polarization terms.
- The ideal osmotic pressure and transport relations follow Ma et al. (2023), DOI 10.1021/acs.iecr.2c03723, eqs 1, 8–10, 15 and 19–20, with a single diffusivity per condition. The residual is the case-study reduction.
