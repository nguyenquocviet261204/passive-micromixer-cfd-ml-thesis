"""
Multi-resolution body-fitted OpenFOAM v14 blockMesh & case generator for the Q1 Campaign.
Derived verbatim from the verified thesis mesh_inputs.py (MEDIUM is 100% identical to original)
with clean geometric scaling for COARSE / MEDIUM / FINE / ULTRAFINE and arbitrary (Re, nu, rho, D).
"""
import json, math
from pathlib import Path

SHAPES = ("RECT", "TRAP", "ROUND", "TRI")
L, W, H = 50.0, 1.0, 0.5
DH_M = (2.0 * W * H / (W + H)) * 1e-3  # 0.0006666667 m

# Geometric refinement ratio r ~ 1.26 per level (2.0x cells per level)
MESH_LEVELS = {
    "COARSE":    {"nx_total": 456, "ny_half": 29, "nz": 14},  # ~370k cells
    "MEDIUM":    {"nx_total": 576, "ny_half": 36, "nz": 18},  # ~746k cells (exact original)
    "FINE":      {"nx_total": 720, "ny_half": 46, "nz": 23},  # ~1.52M cells
    "ULTRAFINE": {"nx_total": 912, "ny_half": 58, "nz": 29},  # ~3.07M cells
}

FV_SCHEMES = """FoamFile
{
    format      ascii;
    class       dictionary;
    object      fvSchemes;
}

ddtSchemes
{
    default         steadyState;
}

gradSchemes
{
    default         Gauss linear;
}

divSchemes
{
    default         none;

    div(phi,U)      bounded Gauss linearUpwind grad(U);
    div(phi,C)      bounded Gauss deferred vanLeer01;
}

laplacianSchemes
{
    default         Gauss linear corrected;
}

interpolationSchemes
{
    default         linear;
}

snGradSchemes
{
    default         corrected;
}

wallDist
{
    method          meshWave;
}
"""


def make_fv_solution(c_relax=0.4):
    return f"""FoamFile
{{
    format      ascii;
    class       dictionary;
    object      fvSolution;
}}

solvers
{{
    p
    {{
        solver          GAMG;
        tolerance       1e-8;
        relTol          0.01;
        smoother        GaussSeidel;
    }}

    U
    {{
        solver          smoothSolver;
        smoother        symGaussSeidel;
        tolerance       1e-8;
        relTol          0.01;
    }}

    C
    {{
        nCorr           10;
        solver          smoothSolver;
        smoother        symGaussSeidel;
        tolerance       1e-12;
        relTol          0;
    }}
}}

SIMPLE
{{
    nNonOrthogonalCorrectors 0;

    residualControl
    {{
        p               1e-7;
        U               1e-7;
    }}
}}

relaxationFactors
{{
    fields
    {{
        p               0.3;
    }}

    equations
    {{
        U               0.7;
        C               {c_relax};
    }}
}}
"""


def make_scalar_transport(D_m2_s):
    return f"""#includeEtc     "caseDicts/functions/solvers/scalarTransport.cfg"

field           C;
schemesField    C;
solverField     C;

diffusivity     constant;
D               {D_m2_s:.12g};

writeControl    writeTime;
"""


def header(name, kind="dictionary"):
    return f"FoamFile {{ format ascii; class {kind}; object {name}; }}\n"


def _need(ok, msg):
    if not ok:
        raise ValueError(msg)


def _walls(shape, n, h, t, S, Re):
    _need(shape in SHAPES, f"Unknown profile {shape}")
    _need(isinstance(n, int) and 2 <= n <= 8, f"Invalid count {n}")
    _need(all(math.isfinite(x) for x in (h, t, S, Re)) and 0 < h <= 0.4875 and t > 0 and S - t >= 0.025,
          f"Invalid dimensions h={h}, t={t}, S={S}, Re={Re}")
    ws = [(15.5 + i * S, i % 2 == 0) for i in range(n)]
    _need(all(0 < c - t / 2 < c + t / 2 < L for c, _ in ws), "Baffle outside channel")
    _need(W - h >= 0.025, "Insufficient opening")
    return ws


def _depth(shape, x, c, h, t):
    u = abs(x - c) / (t / 2.0)
    if u > 1.0 + 1e-10:
        return 0.0
    u = min(u, 1.0)
    if shape == "RECT":
        return h
    if shape == "TRI":
        return h * (1.0 - u)
    if shape == "ROUND":
        return h * (1.0 - 3.0 * u * u + 2.0 * u * u * u)
    return h if u <= 0.25 else h * (1.0 - u) / 0.75


def build_block_mesh(shape, n, h, t, S, Re, mesh_level="MEDIUM"):
    cfg = MESH_LEVELS[mesh_level]
    DX = L / cfg["nx_total"]
    ny_half = cfg["ny_half"]
    DY = 1.0 / (2 * ny_half)
    NZ = cfg["nz"]

    ws = _walls(shape, int(n), float(h), float(t), float(S), float(Re))
    stations = [0.0, L]
    for c, _ in ws:
        fractions = {
            "RECT": (-0.5, 0.5),
            "TRI": (-0.5, 0.0, 0.5),
            "TRAP": (-0.5, -0.125, 0.125, 0.5),
            "ROUND": tuple(-0.5 + i / 8.0 for i in range(9)),
        }[shape]
        stations.extend(c + f * t for f in fractions)
    xs = sorted(set(round(x, 12) for x in stations))

    vertices, vmap, blocks = [], {}, []
    cells = 0

    def vid(x, y, z):
        p = (round(x, 12), round(y, 12), round(z, 12))
        if p not in vmap:
            vmap[p] = len(vertices)
            vertices.append(p)
        return vmap[p]

    def bounds(x):
        lo = max([_depth(shape, x, c, h, t) for c, b in ws if b] or [0.0])
        hi = W - max([_depth(shape, x, c, h, t) for c, b in ws if not b] or [0.0])
        return (lo, (lo + hi) / 2.0, hi)

    if shape == "RECT":
        ys = sorted(set((0.0, h, 0.5, 1.0 - h, 1.0)))
        for i in range(len(xs) - 1):
            x0, x1 = xs[i:i + 2]
            xm = (x0 + x1) / 2.0
            for j in range(len(ys) - 1):
                y0, y1 = ys[j:j + 2]
                ym = (y0 + y1) / 2.0
                solid = any(abs(xm - c) < t / 2.0 and ((b and ym < h) or (not b and ym > 1.0 - h)) for c, b in ws)
                if solid:
                    continue
                ids = [vid(x, y, z) for z in (0.0, H) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
                nx = max(1, round((x1 - x0) / DX))
                ny = max(1, round((y1 - y0) / DY))
                blocks.append((ids, (nx, ny, NZ)))
                cells += nx * ny * NZ
    else:
        for i in range(len(xs) - 1):
            x0, x1 = xs[i:i + 2]
            a, b = bounds(x0), bounds(x1)
            nx = max(1, round((x1 - x0) / DX))
            for j in (0, 1):
                ids = [vid(x, y, z) for z in (0.0, H) for x, y in ((x0, a[j]), (x1, b[j]), (x1, b[j + 1]), (x0, a[j + 1]))]
                blocks.append((ids, (nx, ny_half, NZ)))
                cells += nx * ny_half * NZ

    patterns = ((0, 4, 7, 3), (1, 2, 6, 5), (0, 1, 5, 4), (3, 7, 6, 2), (0, 3, 2, 1), (4, 5, 6, 7))
    faces = {}
    for ids, _ in blocks:
        for f in patterns:
            face = tuple(ids[j] for j in f)
            key = tuple(sorted(face))
            faces.setdefault(key, []).append(face)
    _need(all(len(x) <= 2 for x in faces.values()), "Nonmanifold topology")

    patches = {p: [] for p in ("inletA", "inletB", "outlet", "walls")}
    for fs in faces.values():
        if len(fs) == 2:
            continue
        f = fs[0]
        p = [vertices[k] for k in f]
        if all(abs(q[0]) < 1e-10 for q in p):
            name = "inletA" if sum(q[1] for q in p) / 4.0 < 0.5 else "inletB"
        elif all(abs(q[0] - L) < 1e-10 for q in p):
            name = "outlet"
        else:
            name = "walls"
        patches[name].append(f)

    edges = []
    if shape == "ROUND":
        for i in range(len(xs) - 1):
            x0, x1 = xs[i:i + 2]
            xm = (x0 + x1) / 2.0
            if not any(abs(xm - c) < t / 2.0 for c, _ in ws):
                continue
            a, b = bounds(x0), bounds(x1)
            for j in (0, 1, 2):
                for z in (0.0, H):
                    i0 = vid(x0, a[j], z)
                    i1 = vid(x1, b[j], z)
                    ps = [(x0 + (x1 - x0) * f, bounds(x0 + (x1 - x0) * f)[j], z) for f in (1.0 / 3.0, 2.0 / 3.0)]
                    edges.append((i0, i1, ps))

    fmt = lambda p: "(" + " ".join(f"{x:.14g}" for x in p) + ")"
    text = header("blockMeshDict") + "convertToMeters 0.001;\nvertices\n(\n"
    text += "\n".join(fmt(p) for p in vertices) + "\n);\nblocks\n(\n"
    text += "\n".join("hex " + fmt(ids) + " " + fmt(ns) + " simpleGrading (1 1 1)" for ids, ns in blocks)
    text += "\n);\nedges\n(\n"
    text += "\n".join(f"spline {a} {b} (" + " ".join(fmt(p) for p in ps) + ")" for a, b, ps in edges)
    text += "\n);\nboundary\n(\n"
    for name, fs in patches.items():
        btype = "wall" if name == "walls" else "patch"
        text += f"{name} {{ type {btype}; faces (" + " ".join(fmt(f) for f in fs) + "); }\n"
    text += ");\nmergePatchPairs ();\n"

    solid_factor = {"RECT": 1.0, "TRAP": 0.625, "ROUND": 0.5, "TRI": 0.5}[shape]
    meta = {
        "mesh_level": mesh_level,
        "cells": cells,
        "vertices": len(vertices),
        "blocks": len(blocks),
        "expected_volume_m3": (L * W * H - int(n) * solid_factor * h * t * H) * 1e-9,
        "dx_mm": DX,
        "nominal_Ny": 2 * ny_half,
        "Nz": NZ,
    }
    return text, meta


def _field(name, kind, dims, initial, bc):
    return (
        header(name, kind)
        + f"dimensions {dims};\ninternalField uniform {initial};\nboundaryField\n{{\n"
        + "".join(f"    {p} {{ {v} }}\n" for p, v in bc.items())
        + "}\n"
    )


def write_flow_case(case_dir: Path, row: dict, ncores: int, c_relax=0.4):
    case_dir = Path(case_dir)
    for sub in ("0", "constant", "system"):
        (case_dir / sub).mkdir(parents=True, exist_ok=True)

    mesh_txt, meta = build_block_mesh(
        row["shape"], int(row["N_baffles"]), float(row["h_mm"]),
        float(row["t_mm"]), float(row["S_mm"]), float(row["Re"]),
        mesh_level=row["mesh_level"],
    )
    (case_dir / "system/blockMeshDict").write_text(mesh_txt, encoding="utf-8")
    (case_dir / "MESH_EXPECTED.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    nu = float(row["nu_m2_s"])
    rho = float(row["rho_kg_m3"])
    Re = float(row["Re"])
    D = float(row["D_m2_s"])
    U_in = Re * nu / DH_M  # exact: equals 0.0015 * Re when nu=1e-6
    u_vec = f"({U_in:.16g} 0 0)"

    (case_dir / "0/U").write_text(_field("U", "volVectorField", "[0 1 -1 0 0 0 0]", u_vec, {
        "inletA": f"type fixedValue; value uniform {u_vec};",
        "inletB": f"type fixedValue; value uniform {u_vec};",
        "outlet": "type zeroGradient;",
        "walls": "type noSlip;",
    }), encoding="utf-8")
    (case_dir / "0/p").write_text(_field("p", "volScalarField", "[0 2 -2 0 0 0 0]", "0", {
        "inletA": "type zeroGradient;",
        "inletB": "type zeroGradient;",
        "outlet": "type fixedValue; value uniform 0;",
        "walls": "type zeroGradient;",
    }), encoding="utf-8")
    (case_dir / "0/C").write_text(_field("C", "volScalarField", "[0 0 0 0 0 0 0]", "0.5", {
        "inletA": "type fixedValue; value uniform 1;",
        "inletB": "type fixedValue; value uniform 0;",
        "outlet": "type zeroGradient;",
        "walls": "type zeroGradient;",
    }), encoding="utf-8")

    (case_dir / "constant/physicalProperties").write_text(
        header("physicalProperties")
        + f"viscosityModel constant; nu [0 2 -1 0 0 0 0] {nu:.12g}; rho [1 -3 0 0 0 0 0] {rho:.12g};\n",
        encoding="utf-8",
    )
    (case_dir / "constant/momentumTransport").write_text(
        header("momentumTransport") + "simulationType laminar;\n",
        encoding="utf-8",
    )
    (case_dir / "system/fvSchemes").write_text(FV_SCHEMES, encoding="utf-8")
    (case_dir / "system/fvSolution").write_text(make_fv_solution(c_relax=c_relax), encoding="utf-8")
    (case_dir / "system/scalarTransport").write_text(make_scalar_transport(D), encoding="utf-8")
    (case_dir / "system/decomposeParDict").write_text(
        header("decomposeParDict") + f"numberOfSubdomains {ncores}; method scotch;\n",
        encoding="utf-8",
    )
    (case_dir / "system/controlDict").write_text(
        """FoamFile { format ascii; class dictionary; object controlDict; }
application foamRun; solver incompressibleFluid; startFrom startTime; startTime 0;
stopAt endTime; endTime 2000; deltaT 1; writeControl timeStep; writeInterval 50;
purgeWrite 2; writeFormat ascii; writePrecision 14; writeCompression off; runTimeModifiable false;
""",
        encoding="utf-8",
    )
    return meta
