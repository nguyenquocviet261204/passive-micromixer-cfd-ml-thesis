"""File 6: NSGA-II cho bon dang vach, dung model moi nhat tu File 5.

Outputs are surrogate predictions, not CFD. 'Global' means nondominated among
the returned solutions from these finite runs; it is not a global optimum.
The connecting lines in the plot are visual guides, not interpolated designs.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
from datetime import datetime, timezone, timedelta
from pathlib import Path
import time
import uuid
print('FILE 6 - DEMO NSGA-II: dang nap thu vien...',flush=True)

import joblib
import numpy as np
import pandas as pd
import pymoo
import sklearn
from pymoo.algorithms.moo.nsga2 import NSGA2
from pymoo.core.problem import Problem
from pymoo.core.callback import Callback
from pymoo.optimize import minimize
from pymoo.util.nds.non_dominated_sorting import NonDominatedSorting

ROOT = Path(__file__).resolve().parent
SHAPES = ('TRAP', 'TRI', 'RECT', 'ROUND')
LABELS = {'TRAP': 'Hình thang', 'TRI': 'Tam giác',
          'RECT': 'Chữ nhật', 'ROUND': 'Tam giác bo cong'}
STYLE = {'TRAP': ('#d97706', '^'), 'TRI': ('#a855f7', 'v'),
         'RECT': ('#0066cc', 's'), 'ROUND': ('#11965e', 'o')}
FEATURES = ['shape', 'N_baffles', 'h_mm', 't_mm', 'S_mm']
TARGETS = ['MI_pred_percent', 'DeltaP_pred_Pa']
DESIGN = FEATURES + TARGETS
BOUNDS = {'N_baffles': [2, 8], 'h_mm': [0.2, 0.45],
          't_mm': [0.3, 1.5], 'S_mm': [1.1, 5.4]}


def checksum(path: Path) -> str:
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


class MixerProblem(Problem):
    """One discrete shape per run, identical geometric bounds for all shapes."""
    def __init__(self, model, shape: str):
        if shape not in SHAPES:
            raise ValueError(f'Unsupported shape: {shape}')
        super().__init__(n_var=4, n_obj=2, n_ieq_constr=2,
                         xl=np.array([2., .2, .3, 1.1]),
                         xu=np.array([8., .45, 1.5, 5.4]))
        self.model = model
        self.shape = shape

    def _evaluate(self, x, out, *args, **kwargs):
        n = np.clip(np.rint(x[:, 0]).astype(int), 2, 8)
        frame = pd.DataFrame({'shape': self.shape, 'N_baffles': n,
                              'h_mm': x[:, 1], 't_mm': x[:, 2],
                              'S_mm': x[:, 3]}, columns=FEATURES)
        predicted = np.asarray(self.model.predict(frame))
        if predicted.shape != (len(x), 2) or not np.isfinite(predicted).all():
            raise ValueError('Model must return finite MI and ΔP for each design')
        out['F'] = np.column_stack((-predicted[:, 0], predicted[:, 1]))
        out['G'] = np.column_stack((x[:, 2] - x[:, 3] + 1e-8,
                                    15.5 + (n - 1)*x[:, 3] + x[:, 2]/2 - 50))


def nondominated(frame: pd.DataFrame) -> pd.DataFrame:
    """Preserve distinct designs and seeds with equal objective values."""
    if frame.empty:
        raise ValueError('Cannot rank an empty set')
    objectives = np.column_stack((-frame.MI_pred_percent, frame.DeltaP_pred_Pa))
    if not np.isfinite(objectives).all():
        raise ValueError('Non-finite objectives')
    idx = NonDominatedSorting().do(objectives, only_non_dominated_front=True)
    return frame.iloc[idx].drop_duplicates().sort_values(
        ['DeltaP_pred_Pa', 'MI_pred_percent', 'shape', 'seed'], kind='stable'
    ).reset_index(drop=True)


def run_one(model, shape: str, seed: int, population: int, generations: int):
    result = minimize(MixerProblem(model, shape), NSGA2(pop_size=population),
                      ('n_gen', generations), seed=seed, verbose=False,
                      callback=SearchProgress(shape,seed,generations))
    if result.X is None or result.F is None:
        raise RuntimeError(f'No feasible Pareto solutions for {shape}, seed {seed}')
    x, objectives = np.atleast_2d(result.X), np.atleast_2d(result.F)
    frame = pd.DataFrame({'shape': shape, 'seed': seed,
                          'N_baffles': np.clip(np.rint(x[:, 0]).astype(int), 2, 8),
                          'h_mm': x[:, 1], 't_mm': x[:, 2], 'S_mm': x[:, 3],
                          'MI_pred_percent': -objectives[:, 0],
                          'DeltaP_pred_Pa': objectives[:, 1]})
    feasible = ((frame.t_mm-frame.S_mm+1e-8 <= 0) &
                (15.5+(frame.N_baffles-1)*frame.S_mm+frame.t_mm/2 <= 50+1e-9))
    if not feasible.all():
        raise RuntimeError(f'Infeasible results returned for {shape}, seed {seed}')
    checked = np.asarray(model.predict(frame[FEATURES]))
    if not np.allclose(checked, frame[TARGETS].to_numpy(), rtol=1e-10, atol=1e-10):
        raise RuntimeError('Saved objectives differ from direct model predictions')
    return nondominated(frame), int(result.algorithm.evaluator.n_eval)


class SearchProgress(Callback):
    """In thong tin tu tung the he that cua thuat toan, khong gia lap tien trinh."""
    def __init__(self,shape,seed,generations):
        super().__init__()
        self.shape,self.seed,self.generations = shape,seed,generations
        self.started = time.monotonic()

    def notify(self,algorithm):
        generation = algorithm.n_gen
        if generation == 1 or generation % 10 == 0 or generation == self.generations:
            print(f'  {self.shape} seed={self.seed}: the he {generation}/{self.generations}, '
                  f'{algorithm.evaluator.n_eval} lan danh gia, '
                  f'{time.monotonic()-self.started:.1f}s',flush=True)


def write_csv(frame: pd.DataFrame, path: Path):
    if path.exists():
        raise FileExistsError(path)
    frame.to_csv(path, index=False, encoding='utf-8-sig', float_format='%.17g')


def plot_fronts(local_fronts: dict[str, pd.DataFrame], overall: pd.DataFrame, path: Path):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(10, 6.2))
    for shape in SHAPES:
        front = local_fronts[shape].drop_duplicates(subset=TARGETS).sort_values('DeltaP_pred_Pa')
        color, marker = STYLE[shape]
        ax.plot(front.DeltaP_pred_Pa, front.MI_pred_percent, color=color,
                marker=marker, ms=5, lw=1.1, label=LABELS[shape])
    front = overall.drop_duplicates(subset=TARGETS).sort_values('DeltaP_pred_Pa')
    ax.plot(front.DeltaP_pred_Pa, front.MI_pred_percent, color='black',
            marker='o', markerfacecolor='none', markersize=8, lw=2,
            label='Pareto chung trong các nghiệm tìm được', zorder=5)
    ax.set(xlabel='ΔP dự đoán (Pa)', ylabel='MI dự đoán (%)',
           title='So sánh các mặt Pareto dự đoán của bốn dạng vách')
    ax.grid(alpha=.2)
    ax.legend(loc='best', fontsize=9)
    fig.subplots_adjust(left=.10, right=.98, bottom=.18, top=.91)
    fig.text(.5, .045, 'Đường nối chỉ hướng nhìn, không nội suy thiết kế. Dự đoán AI, Scientific QA HOLD.',
             ha='center', fontsize=8)
    fig.savefig(path, dpi=250, bbox_inches='tight')
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model', type=Path, help='Mac dinh model File 5 hoan tat moi nhat')
    parser.add_argument('--population', type=int)
    parser.add_argument('--generations', type=int)
    parser.add_argument('--seeds', nargs='+', type=int)
    parser.add_argument('--day-du',action='store_true',help='50 ca the, 100 the he, 3 seed. Mac dinh demo nhe.')
    parser.add_argument('--bieu-do',action='store_true',help='Ve bieu do, mac dinh demo chi xuat CSV cho nhanh')
    parser.add_argument('--smoke', action='store_true', help='Chay ngan: population 10, 2 the he, seed42')
    args = parser.parse_args()
    args.population = args.population if args.population is not None else (50 if args.day_du else 10)
    args.generations = args.generations if args.generations is not None else (100 if args.day_du else 5)
    args.seeds = args.seeds if args.seeds is not None else ([42,100,2026] if args.day_du else [42])
    if args.smoke:
        args.population,args.generations,args.seeds = 10,2,[42]
    if args.model is None:
        candidates = []
        for path in (ROOT/'KET QUA').glob('05_HOC_MAY_*/extra_trees_132_final.pkl'):
            sidecar = path.with_suffix('.metadata.json')
            if sidecar.is_file() and json.loads(sidecar.read_text())['status'] == 'COMPLETED':
                candidates.append(path)
        if not candidates:
            parser.error('Chua co model File 5 hoan tat. Hay chay 05_HOC_MAY.py truoc.')
        args.model = max(candidates,key=lambda path:(path.stat().st_mtime_ns,str(path)))
    args.metadata = args.model.with_suffix('.metadata.json')
    if args.population < 4 or args.generations < 1 or len(set(args.seeds)) != len(args.seeds):
        parser.error('Population >= 4, generations >= 1, and distinct seeds are required')
    meta = json.loads(args.metadata.read_text(encoding='utf8'))
    if meta['n_samples'] != 131 or meta['sklearn_version'] != sklearn.__version__:
        raise RuntimeError('Training sample count or sklearn version does not match metadata')
    if meta['features'] != FEATURES or meta['targets'] != ['MI_percent', 'DeltaP_Pa']:
        raise RuntimeError('Unexpected model features or targets')
    model_hash = checksum(args.model)
    if meta.get('status') != 'COMPLETED' or meta.get('model_sha256') != model_hash:
        raise RuntimeError('Model khong khop metadata cua lan fit File 5 hoan tat')
    model = joblib.load(args.model)
    if hasattr(model, 'feature_names_in_') and list(model.feature_names_in_) != FEATURES:
        raise RuntimeError('Model input columns do not match')
    parent = ROOT/'KET QUA'
    if parent.is_symlink():
        raise ValueError('KET QUA phai la thu muc that')
    stamp = datetime.now(timezone(timedelta(hours=7))).strftime('%Y%m%d_%H%M%S')
    demo = not args.day_du or meta.get('demo',False)
    mode = 'DEMO' if demo else 'FULL'
    args.output = parent/f'06_NSGA_II_{mode}_{stamp}_{uuid.uuid4().hex[:6]}'
    args.output.mkdir(parents=True, exist_ok=False)
    print('MODEL TU FILE 5:',args.model,flush=True)
    print('KET QUA:',args.output,flush=True)
    print('DAY LA DU DOAN CUA MODEL, KHONG CHAY CFD.',flush=True)
    print(f'CHE DO {mode}: population={args.population}, the he={args.generations}, seeds={args.seeds}.',flush=True)
    config = {'algorithm': 'NSGA-II', 'population': args.population, 'generations': args.generations,
              'seeds': args.seeds, 'shapes': list(SHAPES), 'bounds': BOUNDS,
              'constraints': ['t - S + 1e-8 <= 0', '15.5 + (N-1)*S + t/2 <= 50 mm'],
              'integer_handling': 'N rounded to nearest integer', 'Re': 3.34,
              'model_path': str(args.model.resolve()), 'model_sha256': model_hash,
              'model_source': 'completed File 5 training run', 'smoke_mode':args.smoke,'demo_mode':demo,
              'model_training_metadata': meta,
              'versions': {'python': platform.python_version(), 'sklearn': sklearn.__version__,
                           'pymoo': pymoo.__version__, 'pandas': pd.__version__, 'numpy': np.__version__},
              'scope': 'nondominated among final feasible solutions returned by each run; not global optimum',
              'lines': 'visual connections only; no interpolation or CFD', 'scientific_QA': 'HOLD'}
    config['runner_sha256'] = checksum(Path(__file__))
    (args.output/'metadata.json').write_text(json.dumps(config, ensure_ascii=False, indent=2)+'\n', encoding='utf8')
    local_fronts = {}
    manifest = []
    for shape in SHAPES:
        runs = []
        for seed in args.seeds:
            print(f'START {shape} seed={seed}', flush=True)
            result, evaluations = run_one(model, shape, seed, args.population, args.generations)
            write_csv(result, args.output/f'{shape}_seed_{seed}.csv')
            runs.append(result)
            manifest.append({'shape': shape, 'seed': seed, 'evaluations': evaluations,
                             'returned_solutions': len(result)})
            print(f'DONE {shape} seed={seed} solutions={len(result)} evaluations={evaluations}', flush=True)
        merged = pd.concat(runs, ignore_index=True)
        write_csv(merged, args.output/f'{shape}_all_seeds.csv')
        local_fronts[shape] = nondominated(merged)
        write_csv(local_fronts[shape], args.output/f'{shape}_pareto.csv')
    combined = pd.concat(list(local_fronts.values()), ignore_index=True)
    overall = nondominated(combined)
    write_csv(combined, args.output/'all_local_fronts.csv')
    write_csv(overall, args.output/'global_pareto.csv')
    (args.output/'run_log.json').write_text(json.dumps(manifest, indent=2)+'\n', encoding='utf8')
    if args.day_du or args.bieu_do:
        plot_fronts(local_fronts, overall, args.output/'pareto_4_shapes.png')
    (args.output/'HOAN_TAT.json').write_text(json.dumps(dict(status='COMPLETED',
        model_sha256=model_hash,global_pareto_rows=len(overall),CFD_executed=False,
        note='Nondominated among returned predictions. Not a certified global optimum.'),indent=2)+'\n')
    print(f'DONE: {len(overall)} global nondominated returned solutions in {args.output}', flush=True)


if __name__ == '__main__':
    main()
