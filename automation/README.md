# Automation and job coordination

These are orchestration scripts, **not** independent services to launch concurrently. Inspect the active CPU/GPU resource lease, working directories, restart markers and checkpoint state before running one.

- [lichess_gate.py](lichess_gate.py)
- [n51_concurrency_calib.py](n51_concurrency_calib.py)
- [n51_night_chain.py](n51_night_chain.py)
- [n51_queue_night1.json](n51_queue_night1.json)
- [n51_sprt_queue.py](n51_sprt_queue.py)
- [n6_chain.py](n6_chain.py)
- [n6_pilot_chain.py](n6_pilot_chain.py)
- [n6_status_push.py](n6_status_push.py)
- [n6_target_chain.py](n6_target_chain.py)

Historical scripts may reference paths outside this repository. No script is launched by this cleanup.
