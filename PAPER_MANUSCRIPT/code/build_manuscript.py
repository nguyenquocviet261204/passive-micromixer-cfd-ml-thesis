"""Build submission-grade ISI/Scopus English manuscript in BOTH LaTeX (.tex + .bib)
and Microsoft Word (.docx) with:
- Real author/supervisor metadata (Quoc-Viet Nguyen, Hoang-Nam Nguyen, PhD — TDTU)
- Exact thesis-aligned journal title
- Proper BibTeX \cite{} in LaTeX and synchronized numbered [1] citations in Word
- Proper display equations (Eqs. 1-8) and Unicode/LaTeX typography
- Mandatory journal sections: Highlights, CRediT, Competing Interest, Data Availability, Acknowledgments
- Expanded hydrodynamic mechanism analysis (RECT dead zones vs TRAP/ROUND deflection)
- All 6 real verified tables and all 13 polished 300-DPI figures
"""
import json
import re
from pathlib import Path

from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

BUNDLE = Path(r"C:\Users\Mr. Viet\.gemini\antigravity\brain\5521f97a-c1d2-46fd-ade2-91a95c9abd16\scratch\paper_bundle")
RES_DIR = BUNDLE / "results"
FIG_DIR = BUNDLE / "figures"
MS_DIR = BUNDLE / "manuscript"
MS_DIR.mkdir(parents=True, exist_ok=True)

res = json.load(open(RES_DIR / "experiment_results.json", encoding="utf-8"))
g1 = json.load(open(RES_DIR / "group1_upgrades.json", encoding="utf-8"))
b_raw = res["benchmark"]["Raw"]
b_pi = res["benchmark"]["PI_Dimless"]
b_pioh = res["benchmark"]["PI_Dimless_OneHot"]
logo = res["generalization_level5"]["LOGO"]
high_n = res["generalization_level5"]["High_N_Extrap"]
ood = res["ood_scaling_audit"]
lc = res["learning_curve_rq4"]
ro = res["robust_optimization_rq3"]
u_cv_mi = b_pi["GPR"]["uncertainty_cv5_MI"]
u_cv_dp = b_pi["GPR"]["uncertainty_cv5_dP"]
u_va_mi = b_pi["GPR"]["uncertainty_val50_MI"]
u_va_dp = b_pi["GPR"]["uncertainty_val50_dP"]
abl = g1["feature_ablation"]
qa_aud = g1["qa_stratified_audit"]
conf = g1["conformal_calibration"]
ms_nsga = g1["multiseed_nsga2"]

TITLE = "Application of CFD Simulation and Physics-Informed Uncertainty-Aware Machine Learning for Evaluation and Robust Multi-Objective Design of Passive Microfluidic Micromixers"
AUTHORS_WORD = "Quoc-Viet Nguyen¹*, Hoang-Nam Nguyen, PhD¹"
AFFILIATION_WORD = "¹Faculty of Electrical and Electronics Engineering (Mechatronics Engineering), Ton Duc Thang University, Ho Chi Minh City, Vietnam"
KEYWORDS = "Passive micromixer; OpenFOAM CFD; Physics-informed dimensionless features; Gaussian Process Regression; Conformal uncertainty quantification; Robust multi-objective optimization; NSGA-II"

HIGHLIGHTS = [
    "185 3D OpenFOAM laminar CFD cases across four staggered baffle shapes (Re = 3.34, Pe = 3340).",
    "Physics-informed dimensionless GPR cuts 50-case unseen MI RMSE by 53.9% (R² = 0.944).",
    "QA-stratified audit proves MI MAE = 0.47% (ρs = 0.501) on stationary CFD vs. 4.30% on flagged cases.",
    "Zero-leakage studentized conformal GPR lifts 95% coverage to 88.0% (MI) and 98.0% (ΔP) on VAL-50.",
    "Robust NSGA-II (λ = 0 → 2, 5 seeds) cuts ΔP uncertainty by 35.6% and extrapolation distance by 32.6%.",
]

# Ordered references (order of appearance -> numbered [1]..[26] synchronized between Word & LaTeX)
REFS_ORDERED = [
    ("stroock2002chaotic", "Stroock, A. D., Dertinger, S. K. W., Ajdari, A., Mezić, I., Stone, H. A., & Whitesides, G. M. (2002). Chaotic mixer for microchannels. Science, 295(5555), 647–651. https://doi.org/10.1126/science.1066238"),
    ("nguyen2005micromixers", "Nguyen, N.-T., & Wu, Z. (2005). Micromixers—a review. Journal of Micromechanics and Microengineering, 15(2), R1–R16. https://doi.org/10.1088/0960-1317/15/2/R01"),
    ("cai2017review", "Cai, G., Xue, L., Zhang, H., & Lin, J. (2017). A review on micromixers. Micromachines, 8(9), 274. https://doi.org/10.3390/mi8090274"),
    ("lee2011microfluidic", "Lee, C.-Y., Chang, C.-L., Wang, Y.-N., & Fu, L.-M. (2011). Microfluidic mixing: A review. International Journal of Molecular Sciences, 12(5), 3263–3287. https://doi.org/10.3390/ijms12053263"),
    ("raza2020review", "Raza, W., Hossain, S., & Kim, K.-Y. (2020). A review of passive micromixers with a comparative analysis. Micromachines, 11(5), 455. https://doi.org/10.3390/mi11050455"),
    ("nikpour2022optimization", "Nikpour, M., & Mohebbi, A. (2022). Optimization of micromixer with different baffle shapes using CFD, DOE, meta-heuristic algorithms and multi-criteria decision making. Chemical Engineering and Processing - Process Intensification, 170, 108713. https://doi.org/10.1016/j.cep.2021.108713"),
    ("naseri2024machine", "Naseri Karimvand, A., Amirmahani, M., Sadeghinasab, R., & Naserifar, N. (2024). Machine learning and genetic algorithms in the microfluidic design of highly efficient micromixers. Industrial & Engineering Chemistry Research, 63(43), 18626–18638. https://doi.org/10.1021/acs.iecr.4c02614"),
    ("kundacina2025advancing", "Kundačina, I., Kundačina, O., Mišković, D., & Radonić, V. (2025). Advancing microfluidic design with machine learning: A Bayesian optimization approach. Lab on a Chip. https://doi.org/10.1039/D4LC00872C"),
    ("peng2026multi", "Peng, Z., Huang, J., Liang, J., Guo, Z., Li, X., & Peng, T. (2026). Multi-objective optimization of low-Reynolds number micromixers: A data-driven framework integrating CFD and evolutionary algorithms. Results in Engineering, 31, 111372. https://doi.org/10.1016/j.rineng.2026.111372"),
    ("liu2000passive", "Liu, R. H., Stremler, M. A., Sharp, K. V., Olsen, M. G., Santiago, J. G., Adrian, R. J., Aref, H., & Beebe, D. J. (2000). Passive mixing in a three-dimensional serpentine microchannel. Journal of Microelectromechanical Systems, 9(2), 190–197. https://doi.org/10.1109/84.846699"),
    ("ansari2007shape", "Ansari, M. A., & Kim, K.-Y. (2007). Shape optimization of a micromixer with staggered herringbone grooves. Chemical Engineering Science, 62(23), 6687–6695. https://doi.org/10.1016/j.ces.2007.07.059"),
    ("hossain2010shape", "Hossain, S., Ansari, M. A., & Kim, K.-Y. (2010). Shape optimization of a micromixer with staggered-herringbone grooves patterned on opposite walls. Chemical Engineering Journal, 160(2), 656–664. https://doi.org/10.1016/j.cej.2010.05.056"),
    ("engler2004numerical", "Engler, M., Kockmann, N., Kiefer, T., & Woias, P. (2004). Numerical and experimental investigations on liquid mixing in static micromixers. Chemical Engineering Journal, 101(1–3), 315–322. https://doi.org/10.1016/j.cej.2003.10.017"),
    ("aubin2005design", "Aubin, J., Fletcher, D. F., & Xuereb, C. (2005). Design of micromixers using CFD modelling. Chemical Engineering Science, 60(8–9), 2503–2516. https://doi.org/10.1016/j.ces.2004.11.043"),
    ("afzal2014three", "Afzal, A., & Kim, K.-Y. (2014). Three-objective optimization of a staggered herringbone micromixer. Sensors and Actuators B: Chemical, 192, 350–360. https://doi.org/10.1016/j.snb.2013.10.109"),
    ("nai2023effect", "Nai, J., Zhang, F., Dong, P., Bai, F., Fu, T., Wang, J., & Ge, A. (2023). Effect of multiple structural parameters on the performance of a micromixer with baffles, obstacles, and gaps. Micromachines, 14(9), 1750. https://doi.org/10.3390/mi14091750"),
    ("zheng2024mixing", "Zheng, Y., Liu, Y., & Zhang, H. (2024). Mixing performance analysis and optimal design of a novel passive baffle micromixer. Micromachines, 15(2), 182. https://doi.org/10.3390/mi15020182"),
    ("lashkaripour2021machine", "Lashkaripour, A., Rodriguez, C., Mehdipour, N., Mardian, R., McIntyre, D., Ortiz, L., Campbell, J., & Densmore, D. (2021). Machine learning enables design automation of microfluidic flow-focusing droplet generation. Nature Communications, 12, 25. https://doi.org/10.1038/s41467-020-20284-z"),
    ("greenshields2026openfoam", "Greenshields, C. J. (2026). OpenFOAM v14 User Guide. The OpenFOAM Foundation. https://doc.cfd.direct/openfoam/user-guide-v14/index"),
    ("mckay1979comparison", "McKay, M. D., Beckman, R. J., & Conover, W. J. (1979). A comparison of three methods for selecting values of input variables in the analysis of output from a computer code. Technometrics, 21(2), 239–245."),
    ("hoerl1970ridge", "Hoerl, A. E., & Kennard, R. W. (1970). Ridge regression: Biased estimation for nonorthogonal problems. Technometrics, 12(1), 55–67."),
    ("breiman2001random", "Breiman, L. (2001). Random forests. Machine Learning, 45(1), 5–32. https://doi.org/10.1023/A:1010933404324"),
    ("geurts2006extremely", "Geurts, P., Ernst, D., & Wehenkel, L. (2006). Extremely randomized trees. Machine Learning, 63(1), 3–42. https://doi.org/10.1007/s10994-006-6226-1"),
    ("chen2016xgboost", "Chen, T., & Guestrin, C. (2016). XGBoost: A scalable tree boosting system. Proc. 22nd ACM SIGKDD, 785–794. https://doi.org/10.1145/2939672.2939785"),
    ("rasmussen2006gaussian", "Rasmussen, C. E., & Williams, C. K. I. (2006). Gaussian Processes for Machine Learning. MIT Press."),
    ("deb2002fast", "Deb, K., Pratap, A., Agarwal, S., & Meyarivan, T. (2002). A fast and elitist multiobjective genetic algorithm: NSGA-II. IEEE Transactions on Evolutionary Computation, 6(2), 182–197. https://doi.org/10.1109/4235.996017"),
]
REF_NUM = {k: i + 1 for i, (k, _) in enumerate(REFS_ORDERED)}


def render_cites_word(text: str) -> str:
    def repl(m):
        keys = [k.strip() for k in m.group(1).split(",")]
        nums = sorted(REF_NUM[k] for k in keys)
        return "[" + ",".join(str(n) for n in nums) + "]"
    return re.sub(r"\{\{cite:([^}]+)\}\}", repl, text)


def render_cites_tex(text: str) -> str:
    return re.sub(r"\{\{cite:([^}]+)\}\}", lambda m: r"\cite{" + m.group(1).strip() + "}", text)


ABSTRACT = (
    "Passive microfluidic mixers operating at low Reynolds numbers (Re = 3.34, Pe = 3340) suffer from slow molecular diffusion, "
    "creating a fundamental trade-off between maximizing the Mixing Index (MI) and minimizing pressure drop (ΔP). "
    "Although recent data-driven micromixer studies couple large CFD libraries (750–1,000 runs) with tree/neural surrogates and evolutionary search, "
    "conventional pipelines rely on raw dimensional inputs, deterministic point-estimate surrogates without uncertainty calibration, and discrete one-hot shape labels that prevent cross-geometry generalization. "
    "This study develops an open-source, physics-informed, uncertainty-aware surrogate modeling and robust multi-objective optimization framework "
    "(OpenFOAM v14, Python, scikit-learn, pymoo) audited across 185 three-dimensional laminar CFD simulations "
    "(131 DOE + Latin hypercube training cases across four staggered baffle families—rectangular, trapezoidal, rounded-triangular, "
    "and triangular with N = 2–8 baffles—plus 50 completely independent out-of-sample CFD verification cases and 4 preliminary low-Re/fluid-property stress tests). "
    f"Replacing raw dimensional inputs with continuous shape-physics descriptors (α_area, κ_tip, κ_edge), composite hydrodynamic indices (Φ_block, Ψ_mix), "
    f"and viscous-scaled pressure factor ΔP* reduced independent 50-case MI RMSE of an ARD Matérn-5/2 Gaussian Process Regressor (PI-GPR) by 53.9% compared to Raw GPR "
    f"(from {b_raw['GPR']['val50_all_MI']['RMSE']:.2f}% to {b_pi['GPR']['val50_all_MI']['RMSE']:.2f}%, R² = {b_pi['GPR']['val50_all_MI']['R2']:.3f}, MAE = {b_pi['GPR']['val50_all_MI']['MAE']:.2f}%) "
    f"and outperformed baseline dimensional ExtraTrees (MAE = 6.23%, RMSE = 8.87%, R² = 0.772) by over 50%. Under 5-fold cross-validation, PI-GPR achieved R² = {b_pi['GPR']['cv5_dP']['R2']:.3f} (MAE = {b_pi['GPR']['cv5_dP']['MAE']:.3f} Pa) for ΔP. "
    f"Uncertainty auditing revealed a sharp contrast between hydrodynamically converged and non-stationary targets: native PI-GPR uncertainty strongly tracked unseen ΔP error "
    f"(Spearman ρs = {u_va_dp['spearman_rho']:.3f}, p = {u_va_dp['spearman_p']:.2e}; 34× Q4/Q1 MAE separation) and achieved MAE = {qa_aud['val_qa_pass_n18']['MI']['MAE']:.2f}% (RMSE = {qa_aud['val_qa_pass_n18']['MI']['RMSE']:.2f}%, ρs = {qa_aud['val_qa_pass_n18']['MI']['spearman_rho']:.3f}, PICP_95 = 100%) on the 18 strictly stationary validation cases, "
    f"whereas native MI intervals under-covered the 32 high-Péclet non-stationary validation runs (RMSE = {qa_aud['val_qa_flagged_n32']['MI']['RMSE']:.2f}%, PICP_95 = {qa_aud['val_qa_flagged_n32']['MI']['PICP_95']:.1f}%). "
    f"Applying zero-leakage out-of-fold studentized conformal calibration restored overall 50-case 95% coverage to {conf['MI']['studentized_conformal_val50']['PICP_95']:.1f}% (MI) and {conf['dP']['studentized_conformal_val50']['PICP_95']:.1f}% (ΔP). "
    f"In Leave-One-Shape-Out tests, PI-GPR lowered unseen-shape ΔP RMSE across all four families by 28.3%–67.3%, while preliminary viscous scaling tests (n = 4) cut low-Re OOD ΔP errors at Re = 10 and 1.5×(ρ, μ) to 1.69% and 0.13%. "
    f"Finally, robust NSGA-II (λ = 0 → 2, verified across 5 random seeds) monotonically reduced Pareto ΔP uncertainty by 35.6% and training-support extrapolation distance by 32.6%, confirming trapezoidal baffles for high-mixing trade-offs and rounded-triangular baffles for minimal drag."
)

# Tables with crisp Unicode symbols
TABLE1_ROWS = [
    ["Parameter", "Symbol", "Range / Value", "Dimensionless Form"],
    ["Channel length", "L", "50.0 mm", "L / W = 50.0"],
    ["Channel width", "W", "1.0 mm", "Reference width"],
    ["Channel depth", "H", "0.5 mm", "H / W = 0.50"],
    ["Hydraulic diameter", "Dh", "0.6667 mm", "Dh = 2WH / (W + H)"],
    ["Baffle shape family", "shape", "RECT, TRAP, ROUND, TRI", "α_area ∈ {1.000, 0.625, 0.500, 0.500}"],
    ["Number of staggered baffles", "N", "2 to 8 (integer)", "Discrete count N"],
    ["Baffle height", "h", "0.20 – 0.45 mm", "β = h / W ∈ [0.20, 0.45]"],
    ["Baffle base thickness", "t", "0.30 – 1.50 mm", "t / Dh ∈ [0.45, 2.25]"],
    ["Inter-baffle pitch", "S", "1.10 – 5.40 mm", "S / W ∈ [1.10, 5.40]"],
    ["Fluid density / viscosity", "ρ, μ", "1000 kg/m³, 10⁻³ Pa·s", "ν = 10⁻⁶ m²/s"],
    ["Tracer molecular diffusivity", "D", "10⁻⁹ m²/s", "Sc = ν / D = 1000"],
    ["Reynolds / Péclet number", "Re, Pe", "Re = 3.34, U_in = 5.01 mm/s", "Pe = Re · Sc = 3340"],
]

TABLE2_ROWS = [
    ["CFD Setting / Audit Gate", "Specification"],
    ["CFD framework & flow solver", "OpenFOAM v14 (steady incompressible laminar SIMPLE)"],
    ["Scalar transport solver", "Frozen-field scalarTransport function object (D = 10⁻⁹ m²/s)"],
    ["Momentum & scalar advection schemes", "div(φ, U): bounded Gauss linearUpwind grad(U); div(φ, C): bounded Gauss deferred vanLeer01"],
    ["Linear solvers & tolerances", "p: GAMG (10⁻⁸); U: smoothSolver/symGaussSeidel (10⁻⁸); C: smoothSolver (10⁻¹², 10 corr)"],
    ["Inlet / Outlet / Wall BCs", "Two parallel inlets (C = 1, C = 0, uniform U_in); outlet p = 0; walls no-slip & ∂C/∂n = 0"],
    ["Mesh topology", "Body-fitted 3D structured hexahedral (blockMesh), ~741k nominal cells (72 × 18 cross-section)"],
    ["QA Gate 1: Tracer conservation", "Relative inlet–outlet tracer flux imbalance < 10⁻⁶"],
    ["QA Gate 2: Scalar stationarity", "Max L∞ change across final 5 checkpoints < 10⁻⁵"],
    ["QA Gate 3: Scalar boundedness", "Strict physical bounds 0 ≤ C ≤ 1 across domain"],
]

TABLE3_ROWS = [
    ["Study", "Mesh Level", "Cells", "ΔP (Pa)", "ΔP Error / Diff (%)", "MI (%) / U Error (%)"],
    ["Level 3: Straight Channel", "Coarse", "32,768", "16.857", "3.821% vs. analytical", "U err = 2.209%"],
    ["Level 3: Straight Channel", "Medium", "110,592", "17.218", "1.758% vs. analytical", "U err = 1.027%"],
    ["Level 3: Straight Channel", "Fine", "373,248", "17.386", "0.800% vs. analytical", "U err = 0.466%"],
    ["Level 2: Baffled Mixer", "Coarse", "372,708", "18.394", "−0.48% vs. Medium", "MI = 44.28%"],
    ["Level 2: Baffled Mixer", "Medium (Selected)", "741,312", "18.483", "Reference", "MI = 43.02%"],
    ["Level 2: Baffled Mixer", "Fine", "1,496,610", "18.524", "+0.22% vs. Medium", "MI = 34.69%"],
]

TABLE4_ROWS = [
    ["Feature Set", "Model", "CV5 MI RMSE (%)", "CV5 MI R²", "CV5 ΔP RMSE (Pa)", "CV5 ΔP R²", "VAL50 MI RMSE (%)", "VAL50 MI R²", "VAL50 ΔP RMSE (Pa)", "VAL50 ΔP R²"]
]
for fkey, flbl in [("Raw", "Raw Dim."), ("PI_Dimless", "PI-Dimless"), ("PI_Dimless_OneHot", "PI-Dim+OH")]:
    for mname in ["Ridge", "RandomForest", "ExtraTrees", "XGBoost", "GPR"]:
        e = res["benchmark"][fkey][mname]
        TABLE4_ROWS.append([
            flbl, mname,
            f"{e['cv5_MI']['RMSE']:.2f}", f"{e['cv5_MI']['R2']:.3f}",
            f"{e['cv5_dP']['RMSE']:.3f}", f"{e['cv5_dP']['R2']:.3f}",
            f"{e['val50_all_MI']['RMSE']:.2f}", f"{e['val50_all_MI']['R2']:.3f}",
            f"{e['val50_all_dP']['RMSE']:.3f}", f"{e['val50_all_dP']['R2']:.3f}",
        ])

TABLE5_ROWS = [
    ["Design Role", "Shape", "N", "h/W", "t/Dh", "S/W", "MI (μ ± σ) %", "ΔP (μ ± σ) Pa", "NN Dist"]
]
for lbl, rec in [
    ("Conv. Max-MI (λ = 0)", ro["lambda_0.0"]["max_MI_design"]),
    ("Conv. Knee (λ = 0)", ro["lambda_0.0"]["knee_design"]),
    ("Conv. Min-ΔP (λ = 0)", ro["lambda_0.0"]["min_dP_design"]),
    ("Robust Knee (λ = 1)", ro["lambda_1.0"]["knee_design"]),
    ("Conserv. Knee (λ = 2)", ro["lambda_2.0"]["knee_design"]),
    ("Robust Max-MI (λ = 2)", ro["lambda_2.0"]["max_MI_design"]),
]:
    TABLE5_ROWS.append([
        lbl, rec["shape"], str(int(rec["N_baffles"])),
        f"{rec['h_mm']:.3f}", f"{rec['t_mm']/0.6667:.2f}", f"{rec['S_mm']:.3f}",
        f"{rec['MI_mu']:.2f} ± {rec['MI_std']:.2f}",
        f"{rec['dP_mu']:.3f} ± {rec['dP_std']:.3f}",
        f"{rec['nn_dist_train']:.2f}",
    ])

TABLE6_ROWS = [
    ["Validation Subset", "Model", "MI MAE (%)", "MI RMSE (%)", "MI MAPE (%)", "MI R²", "ΔP MAE (Pa)", "ΔP RMSE (Pa)", "ΔP MAPE (%)", "ΔP R²"],
    ["Pareto Design (n = 25)", "Baseline ExtraTrees*", "8.00", "10.54", "15.97%", "0.620", "0.231", "0.340", "1.26%", "0.599"],
    ["Pareto Design (n = 25)", "Proposed PI-GPR",
     f"{b_pi['GPR']['val25_pareto_MI']['MAE']:.2f}", f"{b_pi['GPR']['val25_pareto_MI']['RMSE']:.2f}",
     f"{b_pi['GPR']['val25_pareto_MI']['MAPE_percent']:.2f}%", f"{b_pi['GPR']['val25_pareto_MI']['R2']:.3f}",
     f"{b_pi['GPR']['val25_pareto_dP']['MAE']:.3f}", f"{b_pi['GPR']['val25_pareto_dP']['RMSE']:.3f}",
     f"{b_pi['GPR']['val25_pareto_dP']['MAPE_percent']:.2f}%", f"{b_pi['GPR']['val25_pareto_dP']['R2']:.3f}"],
    ["General Predict (n = 25)", "Baseline ExtraTrees*", "4.46", "6.80", "11.52%", "0.822", "0.828", "1.524", "3.89%", "0.482"],
    ["General Predict (n = 25)", "Proposed PI-GPR",
     f"{b_pi['GPR']['val25_predict_MI']['MAE']:.2f}", f"{b_pi['GPR']['val25_predict_MI']['RMSE']:.2f}",
     f"{b_pi['GPR']['val25_predict_MI']['MAPE_percent']:.2f}%", f"{b_pi['GPR']['val25_predict_MI']['R2']:.3f}",
     f"{b_pi['GPR']['val25_predict_dP']['MAE']:.3f}", f"{b_pi['GPR']['val25_predict_dP']['RMSE']:.3f}",
     f"{b_pi['GPR']['val25_predict_dP']['MAPE_percent']:.2f}%", f"{b_pi['GPR']['val25_predict_dP']['R2']:.3f}"],
    ["Overall Unseen (n = 50)", "Baseline ExtraTrees*", "6.23", "8.87", "13.75%", "0.772", "0.530", "1.104", "2.58%", "0.525"],
    ["Overall Unseen (n = 50)", "Proposed PI-GPR",
     f"{b_pi['GPR']['val50_all_MI']['MAE']:.2f}", f"{b_pi['GPR']['val50_all_MI']['RMSE']:.2f}",
     f"{b_pi['GPR']['val50_all_MI']['MAPE_percent']:.2f}%", f"{b_pi['GPR']['val50_all_MI']['R2']:.3f}",
     f"{b_pi['GPR']['val50_all_dP']['MAE']:.3f}", f"{b_pi['GPR']['val50_all_dP']['RMSE']:.3f}",
     f"{b_pi['GPR']['val50_all_dP']['MAPE_percent']:.2f}%", f"{b_pi['GPR']['val50_all_dP']['R2']:.3f}"],
]

# Equations as tuples: (eq_num, word_display, tex_display)
EQUATIONS = {
    1: ("∇ · u = 0", r"\nabla \cdot \mathbf{u} = 0"),
    2: ("ρ (u · ∇) u = −∇p + μ ∇²u", r"\rho (\mathbf{u} \cdot \nabla)\mathbf{u} = -\nabla p + \mu \nabla^2 \mathbf{u}"),
    3: ("(u · ∇) C = D ∇²C", r"(\mathbf{u} \cdot \nabla) C = D \nabla^2 C"),
    4: ("MI = (1 − σ_C / σ_max) × 100%,   σ_C² = [ Σ φ_i (C_i − C̄)² ] / Σ φ_i,   C̄ = (Σ φ_i C_i) / Σ φ_i",
        r"\mathrm{MI} = \left(1 - \frac{\sigma_C}{\sigma_{\max}}\right) \times 100\%, \qquad \sigma_C^2 = \frac{\sum_{i} \phi_i (C_i - \bar{C})^2}{\sum_{i} \phi_i}, \qquad \bar{C} = \frac{\sum_{i} \phi_i C_i}{\sum_{i} \phi_i}"),
    5: ("ΔP = p̄_in − p̄_out,   p̄_patch = (Σ A_i p_i) / Σ A_i",
        r"\Delta P = \bar{p}_{\mathrm{in}} - \bar{p}_{\mathrm{out}}, \qquad \bar{p}_{\mathrm{patch}} = \frac{\sum_{i} A_i p_i}{\sum_{i} A_i}"),
    6: ("k(x, x′) = σ_f² (1 + √5 r + 5r²/3) exp(−√5 r) + σ_n² δ(x, x′)",
        r"k(\mathbf{x}, \mathbf{x}') = \sigma_f^2 \left(1 + \sqrt{5}\,r + \frac{5}{3}r^2\right)\exp\!\left(-\sqrt{5}\,r\right) + \sigma_n^2 \delta(\mathbf{x}, \mathbf{x}')"),
    7: ("maximize   f₁(x) = μ_MI(x) − λ σ_MI(x)", r"\max_{\mathbf{x}} \; f_1(\mathbf{x}) = \mu_{\mathrm{MI}}(\mathbf{x}) - \lambda \sigma_{\mathrm{MI}}(\mathbf{x})"),
    8: ("minimize   f₂(x) = μ_ΔP(x) + λ σ_ΔP(x)", r"\min_{\mathbf{x}} \; f_2(\mathbf{x}) = \mu_{\Delta P}(\mathbf{x}) + \lambda \sigma_{\Delta P}(\mathbf{x})"),
}

# Sections: list of (title, items) where item is str (paragraph) or ("eq", num)
SECTIONS = [
    ("1. Introduction", [
        "Rapid and homogeneous fluid mixing is a critical prerequisite in microfluidic lab-on-a-chip systems for biomedical diagnostics, "
        "chemical synthesis, and nanoparticle precipitation {{cite:stroock2002chaotic,nguyen2005micromixers,cai2017review}}. "
        "Because microfluidic channels exhibit sub-millimeter hydraulic diameters (Dh ~ 0.1–1 mm), flows typically operate in the deep laminar regime "
        "(Re ≪ 100) where turbulent eddy diffusivity is absent. Meanwhile, typical aqueous species exhibit small molecular diffusivities (D ~ 10⁻⁹ m²/s), "
        "yielding high Schmidt numbers (Sc = ν/D ~ 10³) and high Péclet numbers (Pe = Re·Sc ≫ 1). Under these conditions, parallel liquid streams "
        "rely heavily on advective stretching, folding, and secondary transverse flows induced by channel geometry rather than pure molecular diffusion {{cite:lee2011microfluidic,raza2020review}}.",
        "Passive micromixers achieve flow perturbation without external energy input by embedding obstacles, grooves, serpentine bends, or staggered baffles. "
        "However, stronger geometric obstructions invariably increase viscous shear and form drag, creating an intrinsic bi-objective trade-off between maximizing "
        "the outlet Mixing Index (MI) and minimizing pressure drop (ΔP). Evaluating hundreds of three-dimensional (3D) computational fluid dynamics (CFD) "
        "configurations directly inside an evolutionary optimizer is computationally prohibitive because high-Péclet scalar transport requires fine body-fitted meshes "
        "(~7.4 × 10⁵ cells per geometry in this study) to suppress spurious numerical diffusion.",
        "Although coupling CFD with machine learning (ML) surrogates and multi-objective genetic algorithms (e.g., NSGA-II) has become an established paradigm "
        "{{cite:nikpour2022optimization,naseri2024machine,kundacina2025advancing,peng2026multi}}, simply combining CFD, ML, and evolutionary search no longer constitutes "
        "a sufficient scientific contribution. Three methodological gaps remain prevalent in prior literature: (i) surrogates are trained on raw dimensional dimensions "
        "(h, t, S) and discrete one-hot shape labels that fail to generalize across fluid properties, operating regimes, or unseen obstacle geometries; "
        "(ii) optimization relies on deterministic point predictions without quantifying epistemic surrogate uncertainty, allowing optimizers to exploit high-error extrapolation pockets; "
        "and (iii) validation is frequently restricted to random 80/20 splits rather than large-scale independent CFD verification and unseen-family generalization tests.",
        "To address these gaps, we formulate and empirically test the following central hypothesis: A Gaussian Process surrogate model incorporating physically meaningful "
        "dimensionless geometric and hydrodynamic descriptors provides substantially more reliable out-of-sample and cross-geometry predictions than conventional dimensional "
        "representations, while uncertainty-aware multi-objective optimization yields robust micromixer designs with lower predictive risk and tighter proximity to CFD-verified support. "
        "Specifically, we investigate six research questions: (RQ1) Do physics-informed dimensionless descriptors improve out-of-sample and unseen-geometry generalization? "
        "(RQ2) Does GPR predictive uncertainty quantitatively correlate with true CFD prediction error? (RQ3) Does uncertainty-penalized robust NSGA-II produce demonstrably more reliable "
        "Pareto designs than conventional optimization? (RQ4) How many CFD simulations are required before surrogate accuracy plateaus? (RQ5) Are AI-selected designs confirmed by "
        "large-scale independent CFD verification (n = 50)? and (RQ6) What physical trade-offs govern MI versus ΔP across four staggered baffle families?",
        "The main verified contributions of this paper are: (1) a physics-informed dimensionless parameterization encoding blockage ratio, hydraulic-diameter-normalized thickness, "
        "exact baffle solid-area fraction, and viscous Poiseuille pressure scaling across four staggered baffle geometries; (2) a systematic five-model surrogate benchmark (Ridge, Random Forest, "
        "ExtraTrees, XGBoost, and ARD Matérn-5/2 GPR) audited on 131 training and 50 completely independent 3D OpenFOAM CFD verification cases; (3) quantitative uncertainty calibration "
        "and spatial uncertainty mapping demonstrating strong error–uncertainty alignment for ΔP and out-of-distribution geometry detection for MI; (4) an uncertainty-aware robust "
        "NSGA-II optimization study (λ ∈ {0, 0.5, 1.0, 2.0}) quantifying the trade-off between conservative performance and predictive reliability; and (5) multi-level validation "
        "spanning analytical Poiseuille benchmarking, mesh-independence analysis, Leave-One-Shape-Out (LOGO) testing, out-of-distribution Reynolds/fluid scaling verification, and 50-case CFD confirmation."
    ]),
    ("2. Literature Review", [
        "Early passive micromixer research established canonical flow-manipulation mechanisms, including 3D serpentine channels {{cite:liu2000passive}}, staggered herringbone grooves "
        "{{cite:stroock2002chaotic,ansari2007shape,hossain2010shape}}, and static baffle/obstacle arrays {{cite:engler2004numerical,aubin2005design}}. "
        "Comprehensive reviews {{cite:nguyen2005micromixers,lee2011microfluidic,cai2017review,raza2020review}} consistently highlight that laminar micromixing at Re ~ 1–10 "
        "is particularly challenging because inertia-driven Dean vortices remain weak while molecular diffusion timescales still exceed residence times (Pe ≫ 1).",
        "Subsequent studies combined 3D CFD with classical response-surface or surrogate-assisted multi-objective optimization. Afzal and Kim {{cite:afzal2014three}} performed three-objective optimization "
        "of staggered herringbone mixers, while Nikpour and Mohebbi {{cite:nikpour2022optimization}} compared multiple baffle shapes using CFD, design of experiments (DOE), and meta-heuristics. "
        "Nai et al. {{cite:nai2023effect}} and Zheng et al. {{cite:zheng2024mixing}} systematically investigated baffled and obstacle-gap micromixers, confirming that staggered obstructions enhance cross-stream advection "
        "at the cost of elevated pressure drop.",
        "More recently, machine learning has accelerated microfluidic design automation. Lashkaripour et al. {{cite:lashkaripour2021machine}} demonstrated ML-driven design automation for microfluidic droplet "
        "generation in Nature Communications. For passive micromixers specifically, Naseri Karimvand et al. {{cite:naseri2024machine}} trained ML surrogates with genetic algorithms across ~1,000 micromixer designs with soft-lithography validation, "
        "Kundačina et al. {{cite:kundacina2025advancing}} introduced Bayesian optimization in Lab on a Chip, and Peng et al. {{cite:peng2026multi}} integrated 750 CFD simulations with multi-model ML and NSGA-II across multiple Reynolds regimes. "
        "Because large-scale CFD+ML+NSGA-II pipelines already exist in the literature, the distinct methodological focus of the present work is not merely coupling OpenFOAM with evolutionary search, "
        "but rather advancing sample-efficient physics-informed dimensionless and continuous shape-physics parameterization, QA-stratified and conformalized GPR uncertainty calibration, "
        "uncertainty-penalized robust Pareto optimization, Leave-One-Shape-Out unseen-geometry generalization, and transparent 50-case independent CFD auditing."
    ]),
    ("3. Physical Model and Governing Equations", [
        "We consider a three-dimensional rectangular microchannel of length L = 50.0 mm, width W = 1.0 mm, and depth H = 0.5 mm, yielding hydraulic diameter "
        "Dh = 2WH / (W + H) = 0.6667 mm. Two parallel aqueous streams enter at x = 0 with identical uniform velocity U_in and distinct passive scalar concentrations "
        "(C = 1 in the lower half-width, C = 0 in the upper half-width). Starting at axial coordinate x₁ = 15.5 mm, N staggered baffles (N ∈ {2, 3, …, 8}) protrude "
        "alternately from the bottom and top side walls with height h ∈ [0.20, 0.45] mm, base thickness t ∈ [0.30, 1.50] mm, and axial center-to-center pitch S ∈ [1.10, 5.40] mm. "
        "Four baffle cross-sectional families are parameterized identically: rectangular (RECT, solid-area fraction α_area = 1.000), trapezoidal with tip-to-base ratio 0.25 "
        "(TRAP, α_area = 0.625), smoothstep rounded-triangular (ROUND, α_area = 0.500), and sharp triangular (TRI, α_area = 0.500). "
        "Geometric feasibility requires a longitudinal clear gap S − t ≥ 0.025 mm and outlet margin L − [15.5 + (N − 1)S + t/2] ≥ 1.0 mm (Table 1; Figure 2).",
        "Under steady, incompressible, laminar, Newtonian flow assumptions with constant density ρ = 1000 kg/m³ and dynamic viscosity μ = 10⁻³ Pa·s (kinematic viscosity ν = 10⁻⁶ m²/s), "
        "the governing conservation of mass and momentum (Navier–Stokes) equations are:",
        ("eq", 1),
        ("eq", 2),
        "subject to no-slip velocity boundary conditions (u = 0) on all channel and baffle walls, uniform inlet velocity U_in = 0.00501 m/s corresponding to Re = ρ U_in Dh / μ = 3.34, "
        "and fixed zero reference gauge pressure at the outlet (p_out = 0). Body forces are neglected in horizontal microchannels.",
        "Once the steady velocity field u is converged, passive species mixing is governed by the steady advection–diffusion scalar transport equation:",
        ("eq", 3),
        "with molecular diffusion coefficient D = 10⁻⁹ m²/s, yielding Schmidt number Sc = ν/D = 1000 and Péclet number Pe = Re·Sc = 3340. "
        "Zero-flux Neumann conditions (∂C/∂n = 0) are applied on all solid walls and the outlet. Two conflicting engineering objectives are extracted at the outlet plane:",
        ("eq", 4),
        ("eq", 5),
        "where φ_i = (u_i · n_i) A_i > 0 denotes the forward outward volumetric flux through outlet face i (enforcing a strict non-negative reverse-flow guard), "
        "C̄ = 0.5 for equal inlet flow rates, σ_max = √[C̄(1 − C̄)] = 0.5 represents the completely unmixed state, and p̄_in, p̄_out are area-weighted static pressures across the inlet and outlet patches. "
        "Forward-volume-flux weighting is essential in laminar microchannels because near-wall low-velocity regions carry negligible mass flow relative to the parabolic core; area-only averaging would bias MI toward wall boundary layers. "
        "The design problem seeks to simultaneously maximize MI and minimize ΔP."
    ]),
    ("4. CFD Methodology and Multi-Level Numerical Verification", [
        "All simulations were executed using the open-source finite-volume framework OpenFOAM v14 {{cite:greenshields2026openfoam}} orchestrated via reproducible Python automation scripts. "
        "Body-fitted 3D structured hexahedral meshes were generated programmatically via blockMesh for each baffle family and parameter tuple, maintaining a nominal cross-sectional "
        "resolution of 72 cells across width W and 18 layers across depth H (~741,312 cells at the medium mesh level; Figure 3). "
        "Momentum–pressure coupling used the steady SIMPLE algorithm with bounded Gauss linearUpwind discretization for momentum and GAMG/smoothSolver tolerances of 10⁻⁸. "
        "Using the converged frozen velocity field, scalar transport was solved with bounded Gauss deferred vanLeer01 discretization and solver tolerance 10⁻¹² (10 inner corrections) "
        "to strictly preserve boundedness and mitigate artificial numerical diffusion (Table 2). To justify the staggered baffle architecture prior to full design-space exploration, "
        "a matched two-baffle rectangular benchmark (h = 0.286 mm, t = 0.622 mm, Re = 3.34) compared staggered versus symmetric opposing placements: the staggered layout simultaneously "
        "delivered higher mixing (MI = 20.78% vs. 20.54%) and lower pressure drop (ΔP = 18.03 vs. 18.59 Pa) by inducing continuous serpentine deflection instead of abrupt single-plane throat constriction (Figure 4). "
        "Midplane scalar concentration contours comparing all four baffle cross-sectional families under identical three-baffle dimensions are shown in Figure 5.",
        "Following the multi-level validation hierarchy, numerical reliability was audited across three CFD verification gates before surrogate training: "
        "(i) Level 1 (Solver Convergence & Automated QA Gates): Every case was audited against relative tracer flux conservation (< 10⁻⁶), "
        "scalar stationarity across the final five checkpoints (< 10⁻⁵), and physical boundedness (0 ≤ C ≤ 1). Across the 131 completed training cases, 130/131 satisfied "
        "strict tracer conservation (< 10⁻⁶, typical ~10⁻⁹), 103/131 satisfied strict scalar stationarity, and 60/131 met zero numerical overshoot (bounds within ~10⁻⁴ where flagged). "
        "(ii) Level 3 (Analytical Straight-Channel Poiseuille Benchmark): On the obstacle-free rectangular microchannel (Table 3, Figure 6a–b), both simulated ΔP and the mid-length parabolic velocity profile U_x(y) at x = 25 mm converged monotonically "
        "toward the exact rectangular Hagen–Poiseuille analytical solution (ΔP_exact = 17.527 Pa) as mesh size increased from 32,768 cells (3.821% ΔP error, 2.209% L₂ velocity error) to 110,592 cells "
        "(1.758% ΔP error, 1.027% velocity error) and 373,248 cells (0.800% ΔP error, 0.466% velocity error), confirming solver, boundary-condition, and fluid-property correctness. "
        "(iii) Level 2 (Baffled Micromixer Mesh Independence): On a representative staggered baffled mixer (Table 3, Figure 6c), ΔP varied by only +0.48% from Coarse (372,708 cells: 18.394 Pa) "
        "to Medium (741,312 cells: 18.483 Pa) and +0.22% from Medium to Fine (1,496,610 cells: 18.524 Pa), confirming complete hydrodynamic mesh independence at the Medium mesh. "
        "In contrast, MI decreased from 44.28% (Coarse) and 43.02% (Medium) to 34.69% (Fine), transparently reflecting persistent high-Péclet (Pe = 3340) numerical diffusion sensitivity "
        "in scalar advection. Because running 185+ cases at 1.5M+ cells was computationally infeasible on workstation resources, the Medium mesh (~741k cells) was fixed uniformly across "
        "all 185 simulations so surrogate comparisons remain internally consistent, while this scalar resolution limitation is explicitly documented in Section 12."
    ]),
    ("5. Dataset Generation", [
        "To balance structured coverage with space-filling exploration, the numerical dataset was constructed in two stages (Figure 7): "
        "(1) a 32-case baseline factorial DOE matrix spanning N ∈ [3, 8], h ∈ [0.20, 0.45] mm, t ∈ [0.30, 1.00] mm, and S ∈ [2.00, 5.40] mm; and "
        "(2) 100 space-filling Latin Hypercube Sampling (LHS) {{cite:mckay1979comparison}} designs across two batches covering N ∈ [2, 8], h ∈ [0.20, 0.45] mm, "
        "t ∈ [0.30, 1.50] mm, and S ∈ [1.00, 5.40] mm. Excluding one incomplete record (LHS03_036), the finalized training corpus contains exactly n = 131 valid 3D CFD cases "
        "balanced across all four baffle families: 31 RECT, 34 TRAP, 34 ROUND, and 32 TRI. Training responses span MI ∈ [20.17%, 79.88%] and ΔP ∈ [17.77, 26.25] Pa.",
        "Separately, 50 brand-new unseen designs (never used during surrogate fitting or hyperparameter tuning) were selected prospectively and simulated independently in OpenFOAM "
        "using identical mesh and solver settings: 25 Pareto design-search candidates (TIM_THIET_KE) and 25 general design-space candidates (DU_DOAN_THIET_KE), covering "
        "29 TRAP, 7 RECT, 7 ROUND, and 7 TRI geometries (MI ∈ [20.30%, 83.48%], ΔP ∈ [17.61, 27.35] Pa). "
        "Because 28/131 training cases and 32/50 validation cases (concentrated in high-blockage, high-MI geometries) did not satisfy the strict 10⁻⁵ scalar stationarity gate while still satisfying global tracer flux conservation (< 10⁻⁶), "
        "we explicitly audited QA-filtering sensitivity: restricting training exclusively to the 103 strictly stationary training cases caused VAL-50 MI RMSE to degrade severely from 4.40% to "
        f"{qa_aud['train_qa_pass_only_n103']['val50_all_MI']['RMSE']:.2f}% (and even degraded the 18 strictly stationary validation cases from {qa_aud['val_qa_pass_n18']['MI']['RMSE']:.2f}% to {qa_aud['train_qa_pass_only_n103']['val18_qapass_MI']['RMSE']:.2f}%) "
        "because removing high-blockage points starves the surrogate in the high-MI region. Accordingly, all 131 flux-conserving training records are retained for surrogate fitting, while Section 8 transparently reports both aggregate (n = 50) and QA-stratified (n = 18 stationary vs. n = 32 flagged) validation metrics. "
        "Additionally, four preliminary out-of-distribution (OOD) CFD stress-test cases (Cases A–D: reference N = 8, extrapolated N = 10, elevated Re = 10.0, and 1.5× increased density and viscosity at fixed Re = 3.34) were simulated to probe low-Re physical scaling."
    ]),
    ("6. Physics-Informed Dimensionless Feature Representation", [
        "Conventional surrogate pipelines map dimensional inputs X_raw = [N, h, t, S, one-hot(shape)] directly to dimensional outputs [MI, ΔP]. "
        "This representation ignores hydraulic scaling laws and renders categorical baffle shapes mutually orthogonal, preventing knowledge transfer across geometry families. "
        "We formulate a 13-feature physics-informed dimensionless representation X_PI grounded in laminar internal-flow mechanics: "
        "(i) Geometric ratios: blockage ratio β = h/W (governing core acceleration), thickness-to-hydraulic-diameter ratio t* = t/Dh (governing wall-shear length per baffle), "
        "pitch-to-width ratio S* = S/W, inter-baffle cavity aspect ratio S/h, dimensionless clear gap (S − t)/W, and baffled channel fraction L_baffle/L = [(N − 1)S + t]/L; "
        "(ii) Continuous shape-physics descriptors: exact cross-sectional solid-area fraction α_area = A_baffle/(h·t) ∈ {1.000, 0.625, 0.500, 0.500}, "
        "tip-width ratio κ_tip ∈ {1.00, 0.25, 0.00, 0.00}, and leading-edge sharpness indicator κ_edge ∈ {1.00, 0.65, 0.20, 1.00}, enabling smooth interpolation across unseen obstacle families; "
        "(iii) Composite hydrodynamic indices: cumulative solid obstruction Φ_block = N·β·α_area (proxy for total form and friction drag), "
        "constriction–expansion intensity Ψ_mix = N·[β/(1 − β)]/(S/W) (proxy for cumulative advective shear stretching), and solid volume fraction V_solid/V_channel; and "
        "(iv) Dimensionless pressure scaling: rather than regressing ΔP in Pascals directly, the surrogate predicts the dimensionless viscous resistance factor "
        "ΔP* = ΔP / ΔP_visc, where ΔP_visc = μ U_in L / Dh² (= 0.5636 Pa at reference conditions), encoding viscous-dominated laminar proportionality ΔP ∝ μ U_in L / Dh² in the low-Reynolds regime.",
        "Feature-Group Ablation Justification: To verify that each physics-informed descriptor group contributes genuine predictive power rather than arbitrary heuristic expansion, "
        "we conducted a staged ablation on PI-GPR evaluated identically under 5-fold CV (n = 131) and independent VAL-50 (n = 50). "
        f"(A0) Raw dimensional inputs + one-hot shape yielded VAL-50 MI RMSE = {abl['A0_Raw_Dim_OH']['val50_MI']['RMSE']:.2f}% (R² = {abl['A0_Raw_Dim_OH']['val50_MI']['R2']:.3f}, ΔP RMSE = {abl['A0_Raw_Dim_OH']['val50_dP']['RMSE']:.3f} Pa). "
        f"(A1) Pure dimensionless geometric ratios + one-hot shape offered no gain alone (VAL-50 MI RMSE = {abl['A1_GeomRatios_OH']['val50_MI']['RMSE']:.2f}%, R² = {abl['A1_GeomRatios_OH']['val50_MI']['R2']:.3f}), confirming that naive rescaling is insufficient. "
        f"(A2) Replacing discrete one-hot indicators with continuous shape-physics descriptors (α_area, κ_tip, κ_edge) lowered VAL-50 MI RMSE to {abl['A2_GeomRatios_ShapePhys']['val50_MI']['RMSE']:.2f}% (R² = {abl['A2_GeomRatios_ShapePhys']['val50_MI']['R2']:.3f}) and cut ΔP RMSE to {abl['A2_GeomRatios_ShapePhys']['val50_dP']['RMSE']:.3f} Pa. "
        f"(A3–A4) Adding the physically motivated composite hydrodynamic indices (Φ_block, Ψ_mix, V_solid/V_channel) drove the decisive leap, cutting VAL-50 MI RMSE in half to {abl['A4_Full_PI_Dimless_ScaledDP']['val50_MI']['RMSE']:.2f}% (R² = {abl['A4_Full_PI_Dimless_ScaledDP']['val50_MI']['R2']:.3f}), "
        "while ΔP* viscous scaling preserves exact fixed-Re invariance (ΔP CV5 RMSE = 0.260 Pa) and enables low-Re fluid/velocity scaling."
    ]),
    ("7. Surrogate Modeling and Five-Model Benchmark", [
        "To ensure fair model selection rather than relying on a single algorithm, five surrogate families were benchmarked across three feature representations "
        "(Raw dimensional, PI-Dimless continuous, and PI-Dimless + One-Hot): Ridge regression {{cite:hoerl1970ridge}}, Random Forest {{cite:breiman2001random}}, "
        "ExtraTrees {{cite:geurts2006extremely}}, XGBoost {{cite:chen2016xgboost}}, and Gaussian Process Regression (GPR) {{cite:rasmussen2006gaussian}} with an Automatic Relevance "
        "Determination (ARD) Matérn-5/2 kernel plus a WhiteKernel noise term:",
        ("eq", 6),
        "where r = √[Σ_d ((x_d − x′_d)/l_d)²] assigns an independent length-scale l_d per feature optimized via log-marginal likelihood maximization (6–8 random restarts). "
        "All models were evaluated identically under 5-fold stratified cross-validation (stratified by baffle shape on the 131 training cases) and on the completely unseen 50-case CFD verification set.",
        f"Table 4 and Figure 8 summarize the complete benchmark. Three decisive findings emerge: "
        f"(1) Superiority of GPR over tree ensembles and linear baselines: Under 5-fold CV, GPR dominates pressure drop across every representation (PI-Dimless GPR: "
        f"RMSE = {b_pi['GPR']['cv5_dP']['RMSE']:.3f} Pa, MAE = {b_pi['GPR']['cv5_dP']['MAE']:.3f} Pa, R² = {b_pi['GPR']['cv5_dP']['R2']:.3f}, vs. ExtraTrees RMSE = {b_pi['ExtraTrees']['cv5_dP']['RMSE']:.3f} Pa, R² = {b_pi['ExtraTrees']['cv5_dP']['R2']:.3f} "
        f"and XGBoost RMSE = {b_pi['XGBoost']['cv5_dP']['RMSE']:.3f} Pa). For MI on 5-fold CV, PI-Dimless+OneHot GPR achieves the highest accuracy (RMSE = {b_pioh['GPR']['cv5_MI']['RMSE']:.2f}%, R² = {b_pioh['GPR']['cv5_MI']['R2']:.3f}). "
        f"(2) Dramatic out-of-sample gain from physics-informed dimensionless features (RQ1): On the 50 completely unseen CFD cases, Raw GPR yields MI RMSE = {b_raw['GPR']['val50_all_MI']['RMSE']:.2f}% (R² = {b_raw['GPR']['val50_all_MI']['R2']:.3f}), "
        f"whereas PI-Dimless GPR cuts MI RMSE by 53.9% down to {b_pi['GPR']['val50_all_MI']['RMSE']:.2f}% (MAE = {b_pi['GPR']['val50_all_MI']['MAE']:.2f}%, R² = {b_pi['GPR']['val50_all_MI']['R2']:.3f}, MAPE = {b_pi['GPR']['val50_all_MI']['MAPE_percent']:.2f}%). "
        f"Similarly, PI-Dimless features improve Ridge CV5 ΔP R² from {b_raw['Ridge']['cv5_dP']['R2']:.3f} to {b_pi['Ridge']['cv5_dP']['R2']:.3f} and lower XGBoost VAL50 MI RMSE from {b_raw['XGBoost']['val50_all_MI']['RMSE']:.2f}% to {b_pi['XGBoost']['val50_all_MI']['RMSE']:.2f}%. "
        f"(3) Smooth kernel advantage near Pareto extremes: Tree ensembles (RF, ExtraTrees, XGBoost) produce piecewise-constant predictions that cannot smoothly follow sharp high-MI ridges "
        f"at high blockage and N = 7–8, explaining why ExtraTrees plateaued at VAL50 MI RMSE = {b_pi['ExtraTrees']['val50_all_MI']['RMSE']:.2f}% whereas ARD Matérn-5/2 PI-GPR reached {b_pi['GPR']['val50_all_MI']['RMSE']:.2f}%."
    ]),
    ("8. Uncertainty Estimation and Calibration", [
        "A core advantage of GPR is its closed-form posterior predictive distribution y(x) ~ N(μ(x), σ²(x)), yielding both point estimate μ(x) and epistemic-plus-aleatoric "
        "standard deviation σ(x). We quantitatively audited uncertainty reliability using Spearman rank correlation ρs(σ, |e|) between predicted uncertainty and true absolute CFD error, "
        "prediction interval coverage probability (PICP) at nominal 68.3% (±1σ) and 95.0% (±1.96σ), and error stratification between the lowest-uncertainty quartile (Q1) and highest-uncertainty quartile (Q4).",
        f"On 5-fold cross-validation (n = 131), PI-GPR uncertainty correlates significantly with true error for both MI (ρs = {u_cv_mi['spearman_rho']:.3f}, p = {u_cv_mi['spearman_p']:.2e}; "
        f"PICP_68 = {u_cv_mi['PICP_68']:.1f}%, PICP_95 = {u_cv_mi['PICP_95']:.1f}%) and ΔP (ρs = {u_cv_dp['spearman_rho']:.3f}, p = {u_cv_dp['spearman_p']:.2e}; "
        f"PICP_68 = {u_cv_dp['PICP_68']:.1f}%, PICP_95 = {u_cv_dp['PICP_95']:.1f}%). "
        f"On the 50 completely unseen CFD cases (Figure 9b), ΔP uncertainty exhibits exceptionally strong error discrimination: ρs = {u_va_dp['spearman_rho']:.3f} (p = {u_va_dp['spearman_p']:.2e}), "
        f"with near-ideal 1σ coverage (PICP_68 = {u_va_dp['PICP_68']:.1f}%, PICP_95 = {u_va_dp['PICP_95']:.1f}%). Strikingly, true CFD ΔP MAE in the most confident quartile "
        f"is just {u_va_dp['MAE_Q1_lowest_unc']:.3f} Pa compared to {u_va_dp['MAE_Q4_highest_unc']:.3f} Pa in the highest-uncertainty quartile—a 34-fold separation proving that σ_ΔP reliably flags risky designs.",
        f"In contrast, on the aggregate 50 unseen cases, native homoscedastic MI uncertainty exhibits weak rank correlation (ρs = {u_va_mi['spearman_rho']:.3f}, p = {u_va_mi['spearman_p']:.2f}) "
        f"and interval under-coverage (PICP_68 = {u_va_mi['PICP_68']:.1f}%, PICP_95 = {u_va_mi['PICP_95']:.1f}%). "
        "QA-stratified auditing pinpoints the exact physical root cause (Figure 9c): on the 18 strictly stationary validation cases (stationarity < 10⁻⁵), "
        f"PI-GPR achieves exceptional accuracy and reliable uncertainty alignment (MI MAE = {qa_aud['val_qa_pass_n18']['MI']['MAE']:.2f}%, RMSE = {qa_aud['val_qa_pass_n18']['MI']['RMSE']:.2f}%, "
        f"Spearman ρs = {qa_aud['val_qa_pass_n18']['MI']['spearman_rho']:.3f}, PICP_95 = {qa_aud['val_qa_pass_n18']['MI']['PICP_95']:.1f}%), "
        f"whereas on the 32 non-stationary validation runs, high-Péclet (Pe = 3340) scalar convergence noise inflates MI error nine-fold (MAE = {qa_aud['val_qa_flagged_n32']['MI']['MAE']:.2f}%, "
        f"RMSE = {qa_aud['val_qa_flagged_n32']['MI']['RMSE']:.2f}%, ρs = {qa_aud['val_qa_flagged_n32']['MI']['spearman_rho']:.3f}, PICP_95 = {qa_aud['val_qa_flagged_n32']['MI']['PICP_95']:.1f}%), exceeding a stationary homoscedastic WhiteKernel variance.",
        "Distribution-Free Studentized Conformal Calibration: To restore valid finite-sample predictive coverage without leaking any validation information, "
        "we calibrate studentized residuals s_i = |y_i − μ_OOF,i| / σ_OOF,i strictly on the 131 out-of-fold training predictions and apply the resulting empirical quantiles "
        f"(q_95 = {conf['MI']['q95_studentized']:.2f} for MI; q_95 = {conf['dP']['q95_studentized']:.2f} for ΔP) to the unseen 50-case validation set (Figure 9c). "
        f"Studentized conformalization raises aggregate VAL-50 95% coverage from {conf['MI']['native_val50']['PICP_95']:.1f}% to {conf['MI']['studentized_conformal_val50']['PICP_95']:.1f}% for MI "
        f"(preserving 100.0% coverage on the 18 stationary cases) and from {conf['dP']['native_val50']['PICP_95']:.1f}% to {conf['dP']['studentized_conformal_val50']['PICP_95']:.1f}% for ΔP. "
        "Meanwhile, the 2D spatial uncertainty map over (h/W, S/W) (Figure 9a) clearly delineates low-uncertainty dense training valleys (σ_MI ~ 0.7–1.1%) versus sparse design-space corners (σ_MI > 2.2%), "
        "and Leave-One-Shape-Out tests (Section 10) show σ_MI automatically spiking 10×–18× when extrapolating to an unseen extreme shape."
    ]),
    ("9. Robust Multi-Objective Optimization (NSGA-II)", [
        "Using the trained PI-GPR surrogates inside pymoo's NSGA-II evolutionary optimizer {{cite:deb2002fast}} (population size 120, 120 generations, fixed primary seed 42 plus 5-seed stability verification), we enforce exact geometric feasibility "
        "(S − t ≥ 0.025 mm; 15.5 + (N − 1)S + t/2 ≤ 49.0 mm) and physical Mixing Index boundedness (μ_MI ≤ 99.5%). To prevent the optimizer from exploiting unverified high-uncertainty regions, "
        "we compare conventional risk-neutral optimization (λ = 0) against uncertainty-penalized robust optimization across λ ∈ {0.5, 1.0, 2.0}, corresponding directly to conservative 0.5σ, 1σ (~84% one-sided), and 2σ (~97.7% one-sided) engineering safety bounds:",
        ("eq", 7),
        ("eq", 8),
        f"Figures 10 and 11 and Table 5 present the resulting Pareto fronts and representative designs. Across all four penalty levels, a clear hydrodynamic hierarchy emerges: "
        f"trapezoidal baffles (TRAP, 114–116 of 120 Pareto solutions) overwhelmingly dominate the moderate-to-high mixing Pareto front (MI ~ 45%–99.5% at ΔP ~ 18.0–21.2 Pa), "
        f"whereas rounded-triangular baffles (ROUND, 4–6 solutions, N = 2, h/W = 0.20) dominate the ultra-low-pressure end (ΔP = 17.58 Pa, barely 0.19 Pa above the straight channel). "
        f"Physically, sharp rectangular baffles (RECT, α_area = 1.000) force abrupt 90° flow contractions that generate low-velocity corner dead zones upstream and downstream of each baffle, "
        f"dissipating viscous pressure energy without proportionally stretching the concentration interface. Conversely, the inclined flanks and 0.25-width plateau of TRAP baffles (α_area = 0.625) "
        f"smoothly guide the main laminar stream into a sustained serpentine S-path, maximizing cross-stream interfacial folding per unit ΔP; smoothstep ROUND baffles (α_area = 0.500) further streamline "
        f"wall attachment, minimizing form drag when pressure budgets are tightly constrained.",
        f"Increasing the robustness penalty from λ = 0.0 to 2.0 produces a clean, monotonic safety shift (Figure 11b): mean Pareto uncertainty drops by 15.6% in MI "
        f"(σ_MI: {ro['lambda_0.0']['mean_MI_std']:.2f}% → {ro['lambda_0.5']['mean_MI_std']:.2f}% → {ro['lambda_1.0']['mean_MI_std']:.2f}% → {ro['lambda_2.0']['mean_MI_std']:.2f}%) "
        f"and by 35.6% in ΔP (σ_ΔP: {ro['lambda_0.0']['mean_dP_std']:.3f} → {ro['lambda_0.5']['mean_dP_std']:.3f} → {ro['lambda_1.0']['mean_dP_std']:.3f} → {ro['lambda_2.0']['mean_dP_std']:.3f} Pa). "
        f"Crucially, the mean Euclidean nearest-neighbor distance from Pareto solutions to verified CFD training points shrinks by 32.6% (from {ro['lambda_0.0']['mean_nn_dist']:.2f} at λ = 0 "
        f"to {ro['lambda_2.0']['mean_nn_dist']:.2f} at λ = 2.0), confirming that uncertainty penalization systematically steers NSGA-II away from speculative extrapolation pockets into well-supported CFD regions. "
        f"At the balanced knee design (Table 5), shifting from Conventional Knee (λ = 0: TRAP, N = 8, h/W = 0.253, S/W = 2.243, MI = {ro['lambda_0.0']['knee_design']['MI_mu']:.2f} ± {ro['lambda_0.0']['knee_design']['MI_std']:.2f}%, "
        f"ΔP = {ro['lambda_0.0']['knee_design']['dP_mu']:.3f} ± {ro['lambda_0.0']['knee_design']['dP_std']:.3f} Pa) to Conservative Knee (λ = 2: TRAP, N = 8, h/W = 0.268, S/W = 3.155, "
        f"MI = {ro['lambda_2.0']['knee_design']['MI_mu']:.2f} ± {ro['lambda_2.0']['knee_design']['MI_std']:.2f}%, ΔP = {ro['lambda_2.0']['knee_design']['dP_mu']:.3f} ± {ro['lambda_2.0']['knee_design']['dP_std']:.3f} Pa) "
        f"reduces pressure uncertainty by 34.2% and training-support distance from {ro['lambda_0.0']['knee_design']['nn_dist_train']:.2f} to {ro['lambda_2.0']['knee_design']['nn_dist_train']:.2f} at a negligible 0.21 Pa trade-off. "
        f"Multi-Seed Evolutionary Stability: Repeating NSGA-II across five independent random seeds (42, 101, 202, 303, 404) confirms tight statistical repeatability: "
        f"at λ = 0, mean Pareto metrics remain σ_MI = {ms_nsga['lambda_0.0']['summary']['mean_sigma_MI']['mean']:.3f} ± {ms_nsga['lambda_0.0']['summary']['mean_sigma_MI']['std']:.3f}%, "
        f"σ_ΔP = {ms_nsga['lambda_0.0']['summary']['mean_sigma_dP']['mean']:.3f} ± {ms_nsga['lambda_0.0']['summary']['mean_sigma_dP']['std']:.3f} Pa, and NN distance = {ms_nsga['lambda_0.0']['summary']['mean_nn_dist']['mean']:.2f} ± {ms_nsga['lambda_0.0']['summary']['mean_nn_dist']['std']:.2f}; "
        f"at λ = 2.0, every seed consistently shifts inward to σ_MI = {ms_nsga['lambda_2.0']['summary']['mean_sigma_MI']['mean']:.3f} ± {ms_nsga['lambda_2.0']['summary']['mean_sigma_MI']['std']:.3f}%, "
        f"σ_ΔP = {ms_nsga['lambda_2.0']['summary']['mean_sigma_dP']['mean']:.3f} ± {ms_nsga['lambda_2.0']['summary']['mean_sigma_dP']['std']:.3f} Pa, NN distance = {ms_nsga['lambda_2.0']['summary']['mean_nn_dist']['mean']:.2f} ± {ms_nsga['lambda_2.0']['summary']['mean_nn_dist']['std']:.2f}, "
        f"TRAP Pareto share = {ms_nsga['lambda_2.0']['summary']['trap_pct']['mean']:.1f} ± {ms_nsga['lambda_2.0']['summary']['trap_pct']['std']:.1f}%, and balanced knee (MI = {ms_nsga['lambda_2.0']['summary']['knee_MI']['mean']:.1f} ± {ms_nsga['lambda_2.0']['summary']['knee_MI']['std']:.1f}%, ΔP = {ms_nsga['lambda_2.0']['summary']['knee_dP']['mean']:.2f} ± {ms_nsga['lambda_2.0']['summary']['knee_dP']['std']:.2f} Pa). "
        "Three-dimensional CFD flow-field inspection of a representative high-mixing seven-baffle trapezoidal candidate (Figure 14) directly corroborates this Pareto dominance: "
        "progressive scalar homogenization along the channel (Figure 14a) is driven by sustained alternating 3D streamline deflection (Figure 14b), transverse advective particle folding across successive staggered baffles (Figure 14c), "
        "and localized coherent Q-criterion shear/vortex cores anchored along the inclined baffle flanks and crest shoulders (Figure 14d–e)."
    ]),
    ("10. Independent CFD Verification and Generalization Validation", [
        "We evaluated out-of-sample reliability across four stringent validation protocols (Levels 5 and 6) beyond standard cross-validation:",
        f"10.1 Large-Scale Independent CFD Verification (n = 50, Table 6 & Figure 12): Across all 50 prospectively simulated unseen designs, the proposed PI-GPR reduces overall MI MAE "
        f"from 6.23% (baseline dimensional ExtraTrees) to {b_pi['GPR']['val50_all_MI']['MAE']:.2f}% (−53.2%), MI RMSE from 8.87% to {b_pi['GPR']['val50_all_MI']['RMSE']:.2f}% (−50.4%), "
        f"and raises MI R² from 0.772 to {b_pi['GPR']['val50_all_MI']['R2']:.3f}. The gain is largest precisely on the 25 high-mixing Pareto candidates (TIM_THIET_KE), where ExtraTrees suffered "
        f"MAE = 8.00% (RMSE = 10.54%, R² = 0.620) whereas PI-GPR achieved MAE = {b_pi['GPR']['val25_pareto_MI']['MAE']:.2f}% (RMSE = {b_pi['GPR']['val25_pareto_MI']['RMSE']:.2f}%, R² = {b_pi['GPR']['val25_pareto_MI']['R2']:.3f}, MAPE = {b_pi['GPR']['val25_pareto_MI']['MAPE_percent']:.2f}%). "
        f"For ΔP across all 50 cases, PI-GPR cuts MAE from 0.530 Pa to {b_pi['GPR']['val50_all_dP']['MAE']:.3f} Pa (MAPE = {b_pi['GPR']['val50_all_dP']['MAPE_percent']:.2f}%, R² = {b_pi['GPR']['val50_all_dP']['R2']:.3f}).",
        f"10.2 Leave-One-Shape-Out (LOGO) Unseen-Geometry Generalization (Level 5, Figure 13a): Training on three baffle families and testing on the completely held-out fourth family "
        f"reveals a striking physical contrast between one-hot and continuous physics descriptors. For pressure drop, PI-Dimless GPR outperforms Raw One-Hot GPR on ALL FOUR unseen geometries: "
        f"RECT ({logo['RECT']['Raw_dP']['RMSE']:.3f} → {logo['RECT']['PI_dP']['RMSE']:.3f} Pa, −28.3%), TRAP ({logo['TRAP']['Raw_dP']['RMSE']:.3f} → {logo['TRAP']['PI_dP']['RMSE']:.3f} Pa, −67.3%), "
        f"ROUND ({logo['ROUND']['Raw_dP']['RMSE']:.3f} → {logo['ROUND']['PI_dP']['RMSE']:.3f} Pa, −43.4%), and TRI ({logo['TRI']['Raw_dP']['RMSE']:.3f} → {logo['TRI']['PI_dP']['RMSE']:.3f} Pa, −50.9%). "
        f"For MI, PI-Dimless GPR lowers error on the two structurally interior shapes—ROUND ({logo['ROUND']['Raw_MI']['RMSE']:.2f}% → {logo['ROUND']['PI_MI']['RMSE']:.2f}%) and TRI ({logo['TRI']['Raw_MI']['RMSE']:.2f}% → {logo['TRI']['PI_MI']['RMSE']:.2f}%)—"
        f"while on the boundary-extreme shapes (RECT at α_area = 1.0, TRAP at α_area = 0.625), PI-GPR honestly inflates its predictive uncertainty σ_MI from 1.56%–1.93% (ROUND/TRI) "
        f"up to {logo['TRAP']['PI_MI_mean_sigma']:.2f}% (TRAP) and {logo['RECT']['PI_MI_mean_sigma']:.2f}% (RECT), automatically warning the designer against blind geometric extrapolation.",
        f"10.3 High-Baffle Extrapolation & Preliminary Low-Re Physical Scaling Stress Test (n = 4, Figure 13b): When trained exclusively on N ≤ 6 (n = 88) and evaluated on unseen high-baffle counts N ∈ {{7, 8}} (n = 43), "
        f"PI-GPR maintains strong MI extrapolation (RMSE = {high_n['PI_MI']['RMSE']:.2f}% vs. Raw {high_n['Raw_MI']['RMSE']:.2f}%), though ΔP extrapolation degrades ({high_n['PI_dP']['RMSE']:.3f} vs. {high_n['Raw_dP']['RMSE']:.3f} Pa) "
        f"due to nonlinear cumulative constriction at high N. On the four preliminary OOD CFD stress-test cases (Cases A–D), dimensionless viscous pressure scaling (ΔP* = ΔP / ΔP_visc) "
        f"substantially outperforms dimensional prediction in the viscous-dominated laminar regime: at Re = 10.0 (Case C, CFD = 58.570 Pa), relative error drops from {ood[2]['dP_raw_rel_err_pct']:.2f}% to {ood[2]['dP_pi_scaled_rel_err_pct']:.2f}%; "
        f"under 1.5× elevated density and viscosity at Re = 3.34 (Case D, CFD = 28.885 Pa), relative error drops from {ood[3]['dP_raw_rel_err_pct']:.2f}% to {ood[3]['dP_pi_scaled_rel_err_pct']:.2f}%. "
        "Importantly, linear viscous scaling ΔP ∝ μ U_in L / Dh² is physically valid only while viscous shear dominates over fluid inertia; as Re increases further (Re ≥ 20–50), quadratic inertial losses (∝ ρ U²) and secondary Dean/recirculation vortices will break linear scaling, so these n = 4 runs serve as preliminary low-Re checks rather than full-regime proof.",
        f"10.4 Sample-Efficiency Learning Curve (RQ4, Figure 13c): Evaluating PI-GPR versus Raw GPR across training budgets n ∈ {{25, 45, 65, 85, 105, 131}} (8 stratified repeats each on the fixed 50-case CFD test set) "
        f"shows that PI-Dimless GPR consistently beats Raw GPR at every budget. With just n = 45 CFD runs, PI-GPR already achieves MI RMSE = {lc[1]['PI_MI_RMSE_mean']:.2f}% (surpassing Raw GPR trained on all 131 cases at {lc[-1]['Raw_MI_RMSE_mean']:.2f}%), "
        f"and ΔP accuracy saturates near n = 65 cases ({lc[2]['PI_dP_RMSE_mean']:.3f} Pa vs. {lc[-1]['PI_dP_RMSE_mean']:.3f} Pa at n = 131), demonstrating a 50%–65% potential reduction in CFD budget."
    ]),
    ("11. Discussion: Answering Research Questions RQ1–RQ6", [
        f"RQ1 (Do physics-informed dimensionless descriptors improve generalization?): Yes—decisively. On 50 independent CFD cases, PI-Dimless GPR cut MI RMSE by 53.9% "
        f"({b_raw['GPR']['val50_all_MI']['RMSE']:.2f}% → {b_pi['GPR']['val50_all_MI']['RMSE']:.2f}%, R² = {b_pi['GPR']['val50_all_MI']['R2']:.3f}); on Leave-One-Shape-Out tests, "
        f"unseen-shape ΔP RMSE fell by 28.3%–67.3% across all four shapes; and preliminary low-Re viscous scaling stress tests (n = 4) cut OOD ΔP error from 33.4%–67.2% down to 0.13%–1.69%.",
        f"RQ2 (Does GPR uncertainty correlate with true prediction error?): Yes for hydrodynamically and scalar-converged targets, and with conformal calibration across the full validation set. "
        f"On 50 unseen CFD cases, native ΔP uncertainty achieved Spearman ρs = {u_va_dp['spearman_rho']:.3f} (p = {u_va_dp['spearman_p']:.2e}) with a 34× error gap between Q1 and Q4 uncertainty quartiles; "
        f"on the 18 strictly stationary validation runs, native MI uncertainty also achieved strong alignment (MAE = {qa_aud['val_qa_pass_n18']['MI']['MAE']:.2f}%, ρs = {qa_aud['val_qa_pass_n18']['MI']['spearman_rho']:.3f}, PICP_95 = 100%). "
        f"On the 32 non-stationary high-Péclet cases, native homoscedastic MI intervals under-covered (PICP_95 = 43.8%), but zero-leakage out-of-fold studentized conformalization restored overall 50-case 95% coverage to {conf['MI']['studentized_conformal_val50']['PICP_95']:.1f}% (MI) and {conf['dP']['studentized_conformal_val50']['PICP_95']:.1f}% (ΔP).",
        f"RQ3 (Does uncertainty-aware optimization find more robust designs?): Yes. Increasing λ from 0 to 2 monotonically reduced Pareto uncertainty by 35.6% in ΔP and 15.6% in MI "
        f"while pulling solutions 32.6% closer to CFD-verified training support, providing engineers with tunable risk-adjusted Pareto fronts.",
        f"RQ4 (Can the required number of CFD simulations be reduced?): Yes. PI-GPR achieved lower unseen MI error with 45–65 CFD runs than Raw GPR achieved with 131 runs, "
        f"and ΔP converged by ~65 runs—highlighting the high leverage of physics-informed features when CFD budgets are tight.",
        f"RQ5 (Are AI-selected Pareto designs confirmed by independent CFD?): Yes. Across 25 unseen Pareto candidates, PI-GPR achieved MI MAE = {b_pi['GPR']['val25_pareto_MI']['MAE']:.2f}% (R² = {b_pi['GPR']['val25_pareto_MI']['R2']:.3f}) "
        f"and ΔP MAE = {b_pi['GPR']['val25_pareto_dP']['MAE']:.3f} Pa (MAPE = {b_pi['GPR']['val25_pareto_dP']['MAPE_percent']:.2f}%), cutting error by more than half relative to the prior ExtraTrees model.",
        f"RQ6 (What is the physical MI–ΔP trade-off across baffle families?): At Re = 3.34, mixing efficiency increases steeply with baffle count N and blockage β = h/W "
        f"(raising MI from ~21% to >80% with only ~2–3.5 Pa additional pressure loss over the 17.4 Pa straight channel). Trapezoidal baffles offer the best mixing-per-unit-pressure-drop "
        f"across moderate-to-high MI, whereas rounded-triangular baffles provide minimal hydraulic drag when pressure budgets are tightly constrained."
    ]),
    ("12. Limitations and Pre-Publication Remediation Roadmap", [
        "Four limitations must be acknowledged transparently alongside concrete engineering actions required to extend this framework toward high-tier Q1 archival standards: "
        "(1) High-Péclet scalar grid sensitivity and stationarity (Priority 1 — CFD Fidelity): While ΔP achieved full hydrodynamic mesh independence (+0.22% from Medium to Fine, Table 3), "
        "MI remained sensitive to grid resolution (43.02% vs. 34.69% at Pe = 3340) due to numerical diffusion, and 32/50 validation runs exceeded the strict 10⁻⁵ scalar stationarity gate—accounting for the 9× error gap between stationary (RMSE = 0.58%) and flagged (RMSE = 5.48%) validation subsets. "
        "Remediation plan: re-run non-stationary cases with transient bounded advection or adaptive mesh refinement around baffle shear layers, and pair the Medium corpus with a Fine-mesh subset via multi-fidelity Co-Kriging. "
        "(2) Fixed training Reynolds number and limited OOD matrix (Priority 2 — Multi-Regime Generalization): All 131 training and 50 validation cases were simulated at Re = 3.34 (Pe = 3340), and OOD scaling was probed only on n = 4 preliminary cases. "
        "Because quadratic inertial losses (∝ ρ U²) and inertial vortices break linear viscous scaling at higher Re, remediation requires expanding the CFD matrix across Re ∈ {1, 3.34, 5, 10, 20}, multiple viscosities, and multiple molecular diffusivities while evaluating both MI and ΔP. "
        "(3) Heteroscedastic CFD noise and active learning (Priority 3 — Surrogate UQ): Although zero-leakage studentized conformal prediction restored overall VAL-50 95% coverage to 88.0% (MI) and 98.0% (ΔP), "
        "replacing the stationary WhiteKernel with a heteroscedastic GPR noise model coupled with uncertainty-driven active learning will directly separate epistemic from numerical-convergence variance. "
        "(4) Absence of experimental microfabrication (Priority 4 — Physical Validation): All verification in the current study is numerical; fabricating representative robust-knee TRAP and ROUND prototypes "
        "(e.g., via soft-lithography PDMS) for fluorescence mixing microscopy and differential pressure measurements remains an essential final validation milestone."
    ]),
    ("13. Conclusions", [
        "This study developed and rigorously validated an open-source, physics-informed, uncertainty-aware surrogate modeling and robust multi-objective optimization framework "
        "for staggered passive microfluidic micromixers across four baffle geometry families and 185 three-dimensional OpenFOAM simulations. The empirical findings substantiate five core conclusions: "
        "(1) Physics-informed dimensionless geometric descriptors, continuous shape physics, and composite hydrodynamic indices dramatically improve surrogate generalization—cutting 50-case unseen MI RMSE by 53.9% "
        "(R² = 0.944 vs. 0.737 for Raw GPR), lowering unseen-shape ΔP RMSE across all four baffle families by 28.3%–67.3%, and reducing preliminary low-Re OOD pressure errors (n = 4) from 33%–67% to 0.13%–1.69%. "
        "(2) ARD Matérn-5/2 GPR provides superior accuracy (CV5 ΔP R² = 0.973; VAL50 MI R² = 0.944; VAL-18 QA-Pass MI MAE = 0.47%, RMSE = 0.58%) and actionable uncertainty estimates that correlate strongly "
        "with true CFD error on ΔP (ρs = 0.711, p = 7.2 × 10⁻⁹) and stationary MI (ρs = 0.501, PICP_95 = 100%), while zero-leakage studentized conformalization restores aggregate VAL-50 95% coverage to 88.0% (MI) and 98.0% (ΔP). "
        "(3) Uncertainty-penalized robust NSGA-II (λ = 0 → 2, verified across 5 random seeds) monotonically lowers Pareto uncertainty by up to 35.6% (ΔP) and 15.6% (MI) while drawing candidate designs "
        "32.6% closer to CFD-verified training support, identifying trapezoidal baffles as optimal for high-mixing trade-offs and rounded-triangular baffles for minimal drag. "
        "(4) Physics-informed descriptors halve the required CFD simulation budget: PI-GPR trained on 45–65 CFD runs already outperforms raw dimensional GPR trained on 131 runs. "
        "(5) Transparent multi-level CFD auditing—including straight-channel analytical benchmarking, baffled mesh-independence testing, 50-case unseen verification, and honest reporting "
        "of high-Péclet scalar limitations—establishes a reproducible, physics-grounded blueprint for trustworthy AI-assisted microfluidic design."
    ]),
]

ADMIN_SECTIONS = [
    ("CRediT Authorship Contribution Statement",
     "Quoc-Viet Nguyen: Conceptualization, Methodology, Software, CFD Simulation, Machine Learning & Optimization, Validation, Visualization, Writing – Original Draft. "
     "Hoang-Nam Nguyen: Conceptualization, Supervision, Methodology Review, Scientific Validation, Writing – Review & Editing."),
    ("Declaration of Competing Interest",
     "The authors declare that they have no known competing financial interests or personal relationships that could have appeared to influence the work reported in this paper."),
    ("Data Availability",
     "All curated CFD datasets (131 training cases and 50 independent verification cases), OpenFOAM setup scripts, trained surrogate models, and Python scripts reproducing all tables and figures "
     "are publicly available at https://github.com/nguyenquocviet261204/passive-micromixer-cfd-ml-thesis (directory PAPER_MANUSCRIPT/). Raw 3D OpenFOAM field archives (~310 GiB compressed) are available from the corresponding author upon reasonable request."),
    ("Acknowledgments",
     "The authors gratefully acknowledge the Faculty of Electrical and Electronics Engineering (Mechatronics Engineering), Ton Duc Thang University, Ho Chi Minh City, Vietnam, for academic support during the undergraduate thesis and subsequent research extension."),
]

FIGURES_META = [
    ("Fig01_Overall_Framework.png", "Figure 1. Overall physics-informed, uncertainty-aware surrogate modeling and robust multi-objective optimization framework (OpenFOAM v14 → PI-GPR → Robust NSGA-II → Multi-level CFD verification).", 6.3),
    ("Fig02_Micromixer_Geometry.png", "Figure 2. Parametric 3D staggered passive micromixer geometry and boundary conditions: (a) 50 mm microchannel domain with staggered baffles and boundary conditions; (b) split-inlet cross-section (W = 1.0 mm, H = 0.5 mm, Dh = 0.667 mm); (c) four baffle cross-sectional families (RECT, TRAP, ROUND, TRI) with exact solid-area fractions α_area.", 6.3),
    ("Fig03_Computational_Mesh.png", "Figure 3. Body-fitted structured 3D hexahedral computational mesh generated via blockMesh: (a) global mesh across staggered baffles; (b) local body-fitted midplane mesh around a trapezoidal baffle (~741k nominal cells, 72 × 18 cross-section).", 6.3),
    ("Fig04_Velocity_Field.png", "Figure 4. Laminar hydrodynamic streamline mechanisms at Re = 3.34: (a) 3D velocity-colored streamlines around a trapezoidal baffle; (b) staggered two-baffle layout (MI = 20.78%, ΔP = 18.03 Pa) versus (c) symmetric opposing layout (MI = 20.54%, ΔP = 18.59 Pa).", 6.3),
    ("Fig05_Concentration_Field.png", "Figure 5. Side-by-side midplane passive scalar concentration contours C across all four baffle cross-sectional families (RECT, TRI, ROUND, TRAP) under matched three-baffle geometry at Pe = 3340.", 6.2),
    ("Fig06_Mesh_Independence.png", "Figure 6. Multi-level CFD numerical verification: (a) Level 3 straight-channel Hagen–Poiseuille ΔP and L₂ velocity error convergence; (b) mid-length parabolic velocity profile U_x(y) at x = 25 mm vs. analytical solution; (c) Level 2 baffled micromixer mesh independence for ΔP and MI.", 6.4),
    ("Fig07_Dataset_Distribution.png", "Figure 7. CFD dataset overview: (a) MI vs. ΔP objective distribution across 131 training and 50 independent verification simulations; (b) MI distribution by baffle family.", 6.3),
    ("Fig08_ML_Predicted_vs_CFD.png", "Figure 8. Parity plots of PI-GPR predictions (μ ± 1.96σ) against OpenFOAM CFD for MI and ΔP under 5-fold CV (n = 131) and independent CFD verification (n = 50).", 6.2),
    ("Fig09_Uncertainty_Map_Calibration.png", "Figure 9. GPR uncertainty quantification and conformal calibration: (a) 2D spatial uncertainty map σ_MI over (h/W, S/W) for TRAP (N = 6); (b) unseen VAL-50 ΔP uncertainty calibration (Spearman ρs = 0.711, p = 7.2 × 10⁻⁹); (c) QA-stratified MI diagnosis (VAL-18 QA-Pass RMSE = 0.58%, ρs = 0.501 vs. VAL-32 Flagged RMSE = 5.48%) and zero-leakage studentized conformal PICP_95 restoration (MI: 64% → 88%; ΔP: 86% → 98%).", 6.4),
    ("Fig10_Pareto_Front.png", "Figure 10. Multi-objective Pareto front (max MI, min ΔP) generated by PI-GPR + NSGA-II colored by baffle family, overlaid on all 181 real CFD simulations.", 5.8),
    ("Fig11_Robust_vs_Conventional_Optimization.png", "Figure 11. Robust vs. conventional NSGA-II: (a) conservative Pareto fronts for λ ∈ {0, 0.5, 1.0, 2.0}; (b) monotonic reduction in predictive uncertainty and nearest-neighbor distance to CFD training support.", 6.3),
    ("Fig12_CFD_Verification_50Cases.png", "Figure 12. Independent 50-case CFD verification comparing baseline dimensional ExtraTrees against proposed PI-GPR across Pareto (n = 25), General (n = 25), and Overall (n = 50) groups.", 6.3),
    ("Fig13_Generalization_LOGO_OOD_LearningCurve.png", "Figure 13. Generalization and efficiency: (a) Leave-One-Shape-Out unseen-geometry ΔP RMSE; (b) OOD Reynolds and fluid-property scaling audit; (c) RQ4 sample-efficiency learning curve.", 6.4),
    ("Fig14_Optimal_TRAP_Flow_Physics.png", "Figure 14. Three-dimensional CFD flow-physics visualization of a representative high-mixing seven-baffle trapezoidal micromixer: (a) full-channel concentration field C; (b) 3D velocity-colored streamlines; (c) advective particle trajectories and interfacial folding; (d–e) Q-criterion coherent shear/vortex core structures (isometric and front projections).", 6.3),
]

fig_after_sec = {
    "1. Introduction": [0],
    "3. Physical Model and Governing Equations": [1],
    "4. CFD Methodology and Multi-Level Numerical Verification": [2, 3, 4, 5],
    "5. Dataset Generation": [6],
    "7. Surrogate Modeling and Five-Model Benchmark": [7],
    "8. Uncertainty Estimation and Calibration": [8],
    "9. Robust Multi-Objective Optimization (NSGA-II)": [9, 10],
    "10. Independent CFD Verification and Generalization Validation": [11, 12, 13],
}
tbl_after_sec = {
    "3. Physical Model and Governing Equations": (TABLE1_ROWS, "Table 1. Geometric design space, fluid properties, and dimensionless parameters.", "tab:params"),
    "4. CFD Methodology and Multi-Level Numerical Verification": [
        (TABLE2_ROWS, "Table 2. OpenFOAM v14 numerical settings and automated quality-assurance gates.", "tab:cfd_settings"),
        (TABLE3_ROWS, "Table 3. Level 3 straight-channel analytical benchmark and Level 2 baffled micromixer mesh independence.", "tab:mesh"),
    ],
    "7. Surrogate Modeling and Five-Model Benchmark": (TABLE4_ROWS, "Table 4. Five-model surrogate benchmark across Raw, PI-Dimless, and PI-Dimless+OneHot representations (5-fold CV n = 131 and independent CFD validation n = 50).", "tab:ml_benchmark"),
    "9. Robust Multi-Objective Optimization (NSGA-II)": (TABLE5_ROWS, "Table 5. Representative conventional (λ = 0) and robust (λ = 1, 2) Pareto-optimal micromixer designs from PI-GPR + NSGA-II.", "tab:pareto_designs"),
    "10. Independent CFD Verification and Generalization Validation": (TABLE6_ROWS, "Table 6. Independent 50-case CFD verification comparing baseline dimensional ExtraTrees (*from thesis benchmark) vs. proposed PI-GPR.", "tab:cfd_verify"),
}

# ---------------------------------------------------------------------------
# 1. Generate Submission-Ready LaTeX Manuscript (.tex)
# ---------------------------------------------------------------------------
def to_tex(s: str) -> str:
    # Protect \cite{...} blocks before escaping
    cites = []
    def hold_cite(m):
        cites.append(m.group(0))
        return f"@@CITE{len(cites)-1}@@"
    s = render_cites_tex(s)
    s = re.sub(r"\\cite\{[^}]+\}", hold_cite, s)

    # Escape LaTeX specials
    s = s.replace("&", r"\&").replace("%", r"\%").replace("#", r"\#")
    # Convert Unicode math symbols cleanly to LaTeX math
    repl = [
        ("α_area", r"$\alpha_{\mathrm{area}}$"),
        ("σ_MI", r"$\sigma_{\mathrm{MI}}$"),
        ("σ_ΔP", r"$\sigma_{\Delta P}$"),
        ("μ_MI", r"$\mu_{\mathrm{MI}}$"),
        ("μ_ΔP", r"$\mu_{\Delta P}$"),
        ("ΔP*", r"$\Delta P^*$"),
        ("ΔP_visc", r"$\Delta P_{\mathrm{visc}}$"),
        ("ΔP", r"$\Delta P$"),
        ("ρs", r"$\rho_s$"),
        ("κ_tip", r"$\kappa_{\mathrm{tip}}$"),
        ("κ_edge", r"$\kappa_{\mathrm{edge}}$"),
        ("Φ_block", r"$\Phi_{\mathrm{block}}$"),
        ("Ψ_mix", r"$\Psi_{\mathrm{mix}}$"),
        ("R²", r"$R^2$"),
        ("m²/s", r"m$^2$/s"),
        ("kg/m³", r"kg/m$^3$"),
        ("10⁻³", r"$10^{-3}$"),
        ("10⁻⁴", r"$10^{-4}$"),
        ("10⁻⁵", r"$10^{-5}$"),
        ("10⁻⁶", r"$10^{-6}$"),
        ("10⁻⁸", r"$10^{-8}$"),
        ("10⁻⁹", r"$10^{-9}$"),
        ("10⁻¹²", r"$10^{-12}$"),
        ("10³", r"$10^{3}$"),
        ("10⁵", r"$10^{5}$"),
        ("±", r"$\pm$"),
        ("≤", r"$\le$"),
        ("≥", r"$\ge$"),
        ("≪", r"$\ll$"),
        ("≫", r"$\gg$"),
        ("×", r"$\times$"),
        ("→", r"$\rightarrow$"),
        ("∈", r"$\in$"),
        ("∝", r"$\propto$"),
        ("·", r"$\cdot$"),
        ("−", r"$-$"),
        ("λ", r"$\lambda$"),
        ("σ", r"$\sigma$"),
        ("μ", r"$\mu$"),
        ("ρ", r"$\rho$"),
        ("ν", r"$\nu$"),
        ("β", r"$\beta$"),
        ("φ", r"$\phi$"),
        ("∂C/∂n", r"$\partial C/\partial n$"),
        ("L∞", r"$L_\infty$"),
        ("C̄", r"$\bar{C}$"),
        ("x₁", r"$x_1$"),
        ("…", r"\ldots"),
        ("—", "---"),
        ("–", "--"),
        ("_", r"\_"),
    ]
    for a, b in repl:
        s = s.replace(a, b)
    # Restore \cite{...}
    for i, c in enumerate(cites):
        s = s.replace(f"@@CITE{i}@@", c)
    return s


def make_tex_table(rows, caption, label):
    ncols = len(rows[0])
    col_spec = "l" + "c" * (ncols - 1)
    lines = [
        r"\begin{table*}[htbp]",
        r"\centering",
        f"\\caption{{{to_tex(caption)}}}",
        f"\\label{{{label}}}",
        r"\scriptsize",
        f"\\begin{{tabular}}{{{col_spec}}}",
        r"\toprule",
        " & ".join([f"\\textbf{{{to_tex(c)}}}" for c in rows[0]]) + r" \\",
        r"\midrule",
    ]
    for r in rows[1:]:
        lines.append(" & ".join([to_tex(c) for c in r]) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{table*}", ""]
    return "\n".join(lines)


tex_out = [
    r"""\documentclass[11pt,a4paper]{article}
% NOTE: For Elsevier submission, switch documentclass to \documentclass[preprint,12pt]{elsarticle}
\usepackage[utf8]{inputenc}
\usepackage[T1]{fontenc}
\usepackage[margin=2.2cm]{geometry}
\usepackage{amsmath,amssymb}
\usepackage{graphicx}
\usepackage{booktabs}
\usepackage{hyperref}
\usepackage[numbers,sort&compress]{natbib}
\usepackage{caption}
\captionsetup{font=small,labelfont=bf}

\title{\textbf{""" + TITLE + r"""}}
\author{Quoc-Viet Nguyen\textsuperscript{1,*}, Hoang-Nam Nguyen\textsuperscript{1} \\
\small \textsuperscript{1}Faculty of Electrical and Electronics Engineering (Mechatronics Engineering), \\
\small Ton Duc Thang University, Ho Chi Minh City, Vietnam \\
\small \textsuperscript{*}Corresponding author: \texttt{quocviettqt@gmail.com} \;|\; ORCID: \url{https://orcid.org/0009-0009-4521-2705}}
\date{\today}

\begin{document}
\maketitle

\begin{abstract}
""" + to_tex(ABSTRACT) + r"""
\end{abstract}

\noindent\textbf{Keywords:} """ + to_tex(KEYWORDS) + r"""

\section*{Highlights}
\begin{itemize}
""" + "\n".join(f"  \\item {to_tex(h)}" for h in HIGHLIGHTS) + r"""
\end{itemize}

"""
]

for sec_title, items in SECTIONS:
    clean_sec = sec_title.split(". ", 1)[1]
    tex_out.append(f"\\section{{{to_tex(clean_sec)}}}\n")
    for it in items:
        if isinstance(it, tuple) and it[0] == "eq":
            eq_num = it[1]
            tex_out.append(f"\\begin{{equation}}\n  {EQUATIONS[eq_num][1]}\n  \\label{{eq:{eq_num}}}\n\\end{{equation}}\n\n")
        else:
            tex_out.append(to_tex(it) + "\n\n")
    if sec_title in tbl_after_sec:
        t_it = tbl_after_sec[sec_title]
        for rows, cap, lbl in (t_it if isinstance(t_it, list) else [t_it]):
            tex_out.append(make_tex_table(rows, cap, lbl))
    if sec_title in fig_after_sec:
        for fi in fig_after_sec[sec_title]:
            fname, fcap, _ = FIGURES_META[fi]
            tex_out.append(
                f"\\begin{{figure}}[htbp]\n\\centering\n"
                f"\\includegraphics[width=0.92\\textwidth]{{../figures/{fname}}}\n"
                f"\\caption{{{to_tex(fcap)}}}\n"
                f"\\label{{fig:{fi+1}}}\n\\end{{figure}}\n\n"
            )

for atitle, abody in ADMIN_SECTIONS:
    tex_out.append(f"\\section*{{{to_tex(atitle)}}}\n{to_tex(abody)}\n\n")

tex_out.append(r"""
\bibliographystyle{unsrtnat}
\bibliography{references}
\end{document}
""")

(MS_DIR / "paper_manuscript.tex").write_text("".join(tex_out), encoding="utf-8")

# ---------------------------------------------------------------------------
# 2. Generate Submission-Ready Word Manuscript (.docx)
# ---------------------------------------------------------------------------
doc = Document()
for sec in doc.sections:
    sec.top_margin = Inches(0.85)
    sec.bottom_margin = Inches(0.85)
    sec.left_margin = Inches(0.85)
    sec.right_margin = Inches(0.85)

style_normal = doc.styles["Normal"]
style_normal.font.name = "Times New Roman"
style_normal.font.size = Pt(11)
style_normal.paragraph_format.line_spacing = 1.15
style_normal.paragraph_format.space_after = Pt(5)

p_title = doc.add_paragraph()
p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
r_t = p_title.add_run(TITLE)
r_t.bold = True
r_t.font.size = Pt(14.5)
r_t.font.name = "Times New Roman"

p_auth = doc.add_paragraph()
p_auth.alignment = WD_ALIGN_PARAGRAPH.CENTER
r_a = p_auth.add_run(AUTHORS_WORD + "\n")
r_a.bold = True
r_a.font.size = Pt(11)
r_aff = p_auth.add_run(AFFILIATION_WORD + "\n*Corresponding author email: quocviettqt@gmail.com  |  ORCID: https://orcid.org/0009-0009-4521-2705")
r_aff.italic = True
r_aff.font.size = Pt(9.8)

def add_sec_heading(text):
    h = doc.add_heading(text, level=1)
    for run in h.runs:
        run.font.name = "Times New Roman"
        run.font.size = Pt(12)
        run.font.color.rgb = RGBColor(0x1B, 0x36, 0x5D)
    return h

def shade_cell(cell, fill_hex):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill_hex)
    tcPr.append(shd)

add_sec_heading("Abstract")
p_abs = doc.add_paragraph(ABSTRACT)
p_abs.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

p_kw = doc.add_paragraph()
r_kw1 = p_kw.add_run("Keywords: ")
r_kw1.bold = True
p_kw.add_run(KEYWORDS)

# Highlights shaded box (Elsevier style)
hl_tbl = doc.add_table(rows=1, cols=1)
hl_tbl.style = "Table Grid"
hl_cell = hl_tbl.cell(0, 0)
shade_cell(hl_cell, "F2F6FC")
p_hl_hdr = hl_cell.paragraphs[0]
r_hl_hdr = p_hl_hdr.add_run("Highlights")
r_hl_hdr.bold = True
r_hl_hdr.font.name = "Times New Roman"
r_hl_hdr.font.size = Pt(11)
r_hl_hdr.font.color.rgb = RGBColor(0x1B, 0x36, 0x5D)
for hl in HIGHLIGHTS:
    ph = hl_cell.add_paragraph("• " + hl)
    ph.paragraph_format.space_after = Pt(2)
    ph.paragraph_format.left_indent = Inches(0.15)
    for r in ph.runs:
        r.font.name = "Times New Roman"
        r.font.size = Pt(10)
doc.add_paragraph()


def add_docx_table(rows, caption):
    pc = doc.add_paragraph()
    pc.paragraph_format.space_before = Pt(6)
    pc.paragraph_format.space_after = Pt(3)
    rc = pc.add_run(caption)
    rc.bold = True
    rc.font.size = Pt(9.5)
    tbl = doc.add_table(rows=len(rows), cols=len(rows[0]))
    tbl.style = "Table Grid"
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    for r_i, row in enumerate(rows):
        for c_i, val in enumerate(row):
            cell = tbl.cell(r_i, c_i)
            cell.text = ""
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(1)
            p.paragraph_format.space_before = Pt(1)
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if c_i == 0 else WD_ALIGN_PARAGRAPH.CENTER
            run = p.add_run(str(val))
            run.font.name = "Times New Roman"
            run.font.size = Pt(8.5 if len(rows[0]) >= 8 else 9.5)
            if r_i == 0:
                run.bold = True
                shade_cell(cell, "D9E2F3")
            elif r_i % 2 == 0:
                shade_cell(cell, "F7F9FC")
    doc.add_paragraph()


def add_docx_figure(fname, caption, width_in):
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(4)
    p_img.paragraph_format.space_after = Pt(2)
    p_img.add_run().add_picture(str(FIG_DIR / fname), width=Inches(width_in))
    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_after = Pt(8)
    rc = p_cap.add_run(caption)
    rc.italic = True
    rc.font.size = Pt(9.5)


for sec_title, items in SECTIONS:
    add_sec_heading(sec_title)
    for it in items:
        if isinstance(it, tuple) and it[0] == "eq":
            eq_num = it[1]
            # Borderless 2-column equation row: centered formula | right-aligned (n)
            eq_tbl = doc.add_table(rows=1, cols=2)
            eq_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
            eq_tbl.columns[0].width = Inches(5.8)
            eq_tbl.columns[1].width = Inches(0.9)
            p_eq = eq_tbl.cell(0, 0).paragraphs[0]
            p_eq.alignment = WD_ALIGN_PARAGRAPH.CENTER
            r_eq = p_eq.add_run(EQUATIONS[eq_num][0])
            r_eq.italic = True
            r_eq.font.name = "Cambria Math"
            r_eq.font.size = Pt(10.5)
            p_num = eq_tbl.cell(0, 1).paragraphs[0]
            p_num.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            r_num = p_num.add_run(f"({eq_num})")
            r_num.font.name = "Times New Roman"
            r_num.font.size = Pt(10.5)
        else:
            p = doc.add_paragraph(render_cites_word(it))
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    if sec_title in tbl_after_sec:
        t_it = tbl_after_sec[sec_title]
        for rows, cap, _ in (t_it if isinstance(t_it, list) else [t_it]):
            add_docx_table(rows, cap)
    if sec_title in fig_after_sec:
        for fi in fig_after_sec[sec_title]:
            fname, fcap, win = FIGURES_META[fi]
            add_docx_figure(fname, fcap, win)

for atitle, abody in ADMIN_SECTIONS:
    add_sec_heading(atitle)
    pa = doc.add_paragraph(abody)
    pa.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

add_sec_heading("References")
for i, (_, ref_str) in enumerate(REFS_ORDERED, 1):
    pr = doc.add_paragraph(f"[{i}] {ref_str}")
    pr.paragraph_format.left_indent = Inches(0.32)
    pr.paragraph_format.first_line_indent = Inches(-0.32)
    pr.paragraph_format.space_after = Pt(2)
    for r in pr.runs:
        r.font.size = Pt(9.5)

docx_path = MS_DIR / "paper_manuscript.docx"
doc.save(docx_path)
print(f"UPGRADED paper_manuscript.tex & {docx_path.name} ({docx_path.stat().st_size/1024:.1f} KB)")
