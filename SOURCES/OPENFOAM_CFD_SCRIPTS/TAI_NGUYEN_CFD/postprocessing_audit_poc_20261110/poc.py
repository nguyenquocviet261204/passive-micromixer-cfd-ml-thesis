"""One frozen historical case only. Native matrix ASSEMBLY, never a CFD solve.

All original case files are SHA-pinned before/after. Temporary compilation is
isolated; the native reader disables function objects and performs no writes.
"""
import array,collections,csv,hashlib,json,math,os,re,shutil,subprocess,sys,tempfile,time
from pathlib import Path

WORK=Path(__file__).resolve().parent;BASE=WORK.parents[1]
PREV=BASE/'outputs/MICROMIXER_DATA_QA_USE_02_20261110'
OUT=BASE/'outputs/MICROMIXER_POSTPROCESS_AUDIT_POC_01_20261110'
SELECTED='EXP200__P2V1_E03_09_TRAP_LF'
PINS={}

def need(ok,reason):
    if not ok:raise RuntimeError(reason)

def safe(path):
    p=Path(path).absolute()
    need(not any('blind'in x.lower()for x in p.parts)and '..'not in p.parts,'Forbidden path')
    need(p.is_file(),'Missing source '+str(p))
    need(not any(x.is_symlink()for x in (p,*p.parents)),'Symlink source rejected')
    return p

def sha(path):
    p=safe(path);s=p.stat()
    with p.open('rb')as f:h=hashlib.file_digest(f,'sha256').hexdigest()
    need((s.st_size,s.st_mtime_ns)==(p.stat().st_size,p.stat().st_mtime_ns),'Changed while hashing')
    if str(p)in PINS:need(PINS[str(p)]==h,'Source changed '+str(p))
    PINS[str(p)]=h;return h

def read(path):
    p=safe(path);sha(p);return p.read_text(encoding='utf-8-sig')
def js(p):return json.loads(read(p))
def save(name,z):
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/name).write_text(json.dumps(z,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

def selection():
    rows=list(csv.DictReader(read(PREV/'CANDIDATES_EXPLORATORY_166.csv').splitlines()))
    screened=[r for r in rows if r['strict_bounds_screen']=='WITHIN_BENCHMARK_BOUND_ON_RETAINED_SAMPLES']
    need(len(screened)==115,'Frozen screened population changed')
    eligible=sorted((r for r in screened if r['shape']in ('TRAP','TRI')),key=lambda r:(-float(r['Re']),r['run_id']))
    need(eligible and eligible[0]['run_id']==SELECTED,'PoC selection changed; no automatic second case')
    return eligible[0],dict(screened_population=115,eligible_TRAP_TRI=len(eligible),
        rule='Maximum Re among screened TRAP/TRI, lexicographic run_id tie break',
        ties_at_maximum=[r['run_id']for r in eligible if float(r['Re'])==float(eligible[0]['Re'])])

def scalar_values(s,n):
    need(re.search(r'class\s+volScalarField\s*;',s)is not None,'Not a volScalarField')
    dm=re.search(r'dimensions\s*\[([^\]]*)\]\s*;',s)
    need(dm is not None,'C dimensions missing')
    dims=list(map(float,dm[1].split())) if dm[1].split() else [0.]*7
    need(dims==[0.]*7,'Wrong C dimensions')
    m=re.search(r'internalField\s+nonuniform\s+List<scalar>\s+(\d+)\s*\((.*?)\)\s*;',s,re.S)
    if m:
        need(int(m[1])==n,'Wrong C addressing')
        a=array.array('d',map(float,m[2].split()))
    else:
        m=re.search(r'internalField\s+uniform\s+([^;]+);',s)
        need(m is not None,'C field missing');a=array.array('d',[float(m[1])])*n
    need(len(a)==n and all(math.isfinite(v)for v in a),'Invalid C values')
    return a

def delta(a,b,threshold=1e-5):
    need(len(a)==len(b)and len(a)>0,'Delta array mismatch')
    maximum=0.;count=0
    for x,y in zip(a,b):
        need(math.isfinite(x)and math.isfinite(y),'Nonfinite checkpoint')
        v=abs(x-y);maximum=max(maximum,v);count+=v>threshold
    return dict(delta_C_Linf=maximum,cells_delta_above_1e5=count)

def last_five(history):
    need(len(history)>=5,'Fewer than five actual history entries')
    z=history[-5:]
    need(all('C_field'in r and 'C_sha256'in r for r in z),'Missing checkpoint locator/hash')
    need(len({r['C_field']for r in z})==5,'Duplicated checkpoint locator')
    need(len({r['C_sha256']for r in z})==5,'Duplicate checkpoint bytes not independent observations')
    return z

def geometry(native,r):
    h,t,S=[float(r[k])*1e-3 for k in ['h_mm','t_mm','S_mm']]
    expected_angle=math.degrees(math.atan2(h,.375*t))
    results=[];profiles=[]
    for i,b in enumerate(native['baffles']):
        c=.0155+i*S
        params=dict(h_m=(b['h_m'],h),t_m=(b['t_m'],t),tip_width_m=(b['tip_width_m'],.25*t),
            center_x_m=(b['center_x_m'],c),left_ramp_angle_deg=(b['left_ramp_angle_deg'],expected_angle),
            right_ramp_angle_deg=(b['right_ramp_angle_deg'],expected_angle))
        results.append(dict(attachment=b['attachment'],**{k:dict(measured=a,design=e,relative_error=abs(a-e)/abs(e))for k,(a,e)in params.items()}))
        deviations=[]
        for x,y in b['profile_xy_depth_m']:
            d=abs(x-c)
            expected=h if d<=.125*t else h*max(0.,min(1.,(.5*t-d)/(.375*t)))
            deviations.append(abs(y-expected))
        profiles.append(dict(attachment=b['attachment'],points=len(deviations),max_profile_error_m=max(deviations),
            max_profile_error_over_h=max(deviations)/h))
    gap=dict(measured_m=native['S_m'],design_m=S,relative_error=abs(native['S_m']-S)/S)
    maxerr=max([gap['relative_error']]+[z[k]['relative_error']for z in results for k in ['h_m','t_m','tip_width_m','center_x_m','left_ramp_angle_deg','right_ramp_angle_deg']])
    return dict(baffles=results,S=gap,profile_checks=profiles,max_dimension_or_angle_relative_error=maxerr,
        dimension_angle_screen='PASS'if maxerr<=1e-4 else 'FAIL',
        profile_screen='PASS'if max(x['max_profile_error_over_h']for x in profiles)<=1e-4 else 'FAIL',
        angle_definition='Acute ramp angle relative to channel x axis, expected atan(h/(3t/8)); TRAP_V2 tip width t/4',
        tolerance_relative=1e-4,scope='Actual boundary profile only; not independent-grid/whole-volume mesh validation')

def limits():
    import resource
    resource.setrlimit(resource.RLIMIT_AS,(3*1024**3,3*1024**3))
    resource.setrlimit(resource.RLIMIT_CPU,(150,150))

def main():
    need(sys.platform=='linux','Use WSL for original historical paths')
    started=time.monotonic();r,why=selection()
    need(r['run_id']==SELECTED,'One case only')
    receipt=Path(r['physical_receipt_path']);src=receipt.parent;case=src/'case'
    frozen=js(receipt);identity=js(case/'IDENTITY.json')
    need(identity['pinned_item']['row']['blind_region']=='0','Holdout locked')
    need(identity['pinned_item']['run_id']==SELECTED and identity['geometry']=='TRAP_V2','Wrong identity')
    n=int(identity['expected_cells']);step=str(frozen['result']['latest_time'])
    need(sha(case/step/'C')==r['label_C_sha256'],'Final source C differs from frozen label')
    for name in ['fvModels','fvConstraints']:
        need(not (case/'constant'/name).exists()and not(case/'system'/name).exists(),'Additional equation sources/constraints need audit')
    schemes=read(case/'system/fvSchemes');solution=read(case/'system/fvSolution');transport=read(case/'system/scalarTransport')
    need('bounded Gauss deferred vanLeer01'in schemes and 'Gauss linear corrected'in schemes and 'steadyState'in schemes,'Unexpected equation recipe')
    need(re.search(r'\bD\s+1e-09\s*;',transport)or re.search(r'\bD\s+1e-9\s*;',transport),'Diffusivity mismatch')
    history=last_five(js(src/'SCALAR_HISTORY.json'))
    original_files=[p for p in src.rglob('*')if p.is_file()]
    before={str(p):sha(p)for p in original_files}
    frozen_sources={}
    for rel in [
        'src/functionObjects/solvers/scalarTransport/scalarTransport.C',
        'src/finiteVolume/finiteVolume/convectionSchemes/boundedConvectionScheme/boundedConvectionScheme.C',
        'src/finiteVolume/finiteVolume/laplacianSchemes/gaussLaplacianScheme/gaussLaplacianScheme.C',
        'src/finiteVolume/interpolation/surfaceInterpolation/schemes/deferred/deferred.H']:
        p=Path('/opt/openfoam14')/rel;frozen_sources[str(p)]=sha(p)
    generator=Path('/home/mr_viet/MICROMIXER_SHAPE_RELEASE_V1/trap/generator_v2.py');frozen_sources[str(generator)]=sha(generator)
    save('SELECTION.json',dict(selected=r,selection=why,source_files=len(before),scope='EXACTLY_ONE_FROZEN_CASE_NO_SOLVER'))
    print(json.dumps(dict(stage='selected',run_id=SELECTED,Re=r['Re'],checkpoints=[h['C_field']for h in history])),flush=True)
    stations=[];previous=None
    for h in history:
        p=src/h['C_field'];need(src in p.parents,'Checkpoint path escape')
        need(sha(p)==h['C_sha256'],'Checkpoint hash mismatch')
        a=scalar_values(read(p),n)
        z=dict(path=str(p),sha256=h['C_sha256'],pass_index=h.get('pass_index'),nCorr_used=h.get('nCorr_used'),
            Cmin=min(a),Cmax=max(a),comparison_with_previous=None if previous is None else delta(a,previous))
        stations.append(z);previous=a
    save('STATIONARITY.json',dict(checkpoints=stations,threshold=1e-5,
        interval_kind='Five actual retained scalar execution checkpoints, NOT five single solver updates; mixed nCorr399/10',
        max_delta_C_Linf=max(z['comparison_with_previous']['delta_C_Linf']for z in stations[1:]),
        max_cells_delta_above_1e5=max(z['comparison_with_previous']['cells_delta_above_1e5']for z in stations[1:])))
    with tempfile.TemporaryDirectory(prefix='micromixer_frozen_poc_')as temp:
        tmp=Path(temp).resolve();need(tmp.parent==Path('/tmp')or Path('/tmp')in tmp.parents,'Unsafe compiler scratch root')
        native=tmp/'native';shutil.copytree(WORK/'native',native)
        binary=tmp/'bin/pocAudit';binary.parent.mkdir()
        env=dict(os.environ,POC_AUDIT_BIN=str(binary),WM_NCOMPPROCS='1',OMP_NUM_THREADS='1')
        command='. /opt/openfoam14/etc/bashrc >/dev/null 2>&1; export WM_NCOMPPROCS=1; wmake'
        with (OUT/'BUILD.log').open('w')as log:
            built=subprocess.run(['bash','--noprofile','--norc','-c',command],cwd=native,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=180)
        need(built.returncode==0 and binary.is_file(),'Build failed, see BUILD.log')
        # Source safety check: compilation must never introduce numerical mutation.
        code=(WORK/'native/pocAudit.C').read_text()
        need(not re.search(r'\.\s*(solve|relax|constrain|write|run|loop)\s*\(',code),'Forbidden mutating API')
        envscript='. /opt/openfoam14/etc/bashrc >/dev/null 2>&1; exec "$@"'
        with (OUT/'NATIVE.log').open('w')as log:
            ran=subprocess.run(['bash','--noprofile','--norc','-c',envscript,'poc-reader',str(binary),'-case',str(case),'-fieldTime',step],
                cwd=tmp,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=180,preexec_fn=limits)
        need(ran.returncode==0,'Native audit failed, see NATIVE.log')
        lines=(OUT/'NATIVE.log').read_text().splitlines()
        measurements=[json.loads(s[len('POC_AUDIT '):])for s in lines if s.startswith('POC_AUDIT ')]
        need(len(measurements)==1 and any('POC_AUDIT_COMPLETE'in s for s in lines),'Native output incomplete')
        audit=measurements[0];need(audit['internal_C_change_Linf']==0,'C changed in native measurement')
        scale=audit['tracer_in_advective_m3_s']
        identities={k:audit[k]/scale for k in ['assembly_vs_flux_plus_bounded_Linf_m3_s',
            'native_residual_plus_Ax_minus_b_Linf_m3_s','matrix_flux_vs_physical_flux_Linf_m3_s',
            'diffusive_flux_vs_snGrad_Linf_m3_s','global_surface_theorem_error_m3_s']}
        need(max(identities.values())<=1e-10,'Native identity checks failed; do not accept derived numbers')
        save('NATIVE_MEASUREMENTS.json',audit)
        geom=geometry(audit['geometry'],r);save('GEOMETRY.json',geom)
        # Store rebuildable source, not a system-wide executable or solver installation.
    need({str(p)for p in src.rglob('*')if p.is_file()}==set(before),'Original case file inventory changed')
    need(all(sha(p)==h for p,h in before.items()),'Original source bytes changed')
    save('SOURCE_HASHES.json',PINS)
    station=js(OUT/'STATIONARITY.json')
    result=dict(status='POC_MEASUREMENTS_COMPLETE_SCIENTIFIC_QA_HOLD',run_id=SELECTED,Re=float(r['Re']),
        shape=r['shape'],scalar_protocol=r['scalar_protocol'],physical_balance_relative=audit['physical_balance_relative'],
        physical_balance_gate='PASS'if audit['physical_balance_relative']<=1e-6 else 'FAIL',
        bounded_term_signed_m3_s=audit['bounded_term_signed_m3_s'],
        bounded_term_L1_over_tracer_in=audit['bounded_term_L1_over_tracer_in'],
        global_Ax_minus_b_L1_over_tracer_in=audit['Ax_minus_b_L1_over_tracer_in'],
        global_Ax_minus_b_L1_m3_s=audit['Ax_minus_b_L1_m3_s'],
        max_stationarity_delta_C_Linf=station['max_delta_C_Linf'],
        max_stationarity_cells_over_1e5=station['max_cells_delta_above_1e5'],
        max_geometry_relative_error=geom['max_dimension_or_angle_relative_error'],
        geometry_screen=geom['dimension_angle_screen'],native_identity_errors_relative=identities,
        original_case_files_unchanged=len(before),exactly_one_case=True,CFD_starts=0,training_runs=0,
        scientific_QA='HOLD',QA_exception=False,solver_protocol_changed=False,seconds=time.monotonic()-started)
    save('RESULT.json',result)
    print(json.dumps(result,ensure_ascii=False,indent=2),flush=True)

if __name__=='__main__':main()
