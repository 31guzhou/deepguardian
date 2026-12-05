# DG 前端构建（仓库内一等公民，W0 起不再 robocopy 到外部 app 目录）
# 用法（可在任意目录）：pwsh -File D:\DG\web\scripts\build_web.ps1
$ErrorActionPreference = 'Stop'
$node = 'D:\tools\node\node.exe'
$web  = 'D:\DG\web'
$root = 'D:\DG'

Push-Location $web
try {
  Write-Host '[1/5] tsc -b'
  & $node 'node_modules\typescript\bin\tsc' -b
  if ($LASTEXITCODE -ne 0) { throw "tsc 失败 ($LASTEXITCODE)" }

  Write-Host '[2/5] vite build'
  $env:VITE_API_BASE_URL = 'same-origin'
  & $node 'node_modules\vite\bin\vite.js' build
  if ($LASTEXITCODE -ne 0) { throw "vite build 失败 ($LASTEXITCODE)" }
} finally {
  Pop-Location
}

Push-Location $root
try {
  Write-Host '[3/5] 体积预算（enforce；目标 entry≤180/chunk≤60/css≤40 KB gzip）'
  & $node 'web\scripts\check_bundle_budget.mjs' --enforce
  if ($LASTEXITCODE -ne 0) { throw "budget 失败 ($LASTEXITCODE)" }

  Write-Host '[4/5] 页面行数门禁（W4b 只许拆小）'
  & $node 'web\scripts\check_page_size.mjs'
  if ($LASTEXITCODE -ne 0) { throw "page size 失败 ($LASTEXITCODE)" }

  Write-Host '[5/5] 产物与假数据校验'
  & $node 'web\scripts\verify_dist.mjs' 'web\dist'
  if ($LASTEXITCODE -ne 0) { throw "verify_dist 失败 ($LASTEXITCODE)" }
  & $node 'web\scripts\verify_no_fake.mjs'
  if ($LASTEXITCODE -ne 0) { throw "verify_no_fake 失败 ($LASTEXITCODE)" }
} finally {
  Pop-Location
}