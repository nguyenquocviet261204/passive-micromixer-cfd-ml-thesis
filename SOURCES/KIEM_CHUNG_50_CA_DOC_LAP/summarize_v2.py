"""Aggregate genuine measured receipts only. No empty CFD cells replaced by zero."""
import csv
import json
from pathlib import Path
import os
import statistics
import math
from common import ROOT,sha,save,now


def metric_block(selected):
    out={'n':len(selected),'qualified_n':sum(r['qualified'] for r in selected),'metrics':{}}
    for prefix in ['MI','DeltaP']:
        errors=[r[prefix+'_error_signed'] for r in selected]
        if not all(math.isfinite(x) for x in errors):
            raise RuntimeError('Non-finite error, refusing to summarize')
        rates=[r[prefix+'_error_relative_percent'] for r in selected
               if r[prefix+'_error_relative_percent'] is not None]
        if errors:
            out['metrics'][prefix]=dict(MAE=statistics.mean(abs(x) for x in errors),
                RMSE=statistics.mean(x*x for x in errors)**.5,bias=statistics.mean(errors),
                maximum_absolute_error=max(abs(x) for x in errors),
                MAPE_percent=statistics.mean(rates) if rates else None,
                MAPE_defined_n=len(rates),MAPE_undefined_n=len(errors)-len(rates))
    return out


def group_metrics(rows):
    out={}
    for group in ['TIM_THIET_KE','DU_DOAN_THIET_KE','ALL']:
        selected=[r for r in rows if group=='ALL' or r['group']==group]
        out[group]={'all_measured':metric_block(selected),
                    'qualified_only':metric_block([r for r in selected if r['qualified']])}
    return out


def summarize():
    rows=[]
    for p in sorted((ROOT/'state/records').glob('V50_*.json')):
        d=json.loads(p.read_text())
        r,m=d['design'],d['result']
        folder=ROOT/'KET_QUA'/r['case_id']
        if sha(folder/(r['case_id']+'.zip'))!=d['archive']['zip_sha256']:
            raise RuntimeError('Archive integrity failure')
        row={k:r[k] for k in ['case_id','group','shape','N_baffles','h_mm','t_mm','S_mm',
                              'MI_pred_percent','DeltaP_pred_Pa']}
        row.update({k:m[k] for k in ['MI_percent','DeltaP_Pa','qualified','cells',
                                     'conservation','stationarity_max_Linf','Cmin','Cmax']})
        row.update({k:m['gates'][k] for k in ('conservation_ok','stationarity_ok','bounds_ok')})
        row['geometry_ok']=m['geometry_ok']
        row['operator_identity_ok']=m.get('operator_identity_ok',True)
        row['flow_converged']=m.get('flow_converged',True)
        row['run_order']=r['run_order']
        row['policy_version']=m.get('policy_version','ORIGINAL_STOP_ON_QA_FAILURE')
        for prefix,pred,actual in [('MI',r['MI_pred_percent'],m['MI_percent']),
                                   ('DeltaP',r['DeltaP_pred_Pa'],m['DeltaP_Pa'])]:
            row[prefix+'_error_signed']=pred-actual
            row[prefix+'_error_absolute']=abs(pred-actual)
            row[prefix+'_error_relative_percent']=100*abs(pred-actual)/abs(actual) if actual!=0 else None
        row['scientific_QA']='HOLD'
        rows.append(row)
    rows.sort(key=lambda r:r['run_order'])
    if not rows:
        return
    target=ROOT/'TONG_HOP_SAI_SO_V2.csv'
    temp=target.with_suffix('.csv.tmp')
    with temp.open('x',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
        f.flush()
        os.fsync(f.fileno())
    os.replace(temp,target)
    metrics=group_metrics(rows)
    save(ROOT/'state/ERROR_SUMMARY_V2.json',dict(updated_at=now(),completed=len(rows),
         grouped=metrics,note='All measured CFD comparisons are diagnostic, not independently accepted truth. Qualified-only subset reported separately. Purposive sample, no population confidence claim.'),replace=True)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(1,2,figsize=(12,4.5),layout='constrained')
    for ax,prefix,title in zip(axes,['MI','DeltaP'],['MI absolute error (percentage points)',
                                                                'Pressure drop absolute error (Pa)']):
        for group,color in [('TIM_THIET_KE','#1764ab'),('DU_DOAN_THIET_KE','#e08622')]:
            for qualified,marker,caption in [(True,'o','checks met'),(False,'x','flagged CFD')]:
                selected=[(i+1,r) for i,r in enumerate(rows)
                          if r['group']==group and r['qualified']==qualified]
                if selected:
                    ax.scatter([i for i,r in selected],[r[prefix+'_error_absolute'] for i,r in selected],
                               label=group+' / '+caption,color=color,s=35,marker=marker)
        ax.set(title=title,xlabel='Completed case index',ylabel='Absolute error')
        ax.spines[['top','right']].set_visible(False)
        ax.grid(axis='y',alpha=.2)
        if ax.collections:
            ax.legend(fontsize=8)
    fig.suptitle(f'Frozen AI vs computed CFD: all {len(rows)} cases shown, {sum(r["qualified"] for r in rows)} meet checks')
    fig.savefig(ROOT/'BIEU_DO_SAI_SO_V2.png',dpi=160)
    plt.close(fig)


if __name__=='__main__':
    summarize()
