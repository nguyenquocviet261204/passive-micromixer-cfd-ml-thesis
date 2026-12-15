$ErrorActionPreference = 'Stop'
try {
    & wsl.exe -d Ubuntu -- bash /mnt/d/MICROMIXER_PROJECT/MICROMIXER_APP/launch_micromixer.sh
    if ($LASTEXITCODE -ne 0) { throw 'Could not start Micromixer. Please check WSL and the application environment.' }
    Start-Process 'http://localhost:8791/'
    & wsl.exe -d Ubuntu -- sleep 2147483647
} catch {
    Add-Type -AssemblyName PresentationFramework
    [System.Windows.MessageBox]::Show($_.Exception.Message, 'Micromixer') | Out-Null
}
