# Passive Microfluidic Micromixer — Physics-Informed Multi-Fidelity CFD & ML Reproducibility Package

**Manuscript Title**: *Physics-Informed Multi-Fidelity Surrogate Modeling, Conformal Uncertainty Quantification, and Robust Multi-Objective Design of Passive Microfluidic Micromixers*

**Authors**: Quoc-Viet Nguyen* ([ORCID: 0009-0009-4521-2705](https://orcid.org/0009-0009-4521-2705)), Hoang-Nam Nguyen, PhD — Faculty of Electrical and Electronics Engineering, Ton Duc Thang University, Ho Chi Minh City, Vietnam.

> **Manuscript Availability Notice:** Full manuscript text files (`paper_manuscript.docx`, `.tex`, `.pdf`, and prose-generation scripts) are intentionally withheld from this public repository prior to journal submission and peer review. All reproducible OpenFOAM v14 campaign scripts, curated CFD datasets (**250 verified simulations**), Python ML/UQ/Co-Kriging/OOD analysis scripts, verified BibTeX references, and 300-DPI figures remain openly accessible here.

## Contents
- `azure_q1_campaign/Q1_CAMPAIGN_RESULTS.csv` & scripts: **69** verified Azure OpenFOAM v14 upgrade runs (4-level Roache GCI up to 3.05M cells + `D=0`, 29 re-converged validation runs, 18 `FINE` ~1.53M-cell runs, and 16 multi-regime OOD runs).
- `results/`: Machine-readable experimental outputs (`experiment_results.json`, `group1_upgrades.json`, `azure_q2_analysis.json`, `hf_fine18_multifidelity_comparison.csv`, `ood16_physical_generalization.csv`, `train131_gpr_oof.csv`, `val50_gpr_predictions.csv`, `robust_pareto_fronts.csv`).
- `code/`: Reproducible Python modeling and visualization scripts (`run_paper_experiments.py`, `run_group1_upgrades.py`, `run_azure_q2_analysis.py`, `generate_paper_figures.py`, `upgrade_cfd_figures.py`, `upgrade_fig09.py`, `upgrade_q2_figures.py`).
- `figures/Fig01..Fig15_*.png`: All **15** 300-DPI figures.
- `manuscript/references.bib`: All **29** publisher-verified BibTeX entries.

## Key Verified Scientific Findings (250 Real OpenFOAM v14 Runs)
1. **4-Level Roache GCI (373k → 3.05M cells) & `D = 0` Numerical Diffusion Audit**: `ΔP` achieves strict grid independence (`GCI_Fine→Ultra = 0.64%`, extrapolated `19.075 Pa`). `MI` step sensitivity contracts `7×` from `Medium→Fine` (`−11.22 pp`) to `Fine→UltraFine` (`−1.59 pp`, `GCI = 1.24%`), while `D = 0` isolates artificial diffusion dropping `−13.07 pp` (`36.25% → 23.18%`).
2. **Physics-Informed Dimensionless Features & Ablation**: Cuts 50-case unseen `MI` RMSE of ARD Matérn-5/2 GPR by **53.9%** (`9.54% → 4.40%`, $R^2 = 0.944$; `4.05%` and $R^2 = 0.952$ on the re-audited 47-case validation set) and lowers unseen-shape LOGO `ΔP` RMSE by **28.3%–67.3%**.
3. **Re-Converged Validation Audit & Zero-Leakage Conformal UQ**: Re-running 29 flagged VAL-50 cases confirmed integral `MI` stability within `0.069 pp` (`29/29` flux conservation). Zero-leakage studentized conformal calibration restores 95% coverage to **87.2%–88.0%** (`MI`) and **97.9%–98.0%** (`ΔP`), with `34×` Q4/Q1 error separation on `ΔP` ($\rho_s = 0.711$).
4. **Multi-Fidelity LF→HF Co-Kriging (`n = 18` FINE ~1.53M-cell runs)**: Slashes FINE-mesh LOOCV `MI` RMSE by **73.2%** (`11.43% → 3.06%`, MAE `2.04%`, $R^2 = 0.975$) and refines `ΔP` to `0.221 Pa` (`MAPE = 0.63%`, $R^2 = 0.980$), while directly verifying **6/6 exact Pareto ranking** ($\rho_s = 1.000$; MF `MI` RMSE `1.47%`, `ΔP` MAPE `0.17%`).
5. **16-Case Multi-Regime OOD Physical Generalization (`Re = 1–20`, `ν = 0.5×–2×`, `D = 10⁻¹⁰–10⁻⁸`)**: Cross-shape Darcy–Forchheimer inertial correction ($c_I = 0.00113/\text{Re}$) slashes OOD `ΔP` MAPE from **103.21%** (Raw GPR) down to **1.15%** (`RMSE = 0.71 Pa`, $R^2 = 0.9997$).
6. **Multi-Seed Robust NSGA-II (`λ = 0 → 2`, 5 seeds)**: Monotonically lowers Pareto `ΔP` uncertainty by **35.6%** and training-support extrapolation distance by **32.6%**.
