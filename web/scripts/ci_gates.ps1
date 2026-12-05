# DG 前端门禁（等价于 GitHub Actions 方案，见 docs/CI.md）
# 用法（任意目录）：pwsh -File D:\DG\web\scripts\ci_gates.ps1
# 前置：npm ci；E2E 需先 npx playwright install chromium（本机已装）
$ErrorActionPreference = 'Stop'
$node = 'D:\tools\node\node.exe'
$web  = 'D:\DG\web'
$env:PATH = 'D:\tools\node;' + $env:PATH

Push-Location $web
try {
  Write-Host '[1/8] typecheck'
  & $node 'node_modules\typescript\bin\tsc' -b
  if ($LASTEXITCODE -ne 0) { throw 'typecheck 失败' }

  Write-Host '[2/8] lint'
  & $node 'node_modules\eslint\bin\eslint.js' src --max-warnings 0
  if ($LASTEXITCODE -ne 0) { throw 'lint 失败' }

  Write-Host '[3/8] contracts no drift'
  & $node 'scripts\gen_contracts.mjs' --check
  if ($LASTEXITCODE -ne 0) { throw 'contracts drift' }

  Write-Host '[4/8] unit/integration tests'
  & $node 'node_modules\vitest\vitest.mjs' run
  if ($LASTEXITCODE -ne 0) { throw 'tests 失败' }

  Write-Host '[5/8] page size'
  & $node 'scripts\check_page_size.mjs'
  if ($LASTEXITCODE -ne 0) { throw 'page size 失败' }

  Write-Host '[6/8] build'
  $env:VITE_API_BASE_URL = 'same-origin'
  & $node 'node_modules\vite\bin\vite.js' build
  if ($LASTEXITCODE -ne 0) { throw 'build 失败' }

  Write-Host '[7/8] budget enforce + 产物校验（含 CSP）'
  & $node 'scripts\check_bundle_budget.mjs' --enforce
  if ($LASTEXITCODE -ne 0) { throw 'budget 失败' }
  & $node 'scripts\verify_no_fake.mjs'
  if ($LASTEXITCODE -ne 0) { throw 'verify_no_fake 失败' }
  & $node 'scripts\verify_dist.mjs' 'dist'
  if ($LASTEXITCODE -ne 0) { throw 'verify_dist 失败' }

  Write-Host '[8/8] Playwright E2E + axe（chromium；跨浏览器用 npm run e2e:cross）'
  & $node 'node_modules\@playwright\test\cli.js' test --project=chromium
  if ($LASTEXITCODE -ne 0) { throw 'e2e 失败' }
} finally {
  Pop-Location
}
Write-Host 'CI gates: PASS'