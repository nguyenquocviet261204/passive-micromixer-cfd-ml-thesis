"""
Upgrade Fig09_Uncertainty_Map_Calibration.png into a 3-panel publication figure:
  (a) 2D Spatial Uncertainty Map sigma_MI over (h/W, S/W) for TRAP (N = 6)
  (b) Unseen VAL-50 DeltaP Uncertainty Calibration (Spearman rho_s = 0.711, 34x Q4/Q1)
  (c) QA-Stratified MI Diagnosis & Zero-Leakage Studentized Conformal PICP95 Calibration
"""
import os, json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BUNDLE = r"C:\Users\Mr. Viet\.gemini\antigravity\brain\5521f97a-c1d2-46fd-ade2-91a95c9abd16\scratch\paper_bundle"
RES_DIR = os.path.join(BUNDLE, "results")
FIG_DIR = os.path.join(BUNDLE, "figures")

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 9.0,
    "axes.titlesize": 10.0,
    "axes.titleweight": "bold",
    "axes.labelsize": 9.0,
    "xtick.labelsize": 8.2,
    "ytick.labelsize": 8.2,
    "legend.fontsize": 7.8,
    "figure.dpi": 300,
    "savefig.dpi": 300,
    "axes.spines.top": False,
    "axes.spines.right": False,
})

grid = pd.read_csv(os.path.join(RES_DIR, "uncertainty_map_grid.csv"))
val50 = pd.read_csv(os.path.join(RES_DIR, "val50_gpr_predictions.csv"))
tr131 = pd.read_csv(os.path.join(RES_DIR, "train131_gpr_oof.csv"))
g1 = json.load(open(os.path.join(RES_DIR, "group1_upgrades.json"), encoding="utf-8"))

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
         transform=ax2.transAxes, ha="right", va="bottom", fontsize=7.5,
         bbox=dict(boxstyle="round,pad=0.3", facecolor="#f8fafc", edgecolor="#cbd5e1"))
ax2.set_title(r"(b) $\Delta P$ Uncertainty Calibration (VAL-50)", pad=8)

# (c) QA-Stratified & Studentized Conformal PICP95 Audit
cf_mi = g1["conformal_calibration"]["MI"]
cf_dp = g1["conformal_calibration"]["dP"]
qa = g1["qa_stratified_audit"]

cats = ["MI\n(VAL-50\nAll)", "MI\n(VAL-18\nQA-Pass)", "MI\n(VAL-32\nFlagged)", "ΔP\n(VAL-50\nAll)"]
native_95 = [
    cf_mi["native_val50"]["PICP_95"],
    qa["val_qa_pass_n18"]["MI"]["PICP_95"],
    qa["val_qa_flagged_n32"]["MI"]["PICP_95"],
    cf_dp["native_val50"]["PICP_95"],
]
# Compute flagged conformal PICP95 directly from counts: all50=88% (44/50), pass18=100% (18/18) -> flagged32 = 26/32 = 81.25%
flagged_conf_95 = (cf_mi["studentized_conformal_val50"]["PICP_95"] * 50.0 - cf_mi["studentized_conformal_val18_qapass"]["PICP_95"] * 18.0) / 32.0
conf_95 = [
    cf_mi["studentized_conformal_val50"]["PICP_95"],
    cf_mi["studentized_conformal_val18_qapass"]["PICP_95"],
    flagged_conf_95,
    cf_dp["studentized_conformal_val50"]["PICP_95"],
]

x = np.arange(len(cats))
w = 0.34
b1 = ax3.bar(x - w/2, native_95, width=w, color="#94a3b8", edgecolor="white", label=r"Native GPR ($\pm 1.96\sigma$)")
b2 = ax3.bar(x + w/2, conf_95, width=w, color="#0f766e", edgecolor="white", label="Studentized Conformal GPR")
ax3.axhline(95.0, color="#dc2626", ls="--", lw=1.3, label="Nominal 95% target")
for bars in (b1, b2):
    for bar in bars:
        h = bar.get_height()
        ax3.text(bar.get_x() + bar.get_width()/2, h + 1.5, f"{h:.0f}%",
                 ha="center", va="bottom", fontsize=7.4, fontweight="bold")
ax3.set_xticks(x)
ax3.set_xticklabels(cats, fontsize=7.9)
ax3.set_ylabel("Empirical 95% Coverage — PICP$_{95}$ (%)")
ax3.set_ylim(0, 118)
ax3.grid(axis="y", ls="--", alpha=0.3)
ax3.legend(loc="lower right", frameon=True, facecolor="white", fontsize=7.3)
ax3.text(0.02, 0.97,
         "QA-Pass (n=18): MI RMSE = 0.58%, $\\rho_s=0.501$\nQA-Flagged (n=32): MI RMSE = 5.48%",
         transform=ax3.transAxes, ha="left", va="top", fontsize=7.3,
         bbox=dict(boxstyle="round,pad=0.25", facecolor="#f0fdfa", edgecolor="#99f6e4"))
ax3.set_title("(c) QA-Stratified & Conformal Calibration", pad=8)

fig.tight_layout()
out = os.path.join(FIG_DIR, "Fig09_Uncertainty_Map_Calibration.png")
fig.savefig(out, dpi=300, bbox_inches="tight", facecolor="white")
plt.close(fig)
print(f"Saved Fig09 ({os.path.getsize(out)//1024} KB)")
