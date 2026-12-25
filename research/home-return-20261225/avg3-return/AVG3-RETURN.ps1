[CmdletBinding()]
param(
 [Parameter(Mandatory=$true)][string]$Gen2RunRoot,
 [ValidateSet('Inspect','Backup','Smoke','Export')][string]$Mode='Inspect',
 [string]$OutputDir,
 [string]$ResearchSourceRepo,
 [string]$Engine,
 [string]$EngineSHA256,
 [string]$Python='python',
 [switch]$IncludeOriginalPack,
 [switch]$Execute
)
$ErrorActionPreference='Stop'
if ($Mode -ne 'Inspect' -and -not $Execute) { throw 'Explicit -Execute needed for non-inspection work; no action taken.' }
if ($Mode -eq 'Backup' -and -not $OutputDir) { throw 'Specify a fresh local backup directory.' }
if ($Mode -eq 'Export' -and (-not $OutputDir -or -not $ResearchSourceRepo)) { throw 'Specify fresh research output and exact source worktree.' }
if (($Mode -eq 'Smoke' -or $Mode -eq 'Export') -and (-not $Engine -or $EngineSHA256 -notmatch '^[a-fA-F0-9]{64}$')) { throw 'Specify trusted existing local engine and exact SHA-256 from build receipt.' }
if ($IncludeOriginalPack -and $Mode -ne 'Backup') { throw 'Pack copy allowed in explicit Backup only.' }
$ArgList=@('-B',(Join-Path $PSScriptRoot 'avg3_return.py'),'--root',$Gen2RunRoot,'--mode',$Mode.ToLowerInvariant())
if ($OutputDir) {$ArgList+=@('--out',$OutputDir)}
if ($ResearchSourceRepo) {$ArgList+=@('--repo',$ResearchSourceRepo)}
if ($Engine) {$ArgList+=@('--engine',$Engine)}
if ($EngineSHA256) {$ArgList+=@('--engine-sha256',$EngineSHA256.ToLowerInvariant())}
if ($IncludeOriginalPack) {$ArgList+='--include-pack'}
& $Python @ArgList
if ($LASTEXITCODE -ne 0) { throw ('AVG3 recovery gate failed, exit '+$LASTEXITCODE+'. Preserve originals and inspect receipt.') }
