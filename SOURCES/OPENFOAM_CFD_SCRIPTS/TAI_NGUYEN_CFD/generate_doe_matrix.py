"""Generate a reproducible, geometry-screened N-baffle design matrix.

This is a proposed DoE, not CFD data or a validated training dataset. Each
geometry/count setting is paired across all four shapes. No solver is run.
The established preflight uses x1=15.5 mm and enforces the requested margins.
"""

import csv
from pathlib import Path
import sys

from nbaffle_geometry_preflight import Design, check

SHAPES = ("TRI", "RECT", "TRAP", "ROUND")
FIELDS = ("case_id", "shape", "N_baffles", "Re", "h_mm", "t_mm",
          "S_mm", "inlet_margin_mm", "outlet_margin_mm")
OUTPUT = Path(__file__).resolve().parent / "doe_designs.csv"


def generate_designs():
    # Matched settings allow shape comparisons; additional settings at N=7,8
    # probe tighter outlet clearance without exceeding the 50 mm channel.
    settings = {
        3: [(0.20, 0.30, 2.0)],
        4: [(0.24, 0.40, 2.5)],
        5: [(0.28, 0.50, 3.0)],
        6: [(0.32, 0.60, 3.5)],
        7: [(0.36, 0.70, 4.0), (0.45, 1.00, 5.4)],
        8: [(0.40, 0.80, 4.5), (0.45, 1.00, 4.7)],
    }
    rows = []
    for shape in SHAPES:
        for n, configurations in settings.items():
            for index, (h, t, spacing) in enumerate(configurations, 1):
                row = dict(case_id=f"DOE_{shape}_N{n}_{index:02d}",
                           shape=shape, N_baffles=n, Re=3.34, h_mm=h,
                           t_mm=t, S_mm=spacing, inlet_margin_mm=1.0,
                           outlet_margin_mm=1.0)
                if not (0.2 <= h <= 0.45 and 0.3 <= t <= 1.0
                        and 2.0 <= spacing <= 6.0):
                    raise ValueError(f"Requested design bounds violated: {row}")
                design = Design(shape, n, row["Re"], h, t, spacing)
                result = check(design, row["inlet_margin_mm"], row["outlet_margin_mm"])
                if not result["valid"]:
                    raise ValueError(f"Invalid geometry {row['case_id']}: {result['errors']}")
                rows.append(row)
    if len(rows) != 32 or len({r["case_id"] for r in rows}) != len(rows):
        raise ValueError("Unexpected row count or duplicate case IDs")
    if {(r["shape"], r["N_baffles"]) for r in rows} != {
        (shape, n) for shape in SHAPES for n in range(3, 9)
    }:
        raise ValueError("Shape/count coverage is incomplete")
    return rows


def main():
    rows = generate_designs()
    # Exclusive creation protects an existing matrix from accidental overwrite.
    with OUTPUT.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Created {OUTPUT} ({len(rows)} designs); first 5 rows:")
    writer = csv.DictWriter(sys.stdout, fieldnames=FIELDS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows[:5])


if __name__ == "__main__":
    main()
