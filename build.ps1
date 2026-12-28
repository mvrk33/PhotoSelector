<#
.SYNOPSIS
    Tests Photo Selector and builds it into the dist folder.
.EXAMPLE
    .\build.ps1                    Build everything
    .\build.ps1 -Target python     Only the Python package (.whl and .tar.gz)
    .\build.ps1 -Target windows    Only the Windows program (PhotoSelector.exe)
#>
param([ValidateSet('all', 'python', 'windows')] [string] $Target = 'all')

$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'

function Invoke-Step([string] $Title, [string] $Program, [string[]] $Arguments) {
    Write-Host "`n== $Title" -ForegroundColor Green
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Title failed." }
}

if (-not (Test-Path $python)) { Invoke-Step 'Create .venv' 'python' @('-m', 'venv', '.venv') }
Invoke-Step 'Install the tools' $python @('-m', 'pip', 'install', '--quiet', '--disable-pip-version-check', '-e', '.[dev]')
Invoke-Step 'Test' $python @('-m', 'pytest', '-q')
if ($Target -ne 'windows') {
    Invoke-Step 'Build the Python package' $python @('-m', 'build', '--outdir', 'dist')
}
if ($Target -ne 'python') {
    Invoke-Step 'Build the Windows program' $python @('-m', 'PyInstaller', '--noconfirm', '--clean', '--log-level', 'WARN',
        '--distpath', 'dist', '--workpath', 'build', 'packaging\PhotoSelector.spec')
}
Write-Host "`nReady in $(Join-Path $PSScriptRoot 'dist'):" -ForegroundColor Green
Get-ChildItem dist | ForEach-Object { '{0,8:N1} MB  {1}' -f ($_.Length / 1MB), $_.Name }
