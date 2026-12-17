# ISI/Scopus Manuscript Package — Passive Microfluidic Micromixer

**Title**: *Physics-Informed Uncertainty-Aware Surrogate Modeling and Robust Multi-Objective Optimization of Multi-Geometry Passive Microfluidic Micromixers*

## Contents
- `manuscript/paper_manuscript.docx`: Complete formatted Word manuscript (13 sections, Tables 1–6, all 13 embedded 300-DPI figures, 26 verified references) ready for supervisor review and Track Changes.
- `manuscript/paper_manuscript.tex` & `manuscript/references.bib`: Ready-to-compile LaTeX manuscript and BibTeX bibliography (ready for Overleaf / Elsevier / Springer / MDPI submission).
- `figures/Fig01..Fig13_*.png`: All 13 publication-grade 300-DPI figures matching Section 47 of the research handover.
- `results/`: Complete machine-readable experimental outputs (`experiment_results.json`, `train131_gpr_oof.csv`, `val50_gpr_predictions.csv`, `robust_pareto_fronts.csv`, `uncertainty_map_grid.csv`).
- `code/`: Fully reproducible Python scripts (`run_paper_experiments.py`, `generate_paper_figures.py`, `build_manuscript.py`).

## Key Verified Scientific Findings (100% Real OpenFOAM CFD + Python Runs)
1. **Physics-Informed Dimensionless Features (RQ1)**: Cuts 50-case independent CFD verification MI RMSE of GPR by **53.9%** (`9.54% -> 4.40%`, $R^2 = 0.944$, MAE $= 2.92\%$) and outperforms baseline dimensional ExtraTrees (`MAE = 6.23%`, $R^2 = 0.772$) by over 50%.
2. **Uncertainty Quantification (RQ2)**: Strong error-uncertainty rank correlation on unseen 50-case $\Delta P$ ($\rho_s = 0.711, p = 7.21 \times 10^{-9}$; Q1 MAE `0.029 Pa` vs. Q4 MAE `0.988 Pa` = 34× separation) and 10×–18× $\sigma_{MI}$ spike on unseen boundary-extreme baffle shapes in Leave-One-Shape-Out tests.
3. **Robust NSGA-II Optimization (RQ3)**: Increasing $\lambda$ from `0 -> 2` reduces Pareto uncertainty by **35.6%** in $\Delta P$ (`0.205 -> 0.132 Pa`) and **15.6%** in `MI` (`1.99% -> 1.68%`), while pulling candidates **32.6%** closer to verified CFD training support (`NN dist 1.81 -> 1.22`).
4. **Cross-Geometry & Physical Scaling Generalization (Level 5)**: Lowers unseen-shape $\Delta P$ RMSE across all 4 baffle families by **28.3%–67.3%** in Leave-One-Shape-Out CV, and viscous scaling ($\Delta P^*$) cuts OOD $\Delta P$ errors at $Re = 10$ and $1.5\times(\rho,\mu)$ from `67.2%` & `33.4%` down to **`1.69%`** & **`0.13%`**.
5. **Sample Efficiency (RQ4)**: PI-GPR trained on just `45–65` CFD runs surpasses raw dimensional GPR trained on all `131` runs.

> **Before Journal Submission**: Update `[Supervisor Name, PhD]` and co-author affiliations/ORCIDs in `paper_manuscript.docx` / `.tex`, review Sections 11–12 with your supervisor, and verify target journal formatting template (e.g., *International Journal of Heat and Mass Transfer*, *Chemical Engineering Science*, *Lab on a Chip*, or *Micromachines*).
