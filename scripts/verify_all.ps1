# DG acceptance runner (ASCII-only to be safe on Windows PowerShell 5.1)
# usage: powershell -ExecutionPolicy Bypass -File DG/scripts/verify_all.ps1
$ErrorActionPreference = "Continue"
$DG_ROOT = Split-Path -Parent $PSScriptRoot
$py = "C:\\Users\\admin\\.dsh\\dsh-runtimes\\dsh-primary-runtime\\dependencies\\python\\python.exe"
if (-not (Test-Path $py)) { $py = "python" }
$node = "C:\\Users\\admin\\.dsh\\dsh-runtimes\\dsh-primary-runtime\\dependencies\\node\\bin\\node.exe"
if (-not (Test-Path $node)) { $node = "node" }
$nl = [Environment]::NewLine
$indent = "    " + $nl
$report = Join-Path $DG_ROOT "docs\\VERIFICATION.md"
$lines = New-Object System.Collections.Generic.List[string]
$lines.Add("# DG verification record (auto-generated)")
$lines.Add("")
$lines.Add("Generated at: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')")
$lines.Add("Python: $py")
$lines.Add("Node: $node")
$lines.Add("")

function Add-Section($title, $cmd, $argList) {
  $lines.Add("## " + $title)
  $lines.Add("")
  $lines.Add("    CMD: " + $cmd + " " + ($argList -join " "))
  $out = & $cmd @argList 2>&1 | Out-String
  $code = $LASTEXITCODE
  $text = ($out -join "").Trim() -replace "\r?\n", $indent
  $lines.Add("")
  $lines.Add("    EXIT: " + $code)
  $lines.Add("")
  $lines.Add($indent + $text)
  $lines.Add("")
  Write-Host ("== " + $title + " (exit " + $code + ") ==")
  Write-Host $out
}

Push-Location $DG_ROOT
$env:PYTHONIOENCODING = "utf-8"
$env:DG_NODE = $node
Add-Section "1 compileall" $py @("-m", "compileall", "-q", "inference", "scripts", "bench")
Add-Section "2 unittest (arbiter/metrics/channels/evidence/store/auth/api)" $py @("-m", "unittest", "discover", "-s", "inference/tests", "-t", ".")
Add-Section "2b bench unit tests" $py @("-m", "unittest", "discover", "-s", "bench/tests", "-t", ".")
Add-Section "3 contract smoke (stub backend)" $py @("scripts/smoke.py")
Add-Section "4 gateway route/limit tests" $node @("--test", "gateway/test/")
Add-Section "5 frontend no-fake-data check" $node @("web/scripts/verify_no_fake.mjs")
Add-Section "6 bench real-cv2 trad baseline CSV exists" $py @("scripts/measure_trad_baseline.py")
Add-Section "7 capability mount audit" $py @("scripts/audit_capabilities.py")
Add-Section "8 docs drift check (live counts + API routes)" $py @("scripts/check_docs.py")
Pop-Location

$lines.Add("## Pending verification (not measurable on this machine)")
$lines.Add("")
$lines.Add("- real MVSS-Net+ResFCN forward, 8GB GPU serialization, P50/P95: no torch/CUDA here")
$lines.Add("- SIFT/G2NN/spectral/RANSAC/ZNCC real path: cv2 installed, real run recorded in bench/RESULTS.md")
$lines.Add("- MySQL/Redis/MinIO persistence: no services here, memory fallback verified only")
$lines.Add("- real Express 4 runtime, frontend tsc/vite build: no npm registry here")
$lines.Add("- three-channel 4-GT recompute (deep_only/fused): needs torch; trad_only real baseline recorded")
$lines.Add("- multimodal audio/video/text/deepfake: synthetic-data contract tests pass; external-dataset calibration NOT done")
$lines.Add("- multimodal external calibration (labeled sets): NOT done; thresholds stay pending")
$lines.Add("- multimodal task/report persistence + frontend wiring: implemented; smoke 40/40 + no-fake 9/9; tsc/vite/browser still pending")
$lines.Add("- MinIO two-bucket wiring: experimental (CAPABILITIES.md); prod gate A-10 forces store.minio.enabled=false; pipeline uses local dirs")
$lines.Add("- production config gate / tenant isolation / schema V2 migrations / multi-instance semantics / metrics / readyz: unit+smoke verified; real MySQL/Redis/Docker runs still pending")
$lines.Add("- http_e2e (25 -> 27 checks incl P0-0 bypass, readyz, metrics): PASS but needs live 8081/8080; verify_all only runs Flask test-client smoke")
$lines.Add("- gateway Docker images / docker-compose.app.yml: delivered, not built (no Docker/registry here)")
$lines.Add("- pg/prod deployment scale-out: compose lists services; k8s/Flux out of scope")
$lines.Add("")
[System.IO.File]::WriteAllText($report, ($lines -join $nl), (New-Object System.Text.UTF8Encoding($false)))
Write-Host ("verification record written: " + $report)
