param(
 [string]$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path,
 [string]$Gen13Path = '',
 [string]$Avg3Path = '',
 [string]$BuildDir = '',
 [string]$Compiler = 'g++',
 [string]$Python = 'python',
 [string]$OpeningsTsv = '',
 [ValidateRange(1,512)][int]$MaxPairs=64,
 [switch]$Execute,
 [switch]$IncludeE051,
 [switch]$RunMatch
)
$ErrorActionPreference='Stop'
$manifest = Get-Content -Raw (Join-Path $PSScriptRoot 'HOME-RETURN-MANIFEST.json') | ConvertFrom-Json
function CheckFile([string]$Path,[string]$Hash,[string]$Label) {
 if ([string]::IsNullOrWhiteSpace($Path) -or -not (Test-Path -LiteralPath $Path -PathType Leaf)) { Write-Host "BLOCK $Label : missing local file"; return $false }
 $actual = (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
 if ($actual -ne $Hash.ToLowerInvariant()) { Write-Host "BLOCK $Label : SHA mismatch ($actual)"; return $false }
 Write-Host "PASS $Label : $actual"; return $true
}
Write-Host 'HOME RETURN | PRIVATE RESEARCH ONLY | PC-side optional CPU-only task'
Write-Host 'No automatic model promotion, no data transfer, no GPU training/power changes.'
$src=Join-Path $RepoRoot 'src'
$sourceOk=$true
foreach ($prop in $manifest.pinned_source_sha256.PSObject.Properties) {
 if (-not (CheckFile (Join-Path $src $prop.Name) $prop.Value ('source/'+$prop.Name))) {$sourceOk=$false}
}
$genOk=CheckFile $Gen13Path $manifest.gen13.sha256 'Gen13-c0'
$avgOk=CheckFile $Avg3Path $manifest.avg3.sha256 'exact local AVG3'
$research=Join-Path $RepoRoot 'research\fresh-e050-20261225'
$deltaOk=CheckFile (Join-Path $research 'MODEL-DELTAS.json') $manifest.e050.delta_sha256 'E050 model deltas'
$restoreOk=CheckFile (Join-Path $research 'restore_models.py') $manifest.e050.restore_sha256 'E050 restorer'
if ([string]::IsNullOrWhiteSpace($BuildDir)) { $BuildDir=Join-Path $RepoRoot 'home-return-build-research-only' }
Write-Host "Planned output: $BuildDir"
if (-not $Execute) { Write-Host 'DRY RUN ONLY: no file writes, compile, engine start, match or GPU actions.'; exit 0 }
if (-not ($sourceOk -and $genOk -and $deltaOk -and $restoreOk)) {throw 'Required source/Gen13/E050 identity missing; no build or model reconstruction.'}
if (Test-Path -LiteralPath $BuildDir) {throw 'Output directory exists. Choose a new -BuildDir; no overwrite.'}
$compilerPath=(Get-Command $Compiler -ErrorAction Stop).Source
$target=& $compilerPath -dumpmachine
if ($LASTEXITCODE -ne 0 -or "$target" -notmatch 'x86_64.*mingw') {throw 'Need explicit Windows x64 MinGW-w64 compiler, not Linux/WSL.'}
New-Item -ItemType Directory -Path $BuildDir | Out-Null
$core=@('position.cpp','movegen.cpp','eval.cpp','search.cpp','see.cpp','tt.cpp','nnue.cpp','sha256.cpp','uci.cpp') | ForEach-Object {Join-Path $src $_}
$exe=Join-Path $BuildDir 'blackthink-research.exe'
$flags=@('-std=c++20','-O3','-DNDEBUG','-mavx2','-mbmi2','-pthread','-static-libgcc','-static-libstdc++','-Wl,--stack,67108864',('-I'+$src))
& $compilerPath @flags @core (Join-Path $src 'main.cpp') '-o' $exe
if ($LASTEXITCODE -ne 0) {throw 'Windows compile failed; no result claim.'}
$restored=Join-Path $BuildDir 'research-bnns'
& $Python (Join-Path $research 'restore_models.py') $Gen13Path $restored
if ($LASTEXITCODE -ne 0) {throw 'Lossless E050 restoration failed.'}
$smoke=Join-Path $PSScriptRoot 'uci_smoke.py'
& $Python $smoke $exe $Gen13Path $manifest.gen13.sha256
if ($LASTEXITCODE -ne 0) {throw 'Gen13 UCI smoke failed.'}
foreach ($m in $manifest.e050.models) {
 $path=Join-Path $restored $m.name
 if (-not (CheckFile $path $m.bnn_sha256 $m.name)) {throw 'Restored model SHA failed.'}
 & $Python $smoke $exe $path $m.bnn_sha256
 if ($LASTEXITCODE -ne 0) {throw 'Research model smoke failed.'}
}
if ($IncludeE051) {
 $e051=Join-Path $RepoRoot 'research\fresh-e051-20261225'
 if (-not (CheckFile (Join-Path $e051 'E051-MODEL-DELTAS.json') $manifest.e051.delta_sha256 'E051 delta manifest')) {throw 'E051 delta missing/mismatched'}
 if (-not (CheckFile (Join-Path $e051 'restore_e051.py') $manifest.e051.restore_sha256 'E051 restore script')) {throw 'E051 restorer missing/mismatched'}
 foreach ($m in $manifest.e051.models) {if (-not (CheckFile (Join-Path $e051 $m.delta_file) $m.delta_sha256 $m.delta_file)) {throw 'E051 delta file SHA mismatch'}}
 $e051out=Join-Path $BuildDir 'research-e051-bnns'
 & $Python (Join-Path $e051 'restore_e051.py') $Gen13Path $e051out
 if ($LASTEXITCODE -ne 0) {throw 'Lossless E051 restore failed'}
 foreach ($m in $manifest.e051.models) {
  $path=Join-Path $e051out $m.name
  if (-not (CheckFile $path $m.bnn_sha256 $m.name)) {throw 'E051 restored SHA failed'}
  & $Python $smoke $exe $path $m.bnn_sha256
  if ($LASTEXITCODE -ne 0) {throw 'E051 UCI smoke failed'}
 }
}
if ($avgOk) {
 & $Python $smoke $exe $Avg3Path $manifest.avg3.sha256
 if ($LASTEXITCODE -ne 0) {throw 'Exact AVG3 UCI smoke failed.'}
} else { Write-Host 'AVG3 BLOCK: full local exact BNN not supplied. E050/Gen13 smoke remains independent.'}
if ($RunMatch) {
 if (-not $avgOk) {throw 'Cannot compare against missing/mismatched AVG3.'}
 if ([string]::IsNullOrWhiteSpace($OpeningsTsv) -or -not (Test-Path -LiteralPath $OpeningsTsv)) {throw 'Provide fresh locally cleared 12-ply Opening TSV (id, exact FEN, UCI moves); never use protected holdout.'}
 $openingLines=@(Get-Content -LiteralPath $OpeningsTsv | Where-Object { -not [string]::IsNullOrWhiteSpace($_) })
 if ($openingLines.Count -lt 1 -or $openingLines.Count -gt $MaxPairs) {throw 'Opening panel exceeds Explicit MaxPairs bound.'}
 $ids=@{}; $keys=@{}
 foreach ($line in $openingLines) {
  $f=$line -split "`t"; if ($f.Count -ne 3) {throw 'Invalid opening TSV'}
  $k=($f[1] -split ' ')[0..1] -join ' '
  if ($ids.ContainsKey($f[0]) -or $keys.ContainsKey($k)) {throw 'Duplicate opening identity'}
  $ids[$f[0]]=$true; $keys[$k]=$true
 }
 Write-Host ('Bounded fixed-node pair test: '+$openingLines.Count+' pairs/model; opening SHA '+(Get-FileHash -LiteralPath $OpeningsTsv -Algorithm SHA256).Hash)
 $match=Join-Path $BuildDir 'paired-research.exe' 
 & $compilerPath @flags @core (Join-Path $PSScriptRoot 'home_compare.cpp') '-o' $match
 if ($LASTEXITCODE -ne 0) {throw 'Match driver build failed.'}
 # Sequential, bounded actual fixed20k paired starts, no timed competition or GPU work.
 foreach ($m in $manifest.e050.models) {
  $prefix=Join-Path $BuildDir ('avg3-vs-'+$m.seed+'-'+$m.arm)
  & $match $OpeningsTsv $Avg3Path (Join-Path $restored $m.name) $prefix 0 1
  if ($LASTEXITCODE -ne 0) {throw 'Match driver failed; preserve raw logs, no rating claim.'}
 }
}
Write-Host 'TECHNICAL RESULTS ONLY; review raw paired games/actual nodes and full local holdout before any promotion.'
