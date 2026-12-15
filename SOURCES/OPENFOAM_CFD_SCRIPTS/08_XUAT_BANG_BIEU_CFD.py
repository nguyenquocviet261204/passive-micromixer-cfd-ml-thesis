"""Xuat CSV va bieu do tu CFD DA HOAN TAT. Khong chay solver, khong tu cho.

Chi chay khi nguoi dung bao CFD xong. Can TOM_TAT_CFD_VA_KIEM_TOAN.json.
"""
import argparse
from collections import defaultdict
import csv
from datetime import datetime,timezone,timedelta
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import uuid

ROOT = Path(__file__).resolve().parent
NUMBER = r'[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?'
TIME = re.compile(r'^Time\s*=\s*('+NUMBER+r')s?\s*$')
SOLVE = re.compile(r'Solving for (\w+), Initial residual = ('+NUMBER+r'), '
                   r'Final residual = ('+NUMBER+r'), No Iterations (\d+)')


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def solver_records(path,case_id,stage):
    """Moi dong la mot lan giai tuyen tinh that. Khong goi Time la thoi gian vat ly."""
    current = None
    counts = defaultdict(int)
    rows = []
    with path.open(encoding='utf-8',errors='replace') as stream:
        for line_number,line in enumerate(stream,1):
            match = TIME.match(line.strip())
            if match:
                current = float(match[1])
            match = SOLVE.search(line)
            if not match:
                if 'Solving for ' in line:
                    raise ValueError(f'Dong solver khong doc duoc tai {path}:{line_number}')
                continue
            if current is None:
                raise ValueError(f'Khong co moc Time truoc solver tai {path}:{line_number}')
            field,initial,final,iterations = match.groups()
            initial,final = float(initial),float(final)
            if not all(math.isfinite(value) and value >= 0 for value in (initial,final)):
                raise ValueError('Residual khong hop le')
            counts[(current,field)] += 1
            rows.append(dict(case_id=case_id,stage=stage,step=current,field=field,
                solve_index=counts[(current,field)],initial_residual=initial,final_residual=final,
                linear_iterations=int(iterations),source_log=path.name,source_line=line_number))
    if not rows:
        raise ValueError('Khong co residual that trong '+str(path))
    return rows


def table(name,records):
    columns = list(records[0])
    return dict(name=name,columns=columns,rows=[[record.get(key) for key in columns] for record in records])


def collect(run):
    result_path = run/'TOM_TAT_CFD_VA_KIEM_TOAN.json'
    if not result_path.is_file():
        raise RuntimeError('CFD/kiem toan chua hoan tat. Chua xuat bang ket qua cuoi.')
    result,info = load(result_path),load(run/'DAU_VAO.json')
    case_id = result['case_id']
    native = Path(info['native_working_directory'])/case_id
    case = native if (native/'retained_5_snapshots').is_dir() else run/'CASE_VA_LOG'/case_id
    flow_log,scalar_log = case/'flow.log',case/'scalar.log'
    for log in (flow_log,scalar_log):
        text = log.read_text(errors='replace')
        if not re.search(r'(?m)^End\s*$',text) or 'FOAM FATAL' in text:
            raise ValueError('Log chua ket thuc thanh cong: '+str(log))
    flow = solver_records(flow_log,case_id,'flow')
    scalar = solver_records(scalar_log,case_id,'scalar')
    d,gates = result['design'],result['gates']
    summary = dict(case_id=case_id,shape=d['shape'],N_baffles=int(d['N_baffles']),
        Re=float(d['Re']),h_mm=float(d['h_mm']),t_mm=float(d['t_mm']),S_mm=float(d['S_mm']),
        cells=int(result['cells']),flow_iterations=max(row['step'] for row in flow),
        MI_percent=float(result['MI_percent']),DeltaP_Pa=float(result['DeltaP_Pa']),
        Cmin=float(result['Cmin']),Cmax=float(result['Cmax']),
        physical_balance_relative=float(result['conservation']),
        stationarity_max_Linf=float(result['stationarity_max_Linf']),
        scalar_residual_L1_over_tracer_in=float(result['scalar_residual_L1_over_tracer_in']),
        conservation_ok=gates.get('conservation_ok'),stationarity_ok=gates.get('stationarity_ok'),
        bounds_ok=gates.get('bounds_ok'),geometry_ok=result.get('geometry_ok'),
        scientific_QA=result['scientific_QA'],source_json=result_path.name)
    checkpoints,sources = [],[result_path,run/'DAU_VAO.json',flow_log,scalar_log]
    for step in range(996,1001):
        path = case/'retained_5_snapshots'/f'audit_{step:04d}.json'
        audit = load(path)['audit']
        checkpoints.append(dict(case_id=case_id,step=step,cells=int(audit['cells']),
            Cmin=float(audit['Cmin_all']),Cmax=float(audit['Cmax_all']),
            physical_balance_relative=float(audit['physical_balance_relative']),
            scalar_residual_L1_over_tracer_in=float(audit['Ax_minus_b_L1_over_tracer_in']),
            source_json=path.name))
        sources.append(path)
    if checkpoints[-1]['Cmin'] != summary['Cmin'] or checkpoints[-1]['Cmax'] != summary['Cmax']:
        raise ValueError('Tong hop khong khop kiem toan checkpoint cuoi')
    qa = [dict(test='Conservation',value=summary['physical_balance_relative'],
               comparison='<',limit=1e-6,unit='dimensionless',reported_pass=gates.get('conservation_ok')),
          dict(test='Stationarity',value=summary['stationarity_max_Linf'],
               comparison='<',limit=1e-5,unit='concentration',reported_pass=gates.get('stationarity_ok')),
          dict(test='Cmin',value=summary['Cmin'],comparison='>=',limit=0.,unit='concentration',
               reported_pass=gates.get('bounds_ok')),
          dict(test='Cmax',value=summary['Cmax'],comparison='<=',limit=1.,unit='concentration',
               reported_pass=gates.get('bounds_ok'))]
    tables = [table('KET_QUA_CFD.csv',[summary]),table('HOI_TU_DONG_CHAY.csv',flow),
              table('HOI_TU_HOA_TRON.csv',scalar),table('KIEM_TOAN_5_CHECKPOINT.csv',checkpoints),
              table('TRANG_THAI_KIEM_TOAN.csv',qa)]
    for item in tables:
        for row in item['rows']:
            if any(isinstance(value,float) and not math.isfinite(value) for value in row):
                raise ValueError('Gia tri khong huu han, khong thay bang 0')
    return dict(tables=tables),flow,scalar,checkpoints,sources,case


def windows_path(path):
    if os.name == 'nt':
        return str(path)
    return subprocess.check_output(['wslpath','-w',str(path.resolve())],text=True).strip()


def export_csv(payload_path,output):
    node = Path(r'C:\Users\Mr. Viet\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin\node.exe') if os.name == 'nt' else Path('/mnt/c/Users/Mr. Viet/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node.exe')
    helper = ROOT/'TAI_NGUYEN_XUAT/export_csv.mjs'
    subprocess.run([str(node),windows_path(helper),windows_path(payload_path),windows_path(output)],
                   check=True,timeout=180)


def verify_csv(payload,output):
    for item in payload['tables']:
        with (output/item['name']).open(encoding='utf-8-sig',newline='') as stream:
            actual = list(csv.reader(stream))
        if actual[0] != item['columns'] or len(actual)-1 != len(item['rows']):
            raise ValueError('CSV sai cot/so dong: '+item['name'])
        for saved,original in zip(actual[1:],item['rows']):
            for text,value in zip(saved,original):
                expected = '' if value is None else ('TRUE' if value else 'FALSE') if isinstance(value,bool) else str(value)
                if isinstance(value,(int,float)) and not isinstance(value,bool):
                    if float(text) != value:
                        raise ValueError('CSV thay doi gia tri so')
                elif text != expected:
                    raise ValueError('CSV thay doi gia tri chu/trang')


def plots(output,flow,scalar,checkpoints):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    colors = ['#233B50','#336B87','#A5793F','#9D5C2E']
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10})
    def grouped(records,field,key):
        groups = defaultdict(list)
        for row in records:
            if row['field'] == field:
                groups[row['step']].append(row[key])
        return sorted((step,max(values)) for step,values in groups.items())
    def curve(ax,points,**kwargs):
        positive = [(x,y) for x,y in points if y>0]
        if positive:
            ax.semilogy(*zip(*positive),**kwargs)
    fig,axes = plt.subplots(1,2,figsize=(12,4.8),layout='constrained')
    for field,color in zip(('Ux','Uy','Uz','p'),colors):
        curve(axes[0],grouped(flow,field,'initial_residual'),label=field,color=color,lw=1.2)
    axes[0].set(title='Hội tụ dòng chảy',xlabel='Bước lặp',ylabel='Số dư ban đầu (thang log)')
    curve(axes[1],grouped(scalar,'C','initial_residual'),label='Ban đầu',color=colors[0],lw=1.2)
    curve(axes[1],grouped(scalar,'C','final_residual'),label='Sau giải tuyến tính',color=colors[2],lw=1.2)
    axes[1].set(title='Hội tụ vận chuyển chất dẫn',xlabel='Bước scalar',ylabel='Số dư C lớn nhất mỗi bước (thang log)')
    for ax in axes:
        ax.grid(axis='y',alpha=.2)
        ax.legend(frameon=False)
    fig.suptitle('CFD hình thang  N=3, h=0,2 mm, t=0,3 mm, S=2,0049 mm',fontsize=12)
    for suffix in ('png','svg'):
        fig.savefig(output/f'HOI_TU_FLOW_SCALAR.{suffix}',dpi=220,bbox_inches='tight')
    plt.close(fig)
    steps = [row['step'] for row in checkpoints]
    fig,axes = plt.subplots(1,2,figsize=(12,4.6),layout='constrained')
    axes[0].plot(steps,[row['physical_balance_relative'] for row in checkpoints],'o-',color=colors[0],label='Đo từ trường nghiệm')
    axes[0].axhline(1e-6,color=colors[2],ls='--',label='Ngưỡng kiểm tra 10⁻⁶')
    axes[0].set_yscale('symlog',linthresh=1e-12)
    axes[0].set(title='Sai số bảo toàn tương đối',xlabel='Checkpoint',ylabel='Giá trị không thứ nguyên (symlog)')
    axes[1].plot(steps,[row['Cmin'] for row in checkpoints],'o-',label='C nhỏ nhất',color=colors[0])
    axes[1].plot(steps,[row['Cmax'] for row in checkpoints],'s-',label='C lớn nhất',color=colors[2])
    axes[1].axhline(0,color='#777777',ls='--',lw=.8)
    axes[1].axhline(1,color='#777777',ls='--',lw=.8)
    axes[1].set(title='Giới hạn nồng độ',xlabel='Checkpoint',ylabel='C (không thứ nguyên)')
    for ax in axes:
        ax.set_xticks(steps)
        ax.grid(axis='y',alpha=.2)
        ax.legend(frameon=False,fontsize=9)
    fig.suptitle('Kiểm toán 5 checkpoint cuối. Scientific QA HOLD.',fontsize=12)
    for suffix in ('png','svg'):
        fig.savefig(output/f'KIEM_TOAN_5_CHECKPOINT.{suffix}',dpi=220,bbox_inches='tight')
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',type=Path,help='Thu muc 07_CFD_...; mac dinh lan moi nhat')
    args = parser.parse_args()
    if args.run:
        run = args.run.resolve()
    else:
        candidates = list((ROOT/'KET QUA').glob('07_CFD_TRAP_N3_S20049_*'))
        if not candidates:
            raise RuntimeError('Chua co ca CFD kiem chung')
        run = max(candidates,key=lambda path:path.name)
    # Thu thap day du truoc khi tao thu muc xuat. Khong cho, khong chay lai CFD.
    payload,flow,scalar,checkpoints,sources,case = collect(run)
    stamp = datetime.now(timezone(timedelta(hours=7))).strftime('%Y%m%d_%H%M%S')
    output = run/f'BANG_BIEU_{stamp}_{uuid.uuid4().hex[:6]}'
    output.mkdir(exist_ok=False)
    payload_path = output/'DU_LIEU_XUAT.json'
    payload_path.write_text(json.dumps(payload,ensure_ascii=False,allow_nan=False),encoding='utf-8')
    export_csv(payload_path,output)
    verify_csv(payload,output)
    plots(output,flow,scalar,checkpoints)
    manifest = dict(status='COMPLETED',case=str(case),CFD_executed_by_exporter=False,
        sources=[dict(path=str(path),sha256=sha(path)) for path in sources],
        outputs=[dict(file=path.name,sha256=sha(path)) for path in sorted(output.iterdir()) if path.is_file()],
        definitions=dict(step='OpenFOAM iteration/pseudo-step, not elapsed wall-clock time',
            scalar_plot='Maximum residual over linear solves for each scalar step',
            zeros='Zero residuals retained in CSV, omitted from logarithmic plot',
            scientific_QA='HOLD. Numerical checks are not full physical validation.'))
    (output/'XUAT_HOAN_TAT.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    print('DA XUAT 5 CSV VA 2 BIEU DO PNG/SVG:',output,flush=True)


if __name__ == '__main__':
    main()
