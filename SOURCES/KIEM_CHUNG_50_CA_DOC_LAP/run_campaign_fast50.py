"""Parallel 2-worker (2 x 4 MPI cores) campaign coordinator for remaining V50 cases.

Owner-authorized acceleration (2026-12-09):
- Runs 2 completely isolated single-case subprocesses concurrently (8/14 logical CPUs).
- Keeps NCORES=4 per case (identical domain decomposition to cases 1..15).
- Uses SHA-256-verified tailWriter in worker_fast50.py to write C only at steps 996..1000.
- Serializes Excel export, verified raw cleanup, and summary aggregation safely.
- Records any failed mesh/solver case truthfully in state/case_failures/ without blocking the queue.
"""
import argparse
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback

sys.dont_write_bytecode = True
os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['OMP_NUM_THREADS'] = '1'

import run_campaign_1000 as base
from common import ROOT, MODEL_SHA, now, save, sha, excel, remove_verified_new_run
from summarize_1000 import summarize

STATE, NATIVE, RESULTS = base.STATE, base.NATIVE, base.RESULTS
WORKERS_DIR = STATE / 'workers'
POLICY = 'ATTEMPT_ALL50_FAST2X4_SCALAR1000_20261209'
PROTOCOL = STATE / 'EXECUTION_PROTOCOL_FAST50_20261209.json'
MAX_WORKERS = 1


class GlobalSafetyStop(RuntimeError):
    pass


def check_resources():
    try:
        return base.resources(minimum=15)
    except Exception as error:
        raise GlobalSafetyStop(str(error)) from error


def ensure_no_external_solver():
    active = []
    for p in Path('/proc').iterdir():
        try:
            if p.name.isdigit() and (p / 'comm').read_text().strip() in (
                'foamRun',
                'mpirun',
                'blockMesh',
                'checkMesh',
            ):
                active.append(p.name)
        except (FileNotFoundError, ProcessLookupError, PermissionError):
            pass
    if active:
        raise GlobalSafetyStop('External CFD processes present at startup: ' + repr(active))


def load_failures(rows):
    known = {r['case_id']: r for r in rows}
    out = {}
    (STATE / 'case_failures').mkdir(exist_ok=True)
    for p in (STATE / 'case_failures').glob('V50_*.json'):
        v = json.loads(p.read_text())
        if v['case_id'] not in known or v['design'] != known[v['case_id']]:
            raise GlobalSafetyStop('Failure ledger differs from frozen plan')
        out[v['case_id']] = v
    return out


def record_failure(row, error_msg, stage, stderr_tail=''):
    name = row['case_id']
    run = NATIVE / name
    log = dict(
        failed_at=now(),
        case_id=name,
        design=row,
        status='CALCULATION_FAILED' if stage == 'CFD' else 'PUBLICATION_INCOMPLETE',
        stage=stage,
        error=error_msg,
        stderr_tail=stderr_tail[-4000:] if stderr_tail else '',
        native_case=str(run),
        raw_state='RETAINED_NO_CLEANUP',
        MI_percent=None,
        DeltaP_Pa=None,
        qualified=False,
        scientific_QA='HOLD',
        policy_version=POLICY,
        evidence_logs={p.name: sha(p) for p in run.glob('*.log') if p.is_file()} if run.exists() else {},
    )
    save(STATE / 'case_failures' / f'{name}.json', log, replace=True)
    print(f'{now()} CASE_FAILED_CONTINUING {name}: {error_msg}', flush=True)
    return log


def update_summary_files(done, failures):
    save(
        STATE / 'CASE_EXECUTION_SUMMARY_ALL50.json',
        dict(
            updated_at=now(),
            measured_cases=len(done),
            failed_cases=len(set(failures) - set(done)),
            attempted_cases=len(set(done) | set(failures)),
            measured_ids=sorted(done),
            failed_ids=sorted(set(failures) - set(done)),
            failed_cases_are_not_CFD_results=True,
            policy_version=POLICY,
        ),
        replace=True,
    )
    summarize()


def read_worker_progress(case_id):
    p = WORKERS_DIR / f'{case_id}.json'
    if p.is_file():
        try:
            return json.loads(p.read_text())
        except Exception:
            return {'case_id': case_id, 'phase': 'RUNNING'}
    return {'case_id': case_id, 'phase': 'STARTING'}


def write_coordinator_status(phase, done, failures, active_slots, res_info, **extra):
    active_list = [read_worker_progress(cid) for cid in sorted(active_slots)]
    primary = active_list[0] if active_list else {}
    payload = {
        'completed_cases': len(done),
        'qualified_cases': sum(d['result']['qualified'] for d in done.values()),
        'failed_cases': len(set(failures) - set(done)),
        'attempted_cases': len(set(done) | set(failures)),
        'remaining_cases': 50 - len(set(done) | set(failures)),
        'parallel_workers_active': len(active_list),
        'max_parallel_workers': MAX_WORKERS,
        'cores_per_worker': 4,
        'policy_version': POLICY,
        'current_case': primary.get('case_id'),
        'command': primary.get('command'),
        'command_log': primary.get('command_log', ''),
        'solver_pid': primary.get('solver_pid'),
        'solver_time': primary.get('solver_time'),
        'command_elapsed_seconds': primary.get('command_elapsed_seconds'),
        'active_workers': active_list,
        'resources': res_info,
        'updated_at': now(),
        'driver_pid': os.getpid(),
        'phase': phase,
        **extra,
    }
    save(STATE / 'status.json', payload, replace=True)


def finalize_and_publish(case_id, row, plan):
    ready_path = WORKERS_DIR / f'{case_id}_ready.json'
    if not ready_path.is_file():
        raise RuntimeError(f'Missing ready payload for {case_id}')
    ready = json.loads(ready_path.read_text())
    result = ready['result']
    archive = ready['archive']
    run = NATIVE / case_id
    destination = RESULTS / case_id
    zip_path = destination / f'{case_id}.zip'
    xlsx_path = destination / f'{case_id}.xlsx'

    payload_path = STATE / f'{case_id}_excel_payload.json'
    save(
        payload_path,
        dict(
            design=row,
            result=result,
            archive=archive,
            model_sha256=MODEL_SHA,
            prediction_frozen_at=plan['created_at'],
        ),
        replace=True,
    )
    excel('case', payload_path, xlsx_path, None)
    receipt = dict(
        design=row,
        result=result,
        archive=archive,
        excel_sha256=sha(xlsx_path),
        finished_at=now(),
        raw_state='VERIFIED_ARCHIVE_RAW_RETAINED',
    )
    record_path = STATE / 'records' / f'{case_id}.json'
    save(record_path, receipt)
    remove_verified_new_run(
        run,
        NATIVE,
        zip_path,
        {**archive, 'excel_sha256': receipt['excel_sha256']},
        xlsx_path,
    )
    receipt['raw_state'] = 'VERIFIED_ARCHIVE_RAW_REMOVED'
    save(record_path, receipt, replace=True)
    ready_path.unlink(missing_ok=True)
    (WORKERS_DIR / f'{case_id}.json').unlink(missing_ok=True)
    return receipt


def execute(plan):
    ensure_no_external_solver()
    WORKERS_DIR.mkdir(parents=True, exist_ok=True)
    my_ticks = Path(f'/proc/{os.getpid()}/stat').read_text().split()[21]
    save(
        STATE / 'LAUNCH.json',
        dict(
            pid=os.getpid(),
            launched_at=now(),
            log=str(STATE / 'campaign_fast50_20261209.log'),
            policy=POLICY,
            linux_process_start_ticks=my_ticks,
        ),
        replace=True,
    )
    save(
        STATE / 'status.json',
        dict(
            phase='VERIFYING_EXISTING_ARCHIVES',
            policy_version=POLICY,
            driver_pid=os.getpid(),
            updated_at=now(),
        ),
        replace=True,
    )
    rows = plan['cases']
    done = base.completed(rows)
    failures = load_failures(rows)

    if not PROTOCOL.exists():
        save(
            PROTOCOL,
            dict(
                created_at=now(),
                policy_version=POLICY,
                user_authorization='Owner approved 2x4 parallel execution + tailWriter 996..1000 scalar write optimization.',
                max_parallel_workers=MAX_WORKERS,
                cores_per_worker=4,
                scalar_max_end=1000,
                scalar_extensions_enabled=False,
                scalar_io_optimization='writeObjects C at steps 996..1000 only; SHA-256 verified bit-identical to writeInterval 1',
                numerical_thresholds_unchanged=True,
                physics_unchanged=True,
                geometry_unchanged=True,
                predictions_unchanged=True,
                driver_sha256=sha(Path(__file__)),
                single_worker_sha256=sha(ROOT / 'single_case_fast50.py'),
                worker_sha256=sha(ROOT / 'worker_fast50.py'),
                plan_sha256=sha(ROOT / 'frozen/plan.json'),
                scientific_QA='HOLD',
            ),
        )

    queue = [r for r in rows if r['case_id'] not in done and r['case_id'] not in failures]
    active = {}  # case_id -> (row, Popen, log_handle, log_path)
    last_status = 0.0

    print(
        f'{now()} FAST50_START completed={len(done)} failed={len(failures)} pending={len(queue)} workers={MAX_WORKERS}x4',
        flush=True,
    )

    try:
        while queue or active:
            stop_requested = (STATE / 'STOP_AFTER_CURRENT').exists()
            res_info = check_resources()

            # Fill empty worker slots up to MAX_WORKERS
            while not stop_requested and queue and len(active) < MAX_WORKERS:
                row = queue.pop(0)
                cid = row['case_id']
                if (RESULTS / cid).exists() or (NATIVE / cid).exists():
                    failures[cid] = record_failure(
                        row, 'FileExistsError: Existing case/output retained, no blind overwrite', 'CFD'
                    )
                    update_summary_files(done, failures)
                    continue
                wlog_path = WORKERS_DIR / f'{cid}_subprocess.log'
                f_handle = wlog_path.open('wb')
                proc = subprocess.Popen(
                    [sys.executable, '-B', '-u', str(ROOT / 'single_case_fast50.py'), cid],
                    cwd=ROOT,
                    stdout=f_handle,
                    stderr=subprocess.STDOUT,
                    stdin=subprocess.DEVNULL,
                    start_new_session=True,
                    env={**os.environ, 'OPENBLAS_NUM_THREADS': '1', 'OMP_NUM_THREADS': '1'},
                )
                active[cid] = (row, proc, f_handle, wlog_path)
                print(f'{now()} DISPATCHED #{row["run_order"]:02d} {cid} (pid={proc.pid}, active={len(active)})', flush=True)

            # Check finished workers
            finished_ids = [cid for cid, (_, proc, _, _) in active.items() if proc.poll() is not None]
            for cid in finished_ids:
                row, proc, f_handle, wlog_path = active.pop(cid)
                rc = proc.returncode
                f_handle.close()
                tail_txt = wlog_path.read_text(errors='replace')[-4000:] if wlog_path.is_file() else ''
                if rc == 0:
                    try:
                        write_coordinator_status('PUBLISHING_EXCEL', done, failures, active, res_info, publishing_case=cid)
                        receipt = finalize_and_publish(cid, row, plan)
                        done[cid] = receipt
                        update_summary_files(done, failures)
                        print(
                            f'{now()} CASE_COMPLETE #{row["run_order"]:02d} {cid} qualified={receipt["result"]["qualified"]} '
                            f'done={len(done)}/50',
                            flush=True,
                        )
                    except GlobalSafetyStop:
                        raise
                    except Exception as pub_err:
                        failures[cid] = record_failure(row, repr(pub_err), 'PUBLICATION', traceback.format_exc())
                        update_summary_files(done, failures)
                else:
                    failures[cid] = record_failure(row, f'Worker exited with code {rc}', 'CFD', tail_txt)
                    update_summary_files(done, failures)

            now_mono = time.monotonic()
            if now_mono - last_status >= 10 or finished_ids:
                res_info = check_resources()
                write_coordinator_status('RUNNING' if active else 'IDLE', done, failures, active, res_info)
                last_status = now_mono

            if stop_requested and not active:
                res_info = check_resources()
                write_coordinator_status('STOPPED_BY_REQUEST', done, failures, active, res_info)
                print(f'{now()} STOPPED_BY_REQUEST', flush=True)
                return

            if active:
                time.sleep(3)

        res_info = check_resources()
        final_phase = 'ALL_50_COMPLETE' if len(done) == 50 else 'ALL_50_ATTEMPTED_WITH_FAILURES'
        write_coordinator_status(final_phase, done, failures, active, res_info, scientific_QA='HOLD_PENDING_REVIEW')
        print(f'{now()} {final_phase} done={len(done)} failed={len(failures)}', flush=True)
    except BaseException as err:
        # Cleanly terminate any active child worker groups on global safety hold
        for cid, (_, proc, f_handle, _) in list(active.items()):
            if proc.poll() is None:
                try:
                    os.killpg(proc.pid, 15)
                except ProcessLookupError:
                    pass
            f_handle.close()
        try:
            res_info = base.resources(minimum=1)
        except Exception:
            res_info = {}
        write_coordinator_status('HOLD', done, failures, {}, res_info, error=repr(err), raw_cases_retained=True)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute', action='store_true')
    args = parser.parse_args()
    plan, res = base.preflight()
    print(json.dumps(dict(preflight='PASS', resources=res, policy=POLICY, max_workers=MAX_WORKERS)), flush=True)
    if not args.execute:
        return
    with (STATE / '.campaign.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        execute(plan)


if __name__ == '__main__':
    main()
