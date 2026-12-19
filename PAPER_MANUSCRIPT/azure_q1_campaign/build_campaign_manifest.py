"""
Generate the exact 72-case Q1 Azure CFD Campaign manifest (campaign_manifest.csv):
  - Batch 1: GCI_NUMDIFF (6 cases)  — 4-level Roache GCI (Coarse/Med/Fine/UltraFine) + D=0 audit
  - Batch 2: VAL32_CONVERGE (32 cases) — Re-converge all 32 non-stationary VAL-50 cases to Linf < 1e-5
  - Batch 3: HF_FINE_18 (18 cases)  — 12 paired stratified LF/HF + 6 Table-5 Pareto designs at Fine (~1.5M)
  - Batch 4: OOD_MULTI_RE_D (16 cases) — Multi-Re (1, 5, 10, 20), multi-mu, multi-D across baffle shapes
"""
import os, json
import numpy as np
import pandas as pd

REPO_SRC = r"C:\Users\Mr. Viet\.gemini\antigravity\brain\5521f97a-c1d2-46fd-ade2-91a95c9abd16\scratch\paper_check_repo\SOURCES"
RES_DIR  = r"C:\Users\Mr. Viet\.gemini\antigravity\brain\5521f97a-c1d2-46fd-ade2-91a95c9abd16\scratch\paper_bundle\results"
OUT_DIR  = r"C:\Users\Mr. Viet\.gemini\antigravity\brain\5521f97a-c1d2-46fd-ade2-91a95c9abd16\scratch\paper_bundle\azure_q1_campaign"
os.makedirs(OUT_DIR, exist_ok=True)

df131 = pd.read_csv(os.path.join(REPO_SRC, "ML_EXTRATREES_NSGAII", "MICROMIXER_132_MASTER.csv"))
df131 = df131[df131["MI_percent"].notna() & df131["DeltaP_Pa"].notna()].copy().reset_index(drop=True)
df50  = pd.read_csv(os.path.join(REPO_SRC, "KIEM_CHUNG_50_CA_DOC_LAP", "TONG_HOP_SAI_SO_V2.csv"))
exp   = json.load(open(os.path.join(RES_DIR, "experiment_results.json"), encoding="utf-8"))
ro    = exp["robust_optimization_rq3"]

rows = []

def add_row(case_id, batch, mesh_level, shape, N, h, t, S,
            Re=3.34, nu=1e-6, rho=1000.0, D=1e-9, max_iters=4000,
            paired_lf="", notes=""):
    # Strict geometric feasibility check (exact match to mesh_inputs.py)
    N = int(N)
    h, t, S = float(h), float(t), float(S)
    assert shape in ("RECT", "TRAP", "ROUND", "TRI"), f"Bad shape {shape}"
    assert 2 <= N <= 8, f"Bad N {N}"
    assert 0 < h <= 0.4875, f"Bad h {h}"
    assert S - t >= 0.025, f"Clear gap failed for {case_id}: S={S}, t={t}"
    last_edge = 15.5 + (N - 1) * S + t / 2.0
    assert last_edge <= 49.5, f"Outlet margin failed for {case_id}: last_edge={last_edge}"
    rows.append({
        "case_id": case_id,
        "batch": batch,
        "mesh_level": mesh_level,
        "shape": shape,
        "N_baffles": N,
        "h_mm": round(h, 6),
        "t_mm": round(t, 6),
        "S_mm": round(S, 6),
        "Re": round(float(Re), 4),
        "nu_m2_s": nu,
        "rho_kg_m3": rho,
        "D_m2_s": D,
        "max_scalar_iters": int(max_iters),
        "paired_lf_case_id": paired_lf,
        "notes": notes,
    })

# =====================================================================
# BATCH 1: GCI_NUMDIFF (6 cases on exact DOE_TRAP_N5_01 reference case)
# =====================================================================
ref_args = ("TRAP", 5, 0.280, 0.500, 3.000)
add_row("GCI_COARSE_D1e9",    "GCI_NUMDIFF", "COARSE",    *ref_args, D=1e-9, max_iters=4000, paired_lf="DOE_TRAP_N5_01", notes="4-level GCI Coarse (~370k)")
add_row("GCI_MEDIUM_D1e9",    "GCI_NUMDIFF", "MEDIUM",    *ref_args, D=1e-9, max_iters=4000, paired_lf="DOE_TRAP_N5_01", notes="4-level GCI Medium (~746k, strictly converged)")
add_row("GCI_FINE_D1e9",      "GCI_NUMDIFF", "FINE",      *ref_args, D=1e-9, max_iters=5000, paired_lf="DOE_TRAP_N5_01", notes="4-level GCI Fine (~1.52M, strictly converged)")
add_row("GCI_ULTRAFINE_D1e9", "GCI_NUMDIFF", "ULTRAFINE", *ref_args, D=1e-9, max_iters=5000, paired_lf="DOE_TRAP_N5_01", notes="4-level GCI UltraFine (~3.07M, strictly converged)")
add_row("GCI_MEDIUM_D0",      "GCI_NUMDIFF", "MEDIUM",    *ref_args, D=0.0,  max_iters=4000, paired_lf="DOE_TRAP_N5_01", notes="Zero physical diffusivity numerical-diffusion audit (Medium)")
add_row("GCI_FINE_D0",        "GCI_NUMDIFF", "FINE",      *ref_args, D=0.0,  max_iters=5000, paired_lf="DOE_TRAP_N5_01", notes="Zero physical diffusivity numerical-diffusion audit (Fine)")

# =====================================================================
# BATCH 2: VAL32_CONVERGE (Exact 32 non-stationary VAL-50 cases)
# =====================================================================
fail32 = df50[df50["stationarity_ok"].astype(str).str.lower() != "true"].copy().reset_index(drop=True)
assert len(fail32) == 32, f"Expected 32 non-stationary val cases, got {len(fail32)}"
for _, r in fail32.iterrows():
    add_row(
        case_id=f"CONV_{r['case_id']}",
        batch="VAL32_CONVERGE",
        mesh_level="MEDIUM",
        shape=r["shape"],
        N=int(r["N_baffles"]),
        h=float(r["h_mm"]),
        t=float(r["t_mm"]),
        S=float(r["S_mm"]),
        Re=3.34,
        D=1e-9,
        max_iters=5000,
        paired_lf=r["case_id"],
        notes=f"Re-converge VAL50 ({r['group']}); prior Linf={r['stationarity_max_Linf']:.3e}",
    )

# =====================================================================
# BATCH 3: HF_FINE_18 (12 paired stratified LF/HF + 6 Table-5 Pareto Fine)
# =====================================================================
# Pick 3 stratified designs per shape (low / mid / high MI quantiles) from df131
for sh in ["RECT", "TRAP", "ROUND", "TRI"]:
    sub = df131[df131["shape"] == sh].sort_values("MI_percent").reset_index(drop=True)
    idxs = [int(0.15 * (len(sub) - 1)), int(0.50 * (len(sub) - 1)), int(0.88 * (len(sub) - 1))]
    labels = ["LOW", "MID", "HIGH"]
    for idx, lvl in zip(idxs, labels):
        r = sub.iloc[idx]
        add_row(
            case_id=f"HF_{sh}_{lvl}_{r['case_id']}",
            batch="HF_FINE_18",
            mesh_level="FINE",
            shape=sh,
            N=int(r["N_baffles"]),
            h=float(r["h_mm"]),
            t=float(r["t_mm"]),
            S=float(r["S_mm"]),
            Re=3.34,
            D=1e-9,
            max_iters=5000,
            paired_lf=r["case_id"],
            notes=f"Paired LF->HF Co-Kriging ({sh} {lvl}, LF MI={r['MI_percent']:.2f}%, LF dP={r['DeltaP_Pa']:.2f} Pa)",
        )

# 6 Table-5 Pareto designs verified directly on Fine mesh (~1.52M cells)
pareto_targets = [
    ("HF_PARETO_CONV_MAXMI",   ro["lambda_0.0"]["max_MI_design"], "Table 5 Conv Max-MI (lambda=0)"),
    ("HF_PARETO_CONV_KNEE",    ro["lambda_0.0"]["knee_design"],   "Table 5 Conv Knee (lambda=0)"),
    ("HF_PARETO_CONV_MINDP",   ro["lambda_0.0"]["min_dP_design"], "Table 5 Conv Min-dP (lambda=0)"),
    ("HF_PARETO_ROB_KNEE_L1",  ro["lambda_1.0"]["knee_design"],   "Table 5 Robust Knee (lambda=1)"),
    ("HF_PARETO_CONS_KNEE_L2", ro["lambda_2.0"]["knee_design"],   "Table 5 Conservative Knee (lambda=2)"),
    ("HF_PARETO_ROB_MAXMI_L2", ro["lambda_2.0"]["max_MI_design"], "Table 5 Robust Max-MI (lambda=2)"),
]
for cid, rec, note in pareto_targets:
    add_row(
        case_id=cid,
        batch="HF_FINE_18",
        mesh_level="FINE",
        shape=rec["shape"],
        N=int(rec["N_baffles"]),
        h=float(rec["h_mm"]),
        t=float(rec["t_mm"]),
        S=float(rec["S_mm"]),
        Re=3.34,
        D=1e-9,
        max_iters=5000,
        paired_lf="PARETO_TABLE5",
        notes=f"{note} (pred MI={rec['MI_mu']:.2f}%, dP={rec['dP_mu']:.3f} Pa)",
    )

# =====================================================================
# BATCH 4: OOD_MULTI_RE_D (16 cases: Multi-Re x 3 shapes + Multi-mu + Multi-D)
# =====================================================================
for sh in ["TRAP", "ROUND", "RECT"]:
    for re_val in [1.0, 5.0, 10.0, 20.0]:
        re_tag = str(re_val).replace(".", "p")
        add_row(
            case_id=f"OOD_{sh}_Re{re_tag}",
            batch="OOD_MULTI_RE_D",
            mesh_level="MEDIUM",
            shape=sh,
            N=5, h=0.350, t=0.500, S=3.000,
            Re=re_val, nu=1e-6, rho=1000.0, D=1e-9,
            max_iters=4500,
            notes=f"Multi-Re OOD ({sh}, Re={re_val}, viscous-to-inertial transition)",
        )

# 2 Multi-viscosity cases at fixed Re=3.34 (nu = 0.5e-6 and 2.0e-6 m^2/s)
add_row("OOD_TRAP_nu0p5x", "OOD_MULTI_RE_D", "MEDIUM", "TRAP", 5, 0.350, 0.500, 3.000,
        Re=3.34, nu=0.5e-6, rho=1000.0, D=1e-9, max_iters=4500, notes="Multi-viscosity OOD: 0.5x nu at fixed Re=3.34")
add_row("OOD_TRI_nu2p0x",  "OOD_MULTI_RE_D", "MEDIUM", "TRI",  5, 0.350, 0.500, 3.000,
        Re=3.34, nu=2.0e-6, rho=1000.0, D=1e-9, max_iters=4500, notes="Multi-viscosity OOD: 2.0x nu at fixed Re=3.34")

# 2 Multi-diffusivity (Pe) cases at fixed Re=3.34 (D = 1e-10 and 1e-8 m^2/s)
add_row("OOD_TRAP_D1e10",  "OOD_MULTI_RE_D", "MEDIUM", "TRAP", 5, 0.350, 0.500, 3.000,
        Re=3.34, nu=1e-6, rho=1000.0, D=1e-10, max_iters=5000, notes="Multi-Pe OOD: D=1e-10 (Sc=10000, Pe=33400)")
add_row("OOD_TRAP_D1e8",   "OOD_MULTI_RE_D", "MEDIUM", "TRAP", 5, 0.350, 0.500, 3.000,
        Re=3.34, nu=1e-6, rho=1000.0, D=1e-8,  max_iters=4000, notes="Multi-Pe OOD: D=1e-8 (Sc=100, Pe=334)")

df_man = pd.DataFrame(rows)
assert df_man["case_id"].nunique() == len(df_man), "Duplicate case_id!"
out_csv = os.path.join(OUT_DIR, "campaign_manifest.csv")
df_man.to_csv(out_csv, index=False)
print(f"GENERATED {out_csv}: TOTAL={len(df_man)} cases")
print(df_man.groupby(["batch", "mesh_level"]).size().to_string())
