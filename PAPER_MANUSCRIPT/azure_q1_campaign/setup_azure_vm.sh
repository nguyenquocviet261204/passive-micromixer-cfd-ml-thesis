#!/usr/bin/env bash
# Turnkey Azure VM Setup Script (Ubuntu 24.04 LTS / 22.04 LTS)
# Installs OpenFOAM v14 (Foundation) + Python scientific stack + tmux
set -euo pipefail

echo "=== [1/4] Updating APT and installing base tools ==="
sudo apt-get update -y
sudo apt-get install -y wget gnupg2 lsb-release ca-certificates git tmux htop python3 python3-pip python3-numpy python3-pandas python3-scipy

echo "=== [2/4] Adding OpenFOAM Foundation APT repository ==="
sudo sh -c "wget -O - https://dl.openfoam.org/gpg.key > /etc/apt/trusted.gpg.d/openfoam.asc"
sudo add-apt-repository -y http://dl.openfoam.org/ubuntu
sudo apt-get update -y

echo "=== [3/4] Installing OpenFOAM v14 (openfoam14) ==="
sudo apt-get install -y openfoam14

echo "=== [4/4] Verifying OpenFOAM v14 & MPI environment ==="
if ! grep -q "/opt/openfoam14/etc/bashrc" ~/.bashrc; then
    echo "source /opt/openfoam14/etc/bashrc" >> ~/.bashrc
fi

set +u
source /opt/openfoam14/etc/bashrc
set -u

echo "OpenFOAM Version : ${WM_PROJECT_VERSION:-unknown}"
echo "blockMesh        : $(which blockMesh)"
echo "foamRun          : $(which foamRun)"
echo "mpirun           : $(which mpirun)"
echo "CPU cores (nproc): $(nproc)"
df -h .

echo "=== SETUP COMPLETE! Ready to run run_azure_q1_campaign.py inside tmux ==="
