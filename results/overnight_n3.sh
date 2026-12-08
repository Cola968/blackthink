#!/bin/bash
# N3 overnight pipeline: wait for generation -> export -> pack -> data QC/sanity -> mix -> CPU training (base recipe) -> export net -> N3 vs N2 games -> morning report -> push.
# Restart-safe: rerun the script; finished steps are skipped (marker files in $ST). Never touches main, the Lichess bot or the N2 net (read-only input).
# Log: /home/user/nnue-data/n3/overnight.log. Start:  setsid nohup /home/user/nnue-data/overnight_n3.sh >/dev/null 2>&1 &
set -u
S=/home/user/nnue-data/n3
ST=$S/overnight.state
LOG=$S/overnight.log
R=$S/results
PY=/home/user/venv-nnue/bin/python
T3=/home/user/bt-n3                   # tools of claude/n3-integration (pack, qc, mix, train, export, sprt)
TO=/home/user/bt-n3-overnight         # branch n3-overnight-results (this script, sanity, report)
TG=/home/user/bt-n3gen                # frozen generator tree (exporter hash matches bt-n3)
O=/home/user/n2-artifacts/x/outputs/n2-2026-12-08
N2=$O/n2-v0.5-h128-qat.bnn
N2SHA=9fe615fa94f1223695732da05c576895a416fb277692ac3a7d6e3cd286982b22
CKPT=$O/train-n2-qat/best_checkpoint.pt
BIN=/home/user/nnue-data/bins/blackthink-datagen-c0bc11a
SEEQ=/home/user/nnue-data/bins/blackthink-seeq
REPORT=/home/user/bt-n3/N3_MORNING_REPORT.md
TRAIN_ROWS_TARGET=4500000
MAX_TRAIN_SECONDS=21600               # > 6 h estimated on CPU -> no full training, GPU kit + short test only
mkdir -p "$ST" "$R"
log() { echo "$(date -u +%FT%TZ) $*" >> "$LOG"; }

finish() {  # always: write the report and push (even after a failure)
  rc=$?
  log "finish rc=$rc"
  cd "$TO" && "$PY" tools/n3_morning_report.py --out "$REPORT" >> "$LOG" 2>&1
  publish
  exit $rc
}
publish() {
  cd "$TO" || return
  cp -f "$REPORT" "$TO/N3_MORNING_REPORT.md" 2>/dev/null
  mkdir -p results
  cp -f "$LOG" results/overnight.log 2>/dev/null
  for f in "$R"/*.txt "$R"/*.json "$R"/*.md "$S"/dataqc*.md "$S"/dataqc*.json "$S"/sanity*.json "$S"/train/N3-base/metrics.jsonl "$S"/train/N3-base/config.json; do
    [ -f "$f" ] && cp -f "$f" "results/$(echo "$f" | sed "s#^$S/##; s#/#_#g")"
  done
  tail -n 40 "$S/gen_N3.log" > results/gen_N3.tail.txt 2>/dev/null
  cp -f /home/user/nnue-data/overnight_n3.sh results/overnight_n3.sh 2>/dev/null
  cp -f "$S/mix/manifest.json" results/mix-manifest.json 2>/dev/null
  git add N3_MORNING_REPORT.md results tools/n3_overnight.sh tools/n3_sanity.py tools/n3_morning_report.py >> "$LOG" 2>&1
  git commit -q -m "N3 overnight run: report, logs and configs (no large data)" -m "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>" >> "$LOG" 2>&1
  git push -u origin n3-overnight-results >> "$LOG" 2>&1 || log "push of n3-overnight-results failed"
}
trap finish EXIT

step() {  # step NAME CMD...
  local name=$1; shift
  if [ -f "$ST/$name.done" ]; then log "skip $name"; return 0; fi
  log "BEGIN $name"
  "$@" >> "$LOG" 2>&1
  local rc=$?
  if [ $rc -ne 0 ]; then log "FAIL $name rc=$rc"; echo "$name rc=$rc" > "$ST/FAILED"; exit $rc; fi
  touch "$ST/$name.done"; log "END $name"
}

# ---- 0. wait for generation (restart it if the VM recycled) -------------------------------------------------------------
wait_gen() {
  local tries=0
  while true; do
    if tail -n 5 "$S/gen_N3.log" | grep -q '^EXIT=0'; then return 0; fi
    if tail -n 5 "$S/gen_N3.log" | grep -qE '^EXIT=[1-9]' || ! pgrep -f chainN3.sh >/dev/null; then
      tries=$((tries + 1))
      if [ $tries -gt 4 ]; then log "generator failed repeatedly"; return 1; fi
      log "generator not running without EXIT=0 -> restart ($tries)"
      setsid nohup /home/user/nnue-data/chainN3.sh >/dev/null 2>&1 &
      sleep 90
    fi
    sleep 120
  done
}
# ---- 1. export / pack / QC ----------------------------------------------------------------------------------------------
do_export() {
  rm -rf "$S/set"
  cd "$TG" && "$PY" tools/nnue_data.py export --source "$S/data/N3" --out "$S/set" --validation-percent 10 --shards 8 --exclude-openings "$S/openings_exclude.txt"
}
do_pack() { rm -rf "$S/pack"; cd "$T3" && "$PY" tools/nnue_pack.py pack --dataset "$S/set" --out "$S/pack"; }
do_qc() { cd "$T3" && "$PY" tools/nnue_dataqc.py --pack "$S/pack" --out "$S/dataqc" --repo "$T3"; }
do_sanity() { cd "$TO" && "$PY" tools/n3_sanity.py --pack "$S/pack" --out "$S/sanity_pack.json"; }
qc_gate() { grep -q 'all gates pass: \*\*True\*\*' "$S/dataqc.md"; }
do_mix() {
  rm -rf "$S/mix"
  cd "$T3" || return 1
  local newtrain rows
  newtrain=$("$PY" - <<EOF
import json
m = json.load(open("$S/pack/manifest.json"))
print(m["rows"]["train"])
EOF
)
  # 20 % old + 80 % new; if the new data cannot fill 80 % of the target, shrink the target (documented in the report)
  rows=$("$PY" -c "print(min($TRAIN_ROWS_TARGET, int($newtrain/0.8*0.995)))")
  log "mix: new train rows $newtrain -> mix train rows $rows"
  echo "$rows" > "$ST/mix_rows.txt"
  "$PY" tools/nnue_mix.py --old "$O/dataset-packed" --new "$S/pack" --old-manifest "$O/dataset-filtered/manifest.json" --new-manifest "$S/set/manifest.json" --out "$S/mix" --train-rows "$rows" --old-percent 20 --exclude-openings "$S/openings_exclude.txt"
}
do_qc_mix() { cd "$T3" && "$PY" tools/nnue_dataqc.py --pack "$S/mix" --out "$S/dataqc_mix" --repo "$T3"; }
do_sanity_mix() { cd "$TO" && "$PY" tools/n3_sanity.py --pack "$S/mix" --out "$S/sanity_mix.json" --sample 100000; }

# ---- 2. training ---------------------------------------------------------------------------------------------------------
BASE_ARGS="--hidden 128 --batch 16384 --lr 1e-4 --lr-final-ratio 0.01 --weight-decay 0.1 --wdl-lambda 0 --seed 2 --threads 4 --qat --init-checkpoint $CKPT"
do_probe() {  # measure CPU seconds/step on the real pack, decide the number of epochs for the base recipe (40 = N2's; 20 if 40 would exceed the budget)
  cd "$T3" || return 1
  rm -rf "$S/probe20" "$S/probe60"
  local t0 t1 t2
  t0=$(date +%s)
  "$PY" tools/nnue_train.py --pack "$S/mix" --out "$S/probe20" --epochs 40 $BASE_ARGS --stop-after-steps 20 || return 1
  t1=$(date +%s)
  "$PY" tools/nnue_train.py --pack "$S/mix" --out "$S/probe60" --epochs 40 $BASE_ARGS --stop-after-steps 60 || return 1
  t2=$(date +%s)
  "$PY" - <<EOF
import json, math
rows = int(open("$ST/mix_rows.txt").read())
sps = max(1e-3, (($t2 - $t1) - ($t1 - $t0)) / 40.0)
steps = math.ceil(rows / 16384)
ep = {e: sps * steps * e + 120 for e in (40, 20)}
choice = 40 if ep[40] <= $MAX_TRAIN_SECONDS else (20 if ep[20] <= $MAX_TRAIN_SECONDS else 0)
json.dump(dict(seconds_per_step=sps, steps_per_epoch=steps, est_seconds=ep, epochs=choice, budget_s=$MAX_TRAIN_SECONDS), open("$R/probe.json", "w"), indent=1)
open("$ST/epochs.txt", "w").write(str(choice))
print("probe:", sps, "s/step; steps/epoch", steps, "; chosen epochs", choice)
EOF
  rm -rf "$S/probe20" "$S/probe60"
}
do_train() {
  local ep; ep=$(cat "$ST/epochs.txt")
  if [ "$ep" = "0" ]; then log "CPU training would exceed ${MAX_TRAIN_SECONDS}s -> skipped, GPU kit documented"; return 0; fi
  cd "$T3" && "$PY" tools/nnue_train.py --pack "$S/mix" --out "$S/train/N3-base" --epochs "$ep" $BASE_ARGS --save-best --checkpoint-every 0 --log-every 50
}
do_export_net() {
  [ "$(cat "$ST/epochs.txt")" = "0" ] && return 0
  cd "$T3" && "$PY" tools/nnue_export.py --run "$S/train/N3-base" --checkpoint best.pt --pack "$S/mix" --out "$S/N3-base.bnn" --report "$S/N3-base.export.json" --engine "$BIN"
}

# ---- 3. games: N3 vs N2 (sequential; nothing else runs) ------------------------------------------------------------------
sprt() {  # sprt NAME OPENINGS MODE(TC|nodes) VALUE MAXPAIRS CAND_NET BASE_BIN [BASE_NET]
  local name=$1 open=$2 mode=$3 val=$4 maxp=$5 cnet=$6 base=$7 bnet=${8:-}
  [ -f "$R/$name.txt" ] && grep -q '^verdict:' "$R/$name.txt" && { log "skip sprt $name"; return 0; }
  local extra=""
  [ -n "$bnet" ] && extra="--base-opt EvalFile=$bnet"
  log "sprt $name"
  cd "$T3" || return 1
  "$PY" tools/sprt.py --candidate "$BIN" --baseline "$base" --cand-opt "EvalFile=$cnet" $extra --state "$R/$name.state.jsonl" --pgn "$R/$name.pgn" \
        --$mode "$val" --concurrency 3 --min-pairs 30 --openings "tools/openings/$open" --max-pairs "$maxp" --elo0 0 --elo1 10 >> "$R/$name.txt" 2>&1
  local rc=$?
  [ $rc -ne 0 ] && log "sprt $name returned $rc"
  return 0
}
verdict_h1() { grep -q '^verdict: H1 accepted' "$R/$1.txt" 2>/dev/null; }
do_games() {
  [ "$(cat "$ST/epochs.txt")" = "0" ] && return 0
  local N3=$S/N3-base.bnn
  [ "$(sha256sum "$N2" | cut -d' ' -f1)" = "$N2SHA" ] || { log "N2 net hash mismatch"; return 1; }
  sprt N3_vs_N2_nodes5000 balanced_8ply.txt nodes 5000 400 "$N3" "$BIN" "$N2"
  sprt N3_vs_N2_3p0.03 balanced_8ply.txt tc 3+0.03 400 "$N3" "$BIN" "$N2"
  sprt N3_vs_N2_10p0.1 balanced_8ply.txt tc 10+0.1 150 "$N3" "$BIN" "$N2"
  sprt N3_vs_N2_nodes2000 balanced_8ply.txt nodes 2000 400 "$N3" "$BIN" "$N2"
  if verdict_h1 N3_vs_N2_3p0.03; then
    sprt N3_vs_N2_3p0.03_confirmset balanced_8ply_confirm.txt tc 3+0.03 400 "$N3" "$BIN" "$N2"
  fi
  sprt N3_vs_seeq_3p0.03 balanced_8ply.txt tc 3+0.03 400 "$N3" "$SEEQ"
}

log "=== overnight_n3 start (pid $$) ==="
rm -f "$ST/FAILED"
step wait_gen wait_gen
step export do_export
step pack do_pack
step qc do_qc
step qc_gate qc_gate
step sanity do_sanity
step mix do_mix
step qc_mix do_qc_mix
step sanity_mix do_sanity_mix
step probe do_probe
step train do_train
step export_net do_export_net
step games do_games
log "=== pipeline complete ==="
