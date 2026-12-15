"""Sinh 32 cau hinh DoE. Chi xuat dau vao, khong chay CFD."""
import csv
from datetime import datetime
import json
from pathlib import Path
import uuid

# 8 bo thong so (N, h, t, S). Don vi kich thuoc la mm.
# Moi bo duoc lap lai cho 4 dang vach, tong cong 8 x 4 = 32 ca.
SETTINGS = {
    3: [(0.20, 0.30, 2.0)],
    4: [(0.24, 0.40, 2.5)],
    5: [(0.28, 0.50, 3.0)],
    6: [(0.32, 0.60, 3.5)],
    7: [(0.36, 0.70, 4.0), (0.45, 1.00, 5.4)],
    8: [(0.40, 0.80, 4.5), (0.45, 1.00, 4.7)],
}
SHAPES = ('TRI', 'RECT', 'TRAP', 'ROUND')
FIELDS = ('case_id', 'shape', 'N_baffles', 'Re', 'h_mm', 't_mm',
          'S_mm', 'inlet_margin_mm', 'outlet_margin_mm')


def generate_designs():
    rows = []
    for shape in SHAPES:
        for n, configurations in SETTINGS.items():
            for index, (h, t, spacing) in enumerate(configurations, 1):
                # Kiem tra mien kich thuoc va khoang trong hai dau kenh.
                if not (0.2 <= h <= 0.45 and 0.3 <= t <= 1.0
                        and 2.0 <= spacing <= 6.0 and spacing-t >= 0.025
                        and 15.5-t/2 >= 1.0
                        and 15.5+(n-1)*spacing+t/2 <= 49.0
                        and (n-1)*spacing+t <= 48.0):
                    raise ValueError('Cau hinh khong hop le')
                rows.append(dict(case_id=f'DOE_{shape}_N{n}_{index:02d}',
                    shape=shape, N_baffles=n, Re=3.34, h_mm=h, t_mm=t,
                    S_mm=spacing, inlet_margin_mm=1.0, outlet_margin_mm=1.0))
    if len(rows) != 32 or len({row['case_id'] for row in rows}) != 32:
        raise RuntimeError('Phai co dung 32 ca khong trung ID')
    return rows


def main():
    rows = generate_designs()
    # Moi lan chay tao thu muc rieng, khong ghi de du lieu hay ket qua cu.
    output = Path(__file__).resolve().parent/'KET QUA'/(
        '01_DOE32_'+datetime.now().strftime('%Y%m%d_%H%M%S')+'_'+uuid.uuid4().hex[:6])
    output.mkdir(parents=True, exist_ok=False)
    path = output/'DOE_32_DAU_VAO.csv'
    with path.open('x', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    with path.open(encoding='utf-8-sig', newline='') as stream:
        saved = list(csv.DictReader(stream))
    if len(saved) != 32:
        raise RuntimeError('File CSV khong du 32 dong')
    with (output/'THONG_TIN.json').open('x', encoding='utf-8') as stream:
        json.dump(dict(total_cases=32, settings=8, shapes=4, Re=3.34,
            type='INPUT_GEOMETRY_ONLY', CFD_executed=False,
            note='Khong sinh nhan MI hay DeltaP. Day la dau vao mo phong.'), stream, indent=2)
    print('DA TAO 32 CA DOE = 8 BO THONG SO x 4 DANG VACH')
    print('5 dong dau:')
    for row in rows[:5]:
        print(row)
    print('FILE KET QUA:', path)
    print('CHI LA DU LIEU DAU VAO. CHUA CHAY CFD.')


if __name__ == '__main__':
    main()
