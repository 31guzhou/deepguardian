# DG 前端门禁（等价于 .github/workflows/web.yml；该 workflow 因 token 缺 workflow scope 未入库）
# 用法（任意目录）：pwsh -File D:\DG\web\scripts\ci_gates.ps1
$ErrorActionPreference = 'Stop'
$node = 'D:\tools\node\node.exe'
$web  = 'D:\DG\web'
$env:PATH = 'D:\tools\node;' + $env:PATH

Push-Location $web
try {
  Write-Host '[1/7] typecheck'
  & $node 'node_modules\typescript\bin\tsc' -b
  if ($LASTEXITCODE -ne 0) { throw "typecheck 失败" }

  Write-Host '[2/7] lint'
  & $node 'node_modules\eslint\bin\eslint.js' src --max-warnings 0
  if ($LASTEXITCODE -ne 0) { throw "lint 失败" }

  Write-Host '[3/7] contracts no drift'
  & $node 'scripts\gen_contracts.mjs' --check
  if ($LASTEXITCODE -ne 0) { throw "contracts drift" }

  Write-Host '[4/7] unit/integration tests'
  & $node 'node_modules\vitest\vitest.mjs' run
  if ($LASTEXITCODE -ne 0) { throw "tests 失败" }

  Write-Host '[5/7] page size'
  & $node 'scripts\check_page_size.mjs'
  if ($LASTEXITCODE -ne 0) { throw "page size 失败" }

  Write-Host '[6/7] build'
  $env:VITE_API_BASE_URL = 'same-origin'
  & $node 'node_modules\vite\bin\vite.js' build
  if ($LASTEXITCODE -ne 0) { throw "build 失败" }

  Write-Host '[7/7] budget enforce + 产物校验'
  & $node 'scripts\check_bundle_budget.mjs' --enforce
  if ($LASTEXITCODE -ne 0) { throw "budget 失败" }
  & $node 'scripts\verify_no_fake.mjs'
  if ($LASTEXITCODE -ne 0) { throw "verify_no_fake 失败" }
} finally {
  Pop-Location
}
Write-Host 'CI gates: PASS'