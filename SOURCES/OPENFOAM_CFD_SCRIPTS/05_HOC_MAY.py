"""File 5: huan luyen ExtraTrees tu nhan CFD goc. Khong sinh nhan gia."""
import argparse
from datetime import datetime, timezone, timedelta
import hashlib
import json
from pathlib import Path
import time
import uuid
print('FILE 5 - DEMO EXTRA TREES: dang nap thu vien...',flush=True)
import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import ExtraTreesRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import KFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

ROOT = Path(__file__).resolve().parent
FEATURES = ['shape','N_baffles','h_mm','t_mm','S_mm']
TARGETS = ['MI_percent','DeltaP_Pa']


def checksum(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def estimator(n_estimators=200,verbose=0):
    # Demo dung 20 cay. --day-du moi dung cau hinh 200 cay cua do an.
    preprocess = ColumnTransformer([
        ('shape',OneHotEncoder(handle_unknown='ignore'),['shape']),
        ('numeric',StandardScaler(),FEATURES[1:])])
    return Pipeline([('preprocess',preprocess),
        ('model',ExtraTreesRegressor(n_estimators=n_estimators,random_state=42,n_jobs=1,verbose=verbose))])


def score(actual, predicted):
    return dict(MAE=float(mean_absolute_error(actual,predicted)),
                RMSE=float(np.sqrt(mean_squared_error(actual,predicted))),
                R2=float(r2_score(actual,predicted)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data',type=Path,default=ROOT/'DU_LIEU_GOC/MICROMIXER_132_MASTER.csv')
    parser.add_argument('--khong-cv',action='store_true',help='Bo qua 5-fold CV, chi fit model')
    parser.add_argument('--day-du',action='store_true',help='200 cay va 5-fold CV, mac dinh chi demo 20 cay')
    args = parser.parse_args()
    started = time.monotonic()
    trees = 200 if args.day_du else 20
    run_cv = args.day_du and not args.khong_cv
    original_hash = checksum(args.data)
    raw = pd.read_csv(args.data)
    rejected = raw[raw.scientific_QA.eq('MESH_FAIL')].copy()
    frame = raw[~raw.scientific_QA.eq('MESH_FAIL')].copy().reset_index(drop=True)
    if len(raw) != 132 or len(frame) != 131 or rejected.case_id.tolist() != ['LHS03_036']:
        raise ValueError('Can dung 132 dong goc va loai ca loi luoi LHS03_036')
    if raw.case_id.duplicated().any() or frame[FEATURES+TARGETS].isna().any().any():
        raise ValueError('Du lieu trung ID hoac thieu nhan')
    if not np.isfinite(frame[FEATURES[1:]+TARGETS].to_numpy(dtype=float)).all():
        raise ValueError('Du lieu co NaN/Inf')
    if not set(frame['shape']).issubset({'RECT','TRI','TRAP','ROUND'}):
        raise ValueError('Dang vach khong duoc ho tro')
    stamp = datetime.now(timezone(timedelta(hours=7))).strftime('%Y%m%d_%H%M%S')
    parent = ROOT/'KET QUA'
    if parent.is_symlink():
        raise ValueError('KET QUA phai la thu muc that')
    mode = 'FULL' if args.day_du else 'DEMO'
    output = parent/f'05_HOC_MAY_{mode}_{stamp}_{uuid.uuid4().hex[:6]}'
    output.mkdir(parents=True,exist_ok=False)
    print('[1/3] DU LIEU:',args.data,flush=True)
    print('132 ca goc -> loai 1 ca loi luoi -> 131 mau fit. Scientific QA HOLD.',flush=True)
    print('KET QUA:',output,flush=True)
    print(f'CHE DO {mode}: {trees} cay. Ket qua demo khong thay ket qua do an.',flush=True)
    frame.to_csv(output/'131_MAU_FIT.csv',index=False,encoding='utf-8-sig')
    rejected.to_csv(output/'1_CA_LOI_LUOI_KHONG_FIT.csv',index=False,encoding='utf-8-sig')
    cv_rows = []
    if run_cv:
        print('[2/3] DANH GIA CHEO THAM DO 5 FOLD (khong phai holdout doc lap)',flush=True)
        oof = np.full((len(frame),2),np.nan)
        for fold,(train,test) in enumerate(KFold(5,shuffle=True,random_state=42).split(frame),1):
            print(f'Fold {fold}/5: fit {len(train)} mau, du doan {len(test)} mau...',flush=True)
            model = estimator().fit(frame[FEATURES].iloc[train],frame[TARGETS].iloc[train])
            predictions = model.predict(frame[FEATURES].iloc[test])
            oof[test] = predictions
            for j,target in enumerate(TARGETS):
                metrics = score(frame[target].iloc[test],predictions[:,j])
                cv_rows.append(dict(fold=fold,target=target,**metrics))
                print(f'  {target}: MAE={metrics["MAE"]:.6g}, RMSE={metrics["RMSE"]:.6g}, R2={metrics["R2"]:.6g}',flush=True)
        if not np.isfinite(oof).all():
            raise RuntimeError('Thieu du doan ngoai fold')
        pd.DataFrame(cv_rows).to_csv(output/'CV_5_FOLD.csv',index=False,encoding='utf-8-sig')
        oof_frame = frame[['case_id']+TARGETS].copy()
        for j,target in enumerate(TARGETS):
            oof_frame[target+'_OOF_pred'] = oof[:,j]
        oof_frame.to_csv(output/'OOF_DU_DOAN.csv',index=False,encoding='utf-8-sig')
    else:
        print('[2/3] Khong chay CV trong che do demo nhanh.',flush=True)
    print(f'[3/3] FIT {trees} CAY EXTRA TREES TREN TOAN BO 131 MAU...',flush=True)
    model = estimator(n_estimators=trees,verbose=1).fit(frame[FEATURES],frame[TARGETS])
    # Tat verbose sau fit de File 6 khong in lai hang nghin dong predict.
    model.named_steps['model'].verbose = 0
    path = output/'extra_trees_132_final.pkl'
    joblib.dump(model,path)
    np.testing.assert_allclose(joblib.load(path).predict(frame[FEATURES]),model.predict(frame[FEATURES]),rtol=0,atol=0)
    if checksum(args.data) != original_hash:
        raise RuntimeError('File du lieu da thay doi trong khi fit')
    metadata = dict(status='COMPLETED',n_samples=131,master_rows=132,excluded=['LHS03_036'],
        features=FEATURES,targets=TARGETS,sklearn_version=sklearn.__version__,
        estimator='ExtraTreesRegressor',n_estimators=trees,random_state=42,n_jobs=1,demo=not args.day_du,
        data_path=str(args.data.resolve()),data_sha256=original_hash,model_sha256=checksum(path),
        CV_run=run_cv,CV='KFold 5 shuffle seed42, exploratory' if run_cv else 'NOT_RUN',
        independent_holdout=False,scientific_QA='HOLD',CFD_executed=False,
        seconds=round(time.monotonic()-started,3),
        purpose='Lightweight demo, not final thesis model' if not args.day_du else 'New full-data presentation fit',
        script_sha256=checksum(Path(__file__)))
    with (output/'extra_trees_132_final.metadata.json').open('x',encoding='utf-8') as stream:
        json.dump(metadata,stream,ensure_ascii=False,indent=2,allow_nan=False)
    print('DA LUU MODEL:',path,flush=True)
    print('File 6 se tu tim model hoan tat moi nhat nay. Khong ghi de model goc.',flush=True)


if __name__ == '__main__':
    main()
