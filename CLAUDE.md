# Working rules (set by the owner, 2026-12-08)

- Long-running jobs (> 2 min) are always started detached in the background with a log file (`setsid nohup … >> log 2>&1 &`); end the reply immediately afterwards.
- Never run `sleep` commands, wait loops or repeated status polling.
- Chain multi-stage workflows (generation -> training -> evaluation) into a single background script.
- When evaluating logs, read only compact excerpts (e.g. the last 30 lines).
- If a running job would actually be aborted when the reply ends (the cloud VM recycles idle sessions), check progress at most every 45 minutes with one short command.
