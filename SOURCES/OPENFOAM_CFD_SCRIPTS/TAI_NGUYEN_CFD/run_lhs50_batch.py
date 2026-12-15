"""Guarded LHS batch draft: no launch until whole design set passes preflight.

Requires project OpenFOAM 14 and its existing frozen-flow/scalar tools.
Geometry V3 supports N=2 but ROUND remains unqualified. Error cases are retained.
Scientific QA remains HOLD. Use --execute only after qualification.
"""
import argparse
import csv
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import zipfile

from nbaffle_geometry_preflight import Design, check

HERE = Path(__file__).resolve().parent
DESIGNS = Path('/mnt/d/MICROMIXER_PROJECT/DOE_LHS_50.csv')
ROOT = Path('/home/mr_viet/MICROMIXER_PROJECT/DOE_LHS50_WORK')
ARCHIVES = Path('/mnt/d/MICROMIXER_PROJECT/DOE_LHS50_ARCHIVES')
LEDGER = Path('/mnt/d/MICROMIXER_PROJECT/LHS_RESULTS_BATCH.csv')
AUDIT = HERE / 'native_geometry_audit_v3/bin/pocGeometryAuditV3'
MIN_HEADROOM = 20 * 1024**3
FIELDS = ('case_id','shape','N_baffles','Re','h_mm','t_mm','S_mm','MI_percent','DeltaP_Pa','conservation','stationarity_max_Linf','Cmin','Cmax','conservation_ok','stationarity_ok','bounds_ok','geometry_ok','scientific_QA','zip_path','run_state')

def load_rows(path=DESIGNS):
    with path.open(encoding='utf-8-sig', newline='') as f:
        rows = list(csv.DictReader(f))
    if len(rows) != 50 or len({r['case_id'] for r in rows}) != 50:
        raise ValueError('Expected 50 unique designs')
    for r in rows:
        if not re.fullmatch(r'LHS50_\d{3}', r['case_id']): raise ValueError('Unsafe case ID')
        n = int(r['N_baffles']); h = float(r['h_mm']); t = float(r['t_mm']); s = float(r['S_mm']); re_ = float(r['Re'])
        if r['shape'] not in ('TRAP','TRI','ROUND','RECT') or not (2 <= n <= 8 and .2 <= h <= .45 and .5 <= t <= 1.5 and 1 <= s <= 4.5 and re_ == 3.34 and t < s and 15.5+(n-1)*s+t/2 <= 50):
            raise ValueError('Invalid design: '+r['case_id'])
    return rows

def preflight(rows):
    issues = []
    for r in rows:
        n = int(r['N_baffles']); t = float(r['t_mm']); s = float(r['S_mm'])
        result = check(Design(r['shape'], n, float(r['Re']), float(r['h_mm']), t, s), 1., 1.)
        if not result['valid']: issues.append((r['case_id'], 'GENERATOR: '+','.join(result['errors'])))
        if t/2 > s/2 - 1e-4 + 1e-6:
            issues.append((r['case_id'], 'V3_CAPTURE_MARGIN_TOO_SMALL'))
    return issues

def digest_file(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024*1024), b''): h.update(block)
    return h.hexdigest()

def archive_verified(run, case_id):
    run = run.resolve(strict=True); base = ROOT.resolve(strict=True)
    if run.parent != base or run.name != case_id or run.is_symlink(): raise RuntimeError('Unsafe deletion target')
    files = sorted(p for p in run.rglob('*') if p.is_file())
    if not files or any(p.is_symlink() for p in run.rglob('*')): raise RuntimeError('Empty case or symlink')
    expected = {p.relative_to(run).as_posix():digest_file(p) for p in files}
    total = sum(p.stat().st_size for p in files)
    if shutil.disk_usage(ARCHIVES).free < total + MIN_HEADROOM: raise RuntimeError('Insufficient disk headroom for archive')
    target = ARCHIVES / (case_id+'.zip')
    if target.exists(): raise FileExistsError(target)
    with zipfile.ZipFile(target, 'x', compression=zipfile.ZIP_DEFLATED, allowZip64=True) as z:
        for p in files: z.write(p, p.relative_to(run).as_posix())
    with zipfile.ZipFile(target, 'r') as z:
        if set(z.namelist()) != set(expected) or z.testzip() is not None: raise RuntimeError('Archive file-set or CRC mismatch')
        for name in z.namelist():
            h = hashlib.sha256()
            with z.open(name) as f:
                for block in iter(lambda: f.read(1024*1024), b''): h.update(block)
            if h.hexdigest() != expected[name]: raise RuntimeError('Archive SHA-256 mismatch: '+name)
    if {p.relative_to(run).as_posix():digest_file(p) for p in run.rglob('*') if p.is_file()} != expected:
        raise RuntimeError('Case changed during archival')
    return target

def audit_geometry(case, row, log):
    cmd = '. /opt/openfoam14/etc/bashrc >/dev/null 2>&1; exec "$@"'
    args = [str(AUDIT), '-case', str(case), str(row['N_baffles']), row['S_mm'], row['h_mm'], row['t_mm'], row['shape']]
    proc = subprocess.run(['bash','-c',cmd,'audit',*args], cwd=case, capture_output=True, text=True, timeout=300)
    with log.open('x', encoding='utf8') as f: f.write(proc.stdout); f.write(proc.stderr)
    if proc.returncode or 'GEOMETRY_AUDIT PASS' not in proc.stdout: raise RuntimeError('Geometry audit failed or not verified')

def append_row(record):
    exists = LEDGER.exists()
    if exists:
        with LEDGER.open(encoding='utf-8', newline='') as f:
            reader = csv.DictReader(f)
            if tuple(reader.fieldnames or ()) != FIELDS: raise RuntimeError('Ledger schema mismatch')
            if any(x['case_id'] == record['case_id'] for x in reader): raise RuntimeError('Duplicate case ID')
    with LEDGER.open('a' if exists else 'x', encoding='utf8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        if not exists: writer.writeheader()
        writer.writerow(record); f.flush(); os.fsync(f.fileno())

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--designs', type=Path, default=DESIGNS)
    parser.add_argument('--execute', action='store_true')
    args = parser.parse_args()
    rows = load_rows(args.designs); problems = preflight(rows)
    print(f'Designs: {len(rows)}; preflight issues: {len(problems)}')
    for case, issue in problems: print(case, issue)
    if problems:
        print('BLOCKED: do not launch a partial campaign as a complete N=2–8 run.')
        return 2
    if not args.execute:
        print('Preflight only; no CFD, archive or deletion.')
        return 0
    # Qualification is not yet established for the requested four shapes and
    # N=2..8, nor has this wrapper's archive/delete flow had an end-to-end test.
    # Do not remove this gate merely to bypass the preflight findings.
    raise RuntimeError('EXECUTION_DISABLED: geometry qualification and archive/delete integration testing required')
    if not AUDIT.is_file(): raise FileNotFoundError(AUDIT)
    import nbaffle_fast_campaign as worker
    worker.BASE = ROOT; worker.NCORES = 8
    ROOT.mkdir(parents=True, exist_ok=True); ARCHIVES.mkdir(parents=True, exist_ok=True)
    with (ROOT/'.batch.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        for row in rows:
            run = ROOT/row['case_id']
            if shutil.disk_usage(ROOT).free < MIN_HEADROOM or shutil.disk_usage(ARCHIVES).free < MIN_HEADROOM:
                raise RuntimeError('Systemic disk threshold: stop batch; evidence preserved')
            try:
                if run.exists(): raise FileExistsError('Case exists: '+str(run))
                design = dict(row, inlet_margin_mm='1.0', outlet_margin_mm='1.0')
                result = worker.run_case(design)
                audit_geometry(run/'scalar_case', row, run/'geometry_v3.log')
                # Log remains HOLD regardless of individual screening gates.
                gate = result['gates']
                target = ARCHIVES/(row['case_id']+'.zip')
                zipped = archive_verified(run, row['case_id'])
                if zipped != target: raise RuntimeError('Archive path changed')
                record = {**{k:row[k] for k in FIELDS if k in row}, **{k:result[k] for k in ('MI_percent','DeltaP_Pa','conservation','stationarity_max_Linf','Cmin','Cmax')},
                    'conservation_ok':gate['conservation_ok'],'stationarity_ok':gate['stationarity_ok'],'bounds_ok':gate['bounds_ok'],
                    'geometry_ok':True,'scientific_QA':'HOLD','zip_path':str(target),'run_state':'ARCHIVE_VERIFIED_RAW_STATE_UNKNOWN'}
                append_row(record)
                # run_case subprocesses have exited; lock prevents another batch.
                # Delete only this validated, non-symlink direct child after hash verification.
                if run.resolve(strict=True).parent != ROOT.resolve(strict=True) or run.name != row['case_id']: raise RuntimeError('Unsafe deletion target')
                shutil.rmtree(run)
                print('ARCHIVE_VERIFIED_AND_RAW_REMOVED',row['case_id'],flush=True)
            except Exception as exc:
                with (ROOT/'error.log').open('a', encoding='utf8') as f:
                    f.write(row['case_id']+' '+repr(exc)+'\n'); f.flush(); os.fsync(f.fileno())
                print('ERROR; case preserved:',row['case_id'],exc, file=sys.stderr,flush=True)
    return 0

if __name__ == '__main__': raise SystemExit(main())
