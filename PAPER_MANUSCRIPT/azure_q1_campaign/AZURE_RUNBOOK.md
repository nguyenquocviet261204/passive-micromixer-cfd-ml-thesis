# Azure Q1 CFD Campaign Runbook (72 Cases — Turnkey OpenFOAM v14 MPI)

## 1. Cấu hình Azure VM khuyến nghị
- **OS Image:** Ubuntu Server **24.04 LTS (x64 Gen2)**
- **VM Size khuyến nghị:**
  - **Nhanh nhất (~14–20 giờ xong trọn 72 ca):** `Standard_F32s_v2` (32 vCPU compute-optimized, 64 GB RAM) — dùng **Azure Spot** chỉ tốn khoảng **\$0.25–0.45/giờ (~$6–10 tổng cộng!)** hoặc On-Demand ~\$1.35/giờ.
  - **Tiết kiệm / Azure Student:** `Standard_F16s_v2` (16 vCPU, 32 GB RAM) — chạy hết 72 ca trong ~28–36 giờ.
- **OS Disk:** `64 GB Standard SSD` là dư dả (script tự xóa thư mục `processor*` sau mỗi ca nên toàn bộ 72 ca chỉ tốn **< 5 GB** đĩa!).

## 2. Chạy trên Azure VM (Copy–Paste đúng 4 lệnh)

### Bước 1: SSH vào Azure VM & tải mã nguồn
```bash
git clone https://github.com/nguyenquocviet261204/passive-micromixer-cfd-ml-thesis.git
cd passive-micromixer-cfd-ml-thesis/PAPER_MANUSCRIPT/azure_q1_campaign
```

### Bước 2: Cài OpenFOAM v14 + Python stack (chạy 1 lần duy nhất, ~3 phút)
```bash
bash setup_azure_vm.sh
source /opt/openfoam14/etc/bashrc
```

### Bước 3: Chạy kiểm tra khô 72 bộ lưới (`dry-run`, mất 2 giây)
```bash
python3 run_azure_q1_campaign.py --dry-run
```

### Bước 4: Mở `tmux` và khởi chạy toàn bộ 72 ca (tự động resume nếu đứt mạng / Spot restart)
```bash
tmux new -s q1cfd
source /opt/openfoam14/etc/bashrc
python3 run_azure_q1_campaign.py --batch ALL --np AUTO
```
- Thoát `tmux` mà vẫn để máy chạy ngầm: nhấn **`Ctrl+B` rồi nhấn `D`**.
- Quay lại xem tiến độ bất cứ lúc nào: `tmux attach -t q1cfd` hoặc xem bảng kết quả live:
  ```bash
  wc -l Q1_CAMPAIGN_RESULTS.csv && tail -n 10 Q1_CAMPAIGN_RESULTS.csv
  ```
- Có thể chạy tách lẻ từng Batch theo thứ tự ưu tiên nếu muốn kiểm tra sớm:
  1. `python3 run_azure_q1_campaign.py --batch GCI_NUMDIFF` *(6 ca — 4-level GCI + D=0, ~2 giờ)*
  2. `python3 run_azure_q1_campaign.py --batch VAL32_CONVERGE` *(32 ca — hội tụ 100% VAL-50, ~4–6 giờ)*
  3. `python3 run_azure_q1_campaign.py --batch HF_FINE_18` *(18 ca Fine ~1.52M ô cho Multi-Fidelity Co-Kriging + 6 Pareto Table 5, ~6–9 giờ)*
  4. `python3 run_azure_q1_campaign.py --batch OOD_MULTI_RE_D` *(16 ca đa Re/μ/D, ~2–3 giờ)*

## 3. Tải kết quả về sau khi chạy xong (chỉ 1 file CSV ~30 KB!)
Tải file `Q1_CAMPAIGN_RESULTS.csv` (và thư mục `case_summaries/`) về máy Windows bằng `scp`:
```powershell
scp azureuser@<IP_AZURE_VM>:~/passive-micromixer-cfd-ml-thesis/PAPER_MANUSCRIPT/azure_q1_campaign/Q1_CAMPAIGN_RESULTS.csv C:\Users\Mr. Viet\Desktop\
```
Sau khi có `Q1_CAMPAIGN_RESULTS.csv`, gửi file đó cho Antigravity — toàn bộ phần **Roache GCI + Multi-Fidelity PI-GPR Co-Kriging + 100% QA-Pass VAL-50 + Forchheimer Multi-Re/Multi-Pe OOD + bản thảo Q1 hoàn chỉnh** sẽ được chạy và cập nhật tự động!
