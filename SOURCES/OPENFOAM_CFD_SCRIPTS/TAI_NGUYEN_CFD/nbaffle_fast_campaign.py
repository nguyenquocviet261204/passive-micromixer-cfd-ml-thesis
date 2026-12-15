"""One full N7 gate then sequential native-WSL DoE; retain all evidence."""
import argparse,csv,importlib.util,json,math,os,re,shutil,subprocess,time
from pathlib import Path
from nbaffle_doe_orchestrator import audited_scalar,command,save_new,HIST
from nbaffle_mesh_generator import generate,legacy
from validation_orchestrator import extract_mi_and_deltap,sha
from validation_qa_preflight import gates_from_stored_audit

BASE=Path('/home/mr_viet/MICROMIXER_PROJECT/DOE_BATCH_FINAL')
ARCHIVE=Path('/mnt/d/MICROMIXER_PROJECT/DOE_FAST_BATCH_01')
DESIGNS=Path(__file__).parent/'doe_designs_after_trap_n5.csv'
NCORES=14

def prepare_rows():
    with DESIGNS.open(newline='',encoding='utf-8-sig') as f: rows=list(csv.DictReader(f))
    ids=[r['case_id'] for r in rows]
    if len(ids)!=13 or ids[1]!='DOE_TRAP_N7_01' or ids[2]!='DOE_TRAP_N7_02' or ids[-1]!='DOE_ROUND_N8_02' or len(set(ids))!=13:
        raise RuntimeError('Unexpected design list; refusing to launch')
    return rows[1:]

def run_case(row):
    started=time.monotonic();name=row['case_id']
    if shutil.disk_usage(BASE).free < 30*1024**3 or shutil.disk_usage(ARCHIVE).free < 30*1024**3:
        raise RuntimeError('Less than 30 GiB available; refusing to start next case')
    if not re.fullmatch(r'[A-Za-z0-9_-]+',name):raise ValueError('Invalid case ID')
    run=BASE/name
    if run.exists():raise RuntimeError('Existing run '+str(run))
    run.mkdir(); (run/'CASES').mkdir()
    shape=row['shape']; n=int(row['N_baffles']); re_=float(row['Re']);h=float(row['h_mm']);t=float(row['t_mm']);s=float(row['S_mm'])
    dct,meta,_=generate(shape,n,re_,h,t,s,float(row['inlet_margin_mm']),float(row['outlet_margin_mm']))
    data=dict(case_id=name,shape=shape,n=n,layout='STAGGERED',Re=re_,h_mm=h,t_mm=t,S_mm=s)
    flow,actual=legacy.write_case(run,data)
    if actual!=meta or (flow/'system/blockMeshDict').read_text()!=dct:raise RuntimeError('Generator mismatch')
    for f in ('fvSchemes','fvSolution','scalarTransport'):shutil.copy2(HIST/f,flow/'system'/f)
    (flow/'system/decomposeParDict').write_text(legacy.header('decomposeParDict')+f'numberOfSubdomains {NCORES}; method scotch;\n')
    (flow/'system/controlDict').write_text('''FoamFile { format ascii; class dictionary; object controlDict; }
application foamRun; solver incompressibleFluid; startFrom startTime; startTime 0;
stopAt endTime; endTime 1000; deltaT 1; writeControl timeStep; writeInterval 25;
purgeWrite 0; writeFormat ascii; writePrecision 14; writeCompression off; runTimeModifiable false;
''')
    command(flow,['blockMesh'],run/'blockMesh.log',900)
    command(flow,['checkMesh'],run/'checkMesh.log',900)
    mesh=(run/'checkMesh.log').read_text(errors='replace');cells=re.search(r'(?m)^\s*cells:\s*(\d+)',mesh)
    if 'Mesh OK.' not in mesh or not cells or int(cells[1])!=meta['cells']:raise RuntimeError('Mesh check failed')
    command(flow,['decomposePar'],run/'decompose_flow.log',900)
    command(flow,['mpirun','--oversubscribe','-np',NCORES,'foamRun','-parallel','-solver','incompressibleFluid'],run/'flow.log',7200)
    flog=(run/'flow.log').read_text(errors='replace')
    if not re.search(r'SIMPLE solution converged in\s+\d+\s+iterations',flog):raise RuntimeError('Flow not converged')
    command(flow,['reconstructPar','-latestTime'],run/'reconstruct_flow.log',1800)
    times=sorted((x for x in flow.iterdir() if x.is_dir() and re.fullmatch(r'\d+(?:\.\d+)?',x.name) and float(x.name)>0),key=lambda x:float(x.name))
    if not times:raise RuntimeError('Missing reconstructed flow')
    ft=times[-1].name
    scalar=run/'scalar_case';scalar.mkdir()
    for part in ('0','constant','system'):shutil.copytree(flow/part,scalar/part)
    for field in ('U','p','phi'):shutil.copy2(flow/ft/field,scalar/'0'/field)
    frozen={str(scalar/'0'/k):sha(scalar/'0'/k) for k in ('U','p','phi')}
    (scalar/'system/controlDict').write_text('''FoamFile { format ascii; class dictionary; object controlDict; }
application foamRun; solver functions; subSolver incompressibleFluid; subSolverTime 0;
startFrom startTime; startTime 0; stopAt endTime; endTime 1000; deltaT 1;
writeControl timeStep; writeInterval 1; purgeWrite 5; writeFormat ascii; writePrecision 12;
writeCompression off; timeFormat general; timePrecision 6; runTimeModifiable false;
functions
{
    #includeFunc scalarTransport
}
''')
    command(scalar,['decomposePar'],run/'decompose_scalar.log',900)
    command(scalar,['mpirun','--oversubscribe','-np',NCORES,'foamRun','-parallel','-solver','functions'],run/'scalar.log',21600)
    log=(run/'scalar.log').read_text(errors='replace')
    if not re.search(r'(?m)^Time\s*=\s*1000s?\s*$',log) or not re.search(r'(?m)^End\s*$',log):raise RuntimeError('Incomplete scalar')
    if re.search(r'Solving for (?:Ux|Uy|Uz|U|p)\b|FOAM FATAL|\bnan\b|\binf\b',log,re.I):raise RuntimeError('Scalar log invalid or flow changed')
    if any(sha(Path(k))!=v for k,v in frozen.items()):raise RuntimeError('Frozen flow input modified')
    snapshots=[]; audits=[];retained=run/'retained_5_snapshots';retained.mkdir()
    for i in range(996,1001):
        for rank in range(NCORES):
            if not (scalar/f'processor{rank}'/str(i)/'C').is_file():raise RuntimeError(f'Missing processor checkpoint {i}/{rank}')
        command(scalar,['reconstructPar','-time',str(i),'-fields','(C)'],run/f'reconstruct_{i}.log',1800)
        folder=scalar/str(i)
        if not (folder/'C').is_file():raise RuntimeError('Missing reconstructed C')
        for field in ('phi','p','U'):shutil.copy2(scalar/'0'/field,folder/field)
        pins={str(folder/k):sha(folder/k) for k in ('C','phi','p')}
        cp=retained/f'C_step_{i:04d}';shutil.copy2(folder/'C',cp)
        a=audited_scalar(scalar,str(i),retained/f'pocAudit_{i:04d}.log')
        if any(sha(Path(k))!=v for k,v in pins.items()) or sha(cp)!=pins[str(folder/'C')]:raise RuntimeError('Audit provenance failure')
        save_new(retained/f'audit_{i:04d}.json',{'audit':a,'provenance_sha256':pins,'checkpoint_sha256':sha(cp)})
        snapshots.append(cp);audits.append(a)
    ap=retained/'FINAL_NATIVE_MEASUREMENTS.json';save_new(ap,audits[-1])
    gates=gates_from_stored_audit(ap,scalar/'1000/C',snapshots)
    spec=importlib.util.spec_from_file_location('reader',Path(__file__).parent/'postprocessing_audit_poc_20261110/poc.py')
    reader=importlib.util.module_from_spec(spec);spec.loader.exec_module(reader)
    values=[reader.scalar_values(p.read_text(),int(audits[-1]['cells'])) for p in snapshots]
    delta=max(reader.delta(a,b)['delta_C_Linf'] for a,b in zip(values,values[1:]))
    m=extract_mi_and_deltap(scalar,'1000'); elapsed=time.monotonic()-started
    result={'case_id':name,'design':row,'MI_percent':m['MI_percent'],'DeltaP_Pa':m['DeltaP_Pa'],'conservation':audits[-1]['physical_balance_relative'],'stationarity_max_Linf':delta,'Cmin':audits[-1]['Cmin_all'],'Cmax':audits[-1]['Cmax_all'],'scalar_residual_L1_over_tracer_in':audits[-1]['Ax_minus_b_L1_over_tracer_in'],'gates':gates,'elapsed_seconds_before_archive':elapsed,'cells':int(cells[1]),'flow_time':ft,'scientific_QA':'HOLD','native_geometry':'NOT_VALID_FOR_N_GT_2','checkpoint_interrupt_recovery':'NOT_VALIDATED','purgeWrite':5}
    save_new(run/'RESULT.json',result)
    return result

def archive(run):
    dest=ARCHIVE/run.name
    if dest.exists():raise RuntimeError('Archive destination exists')
    if shutil.disk_usage(ARCHIVE).free < 20*1024**3:raise RuntimeError('Insufficient archive headroom; source retained')
    dest.mkdir()
    if any(p.is_symlink() for p in run.rglob('*')):raise RuntimeError('Symlink requires explicit preservation; no archive attempted')
    subprocess.run(['rsync','-rt','--no-p','--no-o','--no-g','--modify-window=1','--checksum',str(run)+'/',str(dest)+'/'],check=True,timeout=14400)
    p=subprocess.run(['rsync','-rt','--no-p','--no-o','--no-g','--modify-window=1','--checksum','--dry-run','--itemize-changes',str(run)+'/',str(dest)+'/'],capture_output=True,text=True,check=True,timeout=14400)
    if p.stdout.strip():raise RuntimeError('Archive verification mismatch: '+p.stdout[:500])
    save_new(run/'ARCHIVE_VERIFIED.json',{'destination':str(dest),'method':'rsync checksum dry-run verified','source_retained':True})

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--resume-after-n7',action='store_true')
    args=parser.parse_args()
    rows=prepare_rows()
    if args.resume_after_n7:
        if not BASE.is_dir() or not ARCHIVE.is_dir():raise RuntimeError('Existing campaign missing')
        run=BASE/'DOE_TRAP_N7_01'; dest=ARCHIVE/'DOE_TRAP_N7_01'
        result=json.loads((run/'RESULT.json').read_text())
        if result.get('case_id')!='DOE_TRAP_N7_01' or result.get('scientific_QA')!='HOLD' or result['elapsed_seconds_before_archive']>=7200 or result['gates']['conservation_ok'] is not True or result['gates']['stationarity_ok'] is not True:raise RuntimeError('N7 gate not met')
        for i in range(996,1001):
            for name in (f'C_step_{i:04d}',f'audit_{i:04d}.json'):
                if not (run/'retained_5_snapshots'/name).is_file():raise RuntimeError('Missing tail evidence '+name)
        if any(p.is_symlink() for p in run.rglob('*')):raise RuntimeError('Source contains symlink')
        p=subprocess.run(['rsync','-rt','--no-p','--no-o','--no-g','--modify-window=1','--checksum','--dry-run','--itemize-changes',str(run)+'/',str(dest)+'/'],capture_output=True,text=True,check=True,timeout=14400)
        if p.stdout.strip():raise RuntimeError('Archive content verification failed: '+p.stdout[:500])
        if any((BASE/r['case_id']).exists() or (ARCHIVE/r['case_id']).exists() for r in rows[1:]):raise RuntimeError('Remaining case path already exists; refuse overwrite')
        print('N7_CHECKSUM_VERIFIED; STARTING_11_CASES',flush=True)
        rows=rows[1:]
    else:
        if BASE.exists() or ARCHIVE.exists():raise RuntimeError('Fresh campaign paths required')
        BASE.mkdir(parents=True);ARCHIVE.mkdir(parents=True)
    for index,row in enumerate(rows):
        print('START',row['case_id'],flush=True)
        z=run_case(row);archive(BASE/row['case_id'])
        gate=z['gates']; passed=gate['conservation_ok'] is True and gate['stationarity_ok'] is True and z['elapsed_seconds_before_archive']<7200
        print('RESULT',json.dumps(z),'archive_verified',flush=True)
        if not args.resume_after_n7 and index==0 and not passed:
            print('GATE_FAILED: queue not started',flush=True);raise SystemExit(1)
        if not args.resume_after_n7 and index==0:print('GATE_PASSED bounds separately reported; scientific_QA HOLD',flush=True)
    print('CAMPAIGN_FINISHED',flush=True)

if __name__=='__main__':main()
