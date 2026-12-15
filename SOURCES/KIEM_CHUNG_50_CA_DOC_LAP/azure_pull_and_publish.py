"""Pull completed ZIP + ready JSON from all 4 Azure VMs, verify SHA-256, export Excel, and update V2 summaries."""
import json, os, pathlib, shutil, subprocess, sys

sys.path.insert(0, '/mnt/d/MICROMIXER_PROJECT/VALIDATION_50_20261207')
from common import ROOT, MODEL_SHA, sha, save, excel, now, verify_archive
from summarize_1000 import summarize
import run_campaign_1000 as base

KEY = str(pathlib.Path.home() / '.ssh/id_ed25519_azure_v50')
SSH_OPTS = ['-i', KEY, '-o', 'StrictHostKeyChecking=no', '-o', 'UserKnownHostsFile=/dev/null', '-o', 'ConnectTimeout=15']
PLAN_SHARD = json.loads((ROOT / 'state/AZURE_SHARD_PLAN_20261209.json').read_text())
FROZEN_PLAN = json.loads((ROOT / 'frozen/plan.json').read_text())
ROW_BY_ID = {r['case_id']: r for r in FROZEN_PLAN['cases']}
STATE, RESULTS = ROOT / 'state', ROOT / 'KET_QUA'

pulled = 0
for name, ip in PLAN_SHARD['ips'].items():
    p = subprocess.run(
        ['ssh', *SSH_OPTS, f'azureuser@{ip}', 'ls ~/v50_cloud/OUT/V50_*_ready.json 2>/dev/null || true'],
        text=True, capture_output=True, timeout=20
    )
    ready_files = [line.strip() for line in p.stdout.splitlines() if line.strip()]
    for rpath in ready_files:
        cid = pathlib.Path(rpath).name.replace('_ready.json', '')
        rec_path = STATE / 'records' / f'{cid}.json'
        if rec_path.is_file():
            continue
        print(f'[{name} {ip}] Pulling {cid}...', flush=True)
        dest_dir = RESULTS / cid
        dest_dir.mkdir(exist_ok=True)
        local_ready = STATE / 'workers' / f'{cid}_azure_ready.json'
        local_ready.parent.mkdir(parents=True, exist_ok=True)
        local_zip_part = dest_dir / f'{cid}.zip.pulling'
        local_zip = dest_dir / f'{cid}.zip'

        subprocess.run(['scp', *SSH_OPTS, f'azureuser@{ip}:{rpath}', str(local_ready)], check=True)
        ready = json.loads(local_ready.read_text())
        if not local_zip.is_file():
            subprocess.run(['scp', *SSH_OPTS, f'azureuser@{ip}:~/v50_cloud/OUT/{cid}/{cid}.zip', str(local_zip_part)], check=True)
            assert sha(local_zip_part) == ready['archive']['zip_sha256'], f'ZIP SHA mismatch on {cid}'
            verify_archive(local_zip_part, ready['archive']['files_sha256'], cid)
            os.replace(local_zip_part, local_zip)

        row = ROW_BY_ID[cid]
        payload_path = STATE / f'{cid}_excel_payload.json'
        save(
            payload_path,
            dict(
                design=row,
                result=ready['result'],
                archive=ready['archive'],
                model_sha256=MODEL_SHA,
                prediction_frozen_at=FROZEN_PLAN['created_at'],
            ),
            replace=True,
        )
        xlsx_path = dest_dir / f'{cid}.xlsx'
        if not xlsx_path.is_file():
            chk = STATE / f'checked_{cid}.xlsx'
            if chk.is_file():
                chk.unlink()
            excel('case', payload_path, xlsx_path, None)
        receipt = dict(
            design=row,
            result=ready['result'],
            archive=ready['archive'],
            excel_sha256=sha(xlsx_path),
            finished_at=now(),
            raw_state='VERIFIED_AZURE_ARCHIVE_PULLED',
        )
        save(rec_path, receipt, replace=True)
        # Clear any old failure entry if previously failed locally
        old_fail = STATE / 'case_failures' / f'{cid}.json'
        if old_fail.is_file():
            old_fail.unlink()
        pulled += 1
        print(f'  PUBLISHED {cid} -> MI={ready["result"]["MI_percent"]:.2f}%, DP={ready["result"]["DeltaP_Pa"]:.2f} Pa', flush=True)

if pulled > 0:
    summarize()
    print(f'Successfully pulled and published {pulled} Azure cases! Summary CSV/JSON/PNG updated.')
else:
    print('No new completed Azure cases ready to pull yet.')
