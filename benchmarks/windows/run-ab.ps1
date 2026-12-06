[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Fastchess,
    [Parameter(Mandatory)][string]$Base,
    [Parameter(Mandatory)][ValidatePattern('^[0-9a-f]{40}$')][string]$BaseCommit,
    [Parameter(Mandatory)][string]$Candidate,
    [Parameter(Mandatory)][ValidatePattern('^[0-9a-f]{40}$')][string]$CandidateCommit,
    [Parameter(Mandatory)][string]$Openings,
    [Parameter(Mandatory)][string]$OutputDirectory,
    [int]$Pairs = 400,
    [int]$SampleSeed = 20261207,
    [int]$Concurrency = 4,
    [string]$TimeControl = '10+0.1',
    [string]$Python = 'python'
)

$ErrorActionPreference = 'Stop'
if ($Pairs -lt 1 -or $Concurrency -lt 1) {
    throw 'Pairs and concurrency must be positive.'
}
if ($BaseCommit -eq $CandidateCommit) {
    throw 'The baseline and the candidate must identify separate source commits.'
}
$paths = @($Fastchess, $Base, $Candidate, $Openings) | ForEach-Object {
    (Resolve-Path -LiteralPath $_).Path
}
$runner = Join-Path $PSScriptRoot 'match.py'
$matchArgs = @(
    '--fastchess', $paths[0], '--candidate', $paths[2], '--candidate-commit', $CandidateCommit,
    '--reference', $paths[1], '--reference-commit', $BaseCommit, '--openings', $paths[3],
    '--pairs', $Pairs, '--sample-seed', $SampleSeed, '--concurrency', $Concurrency,
    '--tc', $TimeControl, '--out', $OutputDirectory
)
& $Python $runner @matchArgs
exit $LASTEXITCODE
