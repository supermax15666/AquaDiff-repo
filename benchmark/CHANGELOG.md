# External benchmark history

## v1.1 · 2026-12-15

This retrospective revision preserves all 64 questions in their original order and changes one numerical input. It is the starting point for future data additions.

- Audit index 58 (zero-based, data row 59 excluding the header) maps to question order 12. Rard and Miller (1982), Table 1, p. 889, [DOI 10.1039/F19827800887](https://doi.org/10.1039/F19827800887), give a molality of 5.2466 mol/kg and a molarity of 4.7113 mol/L for the same NaCl solution at 298.15 K. The latter replaces the mislabeled value in the prompt and input field. The condition-derived ID, base prompt ID and audit distance were recomputed. The reference diffusivity is unchanged. The corrected input is near the 642-set NaCl condition at 298.15 K and 4.7144 mol/L (difference 0.0031 mol/L). It meets the historical near-duplicate screen but is not an exact lookup hit. It is retained with a warning for matched comparisons. Report overlap separately in future validation.
- The KCl series of Secuianu et al. (12) and LiCl series of Colombani et al. (8) are marked c20. Their reference densities are for 20 °C. None of their numerical inputs changed.
- All question hashes include the new metadata. Each is the SHA-256 of the compact UTF-8 JSON object with sorted keys, unescaped Unicode and the question_sha256 field omitted. The parent IDs and file hashes support cross-version checks.
- Both NaCl inputs passed the ±10% threshold in a deterministic sensitivity check. No new full language-model evaluation is claimed. Reported historical scores remain assigned to v1.0.

## v1.0 · 2026-08-23

The unnumbered frozen files and original seal are preserved byte for byte. This label identifies the inputs used for the paper's external benchmark.
