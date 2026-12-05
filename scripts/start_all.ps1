# DG local start script (ASCII-only for Windows PowerShell 5.1 compatibility)
# usage: powershell -ExecutionPolicy Bypass -File DG/scripts/start_all.ps1
#
# Changes (Phase F - real GPU + same-origin frontend):
#  1) prefers DG/.venv (real torch 2.11.0+cu128) over the bare DSH runtime python
#  2) loads DG/.env into the process environment before starting anything
#  3) gateway serves web/dist on :8080, so the browser uses http://127.0.0.1:8080 only
$ErrorActionPreference = "Stop"
$DG_ROOT = Split-Path -Parent $PSScriptRoot

# 1) python: project venv first (has torch/cu128), then bundled runtime, then PATH
$venvPy = Join-Path $DG_ROOT ".venv\Scripts\python.exe"
$py = "C:\\Users\\admin\\.dsh\\dsh-runtimes\\dsh-primary-runtime\\dependencies\\python\\python.exe"
if (Test-Path $venvPy) { $py = $venvPy }
elseif (-not (Test-Path $py)) { $py = "python" }
$node = "C:\\Users\\admin\\.dsh\\dsh-runtimes\\dsh-primary-runtime\\dependencies\\node\\bin\\node.exe"
if (-not (Test-Path $node)) { $node = "node" }
Write-Host "python: $py"
Write-Host "node:   $node"

# 2) .env -> process env (KEY=VALUE; # comments and blank lines ignored)
$envFile = Join-Path $DG_ROOT ".env"
if (Test-Path $envFile) {
  foreach ($line in Get-Content $envFile) {
    $trimmed = $line.Trim()
    if ($trimmed -eq "" -or $trimmed.StartsWith("#")) { continue }
    $idx = $trimmed.IndexOf("=")
    if ($idx -lt 1) { continue }
    $key = $trimmed.Substring(0, $idx).Trim()
    $val = $trimmed.Substring($idx + 1).Trim()
    [Environment]::SetEnvironmentVariable($key, $val, "Process")
  }
  Write-Host "env:    $envFile loaded (DG_DEEP_BACKEND=$env:DG_DEEP_BACKEND, DG_DEVICE=$env:DG_DEVICE)"
}

Write-Host "== 1) environment check =="
& $py "$DG_ROOT/scripts/env_check.py"

Write-Host "== 2) init MySQL schema (skips with PENDING when MySQL unavailable) =="
& $py "$DG_ROOT/scripts/init_db.py" --create-db

Write-Host "== 2b) schema readiness (exit 2 = pending migrations / DB unavailable) =="
& $py "$DG_ROOT/scripts/check_schema.py"

Write-Host "== 3) start Flask inference on :8081 (real torch/cuda when .venv present) =="
Start-Process -FilePath $py -ArgumentList "-m","inference.app" -WorkingDirectory $DG_ROOT -WindowStyle Minimized
Start-Sleep -Seconds 3

Write-Host "== 4) start worker =="
Start-Process -FilePath $py -ArgumentList "-m","inference.worker" -WorkingDirectory $DG_ROOT -WindowStyle Minimized

Write-Host "== 4b) start sequencer (Merkle checkpoints off the write path) =="
Start-Process -FilePath $py -ArgumentList "-m","inference.sequencer" -WorkingDirectory $DG_ROOT -WindowStyle Minimized

Write-Host "== 4c) start event consumer (only when a webhook sink is configured) =="
if ($env:DG_WEBHOOK_URL) {
  Start-Process -FilePath $py -ArgumentList "-m","inference.consumer","--loop" -WorkingDirectory $DG_ROOT -WindowStyle Minimized
} else {
  Write-Host "PENDING: DG_WEBHOOK_URL not set - consumer not started; dg:events will queue (use 'python -m inference.consumer --once' after configuring)"
}

Write-Host "== 5) start gateway on :8080 (serves web/dist same-origin + /v1 proxy) =="
$dist = Join-Path $DG_ROOT "web/dist"
if (-not (Test-Path (Join-Path $dist "index.html"))) {
  Write-Host "PENDING: web/dist missing - run the web build first (see web/README.md); gateway falls back to API-only"
}
if (Test-Path (Join-Path $DG_ROOT "gateway/src/server.js")) {
  Start-Process -FilePath $node -ArgumentList "src/server.js" -WorkingDirectory (Join-Path $DG_ROOT "gateway") -WindowStyle Minimized
} else {
  Write-Host "PENDING: gateway source missing"
}

Write-Host "== 6) health checks =="
Start-Sleep -Seconds 3
try { Invoke-RestMethod -Uri "http://127.0.0.1:8081/healthz" -TimeoutSec 10 | ConvertTo-Json -Depth 4 } catch { Write-Host ("PENDING: inference healthz failed: " + $_) }
try { Invoke-RestMethod -Uri "http://127.0.0.1:8081/readyz" -TimeoutSec 10 | ConvertTo-Json -Depth 3 } catch { Write-Host ("PENDING: inference readyz failed: " + $_) }
try { Invoke-RestMethod -Uri "http://127.0.0.1:8080/healthz" -TimeoutSec 10 | ConvertTo-Json -Depth 4 } catch { Write-Host ("PENDING: gateway healthz failed: " + $_) }
try {
  $page = Invoke-WebRequest -Uri "http://127.0.0.1:8080/" -TimeoutSec 10 -UseBasicParsing
  Write-Host ("frontend same-origin: HTTP " + $page.StatusCode + " (" + $page.Content.Length + " bytes)")
} catch { Write-Host ("PENDING: frontend page failed: " + $_) }
Write-Host "started. open http://127.0.0.1:8080 (frontend + /v1 on the same origin)"
