# Removes ONLY the Setup bundle directory (never the Manager, Factory or ~/.claude).
$ErrorActionPreference = 'Stop'
$Root = (Resolve-Path (Join-Path (Split-Path -Parent $MyInvocation.MyCommand.Path) '..')).Path.TrimEnd('\')
$HomeDir = $env:USERPROFILE.TrimEnd('\')
if ($Root -ieq $HomeDir -or $Root -ilike "$HomeDir\.claude*" -or $Root.Length -le 3) {
    [Console]::Error.WriteLine("Refusing to remove $Root"); exit 30
}
if (-not ((Test-Path "$Root\setup.ps1") -and (Test-Path "$Root\install.ps1") -and (Test-Path "$Root\setup"))) {
    [Console]::Error.WriteLine("Not a Setup bundle: $Root"); exit 31
}
Write-Host 'This will delete the Setup bundle directory:'
Write-Host "  $Root"
Write-Host 'The Manager and the installed DEV Factory are NOT touched.'
$ans = Read-Host "Type 'remove-setup' to confirm"
if ($ans -ne 'remove-setup') { Write-Host 'Cancelled.'; exit 1 }
Set-Location $HomeDir
Remove-Item -LiteralPath $Root -Recurse -Force
Write-Host 'Setup bundle removed.'
