$ErrorActionPreference = 'Stop'
$PidFile = Join-Path $PSScriptRoot 'logs\lichess-bot.pid'
if (-not (Test-Path -LiteralPath $PidFile)) { Write-Output 'No PID file. Bot may not be running.'; exit 0 }
$BotPid = [int](Get-Content -LiteralPath $PidFile -Raw).Trim()
$Bot = Get-Process -Id $BotPid -ErrorAction SilentlyContinue
if ($Bot) { Stop-Process -Id $BotPid; Write-Output 'lichess-bot stopped.' } else { Write-Output 'lichess-bot is not running.' }
Remove-Item -LiteralPath $PidFile -Force -ErrorAction SilentlyContinue
