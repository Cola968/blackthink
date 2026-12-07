$ErrorActionPreference = 'Stop'
$LogDir = Join-Path $PSScriptRoot 'logs'
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
# The supervisor stops its own child process tree. No arbitrary PID termination.
New-Item -ItemType File -Force -Path (Join-Path $LogDir 'supervisor.stop') | Out-Null
Write-Output 'Stop requested. Check supervisor.log for confirmation. This does not stop a legacy unsupervised process.'
