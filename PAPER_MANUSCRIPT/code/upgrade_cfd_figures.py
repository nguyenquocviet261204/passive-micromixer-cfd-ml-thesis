"""
Upgrade CFD & Flow-Physics Figures (Fig02-Fig06 + new Fig14) using the clean
high-resolution white-background ParaView / OpenFOAM renders from the thesis
(DATN_IN.docx and datn_6.docx), ensuring 100% English publication typography.
"""
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from matplotlib.gridspec import GridSpec
from PIL import Image, ImageDraw, ImageFont

AUDIT_DIR = r"C:\Users\Mr. Viet\.gemini\antigravity\brain\5521f97a-c1d2-46fd-ade2-91a95c9abd16\scratch\thesis_figs_audit"
FIG_DIR = r"C:\Users\Mr. Viet\.gemini\antigravity\brain\5521f97a-c1d2-46fd-ade2-91a95c9abd16\scratch\paper_bundle\figures"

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
})


def crop_white(img, pad=10, thresh=248):
    arr = np.array(img.convert("RGB"))
    mask = (arr < thresh).any(axis=2)
    ys, xs = np.where(mask)
    if len(xs) == 0:
        return img
    y0 = max(0, int(ys.min()) - pad)
    y1 = min(arr.shape[0], int(ys.max()) + pad + 1)
    x0 = max(0, int(xs.min()) - pad)
    x1 = min(arr.shape[1], int(xs.max()) + pad + 1)
    return img.crop((x0, y0, x1, y1))


def load_img(name):
    return Image.open(os.path.join(AUDIT_DIR, name)).convert("RGB")


def save_fig(fig, name):
    out = os.path.join(FIG_DIR, name)
    fig.savefig(out, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"Saved {name} ({os.path.getsize(out)//1024} KB)")


# =====================================================================
# FIG 02: Parametric Geometry, Boundary Conditions & 4 Baffle Families
# =====================================================================
def build_fig02():
    fig = plt.figure(figsize=(11.2, 6.2))
    gs = GridSpec(2, 2, figure=fig, height_ratios=[1.05, 1.0], width_ratios=[0.92, 1.28],
                  hspace=0.34, wspace=0.18)

    # (a) Top full-width: Schematic of 50 mm staggered channel + BCs
    ax_a = fig.add_subplot(gs[0, :])
    ax_a.set_xlim(-6.5, 56.5)
    ax_a.set_ylim(-0.75, 2.05)
    ax_a.axis("off")

    # Channel body (two halves: top blue C=0, bottom red C=1, transitioning to mixed purple)
    # Draw crisp channel outline
    ch_x0, ch_x1 = 0.0, 50.0
    ch_y0, ch_y1 = 0.0, 1.0
    ax_a.add_patch(patches.Rectangle((ch_x0, 0.5), 14.5, 0.5, facecolor="#dbeafe", edgecolor="none"))
    ax_a.add_patch(patches.Rectangle((ch_x0, 0.0), 14.5, 0.5, facecolor="#fee2e2", edgecolor="none"))
    ax_a.add_patch(patches.Rectangle((14.5, 0.0), 35.5, 1.0, facecolor="#f1f5f9", edgecolor="none"))

    # Staggered trapezoidal baffles (illustrative N=5 staggered)
    baffle_xs = [15.5, 20.5, 25.5, 30.5, 35.5]
    bw_base, bw_top, bh = 1.1, 0.44, 0.42
    for idx, xc in enumerate(baffle_xs):
        if idx % 2 == 0:  # bottom wall
            pts = [(xc - bw_base/2, 0.0), (xc - bw_top/2, bh),
                   (xc + bw_top/2, bh), (xc + bw_base/2, 0.0)]
        else:  # top wall
            pts = [(xc - bw_base/2, 1.0), (xc - bw_top/2, 1.0 - bh),
                   (xc + bw_top/2, 1.0 - bh), (xc + bw_base/2, 1.0)]
        ax_a.add_patch(patches.Polygon(pts, closed=True, facecolor="#475569", edgecolor="#0f172a", lw=1.1, zorder=4))

    # Channel outer walls (top & bottom thick)
    ax_a.plot([ch_x0, ch_x1], [ch_y0, ch_y0], color="#0f172a", lw=1.8, zorder=5)
    ax_a.plot([ch_x0, ch_x1], [ch_y1, ch_y1], color="#0f172a", lw=1.8, zorder=5)
    ax_a.plot([ch_x0, ch_x0], [ch_y0, ch_y1], color="#334155", lw=1.2, ls="--", zorder=5)
    ax_a.plot([ch_x1, ch_x1], [ch_y0, ch_y1], color="#334155", lw=1.2, ls="--", zorder=5)

    # Inlet arrows
    ax_a.annotate("", xy=(0.0, 0.75), xytext=(-3.2, 0.75),
                  arrowprops=dict(arrowstyle="->,head_width=0.28,head_length=0.35", lw=1.6, color="#1d4ed8"))
    ax_a.text(-3.5, 0.78, "Inlet B\n$C = 0$", ha="right", va="center", fontsize=8.8, fontweight="bold", color="#1d4ed8")
    ax_a.annotate("", xy=(0.0, 0.25), xytext=(-3.2, 0.25),
                  arrowprops=dict(arrowstyle="->,head_width=0.28,head_length=0.35", lw=1.6, color="#b91c1c"))
    ax_a.text(-3.5, 0.22, "Inlet A\n$C = 1$", ha="right", va="center", fontsize=8.8, fontweight="bold", color="#b91c1c")
    ax_a.text(-2.2, -0.22, "Uniform $U_{in}$\n($Re = 3.34$)", ha="center", va="top", fontsize=7.8, color="#334155")

    # Outlet arrow
    ax_a.annotate("", xy=(53.8, 0.5), xytext=(50.1, 0.5),
                  arrowprops=dict(arrowstyle="->,head_width=0.28,head_length=0.35", lw=1.6, color="#0f172a"))
    ax_a.text(54.1, 0.5, "Outlet\n$p = 0$\n$\\partial C/\\partial n = 0$", ha="left", va="center", fontsize=8.4, fontweight="bold", color="#0f172a")

    # No-slip wall callout (placed cleanly above right half, away from Spacing S)
    ax_a.annotate("No-slip, impermeable walls ($\\mathbf{u}=\\mathbf{0},\\ \\partial C/\\partial n=0$)",
                  xy=(34.0, 1.0), xytext=(36.0, 1.48), ha="center", fontsize=8.3, color="#1e293b",
                  arrowprops=dict(arrowstyle="->", lw=1.0, color="#475569"))

    # Staggered spacing S dimension
    ax_a.plot([15.5, 15.5], [1.02, 1.38], color="#0f766e", lw=0.9, ls=":")
    ax_a.plot([20.5, 20.5], [1.02, 1.38], color="#0f766e", lw=0.9, ls=":")
    ax_a.annotate("", xy=(20.5, 1.28), xytext=(15.5, 1.28),
                  arrowprops=dict(arrowstyle="<->", lw=1.1, color="#0f766e"))
    ax_a.text(18.0, 1.40, "Spacing $S$", ha="center", va="bottom", fontsize=8.5, fontweight="bold", color="#0f766e")

    # First baffle x1 and total length L
    ax_a.annotate("", xy=(15.5, -0.28), xytext=(0.0, -0.28),
                  arrowprops=dict(arrowstyle="<->", lw=1.0, color="#475569"))
    ax_a.text(7.75, -0.34, "$x_1 = 15.5$ mm", ha="center", va="top", fontsize=8.0, color="#334155")

    ax_a.annotate("", xy=(50.0, -0.58), xytext=(0.0, -0.58),
                  arrowprops=dict(arrowstyle="<->", lw=1.1, color="#0f172a"))
    ax_a.text(25.0, -0.62, "Channel length $L = 50.0$ mm (depth $H = 0.5$ mm, width $W = 1.0$ mm, $N \\in [2,8]$ staggered baffles)",
              ha="center", va="top", fontsize=8.4, fontweight="bold", color="#0f172a")

    # Width W arrow
    ax_a.annotate("", xy=(47.5, 1.0), xytext=(47.5, 0.0),
                  arrowprops=dict(arrowstyle="<->", lw=1.0, color="#0f172a"))
    ax_a.text(46.8, 0.5, "$W = 1$ mm", ha="right", va="center", fontsize=8.0, fontweight="bold", color="#0f172a")

    ax_a.set_title("(a) Computational Domain, Staggered Baffle Layout, and Boundary Conditions (Not to Scale)",
                   loc="left", pad=4)

    # (b) Bottom-left: Real OpenFOAM/ParaView Inlet Cross-Section (from IN_H2.1)
    ax_b = fig.add_subplot(gs[1, 0])
    im_cs = load_img("IN_H2.1_channel_crosssection.png")
    # Crop just the colored inlet cross-section rectangle (blue/red split)
    # Inspecting IN_H2.1: colored rectangle is roughly x=190..1460, y=145..765
    arr_cs = np.array(im_cs)
    # Find strongly saturated blue or red pixels (exclude left axis tripod x<195 and right colorbar x>1490)
    sat = (arr_cs.max(axis=2) - arr_cs.min(axis=2)) > 80
    sat[:, :195] = False
    sat[:, 1490:] = False
    ys, xs = np.where(sat)
    crop_cs = im_cs.crop((int(xs.min()), int(ys.min()), int(xs.max())+1, int(ys.max())+1))

    ax_b.imshow(crop_cs, extent=[0.0, 1.0, 0.0, 0.5], aspect="equal")
    ax_b.set_xlim(-0.18, 1.18)
    ax_b.set_ylim(-0.16, 0.64)
    ax_b.axis("off")

    # Crisp frame around cross-section
    ax_b.add_patch(patches.Rectangle((0, 0), 1.0, 0.5, fill=False, edgecolor="#0f172a", lw=1.4))
    # Dimension annotations
    ax_b.annotate("", xy=(1.0, 0.55), xytext=(0.0, 0.55), arrowprops=dict(arrowstyle="<->", lw=1.1, color="#0f172a"))
    ax_b.text(0.5, 0.57, "$W = 1.0$ mm", ha="center", va="bottom", fontsize=8.8, fontweight="bold")
    ax_b.annotate("", xy=(-0.05, 0.5), xytext=(-0.05, 0.0), arrowprops=dict(arrowstyle="<->", lw=1.1, color="#0f172a"))
    ax_b.text(-0.08, 0.25, "$H = 0.5$ mm", ha="right", va="center", fontsize=8.6, fontweight="bold", rotation=90)
    ax_b.text(0.25, 0.25, "Inlet B\n$C = 0$", ha="center", va="center", color="white", fontsize=9.2, fontweight="bold")
    ax_b.text(0.75, 0.25, "Inlet A\n$C = 1$", ha="center", va="center", color="white", fontsize=9.2, fontweight="bold")
    ax_b.text(0.5, -0.06, "Hydraulic diameter $D_h = \\frac{2WH}{W+H} = 0.667$ mm",
              ha="center", va="top", fontsize=8.5, color="#1e293b")
    ax_b.set_title("(b) Split-Inlet Cross-Section ($x = 0$)", loc="left", pad=4)

    # (c) Bottom-right: Four Baffle Cross-Sectional Families with exact alpha_area
    ax_c = fig.add_subplot(gs[1, 1])
    ax_c.set_xlim(-0.3, 9.5)
    ax_c.set_ylim(-0.48, 1.48)
    ax_c.axis("off")

    shapes_spec = [
        ("RECT", 0.0, "#1f77b4", r"$\alpha_{\mathrm{area}} = 1.000$"),
        ("TRAP", 2.35, "#ff7f0e", r"$\alpha_{\mathrm{area}} = 0.625$"),
        ("ROUND", 4.70, "#2ca02c", r"$\alpha_{\mathrm{area}} = 0.500$"),
        ("TRI", 7.05, "#d62728", r"$\alpha_{\mathrm{area}} = 0.500$"),
    ]
    w_b, h_b = 1.6, 0.85
    for name, x0, col, alpha_txt in shapes_spec:
        # Base wall line
        ax_c.plot([x0 - 0.18, x0 + w_b + 0.18], [0, 0], color="#334155", lw=1.6)
        if name == "RECT":
            pts = [(x0, 0), (x0, h_b), (x0 + w_b, h_b), (x0 + w_b, 0)]
            ax_c.add_patch(patches.Polygon(pts, closed=True, facecolor=col, alpha=0.25, edgecolor=col, lw=2.0))
        elif name == "TRAP":
            top_w = 0.25 * w_b
            dx = (w_b - top_w) / 2
            pts = [(x0, 0), (x0 + dx, h_b), (x0 + w_b - dx, h_b), (x0 + w_b, 0)]
            ax_c.add_patch(patches.Polygon(pts, closed=True, facecolor=col, alpha=0.25, edgecolor=col, lw=2.0))
        elif name == "ROUND":
            xs_r = np.linspace(0, w_b, 120)
            ys_r = h_b * np.sin(np.pi * xs_r / w_b) ** 2
            pts = list(zip(x0 + xs_r, ys_r)) + [(x0 + w_b, 0), (x0, 0)]
            ax_c.add_patch(patches.Polygon(pts, closed=True, facecolor=col, alpha=0.25, edgecolor=col, lw=2.0))
        elif name == "TRI":
            pts = [(x0, 0), (x0 + w_b/2, h_b), (x0 + w_b, 0)]
            ax_c.add_patch(patches.Polygon(pts, closed=True, facecolor=col, alpha=0.25, edgecolor=col, lw=2.0))

        ax_c.text(x0 + w_b/2, h_b + 0.16, name, ha="center", va="bottom",
                  fontsize=9.5, fontweight="bold", color=col)
        ax_c.text(x0 + w_b/2, -0.22, alpha_txt, ha="center", va="top", fontsize=8.4, color="#1e293b")

    # Dimension arrows on RECT
    ax_c.annotate("", xy=(-0.18, h_b), xytext=(-0.18, 0.0), arrowprops=dict(arrowstyle="<->", lw=1.0, color="#0f172a"))
    ax_c.text(-0.24, h_b/2, "$h$", ha="right", va="center", fontsize=9.0, fontweight="bold")
    ax_c.annotate("", xy=(w_b, -0.09), xytext=(0.0, -0.09), arrowprops=dict(arrowstyle="<->", lw=1.0, color="#0f172a"))
    ax_c.text(w_b/2, -0.12, "$t$", ha="center", va="top", fontsize=9.0, fontweight="bold")
    ax_c.text(4.6, 1.32, "$h \\in [0.20, 0.45]$ mm,   $t \\in [0.30, 1.50]$ mm,   $S \\in [1.10, 5.40]$ mm",
              ha="center", va="center", fontsize=8.4, color="#334155",
              bbox=dict(boxstyle="round,pad=0.25", facecolor="#f8fafc", edgecolor="#cbd5e1", lw=0.8))
    ax_c.set_title("(c) Four Parameterized Baffle Cross-Sectional Families", loc="left", pad=4)

    save_fig(fig, "Fig02_Micromixer_Geometry.png")


# =====================================================================
# FIG 03: Body-Fitted Structured Hexahedral Computational Mesh
# =====================================================================
def build_fig03():
    im_glob = crop_white(load_img("IN_H3.5_global_mesh.png"), pad=8)
    im_loc_full = load_img("IN_H3.4_local_mesh.png")
    # Exact mesh interior box verified earlier: x=159..910, y=99..850
    im_loc = im_loc_full.crop((159, 99, 911, 851))

    fig = plt.figure(figsize=(11.4, 4.4))
    gs = GridSpec(1, 2, figure=fig, width_ratios=[1.35, 1.0], wspace=0.30)

    ax1 = fig.add_subplot(gs[0, 0])
    ax1.imshow(im_glob)
    ax1.set_xticks([])
    ax1.set_yticks([])
    for sp in ax1.spines.values():
        sp.set_visible(True)
        sp.set_edgecolor("#94a3b8")
        sp.set_linewidth(0.8)
    ax1.set_xlabel("Streamwise direction $x$ (staggered baffle section)", fontsize=9.0)
    ax1.set_title("(a) Global Hexahedral Mesh (Staggered Baffles)", loc="left", pad=7)

    ax2 = fig.add_subplot(gs[0, 1])
    ax2.imshow(im_loc, extent=[15.0, 16.0, 0.0, 1.0], aspect="auto")
    ax2.set_xlabel("Streamwise coordinate $x$ (mm)")
    ax2.set_ylabel("Transverse coordinate $y$ (mm)")
    ax2.set_xticks([15.0, 15.2, 15.4, 15.6, 15.8, 16.0])
    ax2.set_yticks([0.0, 0.2, 0.4, 0.6, 0.8, 1.0])
    for sp in ax2.spines.values():
        sp.set_visible(True)
        sp.set_edgecolor("#334155")
        sp.set_linewidth(0.8)
    ax2.set_title("(b) Local Body-Fitted Mesh Around a Trapezoidal Baffle", loc="left", pad=7)

    save_fig(fig, "Fig03_Computational_Mesh.png")


# =====================================================================
# FIG 04: 3D Streamlines & Staggered vs. Symmetric Flow Physics
# =====================================================================
def build_fig04():
    im_trap = crop_white(load_img("IN_H3.9b_streamlines_trap.jpg"), pad=10)
    im_stag = crop_white(load_img("IN_H4.7a_staggered_vs_sym.jpg"), pad=10)
    im_sym = crop_white(load_img("IN_H4.7b_staggered_vs_sym.jpg"), pad=10)

    fig = plt.figure(figsize=(11.6, 6.4))
    gs = GridSpec(2, 2, figure=fig, height_ratios=[1.08, 1.0], hspace=0.24, wspace=0.14)

    ax_top = fig.add_subplot(gs[0, :])
    ax_top.imshow(im_trap)
    ax_top.set_xticks([])
    ax_top.set_yticks([])
    for sp in ax_top.spines.values():
        sp.set_visible(True)
        sp.set_edgecolor("#cbd5e1")
        sp.set_linewidth(0.8)
    ax_top.set_title("(a) 3D Velocity-Colored Streamlines Around a Trapezoidal Baffle ($Re = 3.34$)", loc="left", pad=6, fontsize=10.2)

    ax_b = fig.add_subplot(gs[1, 0])
    ax_b.imshow(im_stag)
    ax_b.set_xticks([])
    ax_b.set_yticks([])
    for sp in ax_b.spines.values():
        sp.set_visible(True)
        sp.set_edgecolor("#cbd5e1")
        sp.set_linewidth(0.8)
    ax_b.set_title("(b) Staggered ($MI = 20.78\\%,\\ \\Delta P = 18.03$ Pa)", loc="left", pad=6, fontsize=9.8)

    ax_c = fig.add_subplot(gs[1, 1])
    ax_c.imshow(im_sym)
    ax_c.set_xticks([])
    ax_c.set_yticks([])
    for sp in ax_c.spines.values():
        sp.set_visible(True)
        sp.set_edgecolor("#cbd5e1")
        sp.set_linewidth(0.8)
    ax_c.set_title("(c) Symmetric ($MI = 20.54\\%,\\ \\Delta P = 18.59$ Pa)", loc="left", pad=6, fontsize=9.8)

    save_fig(fig, "Fig04_Velocity_Field.png")


# =====================================================================
# FIG 05: Side-by-Side 4-Shape Midplane Concentration Field (RECT/TRI/ROUND/TRAP)
# =====================================================================
def build_fig05():
    im = load_img("IN_H4.3_conc_4shapes.png")
    arr = np.array(im)
    # Surgically mask ONLY the 4 Vietnamese subplot titles and the Vietnamese colorbar title
    # Verified strip y ranges: 182..492, 700..1010, 1218..1528, 1736..2045; strip x: 487..2599
    # Colorbar label is in x=3172..3280
    arr[95:176, 460:1500] = 255
    arr[610:694, 460:1500] = 255
    arr[1130:1212, 460:1500] = 255
    arr[1650:1730, 460:1500] = 255
    arr[:, 3172:] = 255

    # Crop outer whitespace cleanly while keeping y-axes, x-axis, and colorbar ticks
    clean_im = Image.fromarray(arr)
    # Render via matplotlib so crisp vector English titles & colorbar label are drawn
    fig, ax = plt.subplots(figsize=(10.5, 7.0))
    ax.imshow(clean_im)
    ax.axis("off")

    titles = [
        (487, 162, "(a) Rectangular Baffles (RECT)"),
        (487, 680, "(b) Triangular Baffles (TRI)"),
        (487, 1198, "(c) Rounded-Triangular Baffles (ROUND)"),
        (487, 1716, "(d) Trapezoidal Baffles (TRAP)"),
    ]
    for tx, ty, txt in titles:
        ax.text(tx, ty, txt, fontsize=10.5, fontweight="bold", color="#0f172a", va="bottom", ha="left")

    # English colorbar title
    ax.text(3225, 1113, "Normalized Concentration $C$", fontsize=10.5, fontweight="bold",
            color="#0f172a", rotation=90, va="center", ha="center")

    # Tight view box around active content
    ax.set_xlim(290, 3295)
    ax.set_ylim(2205, 85)

    save_fig(fig, "Fig05_Concentration_Field.png")


# =====================================================================
# FIG 06: 3-Panel Numerical Verification (Poiseuille dP, Velocity Profile, Baffled Mesh)
# =====================================================================
def build_fig06():
    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(13.2, 4.1))

    # (a) Level 3: Straight-channel Hagen-Poiseuille dP & velocity L2 error
    levels = ["Coarse\n(32.8k)", "Medium\n(110.6k)", "Fine\n(373.2k)"]
    x = np.arange(len(levels))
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
    ax1.set_xticklabels(levels)
    ax1.set_ylabel("Error vs. Analytical Poiseuille (%)")
    ax1.set_ylim(0, 4.65)
    ax1.grid(axis="y", ls="--", alpha=0.35)
    ax1.legend(loc="upper right", frameon=True, facecolor="white")
    ax1.text(0.03, 0.93, r"Analytical $\Delta P = 17.527$ Pa", transform=ax1.transAxes,
             fontsize=7.8, color="#334155", va="top")
    ax1.set_title("(a) Level 3: Poiseuille Convergence", pad=8)

    # (b) Level 3: Real OpenFOAM velocity profile at x = 25 mm (cleanly relabeled from IN_H3.16)
    im16 = load_img("IN_H3.16_poiseuille_vel.png")
    arr16 = np.array(im16)
    # Crop exact plot interior (187..1726, 82..970)
    interior = arr16[82:970, 187:1726].copy()
    # Mask the Vietnamese legend box inside interior:
    # Original y=763..955 -> relative y = 763-82=681 to 955-82=873; original x=700..1240 -> rel x=513..1053
    # Fill cleanly with white so Matplotlib renders an exact crisp English legend in the same space
    interior[676:875, 490:1080] = 255
    ax2.imshow(interior, extent=[0.0, 1.0, 0.0, 0.0108], aspect="auto")
    # Put clean English legend lines matching the exact colors of IN_H3.16
    ax2.plot([], [], "o-", color="#1f77b4", lw=1.6, ms=4, label="CFD Coarse (32.8k)")
    ax2.plot([], [], "o-", color="#ff7f0e", lw=1.6, ms=4, label="CFD Medium (110.6k)")
    ax2.plot([], [], "o-", color="#2ca02c", lw=1.6, ms=4, label="CFD Fine (373.2k)")
    ax2.plot([], [], "--", color="#111111", lw=1.6, label="Analytical Poiseuille")
    ax2.legend(loc="lower center", bbox_to_anchor=(0.5, 0.03), frameon=True,
               facecolor="white", edgecolor="#cbd5e1", fontsize=7.6)
    ax2.set_xlabel("Transverse coordinate $y$ (mm)")
    ax2.set_ylabel("Streamwise velocity $U_x$ (m/s)")
    ax2.set_xlim(0.0, 1.0)
    ax2.set_ylim(0.0, 0.0108)
    ax2.set_yticks([0.000, 0.002, 0.004, 0.006, 0.008, 0.010])
    for sp in ("top", "right"):
        ax2.spines[sp].set_visible(True)
        ax2.spines[sp].set_edgecolor("#475569")
        ax2.spines[sp].set_linewidth(0.7)
    ax2.set_title("(b) Level 3: Velocity Profile ($x = 25$ mm)", pad=8)

    # (c) Level 2: Baffled micromixer mesh independence
    cells_baffle = [0.373, 0.741, 1.473]
    dp_baffle = [18.394, 18.483, 18.524]
    mi_baffle = [44.28, 43.02, 34.69]
    l1 = ax3.plot(cells_baffle, dp_baffle, "o-", color="#1f77b4", lw=2, markersize=6.5, label=r"$\Delta P$ (Pa)")
    ax3.set_xlabel("Mesh size (millions of cells)")
    ax3.set_ylabel(r"Pressure drop $\Delta P$ (Pa)", color="#1f77b4")
    ax3.tick_params(axis="y", labelcolor="#1f77b4")
    ax3.set_ylim(18.0, 18.8)
    dp_offs = [(0, 8), (-22, -14), (0, 8)]
    for (xv, yv), off in zip(zip(cells_baffle, dp_baffle), dp_offs):
        ax3.annotate(f"{yv:.3f}", (xv, yv), textcoords="offset points", xytext=off,
                     ha="center", fontsize=7.6, color="#1f77b4", fontweight="bold")
    ax3b = ax3.twinx()
    ax3b.spines["top"].set_visible(False)
    l2 = ax3b.plot(cells_baffle, mi_baffle, "s--", color="#d62728", lw=2, markersize=6.5, label="MI (%)")
    ax3b.set_ylabel("Mixing Index MI (%)", color="#d62728")
    ax3b.tick_params(axis="y", labelcolor="#d62728")
    ax3b.set_ylim(28, 50)
    mi_offs = [(0, -13), (0, 8), (0, -13)]
    for (xv, yv), off in zip(zip(cells_baffle, mi_baffle), mi_offs):
        ax3b.annotate(f"{yv:.2f}%", (xv, yv), textcoords="offset points", xytext=off,
                      ha="center", fontsize=7.6, color="#d62728", fontweight="bold")
    ax3.axvline(0.741, color="#2ca02c", ls=":", lw=1.4)
    ax3.text(0.77, 18.06, "Selected Medium\n(741k cells)", fontsize=7.5, color="#2ca02c", fontweight="bold")
    lines = l1 + l2
    ax3.legend(lines, [l.get_label() for l in lines], loc="upper right", frameon=True, facecolor="white")
    ax3.set_title("(c) Level 2: Baffled Mesh Study", pad=8)

    fig.tight_layout()
    save_fig(fig, "Fig06_Mesh_Independence.png")


# =====================================================================
# FIG 14 (NEW): Optimal 7-Baffle TRAP Flow Physics, Particles & Q-Criterion
# =====================================================================
def build_fig14():
    im_c_raw = load_img("D6_H5.4_conc_7trap.png")
    # Crop channel + colorbar cleanly, removing floating empty gap above bottom axis tripod
    im_c = im_c_raw.crop((55, 368, 1410, 525))
    im_s = crop_white(load_img("D6_H5.5_streamlines_7trap.png"), pad=10)
    im_p = crop_white(load_img("D6_H5.6_particles_7trap.png"), pad=10)
    im_q1 = crop_white(load_img("D6_H5.7_Qcrit_iso.png"), pad=10)
    im_q2 = crop_white(load_img("D6_H5.8_Qcrit_front.png"), pad=10)

    fig = plt.figure(figsize=(11.6, 7.2))
    gs = GridSpec(3, 2, figure=fig, height_ratios=[0.52, 1.15, 1.05], hspace=0.26, wspace=0.14)

    # (a) Full-channel concentration (spans both columns)
    ax_a = fig.add_subplot(gs[0, :])
    ax_a.imshow(im_c)
    ax_a.set_xticks([]); ax_a.set_yticks([])
    for sp in ax_a.spines.values():
        sp.set_visible(True); sp.set_edgecolor("#cbd5e1"); sp.set_linewidth(0.8)
    ax_a.set_title("(a) Full-Channel Midplane Concentration Field $C$ (Representative 7-Baffle Trapezoidal Configuration)",
                   loc="left", pad=5, fontsize=10.2)

    # (b) 3D Streamlines
    ax_b = fig.add_subplot(gs[1, 0])
    ax_b.imshow(im_s)
    ax_b.set_xticks([]); ax_b.set_yticks([])
    for sp in ax_b.spines.values():
        sp.set_visible(True); sp.set_edgecolor("#cbd5e1"); sp.set_linewidth(0.8)
    ax_b.set_title("(b) 3D Velocity-Colored Streamlines", loc="left", pad=5, fontsize=10.0)

    # (c) Advective particle trajectories
    ax_c = fig.add_subplot(gs[1, 1])
    ax_c.imshow(im_p)
    ax_c.set_xticks([]); ax_c.set_yticks([])
    for sp in ax_c.spines.values():
        sp.set_visible(True); sp.set_edgecolor("#cbd5e1"); sp.set_linewidth(0.8)
    ax_c.set_title("(c) Advective Particle Trajectories & Folding", loc="left", pad=5, fontsize=10.0)

    # (d) Q-criterion isometric view
    ax_d = fig.add_subplot(gs[2, 0])
    ax_d.imshow(im_q1)
    ax_d.set_xticks([]); ax_d.set_yticks([])
    for sp in ax_d.spines.values():
        sp.set_visible(True); sp.set_edgecolor("#cbd5e1"); sp.set_linewidth(0.8)
    ax_d.set_title("(d) Q-Criterion Vortex Cores (Isometric)", loc="left", pad=5, fontsize=10.0)

    # (e) Q-criterion front view
    ax_e = fig.add_subplot(gs[2, 1])
    ax_e.imshow(im_q2)
    ax_e.set_xticks([]); ax_e.set_yticks([])
    for sp in ax_e.spines.values():
        sp.set_visible(True); sp.set_edgecolor("#cbd5e1"); sp.set_linewidth(0.8)
    ax_e.set_title("(e) Q-Criterion Vortex Cores (Front Projection)", loc="left", pad=5, fontsize=10.0)

    save_fig(fig, "Fig14_Optimal_TRAP_Flow_Physics.png")


if __name__ == "__main__":
    build_fig02()
    build_fig03()
    build_fig04()
    build_fig05()
    build_fig06()
    build_fig14()
    print("ALL_6_FIGURES_UPGRADED")
