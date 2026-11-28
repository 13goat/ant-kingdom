<#
.SYNOPSIS
    Build, verify and install Ant Kingdom as a standalone command on this machine.

.DESCRIPTION
    The "production" install: the program is built into a wheel and installed into
    its own isolated environment by `uv tool`, exactly as an end user would get it.
    The installed `antkingdom` command does not depend on this repository folder.

    Gates, in order — the script stops at the first failure:
      1. lint          uv run ruff check .
      2. tests         uv run pytest
      3. build         uv build  ->  dist/antkingdom-<version>-py3-none-any.whl
      4. install       uv tool install --force <wheel> --constraints <versions from uv.lock>
      5. smoke tests   the INSTALLED command, run from a temporary folder outside the repo,
                       including: production result hash == development result hash

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts/deploy.ps1
#>

$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot
Set-Location $repo

function Step($text) { Write-Host "`n==> $text" -ForegroundColor Cyan }
function Check($ok, $what) {
    if (-not $ok) { Write-Host "FAILED: $what" -ForegroundColor Red; exit 1 }
    Write-Host "ok: $what" -ForegroundColor Green
}

Step "1/5 lint"
uv run ruff check .
Check ($LASTEXITCODE -eq 0) "ruff check"

Step "2/5 tests"
uv run pytest -q
Check ($LASTEXITCODE -eq 0) "pytest"

Step "3/5 build wheel"
if (Test-Path dist) { Remove-Item dist -Recurse -Force }
uv build --wheel
Check ($LASTEXITCODE -eq 0) "uv build"
$wheel = Get-ChildItem dist -Filter "antkingdom-*.whl" | Select-Object -First 1
Check ($null -ne $wheel) "wheel exists ($($wheel.Name))"

Step "4/5 install as a uv tool, pinned to uv.lock"
# `uv tool install` does not read uv.lock on its own; without constraints it would
# resolve the newest numpy/pydantic/pygame-ce, i.e. versions that were never tested.
$constraints = Join-Path $repo "dist/constraints.txt"
uv export --no-dev --no-hashes --no-emit-project --format requirements-txt -o $constraints | Out-Null
Check ($LASTEXITCODE -eq 0) "exported locked versions to dist/constraints.txt"
uv tool install --force $wheel.FullName --constraints $constraints
Check ($LASTEXITCODE -eq 0) "uv tool install"
$toolBin = (uv tool dir --bin).Trim()
$exe = Join-Path $toolBin "antkingdom.exe"
Check (Test-Path $exe) "installed executable at $exe"

Step "5/5 smoke-test the installed command from outside the repo"
# Reference result from the development environment (the one the tests ran in).
$devOut = Join-Path ([System.IO.Path]::GetTempPath()) "antkingdom-dev-$([guid]::NewGuid().ToString('N').Substring(0,8))"
uv run antkingdom headless --ticks 600 --out $devOut | Out-Null
$devHash = (Get-Content (Join-Path $devOut "summary.json") | ConvertFrom-Json).state_hash
Remove-Item $devOut -Recurse -Force
$sandbox = Join-Path ([System.IO.Path]::GetTempPath()) "antkingdom-smoke-$([guid]::NewGuid().ToString('N').Substring(0,8))"
New-Item -ItemType Directory -Path $sandbox | Out-Null
Push-Location $sandbox
try {
    $version = & $exe --version
    $expected = (Select-String -Path (Join-Path $repo "pyproject.toml") -Pattern '^version = "(.+)"').Matches[0].Groups[1].Value
    Check ($LASTEXITCODE -eq 0 -and $version -match [regex]::Escape($expected)) "version: $version (expected $expected)"

    & $exe headless --ticks 300 --out run1 | Out-Host
    Check ($LASTEXITCODE -eq 0 -and (Test-Path run1/summary.json)) "headless run with the built-in default config"

    # v1.5.0: a published learned brain runs in the installed tool, which has no PyTorch.
    $brainFile = Join-Path $repo "docs\Project\results\rl-experiment\brain-seed2-u040.npz"
    & $exe headless --ticks 100 --out run4 --brain $brainFile | Out-Host
    $brainOk = ($LASTEXITCODE -eq 0) -and (Test-Path run4/summary.json)
    if ($brainOk) { $brainOk = [bool](Get-Content run4/summary.json | ConvertFrom-Json).brain }
    Check $brainOk "learned brain (--brain) runs in the installed tool, without PyTorch"

    & $exe headless --load run1/snapshot.json --ticks 300 --out run2 | Out-Host
    & $exe headless --ticks 600 --out run3 | Out-Host
    $resumed = (Get-Content run2/summary.json | ConvertFrom-Json).state_hash
    $straight = (Get-Content run3/summary.json | ConvertFrom-Json).state_hash
    Check ($resumed -eq $straight) "resume-from-snapshot equals straight run ($resumed)"
    Check ($straight -eq $devHash) "production result is bit-identical to development ($devHash)"

    $env:SDL_VIDEODRIVER = "dummy"
    & $exe run --frames 60 --screenshot shot.png | Out-Null
    Remove-Item Env:SDL_VIDEODRIVER
    Check ($LASTEXITCODE -eq 0 -and (Test-Path shot.png)) "viewer opens and draws (headless display)"
}
finally {
    Pop-Location
    Remove-Item $sandbox -Recurse -Force -ErrorAction SilentlyContinue
}

Write-Host "`nDeployed $version" -ForegroundColor Green
Write-Host "Command : $exe"
Write-Host "Try     : antkingdom run          (open a new terminal first if 'antkingdom' is not found)"
Write-Host "Guide   : docs/Project/USER_GUIDE.md"
