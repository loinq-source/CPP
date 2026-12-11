# Bootstrap for the Agent Team Setup distribution on Windows. Verifies the package, then opens the Setup menu.
# It does not install anything itself and never asks for administrator rights.
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path

if (-not (Test-Path (Join-Path $Root 'bundle.lock.json')) -or -not (Test-Path (Join-Path $Root 'bundles\dev-factory\manifest.json'))) {
    [Console]::Error.WriteLine('ERROR: bundles\dev-factory or bundle.lock.json is missing.')
    [Console]::Error.WriteLine('This is not a complete Installer release. Download a verified Installer release;')
    [Console]::Error.WriteLine("a plain checkout of 'main' is for development only (run packaging\build_installer.py first).")
    exit 20
}
& (Join-Path $Root 'setup.ps1') '--install' @args
exit $LASTEXITCODE
