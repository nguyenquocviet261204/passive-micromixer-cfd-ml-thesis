"""Body-fitted blockMesh inputs for the twelve approved pilot geometries.
Only writes dictionaries; no mesh program or solver is invoked here.
"""
import json,math
from pathlib import Path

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
