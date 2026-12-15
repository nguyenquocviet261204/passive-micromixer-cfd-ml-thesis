"""N-baffle DoE draft with retained tail-five scalar audits, OpenFOAM 14.

1000 means 1000 frozen scalarTransport invocations at the *same actual flow
time*, not OpenFOAM time 1000. The last five invocations are individually
reconstructed and audited; these changes require end-to-end validation.
No Scientific QA promotion or training.
The original native audit's geometry section is invalid for N>2.
"""
import argparse,csv,importlib.util,json,math,os,re,shutil,subprocess,time
from pathlib import Path
from nbaffle_mesh_generator import generate,legacy
from validation_orchestrator import extract_mi_and_deltap,sha
from validation_qa_preflight import gates_from_stored_audit

HIST=Path('/home/mr_viet/MICROMIXER_TRI_AUTO_V2/state/EXP200__P2V1_E01_03_TRI_LF/warm/case/system')
NATIVE=Path('/home/mr_viet/MICROMIXER_PROJECT/bin/pocAudit')
FIELDS=('Shape','N','Re','h','t','S','DeltaP_Pa','MI_percent','conservation',
        'Cmin','Cmax','stationarity_max_Linf','conservation_pass','bounds_pass',
        'stationarity_pass','scientific_QA','provenance')

def command(case,args,log,timeout):
    bash='. /opt/openfoam14/etc/bashrc >/dev/null 2>&1; exec "$@"'
    with log.open('x') as f:
        p=subprocess.run(['bash','-c',bash,'doe',*map(str,args)],cwd=case,stdout=f,stderr=subprocess.STDOUT,
                         timeout=timeout,env=dict(os.environ,OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1'))
    if p.returncode:raise RuntimeError(f'{log}: command exit {p.returncode}')

def save_new(path,obj):
    with path.open('x',encoding='utf8') as f:json.dump(obj,f,indent=2,allow_nan=False);f.write('\n')

def numerical_times(case):
    return sorted((x for x in case.iterdir() if x.is_dir() and re.fullmatch(r'\d+(?:\.\d+)?',x.name) and float(x.name)>0),key=lambda x:float(x.name))

def audited_scalar(case,ft,log):
    command(case,[NATIVE,'-case',case,'-fieldTime',ft],log,300)
    lines=log.read_text().splitlines();items=[json.loads(x[len('POC_AUDIT '):]) for x in lines if x.startswith('POC_AUDIT ')]
    if len(items)!=1 or not any('POC_AUDIT_COMPLETE' in x for x in lines):raise RuntimeError('Incomplete native scalar audit')
    a=items[0];tracer=a['tracer_in_advective_m3_s']
    keys=('assembly_vs_flux_plus_bounded_Linf_m3_s','native_residual_plus_Ax_minus_b_Linf_m3_s','matrix_flux_vs_physical_flux_Linf_m3_s','diffusive_flux_vs_snGrad_Linf_m3_s','global_surface_theorem_error_m3_s')
    if tracer<=0 or a['internal_C_change_Linf']!=0 or any(abs(a[k])/tracer>1e-10 for k in keys):raise RuntimeError('Native flux/operator audit identity failed')
    return a

def cleanup_generated(case,ft):
    """Remove ONLY numeric intermediate times and processor dirs in own case.

    Cleanup discards checkpoint evidence and cannot establish stationarity.
    It is disabled by default; --cleanup is a separate explicit choice.
    """
    case=case.resolve(strict=True)
    targets=[p for p in case.iterdir() if p.is_dir() and not p.is_symlink() and
             (re.fullmatch(r'processor\d+',p.name) or (re.fullmatch(r'\d+(?:\.\d+)?',p.name) and p.name not in ('0',ft)))]
    for p in targets:
        if p.resolve().parent!=case:raise RuntimeError('Cleanup path escaped case')
    for p in targets:shutil.rmtree(p)
    return [p.name for p in targets]

def run_one(row,root,cores,cleanup):
    start=time.monotonic()
    name=row['case_id']
    if not re.fullmatch(r'[A-Za-z0-9_-]+',name):raise ValueError('Unsafe case ID')
    shape=row['shape'];n=int(row['N_baffles']);Re=float(row['Re']);h=float(row['h_mm']);t=float(row['t_mm']);S=float(row['S_mm'])
    # Margins are explicit proposal inputs, not validated physical QA criteria.
    dictionary,meta,_=generate(shape,n,Re,h,t,S,float(row['inlet_margin_mm']),float(row['outlet_margin_mm']))
    run=root/name
    if run.exists():raise FileExistsError(f'No overwrite: {run}')
    run.mkdir();(run/'CASES').mkdir();data=dict(case_id=name,shape=shape,n=n,layout='STAGGERED',Re=Re,h_mm=h,t_mm=t,S_mm=S)
    case,generated=legacy.write_case(run,data)
    if generated!=meta or (case/'system/blockMeshDict').read_text()!=dictionary:raise RuntimeError('Generator mismatch')
    for f in ('fvSchemes','fvSolution','scalarTransport'):shutil.copy2(HIST/f,case/'system'/f)
    (case/'system/decomposeParDict').write_text(legacy.header('decomposeParDict')+f'numberOfSubdomains {cores}; method scotch;\n')
    flow_control='''FoamFile { format ascii; class dictionary; object controlDict; }
application foamRun; solver incompressibleFluid; startFrom startTime; startTime 0;
stopAt endTime; endTime 1000; deltaT 1; writeControl timeStep; writeInterval 25;
purgeWrite 0; writeFormat ascii; writePrecision 14; writeCompression off; runTimeModifiable false;
'''
    (case/'system/controlDict').write_text(flow_control)
    command(case,['blockMesh'],run/'blockMesh.log',900);command(case,['checkMesh'],run/'checkMesh.log',900)
    mesh=(run/'checkMesh.log').read_text(errors='replace');cells=re.search(r'(?m)^\s*cells:\s*(\d+)',mesh)
    if 'Mesh OK.' not in mesh or not cells or int(cells[1])!=meta['cells']:raise RuntimeError('Mesh QA failed')
    command(case,['decomposePar'],run/'decompose.log',900)
    command(case,['mpirun','--oversubscribe','-np',cores,'foamRun','-parallel','-solver','incompressibleFluid'],run/'flow.log',7200)
    flow=(run/'flow.log').read_text(errors='replace')
    if not re.search(r'SIMPLE solution converged in\s+\d+\s+iterations',flow):raise RuntimeError('Flow did not report convergence')
    command(case,['reconstructPar','-latestTime'],run/'reconstruct_flow.log',1800)
    ts=numerical_times(case)
    if not ts:raise RuntimeError('Reconstructed flow missing')
    ft=ts[-1].name
    for key in ('U','p','phi'):
        if not (case/ft/key).is_file():raise RuntimeError('Missing reconstructed flow '+key)
    # Actual frozen flow time is preserved; the scalar field is initialized from
    # each processor's corresponding original C, without solving U or p again.
    for rank in range(cores):
        proc=case/f'processor{rank}';target=proc/ft
        if not all((target/k).is_file() for k in ('U','p','phi')):raise RuntimeError('Missing processor frozen flow')
        shutil.copy2(proc/'0/C',target/'C')
    for k in ('controlDict','scalarTransport'):shutil.copy2(HIST/k,case/'system'/k)
    frozen={str(case/ft/k):sha(case/ft/k) for k in ('U','p','phi')}
    processor_frozen={str(case/f'processor{rank}'/ft/k):sha(case/f'processor{rank}'/ft/k)
                      for rank in range(cores) for k in ('U','p','phi')}
    retained=run/'retained_5_snapshots';retained.mkdir()
    snapshots=[];audits=[]
    # Each invocation may itself use historical nCorr; not a physical time step.
    for i in range(1,1001):
        log=run/f'scalar_{i:04d}.log'
        command(case,['mpirun','--oversubscribe','-np',cores,'foamPostProcess','-parallel','-func','scalarTransport','-time',ft],log,900)
        s=log.read_text(errors='replace')
        if not re.search(r'Solving for C, Initial residual',s) or re.search(r'Solving for (?:Ux|Uy|Uz|U|p)\b|FOAM FATAL|\bnan\b|\binf\b',s,re.I):raise RuntimeError('Invalid scalar-only log')
        if i%25==0:print(f'{name}: scalar invocation {i}/1000',flush=True)
        if i>=996:
            rlog=run/f'reconstruct_scalar_{i:04d}.log'
            command(case,['reconstructPar','-time',ft,'-fields','(C)'],rlog,1800)
            text=rlog.read_text(errors='replace')
            if not re.search(r'(?m)^Time\s*=\s*'+re.escape(ft)+r's?\s*$',text) or not re.search(r'(?m)^\s*C\s*$',text) or not re.search(r'(?m)^End\s*$',text):
                raise RuntimeError('Scalar reconstruction did not contain expected C')
            if any(sha(Path(k))!=v for k,v in frozen.items()):raise RuntimeError('Reconstructed flow fields changed')
            pins={str(case/ft/k):sha(case/ft/k) for k in ('C','phi')}
            for k in ('points','faces','owner','neighbour','boundary'):pins[str(case/'constant/polyMesh'/k)]=sha(case/'constant/polyMesh'/k)
            cp=retained/f'C_step_{i:04d}'
            with (case/ft/'C').open('rb') as src,cp.open('xb') as dst:
                shutil.copyfileobj(src,dst);dst.flush();os.fsync(dst.fileno())
            if sha(cp)!=pins[str(case/ft/'C')]:raise RuntimeError('Checkpoint copy mismatch')
            audit=audited_scalar(case,ft,retained/f'pocAudit_{i:04d}.log')
            if any(sha(Path(k))!=v for k,v in pins.items()):raise RuntimeError('Audit inputs changed')
            save_new(retained/f'audit_{i:04d}.json',dict(audit=audit,provenance_sha256=pins,checkpoint_sha256=sha(cp)))
            snapshots.append(cp);audits.append(audit)
    if any(sha(Path(k))!=v for k,v in processor_frozen.items()):raise RuntimeError('A processor frozen flow field changed')
    if len(snapshots)!=5:raise RuntimeError('Five consecutive scalar snapshots required')
    audit=audits[-1]
    audit_path=retained/'FINAL_NATIVE_MEASUREMENTS.json';save_new(audit_path,audit)
    gate=gates_from_stored_audit(audit_path,case/ft/'C',snapshots)
    src=Path(__file__).parent/'postprocessing_audit_poc_20261110/poc.py'
    spec=importlib.util.spec_from_file_location('doe_poc_reader',src);reader=importlib.util.module_from_spec(spec);spec.loader.exec_module(reader)
    values=[reader.scalar_values(p.read_text(),int(audit['cells'])) for p in snapshots]
    delta=max(reader.delta(a,b)['delta_C_Linf'] for a,b in zip(values,values[1:]))
    metrics=extract_mi_and_deltap(case,ft)
    result=dict(case_id=name,shape=shape,N=n,Re=Re,h=h,t=t,S=S,DeltaP_Pa=metrics['DeltaP_Pa'],MI_percent=metrics['MI_percent'],
        flow_time=ft,scalar_invocations=1000,scalar_field_time=ft,conservation=audit['physical_balance_relative'],
        Cmin=audit['Cmin_all'],Cmax=audit['Cmax_all'],scalar_residual_L1_over_tracer_in=audit['Ax_minus_b_L1_over_tracer_in'],
        stationarity_max_Linf=delta,conservation_pass=gate['conservation_ok'],bounds_pass=gate['bounds_ok'],
        stationarity_pass=gate['stationarity_ok'],scientific_QA='HOLD',
        native_geometry='NOT_VALID_FOR_N_GT_2',audit_input_sha256=pins,processor_frozen_sha256=processor_frozen)
    save_new(run/'RESULT.json',result)
    # Cleanup intentionally occurs only after result persistence, and only if
    # explicitly requested by the future operator. Never clean failed cases.
    if cleanup:save_new(run/'CLEANUP_RECORD.json',{'removed':cleanup_generated(case,ft),'recoverable':False})
    save_new(run/'EXECUTION_TIMING.json',{'elapsed_seconds':time.monotonic()-start,'cleanup_requested':cleanup})
    return result

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--designs',type=Path,required=True);ap.add_argument('--root',type=Path,required=True)
    ap.add_argument('--cores',type=int,default=10);ap.add_argument('--execute',action='store_true');ap.add_argument('--cleanup',action='store_true')
    a=ap.parse_args()
    if a.cores<2:raise ValueError('MPI requires >=2 cores')
    if hasattr(os,'sched_getaffinity') and a.cores>len(os.sched_getaffinity(0)):raise ValueError('MPI cores exceed available logical CPUs')
    if not a.execute:print('DRAFT: no execution without --execute; actual scalar field time remains the converged flow time.');return
    if not HIST.is_dir() or not NATIVE.is_file():raise FileNotFoundError('Required verified historical tools missing')
    root=a.root.resolve()
    if root.exists():raise FileExistsError('Use a new dedicated run root')
    root.mkdir(parents=True)
    with a.designs.open(newline='',encoding='utf-8-sig') as f:rows=list(csv.DictReader(f))
    ids=[r['case_id'] for r in rows]
    if len(ids)!=len(set(ids)):raise ValueError('Duplicate design IDs')
    failures=0
    with (root/'DOE_RESULTS.csv').open('x',newline='',encoding='utf8') as f:
        writer=csv.DictWriter(f,fieldnames=FIELDS);writer.writeheader();f.flush();os.fsync(f.fileno())
        for row in rows:
            started=time.monotonic()
            try:
                z=run_one(row,root,a.cores,a.cleanup)
                writer.writerow(dict(Shape=z['shape'],N=z['N'],Re=z['Re'],h=z['h'],t=z['t'],S=z['S'],
                    DeltaP_Pa=z['DeltaP_Pa'],MI_percent=z['MI_percent'],scientific_QA='HOLD',
                    conservation=z['conservation'],Cmin=z['Cmin'],Cmax=z['Cmax'],stationarity_max_Linf=z['stationarity_max_Linf'],
                    conservation_pass=z['conservation_pass'],bounds_pass=z['bounds_pass'],stationarity_pass=z['stationarity_pass'],
                    provenance=z['case_id']+'/RESULT.json'))
                f.flush();os.fsync(f.fileno())
                print(f"COMPLETED {row['case_id']} seconds={time.monotonic()-started:.1f} scientific_QA=HOLD",flush=True)
            except Exception as e:
                failures+=1
                print(f"ERROR {row['case_id']}: {e}",flush=True)
    if failures:raise SystemExit(1)

if __name__=='__main__':main()
