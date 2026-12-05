# 把 core/verify wheel 暂存到 deploy/wheels（镜像构建输入）
# 用法：pwsh -File scripts\stage_wheels.ps1 [-Source <artifacts 目录或 core 的 dist 目录>]
param([string]$Source = '')
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$dst  = Join-Path $root 'deploy\wheels'
$pin = (Select-String -Path (Join-Path $root 'deploy\Dockerfile.inference') -Pattern 'dg-core==([0-9.]+)' |
        Select-Object -First 1).Matches.Groups[1].Value
if (-not $pin) { throw '读不到 Dockerfile.inference 里的 dg-core pin' }
$pair = @("dg_core-$pin-py3-none-any.whl", "dg_verify-$pin-py3-none-any.whl")
if (-not $Source) {
  # 只认"pin 版本齐全"的来源，避免拿到旧版本目录里静默失败
  foreach ($cand in @('D:\repos\release-artifacts', 'D:\repos\deepguardian-core\dist')) {
    if ((Test-Path $cand) -and -not ($pair | Where-Object { -not (Test-Path (Join-Path $cand $_)) })) {
      $Source = $cand; break
    }
  }
}
if (-not $Source -or -not (Test-Path $Source)) { throw "找不到含 $pin wheel 的来源：给 -Source" }
New-Item -ItemType Directory -Force $dst | Out-Null
foreach ($name in @("dg_core-$pin-py3-none-any.whl", "dg_verify-$pin-py3-none-any.whl")) {
  $src = Join-Path $Source $name
  if (-not (Test-Path $src)) { throw "缺 $name（来源 $Source；pin=$pin）" }
  Copy-Item $src $dst -Force
}
Get-ChildItem $dst -Filter *.whl | ForEach-Object {
  "staged {0}  sha256={1}" -f $_.Name, (Get-FileHash $_.FullName -Algorithm SHA256).Hash.ToLower()
}
