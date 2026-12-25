param([switch]$SideBySide)

$ErrorActionPreference = 'Stop'
$outputDirectory = Join-Path $PSScriptRoot 'dist'
if ($SideBySide) {
    $outputDirectory = Join-Path $outputDirectory 'WenYe-Windows-x64'
}

$env:PYTHONPATH = (Join-Path $PSScriptRoot '.buildtools') + [IO.Path]::PathSeparator + `
    (Join-Path $PSScriptRoot '.buildqt') + [IO.Path]::PathSeparator + $env:PYTHONPATH
python -m PyInstaller --noconfirm --clean --onefile --windowed --name WenYe `
    --distpath $outputDirectory --workpath (Join-Path $PSScriptRoot 'build/windows') `
    --icon (Join-Path $PSScriptRoot 'branding/WenYe.ico') `
    --exclude-module numpy --exclude-module PIL --exclude-module fontTools `
    --exclude-module torch --exclude-module pandas --exclude-module scipy `
    --exclude-module matplotlib --exclude-module jupyter --exclude-module IPython `
    --paths (Join-Path $PSScriptRoot '.buildqt') (Join-Path $PSScriptRoot 'wenye_qt.py')
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller failed with exit code $LASTEXITCODE"
}
Write-Host "Built $(Join-Path $outputDirectory 'WenYe.exe')"
