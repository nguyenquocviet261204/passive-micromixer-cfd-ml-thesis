"""Bound native scalar audit and physical MI/pressure extraction; no CFD solve."""
import hashlib
import json
import math
import subprocess
import sys
from pathlib import Path

from validation_qa_preflight import gates_from_stored_audit

TOOLS = Path(__file__).parent / 'scalar_co025_20261110/DEPENDENCIES/old_tools'
sys.path.insert(0, str(TOOLS))
import numpy as np
from foam_ascii import face_geometry, field_values, patch_block, patch_scalar
from scalar_metrics import mixing_index


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def run_bound_native_audit(case_dir, poc_audit_bin, checkpoints, output_path=None):
    case = Path(case_dir).resolve(strict=True)
    checkpoints = [Path(p).resolve(strict=True) for p in checkpoints]
    if len(checkpoints) != 5 or len(set(checkpoints)) != 5:
        raise ValueError('Exactly five distinct checkpoint paths are required')
    paths = {'C': case/'0/C', 'phi': case/'0/phi', 'last_checkpoint': checkpoints[-1]}
    for name in ('points', 'faces', 'owner', 'neighbour', 'boundary'):
        paths[name] = case/'constant/polyMesh'/name
    for name in ('fvSchemes', 'fvSolution'):
        paths[name] = case/'system'/name
    before = {name: sha(path) for name, path in paths.items()}
    if before['C'] != before['last_checkpoint']:
        raise ValueError('Last checkpoint does not match current C')
    cmd = '. /opt/openfoam14/etc/bashrc >/dev/null 2>&1; exec "$1" -case "$2" -fieldTime 0'
    proc = subprocess.run(['bash', '-c', cmd, 'audit', str(Path(poc_audit_bin).resolve(strict=True)), str(case)],
                          cwd='/tmp', text=True, capture_output=True, timeout=300)
    if proc.returncode:
        raise RuntimeError(f'Native audit failed: {proc.stderr[-3000:]} {proc.stdout[-3000:]}')
    lines = proc.stdout.splitlines()
    records = [json.loads(line[len('POC_AUDIT '):]) for line in lines if line.startswith('POC_AUDIT ')]
    if len(records) != 1 or not any('POC_AUDIT_COMPLETE' in line for line in lines):
        raise RuntimeError('Native audit output incomplete')
    after = {name: sha(path) for name, path in paths.items()}
    if before != after:
        raise RuntimeError('Audited input changed during native audit')
    data = records[0]
    identity_keys = ('assembly_vs_flux_plus_bounded_Linf_m3_s',
                     'native_residual_plus_Ax_minus_b_Linf_m3_s',
                     'matrix_flux_vs_physical_flux_Linf_m3_s',
                     'diffusive_flux_vs_snGrad_Linf_m3_s', 'global_surface_theorem_error_m3_s')
    tracer = data['tracer_in_advective_m3_s']
    if tracer <= 0 or data['internal_C_change_Linf'] != 0 or any(abs(data[k])/tracer > 1e-10 for k in identity_keys):
        raise RuntimeError('Native audit operator/flux identity failed')
    data['provenance_sha256'] = before
    data['audit_binary_sha256'] = sha(poc_audit_bin)
    output = Path(output_path) if output_path else case/'NATIVE_MEASUREMENTS.json'
    if output.exists():
        raise FileExistsError(f'Refusing to overwrite {output}')
    with output.open('x', encoding='utf8') as f:
        json.dump(data, f, indent=2, allow_nan=False)
        f.write('\n')
    results = gates_from_stored_audit(output, case/'0/C', checkpoints)
    return data, results


def extract_mi_and_deltap(case_dir, field_time='0', rho=1000.0):
    case = Path(case_dir)
    geometry = face_geometry(case/'constant/polyMesh')
    time = case / str(field_time)
    info = geometry['patches']
    n = int(geometry['owners'].max())+1
    phi_text = (time/'phi').read_text()
    p_text = (time/'p').read_text()
    c_text = (time/'C').read_text()
    p = field_values(p_text, n)
    c = field_values(c_text, n)
    def section(name):
        return slice(info[name]['start'], info[name]['start']+info[name]['count'])
    pressure = {}
    for name in ('inletA', 'inletB', 'outlet'):
        sl = section(name)
        vals = patch_scalar(p_text, name, info[name]['count'], p, geometry['owners'][sl])
        pressure[name] = float(np.average(vals, weights=geometry['area'][sl]))
    dp = rho * (0.5*(pressure['inletA']+pressure['inletB'])-pressure['outlet'])
    sl = section('outlet')
    co = patch_scalar(c_text, 'outlet', info['outlet']['count'], c, geometry['owners'][sl])
    qo = field_values(patch_block(phi_text, 'outlet'), info['outlet']['count'])
    mi = mixing_index(co, qo, weight_kind='FORWARD_VOLUME_FLUX')
    if not math.isfinite(dp) or not math.isfinite(mi['MI_raw_percent']):
        raise ValueError('Nonfinite measured MI or pressure')
    return {'MI_percent': mi['MI_raw_percent'], 'DeltaP_Pa': dp,
            'outlet_weighted_mean_C': mi['weighted_mean'], 'MI_checks': mi['checks'],
            'pressure_kinematic_patch_means': pressure, 'rho_kg_m3': rho}
