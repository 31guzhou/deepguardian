# 构建前端：用 app 仓库的 node_modules + 配置，源码来自 DG/web/src（单一源）
# 用法：pwsh -File D:\DG\web\scripts\build_web.ps1
$ErrorActionPreference = 'Stop'
$node    = 'D:\tools\node\node.exe'
$dgSrc   = 'D:\DG\web\src'
$app     = 'D:\all\2-DG\app\app\app_571097930754'
$appSrc  = Join-Path $app 'src'
$dgDist  = 'D:\DG\web\dist'

Write-Host '[1/4] 同步源码 DG/web/src -> app/src'
robocopy $dgSrc $appSrc /MIR /NFL /NDL /NJH /NJS /NP | Out-Null
if ($LASTEXITCODE -ge 8) { throw "robocopy 失败 ($LASTEXITCODE)" }

Push-Location $app
try {
  Write-Host '[2/4] tsc -b'
  & $node 'node_modules\typescript\bin\tsc' -b
  if ($LASTEXITCODE -ne 0) { throw "tsc 失败 ($LASTEXITCODE)" }

  Write-Host '[3/4] vite build'
  $env:VITE_API_BASE_URL = 'same-origin'
  & $node 'node_modules\vite\bin\vite.js' build
  if ($LASTEXITCODE -ne 0) { throw "vite build 失败 ($LASTEXITCODE)" }
} finally {
  Pop-Location
}

Write-Host '[4/4] 产物 -> DG/web/dist 并校验'
robocopy (Join-Path $app 'dist') $dgDist /MIR /NFL /NDL /NJH /NJS /NP | Out-Null
if ($LASTEXITCODE -ge 8) { throw "复制产物失败 ($LASTEXITCODE)" }
Push-Location 'D:\DG'
try {
  & $node 'web\scripts\verify_dist.mjs' 'web\dist'
  if ($LASTEXITCODE -ne 0) { throw "verify_dist 失败 ($LASTEXITCODE)" }
  & $node 'web\scripts\verify_no_fake.mjs'
  if ($LASTEXITCODE -ne 0) { throw "verify_no_fake 失败 ($LASTEXITCODE)" }
} finally { Pop-Location }
