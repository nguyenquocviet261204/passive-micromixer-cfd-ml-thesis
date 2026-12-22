"""
Generate & Upgrade Publication-Grade 300-DPI Figures for Springer (J. Braz. Soc. Mech. Sci. Eng.)
incorporating all 69 verified Azure OpenFOAM v14 CFD runs:
  - Fig06_Mesh_Independence.png: Level 3 Poiseuille + 4-Level Roache GCI (373k -> 3.05M) + D=0 NumDiff Audit
  - Fig09_Uncertainty_Map_Calibration.png: Spatial sigma map + VAL-50 dP UQ + Audited VAL-47 & Conformal PICP95
  - Fig13_Generalization_LOGO_OOD_LearningCurve.png: LOGO + 16-case Multi-Regime OOD (Stokes vs Forchheimer LOSO) + RQ4 LC
  - Fig15_MultiFidelity_CoKriging_ParetoFine.png (NEW): n=18 FINE Parity + LOOCV RMSE + Direct FINE Pareto-6 Verification
"""
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image

BUNDLE = Path(r"C:\Users\Mr. Viet\.gemini\antigravity\brain\5521f97a-c1d2-46fd-ade2-91a95c9abd16\scratch\paper_bundle")
RES_DIR = BUNDLE / "results"
FIG_DIR = BUNDLE / "figures"
AUDIT_DIR = Path(r"C:\Users\Mr. Viet\.gemini\antigravity\brain\5521f97a-c1d2-46fd-ade2-91a95c9abd16\scratch\thesis_figs_audit")

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 9.0,
    "axes.titlesize": 9.8,
    "axes.titleweight": "bold",
    "axes.labelsize": 8.8,
    "xtick.labelsize": 8.0,
    "ytick.labelsize": 8.0,
    "legend.fontsize": 7.5,
    "figure.dpi": 300,
    "savefig.dpi": 300,
    "axes.spines.top": False,
    "axes.spines.right": False,
})

res = json.load(open(RES_DIR / "experiment_results.json", encoding="utf-8"))
g1 = json.load(open(RES_DIR / "group1_upgrades.json", encoding="utf-8"))
az = json.load(open(RES_DIR / "azure_q2_analysis.json", encoding="utf-8"))
hf18 = pd.read_csv(RES_DIR / "hf_fine18_multifidelity_comparison.csv")
ood16 = pd.read_csv(RES_DIR / "ood16_physical_generalization.csv")


def save_fig(fig, name):
    out = FIG_DIR / name
    fig.savefig(out, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"Saved {name} ({out.stat().st_size // 1024} KB)")


# =========================================================================
# FIG 06: 3-Panel Numerical Verification (Poiseuille, 4-Level GCI, D=0 NumDiff)
# =========================================================================
def build_fig06():
    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(14.4, 4.35))

    # (a) Level 3: Straight-channel Hagen-Poiseuille error convergence
    levels_p = ["Coarse\n(32.8k)", "Medium\n(110.6k)", "Fine\n(373.2k)"]
    x = np.arange(len(levels_p))
    dp_err = [3.821, 1.758, 0.800]
    vel_err = [2.209, 1.027, 0.466]
    w = 0.34
    b1 = ax1.bar(x - w/2, dp_err, width=w, color="#1f77b4", edgecolor="white", label=r"$\Delta P$ error (%)")
    b2 = ax1.bar(x + w/2, vel_err, width=w, color="#ff7f0e", edgecolor="white", label=r"$U_x$ rel. $L_2$ error (%)")
    for bars in (b1, b2):
        for bar in bars:
            h = bar.get_height()
            ax1.text(bar.get_x() + bar.get_width()/2, h + 0.08, f"{h:.2f}%",
                     ha="center", va="bottom", fontsize=7.6, fontweight="bold")
    ax1.set_xticks(x)
    ax1.set_xticklabels(levels_p)
    ax1.set_ylabel("Error vs. Analytical Poiseuille (%)")
    ax1.set_ylim(0, 4.7)
    ax1.grid(axis="y", ls="--", alpha=0.35)
    ax1.legend(loc="upper right", frameon=True, facecolor="white")
    ax1.text(0.03, 0.94, "Analytical $\\Delta P = 17.527$ Pa\n(Monotonic 2nd-order convergence)",
             transform=ax1.transAxes, fontsize=7.4, color="#334155", va="top")
    ax1.set_title("(a) Level 3: Poiseuille Benchmark", pad=8)

    # (b) Level 2: 4-Level Roache GCI (Coarse 373k -> UltraFine 3.05M)
    gci_lv = az["gci_and_numdiff"]["levels"]
    cells_m = [r["cells"] / 1e6 for r in gci_lv]
    dp_v = [r["DeltaP_Pa"] for r in gci_lv]
    mi_v = [r["MI_percent"] for r in gci_lv]
    fext_dp = az["gci_and_numdiff"]["dP_gci_triplet_MedFineUltra"]["f_ext_observed"]
    fext_mi = az["gci_and_numdiff"]["MI_gci_triplet_MedFineUltra"]["f_ext_observed"]

    l1 = ax2.plot(cells_m, dp_v, "o-", color="#1f77b4", lw=2.1, ms=6.5, label=r"$\Delta P$ (Pa)")
    ax2.axhline(fext_dp, color="#1f77b4", ls=":", lw=1.1, alpha=0.7)
    ax2.set_xlabel("Mesh Size (millions of cells)")
    ax2.set_ylabel(r"Pressure Drop $\Delta P$ (Pa)", color="#1f77b4")
    ax2.tick_params(axis="y", labelcolor="#1f77b4")
    ax2.set_ylim(18.1, 19.35)
    ax2.set_xlim(0.15, 3.35)
    ax2.grid(ls="--", alpha=0.3)
    dp_offs = [(6, -13), (8, -13), (4, 8), (-14, 8)]
    for (xv, yv), off in zip(zip(cells_m, dp_v), dp_offs):
        ax2.annotate(f"{yv:.2f}", (xv, yv), textcoords="offset points", xytext=off,
                     ha="center", fontsize=7.4, color="#1f77b4", fontweight="bold")

    ax2b = ax2.twinx()
    ax2b.spines["top"].set_visible(False)
    l2 = ax2b.plot(cells_m, mi_v, "s--", color="#d62728", lw=2.1, ms=6.2, label="MI (%)")
    ax2b.axhline(fext_mi, color="#d62728", ls=":", lw=1.1, alpha=0.7)
    ax2b.set_ylabel("Mixing Index MI (%)", color="#d62728")
    ax2b.tick_params(axis="y", labelcolor="#d62728")
    ax2b.set_ylim(25, 49)
    mi_offs = [(8, 7), (10, 7), (6, -13), (-14, -13)]
    for (xv, yv), off in zip(zip(cells_m, mi_v), mi_offs):
        ax2b.annotate(f"{yv:.1f}%", (xv, yv), textcoords="offset points", xytext=off,
                      ha="center", fontsize=7.4, color="#d62728", fontweight="bold")

    lines = l1 + l2
    ax2.legend(lines, [l.get_label() for l in lines], loc="center right", frameon=True, facecolor="white")
    ax2.text(0.50, 0.96,
             r"GCI$_{\mathrm{Fine}\rightarrow\mathrm{Ultra}}$: $\Delta P=0.64\%$ ($p=3.9$), MI$=1.24\%$" + "\n"
             r"MI step drops $7\times$: $-11.2\rightarrow -1.6$ pp",
             transform=ax2.transAxes, ha="center", va="top", fontsize=7.2,
             bbox=dict(boxstyle="round,pad=0.25", facecolor="#f8fafc", edgecolor="#cbd5e1"))
    ax2.set_title("(b) 4-Level Roache GCI (373k → 3.05M)", pad=8)

    # (c) Zero-Diffusivity (D=0) Numerical Diffusion Audit
    nd = az["gci_and_numdiff"]["numerical_diffusion_D0"]
    cats = ["Medium Mesh\n(743k cells)", "Fine Mesh\n(1.53M cells)"]
    x3 = np.arange(len(cats))
    num_vals = [nd["MEDIUM_D0_MI"], nd["FINE_D0_MI"]]
    phys_vals = [nd["MEDIUM_physical_increment_pp"], nd["FINE_physical_increment_pp"]]
    w3 = 0.44
    ax3.bar(x3, num_vals, width=w3, color="#f97316", edgecolor="white",
            label=r"Artificial numerical diffusion ($D = 0$)")
    ax3.bar(x3, phys_vals, width=w3, bottom=num_vals, color="#0f766e", edgecolor="white",
            label=r"Incremental molecular mixing ($D = 10^{-9}$)")
    for i in range(2):
        tot = num_vals[i] + phys_vals[i]
        ax3.text(x3[i], num_vals[i] / 2, f"{num_vals[i]:.2f}%\n({num_vals[i]/tot*100:.0f}%)",
                 ha="center", va="center", fontsize=7.8, fontweight="bold", color="white")
        ax3.text(x3[i], num_vals[i] + phys_vals[i] / 2, f"+{phys_vals[i]:.2f} pp",
                 ha="center", va="center", fontsize=7.5, fontweight="bold", color="white")
        ax3.text(x3[i], tot + 0.9, f"Total MI = {tot:.2f}%",
                 ha="center", va="bottom", fontsize=8.0, fontweight="bold", color="#0f172a")
    ax3.annotate(r"$-13.07$ pp" + "\nnum. diff.", xy=(1.0, 23.2), xytext=(0.48, 25.0),
                 ha="center", fontsize=7.5, fontweight="bold", color="#c2410c",
                 arrowprops=dict(arrowstyle="->", color="#c2410c", lw=1.2))
    ax3.set_xticks(x3)
    ax3.set_xticklabels(cats)
    ax3.set_ylabel("Apparent Mixing Index MI (%)")
    ax3.set_ylim(0, 54)
    ax3.grid(axis="y", ls="--", alpha=0.35)
    ax3.legend(loc="upper right", frameon=True, facecolor="white", fontsize=7.2)
    ax3.set_title(r"(c) $D = 0$ Numerical Diffusion Audit ($Pe = 3340$)", pad=8)

    fig.tight_layout()
    save_fig(fig, "Fig06_Mesh_Independence.png")


# =========================================================================
# FIG 09: Uncertainty Map + VAL-50 dP UQ + Audited VAL-47 & Conformal PICP95
# =========================================================================
def build_fig09():
    grid = pd.read_csv(RES_DIR / "uncertainty_map_grid.csv")
    val50 = pd.read_csv(RES_DIR / "val50_gpr_predictions.csv")
    tr131 = pd.read_csv(RES_DIR / "train131_gpr_oof.csv")

    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(14.4, 4.35))

    # (a) 2D Spatial Uncertainty Map
    piv = grid.pivot(index="S_mm", columns="h_mm", values="MI_std")
    X, Y = np.meshgrid(piv.columns.values, piv.index.values)
    cf = ax1.contourf(X, Y, piv.values, levels=18, cmap="YlOrRd")
    cb = fig.colorbar(cf, ax=ax1, pad=0.02)
    cb.set_label(r"Predicted $\sigma_{\mathrm{MI}}$ (%)", fontsize=8.4)
    sub_tr = tr131[(tr131["shape"] == "TRAP") & (tr131["N_baffles"].isin([5, 6, 7]))]
    ax1.scatter(sub_tr["h_mm"], sub_tr["S_mm"], c="#0f172a", s=24, edgecolors="white",
                linewidths=0.6, zorder=5, label="CFD train (TRAP, N=5–7)")
    ax1.set_xlabel(r"Blockage ratio $h/W$")
    ax1.set_ylabel(r"Pitch ratio $S/W$")
    ax1.legend(loc="upper right", frameon=True, facecolor="white", framealpha=0.92)
    ax1.set_title("(a) Spatial Uncertainty Map (TRAP, $N=6$)", pad=8)

    # (b) VAL-50 dP Calibration
    err_dp = np.abs(val50["DeltaP_Pa"] - val50["GPR_PI_dP_mu"])
    sig_dp = val50["GPR_PI_dP_std"]
    ax2.scatter(sig_dp, err_dp, c="#1f77b4", s=34, alpha=0.82, edgecolors="white", lw=0.5, label="VAL-50 CFD cases")
    lim = max(sig_dp.max(), err_dp.max()) * 1.08
    xs = np.linspace(0, lim, 100)
    ax2.plot(xs, xs, "--", color="#111111", lw=1.2, label=r"$|e| = 1\sigma$ (68%)")
    ax2.plot(xs, 1.96 * xs, ":", color="#d62728", lw=1.3, label=r"$|e| = 1.96\sigma$ (95%)")
    ax2.set_xlim(0, sig_dp.max() * 1.12)
    ax2.set_ylim(0, min(err_dp.max() * 1.12, 3.6))
    ax2.set_xlabel(r"Predicted uncertainty $\sigma_{\Delta P}$ (Pa)")
    ax2.set_ylabel(r"True CFD error $|\Delta P_{\mathrm{CFD}} - \mu_{\Delta P}|$ (Pa)")
    ax2.grid(ls="--", alpha=0.3)
    ax2.legend(loc="upper left", frameon=True, facecolor="white")
    ax2.text(0.97, 0.06,
             "Spearman $\\rho_s = 0.711$ ($p=7.2\\times 10^{-9}$)\nQ1 MAE = 0.029 Pa vs Q4 = 0.988 Pa (34$\\times$)",
             transform=ax2.transAxes, ha="right", va="bottom", fontsize=7.4,
             bbox=dict(boxstyle="round,pad=0.3", facecolor="#f8fafc", edgecolor="#cbd5e1"))
    ax2.set_title(r"(b) $\Delta P$ Uncertainty Calibration (VAL-50)", pad=8)

    # (c) Audited VAL-47 / QA-Stratified & Conformal Calibration
    cf_mi = g1["conformal_calibration"]["MI"]
    cf_dp = g1["conformal_calibration"]["dP"]
    qa = g1["qa_stratified_audit"]
    va47 = az["val32_convergence_audit"]

    cats = ["MI\n(VAL-18\nQA-Pass)", "MI\n(Audited\nVAL-47)", "MI\n(VAL-50\nAll)", "ΔP\n(Audited\nVAL-47)"]
    native_95 = [
        qa["val_qa_pass_n18"]["MI"]["PICP_95"],
        va47["audited_VAL47_MI"]["native_PICP95"],
        cf_mi["native_val50"]["PICP_95"],
        va47["audited_VAL47_dP"]["native_PICP95"],
    ]
    conf_95 = [
        cf_mi["studentized_conformal_val18_qapass"]["PICP_95"],
        va47["audited_VAL47_MI"]["conformal_PICP95"],
        cf_mi["studentized_conformal_val50"]["PICP_95"],
        va47["audited_VAL47_dP"]["conformal_PICP95"],
    ]
    x = np.arange(len(cats))
    w = 0.34
    b1 = ax3.bar(x - w/2, native_95, width=w, color="#94a3b8", edgecolor="white", label=r"Native GPR ($\pm 1.96\sigma$)")
    b2 = ax3.bar(x + w/2, conf_95, width=w, color="#0f766e", edgecolor="white", label="Studentized Conformal GPR")
    ax3.axhline(95.0, color="#dc2626", ls="--", lw=1.3, label="Nominal 95% target")
    for bars in (b1, b2):
        for bar in bars:
            h = bar.get_height()
            ax3.text(bar.get_x() + bar.get_width()/2, h + 1.4, f"{h:.0f}%",
                     ha="center", va="bottom", fontsize=7.4, fontweight="bold")
    ax3.set_xticks(x)
    ax3.set_xticklabels(cats, fontsize=7.7)
    ax3.set_ylabel("Empirical 95% Coverage — PICP$_{95}$ (%)")
    ax3.set_ylim(0, 122)
    ax3.grid(axis="y", ls="--", alpha=0.3)
    ax3.legend(loc="lower right", frameon=True, facecolor="white", fontsize=7.2)
    ax3.text(0.02, 0.97,
             f"Azure VAL-29 re-run: $|\\Delta\\mathrm{{MI}}|=0.069$ pp\nAudited VAL-47: MI RMSE = {va47['audited_VAL47_MI']['RMSE']:.2f}% ($R^2={va47['audited_VAL47_MI']['R2']:.3f}$)",
             transform=ax3.transAxes, ha="left", va="top", fontsize=7.1,
             bbox=dict(boxstyle="round,pad=0.25", facecolor="#f0fdfa", edgecolor="#99f6e4"))
    ax3.set_title("(c) Re-Converged & Conformal Calibration", pad=8)

    fig.tight_layout()
    save_fig(fig, "Fig09_Uncertainty_Map_Calibration.png")


# =========================================================================
# FIG 13: LOGO + 16-Case Multi-Regime OOD (Stokes vs Forchheimer) + RQ4 LC
# =========================================================================
def build_fig13():
    fig, axes = plt.subplots(1, 3, figsize=(14.4, 4.35))

    # (a) Leave-One-Shape-Out dP RMSE
    logo = res["generalization_level5"]["LOGO"]
    shapes = ["RECT", "TRAP", "ROUND", "TRI"]
    x = np.arange(len(shapes))
    w = 0.35
    raw_dp = [logo[s]["Raw_dP"]["RMSE"] for s in shapes]
    pi_dp = [logo[s]["PI_dP"]["RMSE"] for s in shapes]
    b1 = axes[0].bar(x - w/2, raw_dp, w, color="#94a3b8", edgecolor="white", label="Raw One-Hot GPR")
    b2 = axes[0].bar(x + w/2, pi_dp, w, color="#1f77b4", edgecolor="white", label="PI-Dimless GPR")
    for bars in (b1, b2):
        for bar in bars:
            h = bar.get_height()
            axes[0].text(bar.get_x() + bar.get_width()/2, h + 0.03, f"{h:.2f}", ha="center", va="bottom", fontsize=7.6, fontweight="bold")
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(shapes)
    axes[0].set_ylabel(r"Unseen-Shape $\Delta P$ RMSE (Pa)")
    axes[0].set_title("(a) Leave-One-Shape-Out (LOGO)", pad=8)
    axes[0].set_ylim(0, max(raw_dp) * 1.24)
    axes[0].grid(axis="y", ls="--", alpha=0.3)
    axes[0].legend(loc="upper right", frameon=True, facecolor="white", fontsize=7.5)

    # (b) 16-Case Multi-Regime OOD Generalization (log-scale MAPE across Re=1..20 & nu=0.5x/2x)
    ood_s = az["ood16_generalization"]
    by_re = ood_s["by_Re_summary"]
    lbls = ["Re=1\n(n=3)", "Re=5\n(n=3)", "Re=10\n(n=3)", "Re=20\n(n=3)", "ν=0.5×,2×\n(n=2)"]
    raw_e = [b["Raw_MAPE_pct"] for b in by_re] + [ood_s["viscosity_sweep2_Raw_MAPE_pct"]]
    sto_e = [b["Stokes_MAPE_pct"] for b in by_re] + [ood_s["viscosity_sweep2_PI_Stokes_MAPE_pct"]]
    for_e = [b["Forchheimer_LOSO_MAPE_pct"] for b in by_re] + [ood_s["viscosity_sweep2_PI_Stokes_MAPE_pct"]]

    x2 = np.arange(len(lbls))
    w2 = 0.26
    axes[1].bar(x2 - w2, raw_e, w2, color="#dc2626", alpha=0.85, edgecolor="white", label="Raw Dim. GPR (103.2%)")
    axes[1].bar(x2, sto_e, w2, color="#f59e0b", edgecolor="white", label=r"PI-Stokes $\Delta P^*$ (1.35%)")
    axes[1].bar(x2 + w2, for_e, w2, color="#0f766e", edgecolor="white", label="PI-Forchheimer LOSO (1.15%)")
    axes[1].set_yscale("log")
    axes[1].set_ylim(0.35, 950)
    for i in range(len(lbls)):
        axes[1].text(x2[i] - w2, raw_e[i] * 1.14, f"{raw_e[i]:.0f}%", ha="center", va="bottom", fontsize=6.6, color="#b91c1c", fontweight="bold")
        axes[1].text(x2[i] + w2, for_e[i] * 1.16, f"{for_e[i]:.2f}%", ha="center", va="bottom", fontsize=6.6, color="#0f766e", fontweight="bold")
    axes[1].set_xticks(x2)
    axes[1].set_xticklabels(lbls, fontsize=7.6)
    axes[1].set_ylabel(r"OOD $\Delta P$ Mean Relative Error (%, log)")
    axes[1].grid(axis="y", ls="--", alpha=0.35, which="both")
    axes[1].legend(loc="upper center", frameon=True, facecolor="white", fontsize=6.9, ncol=1)
    axes[1].text(0.45, 0.43,
                 "OOD-16 $R^2=0.9997$, RMSE $=0.71$ Pa\n$Re=20$ inertial excess $+2.03\\% \\rightarrow 1.03\\%$",
                 transform=axes[1].transAxes, ha="center", va="center", fontsize=6.8,
                 bbox=dict(boxstyle="round,pad=0.22", facecolor="#f0fdfa", edgecolor="#99f6e4"))
    axes[1].set_title(r"(b) OOD-16 Multi-$Re$ & Viscosity Scaling", pad=8)

    # (c) RQ4 Sample-Efficiency Learning Curve
    lc = res["learning_curve_rq4"]
    ns = [r["n_train"] for r in lc]
    mi_m = [r["PI_MI_RMSE_mean"] for r in lc]
    mi_s = [r["PI_MI_RMSE_std"] for r in lc]
    mi_r = [r["Raw_MI_RMSE_mean"] for r in lc]
    axes[2].errorbar(ns, mi_m, yerr=mi_s, fmt="o-", color="#1f77b4", lw=2.0, capsize=3, label="PI-Dimless GPR (mean ± std)")
    axes[2].plot(ns, mi_r, "s--", color="#64748b", lw=1.8, label="Raw Dimensional GPR")
    axes[2].set_xlabel("Training CFD Sample Size $n$")
    axes[2].set_ylabel("50-Case Independent MI RMSE (%)")
    axes[2].grid(ls="--", alpha=0.3)
    axes[2].legend(loc="upper right", frameon=True, facecolor="white", fontsize=7.5)
    axes[2].set_title("(c) Sample-Efficiency Curve (RQ4)", pad=8)

    fig.tight_layout()
    save_fig(fig, "Fig13_Generalization_LOGO_OOD_LearningCurve.png")


# =========================================================================
# FIG 15 (NEW): Multi-Fidelity LF->HF Co-Kriging (n=18 FINE) & Pareto-6 FINE
# =========================================================================
def build_fig15():
    mf = az["multifidelity_hf18"]
    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(14.4, 4.4))

    # (a) Parity plot on all 18 FINE cases: LF-only vs MF Co-Kriging (LOOCV)
    y_true = hf18["HF_CFD_MI"].values
    y_lf = hf18["LF_GPR_MI"].values
    y_mf = hf18["MF_LOOCV_MI"].values
    sd_mf = hf18["MF_LOOCV_MI_std"].values
    is_par = hf18["is_pareto"].values

    ax1.plot([15, 102], [15, 102], "k--", lw=1.1, alpha=0.7, label="Ideal $y = x$")
    ax1.scatter(y_true, y_lf, marker="s", s=38, c="#dc2626", alpha=0.68, edgecolors="white", lw=0.4,
                label=f"LF PI-GPR only (RMSE = {mf['MI_LF_only_vs_HF']['RMSE']:.2f}%)")
    ax1.errorbar(y_true, y_mf, yerr=1.96 * sd_mf, fmt="o", ms=5.5, color="#0f766e", ecolor="#5eead4",
                 elinewidth=1.3, capsize=2.5, markeredgecolor="white", markeredgewidth=0.5, zorder=5,
                 label=f"MF Co-Kriging LOOCV (RMSE = {mf['MI_MF_CoKriging_LOOCV']['RMSE']:.2f}%)")
    ax1.set_xlim(15, 102)
    ax1.set_ylim(15, 104)
    ax1.set_xlabel("Direct FINE-Mesh OpenFOAM MI (%)")
    ax1.set_ylabel("Predicted MI (%)")
    ax1.grid(ls="--", alpha=0.3)
    ax1.legend(loc="upper left", frameon=True, facecolor="white", fontsize=7.1)
    ax1.text(0.97, 0.05,
             f"MF LOOCV $R^2 = {mf['MI_MF_CoKriging_LOOCV']['R2']:.3f}$, MAE $= {mf['MI_MF_CoKriging_LOOCV']['MAE']:.2f}\\%$\n"
             f"LF rank $\\rho_s = {mf['MI_LF_only_vs_HF']['spearman_rho']:.3f}$ (Bias $+{mf['MI_LF_only_vs_HF']['Bias']:.2f}$ pp)",
             transform=ax1.transAxes, ha="right", va="bottom", fontsize=7.1,
             bbox=dict(boxstyle="round,pad=0.25", facecolor="#f0fdfa", edgecolor="#99f6e4"))
    ax1.set_title("(a) Multi-Fidelity Parity ($n = 18$ FINE Cases)", pad=8)

    # (b) Model RMSE Comparison (LOOCV) for MI and DeltaP
    models = ["LF PI-GPR\n(131 Med)", "HF-only GPR\n(17 Fine)", "MF Co-Kriging\n(131L + 17H)"]
    mi_rmses = [mf["MI_LF_only_vs_HF"]["RMSE"], mf["MI_HF_only_LOOCV"]["RMSE"], mf["MI_MF_CoKriging_LOOCV"]["RMSE"]]
    dp_rmses = [mf["dP_LF_only_vs_HF"]["RMSE"], mf["dP_HF_only_LOOCV"]["RMSE"], mf["dP_MF_CoKriging_LOOCV"]["RMSE"]]
    x = np.arange(len(models))
    w = 0.35
    b1 = ax2.bar(x - w/2, mi_rmses, width=w, color="#1f77b4", edgecolor="white", label="MI RMSE (%)")
    for bar in b1:
        h = bar.get_height()
        ax2.text(bar.get_x() + bar.get_width()/2, h + 0.25, f"{h:.2f}%", ha="center", va="bottom",
                 fontsize=7.6, fontweight="bold", color="#1f77b4")
    ax2.set_ylabel("FINE-Mesh MI RMSE (%)", color="#1f77b4")
    ax2.tick_params(axis="y", labelcolor="#1f77b4")
    ax2.set_ylim(0, 14.0)
    ax2.set_xticks(x)
    ax2.set_xticklabels(models, fontsize=7.8)
    ax2.grid(axis="y", ls="--", alpha=0.3)

    ax2b = ax2.twinx()
    ax2b.spines["top"].set_visible(False)
    b2 = ax2b.bar(x + w/2, dp_rmses, width=w, color="#f97316", edgecolor="white", label=r"$\Delta P$ RMSE (Pa)")
    for bar in b2:
        h = bar.get_height()
        ax2b.text(bar.get_x() + bar.get_width()/2, h + 0.03, f"{h:.3f}", ha="center", va="bottom",
                  fontsize=7.6, fontweight="bold", color="#c2410c")
    ax2b.set_ylabel(r"FINE-Mesh $\Delta P$ RMSE (Pa)", color="#c2410c")
    ax2b.tick_params(axis="y", labelcolor="#c2410c")
    ax2b.set_ylim(0, 1.55)
    ax2.legend(handles=[b1[0], b2[0]], labels=["MI RMSE (%)", r"$\Delta P$ RMSE (Pa)"],
               loc="upper right", frameon=True, facecolor="white", fontsize=7.3)
    ax2.text(0.82, 0.56, "−73.2% MI RMSE\nvs. LF-only\n(−70.2% vs. HF-only)", transform=ax2.transAxes,
             ha="center", va="center", fontsize=7.2, fontweight="bold", color="#0f766e",
             bbox=dict(boxstyle="round,pad=0.25", facecolor="#f0fdfa", edgecolor="#99f6e4"))
    ax2.set_title("(b) Multi-Fidelity LOOCV Benchmark", pad=8)

    # (c) Direct FINE-Mesh Verification of all 6 Table-5 Pareto Designs
    par = hf18[hf18["is_pareto"]].copy().sort_values("HF_CFD_dP")
    short_lbl = {
        "HF_PARETO_CONV_MINDP": "Min-ΔP (ROUND)",
        "HF_PARETO_CONV_KNEE": "Conv Knee",
        "HF_PARETO_ROB_KNEE_L1": "Rob Knee (λ=1)",
        "HF_PARETO_CONS_KNEE_L2": "Cons Knee (λ=2)",
        "HF_PARETO_CONV_MAXMI": "Conv Max-MI",
        "HF_PARETO_ROB_MAXMI_L2": "Rob Max (λ=2)",
    }
    ax3.plot(par["LF_GPR_dP"], par["LF_GPR_MI"], "s--", color="#dc2626", lw=1.5, ms=5.5, alpha=0.75, label="LF PI-GPR (Medium)")
    ax3.plot(par["MF_LOOCV_dP"], par["MF_LOOCV_MI"], "o-", color="#0f766e", lw=2.0, ms=6.2, label="MF Co-Kriging (LOOCV)")
    ax3.plot(par["HF_CFD_dP"], par["HF_CFD_MI"], "D-", color="#1e293b", lw=2.0, ms=6.2, label="Direct FINE CFD (1.5M)")

    offs = [(10, -4), (16, -18), (-66, 12), (16, -6), (-18, -24), (-52, 14)]
    for (_, r), off in zip(par.iterrows(), offs):
        ax3.annotate(short_lbl[r["case_id"]], (r["HF_CFD_dP"], r["HF_CFD_MI"]),
                     textcoords="offset points", xytext=off, fontsize=6.8, color="#0f172a", fontweight="bold",
                     arrowprops=dict(arrowstyle="-", color="#64748b", lw=0.7, shrinkA=1, shrinkB=3))
    ax3.set_xlabel(r"Pressure Drop $\Delta P$ (Pa)")
    ax3.set_ylabel("Mixing Index MI (%)")
    ax3.set_xlim(17.3, 21.6)
    ax3.set_ylim(14, 106)
    ax3.grid(ls="--", alpha=0.3)
    ax3.legend(loc="upper left", frameon=True, facecolor="white", fontsize=7.1)
    ax3.text(0.97, 0.05,
             "Rank $\\rho_s = 1.000$ (6/6 exact!)\nMF MI RMSE $= 1.47\\%$, $\\Delta P$ MAPE $= 0.17\\%$",
             transform=ax3.transAxes, ha="right", va="bottom", fontsize=7.1,
             bbox=dict(boxstyle="round,pad=0.25", facecolor="#f8fafc", edgecolor="#cbd5e1"))
    ax3.set_title("(c) Pareto-6 Direct FINE Verification", pad=8)

    fig.tight_layout()
    save_fig(fig, "Fig15_MultiFidelity_CoKriging_ParetoFine.png")


if __name__ == "__main__":
    build_fig06()
    build_fig09()
    build_fig13()
    build_fig15()
    print("=== ALL 4 Q2 SPRINGER FIGURES GENERATED ===")
