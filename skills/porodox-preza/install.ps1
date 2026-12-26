param(
    [string]$Python = $env:DSH_PYTHON,
    [string]$Target = ""
)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not $Python) {
    foreach ($c in @("python", "py", "python3")) {
        $cmd = Get-Command $c -ErrorAction SilentlyContinue
        if ($cmd) { $Python = $c; break }
    }
}
if (-not $Python) {
    Write-Error "Python 3.10+ not found. Set DSH_PYTHON or install Python, then run: python scripts/install_skill.py"
    exit 1
}
$argsList = @("$root\scripts\install_skill.py")
if ($Target) { $argsList += @("--target", $Target) }
& $Python @argsList
exit $LASTEXITCODE
