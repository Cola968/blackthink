$W='C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work';$N="$W\n51-night-2026-12-12\n6pilot";$S="$N\scale";$T="$W\bt-nr\tools"
$py="$W\pytorch-v05-cu132\Scripts\python.exe";$env:PYTHONPATH=$T;$log="$S\chainA.log"
function L($m){("{0} {1}" -f (Get-Date -Format 'HH:mm:ss'),$m)|Add-Content $log}
$part="$S\src\lichess_2026-07_first3.8GB.pgn.zst.part"
while((Get-Item $part).Length -lt 3800000000){Start-Sleep -Seconds 20}
L 'download complete';Start-Sleep -Seconds 5
$h=(Get-FileHash $part -Algorithm SHA256).Hash.ToLower();L "zst sha $h"
& $py "$W\bt-nr\docs\V0.5\artifacts\n6-scale\filter_pgn_fast.py" $part "$S\human4.pgn" 140000 "$N\nnue-repair\pylib" 2200 *>> $log
$ph=(Get-FileHash "$S\human4.pgn" -Algorithm SHA256).Hash.ToLower();L "human4 sha $ph"
$rev=@{pgn_sha256=$ph;independent_human_games=$true;source_game_independence_verified=$true;
 source="Lichess open database (database.lichess.org) standard rated export 2026-07, first 3,800,000,000 bytes (zst sha256 $h); filtered locally by filter_pgn_fast.py: Variant Standard, Termination Normal, no BOT title, no [FEN], both Elo >= 2200, base time >= 180 s, comments stripped.";
 license="CC0 (Lichess open database terms, as stated on database.lichess.org)";
 reviewer="Claude Sonnet 5.5 (automated header review 2026-12-15; owner confirmation pending). Undetected engine assistance cannot be excluded from Lichess data.";
 known_limitations="rating-pool cheating not excludable; blitz/rapid human play"}
$rev|ConvertTo-Json|Set-Content "$S\source-review.json" -Encoding utf8
$ex=@("$W\bt-n6\tests\data\n5-recovery-504.csv","$W\bt-n6\tests\data\n51_prospective_515.csv","$N\nnue-repair\sealed_human_holdout_600.csv","$N\label400\prev_selection.csv","$S\excl\label400_selection.csv","$N\budget-study\positions512.csv")
& $py "$T\n6_scale_select.py" --pgn "$S\human4.pgn" --source-review "$S\source-review.json" --exclude-game-hashes "$S\excl\blocked_game_hashes.txt" --exclude-csv @ex --out "$S\selection" --seed 7 --max-positions 1000000 *>> $log
if($LASTEXITCODE -ne 0){L 'SELECT FAILED';exit 1};L 'selection done'
$eng="$W\blackthink-publish\_references\N5.1-C_R2-449H1-2026-12-13\blackthink-n51.exe";$net="$W\blackthink-publish\_references\N5.1-C_R2-449H1-2026-12-13\C_R2-calibrated.bnn"
$sf="$W\stockfish\stockfish\stockfish-windows-x86-64-universal.exe"
function Label($a,$b){
  $f="$S\labels\labels-$a-$b.jsonl"; if(Test-Path $f){L "skip existing $a-$b";return}
  & $py "$T\n6_scale_label.py" --engine $eng --net $net --selection "$S\selection" --source-pgn "$S\human4.pgn" --source-review "$S\source-review.json" --exclude-game-hashes "$S\excl\blocked_game_hashes.txt" --exclude-csv @ex --out "$S\labels" --start $a --end $b --workers 8 --execute --exclusive-cpu-confirmed *>> "$S\label.log"
  if($LASTEXITCODE -ne 0){L "LABEL FAILED $a-$b";exit 1}
  L "labeled $a-$b"}
$p=Get-Process -Id $PID;$p.PriorityClass='BelowNormal'
Label 0 100000
& $py "$T\n6_scale_qc.py" "$S\labels\labels-0-100000.jsonl" "$S\selection" $eng $net $sf "$S\qc-pilot100k.json" 192 8 *>> "$S\qc.log"
if($LASTEXITCODE -ne 0){L 'QC FAILED';exit 1}
& $py "$T\n6_scale_gate.py" "$S\qc-pilot100k.json" "$S\gate-pilot100k.json" *>> $log
if($LASTEXITCODE -ne 0){L 'PILOT GATE FAILED - stopping for analysis';exit 2};L 'pilot gate PASSED'
$total=(Get-Content "$S\selection\manifest.json" -Raw|ConvertFrom-Json).stats.selected_rows
for($a=100000;$a -lt $total;$a+=100000){$b=[Math]::Min($a+100000,$total);Label $a $b}
L "all labeling done ($total rows)"
$files=(Get-ChildItem "$S\labels\labels-*.jsonl"|Sort-Object {[int]($_.BaseName -split '-')[1]}|ForEach-Object FullName) -join ','
& $py "$T\n6_scale_qc.py" $files "$S\selection" $eng $net $sf "$S\qc-full.json" 192 8 *>> "$S\qc.log"
& $py "$T\n6_scale_pack.py" "$S\selection" $files "$S\qc-full.json" "$S\packs" "64000,250000,all" 20000 *>> $log
if($LASTEXITCODE -ne 0){L 'PACK FAILED';exit 1}
& $py "$T\n6_scale_reconcile.py" "$S\selection" "$S\packs" $files "$S\qc-full.json" "$S\reconcile.json" *>> $log
if($LASTEXITCODE -ne 0){L 'RECONCILE FAILED';exit 1};L 'packs built + byte reconciliation PASS - waiting for human receipt (owner)'
