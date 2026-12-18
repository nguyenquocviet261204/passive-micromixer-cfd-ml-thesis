"""
Group-1 Peer-Review Methodological Upgrades (100% Real CFD Data, Zero Fabrication):
  1. Physics-Informed Feature-Group Ablation Study (Section 6 justification)
  2. QA-Stratified Sensitivity Audit (18/50 QA-pass vs 32/50 flagged; 103/131 vs 131/131 train)
  3. Distribution-Free Studentized Conformal Prediction (Conformalized PI-GPR, zero leakage)
  4. Multi-Seed Robust NSGA-II Convergence & Stability Audit (5 independent seeds)
"""
import os, json, warnings
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.model_selection import StratifiedKFold
from sklearn.preprocessing import StandardScaler
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import Matern, ConstantKernel, WhiteKernel
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from pymoo.core.problem import Problem
from pymoo.algorithms.moo.nsga2 import NSGA2
from pymoo.optimize import minimize

warnings.filterwarnings("ignore")

REPO_SRC = r"C:\Users\Mr. Viet\.gemini\antigravity\brain\5521f97a-c1d2-46fd-ade2-91a95c9abd16\scratch\paper_check_repo\SOURCES"
RES_DIR = r"C:\Users\Mr. Viet\.gemini\antigravity\brain\5521f97a-c1d2-46fd-ade2-91a95c9abd16\scratch\paper_bundle\results"

W_MM, H_MM, L_MM = 1.0, 0.5, 50.0
DH_MM = 2.0 * W_MM * H_MM / (W_MM + H_MM)
MU_REF, U_REF = 1e-3, 0.00501
DP_VISC_REF = MU_REF * U_REF * (L_MM * 1e-3) / ((DH_MM * 1e-3) ** 2)  # 0.563625 Pa

SHAPES = ["RECT", "TRAP", "ROUND", "TRI"]
SHAPE_PHYSICS = {
    "RECT":  {"alpha_area": 1.000, "tip_ratio": 1.00, "edge_sharpness": 1.00},
    "TRAP":  {"alpha_area": 0.625, "tip_ratio": 0.25, "edge_sharpness": 0.65},
    "ROUND": {"alpha_area": 0.500, "tip_ratio": 0.00, "edge_sharpness": 0.20},
    "TRI":   {"alpha_area": 0.500, "tip_ratio": 0.00, "edge_sharpness": 1.00},
}


def load_datasets():
    df_tr = pd.read_csv(os.path.join(REPO_SRC, "ML_EXTRATREES_NSGAII", "MICROMIXER_132_MASTER.csv"))
    df_tr = df_tr[df_tr["MI_percent"].notna() & df_tr["DeltaP_Pa"].notna()].copy().reset_index(drop=True)
    # Unified stationarity_pass boolean across DOE32 (stationarity_flag=='PASS') and LHS100 (stationarity_ok==True)
    stat_pass = (
        (df_tr["stationarity_flag"].astype(str).str.upper() == "PASS")
        | (df_tr["stationarity_ok"].astype(str).str.lower() == "true")
    )
    df_tr["stat_pass"] = stat_pass.astype(bool)

    df_va = pd.read_csv(os.path.join(REPO_SRC, "KIEM_CHUNG_50_CA_DOC_LAP", "TONG_HOP_SAI_SO_V2.csv"))
    df_va["stat_pass"] = (df_va["stationarity_ok"].astype(str).str.lower() == "true").astype(bool)
    return df_tr, df_va


def build_features(df, mode):
    N = df["N_baffles"].values.astype(float)
    h = df["h_mm"].values.astype(float)
    t = df["t_mm"].values.astype(float)
    S = df["S_mm"].values.astype(float)
    sh = df["shape"].values

    oh = np.column_stack([(sh == s).astype(float) for s in SHAPES])
    alpha = np.array([SHAPE_PHYSICS[s]["alpha_area"] for s in sh])
    tip = np.array([SHAPE_PHYSICS[s]["tip_ratio"] for s in sh])
    edge = np.array([SHAPE_PHYSICS[s]["edge_sharpness"] for s in sh])

    beta = h / W_MM
    t_star = t / DH_MM
    S_star = S / W_MM
    S_over_h = S / h
    gap_star = (S - t) / W_MM
    L_baffle_ratio = ((N - 1.0) * S + t) / L_MM

    phi_block = N * beta * alpha
    psi_mix = N * (beta / (1.0 - beta)) / S_star
    vol_frac = N * alpha * h * t / (W_MM * L_MM)

    if mode == "raw":
        return np.column_stack([N, h, t, S, oh])
    elif mode == "geom_ratios_oh":
        return np.column_stack([N, beta, t_star, S_star, S_over_h, gap_star, L_baffle_ratio, oh])
    elif mode == "geom_plus_shape":
        return np.column_stack([N, beta, t_star, S_star, S_over_h, gap_star, L_baffle_ratio, alpha, tip, edge])
    elif mode == "full_pi_dimless":
        return np.column_stack([N, beta, t_star, S_star, S_over_h, gap_star, L_baffle_ratio,
                                alpha, tip, edge, phi_block, psi_mix, vol_frac])
    else:
        raise ValueError(mode)


def fit_gpr(X_tr, y_tr, n_restarts=6):
    sc = StandardScaler().fit(X_tr)
    Xs = sc.transform(X_tr)
    n_feat = Xs.shape[1]
    kernel = (
        ConstantKernel(1.0, (1e-3, 1e4))
        * Matern(length_scale=np.ones(n_feat), length_scale_bounds=(1e-2, 1e3), nu=2.5)
        + WhiteKernel(noise_level=1e-2, noise_level_bounds=(1e-6, 1e2))
    )
    gpr = GaussianProcessRegressor(kernel=kernel, n_restarts_optimizer=n_restarts,
                                   normalize_y=True, random_state=42)
    gpr.fit(Xs, y_tr)
    return sc, gpr


def metrics(y_true, y_pred):
    mae = float(mean_absolute_error(y_true, y_pred))
    rmse = float(np.sqrt(mean_squared_error(y_true, y_pred)))
    r2 = float(r2_score(y_true, y_pred))
    mape = float(np.mean(np.abs((y_true - y_pred) / np.maximum(np.abs(y_true), 1e-9))) * 100.0)
    return {"MAE": mae, "RMSE": rmse, "R2": r2, "MAPE": mape}


def uq_metrics(y_true, mu, sigma, scale68=1.0, scale95=1.96):
    err = np.abs(y_true - mu)
    rho, pval = spearmanr(sigma, err)
    picp68 = float(np.mean(err <= scale68 * sigma) * 100.0)
    picp95 = float(np.mean(err <= scale95 * sigma) * 100.0)
    w68 = float(np.mean(2.0 * scale68 * sigma))
    w95 = float(np.mean(2.0 * scale95 * sigma))
    return {
        "spearman_rho": float(rho) if np.isfinite(rho) else 0.0,
        "spearman_p": float(pval) if np.isfinite(pval) else 1.0,
        "PICP_68": picp68,
        "PICP_95": picp95,
        "mean_width_68": w68,
        "mean_width_95": w95,
    }


def eval_cv_and_val(df_tr, df_va, mode, scale_dp=True):
    X_tr = build_features(df_tr, mode)
    X_va = build_features(df_va, mode)
    y_mi_tr = df_tr["MI_percent"].values
    y_dp_tr = df_tr["DeltaP_Pa"].values / (DP_VISC_REF if scale_dp else 1.0)
    y_mi_va = df_va["MI_percent"].values
    y_dp_va = df_va["DeltaP_Pa"].values

    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    oof_mi, oof_mi_s = np.zeros(len(df_tr)), np.zeros(len(df_tr))
    oof_dp, oof_dp_s = np.zeros(len(df_tr)), np.zeros(len(df_tr))

    for tr_i, te_i in skf.split(X_tr, df_tr["shape"].values):
        sc_m, g_m = fit_gpr(X_tr[tr_i], y_mi_tr[tr_i], n_restarts=2)
        mu, sd = g_m.predict(sc_m.transform(X_tr[te_i]), return_std=True)
        oof_mi[te_i], oof_mi_s[te_i] = mu, sd

        sc_d, g_d = fit_gpr(X_tr[tr_i], y_dp_tr[tr_i], n_restarts=2)
        mu, sd = g_d.predict(sc_d.transform(X_tr[te_i]), return_std=True)
        mult = DP_VISC_REF if scale_dp else 1.0
        oof_dp[te_i], oof_dp_s[te_i] = mu * mult, sd * mult

    sc_m, g_m = fit_gpr(X_tr, y_mi_tr, n_restarts=4)
    va_mi, va_mi_s = g_m.predict(sc_m.transform(X_va), return_std=True)

    sc_d, g_d = fit_gpr(X_tr, y_dp_tr, n_restarts=4)
    va_dp, va_dp_s = g_d.predict(sc_d.transform(X_va), return_std=True)
    mult = DP_VISC_REF if scale_dp else 1.0
    va_dp, va_dp_s = va_dp * mult, va_dp_s * mult

    return {
        "cv5_MI": metrics(y_mi_tr, oof_mi),
        "cv5_dP": metrics(df_tr["DeltaP_Pa"].values, oof_dp),
        "val50_MI": metrics(y_mi_va, va_mi),
        "val50_dP": metrics(y_dp_va, va_dp),
        "_arrays": {
            "oof_mi": oof_mi, "oof_mi_s": oof_mi_s,
            "oof_dp": oof_dp, "oof_dp_s": oof_dp_s,
            "va_mi": va_mi, "va_mi_s": va_mi_s,
            "va_dp": va_dp, "va_dp_s": va_dp_s,
            "sc_m": sc_m, "g_m": g_m, "sc_d": sc_d, "g_d": g_d,
        }
    }


def main():
    df_tr, df_va = load_datasets()
    print(f"Loaded Train n={len(df_tr)} (stat_pass={df_tr['stat_pass'].sum()}), "
          f"Val n={len(df_va)} (stat_pass={df_va['stat_pass'].sum()})")

    # 1. Feature-Group Ablation Study
    print("\n--- 1. FEATURE-GROUP ABLATION ---")
    ablation = {}
    configs = [
        ("A0_Raw_Dim_OH", "raw", False),
        ("A1_GeomRatios_OH", "geom_ratios_oh", False),
        ("A2_GeomRatios_ShapePhys", "geom_plus_shape", False),
        ("A3_Full_PI_Dimless_UnscaledDP", "full_pi_dimless", False),
        ("A4_Full_PI_Dimless_ScaledDP", "full_pi_dimless", True),
    ]
    full_res = None
    for name, mode, sdp in configs:
        r = eval_cv_and_val(df_tr, df_va, mode, scale_dp=sdp)
        ablation[name] = {k: v for k, v in r.items() if k != "_arrays"}
        if name == "A4_Full_PI_Dimless_ScaledDP":
            full_res = r
        print(f"  {name:30s} | CV5 MI RMSE={r['cv5_MI']['RMSE']:.2f}% R2={r['cv5_MI']['R2']:.3f} | "
              f"VAL50 MI RMSE={r['val50_MI']['RMSE']:.2f}% R2={r['val50_MI']['R2']:.3f} | "
              f"CV5 dP RMSE={r['cv5_dP']['RMSE']:.3f} | VAL50 dP RMSE={r['val50_dP']['RMSE']:.3f}")

    # 2. QA-Stratified Sensitivity Audit
    print("\n--- 2. QA-STRATIFIED AUDIT ---")
    arr = full_res["_arrays"]
    mask_pass_va = df_va["stat_pass"].values
    mask_fail_va = ~mask_pass_va
    y_mi_va = df_va["MI_percent"].values
    y_dp_va = df_va["DeltaP_Pa"].values

    qa_audit = {
        "val_all_n50": {
            "n": 50,
            "MI": {**metrics(y_mi_va, arr["va_mi"]), **uq_metrics(y_mi_va, arr["va_mi"], arr["va_mi_s"])},
            "dP": {**metrics(y_dp_va, arr["va_dp"]), **uq_metrics(y_dp_va, arr["va_dp"], arr["va_dp_s"])},
        },
        "val_qa_pass_n18": {
            "n": int(mask_pass_va.sum()),
            "MI": {**metrics(y_mi_va[mask_pass_va], arr["va_mi"][mask_pass_va]),
                   **uq_metrics(y_mi_va[mask_pass_va], arr["va_mi"][mask_pass_va], arr["va_mi_s"][mask_pass_va])},
            "dP": {**metrics(y_dp_va[mask_pass_va], arr["va_dp"][mask_pass_va]),
                   **uq_metrics(y_dp_va[mask_pass_va], arr["va_dp"][mask_pass_va], arr["va_dp_s"][mask_pass_va])},
        },
        "val_qa_flagged_n32": {
            "n": int(mask_fail_va.sum()),
            "MI": {**metrics(y_mi_va[mask_fail_va], arr["va_mi"][mask_fail_va]),
                   **uq_metrics(y_mi_va[mask_fail_va], arr["va_mi"][mask_fail_va], arr["va_mi_s"][mask_fail_va])},
            "dP": {**metrics(y_dp_va[mask_fail_va], arr["va_dp"][mask_fail_va]),
                   **uq_metrics(y_dp_va[mask_fail_va], arr["va_dp"][mask_fail_va], arr["va_dp_s"][mask_fail_va])},
        },
    }
    # Train strictly on QA-pass training subset (n=103) vs all (n=131)
    df_tr_pass = df_tr[df_tr["stat_pass"]].copy().reset_index(drop=True)
    r_tr_pass = eval_cv_and_val(df_tr_pass, df_va, "full_pi_dimless", scale_dp=True)
    a_p = r_tr_pass["_arrays"]
    qa_audit["train_qa_pass_only_n103"] = {
        "n_train": len(df_tr_pass),
        "val50_all_MI": metrics(y_mi_va, a_p["va_mi"]),
        "val50_all_dP": metrics(y_dp_va, a_p["va_dp"]),
        "val18_qapass_MI": metrics(y_mi_va[mask_pass_va], a_p["va_mi"][mask_pass_va]),
        "val18_qapass_dP": metrics(y_dp_va[mask_pass_va], a_p["va_dp"][mask_pass_va]),
    }
    print(f"  VAL18 QA-Pass   : MI MAE={qa_audit['val_qa_pass_n18']['MI']['MAE']:.2f}%, RMSE={qa_audit['val_qa_pass_n18']['MI']['RMSE']:.2f}%, "
          f"PICP95={qa_audit['val_qa_pass_n18']['MI']['PICP_95']:.1f}%, rho={qa_audit['val_qa_pass_n18']['MI']['spearman_rho']:.3f}")
    print(f"  VAL32 QA-Flagged: MI MAE={qa_audit['val_qa_flagged_n32']['MI']['MAE']:.2f}%, RMSE={qa_audit['val_qa_flagged_n32']['MI']['RMSE']:.2f}%, "
          f"PICP95={qa_audit['val_qa_flagged_n32']['MI']['PICP_95']:.1f}%, rho={qa_audit['val_qa_flagged_n32']['MI']['spearman_rho']:.3f}")
    print(f"  Train-103 QA-Pass -> VAL50 MI RMSE={qa_audit['train_qa_pass_only_n103']['val50_all_MI']['RMSE']:.2f}% (vs Full-131 {ablation['A4_Full_PI_Dimless_ScaledDP']['val50_MI']['RMSE']:.2f}%) | "
          f"VAL18 MI RMSE={qa_audit['train_qa_pass_only_n103']['val18_qapass_MI']['RMSE']:.2f}% (vs Full-131 {qa_audit['val_qa_pass_n18']['MI']['RMSE']:.2f}%)")

    # 3. Distribution-Free Conformalized PI-GPR (OOF Studentized & Absolute Residuals — ZERO leakage from VAL-50)
    print("\n--- 3. CONFORMALIZED PI-GPR CALIBRATION (ZERO LEAKAGE FROM VAL-50) ---")
    y_mi_tr = df_tr["MI_percent"].values
    y_dp_tr = df_tr["DeltaP_Pa"].values
    n_cal = len(df_tr)

    def conformal_quantile(scores, alpha):
        k = int(np.ceil((n_cal + 1) * (1.0 - alpha)))
        k = min(max(k, 1), n_cal)
        return float(np.sort(scores)[k - 1])

    # Studentized OOF scores s_i = |y_i - mu_oof_i| / sigma_oof_i
    s_mi_stud = np.abs(y_mi_tr - arr["oof_mi"]) / np.maximum(arr["oof_mi_s"], 1e-6)
    s_dp_stud = np.abs(y_dp_tr - arr["oof_dp"]) / np.maximum(arr["oof_dp_s"], 1e-6)

    q68_mi = conformal_quantile(s_mi_stud, 1.0 - 0.6827)
    q95_mi = conformal_quantile(s_mi_stud, 0.05)
    q68_dp = conformal_quantile(s_dp_stud, 1.0 - 0.6827)
    q95_dp = conformal_quantile(s_dp_stud, 0.05)

    # Also absolute-residual (homoscedastic) split conformal
    a_mi = np.abs(y_mi_tr - arr["oof_mi"])
    a_dp = np.abs(y_dp_tr - arr["oof_dp"])
    qa68_mi = conformal_quantile(a_mi, 1.0 - 0.6827)
    qa95_mi = conformal_quantile(a_mi, 0.05)
    qa68_dp = conformal_quantile(a_dp, 1.0 - 0.6827)
    qa95_dp = conformal_quantile(a_dp, 0.05)

    conformal = {
        "MI": {
            "q68_studentized": q68_mi,
            "q95_studentized": q95_mi,
            "q68_abs_halfwidth": qa68_mi,
            "q95_abs_halfwidth": qa95_mi,
            "native_val50": uq_metrics(y_mi_va, arr["va_mi"], arr["va_mi_s"], 1.0, 1.96),
            "studentized_conformal_val50": uq_metrics(y_mi_va, arr["va_mi"], arr["va_mi_s"], q68_mi, q95_mi),
            "studentized_conformal_val18_qapass": uq_metrics(y_mi_va[mask_pass_va], arr["va_mi"][mask_pass_va], arr["va_mi_s"][mask_pass_va], q68_mi, q95_mi),
            "abs_conformal_val50": {
                "PICP_68": float(np.mean(np.abs(y_mi_va - arr["va_mi"]) <= qa68_mi) * 100.0),
                "PICP_95": float(np.mean(np.abs(y_mi_va - arr["va_mi"]) <= qa95_mi) * 100.0),
                "mean_width_68": 2.0 * qa68_mi,
                "mean_width_95": 2.0 * qa95_mi,
            },
        },
        "dP": {
            "q68_studentized": q68_dp,
            "q95_studentized": q95_dp,
            "q68_abs_halfwidth": qa68_dp,
            "q95_abs_halfwidth": qa95_dp,
            "native_val50": uq_metrics(y_dp_va, arr["va_dp"], arr["va_dp_s"], 1.0, 1.96),
            "studentized_conformal_val50": uq_metrics(y_dp_va, arr["va_dp"], arr["va_dp_s"], q68_dp, q95_dp),
            "studentized_conformal_val18_qapass": uq_metrics(y_dp_va[mask_pass_va], arr["va_dp"][mask_pass_va], arr["va_dp_s"][mask_pass_va], q68_dp, q95_dp),
        },
    }
    print(f"  MI Studentized Conformal (q68={q68_mi:.2f}, q95={q95_mi:.2f}): "
          f"VAL50 PICP68 {conformal['MI']['native_val50']['PICP_68']:.1f}% -> {conformal['MI']['studentized_conformal_val50']['PICP_68']:.1f}% | "
          f"PICP95 {conformal['MI']['native_val50']['PICP_95']:.1f}% -> {conformal['MI']['studentized_conformal_val50']['PICP_95']:.1f}% | "
          f"VAL18 QA-Pass PICP95={conformal['MI']['studentized_conformal_val18_qapass']['PICP_95']:.1f}%")
    print(f"  MI Abs Conformal (hw95={qa95_mi:.2f}%): VAL50 PICP68={conformal['MI']['abs_conformal_val50']['PICP_68']:.1f}%, PICP95={conformal['MI']['abs_conformal_val50']['PICP_95']:.1f}%")
    print(f"  dP Studentized Conformal (q68={q68_dp:.2f}, q95={q95_dp:.2f}): "
          f"VAL50 PICP68 {conformal['dP']['native_val50']['PICP_68']:.1f}% -> {conformal['dP']['studentized_conformal_val50']['PICP_68']:.1f}% | "
          f"PICP95 {conformal['dP']['native_val50']['PICP_95']:.1f}% -> {conformal['dP']['studentized_conformal_val50']['PICP_95']:.1f}%")

    # 4. Multi-Seed Robust NSGA-II Stability Audit (5 independent seeds)
    print("\n--- 4. MULTI-SEED ROBUST NSGA-II STABILITY (5 SEEDS) ---")
    sc_m, g_m = arr["sc_m"], arr["g_m"]
    sc_d, g_d = arr["sc_d"], arr["g_d"]
    X_tr_scaled = sc_m.transform(build_features(df_tr, "full_pi_dimless"))

    ALPHA_ARR = np.array([1.000, 0.625, 0.500, 0.500])
    TIP_ARR = np.array([1.00, 0.25, 0.00, 0.00])
    EDGE_ARR = np.array([1.00, 0.65, 0.20, 1.00])

    def build_pi_numpy(s_idx, N, h, t, S):
        alpha = ALPHA_ARR[s_idx]
        tip = TIP_ARR[s_idx]
        edge = EDGE_ARR[s_idx]
        beta = h / W_MM
        t_star = t / DH_MM
        S_star = S / W_MM
        S_over_h = S / h
        gap_star = (S - t) / W_MM
        L_baffle_ratio = ((N - 1.0) * S + t) / L_MM
        phi_block = N * beta * alpha
        psi_mix = N * (beta / (1.0 - beta)) / S_star
        vol_frac = N * alpha * h * t / (W_MM * L_MM)
        return np.column_stack([N, beta, t_star, S_star, S_over_h, gap_star, L_baffle_ratio,
                                alpha, tip, edge, phi_block, psi_mix, vol_frac])

    class RobustMixerProblem(Problem):
        def __init__(self, lam):
            # vars: [shape_idx(0..3.999), N(2..8.999), h(0.20..0.45), t(0.30..1.50), S(1.10..5.40)]
            super().__init__(n_var=5, n_obj=2, n_ieq_constr=3,
                             xl=np.array([0.0, 2.0, 0.20, 0.30, 1.10]),
                             xu=np.array([3.999, 8.999, 0.45, 1.50, 5.40]))
            self.lam = lam

        def _evaluate(self, X, out, *args, **kwargs):
            s_idx = np.clip(np.floor(X[:, 0]).astype(int), 0, 3)
            N = np.clip(np.floor(X[:, 1]).astype(int), 2, 8).astype(float)
            h, t, S = X[:, 2], X[:, 3], X[:, 4]
            Xf = build_pi_numpy(s_idx, N, h, t, S)
            mu_mi, sd_mi = g_m.predict(sc_m.transform(Xf), return_std=True)
            mu_dp, sd_dp = g_d.predict(sc_d.transform(Xf), return_std=True)
            mu_dp, sd_dp = mu_dp * DP_VISC_REF, sd_dp * DP_VISC_REF

            f1 = -(mu_mi - self.lam * sd_mi)
            f2 = mu_dp + self.lam * sd_dp
            g1 = 0.025 - (S - t)
            g2 = (15.5 + (N - 1.0) * S + t / 2.0) - 49.0
            g3 = mu_mi - 99.5
            out["F"] = np.column_stack([f1, f2])
            out["G"] = np.column_stack([g1, g2, g3])

    seeds = [42, 101, 202, 303, 404]
    multiseed = {}
    for lam in [0.0, 1.0, 2.0]:
        runs = []
        for sd_i in seeds:
            prob = RobustMixerProblem(lam)
            alg = NSGA2(pop_size=120)
            res = minimize(prob, alg, ("n_gen", 100), seed=sd_i, verbose=False)
            X_opt = res.X
            s_idx = np.clip(np.floor(X_opt[:, 0]).astype(int), 0, 3)
            N = np.clip(np.floor(X_opt[:, 1]).astype(int), 2, 8).astype(float)
            df_c = pd.DataFrame({"shape": [SHAPES[i] for i in s_idx], "N_baffles": N,
                                 "h_mm": X_opt[:, 2], "t_mm": X_opt[:, 3], "S_mm": X_opt[:, 4]})
            Xf = build_features(df_c, "full_pi_dimless")
            Xs = sc_m.transform(Xf)
            mu_mi, sd_mi = g_m.predict(Xs, return_std=True)
            mu_dp, sd_dp = g_d.predict(sc_d.transform(Xf), return_std=True)
            mu_dp, sd_dp = mu_dp * DP_VISC_REF, sd_dp * DP_VISC_REF
            # nearest-neighbor distance to training set
            dists = np.sqrt(((Xs[:, None, :] - X_tr_scaled[None, :, :]) ** 2).sum(axis=2)).min(axis=1)
            # knee point via normalized Utopia distance
            mi_n = (mu_mi - mu_mi.min()) / max(mu_mi.max() - mu_mi.min(), 1e-9)
            dp_n = (mu_dp - mu_dp.min()) / max(mu_dp.max() - mu_dp.min(), 1e-9)
            ki = int(np.argmin(np.sqrt((1.0 - mi_n) ** 2 + dp_n ** 2)))
            runs.append({
                "seed": sd_i,
                "mean_sigma_MI": float(sd_mi.mean()),
                "mean_sigma_dP": float(sd_dp.mean()),
                "mean_nn_dist": float(dists.mean()),
                "trap_pct": float(np.mean(df_c["shape"].values == "TRAP") * 100.0),
                "knee_MI": float(mu_mi[ki]),
                "knee_dP": float(mu_dp[ki]),
            })
        multiseed[f"lambda_{lam:.1f}"] = {
            "runs": runs,
            "summary": {
                k: {"mean": float(np.mean([r[k] for r in runs])), "std": float(np.std([r[k] for r in runs]))}
                for k in ["mean_sigma_MI", "mean_sigma_dP", "mean_nn_dist", "trap_pct", "knee_MI", "knee_dP"]
            }
        }
        sm = multiseed[f"lambda_{lam:.1f}"]["summary"]
        print(f"  lambda={lam:.1f} (5 seeds): sig_MI={sm['mean_sigma_MI']['mean']:.3f}+/-{sm['mean_sigma_MI']['std']:.3f}%, "
              f"sig_dP={sm['mean_sigma_dP']['mean']:.3f}+/-{sm['mean_sigma_dP']['std']:.3f} Pa, "
              f"NN={sm['mean_nn_dist']['mean']:.2f}+/-{sm['mean_nn_dist']['std']:.2f}, "
              f"TRAP={sm['trap_pct']['mean']:.1f}+/-{sm['trap_pct']['std']:.1f}%, "
              f"Knee=({sm['knee_MI']['mean']:.1f}+/-{sm['knee_MI']['std']:.1f}%, {sm['knee_dP']['mean']:.2f}+/-{sm['knee_dP']['std']:.2f} Pa)")

    out = {
        "feature_ablation": ablation,
        "qa_stratified_audit": qa_audit,
        "conformal_calibration": conformal,
        "multiseed_nsga2": multiseed,
    }
    out_path = os.path.join(RES_DIR, "group1_upgrades.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    print(f"\nSAVED {out_path}")


if __name__ == "__main__":
    main()
