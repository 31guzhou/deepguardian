# DG local start script (ASCII-only for Windows PowerShell 5.1 compatibility)
# usage: powershell -ExecutionPolicy Bypass -File DG/scripts/start_all.ps1
$ErrorActionPreference = "Stop"
$DG_ROOT = Split-Path -Parent $PSScriptRoot
$py = "C:\\Users\\admin\\.dsh\\dsh-runtimes\\dsh-primary-runtime\\dependencies\\python\\python.exe"
if (-not (Test-Path $py)) { $py = "python" }
$node = "C:\\Users\\admin\\.dsh\\dsh-runtimes\\dsh-primary-runtime\\dependencies\\node\\bin\\node.exe"
if (-not (Test-Path $node)) { $node = "node" }

Write-Host "== 1) environment check =="
& $py "$DG_ROOT\\scripts\\env_check.py"

Write-Host "== 2) init MySQL schema (skips with PENDING when MySQL unavailable) =="
& $py "$DG_ROOT\\scripts\\init_db.py" --create-db

Write-Host "== 3) start Flask inference on :8081 =="
Start-Process -FilePath $py -ArgumentList "-m","inference.app" -WorkingDirectory $DG_ROOT -WindowStyle Minimized
Start-Sleep -Seconds 2

Write-Host "== 4) start worker =="
Start-Process -FilePath $py -ArgumentList "-m","inference.worker" -WorkingDirectory $DG_ROOT -WindowStyle Minimized

Write-Host "== 5) start gateway on :8080 =="
if (Test-Path (Join-Path $DG_ROOT "gateway\\src\\server.js")) {
  Start-Process -FilePath $node -ArgumentList "src/server.js" -WorkingDirectory (Join-Path $DG_ROOT "gateway") -WindowStyle Minimized
} else {
  Write-Host "PENDING: gateway source missing"
}

Write-Host "== 6) health checks =="
Start-Sleep -Seconds 2
try { Invoke-RestMethod -Uri "http://127.0.0.1:8081/healthz" -TimeoutSec 5 | ConvertTo-Json -Depth 4 } catch { Write-Host ("PENDING: inference healthz failed: " + $_) }
try { Invoke-RestMethod -Uri "http://127.0.0.1:8080/healthz" -TimeoutSec 5 | ConvertTo-Json -Depth 4 } catch { Write-Host ("PENDING: gateway healthz failed: " + $_) }
Write-Host "started. frontend: run npm run dev in the existing app repo with VITE_API_BASE_URL=http://127.0.0.1:8080"
