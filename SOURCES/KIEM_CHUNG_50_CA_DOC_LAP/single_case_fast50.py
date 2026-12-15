"""Isolated single-case execution worker for 2-slot parallel fast50 campaign.

Preserves 100% of physics, mesh, tolerances, 4-core MPI decomposition, native
pocAudit checks, and SHA-256 archive verification. Never modifies frozen inputs.
"""
import argparse
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import selectors
import shutil
import signal
import subprocess
import sys
import time

sys.dont_write_bytecode = True
os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['OMP_NUM_THREADS'] = '1'

from common import ROOT, MODEL_SHA, now, sha, save, tree_hashes, verify_archive
import zipfile

STATE = ROOT / 'state'
WORKERS_DIR = STATE / 'workers'
NATIVE = Path('/home/mr_viet/MICROMIXER_RUNS/VALIDATION_50_20261207')
RESULTS = ROOT / 'KET_QUA'
CORES = 4
MAX_CASE_SECONDS = 14400
POLICY = 'ATTEMPT_ALL50_FAST2X4_SCALAR1000_20261209'
PROTOCOL = STATE / 'EXECUTION_PROTOCOL_FAST50_20261209.json'


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def check_resources(minimum_gib=15):
    free = {p: shutil.disk_usage(p).free / 1024**3 for p in ('/mnt/c', '/mnt/d', str(NATIVE))}
    mem = next(
        int(x.split()[1]) / 1024
        for x in Path('/proc/meminfo').read_text().splitlines()
        if x.startswith('MemAvailable:')
    )
    if min(free.values()) < minimum_gib or mem < 1024:
        raise RuntimeError(f'Resource hold: free GiB {free}, RAM available MiB {mem}')
    return dict(free_GiB=free, available_memory_MiB=mem)


def archive_verified_fast(run, destination):
    """Stage and SHA-verify ZIP on fast native Linux SSD, then move atomically to D:."""
    run = Path(run).resolve(strict=True)
    destination = Path(destination)
    if destination.exists():
        raise FileExistsError(destination)
    expected = tree_hashes(run)
    if not expected or 'ARCHIVE_MANIFEST.json' in expected:
        raise RuntimeError('Empty or unexpected archive source')
    total = sum((run / p).stat().st_size for p in expected)
    if shutil.disk_usage(destination.parent).free < total + 15 * 1024**3:
        raise RuntimeError('Insufficient archive headroom on D:. Raw case retained.')
    if shutil.disk_usage(NATIVE).free < total + 15 * 1024**3:
        raise RuntimeError('Insufficient staging headroom on native SSD. Raw case retained.')

    local_tmp = NATIVE / f'.{run.name}.zip.staging'
    if local_tmp.exists():
        local_tmp.unlink()
    try:
        with zipfile.ZipFile(
            local_tmp, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=4, allowZip64=True
        ) as z:
            for relative in expected:
                z.write(run / relative, run.name + '/' + relative)
            z.writestr(
                run.name + '/ARCHIVE_MANIFEST.json',
                json.dumps(
                    dict(
                        case_id=run.name,
                        files_sha256=expected,
                        created_at=now(),
                        note='Integrity manifest, not independent proof of physical validity.',
                    ),
                    ensure_ascii=False,
                    indent=2,
                ),
            )
        verify_archive(local_tmp, expected, run.name)
        if tree_hashes(run) != expected:
            raise RuntimeError('Source changed during compression. Raw retained.')
        zip_digest = sha(local_tmp)
        zip_bytes = local_tmp.stat().st_size

        dest_tmp = destination.with_suffix('.zip.partial')
        if dest_tmp.exists():
            dest_tmp.unlink()
        shutil.copy2(local_tmp, dest_tmp)
        if sha(dest_tmp) != zip_digest:
            dest_tmp.unlink(missing_ok=True)
            raise RuntimeError('Cross-filesystem copy SHA mismatch')
        os.replace(dest_tmp, destination)
    finally:
        if local_tmp.exists():
            local_tmp.unlink()

    return dict(
        zip_sha256=zip_digest,
        files_sha256=expected,
        raw_bytes=total,
        zip_bytes=zip_bytes,
        verification='CRC_AND_EVERY_MEMBER_SHA256',
        verified_at=now(),
    )


def run_single_case(case_id):
    WORKERS_DIR.mkdir(parents=True, exist_ok=True)
    plan = json.loads((ROOT / 'frozen/plan.json').read_text())
    row = next(r for r in plan['cases'] if r['case_id'] == case_id)
    case_start = time.monotonic()
    progress_file = WORKERS_DIR / f'{case_id}.json'

    def update_progress(phase, **extra):
        payload = {
            'case_id': case_id,
            'run_order': row['run_order'],
            'shape': row['shape'],
            'N_baffles': row['N_baffles'],
            'worker_pid': os.getpid(),
            'phase': phase,
            'case_elapsed_seconds': round(time.monotonic() - case_start, 1),
            'updated_at': now(),
            **extra,
        }
        save(progress_file, payload, replace=True)

    lib = ROOT / 'frozen/cfd_resources'
    sys.path.insert(0, str(lib))
    from nbaffle_mesh_generator import generate, legacy
    from nbaffle_doe_orchestrator import save_new
    from validation_orchestrator import extract_mi_and_deltap
    from validation_qa_preflight import gates_from_stored_audit
    import run_lhs50_batch_2 as geometry

    geometry.batch.AUDIT = lib / 'native_bin/pocGeometryAuditV3'
    w = load_module(f'worker_fast50_{case_id}', ROOT / 'worker_fast50.py')
    w.LIB, w.HIST, w.BASE, w.ARCHIVE, w.NCORES = lib, lib / 'templates', NATIVE, RESULTS, CORES
    w.generate, w.legacy, w.save_new, w.sha = generate, legacy, save_new, sha
    w.extract_mi_and_deltap, w.gates_from_stored_audit = extract_mi_and_deltap, gates_from_stored_audit

    def checked_generate(*args):
        output = generate(*args)
        run = NATIVE / case_id
        save(run / 'MESH_GENERATOR_METADATA.json', output[1])
        return output

    def supervised_command(case, args, log, timeout):
        env = {**os.environ, 'OMP_NUM_THREADS': '1', 'OPENBLAS_NUM_THREADS': '1'}
        shell = '. /opt/openfoam14/etc/bashrc >/dev/null 2>&1; exec stdbuf -oL -eL "$@"'
        started = last = time.monotonic()
        pending = ''
        latest = None
        with log.open('xb') as out:
            with subprocess.Popen(
                ['bash', '-c', shell, 'validation', *map(str, args)],
                cwd=case,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                bufsize=0,
                env=env,
                start_new_session=True,
            ) as process:
                update_progress(
                    'RUNNING',
                    command=[str(a) for a in args],
                    command_log=str(log),
                    solver_pid=process.pid,
                    solver_time=latest,
                    command_elapsed_seconds=0,
                )
                try:
                    with selectors.DefaultSelector() as selector:
                        selector.register(process.stdout, selectors.EVENT_READ)
                        while selector.get_map():
                            tick = time.monotonic()
                            if tick - started > timeout:
                                raise TimeoutError('Command wall-clock cap exceeded: ' + str(args[0]))
                            for event, _ in selector.select(timeout=1):
                                chunk = os.read(event.fileobj.fileno(), 65536)
                                if not chunk:
                                    selector.unregister(event.fileobj)
                                    continue
                                out.write(chunk)
                                out.flush()
                                pending += chunk.decode('utf8', errors='replace')
                                while '\n' in pending:
                                    line, pending = pending.split('\n', 1)
                                    if re.match(r'^Time\s*=', line):
                                        latest = line
                                    if any(
                                        x in line
                                        for x in (
                                            'SIMPLE solution converged',
                                            'Mesh OK.',
                                            'FOAM FATAL',
                                            'POC_AUDIT_COMPLETE',
                                        )
                                    ):
                                        print(f'[{case_id}] {line}', flush=True)
                            if tick - last >= 10:
                                check_resources()
                                update_progress(
                                    'RUNNING',
                                    command=[str(a) for a in args],
                                    command_log=str(log),
                                    solver_pid=process.pid,
                                    solver_time=latest,
                                    command_elapsed_seconds=round(tick - started),
                                )
                                last = tick
                    code = process.wait(timeout=max(1, timeout - (time.monotonic() - started)))
                except BaseException:
                    if process.poll() is None:
                        try:
                            os.killpg(process.pid, signal.SIGTERM)
                            process.wait(timeout=10)
                        except ProcessLookupError:
                            pass
                        except subprocess.TimeoutExpired:
                            os.killpg(process.pid, signal.SIGKILL)
                            process.wait(timeout=10)
                    raise
        if code:
            raise RuntimeError(f'Command exited {code}: {log}')
        print(f'[{case_id}] COMMAND_COMPLETE {args[0]} {time.monotonic() - started:.1f}s', flush=True)

    def command(case, args, log, timeout):
        check_resources()
        remaining = MAX_CASE_SECONDS - (time.monotonic() - case_start)
        if remaining <= 0:
            raise TimeoutError('Case reached predeclared four-hour cap')
        if args[0] == 'blockMesh':
            p = case / 'system/controlDict'
            text = p.read_text()
            if 'purgeWrite 0;' not in text:
                raise RuntimeError('Unexpected original flow storage policy')
            p.write_text(text.replace('purgeWrite 0;', 'purgeWrite 2;'))
            save(
                case.parent.parent / 'STORAGE_POLICY.json',
                dict(
                    flow_purgeWrite=2,
                    scalar_write='tailWriter_996_to_1000_only',
                    physics_or_tolerances_changed=False,
                ),
            )
        supervised_command(case, args, log, min(timeout, remaining))
        if args[0] == 'checkMesh':
            audit_row = {k: str(v) for k, v in row.items()}
            geometry_ok = geometry.audit_geometry(case, audit_row, case.parent.parent / 'geometry_v3.log')
            save(
                case.parent.parent / 'GEOMETRY_CHECK.json',
                dict(geometry_ok=geometry_ok, native_geometry_v3='PASS' if geometry_ok else 'UNVERIFIED'),
            )

    def audited_scalar(case, field_time, log):
        command(case, [lib / 'native_bin/pocAudit', '-case', case, '-fieldTime', field_time], log, 300)
        lines = log.read_text().splitlines()
        audits = [json.loads(line[len('POC_AUDIT ') :]) for line in lines if line.startswith('POC_AUDIT ')]
        if len(audits) != 1 or not any('POC_AUDIT_COMPLETE' in line for line in lines):
            raise RuntimeError('Native audit incomplete or ambiguous')
        audit = audits[0]
        tracer = audit['tracer_in_advective_m3_s']
        keys = (
            'assembly_vs_flux_plus_bounded_Linf_m3_s',
            'native_residual_plus_Ax_minus_b_Linf_m3_s',
            'matrix_flux_vs_physical_flux_Linf_m3_s',
            'diffusive_flux_vs_snGrad_Linf_m3_s',
            'global_surface_theorem_error_m3_s',
        )
        if tracer <= 0 or not all(math.isfinite(float(audit[k])) for k in keys):
            raise RuntimeError('Audit measurement unusable')
        if audit['internal_C_change_Linf'] != 0:
            raise RuntimeError('Audit changed the field. Integrity failure.')
        audit['_v2_operator_identity_ok'] = all(abs(audit[k]) / tracer <= 1e-10 for k in keys)
        return audit

    w.command = command
    w.generate = checked_generate
    w.audited_scalar = audited_scalar

    update_progress('CASE_START')
    result, scalar = w.run_case(row)
    run = NATIVE / case_id
    result['scalar_final_time'] = 1000
    geom = json.loads((run / 'GEOMETRY_CHECK.json').read_text())
    result['operator_identity_ok'] = all(
        json.loads((run / 'retained_5_snapshots' / f'audit_{i:04d}.json').read_text())['audit'].get(
            '_v2_operator_identity_ok', False
        )
        for i in range(996, 1001)
    )
    qualified = bool(
        all(result['gates'].get(k) is True for k in ('conservation_ok', 'stationarity_ok', 'bounds_ok'))
        and geom['geometry_ok']
        and result.get('operator_identity_ok', True)
        and result.get('flow_converged', True)
        and result.get('mesh_quality_ok') is True
    )
    result.update(
        geom,
        native_geometry='SEE_NATIVE_V3',
        checkpoint_interrupt_recovery='NOT_VALIDATED',
        policy_version=POLICY,
        qualified=qualified,
        elapsed_seconds_before_archive=time.monotonic() - case_start,
    )
    if not all(math.isfinite(float(result[k])) for k in ('MI_percent', 'DeltaP_Pa')):
        raise ValueError('Non-finite result cannot be published')

    (scalar / f'{case_id}.foam').touch(exist_ok=False)
    save(run / 'FINAL_RESULT.json', result)
    save(
        run / 'INPUT_AND_FROZEN_PREDICTION.json',
        dict(
            design=row,
            model_sha256=MODEL_SHA,
            plan_sha256=sha(ROOT / 'frozen/plan.json'),
            prediction_frozen_at=plan['created_at'],
        ),
    )
    if PROTOCOL.is_file():
        shutil.copy2(PROTOCOL, run / 'EXECUTION_PROTOCOL_FAST50.json')

    destination = RESULTS / case_id
    destination.mkdir(exist_ok=False)
    update_progress('ARCHIVING_ZIP')
    archive = archive_verified_fast(run, destination / f'{case_id}.zip')

    ready_file = WORKERS_DIR / f'{case_id}_ready.json'
    save(ready_file, dict(case_id=case_id, design=row, result=result, archive=archive), replace=True)
    update_progress('READY_FOR_EXCEL_PUBLISH', zip_bytes=archive['zip_bytes'], qualified=qualified)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('case_id')
    args = parser.parse_args()
    run_single_case(args.case_id)
