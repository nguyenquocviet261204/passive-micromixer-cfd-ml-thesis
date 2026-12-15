"""File 3: tao luoi 1 ca va chay checkMesh. Khong chay solver CFD.

Thuat toan build()/depth()/walls() giu tu bo sinh luoi goc cua du an.
Mac dinh boc ngau nhien 1 trong 132 dau vao tu CSV DoE/LHS moi nhat.
Chay blockMesh/checkMesh that, in log truc tiep. Khong gia lap tien trinh.
"""
import argparse
import csv
from datetime import datetime, timezone, timedelta
import hashlib
import json
import math
import os
import platform
from pathlib import Path
import random
import re
import selectors
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import uuid

SHAPES=('RECT','TRAP','ROUND','TRI')
L,W,H=50.,1.,.5
DX=L/576; DY=1/72; NZ=18

def need(ok,msg):
    if not ok:raise ValueError(msg)

def header(name,kind='dictionary'):
    return f'FoamFile {{ format ascii; class {kind}; object {name}; }}\n'

def walls(d):
    need(d['shape'] in SHAPES,'Unknown profile')
    n=d['n'];paired=d['layout']=='OPPOSED'
    need(type(n) is int and 2<=n<=8 and (not paired or n%2==0),'Invalid count/layout')
    need(d['layout'] in ('STAGGERED','OPPOSED','UPSTREAM_STAGGERED'),'Unknown layout')
    h,t,S=d['h_mm'],d['t_mm'],d['S_mm']
    need(all(math.isfinite(x) for x in (h,t,S,d['Re'])) and 0<h<=.4875 and t>0 and S-t>=.025,'Invalid dimensions')
    first=5. if d['layout']=='UPSTREAM_STAGGERED' else 15.5
    ws=[(first+(i//2 if paired else i)*S,i%2==0) for i in range(n)]
    need(all(0<c-t/2<c+t/2<L for c,_ in ws),'Baffle outside channel')
    need(W-(2 if paired else 1)*h>=.025,'Insufficient opening')
    return ws

def depth(shape,x,c,h,t):
    u=abs(x-c)/(t/2)
    if u>1+1e-10:return 0.
    u=min(u,1.)
    if shape=='RECT':return h
    if shape=='TRI':return h*(1-u)
    if shape=='ROUND':return h*(1-3*u*u+2*u*u*u)
    return h if u<=.25 else h*(1-u)/.75

def build(d):
    shape=d['shape'];h,t,S=d['h_mm'],d['t_mm'],d['S_mm'];ws=walls(d)
    stations=[0.,L]
    for c,_ in ws:
        fractions={'RECT':(-.5,.5),'TRI':(-.5,0,.5),'TRAP':(-.5,-.125,.125,.5),'ROUND':tuple(-.5+i/8 for i in range(9))}[shape]
        stations.extend(c+f*t for f in fractions)
    xs=sorted(set(round(x,12) for x in stations))
    vertices=[];vmap={};blocks=[];cells=0;inlet_dx=(xs[1]-xs[0])/max(1,round((xs[1]-xs[0])/DX))
    def vid(x,y,z):
        p=tuple(round(v,12) for v in (x,y,z))
        if p not in vmap:vmap[p]=len(vertices);vertices.append(p)
        return vmap[p]
    def bounds(x):
        lo=max([depth(shape,x,c,h,t) for c,b in ws if b] or [0.])
        hi=W-max([depth(shape,x,c,h,t) for c,b in ws if not b] or [0.])
        return (lo,(lo+hi)/2,hi)
    if shape=='RECT':
        ys=sorted(set((0.,h,.5,1-h,1.)))
        for i in range(len(xs)-1):
            x0,x1=xs[i:i+2];xm=(x0+x1)/2
            for j in range(len(ys)-1):
                y0,y1=ys[j:j+2];ym=(y0+y1)/2
                solid=any(abs(xm-c)<t/2 and ((b and ym<h) or (not b and ym>1-h)) for c,b in ws)
                if solid:continue
                ids=[vid(x,y,z) for z in (0.,H) for x,y in ((x0,y0),(x1,y0),(x1,y1),(x0,y1))]
                nx=max(1,round((x1-x0)/DX));ny=max(1,round((y1-y0)/DY))
                blocks.append((ids,(nx,ny,NZ)));cells+=nx*ny*NZ
    else:
        for i in range(len(xs)-1):
            x0,x1=xs[i:i+2];a,b=bounds(x0),bounds(x1)
            nx=max(1,round((x1-x0)/DX))
            for j in (0,1):
                ids=[vid(x,y,z) for z in (0.,H) for x,y in ((x0,a[j]),(x1,b[j]),(x1,b[j+1]),(x0,a[j+1]))]
                blocks.append((ids,(nx,36,NZ)));cells+=nx*36*NZ
    # Resolve shared faces from topology, not fragile shape-specific patch lists.
    patterns=((0,4,7,3),(1,2,6,5),(0,1,5,4),(3,7,6,2),(0,3,2,1),(4,5,6,7))
    faces={}
    for ids,_ in blocks:
        for f in patterns:
            face=tuple(ids[j] for j in f);key=tuple(sorted(face))
            faces.setdefault(key,[]).append(face)
    need(all(len(x)<=2 for x in faces.values()),'Nonmanifold topology')
    patches={p:[] for p in ('inletA','inletB','outlet','walls')}
    for fs in faces.values():
        if len(fs)==2:continue
        f=fs[0];p=[vertices[k] for k in f]
        if all(abs(q[0])<1e-10 for q in p):name='inletA' if sum(q[1] for q in p)/4<.5 else 'inletB'
        elif all(abs(q[0]-L)<1e-10 for q in p):name='outlet'
        else:name='walls'
        patches[name].append(f)
    edges=[]
    if shape=='ROUND':
        for i in range(len(xs)-1):
            x0,x1=xs[i:i+2];xm=(x0+x1)/2
            if not any(abs(xm-c)<t/2 for c,_ in ws):continue
            a,b=bounds(x0),bounds(x1)
            for j in (0,1,2):
                # Follow exact smoothstep on both boundaries and the block midline.
                for z in (0.,H):
                    i0=vid(x0,a[j],z);i1=vid(x1,b[j],z)
                    ps=[(x0+(x1-x0)*f,bounds(x0+(x1-x0)*f)[j],z) for f in (1/3,2/3)]
                    edges.append((i0,i1,ps))
    fmt=lambda p:'('+' '.join(f'{x:.14g}' for x in p)+')'
    text=header('blockMeshDict')+'convertToMeters 0.001;\nvertices\n(\n'+'\n'.join(fmt(p) for p in vertices)+'\n);\nblocks\n(\n'
    text+='\n'.join('hex '+fmt(ids)+' '+fmt(ns)+' simpleGrading (1 1 1)' for ids,ns in blocks)+'\n);\nedges\n(\n'
    text+='\n'.join(f'spline {a} {b} ('+' '.join(fmt(p) for p in ps)+')' for a,b,ps in edges)+'\n);\nboundary\n(\n'
    for name,fs in patches.items():text+=name+' { type '+('wall' if name=='walls' else 'patch')+'; faces ('+' '.join(fmt(f) for f in fs)+'); }\n'
    text+=');\nmergePatchPairs ();\n'
    solid_factor={'RECT':1.,'TRAP':.625,'ROUND':.5,'TRI':.5}[shape]
    meta=dict(cells=cells,vertices=len(vertices),blocks=len(blocks),boundary_faces={k:len(v) for k,v in patches.items()},
              expected_volume_m3=(L*W*H-d['n']*solid_factor*h*t*H)*1e-9,inlet_owner_distance_m=inlet_dx*.001/2,
              x1_mm=ws[0][0],walls=[dict(center_mm=c,bottom=b) for c,b in ws],
              profile='CFD_ROUND_SMOOTHSTEP' if shape=='ROUND' else 'CFD_TRAP_TIP_0P25' if shape=='TRAP' else 'CFD_'+shape,
              mesh_scope='ONE_BASE_MESH_NOT_GRID_INDEPENDENCE_VERIFIED',dx_target_mm=DX,nominal_Ny=72,Nz=NZ)
    return text,meta

def field(name,kind,dims,initial,bc):
    return header(name,kind)+f'dimensions {dims};\ninternalField uniform {initial};\nboundaryField\n{{\n'+''.join(p+' { '+v+' }\n' for p,v in bc.items())+'}\n'

def write_case(root,d):
    case=root/'CASES'/d['case_id'];case.mkdir()
    for p in ('0','constant','system'):(case/p).mkdir()
    mesh,meta=build(d)
    (case/'system/blockMeshDict').write_text(mesh)
    (case/'MESH_EXPECTED.json').write_text(json.dumps(meta,indent=2))
    U=.0015*d['Re'];u=f'({U:.16g} 0 0)'
    (case/'0/U').write_text(field('U','volVectorField','[0 1 -1 0 0 0 0]',u,dict(inletA='type fixedValue; value uniform '+u+';',inletB='type fixedValue; value uniform '+u+';',outlet='type zeroGradient;',walls='type noSlip;')))
    (case/'0/p').write_text(field('p','volScalarField','[0 2 -2 0 0 0 0]','0',dict(inletA='type zeroGradient;',inletB='type zeroGradient;',outlet='type fixedValue; value uniform 0;',walls='type zeroGradient;')))
    (case/'0/C').write_text(field('C','volScalarField','[0 0 0 0 0 0 0]','0.5',dict(inletA='type fixedValue; value uniform 1;',inletB='type fixedValue; value uniform 0;',outlet='type zeroGradient;',walls='type zeroGradient;')))
    (case/'constant/physicalProperties').write_text(header('physicalProperties')+'viscosityModel constant; nu [0 2 -1 0 0 0 0] 1e-6; rho [1 -3 0 0 0 0 0] 1000;\n')
    (case/'constant/momentumTransport').write_text(header('momentumTransport')+'simulationType laminar;\n')
    (case/'system/decomposeParDict').write_text(header('decomposeParDict')+'numberOfSubdomains 4; method simple; simpleCoeffs { n (4 1 1); delta 0.001; }\n')
    return case,meta


def read_input_csv(path, expected_count=None):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream)
        required = {'case_id','shape','N_baffles','Re','h_mm','t_mm','S_mm'}
        need(required.issubset(reader.fieldnames or []), f'CSV thieu cot: {path}')
        rows = list(reader)
    need(bool(rows), f'CSV rong: {path}')
    need(len({row['case_id'] for row in rows}) == len(rows), f'CSV trung case_id: {path}')
    if expected_count is not None:
        need(len(rows) == expected_count, f'CSV phai co {expected_count} dong: {path}')
    return [(row, path.resolve(), line) for line,row in enumerate(rows,2)]


def latest_input_pool(root):
    """Chi dung mot CSV DoE va mot CSV LHS moi nhat, khong nhan doi cac lan chay cu."""
    pool, sources = [], []
    for pattern,count in [('01_DOE32_*/DOE_32_DAU_VAO.csv',32),
                          ('02_LHS100_*/LHS_100_DAU_VAO.csv',100)]:
        paths = list((root/'KET QUA').glob(pattern))
        need(bool(paths), f'Khong tim thay {pattern}. Hay chay File 1 va File 2 truoc.')
        path = max(paths, key=lambda p:(p.stat().st_mtime_ns,str(p)))
        records = read_input_csv(path,count)
        pool.extend(records)
        sources.append(dict(path=str(path.resolve()), rows=count,
                            sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    need(len({row['case_id'] for row,_,_ in pool}) == len(pool), 'Hai CSV trung case_id')
    return pool, sources


def parse_design(args):
    """Boc mot dong CSV, khong sinh thong so gia va khong tu thu lai khi ca that bai."""
    manual = (args.shape, args.n, args.h, args.t, args.s, args.re)
    if not any(value is not None for value in manual):
        if args.csv:
            pool = read_input_csv(args.csv)
            sources = [dict(path=str(args.csv.resolve()), rows=len(pool),
                            sha256=hashlib.sha256(args.csv.read_bytes()).hexdigest())]
        else:
            pool,sources = latest_input_pool(Path(__file__).resolve().parent)
        if args.case_id:
            matches = [i for i,(row,_,_) in enumerate(pool) if row['case_id'] == args.case_id]
            need(len(matches) == 1, 'Phai tim thay dung 1 dong case_id trong CSV')
            index = matches[0]
        else:
            rng = random.Random(args.seed) if args.seed is not None else random.SystemRandom()
            index = rng.randrange(len(pool))
        row,path,line = pool[index]
        selection = dict(mode='specified_case' if args.case_id else 'random_row', seed=args.seed,
            candidate_count=len(pool), selected_index=index, selected_csv=str(path),
            csv_line=line, original_row=row, input_files=sources,
            policy='One draw, uniform across all rows. No mesh-quality filtering or automatic retry.')
        count = float(row['N_baffles'])
        if not math.isfinite(count) or not count.is_integer():
            raise ValueError('N_baffles phai la so nguyen')
        d = dict(case_id=row['case_id'], shape=row['shape'], n=int(count),
                 h_mm=float(row['h_mm']), t_mm=float(row['t_mm']),
                 S_mm=float(row['S_mm']), Re=float(row['Re']), layout='STAGGERED')
    else:
        need(not args.csv and not args.case_id and args.seed is None,
             'Chon CSV/ngau nhien hoac tham so truc tiep, khong tron hai cach')
        defaults = ('TRI', 3, .20, .30, 2.0, 3.34)
        shape,n,h,t,s,reynolds = [default if value is None else value
                                for value,default in zip(manual,defaults)]
        d = dict(case_id=f'DEMO_{shape}_N{n}', shape=shape, n=n,
                 h_mm=h, t_mm=t, S_mm=s, Re=reynolds, layout='STAGGERED')
        selection = dict(mode='manual_parameters', candidate_count=0, selected_csv=None)
    print('\n[1/4] CHON DAU VAO', flush=True)
    print('CA:', d['case_id'], '| DANG:', d['shape'], '| N:', d['n'], flush=True)
    print('h =',format(d['h_mm'],'.17g'),'mm | t =',format(d['t_mm'],'.17g'),
          'mm | S =',format(d['S_mm'],'.17g'),'mm | Re =',d['Re'],flush=True)
    if selection['selected_csv']:
        print('CSV:', selection['selected_csv'], flush=True)
        print('DONG CSV:', selection['csv_line'], '| TONG SO CA:', selection['candidate_count'],flush=True)
    need(re.fullmatch(r'[A-Za-z0-9_-]+', d['case_id']) is not None, 'Invalid case ID')
    positions = walls(d)
    need(d['Re'] > 0, 'Re phai duong')
    need(positions[0][0]-d['t_mm']/2 >= 1., 'Can khoang trong dau vao >= 1 mm')
    need(50.-positions[-1][0]-d['t_mm']/2 >= 1., 'Can khoang trong dau ra >= 1 mm')
    return d,selection


def save_json(path, data):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write('\n')


def run_openfoam(case, command, log):
    """Tee stdout/stderr that ra man hinh va file, kem timeout cho tien trinh so huu."""
    need(command in ('blockMesh','checkMesh'), 'Chi duoc blockMesh hoac checkMesh')
    shell = '. /opt/openfoam14/etc/bashrc >/dev/null 2>&1; exec stdbuf -oL -eL "$@"'
    step = 2 if command == 'blockMesh' else 3
    print(f'\n[{step}/4] LOG TRUC TIEP: {command}\n$ {command}', flush=True)
    started = last_activity = time.monotonic()
    with log.open('xb') as stream:
        with subprocess.Popen(['bash','-c',shell,'mesh_demo',command], cwd=case,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                bufsize=0, start_new_session=True) as process:
            try:
                with selectors.DefaultSelector() as selector:
                    selector.register(process.stdout, selectors.EVENT_READ)
                    while selector.get_map():
                        now = time.monotonic()
                        if now-started > 900:
                            raise TimeoutError(f'{command} vuot 900 giay')
                        for key,_ in selector.select(timeout=1):
                            chunk = os.read(key.fileobj.fileno(),65536)
                            if not chunk:
                                selector.unregister(key.fileobj)
                                continue
                            stream.write(chunk)
                            stream.flush()
                            sys.stdout.write(chunk.decode('utf-8',errors='replace'))
                            sys.stdout.flush()
                            last_activity = time.monotonic()
                        if process.poll() is None and time.monotonic()-last_activity >= 10:
                            print(f'\n[{command}] PID {process.pid} van dang chay, '
                                  f'{time.monotonic()-started:.0f} giay da troi qua.',flush=True)
                            last_activity = time.monotonic()
                returncode = process.wait(timeout=max(1,900-(time.monotonic()-started)))
            except BaseException:
                if process.poll() is None:
                    os.killpg(process.pid,signal.SIGTERM)
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        os.killpg(process.pid,signal.SIGKILL)
                        process.wait(timeout=5)
                raise
    if returncode:
        raise RuntimeError(f'{command} loi (exit {returncode}). Xem {log.name}')
    return dict(command=command, exit_code=returncode, seconds=round(time.monotonic()-started,3))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--shape', choices=SHAPES)
    parser.add_argument('--n', type=int, help='So vach 2..8')
    parser.add_argument('--h', type=float, help='Chieu cao vach (mm)')
    parser.add_argument('--t', type=float, help='Be day chan vach (mm)')
    parser.add_argument('--s', type=float, help='Khoang cach tam vach (mm)')
    parser.add_argument('--re', type=float, help='Reynolds, mac dinh 3.34')
    parser.add_argument('--csv', type=Path, help='CSV dau vao tu File 1 hoac File 2')
    parser.add_argument('--case-id', help='Ma ca can tao luoi trong CSV')
    parser.add_argument('--seed', type=int, help='Lap lai cach boc ngau nhien, mac dinh moi lan boc moi')
    parser.add_argument('--chi-tao-dau-vao', action='store_true', help='Khong chay blockMesh/checkMesh')
    args = parser.parse_args()
    design,selection = parse_design(args)
    if not args.chi_tao_dau_vao:
        need(platform.system() == 'Linux', 'Hay chay trong Ubuntu/WSL, khong dung Python Windows')
        need(Path('/opt/openfoam14/etc/bashrc').is_file(), 'Can OpenFOAM 14 tai /opt/openfoam14')
    root = Path(__file__).resolve().parent/'KET QUA'
    need(not root.is_symlink(), 'KET QUA phai la thu muc that')
    root.mkdir(exist_ok=True)
    if not args.chi_tao_dau_vao:
        need(min(shutil.disk_usage('/tmp').free, shutil.disk_usage(root).free) >= 2*1024**3,
             'Can it nhat 2 GiB trong o WSL va o ket qua')
    stamp = datetime.now(timezone(timedelta(hours=7))).strftime('%Y%m%d_%H%M%S')
    output = root/f'03_LUOI_{stamp}_{uuid.uuid4().hex[:6]}'
    output.mkdir()
    # OpenFOAM khong on dinh voi duong dan co khoang trang.
    # Chay tai /tmp, sau do sao chep case va log ve KET QUA.
    native = Path(tempfile.mkdtemp(prefix='micromixer_mesh_', dir='/tmp')) if not args.chi_tao_dau_vao else output/'DAU_VAO'
    native.mkdir(exist_ok=True)
    save_json(output/'DAU_VAO.json', dict(design=design,
        input_csv=selection['selected_csv'], selection=selection,
        working_directory=str(native), CFD_executed=False,
        source_algorithm='data_recovery_20261109/runtime/mesh_inputs.py',
        script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()))
    print('KET QUA:', output, flush=True)
    status = dict(mesh_created=False, mesh_ok=False, CFD_executed=False,
                  grid_independence_verified=False, commands=[])
    failed = False
    try:
        (native/'CASES').mkdir()
        case, expected = write_case(native, design)
        (case/'system/controlDict').write_text(header('controlDict')+
            'application blockMesh; startFrom startTime; startTime 0; stopAt endTime; '
            'endTime 0; deltaT 1; writeControl timeStep; writeInterval 1;\n')
        (case/(design['case_id']+'.foam')).touch(exist_ok=False)
        status['expected_cells'] = expected['cells']
        status['blockMeshDict_sha256'] = hashlib.sha256((case/'system/blockMeshDict').read_bytes()).hexdigest()
        if args.chi_tao_dau_vao:
            print('DA TAO blockMeshDict. CHUA CHAY TAO LUOI.', flush=True)
        else:
            status['commands'].append(run_openfoam(case, 'blockMesh', native/'blockMesh.log'))
            status['mesh_created'] = True
            status['commands'].append(run_openfoam(case, 'checkMesh', native/'checkMesh.log'))
            text = (native/'checkMesh.log').read_text(errors='replace')
            found = re.search(r'(?m)^\s*cells:\s*(\d+)', text)
            need(found is not None, 'Khong doc duoc so o tu checkMesh')
            status['measured_cells'] = int(found[1])
            need(status['measured_cells'] == expected['cells'], 'So o khong khop bo sinh luoi')
            need('Mesh OK.' in text and 'Failed ' not in text, 'checkMesh khong bao Mesh OK.')
            status['mesh_ok'] = True
            print(f"MESH OK. SO O: {status['measured_cells']}", flush=True)
    except (Exception, KeyboardInterrupt) as error:
        failed = True
        status['error'] = f'{type(error).__name__}: {error}'
        print('LOI:', status['error'], flush=True)
    finally:
        save_json(output/'KET_QUA_LUOI.json', status)
        if not args.chi_tao_dau_vao:
            print('\n[4/4] DANG SAO CHEP CASE VA LOG VE KET QUA...',flush=True)
            shutil.copytree(native, output/'CASE_VA_LOG')
    print('DA LUU KET QUA:', output, flush=True)
    print('KHONG CHAY CFD. Mesh OK khong thay the nghien cuu doc lap luoi.', flush=True)
    if failed:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
