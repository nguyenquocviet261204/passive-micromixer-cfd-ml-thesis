"""Tai sinh 100 dau vao LHS theo hai dot 50 ca cua du an. Khong chay CFD."""
import csv
from datetime import datetime
import json
from pathlib import Path
import uuid
import numpy as np
from scipy.stats import qmc

FIELDS = ('case_id', 'shape', 'N_baffles', 'Re', 'h_mm', 't_mm', 'S_mm')
SEED_FIRST = 20261118


def generate_first(seed=SEED_FIRST):
    """Dot 1: LHS-derived, loc rang buoc va bu mau cho du 50 ca."""
    rng = np.random.default_rng(seed)
    shapes = ('TRAP', 'TRI', 'ROUND', 'RECT')
    accepted = []
    attempts = 0
    while len(accepted) < 50:
        # Moi cot chia 50 tang. Loc/bo sung lam tap cuoi khong con LHS thuan.
        unit = np.column_stack([
            (rng.permutation(50)+rng.random(50))/50 for _ in range(5)])
        for u in unit:
            attempts += 1
            shape = shapes[min(int(4*u[0]), 3)]
            n = 2+min(int(7*u[1]), 6)
            h = 0.20+0.25*u[2]      # 0.20..0.45 mm
            t = 0.50+u[3]           # 0.50..1.50 mm
            spacing = 1.0+3.5*u[4]  # 1.00..4.50 mm
            if t < spacing and 15.5+(n-1)*spacing+t/2 <= 50:
                accepted.append(dict(case_id=f'LHS50_{len(accepted)+1:03d}',
                    shape=shape, N_baffles=n, Re=3.34, h_mm=h,
                    t_mm=t, S_mm=spacing))
                if len(accepted) == 50:
                    break
    return accepted, attempts


def original_doe_geometry():
    """Chi de tranh trung cau hinh voi 32 ca DoE, khong doc nhan CFD."""
    configurations = [
        (3,.20,.30,2.), (4,.24,.40,2.5), (5,.28,.50,3.),
        (6,.32,.60,3.5), (7,.36,.70,4.), (7,.45,1.,5.4),
        (8,.40,.80,4.5), (8,.45,1.,4.7)]
    return [dict(shape=shape, N_baffles=n, h_mm=h, t_mm=t, S_mm=s)
            for shape in ('TRI','RECT','TRAP','ROUND')
            for n,h,t,s in configurations]


def valid_second(n, h, t, spacing):
    # Cung rang buoc hinh hoc cua ke hoach dot 2.
    return (2 <= n <= 8 and 0 < h <= .4875 and 0 < t < spacing
            and spacing-t >= .025 and 15.5-t/2 >= 1.
            and 50.-(15.5+(n-1)*spacing+t/2) >= 1.
            and (n-1)*spacing+t <= 48.)


def generate_second(old):
    """Dot 2: thu tung seed den khi ca ma tran 50 dong hop le."""
    rng = np.random.default_rng(303)
    shapes = np.array(['RECT']*13+['TRI']*13+['TRAP']*12+['ROUND']*12)
    for seed in range(303, 10303):
        unit = qmc.LatinHypercube(d=4, seed=seed).random(50)
        assigned = rng.permutation(shapes)
        candidates = []
        for i, (point, shape) in enumerate(zip(unit, assigned), 1):
            n = 2+min(int(point[0]*7), 6)
            h = .2+point[1]*.25      # 0.20..0.45 mm
            t = .3+point[2]*1.2      # 0.30..1.50 mm
            spacing = 1.1+point[3]*4.3  # 1.10..5.40 mm
            if not valid_second(n, h, t, spacing):
                break
            if any(row['shape'] == shape and int(row['N_baffles']) == n
                   and all(abs(float(row[k])-v) < 1e-8
                           for k,v in [('h_mm',h),('t_mm',t),('S_mm',spacing)])
                   for row in old):
                break
            candidates.append(dict(case_id=f'LHS03_{i:03d}', shape=str(shape),
                N_baffles=n, Re=3.34, h_mm=h, t_mm=t, S_mm=spacing))
        if len(candidates) == 50:
            return candidates, seed
    raise RuntimeError('Khong tim duoc ma tran dot 2 hop le')


def write_csv(path, rows, fields):
    with path.open('x', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: format(float(value), '.17g')
                if isinstance(value, (float, np.floating)) else value
                for key,value in row.items()})


def main():
    first, attempts = generate_first()
    second, second_seed = generate_second(original_doe_geometry()+first)
    combined = [{**row, 'dot':i} for i, cohort in enumerate((first,second),1) for row in cohort]
    if len(combined) != 100 or len({row['case_id'] for row in combined}) != 100:
        raise RuntimeError('Phai co dung 100 ca khong trung ID')
    output = Path(__file__).resolve().parent/'KET QUA'/(
        '02_LHS100_'+datetime.now().strftime('%Y%m%d_%H%M%S')+'_'+uuid.uuid4().hex[:6])
    output.mkdir(parents=True, exist_ok=False)
    write_csv(output/'LHS_50_DOT_1.csv', first, FIELDS)
    write_csv(output/'LHS_50_DOT_2.csv', second, FIELDS)
    write_csv(output/'LHS_100_DAU_VAO.csv', combined, FIELDS+('dot',))
    for name, count in [('LHS_50_DOT_1.csv',50),('LHS_50_DOT_2.csv',50),('LHS_100_DAU_VAO.csv',100)]:
        with (output/name).open(encoding='utf-8-sig', newline='') as stream:
            if len(list(csv.DictReader(stream))) != count:
                raise RuntimeError('Sai so dong trong '+name)
    with (output/'THONG_TIN.json').open('x', encoding='utf-8') as stream:
        json.dump(dict(total_cases=100, cohorts=[50,50], seeds=[SEED_FIRST,second_seed],
            first_cohort_proposals=attempts, type='INPUT_GEOMETRY_ONLY', CFD_executed=False,
            sampling='Two 50-case cohorts. Not a single pure LHS100.',
            note='Khong sinh nhan MI hay DeltaP. Day la dau vao mo phong.'), stream, indent=2)
    print('DA TAO 100 CA LHS = 50 DOT 1 + 50 DOT 2')
    print('SEED:', SEED_FIRST, second_seed)
    print('5 dong dau:')
    for row in combined[:5]:
        print(row)
    print('FILE KET QUA:', output/'LHS_100_DAU_VAO.csv')
    print('CHI LA DU LIEU DAU VAO. CHUA CHAY CFD.')


if __name__ == '__main__':
    main()
