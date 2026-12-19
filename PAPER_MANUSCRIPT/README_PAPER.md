# ISI/Scopus Manuscript Package — Passive Microfluidic Micromixer

**Title**: *Application of CFD Simulation and Physics-Informed Uncertainty-Aware Machine Learning for Evaluation and Robust Multi-Objective Design of Passive Microfluidic Micromixers*

**Authors**: Quoc-Viet Nguyen* ([ORCID: 0009-0009-4521-2705](https://orcid.org/0009-0009-4521-2705)), Hoang-Nam Nguyen, PhD — Faculty of Electrical and Electronics Engineering (Mechatronics Engineering), Ton Duc Thang University, Ho Chi Minh City, Vietnam.

## Contents
- `manuscript/paper_manuscript.docx`: Complete formatted Word manuscript (13 sections + Highlights/CRediT/Competing Interest/Data Availability/Acknowledgments, Eqs. 1–8, Tables 1–6, all **14** embedded 300-DPI figures, **26** publisher-verified references).
- `manuscript/paper_manuscript.tex` & `manuscript/references.bib`: Ready-to-compile LaTeX manuscript (`natbib` + 23 `\cite{}` calls, 8 `\begin{equation}`, 14 figures) and verified BibTeX bibliography.
- `figures/Fig01..Fig14_*.png`: All **14** publication-grade 300-DPI figures (white-background ParaView/OpenFOAM CFD renders + analytical Poiseuille validation + 4-shape comparison + optimal 7-baffle streamlines/particles/Q-criterion + conformalized UQ + Robust NSGA-II + LOGO/OOD/learning curves).
- `results/`: Complete machine-readable experimental outputs (`experiment_results.json`, `group1_upgrades.json`, `train131_gpr_oof.csv`, `val50_gpr_predictions.csv`, `robust_pareto_fronts.csv`, `uncertainty_map_grid.csv`).
- `code/`: Fully reproducible Python scripts (`run_paper_experiments.py`, `run_group1_upgrades.py`, `generate_paper_figures.py`, `upgrade_cfd_figures.py`, `upgrade_fig09.py`, `build_manuscript.py`).

## Key Verified Scientific Findings (100% Real OpenFOAM CFD + Python Runs)
1. **Physics-Informed Dimensionless Features & Ablation (RQ1)**: Cuts 50-case independent CFD verification `MI` RMSE of GPR by **53.9%** (`9.54% -> 4.40%`, $R^2 = 0.944$, MAE $= 2.92\%$) and outperforms baseline dimensional ExtraTrees (`MAE = 6.23%`, $R^2 = 0.772$) by over 50%. Staged ablation confirms continuous shape-physics descriptors (`8.71%`) and composite hydrodynamic indices $\Phi_{\mathrm{block}}, \Psi_{\mathrm{mix}}$ (`4.40%`) drive the gain.
2. **QA-Stratified & Conformalized Uncertainty Quantification (RQ2)**:
   - Unseen `ΔP` (`VAL-50`): Spearman $\rho_s = 0.711$ ($p = 7.21 \times 10^{-9}$), Q1 MAE `0.029 Pa` vs. Q4 MAE `0.988 Pa` (34× separation).
   - QA-stratified `MI`: on the **18 strictly stationary validation cases**, PI-GPR achieves `MAE = 0.47%`, `RMSE = 0.58%`, $\rho_s = 0.501$, and `PICP95 = 100%`, versus `RMSE = 5.48%` on the 32 non-stationary high-Péclet cases.
   - **Zero-leakage studentized conformal calibration** (calibrated strictly on OOF `n = 131`) restores aggregate `VAL-50 PICP95` from `64.0% -> 88.0%` (`MI`) and `86.0% -> 98.0%` (`ΔP`).
3. **Robust NSGA-II Optimization & Multi-Seed Stability (RQ3)**: Increasing $\lambda$ from `0 -> 2` reduces Pareto uncertainty by **35.6%** in $\Delta P$ (`0.205 -> 0.132 Pa`) and **15.6%** in `MI` (`1.99% -> 1.68%`), pulling candidates **32.6%** closer to verified CFD training support (`NN dist 1.81 -> 1.22`), verified across 5 independent random seeds (`std ≤ 0.002 Pa` on $\sigma_{\Delta P}$, `std ≤ 0.03` on NN dist).
4. **Cross-Geometry & Preliminary Low-Re Physical Scaling (Level 5)**: Lowers unseen-shape $\Delta P$ RMSE across all 4 baffle families by **28.3%–67.3%** in Leave-One-Shape-Out CV, and preliminary low-$Re$ viscous scaling stress tests (`n = 4`) cut OOD $\Delta P$ errors at $Re = 10$ and $1.5\times(\rho,\mu)$ from `67.2%` & `33.4%` down to **`1.69%`** & **`0.13%`**.
5. **Sample Efficiency (RQ4)**: PI-GPR trained on just `45–65` CFD runs surpasses raw dimensional GPR trained on all `131` runs.
