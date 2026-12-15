"""Generate 50 geometry-filtered LHS-derived designs, no solver or predictions."""
import argparse
import csv
from pathlib import Path
import numpy as np

SEED = 20261118
SHAPES = ('TRAP', 'TRI', 'ROUND', 'RECT')
FIELDS = ('case_id', 'shape', 'N_baffles', 'Re', 'h_mm', 't_mm', 'S_mm')

def generate(seed=SEED):
    rng = np.random.default_rng(seed)
    accepted = []
    attempts = 0
    while len(accepted) < 50:
        # Each batch is an independent Latin hypercube; rejection breaks exact
        # one-per-stratum coverage in the final, replenished set.
        unit = np.column_stack([(rng.permutation(50) + rng.random(50))/50 for _ in range(5)])
        for u in unit:
            attempts += 1
            shape = SHAPES[min(int(4*u[0]), 3)]
            n = 2 + min(int(7*u[1]), 6)
            h, t, spacing = .2 + .25*u[2], .5 + u[3], 1 + 3.5*u[4]
            if t < spacing and 15.5 + (n-1)*spacing + t/2 <= 50:
                accepted.append(dict(case_id=f'LHS50_{len(accepted)+1:03d}', shape=shape,
                    N_baffles=n, Re=3.34, h_mm=h, t_mm=t, S_mm=spacing))
                if len(accepted) == 50: break
    return accepted, attempts

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    rows, attempts = generate()
    with args.output.open('x', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader(); writer.writerows(rows)
    with args.output.open(encoding='utf-8-sig', newline='') as stream:
        saved = list(csv.DictReader(stream))
    assert len(saved) == 50 and len({r['case_id'] for r in saved}) == 50
    assert all(float(r['t_mm']) < float(r['S_mm']) and 15.5+(int(r['N_baffles'])-1)*float(r['S_mm'])+float(r['t_mm'])/2 <= 50 for r in saved)
    print(f'created={args.output}; rows={len(saved)}; attempts={attempts}; seed={SEED}')
    print('N=2:',sum(r['N_baffles']=='2' for r in saved))
    print('First 5:')
    for r in saved[:5]: print(r)

if __name__ == '__main__': main()
