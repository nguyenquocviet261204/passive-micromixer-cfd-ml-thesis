"""Generate all 13 publication-grade 300-DPI figures (Figures 1-13) matching
Section 47 of the supervisor's ISI/Scopus handover, strictly from real CFD & ML results.
"""
import json
import shutil
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import numpy as np
import pandas as pd

REPO = Path(r"C:\Users\Mr. Viet\.gemini\antigravity\brain\5521f97a-c1d2-46fd-ade2-91a95c9abd16\scratch\paper_check_repo")
BUNDLE = Path(r"C:\Users\Mr. Viet\.gemini\antigravity\brain\5521f97a-c1d2-46fd-ade2-91a95c9abd16\scratch\paper_bundle")
RES = BUNDLE / "results"
FIGS = BUNDLE / "figures"
FIGS.mkdir(parents=True, exist_ok=True)

# Clean academic styling (Elsevier/Springer/ASME friendly)
plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 9.5,
    "axes.titlesize": 10.5,
    "axes.titleweight": "bold",
    "axes.labelsize": 9.5,
    "xtick.labelsize": 8.5,
    "ytick.labelsize": 8.5,
    "legend.fontsize": 8.2,
    "figure.dpi": 300,
    "savefig.dpi": 300,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.alpha": 0.25,
    "grid.linestyle": "--",
})

SHAPE_COLORS = {"RECT": "#1f77b4", "TRAP": "#d62728", "ROUND": "#2ca02c", "TRI": "#ff7f0e"}
SHAPE_LABELS = {"RECT": "Rectangular (RECT)", "TRAP": "Trapezoidal (TRAP)", "ROUND": "Rounded-Tri (ROUND)", "TRI": "Triangular (TRI)"}


def save_fig(fig, name):
    p = FIGS / name
    fig.savefig(p, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"Saved {name}")


def copy_cfd_figures():
    src = REPO / "SOURCES/HINH_ANH_MO_PHONG_VA_BIEU_DO/01_HINH_HOC_CFD"
    mapping = {
        "Geometry_overview.png": "Fig02_Micromixer_Geometry.png",
        "Baseline_mesh_baffle.png": "Fig03_Computational_Mesh.png",
        "Baseline_U_midplane.png": "Fig04_Velocity_Field.png",
        "Baseline_C_midplane.png": "Fig05_Concentration_Field.png",
    }
    for s_name, d_name in mapping.items():
        shutil.copy2(src / s_name, FIGS / d_name)
        print(f"Copied {d_name}")


def fig01_framework():
    fig, ax = plt.subplots(figsize=(12.2, 3.8))
    ax.set_xlim(0, 12.6)
    ax.set_ylim(0, 3.9)
    ax.axis("off")

    boxes = [
        (0.15, 1.35, 1.75, 1.60, "#e8f1fb", "#1f5a99", "1. Parametric\nDesign Space",
         "4 baffle shapes\nN = 2–8, h, t, S\nRe = 3.34, Pe = 3340"),
        (2.22, 1.35, 1.75, 1.60, "#e8f6ef", "#1e7e4f", "2. OpenFOAM 14\n3D Laminar CFD",
         "131 DOE+LHS cases\nSIMPLE + scalarTransport\nMesh & Poiseuille QA"),
        (4.29, 1.35, 1.82, 1.60, "#fff3e0", "#c26a00", "3. Physics-Informed\nDimensionless Rep.",
         "β=h/W, t/Dh, S/W\nα_area, Φ_block, Ψ_mix\nΔP* = ΔP / ΔP_visc"),
        (6.43, 1.35, 1.82, 1.60, "#f3e8fd", "#6b2ea6", "4. Uncertainty-Aware\nGPR Surrogate",
         "ARD Matérn-5/2 GPR\nMI = μ_MI ± σ_MI\nΔP = μ_ΔP ± σ_ΔP"),
        (8.57, 1.35, 1.78, 1.60, "#fdeaea", "#b82525", "5. Robust NSGA-II\nOptimization",
         "max (μ_MI − λσ_MI)\nmin (μ_ΔP + λσ_ΔP)\nλ ∈ {0, 0.5, 1.0, 2.0}"),
        (10.67, 1.35, 1.78, 1.60, "#e6f4f1", "#0f6e6e", "6. Multi-Level\nCFD Verification",
         "50 unseen CFD cases\nLOGO unseen shapes\n4 OOD Re/fluid tests"),
    ]

    for x, y, w, h, fc, ec, title, body in boxes:
        rect = patches.FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.06,rounding_size=0.12",
                                      facecolor=fc, edgecolor=ec, linewidth=1.6)
        ax.add_patch(rect)
        ax.text(x + w / 2, y + h - 0.36, title, ha="center", va="center", fontsize=8.0, fontweight="bold", color=ec)
        ax.text(x + w / 2, y + 0.48, body, ha="center", va="center", fontsize=7.2, color="#222222", linespacing=1.38)

    for i in range(len(boxes) - 1):
        x1 = boxes[i][0] + boxes[i][2] + 0.07
        x2 = boxes[i + 1][0] - 0.07
        ym = 2.15
        ax.annotate("", xy=(x2, ym), xytext=(x1, ym),
                    arrowprops=dict(arrowstyle="-|>", color="#444444", lw=1.6))

    # Feedback arrow curving cleanly UNDERNEATH boxes 4-6
    ax.annotate("", xy=(7.34, 1.24), xytext=(11.56, 1.24),
                arrowprops=dict(arrowstyle="-|>", color="#555555", lw=1.3, ls="--",
                                connectionstyle="arc3,rad=-0.16"))
    ax.text(9.45, 0.38, "Independent 50-case CFD error & uncertainty calibration audit (RQ1–RQ6)",
            ha="center", va="center", fontsize=8.0, style="italic", color="#444444")
    ax.text(6.3, 3.50, "Physics-Informed Uncertainty-Aware Surrogate Modeling & Robust Optimization Framework",
            ha="center", va="center", fontsize=11.0, fontweight="bold", color="#111111")
    save_fig(fig, "Fig01_Overall_Framework.png")


def fig06_mesh_independence():
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.0))

    # Panel (a): Straight-channel Poiseuille analytical benchmark (Table T19)
    cells_poiseuille = [32.768, 110.592, 373.248]  # thousands
    dp_err = [3.821, 1.758, 0.800]
    u_err = [2.209, 1.027, 0.466]
    ax1.plot(cells_poiseuille, dp_err, "o-", color="#1f77b4", lw=2, markersize=7, label=r"$\Delta P$ error vs. analytical (%)")
    ax1.plot(cells_poiseuille, u_err, "s--", color="#d62728", lw=2, markersize=7, label="Velocity error vs. analytical (%)")
    for x, y1, y2 in zip(cells_poiseuille, dp_err, u_err):
        ax1.annotate(f"{y1:.2f}%", (x, y1), textcoords="offset points", xytext=(0, 7), ha="center", fontsize=8, color="#1f77b4")
        ax1.annotate(f"{y2:.2f}%", (x, y2), textcoords="offset points", xytext=(0, -13), ha="center", fontsize=8, color="#d62728")
    ax1.set_xlabel("Mesh size (thousands of cells)")
    ax1.set_ylabel("Relative error vs. analytical Poiseuille (%)")
    ax1.set_title("(a) Level 3 Benchmark: Straight-Channel Verification")
    ax1.set_ylim(0, 4.6)
    ax1.legend(frameon=True, facecolor="white")

    # Panel (b): Baffled micromixer mesh independence (Table T20)
    cells_baffle = [0.373, 0.741, 1.497]  # millions
    dp_baffle = [18.394, 18.483, 18.524]
    mi_baffle = [44.28, 43.02, 34.69]
    l1 = ax2.plot(cells_baffle, dp_baffle, "o-", color="#1f77b4", lw=2, markersize=7, label=r"Pressure drop $\Delta P$ (Pa)")
    ax2.set_xlabel("Mesh size (millions of cells)")
    ax2.set_ylabel(r"Pressure drop $\Delta P$ (Pa)", color="#1f77b4")
    ax2.tick_params(axis="y", labelcolor="#1f77b4")
    ax2.set_ylim(18.0, 18.8)
    for x, y in zip(cells_baffle, dp_baffle):
        ax2.annotate(f"{y:.3f} Pa", (x, y), textcoords="offset points", xytext=(0, 8), ha="center", fontsize=8, color="#1f77b4")

    ax2b = ax2.twinx()
    ax2b.spines["top"].set_visible(False)
    l2 = ax2b.plot(cells_baffle, mi_baffle, "s--", color="#d62728", lw=2, markersize=7, label="Mixing Index MI (%)")
    ax2b.set_ylabel("Mixing Index MI (%)", color="#d62728")
    ax2b.tick_params(axis="y", labelcolor="#d62728")
    ax2b.set_ylim(28, 50)
    for x, y in zip(cells_baffle, mi_baffle):
        ax2b.annotate(f"{y:.2f}%", (x, y), textcoords="offset points", xytext=(0, -14), ha="center", fontsize=8, color="#d62728")

    # Mark selected Medium mesh
    ax2.axvline(0.741, color="#2ca02c", ls=":", lw=1.4)
    ax2.text(0.76, 18.06, "Selected Medium\n(741k cells)", fontsize=7.8, color="#2ca02c", fontweight="bold")
    lines = l1 + l2
    ax2.legend(lines, [l.get_label() for l in lines], loc="upper right", frameon=True, facecolor="white")
    ax2.set_title("(b) Level 2 Mesh Independence: Baffled Micromixer")

    fig.tight_layout()
    save_fig(fig, "Fig06_Mesh_Independence.png")


def fig07_dataset_distribution(df_tr, df_va):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.0, 4.3))

    for sh in ["RECT", "TRAP", "ROUND", "TRI"]:
        sub = df_tr[df_tr["shape"] == sh]
        ax1.scatter(sub["DeltaP_Pa"], sub["MI_percent"], c=SHAPE_COLORS[sh], s=36, alpha=0.82,
                    edgecolors="white", linewidths=0.4, label=f"{sh} (train, n={len(sub)})")
    ax1.scatter(df_va["DeltaP_Pa"], df_va["MI_percent"], facecolors="none", edgecolors="#111111",
                s=46, linewidths=1.0, marker="D", label=f"Independent CFD Val (n={len(df_va)})")
    ax1.set_xlabel(r"Pressure drop $\Delta P$ (Pa)")
    ax1.set_ylabel("Mixing Index MI (%)")
    ax1.set_title(r"(a) CFD Objective Space ($n=131$ train + $50$ validation)")
    ax1.legend(loc="lower right", frameon=True, facecolor="white", fontsize=7.6)

    # Boxplot of MI by baffle shape (train + val combined vs train)
    data_tr = [df_tr[df_tr["shape"] == sh]["MI_percent"].values for sh in ["RECT", "TRAP", "ROUND", "TRI"]]
    bp = ax2.boxplot(data_tr, tick_labels=["RECT", "TRAP", "ROUND", "TRI"], patch_artist=True, widths=0.55)
    for patch, sh in zip(bp["boxes"], ["RECT", "TRAP", "ROUND", "TRI"]):
        patch.set_facecolor(SHAPE_COLORS[sh])
        patch.set_alpha(0.65)
    for med in bp["medians"]:
        med.set_color("#111111")
        med.set_linewidth(1.8)
    ax2.set_xlabel("Baffle geometry family")
    ax2.set_ylabel("Mixing Index MI (%)")
    ax2.set_title("(b) MI Distribution Across Four Baffle Families (Training Set)")
    fig.tight_layout()
    save_fig(fig, "Fig07_Dataset_Distribution.png")


def fig08_ml_parity(df_oof, df_val, res):
    fig, axes = plt.subplots(2, 2, figsize=(10.5, 8.8))
    b_gpr = res["benchmark"]["PI_Dimless"]["GPR"]

    panels = [
        (axes[0, 0], df_oof["MI_percent"], df_oof["GPR_PI_MI_oof_mu"], df_oof["GPR_PI_MI_oof_std"],
         "MI (%)", "(a) 5-Fold CV (n = 131): Mixing Index", b_gpr["cv5_MI"], "#1f77b4"),
        (axes[0, 1], df_oof["DeltaP_Pa"], df_oof["GPR_PI_dP_oof_mu"], df_oof["GPR_PI_dP_oof_std"],
         r"$\Delta P$ (Pa)", r"(b) 5-Fold CV (n = 131): Pressure Drop $\Delta P$", b_gpr["cv5_dP"], "#2ca02c"),
        (axes[1, 0], df_val["MI_percent"], df_val["GPR_PI_MI_mu"], df_val["GPR_PI_MI_std"],
         "MI (%)", "(c) Independent CFD Val (n = 50): Mixing Index", b_gpr["val50_all_MI"], "#d62728"),
        (axes[1, 1], df_val["DeltaP_Pa"], df_val["GPR_PI_dP_mu"], df_val["GPR_PI_dP_std"],
         r"$\Delta P$ (Pa)", r"(d) Independent CFD Val (n = 50): Pressure Drop $\Delta P$", b_gpr["val50_all_dP"], "#9467bd"),
    ]

    for ax, y_t, y_p, y_s, unit, title, m, col in panels:
        lo = min(y_t.min(), y_p.min())
        hi = max(y_t.max(), y_p.max())
        pad = 0.06 * (hi - lo)
        ax.plot([lo - pad, hi + pad], [lo - pad, hi + pad], "k--", lw=1.2, label="Ideal y = x")
        ax.errorbar(y_t, y_p, yerr=1.96 * y_s, fmt="o", color=col, ecolor=col, alpha=0.72,
                    elinewidth=0.9, capsize=2, markersize=4.8, label=r"PI-GPR ($\mu \pm 1.96\sigma$)")
        ax.set_xlim(lo - pad, hi + pad)
        ax.set_ylim(lo - pad, hi + pad)
        ax.set_xlabel(f"OpenFOAM CFD {unit}")
        ax.set_ylabel(f"PI-GPR Predicted {unit}")
        ax.set_title(title)
        txt = f"$R^2$ = {m['R2']:.3f}\nRMSE = {m['RMSE']:.3f}\nMAE = {m['MAE']:.3f}\nMAPE = {m['MAPE_percent']:.2f}%"
        ax.text(0.05, 0.95, txt, transform=ax.transAxes, va="top", ha="left", fontsize=8.3,
                bbox=dict(boxstyle="round,pad=0.35", facecolor="white", edgecolor="#cccccc", alpha=0.92))
        ax.legend(loc="lower right", frameon=True, facecolor="white")

    fig.tight_layout()
    save_fig(fig, "Fig08_ML_Predicted_vs_CFD.png")


def fig09_uncertainty_map(df_grid, df_tr, df_val, res):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.2, 4.4))

    # Panel (a): 2D Uncertainty Map over (h/W, S/W) for TRAP, N=6, t=0.8 mm
    piv = df_grid.pivot(index="S_mm", columns="h_mm", values="MI_std")
    H_vals = piv.columns.values / 1.0  # h/W
    S_vals = piv.index.values / 1.0    # S/W
    cf = ax1.contourf(H_vals, S_vals, piv.values, levels=16, cmap="viridis")
    cbar = fig.colorbar(cf, ax=ax1, pad=0.02)
    cbar.set_label(r"GPR predictive std $\sigma_{MI}$ (%)")
    sub_tr = df_tr[(df_tr["shape"] == "TRAP") & (df_tr["N_baffles"].between(5, 7))]
    ax1.scatter(sub_tr["h_mm"], sub_tr["S_mm"], c="white", edgecolors="black", s=45, lw=1.0,
                label="CFD training samples (TRAP, N=5–7)")
    ax1.set_xlabel(r"Dimensionless baffle height $h/W$")
    ax1.set_ylabel(r"Dimensionless baffle pitch $S/W$")
    ax1.set_title(r"(a) GPR Uncertainty Map $\sigma_{MI}$ (TRAP, $N=6, t/D_h=1.2$)")
    ax1.legend(loc="lower right", frameon=True, facecolor="white", fontsize=7.6)

    # Panel (b): Uncertainty vs true error on VAL-50 dP (strong Spearman rho=0.711)
    u_dp = res["benchmark"]["PI_Dimless"]["GPR"]["uncertainty_val50_dP"]
    abs_err_dp = np.abs(df_val["DeltaP_Pa"] - df_val["GPR_PI_dP_mu"])
    sig_dp = df_val["GPR_PI_dP_std"]
    ax2.scatter(sig_dp, abs_err_dp, c="#1f77b4", alpha=0.8, s=42, edgecolors="white", lw=0.4, label="Independent CFD cases (n=50)")
    xs = np.linspace(0, max(sig_dp.max(), 0.01) * 1.05, 100)
    ax2.plot(xs, xs, "k--", lw=1.2, label=r"$|e| = 1\sigma$ (68.3% ref.)")
    ax2.plot(xs, 1.96 * xs, "r:", lw=1.4, label=r"$|e| = 1.96\sigma$ (95% ref.)")
    ax2.set_xlabel(r"GPR predictive uncertainty $\sigma_{\Delta P}$ (Pa)")
    ax2.set_ylabel(r"True CFD absolute error $|\hat{\Delta P} - \Delta P_{\mathrm{CFD}}|$ (Pa)")
    ax2.set_title(r"(b) Uncertainty Calibration on 50 Unseen CFD Cases ($\Delta P$)")
    txt = (f"Spearman $\\rho_s$ = {u_dp['spearman_rho']:.3f} ($p$ = {u_dp['spearman_p']:.1e})\n"
           f"PICP (68.3%) = {u_dp['PICP_68']:.1f}%\n"
           f"PICP (95.0%) = {u_dp['PICP_95']:.1f}%\n"
           f"MAE low-unc Q1 = {u_dp['MAE_Q1_lowest_unc']:.3f} Pa\n"
           f"MAE high-unc Q4 = {u_dp['MAE_Q4_highest_unc']:.3f} Pa")
    ax2.text(0.04, 0.96, txt, transform=ax2.transAxes, va="top", fontsize=7.9,
             bbox=dict(boxstyle="round,pad=0.35", facecolor="white", edgecolor="#cccccc", alpha=0.92))
    ax2.legend(loc="lower right", frameon=True, facecolor="white", fontsize=7.6)

    fig.tight_layout()
    save_fig(fig, "Fig09_Uncertainty_Map_Calibration.png")


def fig10_pareto_front(df_tr, df_va, df_par):
    fig, ax = plt.subplots(figsize=(7.6, 5.0))
    ax.scatter(df_tr["DeltaP_Pa"], df_tr["MI_percent"], c="#bbbbbb", s=26, alpha=0.6, label="CFD Training Set (n=131)")
    ax.scatter(df_va["DeltaP_Pa"], df_va["MI_percent"], c="#555555", marker="D", s=26, alpha=0.65, label="CFD Independent Val (n=50)")

    p0 = df_par[df_par["lambda"] == 0.0].sort_values("dP_mu")
    ax.plot(p0["dP_mu"], p0["MI_mu"], "-", color="#222222", lw=1.4, alpha=0.5, zorder=3)
    for sh in ["RECT", "TRAP", "ROUND", "TRI"]:
        sub = p0[p0["shape"] == sh]
        if len(sub):
            ax.scatter(sub["dP_mu"], sub["MI_mu"], c=SHAPE_COLORS[sh], s=48, edgecolors="black",
                       lw=0.5, zorder=4, label=f"NSGA-II Pareto: {sh} (n={len(sub)})")

    ax.set_xlabel(r"Pressure drop $\Delta P$ (Pa)")
    ax.set_ylabel("Mixing Index MI (%)")
    ax.set_title(r"Multi-Objective Pareto Front ($\max\ MI,\ \min\ \Delta P$) via PI-GPR + NSGA-II")
    ax.legend(loc="lower right", frameon=True, facecolor="white", fontsize=8.0)
    fig.tight_layout()
    save_fig(fig, "Fig10_Pareto_Front.png")


def fig11_robust_vs_conv(df_par, res):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.2, 4.4))
    lams = [0.0, 0.5, 1.0, 2.0]
    cols = {0.0: "#d62728", 0.5: "#ff7f0e", 1.0: "#1f77b4", 2.0: "#2ca02c"}
    lss = {0.0: "-", 0.5: "--", 1.0: "-.", 2.0: ":"}

    for lam in lams:
        sub = df_par[df_par["lambda"] == lam].sort_values("dP_robust")
        lbl = f"Conventional ($\\lambda=0$)" if lam == 0 else f"Robust ($\\lambda={lam:.1f}$)"
        ax1.plot(sub["dP_robust"], sub["MI_robust"], lss[lam], color=cols[lam], lw=2.2, label=lbl)
    ax1.set_xlabel(r"Conservative pressure drop $\mu_{\Delta P} + \lambda\sigma_{\Delta P}$ (Pa)")
    ax1.set_ylabel(r"Conservative mixing index $\mu_{MI} - \lambda\sigma_{MI}$ (%)")
    ax1.set_title("(a) Robust vs. Conventional Pareto Fronts")
    ax1.legend(loc="lower right", frameon=True, facecolor="white")

    # Panel (b): Uncertainty & support distance drop vs lambda
    ro = res["robust_optimization_rq3"]
    sig_mi = [ro[f"lambda_{l}"]["mean_MI_std"] for l in lams]
    sig_dp = [ro[f"lambda_{l}"]["mean_dP_std"] * 10.0 for l in lams]  # scaled x10 for dual comparison
    nn_d = [ro[f"lambda_{l}"]["mean_nn_dist"] for l in lams]

    x = np.arange(len(lams))
    w = 0.25
    b1 = ax2.bar(x - w, sig_mi, width=w, color="#1f77b4", label=r"Mean $\sigma_{MI}$ (%)")
    b2 = ax2.bar(x, sig_dp, width=w, color="#ff7f0e", label=r"Mean $\sigma_{\Delta P} \times 10$ (Pa)")
    b3 = ax2.bar(x + w, nn_d, width=w, color="#2ca02c", label="Mean NN dist to CFD support")
    for bars in (b1, b2, b3):
        for bar in bars:
            h = bar.get_height()
            ax2.text(bar.get_x() + bar.get_width() / 2, h + 0.05, f"{h:.2f}", ha="center", va="bottom", fontsize=7.3)
    ax2.set_xticks(x)
    ax2.set_xticklabels([f"$\\lambda={l:.1f}$" for l in lams])
    ax2.set_ylabel("Uncertainty / Extrapolation Metric")
    ax2.set_title("(b) Uncertainty & Support-Distance Reduction with $\\lambda$")
    ax2.set_ylim(0, max(sig_mi + sig_dp + nn_d) * 1.18)
    ax2.legend(loc="upper right", frameon=True, facecolor="white", fontsize=7.8)

    fig.tight_layout()
    save_fig(fig, "Fig11_Robust_vs_Conventional_Optimization.png")


def fig12_cfd_verification_50(df_val):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.2, 4.4))

    # Compare Old Thesis ExtraTrees vs New PI-GPR absolute errors across 50 independent CFD cases
    err_mi_et = np.abs(df_val["MI_pred_percent"] - df_val["MI_percent"])
    err_mi_gpr = np.abs(df_val["GPR_PI_MI_mu"] - df_val["MI_percent"])
    err_dp_et = np.abs(df_val["DeltaP_pred_Pa"] - df_val["DeltaP_Pa"])
    err_dp_gpr = np.abs(df_val["GPR_PI_dP_mu"] - df_val["DeltaP_Pa"])

    m_find = df_val["group"] == "TIM_THIET_KE"
    m_pred = df_val["group"] == "DU_DOAN_THIET_KE"

    groups = ["Pareto\n(n=25)", "General\n(n=25)", "Overall\n(n=50)"]
    x = np.arange(len(groups))
    w = 0.34

    mi_et_vals = [err_mi_et[m_find].mean(), err_mi_et[m_pred].mean(), err_mi_et.mean()]
    mi_gpr_vals = [err_mi_gpr[m_find].mean(), err_mi_gpr[m_pred].mean(), err_mi_gpr.mean()]
    b1 = ax1.bar(x - w / 2, mi_et_vals, w, color="#999999", label="Baseline ExtraTrees (Dimensional)")
    b2 = ax1.bar(x + w / 2, mi_gpr_vals, w, color="#1f77b4", label="Proposed PI-GPR (Dimensionless)")
    for bars in (b1, b2):
        for bar in bars:
            h = bar.get_height()
            ax1.text(bar.get_x() + bar.get_width() / 2, h + 0.15, f"{h:.2f}%", ha="center", va="bottom", fontsize=8.0)
    ax1.set_xticks(x)
    ax1.set_xticklabels(groups)
    ax1.set_ylabel("Mean Absolute Error in MI (percentage points)")
    ax1.set_title("(a) 50-Case Independent CFD Verification: MI Error")
    ax1.set_ylim(0, max(mi_et_vals) * 1.22)
    ax1.legend(frameon=True, facecolor="white")

    dp_et_vals = [err_dp_et[m_find].mean(), err_dp_et[m_pred].mean(), err_dp_et.mean()]
    dp_gpr_vals = [err_dp_gpr[m_find].mean(), err_dp_gpr[m_pred].mean(), err_dp_gpr.mean()]
    b3 = ax2.bar(x - w / 2, dp_et_vals, w, color="#999999", label="Baseline ExtraTrees (Dimensional)")
    b4 = ax2.bar(x + w / 2, dp_gpr_vals, w, color="#2ca02c", label="Proposed PI-GPR (Dimensionless)")
    for bars in (b3, b4):
        for bar in bars:
            h = bar.get_height()
            ax2.text(bar.get_x() + bar.get_width() / 2, h + 0.02, f"{h:.3f}", ha="center", va="bottom", fontsize=8.0)
    ax2.set_xticks(x)
    ax2.set_xticklabels(groups)
    ax2.set_ylabel(r"Mean Absolute Error in $\Delta P$ (Pa)")
    ax2.set_title(r"(b) 50-Case Independent CFD Verification: $\Delta P$ Error")
    ax2.set_ylim(0, max(dp_et_vals) * 1.22)
    ax2.legend(frameon=True, facecolor="white")

    fig.tight_layout()
    save_fig(fig, "Fig12_CFD_Verification_50Cases.png")


def fig13_generalization_and_learning_curve(res):
    fig, axes = plt.subplots(1, 3, figsize=(13.2, 4.1))

    # Panel (a): Leave-One-Shape-Out dP RMSE (Raw vs PI-Dimless)
    logo = res["generalization_level5"]["LOGO"]
    shapes = ["RECT", "TRAP", "ROUND", "TRI"]
    x = np.arange(len(shapes))
    w = 0.35
    raw_dp = [logo[s]["Raw_dP"]["RMSE"] for s in shapes]
    pi_dp = [logo[s]["PI_dP"]["RMSE"] for s in shapes]
    b1 = axes[0].bar(x - w / 2, raw_dp, w, color="#999999", label="Raw One-Hot GPR")
    b2 = axes[0].bar(x + w / 2, pi_dp, w, color="#1f77b4", label="PI-Dimless GPR")
    for bars in (b1, b2):
        for bar in bars:
            h = bar.get_height()
            axes[0].text(bar.get_x() + bar.get_width() / 2, h + 0.03, f"{h:.2f}", ha="center", va="bottom", fontsize=7.6)
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(shapes)
    axes[0].set_ylabel(r"Unseen-Shape $\Delta P$ RMSE (Pa)")
    axes[0].set_title("(a) Leave-One-Shape-Out (LOGO)")
    axes[0].set_ylim(0, max(raw_dp) * 1.22)
    axes[0].legend(frameon=True, facecolor="white", fontsize=7.6)

    # Panel (b): OOD Physical Scaling Audit (Cases A, B, C, D)
    ood = res["ood_scaling_audit"]
    lbls = ["A\n(Ref)", "B\n(N=10)", "C\n(Re=10)", "D\n(1.5×ρ,μ)"]
    x2 = np.arange(len(lbls))
    raw_err = [c["dP_raw_rel_err_pct"] for c in ood]
    pi_err = [c["dP_pi_scaled_rel_err_pct"] for c in ood]
    b3 = axes[1].bar(x2 - w / 2, raw_err, w, color="#d62728", alpha=0.82, label="Dimensional Surrogate")
    b4 = axes[1].bar(x2 + w / 2, pi_err, w, color="#2ca02c", label=r"PI-Scaled ($\Delta P^*$)")
    for bars in (b3, b4):
        for bar in bars:
            h = bar.get_height()
            axes[1].text(bar.get_x() + bar.get_width() / 2, h + 1.2, f"{h:.1f}%", ha="center", va="bottom", fontsize=7.4)
    axes[1].set_xticks(x2)
    axes[1].set_xticklabels(lbls)
    axes[1].set_ylabel(r"OOD $\Delta P$ Relative Error (%)")
    axes[1].set_title("(b) OOD Reynolds & Fluid Scaling")
    axes[1].set_ylim(0, max(raw_err) * 1.18)
    axes[1].legend(frameon=True, facecolor="white", fontsize=7.6)

    # Panel (c): RQ4 Sample-Efficiency Learning Curve on fixed 50-case Val
    lc = res["learning_curve_rq4"]
    ns = [r["n_train"] for r in lc]
    mi_m = [r["PI_MI_RMSE_mean"] for r in lc]
    mi_s = [r["PI_MI_RMSE_std"] for r in lc]
    mi_r = [r["Raw_MI_RMSE_mean"] for r in lc]
    axes[2].errorbar(ns, mi_m, yerr=mi_s, fmt="o-", color="#1f77b4", lw=2, capsize=3, label="PI-Dimless GPR (mean ± std)")
    axes[2].plot(ns, mi_r, "s--", color="#999999", lw=1.7, label="Raw Dimensional GPR")
    axes[2].set_xlabel("Training CFD sample size $n$")
    axes[2].set_ylabel("50-Case Independent MI RMSE (%)")
    axes[2].set_title("(c) Sample Efficiency Learning Curve (RQ4)")
    axes[2].legend(loc="upper right", frameon=True, facecolor="white", fontsize=7.6)

    fig.tight_layout()
    save_fig(fig, "Fig13_Generalization_LOGO_OOD_LearningCurve.png")


def main():
    res = json.load(open(RES / "experiment_results.json", encoding="utf-8"))
    df_tr = pd.read_csv(REPO / "SOURCES/ML_EXTRATREES_NSGAII/MICROMIXER_132_MASTER.csv")
    df_tr = df_tr.dropna(subset=["MI_percent", "DeltaP_Pa"])
    df_tr = df_tr[df_tr["case_id"] != "LHS03_036"].reset_index(drop=True)
    df_oof = pd.read_csv(RES / "train131_gpr_oof.csv")
    df_val = pd.read_csv(RES / "val50_gpr_predictions.csv")
    df_grid = pd.read_csv(RES / "uncertainty_map_grid.csv")
    df_par = pd.read_csv(RES / "robust_pareto_fronts.csv")

    copy_cfd_figures()
    fig01_framework()
    fig06_mesh_independence()
    fig07_dataset_distribution(df_tr, df_val)
    fig08_ml_parity(df_oof, df_val, res)
    fig09_uncertainty_map(df_grid, df_tr, df_val, res)
    fig10_pareto_front(df_tr, df_val, df_par)
    fig11_robust_vs_conv(df_par, res)
    fig12_cfd_verification_50(df_val)
    fig13_generalization_and_learning_curve(res)
    print(f"=== ALL 13 FIGURES GENERATED IN {FIGS} ===")


if __name__ == "__main__":
    main()
