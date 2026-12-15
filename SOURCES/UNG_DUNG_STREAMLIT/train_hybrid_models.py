"""Train separate exploratory MI and pressure models on the 131 valid cases."""
import hashlib
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import ExtraTreesRegressor
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import ConstantKernel, Matern, WhiteKernel
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

ROOT = Path(__file__).resolve().parent
SOURCE = Path(r'D:\MICROMIXER_PROJECT\MICROMIXER_132_MASTER.csv') if __import__('os').name == 'nt' else Path('/mnt/d/MICROMIXER_PROJECT/MICROMIXER_132_MASTER.csv')
FEATURES = ['shape', 'N_baffles', 'h_mm', 't_mm', 'S_mm']
DEST = ROOT / 'hybrid_models'


def main():
    raw = pd.read_csv(SOURCE)
    excluded = raw[raw.scientific_QA.eq('MESH_FAIL')]
    df = raw[~raw.scientific_QA.eq('MESH_FAIL')].copy()
    if len(raw) != 132 or len(df) != 131 or excluded.case_id.tolist() != ['LHS03_036']:
        raise ValueError('Unexpected dataset or exclusions')
    if df.case_id.duplicated().any() or df[FEATURES + ['MI_percent', 'DeltaP_Pa']].isna().any().any():
        raise ValueError('Duplicate cases or missing values')
    if not np.isfinite(df[FEATURES[1:] + ['MI_percent', 'DeltaP_Pa']].to_numpy(dtype=float)).all():
        raise ValueError('Non-finite numerical values')
    if DEST.exists():
        raise FileExistsError(f'Refusing to overwrite {DEST}')
    X = df[FEATURES]
    preprocessor_mi = ColumnTransformer([('cat', OneHotEncoder(handle_unknown='ignore'), ['shape'])], remainder='passthrough')
    model_mi_et = Pipeline([('preprocessor', preprocessor_mi), ('regressor', ExtraTreesRegressor(n_estimators=200, random_state=42))])
    model_mi_et.fit(X, df['MI_percent'])
    preprocessor_dp = ColumnTransformer([
        ('cat', OneHotEncoder(handle_unknown='ignore'), ['shape']),
        ('num', StandardScaler(), FEATURES[1:]),
    ])
    kernel = ConstantKernel(1.0) * Matern(length_scale=1.0, nu=2.5) + WhiteKernel(noise_level=1e-3)
    model_dp_gpr = Pipeline([('preprocessor', preprocessor_dp), ('regressor', GaussianProcessRegressor(kernel=kernel, n_restarts_optimizer=10, random_state=42))])
    model_dp_gpr.fit(X, df['DeltaP_Pa'])
    mu, std = model_dp_gpr.predict(X.iloc[:2], return_std=True)
    if not np.isfinite(mu).all() or not np.isfinite(std).all():
        raise ValueError('Invalid pressure predictions')
    DEST.mkdir()
    joblib.dump(model_mi_et, DEST / 'model_mi_et_final.joblib')
    joblib.dump(model_dp_gpr, DEST / 'model_dp_gpr_final.joblib')
    metadata = {'source': str(SOURCE), 'source_sha256': hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
                'n_samples': len(df), 'excluded_case_ids': excluded.case_id.tolist(), 'features': FEATURES,
                'targets': ['MI_percent', 'DeltaP_Pa'], 'sklearn': sklearn.__version__,
                'gpr_optimized_kernel': str(model_dp_gpr.named_steps['regressor'].kernel_),
                'note': 'Exploratory, no independent holdout. GPR preprocessing differs from earlier CV benchmark.'}
    (DEST / 'metadata.json').write_text(json.dumps(metadata, indent=2), encoding='utf-8')
    print(json.dumps(metadata, indent=2), flush=True)


if __name__ == '__main__':
    main()
