"""Sequential LHS50 campaign; stop and preserve evidence on an error.

ROUND profile exceptions are reported as unverified, never as geometry PASS.
Only a fully verified archive permits removing the corresponding raw case.
"""
import argparse
import fcntl
import os
import shutil
import subprocess
import csv
from pathlib import Path

import run_lhs50_batch as batch

batch.AUDIT = Path('/home/mr_viet/MICROMIXER_PROJECT/bin/pocGeometryAuditV3')


def audit_geometry(case, row, log):
    args = [str(batch.AUDIT), '-case', str(case), str(row['N_baffles']),
            row['S_mm'], row['h_mm'], row['t_mm'], row['shape']]
    proc = subprocess.run(['bash', '-c', '. /opt/openfoam14/etc/bashrc >/dev/null 2>&1; exec "$@"',
                           'audit', *args], cwd=case, capture_output=True, text=True, timeout=300)
    with log.open('x', encoding='utf8') as f:
        f.write(proc.stdout)
        f.write(proc.stderr)
    if proc.returncode == 0 and 'GEOMETRY_AUDIT PASS' in proc.stdout:
        return True
    failed = [line.strip() for line in (proc.stdout+'\n'+proc.stderr).splitlines()
              if 'FAIL' in line and 'GEOMETRY_AUDIT FAIL' not in line]
    if (row['shape'] == 'ROUND' and proc.returncode == 1
            and 'GEOMETRY_AUDIT FAIL' in proc.stdout
            and not proc.stderr.strip() and failed
            and all(line == 'FAIL_PROFILE ROUND' for line in failed)):
        with log.open('a', encoding='utf8') as f:
            f.write('\nWARNING: ROUND profile not verified; no geometry PASS.\n')
        return False
    raise RuntimeError('Geometry audit failed or not verified')


def completed_ids(rows):
    if not batch.LEDGER.exists():
        return set()
    with batch.LEDGER.open(encoding='utf8', newline='') as f:
        reader = csv.DictReader(f)
        if tuple(reader.fieldnames or ()) != batch.FIELDS:
            raise RuntimeError('Ledger schema mismatch')
        records = list(reader)
    ids = [r['case_id'] for r in records]
    if len(set(ids)) != len(ids) or not set(ids).issubset({r['case_id'] for r in rows}):
        raise RuntimeError('Duplicate or unknown case in ledger')
    for r in records:
        expected = batch.ARCHIVES / (r['case_id']+'.zip')
        if r['run_state'] not in ('ARCHIVE_VERIFIED_RAW_RETAINED','ARCHIVE_VERIFIED_AND_RAW_REMOVED') or r['zip_path'] != str(expected) or not expected.is_file():
            raise RuntimeError('Recorded case lacks a verified archive: '+r['case_id'])
    return set(ids)


def mark_removed(case_id):
    with batch.LEDGER.open(encoding='utf8', newline='') as f:
        reader = csv.DictReader(f)
        if tuple(reader.fieldnames or ()) != batch.FIELDS:
            raise RuntimeError('Ledger schema mismatch')
        records = list(reader)
    matches = [r for r in records if r['case_id'] == case_id]
    if len(matches) != 1 or matches[0]['run_state'] != 'ARCHIVE_VERIFIED_RAW_RETAINED':
        raise RuntimeError('Unexpected ledger state; cannot mark removed')
    matches[0]['run_state'] = 'ARCHIVE_VERIFIED_AND_RAW_REMOVED'
    tmp = batch.LEDGER.with_name(batch.LEDGER.name+'.'+case_id+'.tmp')
    with tmp.open('x', encoding='utf8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=batch.FIELDS)
        writer.writeheader(); writer.writerows(records); f.flush(); os.fsync(f.fileno())
    os.replace(tmp, batch.LEDGER)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--execute', action='store_true')
    args = parser.parse_args()
    rows = batch.load_rows()
    problems = batch.preflight(rows)
    print('DESIGNS', len(rows), 'preflight:', problems, flush=True)
    if problems:
        return 2
    if not args.execute:
        return 0
    if not batch.AUDIT.is_file():
        raise FileNotFoundError(batch.AUDIT)
    from nbaffle_doe_orchestrator import NATIVE
    if not NATIVE.is_file() or not os.access(NATIVE, os.X_OK):
        raise RuntimeError('Numerical pocAudit missing or not executable: '+str(NATIVE))
    import nbaffle_fast_campaign as worker
    worker.BASE = batch.ROOT
    worker.NCORES = 14
    batch.ROOT.mkdir(parents=True, exist_ok=True)
    batch.ARCHIVES.mkdir(parents=True, exist_ok=True)
    with (batch.ROOT / '.batch.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        done = completed_ids(rows)
        print('COMPLETED',len(done),'REMAINING',len(rows)-len(done),flush=True)
        for row in rows:
          if row['case_id'] in done:
            continue
          run = batch.ROOT / row['case_id']
          try:
            if run.exists() or (batch.ARCHIVES / (row['case_id']+'.zip')).exists():
                raise FileExistsError('Existing case or archive; refusing to overwrite')
            if min(shutil.disk_usage(batch.ROOT).free, shutil.disk_usage(batch.ARCHIVES).free) < batch.MIN_HEADROOM:
                raise RuntimeError('Insufficient disk headroom')
            result = worker.run_case(dict(row, inlet_margin_mm='1.0', outlet_margin_mm='1.0'))
            geometry_ok = audit_geometry(run/'scalar_case', row, run/'geometry_v3.log')
            zipped = batch.archive_verified(run, row['case_id'])
            gate = result['gates']
            record = {**{k: row[k] for k in batch.FIELDS if k in row},
                      **{k: result[k] for k in ('MI_percent','DeltaP_Pa','conservation','stationarity_max_Linf','Cmin','Cmax')},
                      'conservation_ok':gate['conservation_ok'], 'stationarity_ok':gate['stationarity_ok'],
                      'bounds_ok':gate['bounds_ok'], 'geometry_ok':geometry_ok,
                      'scientific_QA':'HOLD', 'zip_path':str(zipped),
                      'run_state':'ARCHIVE_VERIFIED_RAW_RETAINED'}
            batch.append_row(record)
            if run.is_symlink() or run.resolve(strict=True).parent != batch.ROOT.resolve(strict=True) or run.name != row['case_id']:
                raise RuntimeError('Unsafe deletion target')
            shutil.rmtree(run)
            if run.exists():
                raise RuntimeError('Raw case still exists after removal')
            mark_removed(row['case_id'])
            print('ARCHIVE_VERIFIED_AND_RAW_REMOVED', row['case_id'], zipped, flush=True)
          except Exception as exc:
            with (batch.ROOT/'error.log').open('a', encoding='utf8') as f:
                f.write(row['case_id']+' '+repr(exc)+'\n')
                f.flush()
                os.fsync(f.fileno())
            print('ERROR; case preserved:', row['case_id'], repr(exc), flush=True)
            return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
