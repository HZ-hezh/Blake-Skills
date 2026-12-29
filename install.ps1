[CmdletBinding()]
param(
    [ValidateSet('install','update','status','rollback','uninstall','auto-enable','auto-disable','auto-run')]
    [string]$Action = 'install',
    [switch]$Update,
    [string]$SkillsDir,
    [string]$Project,
    [ValidateSet('auto','shared','codex','antigravity','claude','cursor','cursor-legacy')]
    [string[]]$Target,
    [string]$Bundle
)
$ErrorActionPreference = 'Stop'
if ($Update) { $Action = 'update' }
$scriptPath = Join-Path $PSScriptRoot 'tools/install.py'
$arguments = @($scriptPath, $Action)
if ($SkillsDir) { $arguments += @('--skills-dir', $SkillsDir) }
if ($Project) { $arguments += @('--project', $Project) }
foreach ($item in $Target) { $arguments += @('--target', $item) }
if ($Bundle) { $arguments += @('--bundle', $Bundle) }
# The same audited implementation is used on all operating systems. Never silently install Python.
$probe = 'import sys; raise SystemExit(0 if sys.version_info >= (3,9) else 1)'
if (Get-Command py -ErrorAction SilentlyContinue) {
    & py -3 -c $probe
    if ($LASTEXITCODE -eq 0) { & py -3 @arguments; exit $LASTEXITCODE }
}
foreach ($exe in @('python3','python')) {
    if (Get-Command $exe -ErrorAction SilentlyContinue) {
        & $exe -c $probe
        if ($LASTEXITCODE -eq 0) { & $exe @arguments; exit $LASTEXITCODE }
    }
}
Write-Error 'Python 3.9+ is required. Install it yourself from https://www.python.org/downloads/ or extract the verified skill ZIP manually. No runtime was installed.'
exit 1
