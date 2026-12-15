#!/bin/bash
set -eu
app_dir=/mnt/d/MICROMIXER_PROJECT/MICROMIXER_APP
unit=micromixer-desktop-app.service
if systemctl --user is-active --quiet "$unit"; then
  pid=$(systemctl --user show "$unit" -p MainPID --value 2>/dev/null || echo 0)
  needs_restart=0
  if [ -n "$pid" ] && [ "$pid" -gt 0 ] && [ -e "/proc/$pid" ]; then
    for src in "$app_dir"/app_v9.py "$app_dir"/lucian_ui_v9.py "$app_dir"/geometry_view_v9.py "$app_dir"/precomputed_designs_v9.py "$app_dir"/app_styles_v9.css; do
      if [ -f "$src" ] && [ "$src" -nt "/proc/$pid" ]; then
        needs_restart=1
        break
      fi
    done
  fi
  if [ "$needs_restart" -eq 1 ]; then
    systemctl --user restart "$unit"
  fi
else
  if systemctl --user show "$unit" -p LoadState --value | grep -qx loaded; then
    systemctl --user start "$unit"
  else
    systemd-run --user --unit=micromixer-desktop-app --working-directory="$app_dir" \
      "$app_dir/.venv/bin/python" -B -m streamlit run "$app_dir/app_v9.py" \
      --server.port 8791 --server.address 127.0.0.1 --server.headless true \
      --server.fileWatcherType none --browser.gatherUsageStats false >/dev/null 2>&1
  fi
fi
curl -fsS --retry 90 --retry-delay 1 --retry-connrefused http://127.0.0.1:8791/_stcore/health >/dev/null 2>&1
