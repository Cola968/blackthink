# Night-mode enforcer (owner order 2026-12-18: daily 22:00-09:00). Called once a minute by n6_gen2_scheduler.py.
# -Mode night: (1) limit CPU of all campaign processes to 4 logical CPUs (affinity 0x55 = CPUs 0,2,4,6 = 25 % of 16 threads), (2) SUSPEND the GPU trainer tree (no progress lost, checkpoint.pt copied once).
# -Mode day:   restore full affinity and RESUME every process suspended by night mode.
# Never touches: Lichess gate/status-loop processes, the scheduler itself, other projects' processes. Only processes whose command line/name matches the campaign whitelist.
param([string]$Mode='night',[string]$Root,[int]$CapMask=85,[int]$FullMask=65535)
$ErrorActionPreference='SilentlyContinue'
Add-Type -Namespace N -Name P -MemberDefinition '[DllImport("ntdll.dll")] public static extern int NtSuspendProcess(IntPtr h); [DllImport("ntdll.dll")] public static extern int NtResumeProcess(IntPtr h);'
$state=Join-Path $Root 'auto\night_suspended.json'
$all=Get-CimInstance Win32_Process
function Desc($pid0){ $r=@($pid0); foreach($c in ($all|?{$_.ParentProcessId -eq $pid0})){ $r+=Desc $c.ProcessId }; $r }
$whiteName='^(bt_selfplay|bt-s1-q|blackthink|stockfish.*|stash.*|sonnet.*|opus.*|fable.*)\.exe$'
$white='sprt\.py|n6_param_screen|n6_spsa|n6_final_calib|n6_confirm|n6_budget|n6_personality|n6_pawnbreak|nnue_export|mkpack|nnue_qc|quality_gate|qc\.py|selfplay'
$protect='lichess|n6_status_push|n6_gen2_scheduler|gs\.pyw|n6_gen2_auto|n6_gen2_watchdog|night_enforce'
function Set-Aff($p,$m){ try{ $q=Get-Process -Id $p.ProcessId -EA Stop; if([int]$q.ProcessorAffinity -ne $m){$q.ProcessorAffinity=[IntPtr]$m} }catch{} }
if($Mode -eq 'night'){
  $trainers=$all|?{$_.CommandLine -match 'nnue_train\.py' -and $_.Name -match 'python'}
  $susp=@(); if(Test-Path $state){ $susp=@((Get-Content $state -Raw|ConvertFrom-Json).pids) }
  foreach($t in $trainers){ if($susp -notcontains $t.ProcessId){
      $out=''; if($t.CommandLine -match '--out\s+"?([^"\s]+)'){ $out=$Matches[1] }
      if($out -and (Test-Path "$out\checkpoint.pt")){ Copy-Item "$out\checkpoint.pt" "$out\checkpoint-night-$(Get-Date -f yyyyMMdd).pt" -Force }
      foreach($d in (Desc $t.ProcessId)){ $h=(Get-Process -Id $d -EA SilentlyContinue).Handle; if($h){[void][N.P]::NtSuspendProcess($h); $susp+=$d} } } }
  if($susp.Count){ @{pids=$susp;since=(Get-Date -f s)}|ConvertTo-Json|Set-Content $state }
  foreach($p in $all){ if($p.CommandLine -match $protect){continue}; if($p.Name -match $whiteName -or $p.CommandLine -match $white){ if($p.Name -notmatch 'mcp-for-blender'){ Set-Aff $p $CapMask } } }
}else{
  if(Test-Path $state){ foreach($d in @((Get-Content $state -Raw|ConvertFrom-Json).pids)){ $h=(Get-Process -Id $d -EA SilentlyContinue).Handle; if($h){[void][N.P]::NtResumeProcess($h)} }; Remove-Item $state -Force }
  foreach($p in $all){ if($p.CommandLine -match $protect){continue}; if($p.Name -match $whiteName -or $p.CommandLine -match $white){ Set-Aff $p $FullMask } }
}
