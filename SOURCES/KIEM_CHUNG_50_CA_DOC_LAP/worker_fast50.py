"""CFD kiem chung: TRAP, N=3, h=0.2, t=0.3, S=2.0049 mm, Re=3.34.

Chay that bang --execute. Giu quy trinh CFD/kiem toan cua du an.
Khong lay ket qua AI hoac ca cu gia lam ket qua CFD moi.
"""
import argparse
from datetime import datetime, timezone, timedelta
import importlib.util
import json
import os
from pathlib import Path
import re
import selectors
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import uuid

ROOT = Path(__file__).resolve().parent
LIB = ROOT/'TAI_NGUYEN_CFD'
HIST = LIB/'templates'
NCORES = 4
DESIGN = dict(case_id='VALID_TRAP_N3_H020_T030_S20049',shape='TRAP',N_baffles='3',
              Re='3.34',h_mm='0.2',t_mm='0.3',S_mm='2.0049',
              inlet_margin_mm='1.0',outlet_margin_mm='1.0')


def command(case,args,log,timeout):
    """Ghi log that va hien tien do tu OpenFOAM. Chi dung nhom tien trinh vua tao."""
    print('\nLENH:', ' '.join(map(str,args)), '\nLOG:',log,flush=True)
    shell = '. /opt/openfoam14/etc/bashrc >/dev/null 2>&1; exec stdbuf -oL -eL "$@"'
    started = last_report = time.monotonic()
    pending,last_time = '',None
    env = dict(os.environ,OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
    with log.open('xb') as stream:
        with subprocess.Popen(['bash','-c',shell,'validation',*map(str,args)],cwd=case,
            stdout=subprocess.PIPE,stderr=subprocess.STDOUT,bufsize=0,
            start_new_session=True,env=env) as process:
            try:
                with selectors.DefaultSelector() as selector:
                    selector.register(process.stdout,selectors.EVENT_READ)
                    while selector.get_map():
                        now = time.monotonic()
                        if now-started > timeout:
                            raise TimeoutError(f'Vuot {timeout}s: {args[0]}')
                        for key,_ in selector.select(timeout=1):
                            chunk = os.read(key.fileobj.fileno(),65536)
                            if not chunk:
                                selector.unregister(key.fileobj)
                                continue
                            stream.write(chunk)
                            stream.flush()
                            pending += chunk.decode('utf-8',errors='replace')
                            while '\n' in pending:
                                line,pending = pending.split('\n',1)
                                if re.match(r'^Time\s*=',line):
                                    last_time = line
                                if any(token in line for token in ('SIMPLE solution converged','FOAM FATAL','Mesh OK.','POC_AUDIT_COMPLETE')):
                                    print(line,flush=True)
                        if now-last_report >= 15:
                            free = min(shutil.disk_usage(BASE).free,shutil.disk_usage(ARCHIVE).free)
                            if free < 5*1024**3:
                                raise RuntimeError('Dung an toan: dung luong trong xuong duoi 5 GiB')
                            mem = next(int(line.split()[1]) for line in Path('/proc/meminfo').read_text().splitlines()
                                       if line.startswith('MemAvailable:'))
                            if mem < 512*1024:
                                raise RuntimeError('Dung an toan: RAM kha dung duoi 512 MiB')
                            print(f'PID {process.pid} | {now-started:.0f}s | {last_time or "dang xu ly"}',flush=True)
                            last_report = now
                returncode = process.wait(timeout=max(1,timeout-(time.monotonic()-started)))
            except BaseException:
                if process.poll() is None:
                    try:
                        os.killpg(process.pid,signal.SIGTERM)
                        process.wait(timeout=10)
                    except ProcessLookupError:
                        pass
                    except subprocess.TimeoutExpired:
                        os.killpg(process.pid,signal.SIGKILL)
                        process.wait(timeout=10)
                raise
    if returncode:
        raise RuntimeError(f'Lenh loi exit {returncode}: {log}')
    print(f'XONG: {args[0]} ({time.monotonic()-started:.1f}s)',flush=True)


def audited_scalar(case,field_time,log):
    """Cung native audit va nguong dong nhat toan tu nhu quy trinh goc."""
    command(case,[LIB/'native_bin/pocAudit','-case',case,'-fieldTime',field_time],log,300)
    lines = log.read_text().splitlines()
    audits = [json.loads(line[len('POC_AUDIT '):]) for line in lines if line.startswith('POC_AUDIT ')]
    if len(audits) != 1 or not any('POC_AUDIT_COMPLETE' in line for line in lines):
        raise RuntimeError('Native audit chua hoan tat')
    result = audits[0]
    tracer = result['tracer_in_advective_m3_s']
    keys = ('assembly_vs_flux_plus_bounded_Linf_m3_s','native_residual_plus_Ax_minus_b_Linf_m3_s',
            'matrix_flux_vs_physical_flux_Linf_m3_s','diffusive_flux_vs_snGrad_Linf_m3_s',
            'global_surface_theorem_error_m3_s')
    if tracer <= 0 or result['internal_C_change_Linf'] != 0 or any(abs(result[key])/tracer>1e-10 for key in keys):
        raise RuntimeError('Kiem toan dong nhat toan tu/flux khong dat')
    return result


def run_case(row):
    """Tao luoi -> dong chay -> scalar dong bang U/p -> 5 checkpoint -> kiem toan."""
    started = time.monotonic()
    name = row['case_id']
    if min(shutil.disk_usage(BASE).free,shutil.disk_usage(ARCHIVE).free) < 30*1024**3:
        raise RuntimeError('Can 30 GiB trong tren WSL va o ket qua')
    if not re.fullmatch(r'[A-Za-z0-9_-]+',name):
        raise ValueError('Case ID khong hop le')
    run = BASE/name
    run.mkdir()
    (run/'CASES').mkdir()
    shape,n = row['shape'],int(row['N_baffles'])
    re_,h,t,s = (float(row[k]) for k in ('Re','h_mm','t_mm','S_mm'))
    dictionary,meta,_ = generate(shape,n,re_,h,t,s,1.,1.)
    data = dict(case_id=name,shape=shape,n=n,layout='STAGGERED',Re=re_,h_mm=h,t_mm=t,S_mm=s)
    flow,actual = legacy.write_case(run,data)
    if actual != meta or (flow/'system/blockMeshDict').read_text() != dictionary:
        raise RuntimeError('Bo sinh luoi khong khop')
    for filename in ('fvSchemes','fvSolution','scalarTransport'):
        shutil.copy2(HIST/filename,flow/'system'/filename)
    (flow/'system/decomposeParDict').write_text(legacy.header('decomposeParDict')+
        f'numberOfSubdomains {NCORES}; method scotch;\n')
    (flow/'system/controlDict').write_text('''FoamFile { format ascii; class dictionary; object controlDict; }
application foamRun; solver incompressibleFluid; startFrom startTime; startTime 0;
stopAt endTime; endTime 1000; deltaT 1; writeControl timeStep; writeInterval 25;
purgeWrite 0; writeFormat ascii; writePrecision 14; writeCompression off; runTimeModifiable false;
''')
    print('[1/4] TAO LUOI VA KIEM TRA',flush=True)
    command(flow,['blockMesh'],run/'blockMesh.log',900)
    command(flow,['checkMesh'],run/'checkMesh.log',900)
    text = (run/'checkMesh.log').read_text(errors='replace')
    cells = re.search(r'(?m)^\s*cells:\s*(\d+)',text)
    if not cells or int(cells[1]) != meta['cells']:
        raise RuntimeError('Mesh cell count missing or inconsistent with frozen generator')
    mesh_quality_ok = 'Mesh OK.' in text
    # User explicitly requests every independent case be attempted. Keep the
    # actual checkMesh failure as a flag, never rewrite its log or loosen it.
    # Invalid topology/volumes remain unusable: record failure, continue queue.
    if not mesh_quality_ok and not mesh_can_attempt(text):
        raise RuntimeError('Mesh unusable: incomplete check or invalid topology/volumes')
    save_new(run/'MESH_QUALITY.json',dict(mesh_quality_ok=mesh_quality_ok,
        checkMesh_sha256=sha(run/'checkMesh.log'),
        disposition='PASS' if mesh_quality_ok else 'ATTEMPT_WITH_ORIGINAL_MESH_WARNING',
        original_mesh_and_thresholds_unchanged=True))
    if not mesh_quality_ok:
        print('QUALITY_WARNING: original checkMesh failed. Attempting diagnostic CFD with mesh_quality_ok=false.',flush=True)
    print('[2/4] GIAI DONG CHAY (co the mat nhieu thoi gian)',flush=True)
    command(flow,['decomposePar'],run/'decompose_flow.log',900)
    command(flow,['mpirun','--oversubscribe','-np',NCORES,'foamRun','-parallel',
                  '-solver','incompressibleFluid'],run/'flow.log',7200)
    flow_log = (run/'flow.log').read_text(errors='replace')
    flow_converged=bool(re.search(r'SIMPLE solution converged in\s+\d+\s+iterations',flow_log))
    if re.search(r'FOAM FATAL|\bnan\b|\binf\b',flow_log,re.I):
        raise RuntimeError('Flow failed or non-finite. No usable CFD comparison.')
    if not flow_converged:
        print('QUALITY_WARNING: flow convergence not met at existing 1000-iteration cap. Diagnostic CFD only.',flush=True)
    command(flow,['reconstructPar','-latestTime'],run/'reconstruct_flow.log',1800)
    times = sorted((path for path in flow.iterdir() if path.is_dir()
        and re.fullmatch(r'\d+(?:\.\d+)?',path.name) and float(path.name)>0),key=lambda path:float(path.name))
    if not times:
        raise RuntimeError('Thieu truong dong chay da reconstruct')
    ft = times[-1].name
    scalar = run/'scalar_case'
    scalar.mkdir()
    for part in ('0','constant','system'):
        shutil.copytree(flow/part,scalar/part)
    for field in ('U','p','phi'):
        shutil.copy2(flow/ft/field,scalar/'0'/field)
    frozen = {str(scalar/'0'/key):sha(scalar/'0'/key) for key in ('U','p','phi')}
    (scalar/'system/controlDict').write_text('''FoamFile { format ascii; class dictionary; object controlDict; }
application foamRun; solver functions; subSolver incompressibleFluid; subSolverTime 0;
startFrom startTime; startTime 0; stopAt endTime; endTime 1000; deltaT 1;
writeControl timeStep; writeInterval 1000; purgeWrite 0; writeFormat ascii; writePrecision 12;
writeCompression off; timeFormat general; timePrecision 6; runTimeModifiable false;
functions
{
    #includeFunc scalarTransport
    tailWriter
    {
        type            writeObjects;
        libs            ("libutilityFunctionObjects.so");
        objects         (C);
        writeOption     anyWrite;
        startTime       996;
        endTime         1000;
        executeControl  none;
        writeControl    timeStep;
        writeInterval   1;
    }
}
''')
    print('[3/4] GIAI VAN CHUYEN CHAT DAN, GIU DONG BANG U/p/phi',flush=True)
    command(scalar,['decomposePar'],run/'decompose_scalar.log',900)
    command(scalar,['mpirun','--oversubscribe','-np',NCORES,'foamRun','-parallel',
                    '-solver','functions'],run/'scalar.log',21600)
    text = (run/'scalar.log').read_text(errors='replace')
    if not re.search(r'(?m)^Time\s*=\s*1000s?\s*$',text) or not re.search(r'(?m)^End\s*$',text):
        raise RuntimeError('Scalar chua chay du 1000 buoc')
    if re.search(r'Solving for (?:Ux|Uy|Uz|U|p)\b|FOAM FATAL|\bnan\b|\binf\b',text,re.I):
        raise RuntimeError('Scalar loi hoac dong chay da bi thay doi')
    if any(sha(Path(key)) != value for key,value in frozen.items()):
        raise RuntimeError('Du lieu dong chay dong bang bi thay doi')
    print('[4/4] KIEM TOAN 5 CHECKPOINT CUOI VA TRICH MI/DeltaP',flush=True)
    retained = run/'retained_5_snapshots'
    retained.mkdir()
    snapshots,audits = [],[]
    for step in range(996,1001):
        for rank in range(NCORES):
            if not (scalar/f'processor{rank}'/str(step)/'C').is_file():
                raise RuntimeError(f'Thieu checkpoint {step}, rank {rank}')
        command(scalar,['reconstructPar','-time',str(step),'-fields','(C)'],run/f'reconstruct_{step}.log',1800)
        folder = scalar/str(step)
        for field in ('phi','p','U'):
            shutil.copy2(scalar/'0'/field,folder/field)
        pins = {str(folder/key):sha(folder/key) for key in ('C','phi','p')}
        checkpoint = retained/f'C_step_{step:04d}'
        shutil.copy2(folder/'C',checkpoint)
        audit = audited_scalar(scalar,str(step),retained/f'pocAudit_{step:04d}.log')
        if any(sha(Path(key)) != value for key,value in pins.items()) or sha(checkpoint) != pins[str(folder/'C')]:
            raise RuntimeError('Truong nghiem thay doi trong kiem toan')
        save_new(retained/f'audit_{step:04d}.json',dict(audit=audit,provenance_sha256=pins,
                                                       checkpoint_sha256=sha(checkpoint)))
        snapshots.append(checkpoint)
        audits.append(audit)
    ap = retained/'FINAL_NATIVE_MEASUREMENTS.json'
    save_new(ap,audits[-1])
    gates = gates_from_stored_audit(ap,scalar/'1000/C',snapshots)
    spec = importlib.util.spec_from_file_location('reader',LIB/'postprocessing_audit_poc_20261110/poc.py')
    reader = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reader)
    values = [reader.scalar_values(path.read_text(),int(audits[-1]['cells'])) for path in snapshots]
    delta = max(reader.delta(a,b)['delta_C_Linf'] for a,b in zip(values,values[1:]))
    measured = extract_mi_and_deltap(scalar,'1000')
    result = dict(case_id=name,design=row,MI_percent=measured['MI_percent'],
        DeltaP_Pa=measured['DeltaP_Pa'],conservation=audits[-1]['physical_balance_relative'],
        stationarity_max_Linf=delta,Cmin=audits[-1]['Cmin_all'],Cmax=audits[-1]['Cmax_all'],
        scalar_residual_L1_over_tracer_in=audits[-1]['Ax_minus_b_L1_over_tracer_in'],
        gates=gates,cells=int(cells[1]),flow_time=ft,flow_converged=flow_converged,
        mesh_quality_ok=mesh_quality_ok,scientific_QA='HOLD',
        native_geometry='NOT_VALID_FOR_N_GT_2',checkpoint_interrupt_recovery='NOT_VALIDATED',
        purgeWrite=5,elapsed_seconds_before_archive=time.monotonic()-started)
    save_new(run/'RESULT.json',result)
    return result,scalar


def mesh_can_attempt(text):
    """Skew/nonorthogonality warnings can be attempted, not invalid topology."""
    mandatory=('Boundary definition OK.','Cell to face addressing OK.',
               'Point usage OK.','Upper triangular ordering OK.',
               'Face vertices OK.','Number of regions: 1 (OK).',
               'Cell volumes OK.','Face pyramids OK.')
    minimum=re.search(r'Min volume\s*=\s*([-+]?(?:\d*\.?\d+)(?:[eE][-+]?\d+)?)',text)
    failures=re.findall(r'(?m)^\s*\*\*\*([^\n]+)',text)
    allowed=all(re.match(r'(?:Max skewness|Max non-orthogonality|Number of severely non-orthogonal)\b',
                         line.strip(),re.I) is not None for line in failures)
    return (all(part in text for part in mandatory) and minimum is not None
            and float(minimum[1])>0 and bool(re.search(r'(?m)^End\s*$',text))
            and 'Failed ' in text and bool(failures) and allowed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute',action='store_true',help='Thuc su chay CFD, co the mat nhieu gio')
    parser.add_argument('--cores',type=int,default=4)
    args = parser.parse_args()
    if not args.execute:
        print(json.dumps(DESIGN,indent=2))
        print('Them --execute --cores 4 de chay CFD kiem chung that.')
        return
    global BASE,ARCHIVE,NCORES,generate,legacy,save_new
    global sha,extract_mi_and_deltap,gates_from_stored_audit
    if not Path('/opt/openfoam14/etc/bashrc').is_file():
        raise RuntimeError('Can Ubuntu va OpenFOAM 14')
    if args.cores < 2 or args.cores > len(os.sched_getaffinity(0)):
        raise ValueError('So loi phai tu 2 den so CPU logic hien co')
    sys.path.insert(0,str(LIB))
    sys.dont_write_bytecode = True
    from nbaffle_doe_orchestrator import save_new
    from nbaffle_mesh_generator import generate,legacy
    from validation_orchestrator import extract_mi_and_deltap,sha
    from validation_qa_preflight import gates_from_stored_audit
    import run_lhs50_batch_2 as geometry_audit
    geometry_audit.batch.AUDIT = LIB/'native_bin/pocGeometryAuditV3'
    for executable in (LIB/'native_bin/pocAudit',geometry_audit.batch.AUDIT):
        if not os.access(executable,os.X_OK):
            raise RuntimeError('Thieu binary kiem toan: '+str(executable))
    parent = ROOT/'KET QUA'
    if parent.is_symlink():
        raise ValueError('KET QUA phai la thu muc that')
    row = DESIGN.copy()
    # Kiem tra hinh hoc truoc khi cap phat case va khoi dong lenh tinh.
    generate('TRAP',3,3.34,.2,.3,2.0049,1.,1.)
    native_parent = Path.home()/'MICROMIXER_RUNS'
    if native_parent.is_symlink():
        raise ValueError('Thu muc chay native khong duoc la symlink')
    native_parent.mkdir(exist_ok=True)
    stamp = datetime.now(timezone(timedelta(hours=7))).strftime('%Y%m%d_%H%M%S')
    ARCHIVE = parent/f'07_CFD_TRAP_N3_S20049_{stamp}_{uuid.uuid4().hex[:6]}'
    ARCHIVE.mkdir(parents=True,exist_ok=False)
    if min(shutil.disk_usage(native_parent).free,shutil.disk_usage(ARCHIVE).free) < 30*1024**3:
        raise RuntimeError('Can 30 GiB trong. Chua khoi dong CFD.')
    BASE = Path(tempfile.mkdtemp(prefix='TRAP_N3_S20049_',dir=native_parent))
    NCORES = args.cores
    save_new(ARCHIVE/'DAU_VAO.json',dict(design=row,native_working_directory=str(BASE),
        script_sha256=sha(Path(__file__)),cores=NCORES,
        note='Ca kiem chung theo thong so nguoi dung. Tao luoi/CFD moi. Khong sua du lieu goc.'))
    print('KET QUA:',ARCHIVE,'\nLOG DANG CHAY TAI:',BASE,flush=True)
    try:
        result,scalar = run_case(row)
        result['geometry_ok'] = geometry_audit.audit_geometry(scalar,row,scalar.parent/'geometry_v3.log')
        result['native_geometry_v3'] = 'PASS' if result['geometry_ok'] else 'UNVERIFIED'
        (scalar/(row['case_id']+'.foam')).touch(exist_ok=False)
        save_new(ARCHIVE/'TOM_TAT_CFD_VA_KIEM_TOAN.json',result)
    except (Exception,KeyboardInterrupt) as error:
        save_new(ARCHIVE/'LOI_CHAY.json',dict(error=repr(error),native_working_directory=str(BASE)))
        raise
    finally:
        # Khong goi archive()/cleanup()/controller xoa case cua du an cu.
        shutil.copytree(BASE,ARCHIVE/'CASE_VA_LOG')
    print('DA LUU KET QUA MOI. Scientific QA HOLD. Khong tu nap vao du lieu File 5.',flush=True)


if __name__ == '__main__':
    main()
