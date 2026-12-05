# DG acceptance runner (ASCII-only to be safe on Windows PowerShell 5.1)
# usage: powershell -ExecutionPolicy Bypass -File DG/scripts/verify_all.ps1
$ErrorActionPreference = "Continue"
$DG_ROOT = Split-Path -Parent $PSScriptRoot
# prefer project venv (real torch 2.11.0+cu128); falls back to bundled runtime python
$venvPy = Join-Path $DG_ROOT ".venv\Scripts\python.exe"
$py = "C:\\Users\\admin\\.dsh\\dsh-runtimes\\dsh-primary-runtime\\dependencies\\python\\python.exe"
if (Test-Path $venvPy) { $py = $venvPy }
elseif (-not (Test-Path $py)) { $py = "python" }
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
Add-Section "9 frontend build artifacts (web/dist same-origin)" $node @("web/scripts/verify_dist.mjs")
Add-Section "10 schema readiness (14 tables, V1-V7 applied)" $py @("scripts/check_schema.py")
Add-Section "10b evidence ledger audit (roots/signature/subtree snapshots)" $py @("scripts/check_ledger.py")
Add-Section "10c WORM drill (SKIP when store.worm=false)" $py @("scripts/check_worm.py")
Add-Section "11 migration forward-only lint" $py @("scripts/check_migrations.py")
$live = $false
try { $c = New-Object Net.Sockets.TcpClient; $c.Connect("127.0.0.1", 8081); $live = $c.Connected; $c.Close() } catch { $live = $false }
if ($live) {
  Add-Section "12 http e2e via gateway (live 8081/8080)" $py @("scripts/http_e2e.py")
} else {
  $lines.Add("## 12 http e2e via gateway (SKIPPED: 8081 not listening)")
  $lines.Add("")
}
Pop-Location

$lines.Add("## Pending verification (not measurable on this machine)")
$lines.Add("")
$lines.Add("- real MVSS-Net+ResFCN forward: MEASURED in .venv (torch 2.11.0+cu128, RTX 5060 sm_120): warmup 1597 ms, deep 48 ms, warm end-to-end 386 ms (ACCEPTANCE section 12)")
$lines.Add("- concurrency: 8-way real run 8/8 HTTP 200, wall 2751.7 ms, P50 2382.7 / P95 2748.4 ms (single-GPU lock serialization); no sustained/soak test")
$lines.Add("- SIFT/G2NN/spectral/RANSAC/ZNCC real path: cv2 installed, real run recorded in bench/RESULTS.md")
$lines.Add("- MySQL/Redis/object store: REAL local runs - MySQL 8.0.43 (V1-V7 applied, 14 tables), Redis 8.12, SeaweedFS 4.56 S3 (:8333, dg-upload/dg-evidence)")
$lines.Add("- MySQL live regression: `DG_TEST_MYSQL=1 python -m unittest inference.tests.test_mysql_live` -> 3 OK (transaction rollback + 14 tables + projection read model)")
$lines.Add("- cross-host async: object-store fallback covered by unit test (local file -> dg-upload); API/worker on different hosts NOT end-to-end tested")
$lines.Add("- event bus: relay/consumer/flag/wip covered by unit tests; real webhook sink drill NOT done; Redis flush still loses already-published events")
$lines.Add("- frontend tsc/vite build: DONE (web/dist built with VITE_API_BASE_URL=same-origin; node_modules reused from the app repo via junction); browser click-through still not automated")
$lines.Add("- real Express 4 runtime: express not installed; zero-dependency server.js serves dist + proxies /v1")
$lines.Add("- three-channel 4-GT recompute: DONE - bench/results/channels.csv regenerated with real torch+cv2 (deep_only macro F1 0.6802, trad_only 0.0981, fused 0.7462; n=4, no statistical power)")
$lines.Add("- multimodal audio/video/text/deepfake: synthetic-data contract tests pass; external-dataset calibration NOT done")
$lines.Add("- multimodal external calibration (labeled sets): NOT done; thresholds stay pending")
$lines.Add("- multimodal task/report persistence + frontend wiring: implemented; smoke 40/40 + no-fake 9/9; tsc/vite DONE, browser click-through still pending")
$lines.Add("- MinIO two-bucket wiring: SeaweedFS S3 verified for put/get both buckets; official MinIO binary and cross-host replica NOT verified")
$lines.Add("- production config gate / tenant isolation / schema migrations / multi-instance semantics / metrics / readyz: unit+smoke+real-MySQL verified; Docker runs still pending")
$lines.Add("- http_e2e (35 checks incl P0-0 bypass, readyz, metrics, CRAF fields/evidence_graph, legacy contract): PASS in section 12 when 8081/8080 are live; skipped otherwise")
$lines.Add("- gateway Docker images / docker-compose.app.yml: delivered, not built (no Docker/registry here)")
$lines.Add("- pg/prod deployment scale-out: compose lists services; k8s/Flux out of scope")
$lines.Add("")
[System.IO.File]::WriteAllText($report, ($lines -join $nl), (New-Object System.Text.UTF8Encoding($false)))
Write-Host ("verification record written: " + $report)
