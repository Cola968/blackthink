$ErrorActionPreference = 'Stop'
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..\..')).Path
$BotRoot = Join-Path $ProjectRoot 'work\lichess-bot'
$TokenPath = 'C:\Users\astad\OneDrive\Desktop\Blackthink-Secrets\lichess-token.txt.txt'
$Token = (Get-Content -LiteralPath $TokenPath -Raw).Trim()
if ([string]::IsNullOrWhiteSpace($Token)) { throw 'Lichess token file is empty.' }
$env:LICHESS_BOT_TOKEN = $Token
$env:PATH = (Join-Path $ProjectRoot 'work\llvm-mingw-20261202-ucrt-x86_64\bin') + ';' + $env:PATH
$LogDir = Join-Path $PSScriptRoot 'logs'
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
$PidFile = Join-Path $LogDir 'lichess-bot.pid'
if (Test-Path -LiteralPath $PidFile) {
  $Existing = Get-Process -Id ([int](Get-Content -LiteralPath $PidFile -Raw)) -ErrorAction SilentlyContinue
  if ($Existing) { Write-Output 'lichess-bot is already running.'; exit 0 }
}
$Proc = Start-Process -FilePath (Join-Path $BotRoot '.venv\Scripts\python.exe') -ArgumentList 'lichess-bot.py' -WorkingDirectory $BotRoot -PassThru -WindowStyle Hidden -RedirectStandardOutput (Join-Path $LogDir 'stdout.log') -RedirectStandardError (Join-Path $LogDir 'stderr.log')
$Proc.Id | Set-Content -LiteralPath $PidFile
Write-Output "lichess-bot started (PID $($Proc.Id))."

