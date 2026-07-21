[CmdletBinding()]
param(
    [switch]$Recreate
)

$ErrorActionPreference = 'Stop'
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$venvRoot = Join-Path $repoRoot 'tools\.venvs\reverse'
$requirements = Join-Path $repoRoot 'requirements.txt'
$pythonExe = Join-Path $venvRoot 'Scripts\python.exe'

if ($Recreate -and (Test-Path -LiteralPath $venvRoot)) {
    $resolvedVenv = (Resolve-Path -LiteralPath $venvRoot).Path
    $expectedParent = (Resolve-Path (Join-Path $repoRoot 'tools\.venvs')).Path
    if (-not $resolvedVenv.StartsWith($expectedParent, [System.StringComparison]::OrdinalIgnoreCase)) {
        throw "Refusing to remove unexpected venv path: $resolvedVenv"
    }
    Remove-Item -LiteralPath $resolvedVenv -Recurse -Force
}

if (-not (Test-Path -LiteralPath $pythonExe)) {
    python -m venv $venvRoot
}

& $pythonExe -m pip install --upgrade pip
& $pythonExe -m pip install --requirement $requirements
& $pythonExe -c "import frida, pefile; print('reverse environment ready:', frida.__version__)"
Write-Output "GALGAME_REVERSE_VENV=$venvRoot"
