# AquaDiff-Bench (v1.1)

**Coupling Small Language Models with Deterministic Routers for Auditable Property Queries in Aqueous Electrolytes**

[![Python](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/)
[![CI](https://github.com/supermax15666/AquaDiff-repo/actions/workflows/ci.yml/badge.svg)](https://github.com/supermax15666/AquaDiff-repo/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/Code-MIT-green.svg)](LICENSE)
[![Data: CC BY 4.0](https://img.shields.io/badge/Data-CC%20BY%204.0-lightgrey.svg)](DATA_LICENSE.md)
[![Version](https://img.shields.io/badge/release-v1.1.0-teal.svg)](CITATION.cff)

**AquaDiff-Bench** is a curated aqueous electrolyte mutual-diffusion benchmark, deterministic property-routing engine, and interactive Web Workbench / CLI covering four industrially important binary systems (**NaCl–H₂O**, **KCl–H₂O**, **LiCl–H₂O**, and **CaCl₂–H₂O**).

Unlike unconstrained LLM property queries—which risk silent numerical hallucination, unverified extrapolation, or cross-run stochastic dispersion—AquaDiff-Bench decouples natural-language understanding from physical execution:
1. **Exact lookup on (system, T, c) after unit conversion** against a lineage-annotated DuckDB archive (`785` curated records across `45` primary literature lineages), preserving metastable supersaturated measurements with explicit thermodynamic disclosure.
2. **Equilibrium solubility verification** against a frozen CRC 92nd Edition solubility curve ($c_{\text{sat}}(T)$, tolerance $\tau = 1\%$) with transparent clamping and re-lookup only when an archive miss has `c > 1.01 × c_sat(T)`.
3. **Applicability-domain gating** over a SHA-256-verified frozen ML numerical backend (`registry ffbc8b45...`), returning either an in-domain prediction with verified provenance or a **structured out-of-domain refusal**.
4. **Repaired-R2 faithfulness control**, supporting both **Host-Direct Payload** output (zero Stage-5 transcription drift) and **LLM Transcription + Exact `source_reference` Audit**.

> **Zero-LLM / Zero-GPU Independence:** The local Web Workbench (`Deterministic` and `Batch / FO-57` tabs, plus audited R2 replay in `Chat`), Python API, and `aquadiff` CLI operate **100% locally and offline** without requiring an LLM server, API key, or GPU. Connecting an OpenAI-compatible SLM/LLM endpoint (e.g., local LM Studio, Ollama, or cloud API) is completely optional and used only for free-form natural-language queries in `Chat`.

![AquaDiff-Bench v1.1 Interactive Web Workbench](assets/branding/workbench_preview.png)

---

## Key Features in v1.1

- **Interactive Web Workbench (`aquadiff web`)**:
  - **Chat (Repaired R2 & Dual-Track Audit)**: Clean conversational interface with fail-closed deterministic property routing, bounded non-numeric follow-up discussion, interactive 5-stage pipeline trace (`intent → validate → route → tool_block → final`), toggleable **Host-Direct Payload** vs. **LLM Transcription + R2 Audit**, in-app OpenAI-compatible endpoint configuration, and zero-GPU **Audited R2 Replay**.
  - **Deterministic (Zero-LLM)**: Real-time $(T, c)$ sliders, segmented unit converters (`K / °C / °F`, `mol/L / mmol/L / g/L / wt%`), interactive **Phase-Space $(T, c)$ Map**, **Isotherm $D(c)$** and **Temp Sweep $D(T)$** curves overlaid with curated experimental points and $c_{\text{sat}}(T)$ boundaries, plus one-click **CSV / vector SVG** export.
  - **Batch / FO-57**: Instant CSV upload or one-click **57-condition Forward Osmosis (FO) benchmark** (Wang et al., 2019; Ma et al., 2023) with route filters, proportional distribution bar, row-click phase-space jump, and CSV / JSON audit export.
  - **Minimalist Editorial Workspace**: Collapsible vertical icon rail, collapsible visualization & routing panels with persistent preferences, `Light / Dark / System` theme selector, and instant `English / 中文` language switch.
- **FAIR Benchmark Data Sets (`benchmark/`)**: Complete frozen 642 in-pool questions, 64 original external questions (v1.0) and [corrected v1.1 inputs](benchmark/README.md), 54 adversarial challenge cases, CRC 92nd Ed. solubility anchors, and `SHA256SUMS.txt`.
- **Standard Python Package, CLI, Optional Desktop App & CI (`pyproject.toml`, `.github/workflows/ci.yml`)**: Installable from the repository root via `pip install -e .` (editable mode retains direct access to `assets/`), providing `aquadiff info`, `aquadiff query`, `aquadiff batch`, `aquadiff web`, and `aquadiff desktop`, verified by cross-platform zero-GPU `unittest` CI on Ubuntu and Windows (26 tests). An optional pre-packaged standalone Windows desktop archive (`AquaDiff-Bench-v1.1.0-Windows-x64.zip`) is also provided as a GitHub Release asset for zero-Python usage.

---

## Installation

### Option 1: pip (recommended)

```bash
git clone https://github.com/supermax15666/AquaDiff-repo.git
cd AquaDiff-repo
pip install -e .
```

### Option 2: Conda environment

```bash
conda env create -f environment.yml
conda activate aquadiff-bench
```

### Dependencies

| Package | Version | Purpose |
|---|---|---|
| Python | ≥ 3.11 (CI-tested on 3.11–3.12) | Runtime, stdlib HTTP server & OpenAI/Anthropic client |
| `duckdb` | ≥ 1.0 | Read-only lineage-annotated experimental archive |
| `scikit-learn` | ≥ 1.9, < 2.0 | Frozen per-system ML regressors (GPR / Poly-Ridge / GBDT) |
| `joblib` | ≥ 1.4 | Deserialization of SHA-256 frozen model artifacts |
| `numpy` | ≥ 1.26 | Numerical operations |

---

## Quickstart (Zero-GPU / Zero-LLM)

### 1. Launch the Interactive Web Workbench

```bash
aquadiff web
# or without installing:
python -m aquadiff.cli web
```

Open `http://127.0.0.1:8317` in your browser. On Windows, you can also double-click `scripts/launch_web.bat`.

### 2. Command-Line Deterministic Queries

```bash
# Display frozen database, solubility table, and registry fingerprint
aquadiff info

# Curated database exact hit (NaCl-H2O, 25 °C -> 298.15 K, 1.0 mol/L)
aquadiff query --system NaCl-H2O --T 25 --T-unit C --c 1.0

# Supersaturation clamping -> frozen ML prediction (KCl-H2O, 298.15 K, 6.0 mol/L)
aquadiff query --system KCl-H2O --T 298.15 --c 6.0

# Out-of-applicability-domain structured refusal (LiCl-H2O, 250 K, 2.0 mol/L)
aquadiff query --system LiCl-H2O --T 250 --c 2.0

# Batch evaluate the 57-condition FO benchmark CSV
aquadiff batch examples/fo_case_study/FO_flux_ABCE_57_conditions.csv -o fo_routed.csv
```

### 3. Run the 10-Second Python Demo & Automated Test Suite

```bash
python examples/quickstart_zero_llm.py
python benchmark/verify_external_and_audit.py
python examples/fo_case_study/verify_fo_metrics.py
python examples/fo_case_study/verify_fo_equations.py
python -m unittest discover -s tests -v
```

---

## Optional: Connecting a Local or Cloud SLM/LLM

For natural-language queries in **Tab 02**, configure any OpenAI-compatible endpoint either via CLI flags or directly inside the **LLM Settings** modal in the Web Workbench:

```bash
# Example: local LM Studio running Qwen3-4B-Instruct-2507
aquadiff web --base-url http://127.0.0.1:1234/v1 --model qwen3-4b-instruct-2507

# Example: local Ollama
aquadiff web --base-url http://127.0.0.1:11434/v1 --model qwen3:4b
```

**Privacy Notice:** Deterministic Query, Batch Engineering, and CLI commands operate completely locally with zero external network calls. When a remote LLM API (OpenAI-compatible or native Anthropic Claude) is configured in **Settings → Model Endpoint**, natural-language query text (and recent conceptual discussion context) is transmitted to that provider under its own data-retention terms. By default, API keys are held only in process memory and are never written to disk; in the local desktop app (`aquadiff desktop` / Windows `.exe`), users may optionally opt in (`Remember API key on this device`) to store the key locally in `user_data/config.json`.

---

## Repository Layout

```text
AquaDiff-Bench-v1.1/
├── .github/workflows/ci.yml  # Cross-platform Ubuntu + Windows zero-GPU CI
├── aquadiff/                 # Installable Python package (Repaired-R2 core, CLI, Web Workbench)
│   ├── core.py               # Deterministic router, host validator, sweep API, R2 faithfulness
│   ├── cli.py                # `aquadiff` CLI entry point
│   ├── paths.py              # Frozen asset discovery
│   └── web/                  # Zero-framework HTTP server + bilingual editorial UI
├── assets/                   # Frozen read-only artifacts (DuckDB, CRC solubility, ML registry)
├── benchmark/                # FAIR benchmark suites (642 in-pool, 64 external sealed, 54 challenge)
├── examples/
│   ├── quickstart_zero_llm.py
│   ├── sample_batch_queries.csv
│   └── fo_case_study/        # Verified 57-condition Forward Osmosis validation dataset & script
├── tests/                    # Automated zero-GPU unit & API tests (26 tests)
├── scripts/launch_web.bat    # One-click Windows launcher
├── SHA256SUMS.txt            # SHA-256 checksums for all frozen assets & benchmark datasets
├── pyproject.toml            # PEP 621 package specification
├── environment.yml           # Reproducible Conda environment
├── CITATION.cff              # Machine-readable citation metadata
├── LICENSE                   # MIT License (code)
└── DATA_LICENSE.md           # CC BY 4.0 License (curated data)
```

---

## Citation & License

- **Code**: MIT License ([LICENSE](LICENSE))
- **Curated Schema, Metadata & Benchmark Suites**: CC BY 4.0 ([DATA_LICENSE.md](DATA_LICENSE.md)); underlying published experimental measurements remain subject to their original source publication terms.
- **Citation**: See [CITATION.cff](CITATION.cff) for structured BibTeX/CFF citation details.
