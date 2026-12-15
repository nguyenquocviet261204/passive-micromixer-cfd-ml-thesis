"""Generate body-fitted staggered N-baffle OpenFOAM case inputs, not a CFD result."""
import importlib.util
import json
from pathlib import Path
from nbaffle_geometry_preflight import Design, check

P=Path(__file__).parent/'data_recovery_20261109/runtime/mesh_inputs.py'
spec=importlib.util.spec_from_file_location('frozen_legacy_mesh_generator',P)
legacy=importlib.util.module_from_spec(spec);spec.loader.exec_module(legacy)

def generate(shape,N_baffles,Re,h_mm,t_mm,S_mm,inlet_margin_mm,outlet_margin_mm):
    design=Design(shape,N_baffles,Re,h_mm,t_mm,S_mm)
    screen=check(design,inlet_margin_mm,outlet_margin_mm)
    if not screen['valid']: raise ValueError('Geometry preflight failed: '+', '.join(screen['errors']))
    data=dict(case_id='NB4_TRI_FLOW_TEST',shape=shape,n=N_baffles,layout='STAGGERED',
              h_mm=h_mm,t_mm=t_mm,S_mm=S_mm,Re=Re)
    dictionary,meta=legacy.build(data)
    if len(meta['walls'])!=N_baffles: raise RuntimeError('Generator returned wrong wall count')
    expected=[15.5+i*S_mm for i in range(N_baffles)]
    if any(abs(x['center_mm']-y)>1e-10 for x,y in zip(meta['walls'],expected)):
        raise RuntimeError('Generator centers mismatch')
    return dictionary,meta,screen

def prepare(root,shape,N_baffles,Re,h_mm,t_mm,S_mm,inlet_margin_mm,outlet_margin_mm):
    root=Path(root)
    if root.exists(): raise FileExistsError(f'Refusing to overwrite: {root}')
    dictionary,meta,screen=generate(shape,N_baffles,Re,h_mm,t_mm,S_mm,inlet_margin_mm,outlet_margin_mm)
    root.mkdir(parents=True);(root/'CASES').mkdir()
    data=dict(case_id='NB4_TRI_FLOW_TEST',shape=shape,n=N_baffles,layout='STAGGERED',
              h_mm=h_mm,t_mm=t_mm,S_mm=S_mm,Re=Re)
    case,actual=legacy.write_case(root,data)
    if dictionary != (case/'system/blockMeshDict').read_text() or actual!=meta:
        raise RuntimeError('Case generator differed from preview')
    (root/'PREPARATION.json').write_text(json.dumps(dict(design=data,preflight=screen,mesh=meta,
        note='Flow-only test. No scalar or Scientific QA PASS.',scientific_QA='HOLD'),indent=2)+'\n')
    return case,meta
