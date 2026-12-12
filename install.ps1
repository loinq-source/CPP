# Agent Team installer for Windows. Opens the menu: install, update, repair, open or remove the DEV Team and this installer.
# It installs nothing before an explicit confirmation and never asks for administrator rights.
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path

if (-not (Test-Path (Join-Path $Root 'bundle.lock.json')) -or -not (Test-Path (Join-Path $Root 'bundles\dev-factory\manifest.json'))) {
    [Console]::Error.WriteLine('ERROR: bundles\dev-factory or bundle.lock.json is missing.')
    [Console]::Error.WriteLine('This is not a complete Installer release. Download a verified Installer release;')
    [Console]::Error.WriteLine("a plain checkout of 'main' is for development only (run packaging\build_installer.py first).")
    exit 20
}

if ((New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    if ($env:AGENT_TEAM_ALLOW_ADMIN_FOR_TESTS -eq '1') {
        # Hosted CI runners are always elevated. Never set this on a real machine.
        [Console]::Error.WriteLine('WARNING: running elevated because AGENT_TEAM_ALLOW_ADMIN_FOR_TESTS=1 (tests only).')
    } else {
        [Console]::Error.WriteLine('ERROR: do not run Setup as Administrator. Open a normal PowerShell window.')
        exit 22
    }
}

function Find-Python {
    $cands = @()
    if ($env:AGENT_TEAM_PYTHON) { $cands += , @($env:AGENT_TEAM_PYTHON) }
    $cands += , @('py', '-3')
    $cands += , @('python3')
    $cands += , @('python')
    foreach ($c in $cands) {
        $exe = $c[0]
        if (-not (Get-Command $exe -ErrorAction SilentlyContinue)) { continue }
        $rest = @(); if ($c.Count -gt 1) { $rest = $c[1..($c.Count - 1)] }
        & $exe @rest -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' 2>$null
        if ($LASTEXITCODE -eq 0) { return , (@($exe) + $rest) }
    }
    return $null
}

$py = Find-Python
if (-not $py) {
    [Console]::Error.WriteLine('ERROR: Python >= 3.10 is required (not found). Install it, then re-run.')
    exit 21
}
if (-not $env:AGENT_TEAM_BASH) {
    Write-Host 'Note: starting the team on Windows needs Git for Windows (bash). Setup will check it.'
}
$rest = @(); if ($py.Count -gt 1) { $rest = $py[1..($py.Count - 1)] }
& $py[0] @rest (Join-Path $Root 'setup\main.py') @args
exit $LASTEXITCODE
