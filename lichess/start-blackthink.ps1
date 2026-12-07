param(
    [string]$BotRoot,
    [switch]$ResetFailures
)
$ErrorActionPreference = 'Stop'
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..\..')).Path
if (-not $BotRoot) { $BotRoot = Join-Path $ProjectRoot 'work\lichess-bot' }
$BotRoot = (Resolve-Path -LiteralPath $BotRoot).Path
$Python = Join-Path $BotRoot '.venv\Scripts\python.exe'
$Supervisor = Join-Path $PSScriptRoot 'supervise_bot.py'
$TokenPath = 'C:\Users\astad\OneDrive\Desktop\Blackthink-Secrets\lichess-token.txt.txt'
$LogDir = Join-Path $PSScriptRoot 'logs'
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
# Do not launch a second bot alongside a legacy direct client.
$LegacyPidFile = Join-Path $LogDir 'lichess-bot.pid'
if (Test-Path -LiteralPath $LegacyPidFile) {
    $LegacyPid = [int](Get-Content -LiteralPath $LegacyPidFile -Raw).Trim()
    if (Get-Process -Id $LegacyPid -ErrorAction SilentlyContinue) {
        throw 'Legacy PID is still alive. Verify its identity and stop the old client after active games finish before migration.'
    }
    Remove-Item -LiteralPath $LegacyPidFile -Force
}
foreach ($Required in @($Python, $Supervisor, (Join-Path $BotRoot 'lichess-bot.py'))) {
    if (-not (Test-Path -LiteralPath $Required -PathType Leaf)) { throw "Missing required file: $Required" }
}
$Token = (Get-Content -LiteralPath $TokenPath -Raw).Trim()
if ([string]::IsNullOrWhiteSpace($Token)) { throw 'Lichess token file is empty.' }
$PreviousToken = $env:LICHESS_BOT_TOKEN
$PreviousPath = $env:PATH
try {
    $env:LICHESS_BOT_TOKEN = $Token
    $env:PATH = (Join-Path $ProjectRoot 'work\llvm-mingw-20261202-ucrt-x86_64\bin') + ';' + $env:PATH
    $Arguments = '-u "{0}" --bot-root "{1}" --log-dir "{2}"' -f $Supervisor, $BotRoot, $LogDir
    if ($ResetFailures) { $Arguments += ' --reset-failures' }
    $Proc = Start-Process -FilePath $Python -ArgumentList $Arguments -WorkingDirectory $BotRoot -PassThru -WindowStyle Hidden
    Start-Sleep -Milliseconds 750
    $Proc.Refresh()
    if ($Proc.HasExited) { throw 'Supervisor did not stay running. Another supervisor may already hold the lock, or startup failed. Check supervisor.log.' }
    Write-Output "Supervisor started (PID $($Proc.Id)). Check supervisor.log for client status; this does not confirm Lichess connectivity."
} finally {
    $env:LICHESS_BOT_TOKEN = $PreviousToken
    $env:PATH = $PreviousPath
    $Token = $null
}
