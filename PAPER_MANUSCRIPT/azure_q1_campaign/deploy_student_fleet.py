#!/usr/bin/env python3
"""
Autonomous Multi-Region Azure for Students Fleet Deployer for the 72-Case Q1 CFD Campaign.
Run directly inside Azure Cloud Shell (zero local az-login issues!):
  1. Scans all allowed regions from Azure for Students policy
  2. Intersects: Quota >= vCPU  AND  Zero Capacity Restrictions  AND  x64  AND  Cost-efficient B/D/F/E series
  3. Shows exact fleet plan, asks [y/N] confirmation (or --yes), deploys all VMs in parallel with fallback SKUs
  4. Embeds local Windows SSH pubkey + cloud-init (auto-installs OpenFOAM v14 & starts balanced --shard K/M in tmux)
"""
import argparse, json, re, subprocess, sys, tempfile, time
from pathlib import Path

RG = "rg-micromixer-q1"
PUBKEY = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIMhBXryfhvgkBYWeWiPRJ3OrbysU8G+a9OKyhUdQHWkH azure-q1-micromixer"
REPO_URL = "https://github.com/nguyenquocviet261204/passive-micromixer-cfd-ml-thesis.git"

# Strictly allow only cost-efficient general/compute/memory x64 families (exclude expensive GPU/FX/M/H/L)
GOOD_SKU_RE = re.compile(r"^Standard_(D|F|B|E)\d+[a-z]*(_v\d+)?$", re.I)


def run_json(cmd):
    out = subprocess.check_output(cmd, stderr=subprocess.DEVNULL)
    return json.loads(out.decode("utf-8"))


def get_allowed_regions():
    try:
        out = subprocess.check_output(
            ["az", "policy", "assignment", "list", "--query", "[].parameters.listOfAllowedLocations.value[]", "-o", "tsv"],
            stderr=subprocess.DEVNULL,
        ).decode("utf-8")
        regs = sorted(set(x.strip().lower() for x in out.splitlines() if x.strip()))
        if regs:
            return regs
    except Exception:
        pass
    return ["eastasia", "koreacentral", "centralindia", "indonesiacentral", "uaenorth"]


def scan_region(region):
    usages = run_json(["az", "vm", "list-usage", "-l", region, "-o", "json"])
    qmap = {u["name"]["value"].lower(): int(u["limit"]) - int(u["currentValue"]) for u in usages}
    total_avail = qmap.get("cores", 0)
    if total_avail < 2:
        return []

    skus = run_json(["az", "vm", "list-skus", "-l", region, "--resource-type", "virtualMachines", "-o", "json"])
    cands = []
    for s in skus:
        name = s.get("name", "")
        if not GOOD_SKU_RE.match(name):
            continue
        # Reject if region-level restriction exists (zone-only restrictions may still allow deployment on open zones)
        restrs = s.get("restrictions") or []
        region_blocked = any(r.get("type") == "Location" for r in restrs)
        if region_blocked:
            continue
        caps = {c["name"]: c["value"] for c in s.get("capabilities", [])}
        if caps.get("CpuArchitectureType", "x64") != "x64":
            continue
        vcpu = int(float(caps.get("vCPUs", 0)))
        ram = float(caps.get("MemoryGB", 0))
        fam = (s.get("family") or "").lower()
        fam_avail = qmap.get(fam, 0)
        if not (2 <= vcpu <= min(6, total_avail) and ram >= 4.0 and fam_avail >= vcpu):
            continue
        # Determine open zones if zone-restricted
        loc_info = (s.get("locationInfo") or [{}])[0]
        all_zones = set(loc_info.get("zones") or [])
        blocked_zones = set()
        for r in restrs:
            if r.get("type") == "Zone":
                blocked_zones.update((r.get("restrictionInfo") or {}).get("zones") or [])
        open_zones = sorted(all_zones - blocked_zones)
        if all_zones and not open_zones:
            continue  # all zones restricted!

        # Preference score: prefer 4 vCPU > 2 vCPU, prefer D/F/E over burstable B, prefer >=16GB RAM
        series_rank = {"D": 4, "F": 3, "E": 2, "B": 1}.get(name.split("_")[1][0].upper(), 0)
        cands.append({
            "region": region,
            "sku": name,
            "vcpu": vcpu,
            "ram": ram,
            "family": s.get("family", ""),
            "quota": fam_avail,
            "zone": open_zones[0] if open_zones else "",
            "score": (vcpu, series_rank, min(ram, 32.0), -ram),
        })
    cands.sort(key=lambda x: x["score"], reverse=True)
    return cands


def make_cloud_init(shard_k, shard_m, np_cores):
    return f"""#!/usr/bin/env bash
exec > /home/azureuser/bootstrap.log 2>&1
set -euxo pipefail
su - azureuser -c '
  git clone {REPO_URL} /home/azureuser/repo
  cd /home/azureuser/repo/PAPER_MANUSCRIPT/azure_q1_campaign
  bash setup_azure_vm.sh
  tmux new-session -d -s q1cfd "source /opt/openfoam14/etc/bashrc && python3 -u run_azure_q1_campaign.py --batch ALL --shard {shard_k}/{shard_m} --np {np_cores} 2>&1 | tee /home/azureuser/q1_run.log"
'
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--yes", action="store_true", help="Skip confirmation prompt and deploy immediately")
    ap.add_argument("--scan-only", action="store_true", help="Only scan regions and print deployable SKUs")
    args = ap.parse_args()

    print("=== [1/3] Scanning Azure for Students allowed regions & deployable x64 SKUs ===", flush=True)
    regions = get_allowed_regions()
    print(f"Allowed regions: {', '.join(regions)}", flush=True)

    region_cands = {}
    for r in regions:
        cands = scan_region(r)
        region_cands[r] = cands
        if cands:
            top = cands[0]
            print(f"  {r:18s}: BEST = {top['sku']:22s} ({top['vcpu']} vCPU, {top['ram']:4.0f} GB RAM, zone={top['zone'] or 'auto'}) | {len(cands)} candidates", flush=True)
        else:
            print(f"  {r:18s}: NO deployable x64 B/D/F/E SKU found", flush=True)

    active_regions = [r for r in regions if region_cands[r]]
    if not active_regions:
        print("\nERROR: No deployable x64 SKUs found in any allowed region!")
        sys.exit(1)

    # Ensure region with highest RAM (>=16 GB) is Shard 1 (since Shard 1 runs ULTRAFINE 3.07M cells!)
    active_regions.sort(key=lambda r: (region_cands[r][0]["ram"], region_cands[r][0]["vcpu"]), reverse=True)
    M = len(active_regions)
    tot_vcpu = sum(region_cands[r][0]["vcpu"] for r in active_regions)
    tot_ram = sum(region_cands[r][0]["ram"] for r in active_regions)
    print(f"\n=== FLEET PLAN: {M} parallel VMs | {tot_vcpu} total vCPUs | {tot_ram:.0f} GB total RAM ===")
    for i, r in enumerate(active_regions, 1):
        c = region_cands[r][0]
        tag = " [holds ULTRAFINE]" if i == 1 else ""
        print(f"  vm-q1-{i} | {r:18s} | {c['sku']:22s} | {c['vcpu']} vCPU | {c['ram']:4.0f} GB | Shard {i}/{M}{tag}")

    if args.scan_only:
        return

    if not args.yes:
        ans = input(f"\nDeploy all {M} VMs now and auto-start 72-case Q1 CFD campaign? [y/N]: ").strip().lower()
        if ans not in ("y", "yes"):
            print("Cancelled.")
            return

    print(f"\n=== [2/3] Ensuring Resource Group {RG} & deploying {M} VMs ===", flush=True)
    exists = subprocess.check_output(["az", "group", "exists", "-n", RG, "-o", "tsv"]).decode().strip().lower()
    if exists != "true":
        subprocess.check_call(["az", "group", "create", "-n", RG, "-l", "eastasia", "-o", "none"])

    deployed = []
    for i, r in enumerate(active_regions, 1):
        vm_name = f"vm-q1-{i}"
        ok = False
        # Try top 4 candidate SKUs in this region automatically if capacity changes mid-deploy
        for cand in region_cands[r][:4]:
            ci_path = Path(tempfile.gettempdir()) / f"cloudinit_q1_{i}.sh"
            ci_path.write_text(make_cloud_init(i, M, cand["vcpu"]), encoding="utf-8")
            cmd = [
                "az", "vm", "create",
                "-g", RG, "-n", vm_name, "-l", r,
                "--image", "Ubuntu2404",
                "--size", cand["sku"],
                "--os-disk-size-gb", "64",
                "--storage-sku", "StandardSSD_LRS",
                "--os-disk-delete-option", "Delete",
                "--nic-delete-option", "Delete",
                "--admin-username", "azureuser",
                "--ssh-key-values", PUBKEY,
                "--custom-data", str(ci_path),
                "--no-wait", "-o", "none",
            ]
            if cand["zone"]:
                cmd.extend(["--zone", cand["zone"]])
            print(f"  Launching {vm_name} in {r} ({cand['sku']}, zone={cand['zone'] or 'auto'}, Shard {i}/{M})...", flush=True)
            proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            if proc.returncode == 0:
                deployed.append((vm_name, r, cand["sku"], cand["vcpu"], cand["ram"]))
                ok = True
                break
            else:
                err_short = (proc.stderr or proc.stdout).strip().splitlines()[-1] if (proc.stderr or proc.stdout).strip() else "failed"
                print(f"    -> {cand['sku']} rejected ({err_short[:120]}), trying next candidate...", flush=True)
        if not ok:
            print(f"  WARNING: Could not deploy VM in {r}!", flush=True)

    if not deployed:
        print("ERROR: 0 VMs deployed.")
        sys.exit(1)

    print(f"\n=== [3/3] Waiting for {len(deployed)} VMs to finish provisioning (~90s) ===", flush=True)
    for _ in range(18):
        vms = run_json(["az", "vm", "list", "-g", RG, "-d", "-o", "json"])
        ready = [v for v in vms if v.get("publicIps") and "running" in (v.get("powerState") or "").lower()]
        if len(ready) >= len(deployed):
            break
        time.sleep(10)

    print("\n=== DEPLOYED FLEET & PUBLIC IPs (copy this table back to Antigravity!) ===")
    subprocess.call([
        "az", "vm", "list", "-g", RG, "-d",
        "--query", "[].{VM:name, Region:location, Size:hardwareProfile.vmSize, State:powerState, IP:publicIps}",
        "-o", "table",
    ])


if __name__ == "__main__":
    main()
